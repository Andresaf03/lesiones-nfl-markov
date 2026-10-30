"""Pruebas de lesiones.ajuste: la definición de lesión y exposición por jugador."""

import polars as pl

from estocastico.config import CONFIG
from estocastico.lesiones import ajuste


def test_lesiones_y_exposicion_por_jugador_a_mano() -> None:
    estados = pl.DataFrame(
        {
            "cadena": ["c1"] * 5 + ["c2"] * 2 + ["c3"] * 2,
            "paso": [0, 1, 2, 3, 4, 0, 1, 0, 1],
            "gsis_id": ["p1"] * 7 + ["p2"] * 2,
            "grupo_posicion": ["WR"] * 7 + ["QB"] * 2,
            "estado": ["S", "S", "L", "S", "X", "S", "R", "L", "S"],
        }
    )
    # p1: desde S hay 4 transiciones (S→S, S→L, S→X, S→R) y 2 son lesión (L, R).
    # p2: su única S es el último paso, sin semana siguiente: no aporta exposición.
    assert ajuste.lesiones_por_jugador(estados, CONFIG).rows() == [("p1", "WR", 2, 4)]
