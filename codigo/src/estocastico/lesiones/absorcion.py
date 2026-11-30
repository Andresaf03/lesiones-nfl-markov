"""Análisis de cadenas absorbentes por posición (parte de la etapa `actuarial`).

Con la matriz de cada grupo (M2) y la de la liga (M1) se calculan estas medidas:
    regreso_i          semanas de partido esperadas para volver a S desde i ∈ {L, F, R},
                       entre quienes siguen en el roster (análisis de primer paso,
                       m = (I − P_{−S,−S})^{-1} 1, sobre la cadena sin X)
    vuelve_desde_R     P(volver a S en `horizonte` partidos empezando en R, sin salir del roster)
    reserva_temporada  P(llegar a R en una temporada de `horizonte` partidos empezando en S)
    vida_roster        semanas de partido esperadas en el roster antes de salir (X),
                       empezando en S: t = N 1 con N = (I − Q)^{-1}, la matriz fundamental
"Sin X" es la cadena con la columna X quitada y cada fila renormalizada: en cada
paso se condiciona a no salir en ese paso. Con salidas de 1% a 3% por semana es
muy cercano a condicionar a no salir nunca. La cadena no modela la pretemporada,
así que las semanas pueden cruzar temporadas como si fueran consecutivas. Para
M2 la incertidumbre sale de muestrear P_g del posterior Dirichlet; M1 es una
estimación puntual.

Salida: datos/procesados/analisis_cadena.parquet con grupo, medida, media, inf90, sup90.
"""

from __future__ import annotations

import logging

import numpy as np
import polars as pl

from estocastico.config import Config
from estocastico.lesiones import ajuste
from estocastico.nucleo import Matriz, bayes, markov

log = logging.getLogger(__name__)

LIGA = "Liga (M1)"


def medidas(P: Matriz, horizonte: int, config: Config) -> dict[str, float]:
    """Regreso a S desde L, F y R, P(volver desde R), P(R en una temporada) y vida en el roster."""
    e = config.estados
    transitorios = list(e.indices(e.transitorios))
    absorbentes = list(e.indices(e.absorbentes))
    sano = e.indice("S")
    # Primer paso entre quienes siguen en el roster: sin X, sobre los estados transitorios.
    sin_salida = markov.condicionar_sin(P, e.indice("X"))[np.ix_(transitorios, transitorios)]
    regreso = markov.tiempos_primer_paso(sin_salida, destino=transitorios.index(sano))
    Q, _ = markov.descomponer_absorbente(P, transitorios, absorbentes)
    vida = markov.tiempo_esperado_absorcion(markov.matriz_fundamental(Q))
    resultado = {
        f"regreso_{estado}": float(regreso[transitorios.index(e.indice(estado))])
        for estado in ("L", "F", "R")
    }
    # El regreso desde R es un promedio largo; esta probabilidad dice qué fracción
    # vuelve en `horizonte` partidos, lo que dura una temporada. Quien entra a media
    # temporada tiene menos partidos, así que dentro de la misma temporada vuelven menos.
    resultado["vuelve_desde_R"] = markov.prob_alcanzar(
        markov.condicionar_sin(P, e.indice("X")), e.indice("R"), sano, horizonte
    )
    resultado["reserva_temporada"] = markov.prob_alcanzar(P, sano, e.indice("R"), horizonte)
    resultado["vida_roster"] = float(vida[transitorios.index(sano)])
    return resultado


def por_grupo(
    alphas: dict[str, Matriz], horizonte: int, rng: np.random.Generator, config: Config
) -> pl.DataFrame:
    absorbentes = list(config.estados.indices(config.estados.absorbentes))
    filas = []
    for grupo, alpha in alphas.items():
        muestras = bayes.muestrear_matrices(alpha, absorbentes, config.n_muestras_posterior, rng)
        valores = [medidas(P, horizonte, config) for P in muestras]
        for medida in valores[0]:
            serie = np.array([v[medida] for v in valores])
            inferior, superior = np.quantile(serie, config.cuantiles_intervalo)
            filas.append(
                {
                    "grupo": grupo,
                    "medida": medida,
                    "media": float(serie.mean()),
                    "inf90": float(inferior),
                    "sup90": float(superior),
                }
            )
    return pl.DataFrame(filas)


def de_liga(P: Matriz, horizonte: int, config: Config) -> pl.DataFrame:
    return pl.DataFrame(
        [
            {"grupo": LIGA, "medida": medida, "media": valor, "inf90": None, "sup90": None}
            for medida, valor in medidas(P, horizonte, config).items()
        ],
        schema={
            "grupo": pl.String,
            "medida": pl.String,
            "media": pl.Float64,
            "inf90": pl.Float64,
            "sup90": pl.Float64,
        },
    )


def ejecutar(config: Config, horizonte: int, rng: np.random.Generator) -> None:
    tabla = pl.concat(
        [
            de_liga(ajuste.cargar_m1(config), horizonte, config),
            por_grupo(ajuste.cargar_alphas(config), horizonte, rng, config),
        ]
    )
    tabla.write_parquet(config.rutas.procesados / "analisis_cadena.parquet")
    with pl.Config(tbl_rows=60, tbl_width_chars=140, tbl_hide_dataframe_shape=True):
        log.info(
            "análisis de la cadena (media):\n%s",
            tabla.pivot(on="medida", index="grupo", values="media"),
        )
