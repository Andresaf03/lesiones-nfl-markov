"""Etapa `hipotesis`: H1 a H4 y H6 (H5 vive en `validacion`).

    H1  Markov de orden 1 contra orden 2       nucleo.markov.razon_verosimilitud_orden
    H2  homogeneidad: semanas 1-9 contra 10+   nucleo.markov.homogeneidad_por_fila
    H3  permanencias geométricas por estado    nucleo.poisson.prueba_geometrica
    H4  propensión individual, por grupo       nucleo.poisson.prueba_dispersion y
                                               prueba_poisson_vs_binomial_negativa
    H6  (v2) la propensión persiste tras edad   nucleo.regresion con lesiones.m3x
        y rol: pendientes = 0 (χ²_3) y, por
        grupo, a_g = ∞ con β reajustado
        (½χ²_0 + ½χ²_1)

Con más de 180 mil transiciones casi cualquier diferencia es significativa, así
que cada prueba reporta también el tamaño del efecto:
    H1, H2  G² / 2n: log-verosimilitud ganada por transición (nats). Cerca de
            0 significa que el modelo más complejo apenas predice mejor.
    H3      cuánto cambian las semanas esperadas de una racha si se usa el
            riesgo por duración en vez del constante (el mayor cambio relativo
            entre los horizontes de la póliza). Es lo que importa para decidir
            si hace falta un semi-Markov.
    H4      D / gl (índice de dispersión; 1 es Poisson puro) y CV = 1/√a, la
            variación relativa de la tasa de lesión entre jugadores del grupo.
    H6      la varianza de la propensión que explican edad y rol (pendientes) y
            el CV que queda en cada grupo después de ellas.

En H3 el riesgo constante q̂ se ajusta a las mismas rachas que el riesgo por
duración. Las rachas que empiezan en la primera semana de una cadena se
descartan porque ya venían de antes, así que en S solo cuentan las que siguen a
una lesión, y q̂_S es mayor que el 1 − p_SS de la cadena completa.

Salidas en datos/procesados/:
    hipotesis.parquet           hipotesis, detalle, estadistico, gl, valor_p,
                                rechaza, efecto, medida_efecto
    riesgo_permanencia.parquet  estado, t, en_riesgo, salidas, riesgo,
                                riesgo_geometrico
    semi_markov.parquet         estado, horizonte, semanas de racha con riesgo
                                por duración y con riesgo constante
"""

from __future__ import annotations

import logging

import numpy as np
import polars as pl
from scipy.stats import chi2

from estocastico.config import Config
from estocastico.lesiones import actuarial, ajuste, m3x
from estocastico.nucleo import markov, poisson, regresion

log = logging.getLogger(__name__)

ALFA = 0.05
SEMANA_CORTE = 10  # H2: semanas 1 a 9 contra 10 en adelante
MAX_DURACION = 8  # H3: las duraciones de 8 semanas o más se juntan
MIN_OBSERVACIONES = 200  # H1: mínimo para mostrar una probabilidad condicional
NATS = "nats por transición"
VARIANZA_EXPLICADA = "varianza explicada"
CAMBIO_SEMANAS = "cambio en semanas"


def resultado(
    hipotesis: str, detalle: str, g2: float, gl: int, p: float, efecto: float, medida: str
) -> dict[str, object]:
    return {
        "hipotesis": hipotesis,
        "detalle": detalle,
        "estadistico": g2,
        "gl": gl,
        "valor_p": p,
        "rechaza": bool(p < ALFA),
        "efecto": efecto,
        "medida_efecto": medida,
    }


def h1_orden(estados: pl.DataFrame, config: Config) -> list[dict[str, object]]:
    """¿Importa de dónde venía el jugador, o basta con su estado actual?"""
    tripletas = markov.contar_transiciones_orden2(estados, config.estados.todos, unidad="cadena")
    g2, gl, p = markov.razon_verosimilitud_orden(tripletas)
    ilustrar_memoria(tripletas, config)
    return [resultado("H1", "orden 1 contra orden 2", g2, gl, p, g2 / (2 * tripletas.sum()), NATS)]


def ilustrar_memoria(tripletas: np.ndarray, config: Config) -> None:
    """Registra P(j → S) según el estado previo i: si la cadena fuera de orden 1, no cambiaría."""
    estados = config.estados.todos
    sano = config.estados.indice("S")
    for j in ("L", "F", "R"):
        jj = config.estados.indice(j)
        partes = []
        for i, previo in enumerate(estados):
            total = tripletas[i, jj].sum()
            if total >= MIN_OBSERVACIONES:
                partes.append(
                    f"desde {previo} {tripletas[i, jj, sano] / total:.1%} (n={total:,.0f})"
                )
        log.info("H1, P(%s → S) según el estado previo: %s", j, "; ".join(partes))


def h2_homogeneidad(estados: pl.DataFrame, config: Config) -> list[dict[str, object]]:
    """¿Las transiciones son las mismas en la primera y en la segunda mitad de la temporada?"""
    con_periodo = estados.with_columns(
        pl.when(pl.col("semana") < SEMANA_CORTE)
        .then(pl.lit("semanas 1-9"))
        .otherwise(pl.lit("semanas 10+"))
        .alias("periodo")
    )
    conteos = list(
        markov.contar_transiciones_por(
            con_periodo, config.estados.todos, "periodo", unidad="cadena"
        ).values()
    )
    total = sum(c.sum() for c in conteos)
    g2, gl, p = markov.prueba_homogeneidad(conteos)
    salida = [resultado("H2", "cadena completa", g2, gl, p, g2 / (2 * total), NATS)]
    por_fila = markov.homogeneidad_por_fila(conteos)
    for i in config.estados.indices(config.estados.transitorios):
        g2_i, gl_i, p_i = por_fila[i]
        n_i = sum(c[i].sum() for c in conteos)
        estado = config.estados.todos[i]
        salida.append(resultado("H2", f"fila {estado}", g2_i, gl_i, p_i, g2_i / (2 * n_i), NATS))
    return salida


def h3_permanencias(
    estados: pl.DataFrame, config: Config
) -> tuple[list[dict[str, object]], pl.DataFrame, pl.DataFrame]:
    """¿El riesgo de salir de cada estado es constante sin importar cuánto lleva ahí?

    Devuelve los resultados de la prueba, la tabla de riesgo por duración y el
    impacto en semanas de racha (semi_markov), que es el efecto de H3.
    """
    resultados, tablas, impactos = [], [], []
    for estado in config.estados.transitorios:
        rachas = poisson.permanencias(estados, estado, unidad="cadena")
        tabla = poisson.tabla_riesgo(rachas, MAX_DURACION)
        g2, gl, p, q = poisson.prueba_geometrica(tabla)
        tabla = tabla.with_columns(
            pl.lit(estado).alias("estado"), pl.lit(q).alias("riesgo_geometrico")
        )
        impacto = impacto_semi_markov(tabla)
        efecto = float(impacto["diferencia"].abs().max())
        detalle = f"permanencia en {estado} ({rachas.height:,} rachas)"
        resultados.append(resultado("H3", detalle, g2, gl, p, efecto, CAMBIO_SEMANAS))
        tablas.append(tabla)
        impactos.append(impacto)
        riesgos = ", ".join(f"t={t}: {h:.3f}" for t, h in tabla.select("t", "riesgo").iter_rows())
        log.info("H3 %s: q̂ = %.3f; riesgo de salir por semana: %s", estado, q, riesgos)
    riesgo = pl.concat(tablas).select("estado", pl.exclude("estado"))
    return resultados, riesgo, pl.concat(impactos)


def impacto_semi_markov(riesgo: pl.DataFrame) -> pl.DataFrame:
    """Semanas esperadas en una racha recién iniciada: riesgo por duración contra constante.

    Con riesgo por duración h_t, P(seguir en el estado tras t pasos) = Π_{u≤t} (1 − h_u);
    con el riesgo constante q̂, ajustado a las mismas rachas, es (1 − q̂)^t, que
    es lo que supone una cadena de Markov. El último renglón de la tabla de
    riesgo vale para todas las duraciones mayores. Se evalúa en los horizontes
    de la póliza (actuarial.HORIZONTES).
    """
    filas = []
    for (estado,), tabla in riesgo.group_by("estado", maintain_order=True):
        h = tabla.sort("t")["riesgo"].to_numpy()
        q = float(tabla["riesgo_geometrico"][0])
        for horizonte in actuarial.HORIZONTES:
            por_duracion = np.cumprod(1 - h[np.minimum(np.arange(horizonte), len(h) - 1)]).sum()
            constante = ((1 - q) ** np.arange(1, horizonte + 1)).sum()
            filas.append(
                {
                    "estado": estado,
                    "horizonte": horizonte,
                    "semanas_por_duracion": float(por_duracion),
                    "semanas_constante": float(constante),
                    "diferencia": float(constante / por_duracion - 1),
                }
            )
    return pl.DataFrame(filas)


def h4_propension(estados: pl.DataFrame, config: Config) -> list[dict[str, object]]:
    """¿Hay jugadores más propensos que otros de su misma posición, o todo es azar?"""
    jugadores = ajuste.lesiones_por_jugador(estados, config)
    salida = []
    for (grupo,), datos in jugadores.group_by("grupo", maintain_order=True):
        n = datos["lesiones"].to_numpy().astype(float)
        e = datos["exposicion"].to_numpy().astype(float)
        d, gl, p_d = poisson.prueba_dispersion(n, e)
        lr, p_lr, (a, _) = poisson.prueba_poisson_vs_binomial_negativa(n, e)
        detalle = f"{grupo} ({datos.height:,} jugadores)"
        salida.append(resultado("H4", f"dispersión {detalle}", d, gl, p_d, d / gl, "D / gl"))
        salida.append(
            resultado("H4", f"Poisson vs BN {detalle}", lr, 1, p_lr, 1 / np.sqrt(a), "CV")
        )
    return sorted(salida, key=lambda fila: str(fila["detalle"]))


def h6_covariables(
    estados: pl.DataFrame, covariables: pl.DataFrame, config: Config
) -> list[dict[str, object]]:
    """¿La propensión de H4 persiste después de controlar edad, rol previo y novato?

    Primero, si las pendientes de M3x son 0 (entonces M3x es M3). Después, por
    grupo, si a_g = ∞: que no quede variación entre jugadores una vez que se
    conocen su edad y su rol. La nula vuelve a ajustar β y las otras a.
    """
    datos = m3x.preparar(m3x.jugador_temporadas(estados, covariables, config))
    completo, base = m3x.ajustar(datos)
    previas = m3x.previas(datos, completo, base)
    g2 = 2 * (completo.log_verosimilitud - base.log_verosimilitud)
    gl = len(m3x.PENDIENTES)
    salida = [
        resultado(
            "H6",
            "pendientes de edad, rol previo y novato",
            g2,
            gl,
            float(chi2.sf(g2, gl)),
            m3x.varianza_explicada_total(previas),
            VARIANZA_EXPLICADA,
        )
    ]
    for g, (grupo, jugadores) in enumerate(previas.select("grupo", "jugadores").iter_rows()):
        nula = regresion.ajustar(datos.panel, sin_fragilidad={g})
        lr = max(0.0, 2 * (completo.log_verosimilitud - nula.log_verosimilitud))
        detalle = f"fragilidad con edad y rol {grupo} ({jugadores:,} jugadores)"
        cv = 1 / np.sqrt(completo.a[g])
        salida.append(resultado("H6", detalle, lr, 1, poisson.valor_p_frontera(lr), cv, "CV"))
    return salida


def ejecutar(config: Config) -> None:
    estados = ajuste.entrenamiento(config)
    covariables = pl.read_parquet(config.rutas.procesados / "covariables.parquet")
    h3, riesgo, semi = h3_permanencias(estados, config)
    tabla = pl.DataFrame(
        [
            *h1_orden(estados, config),
            *h2_homogeneidad(estados, config),
            *h3,
            *h4_propension(estados, config),
            *h6_covariables(estados, covariables, config),
        ]
    )
    procesados = config.rutas.procesados
    tabla.write_parquet(procesados / "hipotesis.parquet")
    riesgo.write_parquet(procesados / "riesgo_permanencia.parquet")
    semi.write_parquet(procesados / "semi_markov.parquet")
    with pl.Config(tbl_rows=40, tbl_width_chars=160, fmt_str_lengths=40):
        log.info("resultados:\n%s", tabla.drop("medida_efecto"))
