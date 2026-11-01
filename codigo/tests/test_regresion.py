"""Pruebas de nucleo.regresion: Poisson con fragilidad Gamma y covariables.

Comprueban que M3x contiene a M3 (sin covariables es la Gamma-Poisson de bayes),
que el ajuste recupera β y a simulados con IC90 que cubren el valor verdadero,
que la posterior es la credibilidad observado/esperado y que con a = ∞ queda la
regresión de Poisson, la hipótesis nula de H6.
"""

import numpy as np
import pytest

from estocastico.nucleo import bayes, poisson
from estocastico.nucleo import regresion as rg

# Dos grupos, 3000 unidades con 3 observaciones: tamaño parecido al de entrenamiento.
FORMAS = np.array([2.0, 6.0])
CONSTANTES = np.log([0.05, 0.08])
PENDIENTES = np.array([0.03, 0.6, -0.4])  # edad centrada, rol en [0, 1], novato


def simular(rng: np.random.Generator, unidades: int = 3000, por_unidad: int = 3) -> rg.Panel:
    filas = unidades * por_unidad
    unidad = np.repeat(np.arange(unidades), por_unidad)
    grupo_u = rng.integers(0, 2, unidades)
    X = np.column_stack(
        [rng.normal(0, 4, filas), rng.uniform(0, 1, filas), rng.binomial(1, 0.2, filas)]
    )
    exposicion = rng.integers(5, 18, filas).astype(float)
    fragilidad = rng.gamma(FORMAS[grupo_u], 1 / FORMAS[grupo_u])
    media = fragilidad[unidad] * exposicion * rg.tasa(CONSTANTES, PENDIENTES, X, grupo_u[unidad])
    return rg.Panel(rng.poisson(media).astype(float), exposicion, X, unidad, grupo_u[unidad])


@pytest.fixture(scope="module")
def panel() -> rg.Panel:
    return simular(np.random.default_rng(20261101))


@pytest.fixture(scope="module")
def ajuste(panel: rg.Panel) -> rg.Ajuste:
    return rg.ajustar(panel)


def sin_covariables(panel: rg.Panel) -> rg.Panel:
    return rg.Panel(
        panel.conteos,
        panel.exposiciones,
        np.empty((len(panel.conteos), 0)),
        panel.unidad,
        panel.grupo,
    )


def test_una_observacion_sin_covariables_es_la_gamma_poisson() -> None:
    # Con b = a/μ, la marginal por unidad es la binomial negativa de bayes.
    n, e = np.array([0.0, 2.0, 1.0, 5.0]), np.array([12.0, 15.0, 9.0, 16.0])
    grupo = np.array([0, 0, 1, 1])
    panel = rg.Panel(n, e, np.empty((4, 0)), np.arange(4), grupo)
    constantes, a = np.log([0.05, 0.2]), np.array([3.0, 0.7])
    esperada = sum(
        bayes.log_verosimilitud_gamma_poisson(n[grupo == g], e[grupo == g], a[g], a[g] / np.exp(c))
        for g, c in enumerate(constantes)
    )
    assert rg.log_verosimilitud(panel, constantes, np.empty(0), a) == pytest.approx(esperada)


def test_sin_covariables_el_ajuste_es_el_de_m3(panel: rg.Panel) -> None:
    # Varias observaciones por unidad: sin covariables solo importan los totales
    # por unidad, así que a_g y a_g/b_g son los de bayes.ajustar_gamma sobre ellos.
    ajuste = rg.ajustar(sin_covariables(panel))
    lesiones = np.bincount(panel.unidad, weights=panel.conteos)
    exposicion = np.bincount(panel.unidad, weights=panel.exposiciones)
    for g in range(panel.n_grupos):
        de_g = panel.grupo_de_unidad == g
        a, b = bayes.ajustar_gamma(lesiones[de_g], exposicion[de_g])
        assert ajuste.a[g] == pytest.approx(a, rel=1e-3)
        assert np.exp(ajuste.constantes[g]) == pytest.approx(a / b, rel=1e-3)


def test_recupera_parametros_simulados_y_el_ic90_los_cubre(ajuste: rg.Ajuste) -> None:
    verdaderos = np.concatenate([CONSTANTES, PENDIENTES])
    estimados = np.concatenate([ajuste.constantes, ajuste.pendientes])
    inferior, superior = rg.intervalos(ajuste, nivel=0.9)
    np.testing.assert_allclose(estimados, verdaderos, atol=0.1)
    assert ((inferior < verdaderos) & (verdaderos < superior)).all()
    np.testing.assert_allclose(ajuste.a, FORMAS, rtol=0.25)


def test_media_posterior_es_credibilidad_observado_entre_esperado(
    panel: rg.Panel, ajuste: rg.Ajuste
) -> None:
    # N y M se calculan aparte: la posterior debe usar el μ y la a de cada unidad.
    mu = rg.tasa(ajuste.constantes, ajuste.pendientes, panel.X, panel.grupo)
    observados = np.bincount(panel.unidad, weights=panel.conteos)
    esperados = np.bincount(panel.unidad, weights=panel.exposiciones * mu)
    a = ajuste.a[panel.grupo_de_unidad]
    z = esperados / (esperados + a)
    post = rg.posterior(panel, ajuste)
    np.testing.assert_allclose(post.a_post / post.b_post, z * observados / esperados + (1 - z))


def test_sin_fragilidad_es_regresion_de_poisson(panel: rg.Panel, ajuste: rg.Ajuste) -> None:
    mu = rg.tasa(ajuste.constantes, ajuste.pendientes, panel.X, panel.grupo)
    poisson_puro = poisson.log_verosimilitud_poisson(panel.conteos, panel.exposiciones * mu, 1.0)
    args = (panel, ajuste.constantes, ajuste.pendientes)
    assert rg.log_verosimilitud(*args, np.full(2, np.inf)) == pytest.approx(poisson_puro)
    assert rg.log_verosimilitud(*args, np.full(2, 1e8)) == pytest.approx(poisson_puro)
    # La nula de H6 en el grupo 0: a_0 = ∞ y el resto se vuelve a ajustar.
    nula = rg.ajustar(panel, sin_fragilidad={0})
    assert np.isinf(nula.a[0]) and np.isfinite(nula.a[1])
    assert nula.log_verosimilitud < ajuste.log_verosimilitud


def test_rechaza_unidad_en_dos_grupos() -> None:
    with pytest.raises(ValueError, match="un solo grupo"):
        rg.Panel(
            np.array([1.0, 0.0]),
            np.array([10.0, 10.0]),
            np.empty((2, 0)),
            np.array([0, 0]),
            np.array([0, 1]),
        )
