"""Etapa `estados`: tabla jugador-semana → estado.

Regla preliminar (specs.md, sección 3), a confirmar con el EDA de F1:
    R  roster en reserva por lesión (IR, PUP)
    F  reporte de lesiones con Out
    L  reporte con Questionable o Doubtful
    S  roster activo sin designación
    X  el jugador ya no aparece en ningún roster (absorbente)
Si hay varias señales en la misma semana manda R > F > L > S. Las semanas de
descanso se omiten: `paso` numera solo semanas con juego del equipo.

Salida: datos/procesados/estados.parquet con columnas
    gsis_id, temporada, semana, paso, posicion, grupo_posicion, estado
"""

from __future__ import annotations

from types import MappingProxyType

import polars as pl

from estocastico.config import Config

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
    }
)


def asignar_estado(rosters: pl.DataFrame, lesiones: pl.DataFrame) -> pl.DataFrame:
    """Une roster semanal y reporte de lesiones y asigna un estado por jugador-semana."""
    raise NotImplementedError("F1: regla de estados")


def ejecutar(config: Config) -> None:
    raise NotImplementedError("F1: construir datos/procesados/estados.parquet")
