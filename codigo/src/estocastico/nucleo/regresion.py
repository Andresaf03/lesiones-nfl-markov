"""Regresión de Poisson con fragilidad Gamma por unidad (efectos aleatorios).

Cada unidad i (un jugador) tiene varias observaciones s (sus temporadas):
    n_is ~ Poisson(u_i e_is μ_is),  log μ_is = β_g + x_is'β,  u_i ~ Gamma(a_g, a_g)
con g el grupo de la unidad. La fragilidad u_i tiene media 1 y CV 1/√a_g: μ es el
riesgo que explican las covariables y u_i lo que queda de la unidad (Hausman, Hall y
Griliches, 1984). Al integrar u_i la marginal de la unidad es cerrada; con
N_i = Σ_s n_is y M_i = Σ_s e_is μ_is (lesiones observadas y esperadas):
    log Γ(a + N) − log Γ(a) + a log a − (a + N) log(a + M) + Σ_s [n log(e μ) − log n!]
y la posterior es u_i | datos ~ Gamma(a + N_i, a + M_i), de media Z·N_i/M_i + (1 − Z)
con Z = M_i / (M_i + a): la razón observado/esperado con credibilidad.

Sin covariables y con una observación por unidad es la Gamma-Poisson de bayes con
b = a/μ. Con a → ∞ la fragilidad desaparece y queda la regresión de Poisson.

Ninguna función modifica sus argumentos.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy.optimize import minimize
from scipy.special import digamma, gammaln, xlogy
from scipy.stats import norm

from estocastico.nucleo import Matriz, Vector, bayes

Codigos = npt.NDArray[np.int64]

# Paso de las diferencias centrales del Hessiano, sobre el gradiente exacto.
PASO_HESSIANO = 1e-5


@dataclass(frozen=True)
class Panel:
    """Observaciones en filas. unidad y grupo son códigos 0, 1, 2, … por fila.

    X trae las covariables sin constante (la constante es β_g) y puede no tener
    columnas. Cada unidad pertenece a un solo grupo y cada grupo tiene eventos.
    """

    conteos: Vector
    exposiciones: Vector
    X: Matriz
    unidad: Codigos
    grupo: Codigos

    def __post_init__(self) -> None:
        bayes.validar_conteos(self.conteos, self.exposiciones)
        filas = (len(self.conteos),)
        if self.X.ndim != 2 or self.X.shape[:1] != filas:
            raise ValueError("X debe ser una matriz con una fila por conteo")
        if self.unidad.shape != filas or self.grupo.shape != filas:
            raise ValueError("unidad y grupo deben tener un código por conteo")
        if not np.isfinite(self.X).all():
            raise ValueError("X tiene valores no finitos")
        for nombre, codigos in (("unidad", self.unidad), ("grupo", self.grupo)):
            if not np.array_equal(np.unique(codigos), np.arange(codigos.max() + 1)):
                raise ValueError(f"los códigos de {nombre} deben ser 0, 1, …, sin huecos")
        if not np.array_equal(self.grupo_de_unidad[self.unidad], self.grupo):
            raise ValueError("cada unidad debe pertenecer a un solo grupo")
        if (np.bincount(self.grupo, weights=self.conteos) == 0).any():
            raise ValueError("sin eventos en un grupo no hay tasa que ajustar")

    @property
    def n_grupos(self) -> int:
        return int(self.grupo.max()) + 1

    @property
    def n_unidades(self) -> int:
        return int(self.unidad.max()) + 1

    @property
    def grupo_de_unidad(self) -> Codigos:
        grupos = np.empty(self.n_unidades, dtype=np.int64)
        grupos[self.unidad] = self.grupo
        return grupos


@dataclass(frozen=True)
class Ajuste:
    """Máxima verosimilitud de (β_g, β, a_g).

    covarianza es la de Wald para (constantes, pendientes), en ese orden; a vale
    ∞ en los grupos que se ajustaron sin fragilidad.
    """

    constantes: Vector
    pendientes: Vector
    a: Vector
    covarianza: Matriz
    log_verosimilitud: float


@dataclass(frozen=True)
class Posterior:
    """Por unidad: lesiones N, esperadas M y la Gamma(a_post, b_post) de u_i."""

    observados: Vector
    esperados: Vector
    a_post: Vector
    b_post: Vector


def tasa(constantes: Vector, pendientes: Vector, X: Matriz, grupo: Codigos) -> Vector:
    """μ = exp(β_g + x'β) de cada fila."""
    return np.exp(constantes[grupo] + X @ pendientes)


def _componentes(
    panel: Panel, constantes: Vector, pendientes: Vector, a: Vector
) -> tuple[float, Vector, Vector]:
    """Log-verosimilitud, su derivada por log μ de cada fila y por a de cada grupo."""
    media = panel.exposiciones * tasa(constantes, pendientes, panel.X, panel.grupo)
    n_u = np.bincount(panel.unidad, weights=panel.conteos, minlength=panel.n_unidades)
    m_u = np.bincount(panel.unidad, weights=media, minlength=panel.n_unidades)
    a_u = a[panel.grupo_de_unidad]
    sin_fragilidad = np.isinf(a_u)
    # En las unidades sin fragilidad se calcula con a = 1 y se reemplaza después.
    a_f = np.where(sin_fragilidad, 1.0, a_u)
    marginal = gammaln(a_f + n_u) - gammaln(a_f) - a_f * np.log1p(m_u / a_f)
    marginal -= n_u * np.log(a_f + m_u)
    por_unidad = np.where(sin_fragilidad, -m_u, marginal)
    por_fila = xlogy(panel.conteos, media) - gammaln(panel.conteos + 1)
    # E[u_i | datos]: escala lo esperado en la derivada por log μ.
    peso = np.where(sin_fragilidad, 1.0, (a_f + n_u) / (a_f + m_u))
    d_log_tasa = panel.conteos - peso[panel.unidad] * media
    d_a_u = digamma(a_f + n_u) - digamma(a_f) - np.log1p(m_u / a_f) + (m_u - n_u) / (a_f + m_u)
    d_a = np.bincount(
        panel.grupo_de_unidad, weights=np.where(sin_fragilidad, 0.0, d_a_u), minlength=len(a)
    )
    return float(por_unidad.sum() + por_fila.sum()), d_log_tasa, d_a


def log_verosimilitud(panel: Panel, constantes: Vector, pendientes: Vector, a: Vector) -> float:
    """Log-verosimilitud marginal del panel; a puede ser ∞ (grupo sin fragilidad)."""
    if (a <= 0).any():
        raise ValueError("a debe ser positiva")
    return _componentes(panel, constantes, pendientes, a)[0]


def _hessiano(gradiente: Callable[[Vector], Vector], theta: Vector) -> Matriz:
    """Diferencias centrales del gradiente exacto, simetrizadas."""
    columnas = []
    for j in range(len(theta)):
        paso = np.zeros_like(theta)
        paso[j] = PASO_HESSIANO
        columnas.append((gradiente(theta + paso) - gradiente(theta - paso)) / (2 * PASO_HESSIANO))
    h = np.column_stack(columnas)
    return (h + h.T) / 2


def ajustar(panel: Panel, sin_fragilidad: Collection[int] = ()) -> Ajuste:
    """β_g, β y a_g por máxima verosimilitud; a_g es Bayes empírico, como en bayes.

    Los grupos de `sin_fragilidad` se ajustan con a = ∞ (regresión de Poisson pura):
    es la hipótesis nula de que no queda variación entre unidades. Como en
    bayes.ajustar_gamma, a se busca en [A_MINIMO, A_MAXIMO]; las que quedan en una
    cota no entran a la covarianza, que sale del Hessiano numérico.
    """
    g, p = panel.n_grupos, panel.X.shape[1]
    libres = np.array([j not in sin_fragilidad for j in range(g)])

    def desempacar(theta: Vector) -> tuple[Vector, Vector, Vector]:
        a = np.full(g, np.inf)
        a[libres] = np.exp(theta[g + p :])
        return theta[:g], theta[g : g + p], a

    def objetivo(theta: Vector) -> tuple[float, Vector]:
        constantes, pendientes, a = desempacar(theta)
        valor, d_log_tasa, d_a = _componentes(panel, constantes, pendientes, a)
        gradiente = np.concatenate(
            [
                np.bincount(panel.grupo, weights=d_log_tasa, minlength=g),
                panel.X.T @ d_log_tasa,
                a[libres] * d_a[libres],
            ]
        )
        return -valor, -gradiente

    exposicion_g = np.bincount(panel.grupo, weights=panel.exposiciones, minlength=g)
    inicio = np.concatenate(
        [
            np.log(np.bincount(panel.grupo, weights=panel.conteos, minlength=g) / exposicion_g),
            np.zeros(p),
            np.zeros(libres.sum()),
        ]
    )
    cotas_a = (np.log(bayes.A_MINIMO), np.log(bayes.A_MAXIMO))
    resultado = minimize(
        objetivo,
        inicio,
        jac=True,
        method="L-BFGS-B",
        bounds=[(None, None)] * (g + p) + [cotas_a] * int(libres.sum()),
    )
    if not resultado.success:
        raise RuntimeError(f"no convergió la regresión con fragilidad: {resultado.message}")
    theta = resultado.x
    en_cota = np.zeros(len(theta), dtype=bool)
    en_cota[g + p :] = np.isclose(theta[g + p :], cotas_a[0]) | np.isclose(
        theta[g + p :], cotas_a[1]
    )
    hessiano = _hessiano(lambda t: objetivo(t)[1], theta)[np.ix_(~en_cota, ~en_cota)]
    covarianza = np.linalg.inv(hessiano)[: g + p, : g + p]
    constantes, pendientes, a = desempacar(theta)
    return Ajuste(constantes, pendientes, a, covarianza, -float(resultado.fun))


def intervalos(ajuste: Ajuste, nivel: float = 0.9) -> tuple[Vector, Vector]:
    """IC de Wald de (constantes, pendientes): β ± z·ee. Para e^β basta exponenciar."""
    if not 0 < nivel < 1:
        raise ValueError("el nivel debe estar entre 0 y 1")
    beta = np.concatenate([ajuste.constantes, ajuste.pendientes])
    error = np.sqrt(np.diag(ajuste.covarianza))
    z = norm.ppf(1 - (1 - nivel) / 2)
    return beta - z * error, beta + z * error


def posterior(panel: Panel, ajuste: Ajuste) -> Posterior:
    """u_i | datos ~ Gamma(a_g + N_i, a_g + M_i) para cada unidad del panel."""
    if np.isinf(ajuste.a).any():
        raise ValueError("un grupo sin fragilidad no tiene posterior: u_i = 1")
    media = panel.exposiciones * tasa(ajuste.constantes, ajuste.pendientes, panel.X, panel.grupo)
    observados = np.bincount(panel.unidad, weights=panel.conteos, minlength=panel.n_unidades)
    esperados = np.bincount(panel.unidad, weights=media, minlength=panel.n_unidades)
    a_u = ajuste.a[panel.grupo_de_unidad]
    a_post, b_post = bayes.posterior_gamma(a_u, a_u, observados, esperados)
    return Posterior(observados, esperados, a_post, b_post)
