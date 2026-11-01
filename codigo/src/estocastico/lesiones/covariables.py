"""Etapa `covariables` (v2): edad, rol previo y novato por jugador-temporada.

Una fila por cada (gsis_id, temporada) de estados.parquet. Definición y
cobertura en docs/covariables.md:
    edad        años, con decimales, al 1 de septiembre de la temporada
                (players.birth_date).
    rol_previo  carga de la temporada anterior: promedio, en los partidos que
                jugó (al menos un snap), de la fracción de snaps de su equipo.
                ST usa equipos especiales; los demás grupos, la mayor entre
                ofensiva y defensiva. Vale 0 si no jugó la temporada anterior.
                En las temporadas de prueba es el de la última de
                entrenamiento (2025 usa 2023, no 2024): ninguna temporada de
                prueba entra como covariable de otra.
    novato      es su primera temporada (players.rookie_season).
El rol se promedia en los partidos jugados y no en todos los del equipo: si no,
quien se perdió media temporada por lesión tendría rol bajo por haberse
lesionado, y la covariable mezclaría la propensión que se quiere separar.

Faltantes: sin fecha de nacimiento, la edad es la mediana de su grupo y
temporada; sin id de PFR (y sin ser novato), el rol es la media de los veteranos de su grupo y
temporada. Las columnas edad_imputada y rol_imputado lo marcan.

Salida en datos/procesados/covariables.parquet: gsis_id, temporada, grupo,
edad, rol_previo, novato, edad_imputada, rol_imputado.
"""

from __future__ import annotations

import logging

import polars as pl

from estocastico.config import Config
from estocastico.lesiones.estados import TIPO_JUEGO

log = logging.getLogger(__name__)

GRUPO_ESPECIALES = "ST"  # su carga se mide con los snaps de equipos especiales
EDAD_MINIMA, EDAD_MAXIMA = 19, 50  # Vinatieri pateó en 2019 con 46; fuera de esto, el dato está mal
# Guardas de cobertura con margen amplio: solo saltan si se rompe el cruce de ids o la tabla
# de jugadores queda vieja. Hoy los veteranos con rol > 0 son de 75% a 92% por temporada y las
# edades imputadas, 0.14% de las filas.
ROL_POSITIVO_MINIMO = 0.5
EDAD_IMPUTADA_MAXIMA = 0.02


def jugador_temporada(estados: pl.DataFrame) -> pl.DataFrame:
    """(gsis_id, temporada) con el grupo de posición más frecuente de esa temporada."""
    return (
        estados.filter(pl.col("estado") != "X")
        .group_by("gsis_id", "temporada")
        .agg(pl.col("grupo_posicion").mode().sort().first().alias("grupo"))
        .sort("gsis_id", "temporada")
    )


def rol_por_temporada(snaps: pl.DataFrame) -> pl.DataFrame:
    """Por (pfr_id, temporada): fracción media de snaps en los partidos que jugó.

    rol_od es la mayor entre ofensiva y defensiva; rol_st, equipos especiales.
    Si un jugador aparece dos veces en una semana se toma su mayor fracción.
    """
    por_partido = (
        snaps.filter(pl.col("game_type") == TIPO_JUEGO)
        .with_columns(pl.col("offense_pct", "defense_pct", "st_pct").fill_null(0).clip(0, 1))
        .group_by("pfr_player_id", "season", "week")
        .agg(pl.col("offense_pct", "defense_pct", "st_pct").max())
        # Orden fijo: la media de abajo suma en este orden y así no cambia en el último bit.
        .sort("pfr_player_id", "season", "week")
    )
    return (
        por_partido.group_by("pfr_player_id", "season")
        .agg(
            pl.max_horizontal("offense_pct", "defense_pct").mean().alias("rol_od"),
            pl.col("st_pct").mean().alias("rol_st"),
        )
        .rename({"pfr_player_id": "pfr_id", "season": "temporada_rol"})
    )


def construir(
    estados: pl.DataFrame, jugadores: pl.DataFrame, snaps: pl.DataFrame, ultima_entrenamiento: int
) -> pl.DataFrame:
    """Tabla de covariables antes de imputar; ver el docstring del módulo."""
    datos = jugadores.select(
        "gsis_id",
        "pfr_id",
        pl.col("birth_date").str.to_date(strict=False).alias("nacimiento"),
        "rookie_season",
    )
    filas = (
        jugador_temporada(estados)
        .join(datos, on="gsis_id", how="left")
        .with_columns(
            (
                (pl.date(pl.col("temporada"), 9, 1) - pl.col("nacimiento")).dt.total_days() / 365.25
            ).alias("edad"),
            (pl.col("rookie_season") == pl.col("temporada")).fill_null(False).alias("novato"),
            pl.min_horizontal(pl.col("temporada") - 1, ultima_entrenamiento).alias("temporada_rol"),
        )
        .join(rol_por_temporada(snaps), on=["pfr_id", "temporada_rol"], how="left")
    )
    rol = (
        pl.when(pl.col("grupo") == GRUPO_ESPECIALES)
        .then(pl.col("rol_st"))
        .otherwise(pl.col("rol_od"))
    )
    return filas.with_columns(
        # Sin snaps la temporada anterior: no jugó, rol 0. Sin id de PFR no se sabe.
        pl.when(pl.col("pfr_id").is_null() & ~pl.col("novato"))
        .then(None)
        .otherwise(rol.fill_null(0.0))
        .alias("rol_previo")
    ).select("gsis_id", "temporada", "grupo", "edad", "rol_previo", "novato")


def imputar(tabla: pl.DataFrame) -> pl.DataFrame:
    """Edad con la mediana y rol con la media de su grupo y temporada; marca lo imputado.

    Solo se imputa el rol de veteranos, así que su media no cuenta a los novatos,
    cuyo rol es 0 por definición.
    """
    por = ["grupo", "temporada"]
    rol_veteranos = pl.col("rol_previo").filter(~pl.col("novato")).mean().over(por)
    return tabla.with_columns(
        pl.col("edad").is_null().alias("edad_imputada"),
        pl.col("rol_previo").is_null().alias("rol_imputado"),
        pl.col("edad").fill_null(pl.col("edad").median().over(por)),
        pl.col("rol_previo").fill_null(rol_veteranos),
    )


def validar(tabla: pl.DataFrame) -> None:
    if tabla.select("gsis_id", "temporada").is_duplicated().any():
        raise ValueError("covariables: hay más de una fila por jugador y temporada")
    if tabla.select(pl.col("edad", "rol_previo").is_null().any()).row(0) != (False, False):
        raise ValueError("covariables: quedaron faltantes después de imputar")
    fuera = tabla.filter(~pl.col("edad").is_between(EDAD_MINIMA, EDAD_MAXIMA))
    if fuera.height:
        raise ValueError(f"covariables: {fuera.height} edades fuera de rango")
    if not tabla["rol_previo"].is_between(0, 1).all():
        raise ValueError("covariables: rol fuera de [0, 1]")


def validar_cobertura(tabla: pl.DataFrame) -> None:
    """Guardas de escala para los datos reales; en una tabla de juguete no aplican."""
    # Si los ids de PFR dejan de cruzar, todo veterano queda con rol 0 y el rango no lo detecta.
    rol_positivo = (
        tabla.filter(~pl.col("novato"))
        .group_by("temporada")
        .agg((pl.col("rol_previo") > 0).mean().alias("fraccion"))
        .filter(pl.col("fraccion") < ROL_POSITIVO_MINIMO)
    )
    if rol_positivo.height:
        raise ValueError(
            f"covariables: pocos veteranos con rol > 0 en {sorted(rol_positivo['temporada'])}; "
            "revisar el cruce de snap_counts con players"
        )
    # Quien falta en players (tabla vieja) llega sin fecha de nacimiento ni temporada de novato.
    if tabla["edad_imputada"].mean() > EDAD_IMPUTADA_MAXIMA:
        raise ValueError(
            "covariables: demasiadas edades imputadas; borrar datos/crudos/players.parquet "
            "y volver a descargar"
        )


def ejecutar(config: Config) -> None:
    crudos = config.rutas.crudos
    estados = pl.read_parquet(config.rutas.procesados / "estados.parquet")
    tabla = imputar(
        construir(
            estados,
            pl.read_parquet(crudos / "players.parquet"),
            pl.read_parquet(crudos / "snap_counts.parquet"),
            max(config.muestra.entrenamiento),
        )
    )
    validar(tabla)
    validar_cobertura(tabla)
    # Los joins no conservan el orden: se fija para que el archivo sea el mismo en cada corrida.
    tabla.sort("gsis_id", "temporada").write_parquet(
        config.rutas.procesados / "covariables.parquet"
    )
    log.info(
        "%s jugador-temporadas; novatos %s; edad imputada %d; rol imputado %d; "
        "sin snaps la temporada anterior (rol 0, sin ser novatos) %s",
        f"{tabla.height:,}",
        f"{tabla['novato'].sum():,}",
        tabla["edad_imputada"].sum(),
        tabla["rol_imputado"].sum(),
        f"{tabla.filter(~pl.col('novato'), pl.col('rol_previo') == 0).height:,}",
    )
