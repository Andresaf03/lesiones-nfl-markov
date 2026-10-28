"""Etapa `descargar`: nflverse → datos/crudos/<tabla>.parquet.

Descarga una vez y reutiliza: si el Parquet ya existe no lo vuelve a bajar
(la red es lenta). Tablas:
    injuries        nflreadpy.load_injuries(temporadas)        desde 2009
    rosters_weekly  nflreadpy.load_rosters_weekly(temporadas)  desde 2002
    contracts       nflreadpy.load_contracts()                 OverTheCap, sin filtro
"""

from __future__ import annotations

import polars as pl

from estocastico.config import Config

TABLAS: tuple[str, ...] = ("injuries", "rosters_weekly", "contracts")


def descargar_tabla(nombre: str, temporadas: tuple[int, ...]) -> pl.DataFrame:
    """Llama a `nflreadpy.load_<nombre>`; `contracts` no recibe temporadas."""
    raise NotImplementedError("F1: descarga con nflreadpy")


def ejecutar(config: Config) -> None:
    raise NotImplementedError("F1: guardar injuries, rosters_weekly y contracts en datos/crudos/")
