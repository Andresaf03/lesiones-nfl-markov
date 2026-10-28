"""Conteos Poisson, sobredispersión y tiempos sin memoria.

Dispersión     con tasa común λ̂ = Σn / Σe,
               D = Σ (n_j − λ̂ e_j)² / (λ̂ e_j) ~ χ²_{m−1} bajo Poisson.
Poisson vs BN  razón de verosimilitud con el parámetro en la frontera;
               valor p con la mezcla ½χ²_0 + ½χ²_1.
Permanencias   en una cadena de Markov la permanencia en i es
               Geométrica(1 − p_ii): el análogo discreto de la exponencial
               del proceso de Poisson (sin memoria).
"""

from __future__ import annotations

import polars as pl

from estocastico.nucleo import Vector


def prueba_dispersion(conteos: Vector, exposiciones: Vector) -> tuple[float, int, float]:
    """H4: índice de dispersión. Devuelve (D, gl, valor p)."""
    raise NotImplementedError("F3: prueba de dispersión")


def prueba_poisson_vs_binomial_negativa(
    conteos: Vector, exposiciones: Vector
) -> tuple[float, float]:
    """H4: razón de verosimilitud Poisson contra Gamma-Poisson. Devuelve (estadístico, p)."""
    raise NotImplementedError("F3: Poisson contra binomial negativa")


def permanencias(
    secuencias: pl.DataFrame,
    estado_objetivo: str,
    *,
    unidad: str = "unidad",
    paso: str = "paso",
    estado: str = "estado",
) -> pl.DataFrame:
    """Rachas consecutivas en `estado_objetivo`: columnas `longitud` y `censurada`.

    Una racha que llega al último paso observado de la unidad está censurada.
    """
    raise NotImplementedError("F2: rachas de permanencia")


def prueba_geometrica(longitudes: Vector, censuradas: Vector) -> tuple[float, int, float]:
    """H3: bondad de ajuste geométrica con censura a la derecha. Devuelve (χ², gl, p)."""
    raise NotImplementedError("F2: prueba geométrica")
