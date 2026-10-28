"""EDA de E1.2: evidencia de la regla de estados (docs/estados.md).

Imprime las tablas que respaldan cada decisión de docs/estados.md. Lee todas
las temporadas de datos/crudos/ (no solo la muestra, para mostrar por qué se
corta en 2016) y no escribe nada.

    uv run --project codigo python codigo/scripts/eda_estados.py
"""

from __future__ import annotations

import polars as pl

from estocastico.config import CONFIG

DESIGNACIONES = ("Out", "Doubtful", "Questionable")
SUBCODIGOS_MEDICOS = ("R01", "R48", "R04", "R05")
PRIORIDAD_ESTATUS = {"RES": 0, "ACT": 1, "INA": 2}


def cargar() -> tuple[pl.DataFrame, pl.DataFrame]:
    crudos = CONFIG.rutas.crudos
    rosters = pl.read_parquet(crudos / "rosters_weekly.parquet").filter(
        pl.col("game_type") == "REG", pl.col("gsis_id").is_not_null()
    )
    lesiones = (
        pl.read_parquet(crudos / "injuries.parquet")
        .filter(pl.col("game_type") == "REG")
        .with_columns(pl.col("season", "week").cast(pl.Int32))
    )
    return rosters, lesiones


def por_temporada(tabla: pl.DataFrame, fila: str) -> pl.DataFrame:
    """Conteo de `fila` (columnas = temporadas)."""
    return (
        tabla.with_columns(pl.col(fila).fill_null("-"))
        .pivot(
            on="season", index=fila, values="gsis_id", aggregate_function="len", sort_columns=True
        )
        .fill_null(0)
        .sort(fila)
    )


def semanas_por_equipo(rosters: pl.DataFrame) -> pl.DataFrame:
    """Semanas con filas por equipo: si es menor al calendario, la de descanso no aparece."""
    return (
        rosters.group_by("season", "team")
        .agg(
            pl.col("week").n_unique().alias("semanas_con_filas"),
            pl.col("week").max().alias("ultima"),
        )
        .group_by("season")
        .agg(
            pl.col("semanas_con_filas").min().alias("min"),
            pl.col("semanas_con_filas").max().alias("max"),
            pl.col("ultima").max(),
        )
        .sort("season")
    )


def equipos_con_filas_cada_semana(rosters: pl.DataFrame) -> pl.DataFrame:
    """Desde 2016: equipos con filas en todas las semanas, es decir, sin hueco de descanso."""
    semanas = (
        rosters.filter(pl.col("season") >= 2016)
        .group_by("season", "team")
        .agg(pl.col("week").n_unique().alias("semanas_con_filas"))
    )
    calendario = rosters.group_by("season").agg(pl.col("week").max().alias("semanas_calendario"))
    return (
        semanas.join(calendario, on="season")
        .filter(pl.col("semanas_con_filas") == pl.col("semanas_calendario"))
        .sort("season", "team")
    )


def una_fila_por_jugador_semana(rosters: pl.DataFrame) -> pl.DataFrame:
    """Con dos filas en la misma semana (traspasos) se queda la del universo (RES, ACT, INA).

    El orden es total y estable para que las cifras no cambien entre corridas.
    """
    return (
        rosters.with_columns(
            pl.col("status_description_abbr").fill_null("-").alias("subcodigo"),
            pl.col("status")
            .replace_strict(PRIORIDAD_ESTATUS, default=len(PRIORIDAD_ESTATUS), return_dtype=pl.Int8)
            .alias("prioridad"),
        )
        .sort("season", "gsis_id", "week", "prioridad", "team", maintain_order=True)
        .unique(["season", "week", "gsis_id"], keep="first", maintain_order=True)
    )


def subcodigos_medicos(rosters: pl.DataFrame) -> pl.DataFrame:
    """Desde 2020: fracción de filas RES con subcódigo médico, por temporada."""
    return (
        rosters.filter(pl.col("season") >= 2020, pl.col("status") == "RES")
        .group_by("season")
        .agg(
            pl.len().alias("filas_res"),
            pl.col("status_description_abbr").is_in(SUBCODIGOS_MEDICOS).sum().alias("medicas"),
        )
        .with_columns((pl.col("medicas") / pl.col("filas_res")).round(3).alias("fraccion"))
        .sort("season")
    )


def entradas_a_reserva(rosters: pl.DataFrame, lesiones: pl.DataFrame) -> pl.DataFrame:
    """Pasos ACT/INA → RES y fracción con designación de lesión en esa semana o las 2 previas.

    Un subcódigo médico debería parecerse a R01 (IR); uno administrativo (COVID,
    permisos) debería tener una fracción mucho menor.
    """
    designados = (
        lesiones.filter(pl.col("report_status").is_in(DESIGNACIONES))
        .select("season", "week", "gsis_id")
        .unique()
    )
    marcas = [
        designados.with_columns(
            (pl.col("week") + rezago).alias("week"), pl.lit(True).alias(f"d{rezago}")
        )
        for rezago in (0, 1, 2)
    ]
    entradas = (
        una_fila_por_jugador_semana(rosters.filter(pl.col("season") >= 2016))
        .with_columns(pl.col("status").shift(1).over("season", "gsis_id").alias("previo"))
        .filter(pl.col("status") == "RES", pl.col("previo").is_in(["ACT", "INA"]))
    )
    for marca in marcas:
        entradas = entradas.join(marca, on=["season", "week", "gsis_id"], how="left")
    return (
        entradas.with_columns(
            pl.any_horizontal(pl.col("d0", "d1", "d2").fill_null(False)).alias("designado"),
            pl.when(pl.col("season") < 2020)
            .then(pl.lit("2016-2019"))
            .otherwise(pl.lit("2020-2025"))
            .alias("periodo"),
        )
        .group_by("periodo", "subcodigo")
        .agg(
            pl.len().alias("entradas"), pl.col("designado").mean().round(2).alias("frac_designado")
        )
        .filter(pl.col("entradas") >= 10)
        .sort("periodo", "entradas", descending=[False, True])
    )


def perfil_subcodigos(rosters: pl.DataFrame) -> pl.DataFrame:
    """Desde 2020, por subcódigo de RES: si arranca en semana 1, duración y regreso a activo."""
    filas = una_fila_por_jugador_semana(rosters.filter(pl.col("season") >= 2020))
    tramos = (
        filas.filter(pl.col("status") == "RES")
        .group_by("season", "gsis_id", "subcodigo")
        .agg(
            pl.col("week").min().alias("inicio"),
            pl.col("week").max().alias("fin"),
            pl.len().alias("semanas"),
        )
    )
    ultima_activa = (
        filas.filter(pl.col("status").is_in(["ACT", "INA"]))
        .group_by("season", "gsis_id")
        .agg(pl.col("week").max().alias("ultima_activa"))
    )
    return (
        tramos.join(ultima_activa, on=["season", "gsis_id"], how="left")
        .with_columns((pl.col("ultima_activa") > pl.col("fin")).fill_null(False).alias("vuelve"))
        .group_by("subcodigo")
        .agg(
            pl.len().alias("jugador_temporada"),
            (pl.col("inicio") == 1).mean().round(2).alias("desde_semana_1"),
            pl.col("semanas").median().alias("mediana_semanas"),
            pl.col("vuelve").mean().round(2).alias("vuelve_a_activo"),
        )
        .sort(["jugador_temporada", "subcodigo"], descending=[True, False])
    )


def activos_primeras_semanas(rosters: pl.DataFrame) -> pl.DataFrame:
    """Filas ACT en las semanas 1 a 4 de 2016 a 2019: la semana 1 de 2016 sale inflada."""
    return (
        rosters.filter(pl.col("season").is_between(2016, 2019), pl.col("week") <= 4)
        .filter(pl.col("status") == "ACT")
        .pivot(
            on="week", index="season", values="gsis_id", aggregate_function="len", sort_columns=True
        )
        .sort("season")
    )


def subcodigos_2020_por_semana(rosters: pl.DataFrame) -> pl.DataFrame:
    """Subcódigos de RES en 2020 por semana: no existen antes de la semana 8."""
    return por_temporada(
        rosters.filter(pl.col("season") == 2020, pl.col("status") == "RES").with_columns(
            pl.col("week").alias("season")
        ),
        "status_description_abbr",
    )


def subidas_desde_practice_squad(rosters: pl.DataFrame) -> pl.DataFrame:
    """Semanas en ACT con DEV la semana anterior y la siguiente, por temporada.

    Es el patrón de la subida temporal para un partido, que la liga permite desde 2020.
    """
    return (
        una_fila_por_jugador_semana(rosters)
        .with_columns(
            pl.col("status").shift(1).over("season", "gsis_id").alias("antes"),
            pl.col("status").shift(-1).over("season", "gsis_id").alias("despues"),
        )
        .filter(pl.col("status") == "ACT", pl.col("antes") == "DEV", pl.col("despues") == "DEV")
        .group_by("season")
        .len()
        .sort("season")
    )


def main() -> None:
    pl.Config.set_tbl_rows(60)
    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_width_chars(220)
    pl.Config.set_tbl_hide_dataframe_shape(True)
    rosters, lesiones = cargar()
    reserva = rosters.filter(pl.col("status") == "RES")
    tablas = {
        "1. Designación del reporte de lesiones por temporada": por_temporada(
            lesiones, "report_status"
        ),
        "2. Estatus del roster por temporada": por_temporada(rosters, "status"),
        "3. Subcódigo de RES por temporada": por_temporada(reserva, "status_description_abbr"),
        "4. Semanas con filas por equipo (descansos)": semanas_por_equipo(rosters),
        "5. Entradas a reserva con designación previa": entradas_a_reserva(rosters, lesiones),
        "6. Perfil de subcódigos de RES desde 2020": perfil_subcodigos(rosters),
        "7. Fracción de filas RES con subcódigo médico": subcodigos_medicos(rosters),
        "8. Equipos con filas en todas las semanas (sin hueco de descanso)": (
            equipos_con_filas_cada_semana(rosters)
        ),
        "9. Filas ACT en las semanas 1 a 4, de 2016 a 2019": activos_primeras_semanas(rosters),
        "10. Subcódigos de RES en 2020 por semana (columnas = semanas)": (
            subcodigos_2020_por_semana(rosters)
        ),
        "11. Subidas de una semana desde practice squad (DEV → ACT → DEV)": (
            subidas_desde_practice_squad(rosters)
        ),
    }
    for titulo, tabla in tablas.items():
        print(f"\n## {titulo}\n{tabla}")


if __name__ == "__main__":
    main()
