"""Etapa `hipotesis`: H1 a H4 (H5 vive en `validacion`).

    H1  Markov de orden 1 contra orden 2       nucleo.markov.razon_verosimilitud_orden
    H2  homogeneidad: semanas 1-9 contra 10+   nucleo.markov.homogeneidad_por_fila
    H3  permanencias geométricas por estado    nucleo.poisson.prueba_geometrica
    H4  propensión individual, por grupo       nucleo.poisson.prueba_dispersion y
                                               prueba_poisson_vs_binomial_negativa

Con más de 180 mil transiciones casi cualquier diferencia es significativa, así
que cada prueba reporta también el tamaño del efecto:
    H1, H2  G² / 2n: log-verosimilitud ganada por transición (nats). Cerca de
            0 significa que el modelo más complejo apenas predice mejor.
    H3      máx |h_t − q̂|: cuánto se aleja el riesgo por duración del riesgo
            constante de la geométrica.
    H4      D / gl (índice de dispersión; 1 es Poisson puro) y CV = 1/√a, la
            variación relativa de la tasa de lesión entre jugadores del grupo.

Salidas en datos/procesados/:
    hipotesis.parquet           hipotesis, detalle, estadistico, gl, valor_p,
                                rechaza, efecto, medida_efecto
    riesgo_permanencia.parquet  estado, t, en_riesgo, salidas, riesgo,
                                riesgo_geometrico
"""

from __future__ import annotations

import logging

import numpy as np
import polars as pl

from estocastico.config import Config
from estocastico.lesiones import ajuste
from estocastico.nucleo import markov, poisson

log = logging.getLogger(__name__)

ALFA = 0.05
SEMANA_CORTE = 10  # H2: semanas 1 a 9 contra 10 en adelante
MAX_DURACION = 8  # H3: las duraciones de 8 semanas o más se juntan
MIN_OBSERVACIONES = 200  # H1: mínimo para mostrar una probabilidad condicional
NATS = "nats por transición"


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
) -> tuple[list[dict[str, object]], pl.DataFrame]:
    """¿El riesgo de salir de cada estado es constante sin importar cuánto lleva ahí?"""
    resultados, tablas = [], []
    for estado in config.estados.transitorios:
        rachas = poisson.permanencias(estados, estado, unidad="cadena")
        tabla = poisson.tabla_riesgo(rachas, MAX_DURACION)
        g2, gl, p, q = poisson.prueba_geometrica(tabla)
        efecto = float((tabla["riesgo"] - q).abs().max())
        detalle = f"permanencia en {estado} ({rachas.height:,} rachas)"
        resultados.append(resultado("H3", detalle, g2, gl, p, efecto, "máx |h_t − q̂|"))
        tablas.append(
            tabla.with_columns(pl.lit(estado).alias("estado"), pl.lit(q).alias("riesgo_geometrico"))
        )
        riesgos = ", ".join(f"t={t}: {h:.3f}" for t, h in tabla.select("t", "riesgo").iter_rows())
        log.info("H3 %s: q̂ = %.3f; riesgo de salir por semana: %s", estado, q, riesgos)
    return resultados, pl.concat(tablas).select("estado", pl.exclude("estado"))


def h4_propension(estados: pl.DataFrame) -> list[dict[str, object]]:
    """¿Hay jugadores más propensos que otros de su misma posición, o todo es azar?"""
    jugadores = ajuste.lesiones_por_jugador(estados)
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


def ejecutar(config: Config) -> None:
    estados = ajuste.entrenamiento(config)
    h3, riesgo = h3_permanencias(estados, config)
    tabla = pl.DataFrame(
        [
            *h1_orden(estados, config),
            *h2_homogeneidad(estados, config),
            *h3,
            *h4_propension(estados),
        ]
    )
    procesados = config.rutas.procesados
    tabla.write_parquet(procesados / "hipotesis.parquet")
    riesgo.write_parquet(procesados / "riesgo_permanencia.parquet")
    with pl.Config(tbl_rows=40, tbl_width_chars=160, fmt_str_lengths=40):
        log.info("resultados:\n%s", tabla.drop("medida_efecto"))
