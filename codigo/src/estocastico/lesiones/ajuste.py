"""Etapa `ajustar`: M1 agrupado, M2 por posición y M3 fragilidad.

    M1  P̂ por máxima verosimilitud con todas las transiciones de entrenamiento.
    M2  por grupo de posición g, cada fila i ~ Dirichlet(κ·p̂_liga,i + n_g,i);
        κ por Bayes empírico (nucleo.bayes.estimar_kappa).
    M3  lesiones por jugador N_j ~ Poisson(λ_j e_j), λ_j ~ Gamma(a_g, b_g);
        posterior Gamma(a_g + n_j, b_g + e_j). Una lesión es una transición
        S → {L, F, R}; la exposición e_j son semanas en S.

Salidas en datos/procesados/: m1_P.parquet, m2_alpha.parquet, m3_gamma.parquet
"""

from __future__ import annotations

import polars as pl

from estocastico.config import Config
from estocastico.nucleo import Matriz


def ajustar_m1(estados: pl.DataFrame, config: Config) -> Matriz:
    raise NotImplementedError("F2: M1 agrupado")


def ajustar_m2(estados: pl.DataFrame, p_liga: Matriz, config: Config) -> dict[str, Matriz]:
    """α posterior por grupo de posición."""
    raise NotImplementedError("F2: M2 por posición")


def ajustar_m3(estados: pl.DataFrame, config: Config) -> pl.DataFrame:
    """Una fila por jugador: grupo, n_lesiones, exposicion, a_post, b_post."""
    raise NotImplementedError("F3: M3 fragilidad")


def ejecutar(config: Config) -> None:
    raise NotImplementedError("F2: ajustar M1, M2 y M3 con temporadas de entrenamiento")
