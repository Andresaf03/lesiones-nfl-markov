"""Pruebas de lesiones.covariables: edad, rol previo y novato en casos de juguete.

Jugadores de 2022 con historia en 2021:
    a  WR veterano: dos partidos en 2021 (0.5 y 1.0 de snaps) y uno en 2022
    k  ST: su rol son los snaps de equipos especiales
    n  novato de 2022: rol 0
    v  veterano sin snaps en 2021: rol 0, no se imputa; sin fecha de nacimiento
    s  veterano sin id de PFR: rol imputado con la media de los veteranos de su grupo
"""

import polars as pl
import pytest

from estocastico.lesiones import covariables as cv

TEMPORADA = 2022
ULTIMA = 2023  # última temporada de entrenamiento


@pytest.fixture(scope="module")
def tabla() -> pl.DataFrame:
    jugadores = ["a", "k", "n", "v", "s"]
    estados = pl.DataFrame(
        {
            "gsis_id": jugadores,
            "temporada": [TEMPORADA] * 5,
            "estado": ["S"] * 5,
            "grupo_posicion": ["WR", "ST", "WR", "WR", "WR"],
        }
    )
    datos = pl.DataFrame(
        {
            "gsis_id": jugadores,
            "pfr_id": ["A", "K", "N", "V", None],
            "birth_date": ["1996-03-02", "1990-09-01", "2000-01-01", None, "1995-01-01"],
            "rookie_season": [2018, 2013, TEMPORADA, 2019, 2017],
        }
    )
    snaps = pl.DataFrame(
        {
            "pfr_player_id": ["A", "A", "A", "A", "K"],
            "season": [2021, 2021, 2021, TEMPORADA, 2021],
            "week": [1, 2, 2, 1, 1],
            "game_type": ["REG"] * 5,
            "offense_pct": [0.5, 0.9, 1.0, 0.1, 0.0],
            "defense_pct": [0.0, 0.0, 0.0, 0.0, 0.0],
            "st_pct": [0.2, 0.0, 0.0, 0.0, 0.6],
        }
    )
    return cv.imputar(cv.construir(estados, datos, snaps, ULTIMA)).sort("gsis_id")


def fila(tabla: pl.DataFrame, jugador: str) -> dict:
    return tabla.filter(pl.col("gsis_id") == jugador).row(0, named=True)


def test_edad_al_primero_de_septiembre(tabla: pl.DataFrame) -> None:
    # Del 2 de marzo de 1996 al 1 de septiembre de 2022: 26 años y medio.
    assert fila(tabla, "a")["edad"] == pytest.approx(26.5, abs=0.01)
    assert fila(tabla, "k")["edad"] == pytest.approx(32.0, abs=0.01)


def test_rol_es_el_promedio_de_la_temporada_anterior_en_partidos_jugados(
    tabla: pl.DataFrame,
) -> None:
    # Semana 2 aparece dos veces: cuenta su mayor fracción (1.0). El partido de 2022 no entra.
    assert fila(tabla, "a")["rol_previo"] == pytest.approx((0.5 + 1.0) / 2)


def test_especialistas_usan_equipos_especiales(tabla: pl.DataFrame) -> None:
    assert fila(tabla, "k")["rol_previo"] == pytest.approx(0.6)


def test_novato_y_veterano_sin_snaps_tienen_rol_cero(tabla: pl.DataFrame) -> None:
    novato, sin_snaps = fila(tabla, "n"), fila(tabla, "v")
    assert novato["novato"] and novato["rol_previo"] == 0 and not novato["rol_imputado"]
    assert not sin_snaps["novato"] and sin_snaps["rol_previo"] == 0
    assert not sin_snaps["rol_imputado"]


def test_sin_id_de_pfr_se_imputa_con_la_media_de_los_veteranos_del_grupo(
    tabla: pl.DataFrame,
) -> None:
    # Veteranos WR de 2022 con rol conocido: a (0.75) y v (0); el novato n no cuenta.
    sin_id = fila(tabla, "s")
    assert sin_id["rol_imputado"]
    assert sin_id["rol_previo"] == pytest.approx(0.75 / 2)


def test_sin_fecha_de_nacimiento_se_imputa_la_mediana(tabla: pl.DataFrame) -> None:
    sin_fecha = fila(tabla, "v")
    edades_wr = [fila(tabla, j)["edad"] for j in ("a", "n", "s")]
    assert sin_fecha["edad_imputada"]
    assert sin_fecha["edad"] == pytest.approx(sorted(edades_wr)[1])
    cv.validar(tabla)


def test_en_prueba_el_rol_es_el_de_la_ultima_temporada_de_entrenamiento() -> None:
    # Validación sin fuga: 2024 usa 2023, como en entrenamiento; 2025 también usa 2023, no 2024.
    estados = pl.DataFrame(
        {
            "gsis_id": ["p", "p"],
            "temporada": [2024, 2025],
            "estado": ["S", "S"],
            "grupo_posicion": ["WR", "WR"],
        }
    )
    datos = pl.DataFrame(
        {"gsis_id": ["p"], "pfr_id": ["P"], "birth_date": ["1995-01-01"], "rookie_season": [2018]}
    )
    snaps = pl.DataFrame(
        {
            "pfr_player_id": ["P", "P"],
            "season": [ULTIMA, ULTIMA + 1],
            "week": [1, 1],
            "game_type": ["REG", "REG"],
            "offense_pct": [0.4, 0.9],
            "defense_pct": [0.0, 0.0],
            "st_pct": [0.0, 0.0],
        }
    )
    tabla = cv.construir(estados, datos, snaps, ULTIMA).sort("temporada")
    assert tabla["rol_previo"].to_list() == pytest.approx([0.4, 0.4])
