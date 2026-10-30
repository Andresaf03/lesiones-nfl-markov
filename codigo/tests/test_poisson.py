"""Pruebas de nucleo.poisson (H3: permanencias y riesgo constante).

Hay casos a mano (rachas censuradas y truncadas, tabla de riesgo), cadenas
simuladas donde se sabe si la permanencia es geométrica y una prueba de
consistencia: el riesgo constante q̂ debe ser exactamente 1 − p̂_ii de la cadena.
"""

import numpy as np
import polars as pl
import pytest
from simulacion import markov, simular

from estocastico.nucleo import markov as mk
from estocastico.nucleo import poisson as ps

DOS_ESTADOS = ["A", "B"]
P_DOS = np.array([[0.7, 0.3], [0.5, 0.5]])


def test_rachas_censuradas_y_truncadas_a_mano() -> None:
    secuencias = pl.DataFrame(
        {
            "unidad": ["a"] * 5 + ["b"] * 4,
            "paso": [0, 1, 2, 3, 4, 0, 1, 2, 3],
            "estado": ["A", "A", "B", "A", "A", "B", "A", "B", "A"],
        }
    )
    rachas = ps.permanencias(secuencias, "A")
    # a: la racha de los pasos 0-1 ya venía de antes (truncada) y se descarta;
    # la de 3-4 llega al final (censurada). b: la del paso 1 sale; la del 3 llega al final.
    assert rachas.select("unidad", "inicio", "longitud", "completa").rows() == [
        ("a", 3, 2, False),
        ("b", 1, 1, True),
        ("b", 3, 1, False),
    ]


def test_tabla_de_riesgo_a_mano_con_longitudes_u32() -> None:
    # u32 es lo que entrega pl.len(); antes desbordaba al restar en el último renglón.
    rachas = pl.DataFrame(
        {
            "longitud": pl.Series([1, 2, 3, 3], dtype=pl.UInt32),
            "completa": [True, True, False, True],
        }
    )
    tabla = ps.tabla_riesgo(rachas, max_duracion=3)
    # Transiciones observadas por racha: 1, 2, 2 y 3; la censurada de longitud 3
    # solo se vio quedarse 2 veces.
    assert tabla.select("t", "en_riesgo", "salidas").rows() == [(1, 4, 1), (2, 3, 1), (3, 1, 1)]


def test_riesgo_constante_es_uno_menos_p_ii_de_la_cadena() -> None:
    # Todas las unidades empiezan en B, así ninguna racha de A queda truncada.
    secuencias = simular(markov(P_DOS), DOS_ESTADOS, 1, 200, 30, np.random.default_rng(3))
    tabla = ps.tabla_riesgo(ps.permanencias(secuencias, "A"), max_duracion=6)
    _, _, _, q = ps.prueba_geometrica(tabla)
    p_aa = mk.estimar_mle(mk.contar_transiciones(secuencias, DOS_ESTADOS))[0, 0]
    assert q == pytest.approx(1 - p_aa, rel=1e-12)


def test_permanencia_geometrica_no_se_rechaza() -> None:
    secuencias = simular(markov(P_DOS), DOS_ESTADOS, 1, 400, 40, np.random.default_rng(5))
    _, _, p, _ = ps.prueba_geometrica(ps.tabla_riesgo(ps.permanencias(secuencias, "A"), 6))
    assert p > 0.01


def test_estancia_minima_tipo_ir_se_rechaza() -> None:
    def con_minimo(historia: list[int], rng: np.random.Generator) -> int:
        # En A se queda al menos 3 pasos (como el mínimo de IR); luego sale con prob. 0.3.
        racha = next(
            (i for i, e in enumerate(reversed(historia)) if e != historia[-1]), len(historia)
        )
        if historia[-1] == 0:
            return 0 if racha < 3 or rng.random() < 0.7 else 1
        return 0 if rng.random() < 0.5 else 1

    secuencias = simular(con_minimo, DOS_ESTADOS, 1, 400, 40, np.random.default_rng(5))
    _, _, p, _ = ps.prueba_geometrica(ps.tabla_riesgo(ps.permanencias(secuencias, "A"), 6))
    assert p < 1e-6


def test_rechaza_riesgo_degenerado() -> None:
    tabla = pl.DataFrame({"t": [1, 2], "en_riesgo": [10, 5], "salidas": [0, 0]})
    with pytest.raises(ValueError, match="nada que probar"):
        ps.prueba_geometrica(tabla.with_columns(riesgo=pl.lit(0.0)))


def _conteos(heterogeneos: bool, semilla: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(semilla)
    exposicion = rng.integers(20, 100, size=1500).astype(float)
    tasa = rng.gamma(2.0, 0.06 / 2.0, size=1500) if heterogeneos else np.full(1500, 0.06)
    return rng.poisson(tasa * exposicion).astype(float), exposicion


@pytest.mark.parametrize("heterogeneos", [False, True], ids=["poisson", "gamma-poisson"])
def test_dispersion_y_binomial_negativa_detectan_propension(heterogeneos: bool) -> None:
    conteos, exposicion = _conteos(heterogeneos, semilla=8)
    d, gl, p_d = ps.prueba_dispersion(conteos, exposicion)
    _, p_lr, _ = ps.prueba_poisson_vs_binomial_negativa(conteos, exposicion)
    if heterogeneos:
        assert d / gl > 1.5 and p_d < 1e-6 and p_lr < 1e-6
    else:
        assert d / gl == pytest.approx(1.0, abs=0.15) and p_d > 0.01 and p_lr > 0.01


def test_sin_sobredispersion_el_valor_p_es_uno() -> None:
    # Conteos más parejos que una Poisson: la binomial negativa no gana nada y el
    # estadístico queda en 0, donde la mezcla ½χ²_0 + ½χ²_1 da valor p 1, no ½.
    conteos, exposicion = np.full(5, 3.0), np.full(5, 10.0)
    estadistico, p_lr, _ = ps.prueba_poisson_vs_binomial_negativa(conteos, exposicion)
    assert estadistico == 0.0 and p_lr == 1.0
