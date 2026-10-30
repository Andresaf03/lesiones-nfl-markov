"""Etapa `estados`: tabla jugador-semana → estado.

Regla y evidencia en docs/estados.md (E1.2). En resumen:
    R  reserva por lesión: RES 2017-2019, PUP, RSN; desde 2021 RES R01/R48/R04/R05
    F  reporte de lesiones con Out
    L  reporte con Questionable o Doubtful
    S  ACT o INA sin designación
    X  sale del roster: no aparece, CUT, DEV, RET, ... (absorbente)
Si hay varias señales en la misma semana manda R > F > L > S. El paso son las
semanas con partido del equipo según el calendario. Ausencias no médicas (SUS,
EXE, COVID, ...) y el fin de temporada censuran la cadena; si el jugador vuelve
después de salir o de una ausencia, empieza una cadena nueva.

Salidas en datos/procesados/: estados_resumen.parquet (métrica, valor: los
diagnósticos de la construcción) y estados.parquet, una fila por paso de cada cadena:
    cadena, paso, gsis_id, temporada, semana, equipo, posicion, grupo_posicion,
    estado, desenlace
`desenlace` dice qué pasa en la siguiente semana con partido: continua,
salida (la fila siguiente es X), ausencia o fin_temporada (censura). Las filas
X tienen desenlace nulo.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from types import MappingProxyType

import polars as pl

from estocastico.config import Config

log = logging.getLogger(__name__)

GRUPOS_POSICION = MappingProxyType(
    {
        "QB": "QB",
        "RB": "RB",
        "FB": "RB",
        "WR": "WR",
        "TE": "TE",
        "T": "OL",
        "G": "OL",
        "C": "OL",
        "OT": "OL",
        "OG": "OL",
        "OL": "OL",
        "DE": "DL",
        "DT": "DL",
        "NT": "DL",
        "DL": "DL",
        "LB": "LB",
        "ILB": "LB",
        "OLB": "LB",
        "MLB": "LB",
        "CB": "DB",
        "S": "DB",
        "SS": "DB",
        "FS": "DB",
        "DB": "DB",
        "K": "ST",
        "P": "ST",
        "LS": "ST",
        "PR": "ST",
        "KR": "ST",
    }
)
GRUPO_DESCONOCIDO = "OTRO"
TIPO_JUEGO = "REG"  # solo temporada regular: los playoffs no tienen a todos los equipos

# Clase de cada fila de roster; la prioridad resuelve dos filas en la misma semana.
RESERVA, UNIVERSO, CENSURA, SALIDA = "R", "U", "C", "X"
PRIORIDAD_CLASE = MappingProxyType({RESERVA: 0, UNIVERSO: 1, CENSURA: 2, SALIDA: 3})
ESTATUS_UNIVERSO = ("ACT", "INA")
ESTATUS_RESERVA_MEDICA = ("PUP", "RSN")
ESTATUS_SALIDA = ("CUT", "DEV", "RET", "UFA", "RFA", "NWT", "TRC", "TRD", "TRT", "RSR")
SUBCODIGOS_MEDICOS = ("R01", "R48", "R04", "R05")
SUBCODIGO_RETIRO = "R02"
# Los subcódigos aparecen en la semana 8 de 2020; esa temporada queda fuera de la muestra.
PRIMERA_TEMPORADA_CON_SUBCODIGOS = 2020
# Desde 2020 un jugador de practice squad puede subir al activo para un partido y
# regresar; la liga permite hasta 3 subidas por jugador.
MAX_SEMANAS_ELEVACION = 3

# Designación del reporte: estado y gravedad (menor = más grave).
ESTADO_DESIGNACION = MappingProxyType({"Out": "F", "Doubtful": "L", "Questionable": "L"})
GRAVEDAD_DESIGNACION = MappingProxyType({"Out": 0, "Doubtful": 1, "Questionable": 2})

COLUMNAS = (
    "cadena",
    "paso",
    "gsis_id",
    "temporada",
    "semana",
    "equipo",
    "posicion",
    "grupo_posicion",
    "estado",
    "desenlace",
)


def clase_roster() -> pl.Expr:
    """Traduce estatus y subcódigo del roster a R, U, X o C (docs/estados.md, puntos 3 y 4)."""
    estatus, subcodigo = pl.col("status"), pl.col("status_description_abbr")
    reserva_medica = (estatus == "RES") & (
        (pl.col("season") < PRIMERA_TEMPORADA_CON_SUBCODIGOS) | subcodigo.is_in(SUBCODIGOS_MEDICOS)
    )
    salida = estatus.is_in(ESTATUS_SALIDA) | ((estatus == "RES") & (subcodigo == SUBCODIGO_RETIRO))
    return (
        pl.when(reserva_medica | estatus.is_in(ESTATUS_RESERVA_MEDICA))
        .then(pl.lit(RESERVA))
        .when(estatus.is_in(ESTATUS_UNIVERSO))
        .then(pl.lit(UNIVERSO))
        .when(salida)
        .then(pl.lit(SALIDA))
        .otherwise(pl.lit(CENSURA))
    )


def roster_por_semana(rosters: pl.DataFrame, temporadas: Iterable[int]) -> pl.DataFrame:
    """Una fila por jugador-semana con su clase; ante traspasos gana la de mayor prioridad."""
    return (
        rosters.filter(
            pl.col("game_type") == TIPO_JUEGO,
            pl.col("gsis_id").is_not_null(),
            pl.col("season").is_in(list(temporadas)),
        )
        .with_columns(clase_roster().alias("clase"))
        .with_columns(
            pl.col("clase").replace_strict(PRIORIDAD_CLASE, return_dtype=pl.Int8).alias("prioridad")
        )
        .sort("season", "gsis_id", "week", "prioridad", "team", maintain_order=True)
        .unique(["season", "week", "gsis_id"], keep="first", maintain_order=True)
        .select(
            pl.col("season").cast(pl.Int32).alias("temporada"),
            pl.col("week").cast(pl.Int32).alias("semana"),
            "gsis_id",
            pl.col("team").alias("equipo"),
            # Unas pocas filas no traen posición: se usa la del depth chart o la del
            # mismo jugador en otra semana.
            pl.coalesce("position", "depth_chart_position")
            .fill_null(strategy="forward")
            .fill_null(strategy="backward")
            .over("season", "gsis_id")
            .alias("posicion"),
            pl.col("status").alias("estatus"),
            "clase",
        )
    )


def sin_elevaciones(roster: pl.DataFrame) -> pl.DataFrame:
    """Saca del universo las subidas temporales del practice squad.

    Un tramo de semanas seguidas en ACT/INA, entre dos semanas en DEV y de a lo
    más MAX_SEMANAS_ELEVACION, es un jugador de practice squad subido para el
    partido: no tiene contrato del roster principal. Esas semanas pasan a SALIDA.
    """
    jugador = ("temporada", "gsis_id")
    tramo = (*jugador, "tramo")
    marcado = (
        roster.sort(*jugador, "semana")
        .with_columns(
            (pl.col("clase") != pl.col("clase").shift(1).over(jugador))
            .fill_null(True)
            .cum_sum()
            .over(jugador)
            .alias("tramo"),
            pl.col("estatus").shift(1).over(jugador).alias("antes"),
            pl.col("estatus").shift(-1).over(jugador).alias("despues"),
        )
        .with_columns(
            (
                (pl.col("clase") == UNIVERSO)
                & (pl.col("antes").first().over(tramo) == "DEV")
                & (pl.col("despues").last().over(tramo) == "DEV")
                & (pl.len().over(tramo) <= MAX_SEMANAS_ELEVACION)
            ).alias("elevacion")
        )
    )
    return marcado.with_columns(
        pl.when(pl.col("elevacion")).then(pl.lit(SALIDA)).otherwise(pl.col("clase")).alias("clase")
    ).drop("tramo", "antes", "despues", "elevacion")


def designaciones(lesiones: pl.DataFrame, temporadas: Iterable[int]) -> pl.DataFrame:
    """La designación más grave de cada jugador-semana, ya como estado F o L."""
    return (
        lesiones.filter(
            pl.col("game_type") == TIPO_JUEGO,
            pl.col("gsis_id").is_not_null(),
            pl.col("report_status").is_in(list(ESTADO_DESIGNACION)),
        )
        .with_columns(pl.col("season", "week").cast(pl.Int32))
        .filter(pl.col("season").is_in(list(temporadas)))
        .with_columns(
            pl.col("report_status")
            .replace_strict(GRAVEDAD_DESIGNACION, return_dtype=pl.Int8)
            .alias("gravedad")
        )
        .sort("season", "week", "gsis_id", "gravedad")
        .unique(["season", "week", "gsis_id"], keep="first", maintain_order=True)
        .select(
            pl.col("season").alias("temporada"),
            pl.col("week").alias("semana"),
            "gsis_id",
            pl.col("report_status").replace_strict(ESTADO_DESIGNACION).alias("designacion"),
        )
    )


def calendario(juegos: pl.DataFrame, temporadas: Iterable[int]) -> pl.DataFrame:
    """Semanas con partido de cada equipo y su siguiente semana con partido (nula al final)."""
    regulares = juegos.filter(
        pl.col("game_type") == TIPO_JUEGO, pl.col("season").is_in(list(temporadas))
    )
    por_equipo = pl.concat(
        [
            regulares.select("season", "week", pl.col(lado).alias("equipo"))
            for lado in ("home_team", "away_team")
        ]
    )
    return (
        por_equipo.unique()
        .sort("season", "equipo", "week")
        .with_columns(pl.col("week").shift(-1).over("season", "equipo").alias("siguiente"))
        .select(
            pl.col("season").cast(pl.Int32).alias("temporada"),
            pl.col("week").cast(pl.Int32).alias("semana"),
            "equipo",
            pl.col("siguiente").cast(pl.Int32),
        )
    )


def pasos(roster: pl.DataFrame, designados: pl.DataFrame, cal: pl.DataFrame) -> pl.DataFrame:
    """Semanas del universo con partido, su estado y el desenlace en la siguiente semana."""
    jugador = ("temporada", "gsis_id")
    universo = (
        roster.filter(pl.col("clase").is_in([RESERVA, UNIVERSO]))
        .join(cal, on=["temporada", "equipo", "semana"], how="inner")
        .join(designados, on=["temporada", "semana", "gsis_id"], how="left")
        .sort(*jugador, "semana")
        .with_columns(
            pl.when(pl.col("clase") == RESERVA)
            .then(pl.lit("R"))
            .otherwise(pl.col("designacion").fill_null("S"))
            .alias("estado"),
            # Tras un traspaso, el equipo nuevo puede jugar antes que el viejo: el
            # siguiente paso es el primero que llegue, no el calendario del equipo viejo.
            pl.min_horizontal("siguiente", pl.col("semana").shift(-1).over(jugador)).alias(
                "siguiente"
            ),
        )
    )
    proxima = roster.select(
        "temporada",
        pl.col("semana").alias("siguiente"),
        "gsis_id",
        pl.col("clase").alias("clase_siguiente"),
    )
    return universo.join(
        proxima, on=["temporada", "siguiente", "gsis_id"], how="left"
    ).with_columns(
        pl.when(pl.col("siguiente").is_null())
        .then(pl.lit("fin_temporada"))
        .when(pl.col("clase_siguiente").is_in([RESERVA, UNIVERSO]))
        .then(pl.lit("continua"))
        .when(pl.col("clase_siguiente") == CENSURA)
        .then(pl.lit("ausencia"))
        .otherwise(pl.lit("salida"))
        .alias("desenlace")
    )


def cadenas(tabla_pasos: pl.DataFrame) -> pl.DataFrame:
    """Agrupa los pasos en cadenas y agrega la fila X de cada salida."""
    jugador = ("temporada", "gsis_id")
    numeradas = (
        tabla_pasos.sort(*jugador, "semana")
        .with_columns(
            (
                (pl.col("siguiente").shift(1).over(jugador) == pl.col("semana"))
                & (pl.col("desenlace").shift(1).over(jugador) == "continua")
            )
            .fill_null(False)
            .alias("sigue")
        )
        .with_columns((~pl.col("sigue")).cum_sum().over(jugador).alias("k"))
        .with_columns(pl.format("{}-{}-{}", "gsis_id", "temporada", "k").alias("cadena"))
    )
    columnas = [
        "cadena",
        "gsis_id",
        "temporada",
        "semana",
        "equipo",
        "posicion",
        "estado",
        "desenlace",
    ]
    salidas = numeradas.filter(pl.col("desenlace") == "salida").select(
        "cadena",
        "gsis_id",
        "temporada",
        pl.col("siguiente").alias("semana"),
        "equipo",
        "posicion",
        pl.lit("X").alias("estado"),
        pl.lit(None, dtype=pl.String).alias("desenlace"),
    )
    return (
        pl.concat([numeradas.select(columnas), salidas])
        .sort("cadena", "semana")
        .with_columns(
            pl.int_range(pl.len(), dtype=pl.Int32).over("cadena").alias("paso"),
            pl.col("posicion")
            .replace_strict(GRUPOS_POSICION, default=GRUPO_DESCONOCIDO)
            .alias("grupo_posicion"),
        )
        .select(COLUMNAS)
    )


def validar(tabla: pl.DataFrame, config: Config) -> None:
    """Invariantes de la cadena; si alguna falla, no se escribe nada."""
    errores = []
    if not tabla["estado"].is_in(list(config.estados.todos)).all():
        errores.append("hay estados fuera de S, L, F, R, X")
    if tabla.select(COLUMNAS[:-1]).null_count().sum_horizontal().item() > 0:
        errores.append("hay nulos en columnas clave")
    ultimo = tabla.with_columns((pl.col("paso") == pl.col("paso").max().over("cadena")).alias("u"))
    if ultimo.filter(pl.col("estado") == "X", ~pl.col("u")).height > 0:
        errores.append("X aparece antes del final de una cadena")
    if tabla.select("temporada", "semana", "gsis_id").is_duplicated().any():
        errores.append("un jugador aparece dos veces en la misma semana")
    # Una cadena solo termina por salida, ausencia o fin de temporada; si su último
    # paso dice "continua", se cortó sin registrar por qué (por ejemplo, un traspaso).
    finales = ultimo.filter(pl.col("u"), pl.col("estado") != "X")
    if finales.filter(pl.col("desenlace") == "continua").height > 0:
        errores.append("hay cadenas que terminan con desenlace 'continua'")
    if errores:
        raise ValueError("estados.parquet inválido: " + "; ".join(errores))


def diagnosticar(
    tabla: pl.DataFrame, roster: pl.DataFrame, designados: pl.DataFrame, cal: pl.DataFrame
) -> dict[str, float]:
    """Calcula y registra lo que docs/estados.md y PLAN.md piden vigilar."""
    universo = roster.filter(pl.col("clase").is_in([RESERVA, UNIVERSO]))
    finales = (
        tabla.group_by("cadena")
        .agg(pl.col("estado").last(), pl.col("desenlace").last())
        .with_columns(
            pl.when(pl.col("estado") == "X")
            .then(pl.lit("X"))
            .otherwise(pl.col("desenlace"))
            .alias("fin")
        )
    )
    resumen = {
        "filas": tabla.height,
        "cadenas": tabla["cadena"].n_unique(),
        "jugadores": tabla["gsis_id"].n_unique(),
        "sin_partido": universo.join(cal, on=["temporada", "equipo", "semana"], how="anti").height,
        "designaciones": designados.height,
        "designaciones_emparejadas": designados.join(
            tabla, on=["temporada", "semana", "gsis_id"], how="semi"
        ).height,
        **{f"fin_{fin}": n for fin, n in finales.group_by("fin").len().iter_rows()},
    }
    for nombre, valor in resumen.items():
        log.info("%s: %s", nombre, f"{valor:,}")
    otros = (
        tabla.filter(pl.col("grupo_posicion") == GRUPO_DESCONOCIDO)["posicion"].unique().to_list()
    )
    if otros:
        log.warning("posiciones sin grupo: %s", sorted(map(str, otros)))
    conteo = (
        tabla.group_by("temporada", "estado")
        .len()
        .pivot(on="estado", index="temporada", values="len", sort_columns=True)
    )
    log.info("filas por temporada y estado:\n%s", conteo.sort("temporada"))
    return resumen


def ejecutar(config: Config) -> None:
    crudos, temporadas = config.rutas.crudos, config.muestra.todas
    completo = roster_por_semana(pl.read_parquet(crudos / "rosters_weekly.parquet"), temporadas)
    roster = sin_elevaciones(completo)
    elevadas = (completo["clase"] == UNIVERSO).sum() - (roster["clase"] == UNIVERSO).sum()
    log.info("semanas de subida temporal desde practice squad (fuera): %s", f"{elevadas:,}")
    designados = designaciones(pl.read_parquet(crudos / "injuries.parquet"), temporadas)
    cal = calendario(pl.read_parquet(crudos / "schedules.parquet"), temporadas)
    tabla = cadenas(pasos(roster, designados, cal))
    validar(tabla, config)
    ruta = config.rutas.procesados / "estados.parquet"
    tabla.write_parquet(ruta)
    resumen = {
        "subidas_practice_squad": int(elevadas),
        **diagnosticar(tabla, roster, designados, cal),
    }
    pl.DataFrame(
        {"metrica": list(resumen), "valor": [float(v) for v in resumen.values()]}
    ).write_parquet(config.rutas.procesados / "estados_resumen.parquet")
