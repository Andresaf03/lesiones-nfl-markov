"""Etapa `estados`: tabla jugador-semana → estado.

Regla y evidencia en docs/estados.md (E1.2). En resumen:
    R  reserva por lesión: RES 2016-2019, PUP, RSN; desde 2020 RES R01/R48/R04/R05
    F  reporte de lesiones con Out
    L  reporte con Questionable o Doubtful
    S  ACT o INA sin designación
    X  sale del roster: no aparece, CUT, DEV, RET, ... (absorbente)
Si hay varias señales en la misma semana manda R > F > L > S. Las semanas de
descanso se omiten: `paso` numera solo semanas con juego del equipo. Ausencias
no médicas (SUS, EXE, COVID, ...) y el fin de temporada censuran la cadena.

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
