"""Pruebas de lesiones.estados: de filas de roster y reportes a cadenas S, L, F, R, X.

Casos de juguete que se resuelven a mano: la traducción de estatus a clase, los
traspasos en la misma semana, las subidas temporales del practice squad, la
designación más grave y una temporada completa con descanso, reserva, corte,
ausencia y traspaso a un equipo que juega en la semana de descanso del anterior.
"""

import polars as pl
import pytest

from estocastico.config import CONFIG
from estocastico.lesiones import estados as es

TEMPORADA = 2018  # sin subcódigos de reserva: toda RES cuenta como lesión


def roster(*filas: tuple[int, str, str, str | None, str]) -> pl.DataFrame:
    """Rosters semanales de TEMPORADA a partir de (semana, jugador, equipo, posición, estatus)."""
    semana, jugador, equipo, posicion, estatus = zip(*filas, strict=True)
    n = len(filas)
    return pl.DataFrame(
        {
            "season": [TEMPORADA] * n,
            "week": semana,
            "game_type": ["REG"] * n,
            "gsis_id": jugador,
            "team": equipo,
            "position": posicion,
            "depth_chart_position": [None] * n,
            "status": estatus,
            "status_description_abbr": [None] * n,
        },
        schema_overrides={"depth_chart_position": pl.String, "status_description_abbr": pl.String},
    )


def clase(estatus: str, subcodigo: str | None, temporada: int) -> str:
    fila = pl.DataFrame(
        {"status": [estatus], "status_description_abbr": [subcodigo], "season": [temporada]},
        schema_overrides={"status_description_abbr": pl.String},
    )
    return fila.select(es.clase_roster()).item()


@pytest.mark.parametrize(
    ("estatus", "subcodigo", "temporada", "esperada"),
    [
        ("ACT", None, 2018, es.UNIVERSO),
        ("INA", None, 2022, es.UNIVERSO),
        ("RES", None, 2018, es.RESERVA),  # antes de los subcódigos, toda reserva es lesión
        ("RES", "R01", 2022, es.RESERVA),  # lista de lesionados
        ("RES", "R59", 2022, es.CENSURA),  # lista COVID: ausencia, no lesión
        ("RES", "R02", 2022, es.SALIDA),  # retiro
        ("PUP", None, 2022, es.RESERVA),
        ("CUT", None, 2022, es.SALIDA),
        ("DEV", None, 2022, es.SALIDA),  # practice squad: fuera del roster principal
        ("SUS", None, 2022, es.CENSURA),
    ],
)
def test_clase_de_cada_estatus(
    estatus: str, subcodigo: str | None, temporada: int, esperada: str
) -> None:
    assert clase(estatus, subcodigo, temporada) == esperada


def test_traspaso_en_la_misma_semana_gana_la_clase_prioritaria() -> None:
    tabla = es.roster_por_semana(
        roster(
            (1, "p", "A", "WR", "CUT"),
            (1, "p", "B", "WR", "ACT"),
            (2, "q", "A", "QB", "ACT"),
            (2, "q", "B", "QB", "RES"),
            (3, "q", "B", None, "RES"),  # sin posición: se toma la de otra semana
        ),
        [TEMPORADA],
    )
    assert tabla.select("semana", "gsis_id", "equipo", "posicion", "clase").rows() == [
        (1, "p", "B", "WR", es.UNIVERSO),
        (2, "q", "B", "QB", es.RESERVA),
        (3, "q", "B", "QB", es.RESERVA),
    ]


def test_subida_temporal_del_practice_squad_sale_del_universo() -> None:
    corta = [(1, "e", "A", "WR", "DEV"), (2, "e", "A", "WR", "ACT"), (3, "e", "A", "WR", "DEV")]
    larga = [(s, "f", "A", "WR", "ACT" if 1 < s < 6 else "DEV") for s in range(1, 7)]
    tabla = es.sin_elevaciones(es.roster_por_semana(roster(*corta, *larga), [TEMPORADA]))
    universo = tabla.filter(pl.col("clase") == es.UNIVERSO)
    # Un partido entre dos semanas en DEV es una subida; cuatro semanas seguidas ya
    # son un contrato del roster principal.
    assert universo["gsis_id"].unique().to_list() == ["f"]
    assert universo["semana"].to_list() == [2, 3, 4, 5]


def test_manda_la_designacion_mas_grave() -> None:
    lesiones = pl.DataFrame(
        {
            "season": [TEMPORADA] * 4,
            "week": [1, 1, 2, 2],
            "game_type": ["REG", "REG", "REG", "POST"],
            "gsis_id": ["p", "p", "p", "q"],
            "report_status": ["Questionable", "Out", "Doubtful", "Out"],
        }
    )
    tabla = es.designaciones(lesiones, [TEMPORADA])
    assert tabla.select("semana", "gsis_id", "designacion").rows() == [
        (1, "p", "F"),
        (2, "p", "L"),
    ]


@pytest.fixture(scope="module")
def temporada_de_juguete() -> pl.DataFrame:
    """A juega 1, 2, 4 y 5 (descansa en 3); B juega 1 a 4; C juega 3 y 5."""
    juegos = pl.DataFrame(
        {
            "season": [TEMPORADA] * 5,
            "week": [1, 2, 3, 4, 5],
            "game_type": ["REG"] * 5,
            "home_team": ["A", "A", "B", "A", "A"],
            "away_team": ["B", "B", "C", "B", "C"],
        }
    )
    filas = roster(
        # p: S, L, descanso, reserva y regreso.
        (1, "p", "A", "WR", "ACT"),
        (2, "p", "A", "WR", "ACT"),
        (3, "p", "A", "WR", "ACT"),
        (4, "p", "A", "WR", "RES"),
        (5, "p", "A", "WR", "ACT"),
        # c: cortado en la semana 2.
        (1, "c", "A", "QB", "ACT"),
        (2, "c", "A", "QB", "CUT"),
        # a: suspendido en la semana 2 y de vuelta en la 3.
        (1, "a", "B", "RB", "ACT"),
        (2, "a", "B", "RB", "SUS"),
        (3, "a", "B", "RB", "ACT"),
        (4, "a", "B", "RB", "ACT"),
        # t: traspasado de A a B, que juega en la semana de descanso de A.
        (1, "t", "A", "TE", "ACT"),
        (2, "t", "A", "TE", "ACT"),
        (3, "t", "B", "TE", "ACT"),
        (4, "t", "B", "TE", "ACT"),
    )
    lesiones = pl.DataFrame(
        {
            "season": [TEMPORADA],
            "week": [2],
            "game_type": ["REG"],
            "gsis_id": ["p"],
            "report_status": ["Questionable"],
        }
    )
    tabla_pasos = es.pasos(
        es.sin_elevaciones(es.roster_por_semana(filas, [TEMPORADA])),
        es.designaciones(lesiones, [TEMPORADA]),
        es.calendario(juegos, [TEMPORADA]),
    )
    return es.cadenas(tabla_pasos)


def cadenas_de(tabla: pl.DataFrame, jugador: str) -> list[list[tuple]]:
    """(semana, estado, desenlace) de cada cadena del jugador, en orden."""
    filas = tabla.filter(pl.col("gsis_id") == jugador).sort("cadena", "paso")
    return [
        grupo.select("semana", "estado", "desenlace").rows()
        for _, grupo in filas.group_by("cadena", maintain_order=True)
    ]


def test_descanso_designacion_y_reserva(temporada_de_juguete: pl.DataFrame) -> None:
    # La semana 3 no es paso: A no juega. La reserva de 2018 cuenta como R.
    assert cadenas_de(temporada_de_juguete, "p") == [
        [
            (1, "S", "continua"),
            (2, "L", "continua"),
            (4, "R", "continua"),
            (5, "S", "fin_temporada"),
        ]
    ]


def test_corte_agrega_la_fila_absorbente(temporada_de_juguete: pl.DataFrame) -> None:
    assert cadenas_de(temporada_de_juguete, "c") == [[(1, "S", "salida"), (2, "X", None)]]


def test_ausencia_corta_y_empieza_cadena_nueva(temporada_de_juguete: pl.DataFrame) -> None:
    assert cadenas_de(temporada_de_juguete, "a") == [
        [(1, "S", "ausencia")],
        [(3, "S", "continua"), (4, "S", "fin_temporada")],
    ]


def test_traspaso_no_parte_la_cadena(temporada_de_juguete: pl.DataFrame) -> None:
    # Tras la semana 2 el siguiente paso es la 3 con B, no la 4 del calendario de A.
    assert cadenas_de(temporada_de_juguete, "t") == [
        [
            (1, "S", "continua"),
            (2, "S", "continua"),
            (3, "S", "continua"),
            (4, "S", "fin_temporada"),
        ]
    ]


def test_la_temporada_de_juguete_cumple_los_invariantes(
    temporada_de_juguete: pl.DataFrame,
) -> None:
    es.validar(temporada_de_juguete, CONFIG)
    assert temporada_de_juguete.select("gsis_id", "grupo_posicion").unique().sort(
        "gsis_id"
    ).rows() == [
        ("a", "RB"),
        ("c", "QB"),
        ("p", "WR"),
        ("t", "TE"),
    ]


def test_validar_detecta_una_cadena_cortada(temporada_de_juguete: pl.DataFrame) -> None:
    # Sin su último paso, la cadena de t termina en "continua": se perdió una semana.
    cortada = temporada_de_juguete.filter(~((pl.col("gsis_id") == "t") & (pl.col("semana") == 4)))
    with pytest.raises(ValueError, match="continua"):
        es.validar(cortada, CONFIG)
