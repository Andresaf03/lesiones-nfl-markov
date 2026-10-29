"""Pruebas de lesiones.actuarial.

El cálculo en lote de semanas esperadas debe coincidir con la función de
`nucleo.markov`; el ajuste por fragilidad debe dejar matrices de transición
válidas; y la comparación semi-Markov debe dar 0 cuando el riesgo es constante.
"""

import numpy as np
import polars as pl
import pytest

from estocastico.config import CONFIG
from estocastico.lesiones import actuarial
from estocastico.nucleo import markov as mk

S, L, F, R, X = (CONFIG.estados.indice(e) for e in ("S", "L", "F", "R", "X"))


def _matriz_aleatoria(rng: np.random.Generator) -> np.ndarray:
    P = rng.dirichlet(np.ones(5), size=5)
    P[X] = np.eye(5)[X]
    return P


def test_semanas_en_lote_coinciden_con_ocupacion_esperada() -> None:
    rng = np.random.default_rng(1)
    lote = np.stack([_matriz_aleatoria(rng) for _ in range(6)])
    for inicio in (S, F):
        resultado = actuarial.semanas(lote, inicio, horizonte=9, config=CONFIG)
        for n, P in enumerate(lote):
            esperado = mk.ocupacion_esperada(P, inicio, [F, R], horizonte=9)
            assert resultado["cubiertas"][n] == pytest.approx(esperado)
        total = resultado["disponibles"] + resultado["cubiertas"] + resultado["fuera"]
        np.testing.assert_allclose(total, 9.0)


def test_lesion_permanente_cubre_todo_el_horizonte() -> None:
    P = np.eye(5)
    P[S] = np.eye(5)[R]  # sano → reserva la primera semana y ahí se queda
    resultado = actuarial.semanas(P[None], S, horizonte=17, config=CONFIG)
    assert resultado["cubiertas"][0] == pytest.approx(17.0)
    assert resultado["disponibles"][0] == pytest.approx(0.0)


def test_fragilidad_escala_solo_la_fila_sana() -> None:
    P = np.stack([_matriz_aleatoria(np.random.default_rng(2))] * 2)
    P[:, S] = [0.90, 0.04, 0.02, 0.02, 0.02]
    ajustada = actuarial.con_fragilidad(P, np.array([1.0, 2.0]), CONFIG)
    np.testing.assert_allclose(ajustada[0], P[0])
    np.testing.assert_allclose(ajustada[1, S], [0.82, 0.08, 0.04, 0.04, 0.02])
    np.testing.assert_allclose(ajustada[1, [L, F, R, X]], P[1, [L, F, R, X]])
    np.testing.assert_allclose(ajustada.sum(axis=2), 1.0)


def test_rechaza_fragilidad_imposible() -> None:
    P = np.stack([np.eye(5)])
    P[0, S] = [0.5, 0.2, 0.1, 0.1, 0.1]
    with pytest.raises(ValueError, match="por debajo de 0"):
        actuarial.con_fragilidad(P, np.array([3.0]), CONFIG)


def test_riesgo_constante_no_cambia_las_semanas() -> None:
    riesgo = pl.DataFrame(
        {
            "estado": ["R"] * 3,
            "t": [1, 2, 3],
            "riesgo": [0.2, 0.2, 0.2],
            "riesgo_geometrico": [0.2, 0.2, 0.2],
        }
    )
    tabla = actuarial.impacto_semi_markov(riesgo)
    np.testing.assert_allclose(tabla["diferencia"].to_numpy(), 0.0, atol=1e-12)


def test_ejemplos_no_repiten_jugador() -> None:
    fragilidad = pl.DataFrame(
        {
            "gsis_id": ["a", "b", "c", "d"],
            "grupo": ["QB", "RB", "WR", "RB"],
            "exposicion": [60, 60, 60, 10],
            "fragilidad": [2.0, 0.5, 1.0, 9.0],
        }
    )
    contratos = pl.DataFrame(
        {
            "gsis_id": ["a", "b", "c", "d"],
            "nombre": ["A", "B", "C", "D"],
            "salario": [50.0, 25.0, 30.0, 40.0],
        }
    )
    ejemplos = actuarial.elegir_ejemplos(fragilidad, contratos)
    # a es la estrella más frágil y también el QB mejor pagado; b es la más
    # durable y también el RB mejor pagado (d tiene poca exposición). Ninguno se
    # repite, así que QB y RB se quedan sin candidato libre.
    assert ejemplos.select("perfil", "gsis_id").rows() == [
        ("estrella más frágil", "a"),
        ("estrella más durable", "b"),
    ]
