"""Etapa `actuarial`: semanas esperadas disponibles y prima del seguro de salario.

La póliza se compra antes de un partido, con el jugador en el estado i, y paga
el salario de cada uno de los h partidos siguientes en que esté fuera (F) o en
reserva por lesión (R). Las semanas en X no pagan: el seguro cubre lesión, no
salida de la liga. Con P la matriz del jugador:
    disponibles  D_i = Σ_{k=1}^{h} Σ_{j∈{S,L}} (P^k)[i, j]
    cubiertas    C_i = Σ_{k=1}^{h} Σ_{j∈{F,R}} (P^k)[i, j]
    prima pura   π_i = (salario / partidos) · C_i
La P del jugador es la de su grupo (M2) con la fila S ajustada por su
fragilidad (M3): S → L, F, R se multiplican por f = λ_j / (a_g / b_g) y S → S
absorbe la diferencia. La incertidumbre sale de muestrear P_g ~ Dirichlet y
λ_j ~ Gamma a la vez; la prima con recargo es el percentil
config.percentil_recargo de esas muestras.

Se queda en Markov porque, aunque H3 rechaza la falta de memoria, usar el
riesgo por duración cambia las semanas esperadas de una racha en 5% o menos
(semi_markov.parquet).

Salidas en datos/procesados/:
    semanas_esperadas.parquet  grupo, estado_inicial, horizonte, media e IC90 de
                               disponibles, cubiertas y fuera de la liga
    primas.parquet             jugadores de ejemplo: salario, fragilidad, prima
    semi_markov.parquet        estado, horizonte, semanas de racha con riesgo
                               por duración y con riesgo constante
    analisis_cadena.parquet    primer paso, P(R) y matriz fundamental por grupo
                               (lesiones.absorcion)
"""

from __future__ import annotations

import logging

import numpy as np
import polars as pl

from estocastico.config import Config
from estocastico.lesiones import absorcion, ajuste
from estocastico.nucleo import Matriz, Vector, bayes

log = logging.getLogger(__name__)

HORIZONTES = (4, 8, 17)
TEMPORADA = 17  # partidos de una temporada desde 2021
DISPONIBLES, CUBIERTOS, FUERA = ("S", "L"), ("F", "R"), ("X",)
LESION = ("L", "F", "R")
# Jugadores de ejemplo: con historial suficiente y contrato de estrella.
EXPOSICION_MINIMA = 50
SALARIO_ESTRELLA = 20.0  # millones de dólares por año (APY)


def con_fragilidad(P: np.ndarray, f: Vector, config: Config) -> np.ndarray:
    """Copia de P (n, m, m) con la fila S ajustada por la fragilidad f (n,)."""
    s = config.estados.indice("S")
    lesion = list(config.estados.indices(LESION))
    ajustada = P.copy()
    ajustada[:, s, lesion] = P[:, s, lesion] * f[:, None]
    resto = ajustada[:, s].sum(axis=1) - ajustada[:, s, s]
    if (resto > 1).any():
        raise ValueError("la fragilidad deja la probabilidad de seguir sano por debajo de 0")
    ajustada[:, s, s] = 1 - resto
    return ajustada


def semanas(P: np.ndarray, inicio: int, horizonte: int, config: Config) -> dict[str, Vector]:
    """Semanas esperadas disponibles, cubiertas y fuera de la liga para cada P (n, m, m)."""
    distribucion = np.zeros(P.shape[:2])
    distribucion[:, inicio] = 1.0
    ocupacion = np.zeros(P.shape[:2])
    for _ in range(horizonte):
        distribucion = np.einsum("nm,nmk->nk", distribucion, P)
        ocupacion += distribucion
    columnas = {
        "disponibles": DISPONIBLES,
        "cubiertas": CUBIERTOS,
        "fuera": FUERA,
    }
    return {
        nombre: ocupacion[:, list(config.estados.indices(estados))].sum(axis=1)
        for nombre, estados in columnas.items()
    }


def resumen(valores: Vector, prefijo: str) -> dict[str, float]:
    return {
        f"{prefijo}_media": float(valores.mean()),
        f"{prefijo}_inf90": float(np.quantile(valores, 0.05)),
        f"{prefijo}_sup90": float(np.quantile(valores, 0.95)),
    }


def muestras_grupo(alpha: Matriz, n: int, rng: np.random.Generator, config: Config) -> np.ndarray:
    absorbentes = list(config.estados.indices(config.estados.absorbentes))
    return bayes.muestrear_matrices(alpha, absorbentes, n, rng)


def tabla_semanas(
    alphas: dict[str, Matriz], rng: np.random.Generator, config: Config
) -> pl.DataFrame:
    """Jugador típico (fragilidad 1) de cada grupo, por estado inicial y horizonte."""
    filas = []
    for grupo, alpha in alphas.items():
        P = muestras_grupo(alpha, config.n_muestras_posterior, rng, config)
        for estado in config.estados.transitorios:
            for h in HORIZONTES:
                resultado = semanas(P, config.estados.indice(estado), h, config)
                fila = {"grupo": grupo, "estado_inicial": estado, "horizonte": h}
                for nombre, valores in resultado.items():
                    fila |= resumen(valores, nombre)
                filas.append(fila)
    return pl.DataFrame(filas).with_columns(
        (pl.col("cubiertas_media") / pl.col("horizonte")).alias("tasa_prima")
    )


def contratos_vigentes(config: Config) -> pl.DataFrame:
    """Último contrato de cada jugador: nombre y salario anual promedio (millones)."""
    return (
        pl.read_parquet(config.rutas.crudos / "contracts.parquet")
        .filter(pl.col("gsis_id").is_not_null(), pl.col("apy") > 0)
        .sort("gsis_id", "year_signed", "apy", descending=[False, True, True])
        .unique("gsis_id", keep="first", maintain_order=True)
        .select("gsis_id", pl.col("player").alias("nombre"), pl.col("apy").alias("salario"))
    )


def elegir_ejemplos(fragilidad: pl.DataFrame, contratos: pl.DataFrame) -> pl.DataFrame:
    """Cuatro perfiles por regla fija.

    Estrella más frágil, estrella más durable, QB mejor pagado y RB mejor pagado.
    """
    base = fragilidad.join(contratos, on="gsis_id").filter(
        pl.col("exposicion") >= EXPOSICION_MINIMA
    )
    estrellas = base.filter(pl.col("salario") >= SALARIO_ESTRELLA)
    perfiles = [
        ("estrella más frágil", estrellas.sort("fragilidad", descending=True)),
        ("estrella más durable", estrellas.sort("fragilidad")),
        ("QB mejor pagado", base.filter(pl.col("grupo") == "QB").sort("salario", descending=True)),
        ("RB mejor pagado", base.filter(pl.col("grupo") == "RB").sort("salario", descending=True)),
    ]
    elegidos: list[pl.DataFrame] = []
    for perfil, candidatos in perfiles:
        usados = {fila["gsis_id"] for tabla in elegidos for fila in tabla.iter_rows(named=True)}
        libres = candidatos.filter(~pl.col("gsis_id").is_in(list(usados)))
        if libres.height:
            elegidos.append(libres.head(1).with_columns(pl.lit(perfil).alias("perfil")))
    return pl.concat(elegidos)


def prima_jugador(
    jugador: dict[str, object],
    alpha: Matriz,
    previa: dict[str, float],
    rng: np.random.Generator,
    config: Config,
) -> dict[str, object]:
    """Distribución de la prima de una temporada, comprada sano antes de la semana 1."""
    n = config.n_muestras_posterior
    P = muestras_grupo(alpha, n, rng, config)
    a_post, b_post = jugador["a_post"], jugador["b_post"]
    f = rng.gamma(a_post, 1 / b_post, size=n) / (previa["a"] / previa["b"])
    resultado = semanas(con_fragilidad(P, f, config), config.estados.indice("S"), TEMPORADA, config)
    pago_por_partido = float(jugador["salario"]) / TEMPORADA
    primas = resultado["cubiertas"] * pago_por_partido
    return {
        "perfil": jugador["perfil"],
        "nombre": jugador["nombre"],
        "grupo": jugador["grupo"],
        "salario": jugador["salario"],
        "exposicion": jugador["exposicion"],
        "lesiones": jugador["lesiones"],
        "fragilidad": jugador["fragilidad"],
        **resumen(resultado["cubiertas"], "cubiertas"),
        "prima_pura": float(primas.mean()),
        "prima_recargada": float(np.quantile(primas, config.percentil_recargo)),
        "tasa_prima": float(primas.mean() / float(jugador["salario"])),
    }


def impacto_semi_markov(riesgo: pl.DataFrame) -> pl.DataFrame:
    """Semanas esperadas en una racha recién iniciada: riesgo por duración contra constante.

    Con riesgo por duración h_t, P(seguir en el estado tras t pasos) = Π_{u≤t} (1 − h_u);
    con el riesgo constante q̂ de Markov es (1 − q̂)^t. El último renglón de la
    tabla de riesgo vale para todas las duraciones mayores.
    """
    filas = []
    for (estado,), tabla in riesgo.group_by("estado", maintain_order=True):
        h = tabla.sort("t")["riesgo"].to_numpy()
        q = float(tabla["riesgo_geometrico"][0])
        for horizonte in HORIZONTES:
            por_duracion = np.cumprod(1 - h[np.minimum(np.arange(horizonte), len(h) - 1)]).sum()
            constante = ((1 - q) ** np.arange(1, horizonte + 1)).sum()
            filas.append(
                {
                    "estado": estado,
                    "horizonte": horizonte,
                    "semanas_por_duracion": float(por_duracion),
                    "semanas_markov": float(constante),
                    "diferencia": float(constante / por_duracion - 1),
                }
            )
    return pl.DataFrame(filas)


def ejecutar(config: Config) -> None:
    procesados = config.rutas.procesados
    rng = np.random.default_rng(config.semilla)
    alphas = ajuste.cargar_alphas(config)

    semi = impacto_semi_markov(pl.read_parquet(procesados / "riesgo_permanencia.parquet"))
    semi.write_parquet(procesados / "semi_markov.parquet")
    peor = semi.sort(pl.col("diferencia").abs(), descending=True).row(0, named=True)
    log.info(
        "Markov contra riesgo por duración: la mayor diferencia en semanas de racha es %+.1f%% "
        "(estado %s, horizonte %d)",
        100 * peor["diferencia"],
        peor["estado"],
        peor["horizonte"],
    )

    tabla = tabla_semanas(alphas, rng, config)
    tabla.write_parquet(procesados / "semanas_esperadas.parquet")
    temporada = tabla.filter(pl.col("estado_inicial") == "S", pl.col("horizonte") == TEMPORADA)
    for fila in temporada.sort("tasa_prima", descending=True).iter_rows(named=True):
        log.info(
            "%s sano, temporada de %d partidos: %.1f disponibles, %.2f cubiertas"
            " (IC90 %.2f a %.2f), prima pura %.1f%% del salario",
            fila["grupo"].ljust(4),
            TEMPORADA,
            fila["disponibles_media"],
            fila["cubiertas_media"],
            fila["cubiertas_inf90"],
            fila["cubiertas_sup90"],
            100 * fila["tasa_prima"],
        )

    fragilidad = pl.read_parquet(procesados / "m3_fragilidad.parquet")
    previas = {
        fila["grupo"]: fila
        for fila in pl.read_parquet(procesados / "m3_previas.parquet").iter_rows(named=True)
    }
    ejemplos = elegir_ejemplos(fragilidad, contratos_vigentes(config))
    primas = pl.DataFrame(
        [
            prima_jugador(jugador, alphas[jugador["grupo"]], previas[jugador["grupo"]], rng, config)
            for jugador in ejemplos.iter_rows(named=True)
        ]
    )
    primas.write_parquet(procesados / "primas.parquet")
    with pl.Config(tbl_width_chars=200, tbl_cols=12, tbl_hide_dataframe_shape=True):
        log.info(
            "primas de una temporada (millones de dólares):\n%s",
            primas.select(
                "perfil",
                "nombre",
                "grupo",
                "salario",
                "fragilidad",
                "cubiertas_media",
                "prima_pura",
                "prima_recargada",
                "tasa_prima",
            ),
        )
    absorcion.ejecutar(config, TEMPORADA, rng)
