"""Pruebas de lesiones.validacion: métricas, condicionamiento sin X y filtros de evaluación."""

import numpy as np
import polars as pl
import pytest

from estocastico.config import CONFIG
from estocastico.lesiones import validacion as va

S, L, F, R, X = (CONFIG.estados.indice(e) for e in ("S", "L", "F", "R", "X"))


def test_sin_salida_renormaliza_y_deja_x_absorbente() -> None:
    P = np.eye(5)
    P[S] = [0.6, 0.1, 0.1, 0.1, 0.1]
    P[F] = [0.2, 0.0, 0.3, 0.0, 0.5]
    condicionada = va.sin_salida(P[None], CONFIG)[0]
    np.testing.assert_allclose(condicionada[S], [2 / 3, 1 / 9, 1 / 9, 1 / 9, 0])
    np.testing.assert_allclose(condicionada[F], [0.4, 0, 0.6, 0, 0])
    np.testing.assert_allclose(condicionada[X], np.eye(5)[X])
    np.testing.assert_allclose(condicionada.sum(axis=1), 1.0)


def test_probabilidad_de_disponible_a_mano() -> None:
    P = np.eye(5)
    P[S] = [0.7, 0.1, 0.1, 0.1, 0.0]
    P[R] = [0.05, 0.05, 0.0, 0.9, 0.0]
    lote = np.stack([P, P])
    np.testing.assert_allclose(va.prob_disponible(lote, np.array([S, R]), CONFIG), [0.8, 0.1])


def test_log_score_exacto_y_con_piso() -> None:
    np.testing.assert_allclose(
        va.log_score(np.array([0.8, 0.8]), np.array([1.0, 0.0])), [np.log(0.8), np.log(0.2)]
    )
    # Una predicción de certeza que falla no da −∞: el piso la deja finita y muy mala.
    extremo = va.log_score(np.array([1.0]), np.array([0.0]))[0]
    assert np.isfinite(extremo) and extremo < -10


def test_bootstrap_de_mejora_constante_es_esa_constante() -> None:
    jugadores = np.array(["a", "a", "b", "c", "c", "c"])
    media, inferior, superior = va.diferencia_bootstrap(
        jugadores, np.full(6, 0.3), np.random.default_rng(0), CONFIG
    )
    assert [media, inferior, superior] == pytest.approx([0.3, 0.3, 0.3])


def test_transiciones_de_prueba_quitan_salidas() -> None:
    prueba = pl.DataFrame(
        {
            "cadena": ["c"] * 4,
            "paso": [0, 1, 2, 3],
            "estado": ["S", "F", "S", "X"],
        }
    )
    tabla = va.transiciones_prueba(prueba, CONFIG)
    # S→F (no disponible) y F→S (disponible); S→X se quita y X no tiene siguiente.
    assert tabla.select("estado", "siguiente", "y").rows() == [("S", "F", 0.0), ("F", "S", 1.0)]


def test_cadenas_completas_filtra_y_cuenta_semanas_cubiertas() -> None:
    prueba = pl.DataFrame(
        {
            "cadena": ["a"] * 4 + ["b"] * 3 + ["c"] * 3,
            "paso": [0, 1, 2, 3, 0, 1, 2, 0, 1, 2],
            "gsis_id": ["p1"] * 4 + ["p2"] * 3 + ["p3"] * 3,
            "temporada": [2024] * 10,
            "grupo_posicion": ["WR"] * 10,
            "semana": [1, 2, 3, 4, 1, 2, 3, 5, 6, 7],
            "estado": ["F", "S", "R", "R", "S", "S", "X", "S", "F", "S"],
            "desenlace": [
                "continua",
                "continua",
                "continua",
                "fin_temporada",
                "continua",
                "salida",
                None,
                "continua",
                "continua",
                "fin_temporada",
            ],
        }
    )
    # a: empieza en la semana 1 y termina por fin de temporada; el F inicial no
    # cuenta (es el estado conocido), los dos R sí. b termina en X; c empieza en la 5.
    assert va.cadenas_completas(prueba, CONFIG).select(
        "cadena", "estado", "horizonte", "observadas"
    ).rows() == [("a", "F", 3, 2)]


def test_multiplicador_m3x_vale_uno_para_el_jugador_tipico() -> None:
    # El riesgo de referencia del grupo (26 años, sin rol previo, no novato) es su μ media:
    # sin historial y en la referencia, f = 1; con historial, f = E[u_i]; 4 años más, e^{4 β_edad}.
    coeficientes = pl.DataFrame(
        {
            "parametro": ["constante", "edad", "rol_previo", "novato"],
            "grupo": ["WR", None, None, None],
            "beta": [np.log(0.06), 0.03, 0.5, -0.1],
        }
    )
    previas = pl.DataFrame({"grupo": ["WR"], "tasa_media": [0.06]})
    jugadores = ["nuevo", "conocido", "mayor"]
    covariables = pl.DataFrame(
        {
            "gsis_id": jugadores,
            "temporada": [2024] * 3,
            "edad": [26.0, 26.0, 30.0],
            "rol_previo": [0.0] * 3,
            "novato": [False] * 3,
        }
    )
    # Filas en otro orden que las covariables: el multiplicador sigue el de la tabla.
    tabla = pl.DataFrame(
        {"gsis_id": jugadores[::-1], "temporada": [2024] * 3, "grupo_posicion": ["WR"] * 3}
    )
    f = va.multiplicador_m3x(tabla, {"conocido": 1.4}, covariables, coeficientes, previas)
    np.testing.assert_allclose(f, [np.exp(0.03 * 4), 1.4, 1.0])
