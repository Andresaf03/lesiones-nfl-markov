"""Conteos Poisson, sobredispersión y tiempos sin memoria.

Dispersión     con tasa común λ̂ = Σn / Σe,
               D = Σ (n_j − λ̂ e_j)² / (λ̂ e_j) ~ χ²_{m−1} bajo Poisson.
Poisson vs BN  razón de verosimilitud con el parámetro en la frontera;
               valor p con la mezcla ½χ²_0 + ½χ²_1.
Permanencias   en una cadena de Markov la permanencia en i es
               Geométrica(1 − p_ii): el análogo discreto de la exponencial
               del proceso de Poisson. Su riesgo de salir es constante (sin
               memoria); si el riesgo cambia con la duración, la cadena no es
               de Markov en ese estado.
"""

from __future__ import annotations

import numpy as np
import polars as pl
from scipy.special import gammaln, xlogy
from scipy.stats import chi2

from estocastico.nucleo import Vector, bayes


def prueba_dispersion(conteos: Vector, exposiciones: Vector) -> tuple[float, int, float]:
    """H4: ¿los conteos varían más de lo que permite una tasa común?

    Con λ̂ = Σn / Σe, D = Σ (n_j − λ̂ e_j)² / (λ̂ e_j) ~ χ²(m − 1) bajo Poisson.
    D / gl cerca de 1 es Poisson puro; mayor que 1 es sobredispersión.
    Devuelve (D, gl, valor p).
    """
    bayes.validar_conteos(conteos, exposiciones)
    esperado = conteos.sum() / exposiciones.sum() * exposiciones
    d = float(((conteos - esperado) ** 2 / esperado).sum())
    gl = len(conteos) - 1
    return d, gl, float(chi2.sf(d, gl))


def log_verosimilitud_poisson(conteos: Vector, exposiciones: Vector, tasa: float) -> float:
    media = tasa * exposiciones
    return float((xlogy(conteos, media) - media - gammaln(conteos + 1)).sum())


def prueba_poisson_vs_binomial_negativa(
    conteos: Vector, exposiciones: Vector
) -> tuple[float, float, tuple[float, float]]:
    """H4: razón de verosimilitud de la tasa común (Poisson) contra la Gamma-Poisson.

    Bajo H0 la varianza de la Gamma es 0, en la frontera del espacio, así que el
    valor p usa la mezcla ½χ²_0 + ½χ²_1 (Self y Liang, 1987).
    Devuelve (estadístico, valor p, (a, b) de la Gamma ajustada).
    """
    a, b = bayes.ajustar_gamma(conteos, exposiciones)
    poisson = log_verosimilitud_poisson(conteos, exposiciones, conteos.sum() / exposiciones.sum())
    mezcla = bayes.log_verosimilitud_gamma_poisson(conteos, exposiciones, a, b)
    estadistico = max(0.0, 2 * (mezcla - poisson))
    return estadistico, valor_p_frontera(estadistico), (a, b)


def valor_p_frontera(estadistico: float) -> float:
    """Valor p de una razón de verosimilitud con un parámetro en la frontera: ½χ²_0 + ½χ²_1.

    La masa ½ en χ²_0 está en el 0: con estadístico 0 el valor p es 1, no ½.
    """
    return 1.0 if estadistico == 0 else float(0.5 * chi2.sf(estadistico, 1))


def permanencias(
    secuencias: pl.DataFrame,
    estado_objetivo: str,
    *,
    unidad: str = "unidad",
    paso: str = "paso",
    estado: str = "estado",
) -> pl.DataFrame:
    """Rachas maximales en `estado_objetivo`: columnas unidad, inicio, longitud, completa.

    `longitud` cuenta los pasos en el estado; `completa` dice si se observa la
    salida. Una racha que llega al último paso de la unidad está censurada. Las
    rachas que empiezan en el primer paso de la unidad se descartan: ya venían
    de antes y no se conoce cuándo empezaron (truncamiento por la izquierda).
    """
    ordenado = secuencias.sort(unidad, paso).with_columns(
        (pl.col(estado) != pl.col(estado).shift(1).over(unidad))
        .fill_null(True)
        .cum_sum()
        .over(unidad)
        .alias("_racha"),
        pl.col(paso).min().over(unidad).alias("_primero"),
        pl.col(paso).max().over(unidad).alias("_ultimo"),
    )
    return (
        ordenado.filter(pl.col(estado) == estado_objetivo)
        .group_by(unidad, "_racha")
        .agg(
            pl.col(paso).min().alias("inicio"),
            pl.col(paso).max().alias("fin"),
            pl.len().alias("longitud"),
            pl.col("_primero").first(),
            pl.col("_ultimo").first(),
        )
        .filter(pl.col("inicio") > pl.col("_primero"))
        .select(unidad, "inicio", "longitud", (pl.col("fin") < pl.col("_ultimo")).alias("completa"))
        .sort(unidad, "inicio")
    )


def tabla_riesgo(rachas: pl.DataFrame, max_duracion: int) -> pl.DataFrame:
    """Riesgo discreto de salir tras t pasos: h_t = salidas_t / en_riesgo_t.

    Una racha completa de longitud L aporta transiciones observadas en
    t = 1..L y sale en t = L; una censurada de longitud L solo se vio quedarse
    en t = 1..L−1. El renglón t = max_duracion junta todas las duraciones
    ≥ max_duracion (en riesgo = pasos observados desde ahí).
    """
    if max_duracion < 2:
        raise ValueError("max_duracion debe ser al menos 2")
    # Entero con signo: `pl.len()` da u32 y restar desbordaría en vez de dar negativos.
    longitud = rachas["longitud"].to_numpy().astype(np.int64)
    completa = rachas["completa"].to_numpy().astype(bool)
    observadas = np.where(completa, longitud, longitud - 1)
    filas = []
    for t in range(1, max_duracion):
        filas.append((t, int((observadas >= t).sum()), int((completa & (longitud == t)).sum())))
    filas.append(
        (
            max_duracion,
            int(np.clip(observadas - (max_duracion - 1), 0, None).sum()),
            int((completa & (longitud >= max_duracion)).sum()),
        )
    )
    tabla = pl.DataFrame(filas, schema=["t", "en_riesgo", "salidas"], orient="row")
    return tabla.with_columns((pl.col("salidas") / pl.col("en_riesgo")).alias("riesgo"))


def prueba_geometrica(tabla: pl.DataFrame) -> tuple[float, int, float, float]:
    """H3: ¿el riesgo de salir es constante (permanencia geométrica, sin memoria)?

    Razón de verosimilitud del riesgo constante q̂ = Σ salidas / Σ en riesgo
    contra un riesgo libre por duración:
        G² = 2 Σ_t [d_t log(h_t / q̂) + (r_t − d_t) log((1 − h_t) / (1 − q̂))]
    con gl = (renglones con riesgo) − 1. Devuelve (G², gl, valor p, q̂).
    """
    vigentes = tabla.filter(pl.col("en_riesgo") > 0)
    en_riesgo = vigentes["en_riesgo"].to_numpy().astype(float)
    salidas = vigentes["salidas"].to_numpy().astype(float)
    q = salidas.sum() / en_riesgo.sum()
    if not 0 < q < 1:
        raise ValueError(f"el riesgo constante q̂ = {q} no deja nada que probar")
    h = salidas / en_riesgo
    quedan = en_riesgo - salidas
    g2 = 2 * float((xlogy(salidas, h / q) + xlogy(quedan, (1 - h) / (1 - q))).sum())
    gl = len(vigentes) - 1
    return g2, gl, float(chi2.sf(g2, gl)) if gl > 0 else float("nan"), float(q)
