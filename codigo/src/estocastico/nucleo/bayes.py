"""Actualizaciones conjugadas: Dirichlet-multinomial y Gamma-Poisson.

Credibilidad: con previa Dirichlet(κ·p_ref) en una fila con n observaciones,
la media posterior es Z·p̂ + (1 − Z)·p_ref con Z = n / (n + κ), que es la
fórmula de credibilidad de Bühlmann (1967). κ grande confía en la referencia;
κ chico confía en los datos del grupo.

Gamma-Poisson: si N ~ Poisson(λ e) y λ ~ Gamma(a, b), entonces
λ | N = n ~ Gamma(a + n, b + e) y la predictiva de N es binomial negativa
(Greenwood y Yule, 1920).

Ninguna función modifica sus argumentos.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln, xlogy
from scipy.stats import beta, gamma

from estocastico.nucleo import Matriz, Vector

# Búsqueda de κ por Bayes empírico, en escala logarítmica.
KAPPA_MINIMO = 1e-2
KAPPA_MAXIMO = 1e6
# Forma de la previa Gamma: a grande = poca variación de tasas entre jugadores.
A_MINIMO = 1e-3
A_MAXIMO = 1e6


def _validar_referencia(p_referencia: Matriz) -> None:
    filas = p_referencia[~np.isnan(p_referencia).any(axis=1)]
    if (filas < 0).any() or not np.allclose(filas.sum(axis=1), 1.0, atol=1e-6):
        raise ValueError("cada fila de p_ref con datos debe ser una distribución")


def previa_credibilidad(p_referencia: Matriz, kappa: float) -> Matriz:
    """α = κ · p_ref, fila por fila. Las filas sin datos (NaN) quedan en cero."""
    if kappa <= 0:
        raise ValueError("κ debe ser positivo")
    _validar_referencia(p_referencia)
    return np.nan_to_num(kappa * p_referencia, nan=0.0)


def posterior_dirichlet(alpha_previa: Matriz, conteos: Matriz) -> Matriz:
    """α_post = α_previa + n, fila por fila."""
    if alpha_previa.shape != conteos.shape:
        raise ValueError(f"formas distintas: α {alpha_previa.shape}, n {conteos.shape}")
    if (alpha_previa < 0).any() or (conteos < 0).any():
        raise ValueError("α y los conteos no pueden ser negativos")
    return alpha_previa + conteos


def media_dirichlet(alpha: Matriz) -> Matriz:
    """E[p_ij] = α_ij / α_i0 con α_i0 = Σ_k α_ik; filas con α_i0 = 0 quedan en NaN."""
    totales = alpha.sum(axis=1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(totales > 0, alpha / totales, np.nan)


def intervalos_dirichlet(alpha: Matriz, nivel: float = 0.9) -> tuple[Matriz, Matriz]:
    """Intervalo de credibilidad de cada p_ij.

    La marginal de una Dirichlet es p_ij ~ Beta(α_ij, α_i0 − α_ij), así que el
    intervalo es exacto, sin simular.
    """
    if not 0 < nivel < 1:
        raise ValueError("el nivel debe estar entre 0 y 1")
    resto = alpha.sum(axis=1, keepdims=True) - alpha
    cola = (1 - nivel) / 2
    with np.errstate(invalid="ignore"):
        return beta.ppf(cola, alpha, resto), beta.ppf(1 - cola, alpha, resto)


def factor_credibilidad(n: float, kappa: float) -> float:
    """Z = n / (n + κ): el peso que la media posterior le da a los datos del grupo."""
    if n < 0 or kappa <= 0:
        raise ValueError("n debe ser no negativo y κ positivo")
    return n / (n + kappa)


def log_verosimilitud_marginal(
    kappa: float, conteos_por_grupo: Sequence[Matriz], p_referencia: Matriz
) -> float:
    """log P(datos | κ) de la Dirichlet-multinomial, sin el coeficiente multinomial.

    Por fila con conteos n (total N) y α = κ·p:
        log Γ(κ) − log Γ(κ + N) + Σ_j [log Γ(α_j + n_j) − log Γ(α_j)]
    Las filas sin observaciones no aportan.
    """
    total = 0.0
    for conteos in conteos_por_grupo:
        for fila_n, fila_p in zip(conteos, p_referencia, strict=True):
            observados = fila_n.sum()
            if observados == 0:
                continue
            soporte = fila_p > 0
            if (fila_n[~soporte] > 0).any():
                raise ValueError("hay conteos en transiciones con probabilidad de referencia 0")
            a = kappa * fila_p[soporte]
            total += gammaln(kappa) - gammaln(kappa + observados)
            total += (gammaln(a + fila_n[soporte]) - gammaln(a)).sum()
    return float(total)


def estimar_kappa(conteos_por_grupo: Sequence[Matriz], p_referencia: Matriz) -> float:
    """κ por Bayes empírico: el que maximiza la verosimilitud marginal de los grupos.

    Si los grupos no difieren de la referencia más de lo que daría el azar, el
    óptimo se va al tope KAPPA_MAXIMO (todo se encoge a la referencia).
    """
    _validar_referencia(p_referencia)
    resultado = minimize_scalar(
        lambda log_k: -log_verosimilitud_marginal(np.exp(log_k), conteos_por_grupo, p_referencia),
        bounds=(np.log(KAPPA_MINIMO), np.log(KAPPA_MAXIMO)),
        method="bounded",
    )
    if not resultado.success:
        raise RuntimeError(f"no convergió la búsqueda de κ: {resultado.message}")
    return float(np.exp(resultado.x))


def muestrear_matrices(
    alpha: Matriz, absorbentes: Sequence[int], n: int, rng: np.random.Generator
) -> np.ndarray:
    """n matrices de transición del posterior; forma (n, m, m).

    Cada fila transitoria es Dirichlet(α_i) sobre su soporte (α_ij > 0); las
    entradas fuera del soporte quedan en 0. Las filas absorbentes quedan fijas
    en el vector canónico e_a.
    """
    m = alpha.shape[0]
    muestras = np.zeros((n, m, m))
    for i in range(m):
        if i in absorbentes:
            muestras[:, i, i] = 1.0
            continue
        soporte = alpha[i] > 0
        if not soporte.any():
            raise ValueError(f"la fila {i} no tiene α positivo y no es absorbente")
        muestras[:, i, soporte] = rng.dirichlet(alpha[i, soporte], size=n)
    return muestras


def validar_conteos(conteos: Vector, exposiciones: Vector) -> None:
    if conteos.shape != exposiciones.shape:
        raise ValueError("conteos y exposiciones deben tener la misma forma")
    if (conteos < 0).any() or (exposiciones <= 0).any():
        raise ValueError("los conteos deben ser ≥ 0 y las exposiciones > 0")


def posterior_gamma(
    a: float | Vector, b: float | Vector, conteo: Vector, exposicion: Vector
) -> tuple[Vector, Vector]:
    """(a + n, b + e); a y b pueden ser escalares o una previa por elemento.

    La media posterior (a + n)/(b + e) es Z·n/e + (1 − Z)·a/b con Z = e/(e + b):
    la misma credibilidad que la Dirichlet, con b en unidades de exposición.
    """
    if (np.asarray(a) <= 0).any() or (np.asarray(b) <= 0).any():
        raise ValueError("a y b deben ser positivos")
    return a + conteo, b + exposicion


def intervalo_gamma(a: Vector, b: Vector, nivel: float = 0.9) -> tuple[Vector, Vector]:
    """Intervalo de credibilidad de λ ~ Gamma(a, b) (b es tasa, no escala)."""
    if not 0 < nivel < 1:
        raise ValueError("el nivel debe estar entre 0 y 1")
    cola = (1 - nivel) / 2
    return gamma.ppf(cola, a, scale=1 / b), gamma.ppf(1 - cola, a, scale=1 / b)


def log_verosimilitud_gamma_poisson(
    conteos: Vector, exposiciones: Vector, a: float, b: float
) -> float:
    """log P(n | a, b) de la binomial negativa que sale de integrar λ ~ Gamma(a, b):
    log Γ(a + n) − log Γ(a) − log n! + a log(b/(b + e)) + n log(e/(b + e))."""
    n, e = conteos, exposiciones
    return float(
        (
            gammaln(a + n)
            - gammaln(a)
            - gammaln(n + 1)
            + a * np.log(b / (b + e))
            + xlogy(n, e / (b + e))
        ).sum()
    )


def ajustar_gamma(conteos: Vector, exposiciones: Vector) -> tuple[float, float]:
    """Previa Gamma(a, b) por Bayes empírico: máxima verosimilitud de la binomial negativa.

    Si no hay más variación que la de Poisson, a se va a su tope (A_MAXIMO):
    todos los jugadores tendrían la misma tasa a/b.
    """
    validar_conteos(conteos, exposiciones)
    tasa = conteos.sum() / exposiciones.sum()
    if tasa <= 0:
        raise ValueError("sin eventos no hay tasa que ajustar")
    resultado = minimize(
        lambda theta: (
            -log_verosimilitud_gamma_poisson(
                conteos, exposiciones, np.exp(theta[0]), np.exp(theta[1])
            )
        ),
        x0=np.log([1.0, 1.0 / tasa]),
        method="L-BFGS-B",
        bounds=[(np.log(A_MINIMO), np.log(A_MAXIMO)), (None, None)],
    )
    if not resultado.success:
        raise RuntimeError(f"no convergió el ajuste Gamma: {resultado.message}")
    a, b = np.exp(resultado.x)
    return float(a), float(b)
