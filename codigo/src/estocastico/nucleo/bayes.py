"""Actualizaciones conjugadas: Dirichlet-multinomial y Gamma-Poisson.

Credibilidad: con previa Dirichlet(κ·p_ref) en una fila con n observaciones,
la media posterior es Z·p̂ + (1 − Z)·p_ref con Z = n / (n + κ), que es la
fórmula de credibilidad de Bühlmann (1967). κ grande confía en la referencia;
κ chico confía en los datos del grupo.

Gamma-Poisson: si N ~ Poisson(λ e) y λ ~ Gamma(a, b), entonces
λ | N = n ~ Gamma(a + n, b + e) y la predictiva de N es binomial negativa
(Greenwood y Yule, 1920).
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from estocastico.nucleo import Matriz, Vector


def previa_credibilidad(p_referencia: Matriz, kappa: float) -> Matriz:
    """α = κ · p_ref, fila por fila."""
    raise NotImplementedError("F2: previa de credibilidad")


def posterior_dirichlet(alpha_previa: Matriz, conteos: Matriz) -> Matriz:
    """α_post = α_previa + n, fila por fila (devuelve una matriz nueva)."""
    raise NotImplementedError("F2: posterior Dirichlet")


def media_dirichlet(alpha: Matriz) -> Matriz:
    """E[p_ij] = α_ij / Σ_k α_ik."""
    raise NotImplementedError("F2: media Dirichlet")


def factor_credibilidad(n: float, kappa: float) -> float:
    """Z = n / (n + κ)."""
    raise NotImplementedError("F2: factor de credibilidad")


def estimar_kappa(conteos_por_grupo: Sequence[Matriz], p_referencia: Matriz) -> float:
    """κ por Bayes empírico: maximiza la verosimilitud marginal Dirichlet-multinomial."""
    raise NotImplementedError("F2: κ por Bayes empírico")


def muestrear_matrices(
    alpha: Matriz, absorbentes: Sequence[int], n: int, rng: np.random.Generator
) -> np.ndarray:
    """n matrices de transición del posterior; forma (n, m, m).

    Las filas absorbentes quedan fijas en el vector canónico e_a.
    """
    raise NotImplementedError("F3: muestras del posterior")


def posterior_gamma(a: float, b: float, conteo: float, exposicion: float) -> tuple[float, float]:
    """(a + n, b + e)."""
    raise NotImplementedError("F3: posterior Gamma")


def ajustar_gamma_momentos(conteos: Vector, exposiciones: Vector) -> tuple[float, float]:
    """(a, b) de la previa Gamma por método de momentos sobre tasas n_j / e_j."""
    raise NotImplementedError("F3: previa Gamma por momentos")
