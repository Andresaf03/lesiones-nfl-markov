"""Pruebas de nucleo.bayes.

Comprueban identidades exactas de la conjugación (Beta-binomial y la forma de
credibilidad de Bühlmann), que el Bayes empírico recupera un κ conocido y los
bordes que importan al muestrear el posterior.
"""

import numpy as np
import pytest

from estocastico.nucleo import bayes as by


def test_conjugado_beta_binomial() -> None:
    # Beta(2, 3) más 5 éxitos y 1 fracaso → Beta(7, 4), media 7/11.
    alpha = by.posterior_dirichlet(np.array([[2.0, 3.0]]), np.array([[5.0, 1.0]]))
    np.testing.assert_allclose(by.media_dirichlet(alpha), [[7 / 11, 4 / 11]])


def test_media_posterior_es_forma_de_credibilidad() -> None:
    p_ref = np.array([[0.7, 0.2, 0.1]])
    conteos = np.array([[30.0, 5.0, 15.0]])
    kappa = 40.0
    media = by.media_dirichlet(
        by.posterior_dirichlet(by.previa_credibilidad(p_ref, kappa), conteos)
    )
    z = by.factor_credibilidad(conteos.sum(), kappa)
    np.testing.assert_allclose(media, z * conteos / conteos.sum() + (1 - z) * p_ref)


def test_bayes_empirico_recupera_kappa_simulado() -> None:
    rng = np.random.default_rng(20261028)
    kappa, p = 50.0, np.array([0.6, 0.3, 0.1])
    grupos = [
        rng.multinomial(2000, rng.dirichlet(kappa * p))[None, :].astype(float) for _ in range(200)
    ]
    assert by.estimar_kappa(grupos, p[None, :]) == pytest.approx(kappa, rel=0.25)


def test_grupos_identicos_llevan_kappa_al_tope() -> None:
    p = np.array([[0.6, 0.3, 0.1]])
    grupos = [np.array([[600.0, 300.0, 100.0]]) for _ in range(10)]
    assert by.estimar_kappa(grupos, p) == pytest.approx(by.KAPPA_MAXIMO, rel=0.01)


def test_intervalo_exacto_con_dirichlet_uniforme() -> None:
    # Dirichlet(1, 1): cada marginal es Beta(1, 1), uniforme en (0, 1).
    inferior, superior = by.intervalos_dirichlet(np.array([[1.0, 1.0]]), nivel=0.9)
    np.testing.assert_allclose(inferior, [[0.05, 0.05]])
    np.testing.assert_allclose(superior, [[0.95, 0.95]])


def test_muestras_son_matrices_de_transicion_validas() -> None:
    alpha = np.array([[8.0, 2.0, 0.0], [1.0, 5.0, 4.0], [0.0, 0.0, 0.0]])
    muestras = by.muestrear_matrices(alpha, absorbentes=[2], n=20_000, rng=np.random.default_rng(1))
    assert muestras.shape == (20_000, 3, 3)
    np.testing.assert_allclose(muestras.sum(axis=2), 1.0)
    assert (muestras[:, 0, 2] == 0).all()
    np.testing.assert_array_equal(muestras[:, 2], np.tile([0.0, 0.0, 1.0], (20_000, 1)))
    np.testing.assert_allclose(muestras.mean(axis=0)[:2], by.media_dirichlet(alpha)[:2], atol=0.01)


def test_rechaza_kappa_no_positivo() -> None:
    with pytest.raises(ValueError, match="positivo"):
        by.previa_credibilidad(np.array([[0.5, 0.5]]), kappa=0)


def test_rechaza_referencia_que_no_es_distribucion() -> None:
    with pytest.raises(ValueError, match="distribución"):
        by.estimar_kappa([np.array([[3.0, 1.0]])], np.array([[0.5, 0.4]]))


def test_rechaza_conteos_fuera_del_soporte_de_la_referencia() -> None:
    with pytest.raises(ValueError, match="probabilidad de referencia 0"):
        by.log_verosimilitud_marginal(10.0, [np.array([[3.0, 1.0]])], np.array([[1.0, 0.0]]))
