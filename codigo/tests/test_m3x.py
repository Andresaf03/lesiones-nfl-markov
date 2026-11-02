"""Pruebas de lesiones.m3x: el panel por jugador-temporada y la posterior de cada jugador.

Comprueban que M3x cuenta las mismas lesiones que M3, con el grupo de M3 en todas
las temporadas del jugador, y que cada posterior llega a su jugador aunque las
filas no vengan ordenadas.
"""

import numpy as np
import polars as pl
import pytest

from estocastico.config import CONFIG
from estocastico.lesiones import ajuste, m3x
from estocastico.nucleo import regresion


def cadena(gsis_id: str, temporada: int, grupo: str, estados: str) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "cadena": f"{gsis_id}-{temporada}",
            "paso": range(len(estados)),
            "gsis_id": gsis_id,
            "temporada": temporada,
            "grupo_posicion": grupo,
            "estado": list(estados),
        }
    )


def covariables(filas: list[tuple[str, int, float]]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "gsis_id": [f[0] for f in filas],
            "temporada": [f[1] for f in filas],
            "edad": [f[2] for f in filas],
            "rol_previo": [0.5] * len(filas),
            "novato": [False] * len(filas),
        }
    )


def test_cada_temporada_lleva_el_grupo_y_las_lesiones_de_m3() -> None:
    # "a" juega 2021 como WR (3 semanas sano, 1 lesión) y 2022 como TE (2 y 1):
    # su grupo de M3 es WR, el más frecuente, y lo conserva en las dos temporadas.
    estados = pl.concat(
        [
            cadena("a", 2021, "WR", "SSSLS"),
            cadena("a", 2022, "TE", "SFSS"),
            cadena("b", 2021, "DB", "SSS"),
        ]
    )
    tabla = m3x.jugador_temporadas(
        estados, covariables([("a", 2021, 25.0), ("a", 2022, 26.0), ("b", 2021, 30.0)]), CONFIG
    )
    assert tabla.select("gsis_id", "temporada", "grupo", "lesiones", "exposicion").rows() == [
        ("a", 2021, "WR", 1, 3),
        ("a", 2022, "WR", 1, 2),
        ("b", 2021, "DB", 0, 2),
    ]
    por_jugador = tabla.group_by("gsis_id").agg(pl.col("lesiones", "exposicion").sum())
    m3 = ajuste.lesiones_por_jugador(estados, CONFIG).select("gsis_id", "lesiones", "exposicion")
    assert por_jugador.sort("gsis_id").rows() == m3.rows()
    # Sin covariables de alguna temporada no hay panel.
    with pytest.raises(ValueError, match="covariables faltantes"):
        m3x.jugador_temporadas(estados, covariables([("a", 2021, 25.0)]), CONFIG)


def test_cada_posterior_llega_a_su_jugador_aunque_las_filas_vengan_desordenadas() -> None:
    tabla = pl.DataFrame(
        {
            "gsis_id": ["c", "a", "b", "a"],
            "temporada": [2021, 2021, 2021, 2022],
            "grupo": ["QB", "WR", "QB", "WR"],
            "lesiones": [0, 3, 1, 1],
            "exposicion": [10, 8, 12, 6],
            "edad": [30.0, 26.0, 24.0, 28.0],
            "rol_previo": [0.0] * 4,
            "novato": [False] * 4,
        }
    )
    datos = m3x.preparar(tabla)
    # Grupos en orden alfabético (QB, WR); solo la edad tiene pendiente:
    # μ = e^{β_g + 0.1 (edad − 26)}.
    a = np.array([2.0, 4.0])
    ajustado = regresion.Ajuste(
        constantes=np.log([0.05, 0.08]),
        pendientes=np.array([0.1, 0.0, 0.0]),
        a=a,
        covarianza=np.eye(5),
        log_verosimilitud=0.0,
    )
    resultado = m3x.fragilidad(datos, ajustado, CONFIG)
    esperadas = {
        "a": 8 * 0.08 + 6 * 0.08 * np.exp(0.2),
        "b": 12 * 0.05 * np.exp(-0.2),
        "c": 10 * 0.05 * np.exp(0.4),
    }
    # (grupo, lesiones, a_post = a_g + N_i, b_post = a_g + M_i)
    esperado = {
        "a": ("WR", 4, a[1] + 4, a[1] + esperadas["a"]),
        "b": ("QB", 1, a[0] + 1, a[0] + esperadas["b"]),
        "c": ("QB", 0, a[0], a[0] + esperadas["c"]),
    }
    filas = resultado.select("gsis_id", "grupo", "lesiones", "a_post", "b_post").rows()
    assert {j: (g, n) for j, g, n, _, _ in filas} == {j: v[:2] for j, v in esperado.items()}
    for j, _, _, a_post, b_post in filas:
        np.testing.assert_allclose([a_post, b_post], esperado[j][2:])
