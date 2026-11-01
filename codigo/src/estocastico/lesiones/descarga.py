"""Etapa `descargar`: nflverse → datos/crudos/<tabla>.parquet.

Descarga una vez y reutiliza: si el Parquet ya existe y cubre las temporadas
de la muestra, no se vuelve a bajar (la red es lenta). Para forzar una
descarga basta con borrar el archivo. Las tablas de la v2 solo se piden desde
la temporada que necesitan (DESDE). Tablas:
    injuries        nflreadpy.load_injuries(temporadas)        desde 2009
    rosters_weekly  nflreadpy.load_rosters_weekly(temporadas)  desde 2002
    schedules       nflreadpy.load_schedules(temporadas)       desde 1999
    contracts       nflreadpy.load_contracts()                 OverTheCap, sin filtro
    snap_counts     nflreadpy.load_snap_counts(temporadas)     desde 2016 (v2: rol previo)
    players         nflreadpy.load_players()                   sin filtro (v2: edad e id de PFR)
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from pathlib import Path
from types import MappingProxyType

import nflreadpy as nfl
import polars as pl

from estocastico.config import Config

log = logging.getLogger(__name__)

Cargador = Callable[[tuple[int, ...]], pl.DataFrame]

CARGADORES: MappingProxyType[str, Cargador] = MappingProxyType(
    {
        "injuries": lambda temporadas: nfl.load_injuries(list(temporadas)),
        "rosters_weekly": lambda temporadas: nfl.load_rosters_weekly(list(temporadas)),
        "schedules": lambda temporadas: nfl.load_schedules(list(temporadas)),
        "contracts": lambda _temporadas: nfl.load_contracts(),
        "snap_counts": lambda temporadas: nfl.load_snap_counts(list(temporadas)),
        "players": lambda _temporadas: nfl.load_players(),
    }
)
POR_TEMPORADA: frozenset[str] = frozenset(
    {"injuries", "rosters_weekly", "schedules", "snap_counts"}
)
# El rol de 2017 sale de 2016; los snap counts de nflverse empiezan en 2013.
DESDE: MappingProxyType[str, int] = MappingProxyType({"snap_counts": 2016})


def pedidas(nombre: str, temporadas: tuple[int, ...]) -> tuple[int, ...]:
    """Las temporadas que se le piden a una tabla: todas, salvo las anteriores a DESDE."""
    return tuple(t for t in temporadas if t >= DESDE.get(nombre, t))


def temporadas_en(tabla: pl.DataFrame | pl.LazyFrame) -> frozenset[int]:
    # injuries trae `season` como flotante; se compara como entero.
    columna = tabla.lazy().select(pl.col("season").cast(pl.Int64).unique()).collect()
    return frozenset(columna.to_series().to_list())


def faltantes(nombre: str, presentes: frozenset[int], pedidas: Iterable[int]) -> frozenset[int]:
    """Temporadas pedidas que la tabla no trae; vacío si la tabla no es por temporada."""
    if nombre not in POR_TEMPORADA:
        return frozenset()
    return frozenset(pedidas) - presentes


def esta_al_dia(nombre: str, ruta: Path, temporadas: tuple[int, ...]) -> bool:
    if not ruta.exists():
        return False
    presentes = temporadas_en(pl.scan_parquet(ruta)) if nombre in POR_TEMPORADA else frozenset()
    return not faltantes(nombre, presentes, temporadas)


def guardar(tabla: pl.DataFrame, ruta: Path) -> None:
    """Escribe a un temporal y renombra: una descarga cortada nunca deja un Parquet a medias."""
    temporal = ruta.with_suffix(".parquet.tmp")
    tabla.write_parquet(temporal)
    temporal.replace(ruta)


def resumen(nombre: str, tabla: pl.DataFrame) -> str:
    base = f"{nombre}: {tabla.height:,} filas, {tabla.width} columnas"
    if nombre not in POR_TEMPORADA:
        return base
    por_temporada = tabla.group_by(pl.col("season").cast(pl.Int64)).len().sort("season")
    detalle = ", ".join(f"{t}: {n:,}" for t, n in por_temporada.iter_rows())
    return f"{base} | {detalle}"


def descargar(nombre: str, temporadas: tuple[int, ...]) -> pl.DataFrame:
    tabla = CARGADORES[nombre](temporadas)
    if tabla.is_empty():
        raise ValueError(f"{nombre}: nflreadpy devolvió una tabla vacía")
    presentes = temporadas_en(tabla) if nombre in POR_TEMPORADA else frozenset()
    sin_datos = faltantes(nombre, presentes, temporadas)
    if sin_datos:
        raise ValueError(f"{nombre}: faltan temporadas {sorted(sin_datos)}")
    return tabla


def ejecutar(config: Config) -> None:
    for nombre in CARGADORES:
        temporadas = pedidas(nombre, config.muestra.descarga)
        ruta = config.rutas.crudos / f"{nombre}.parquet"
        if esta_al_dia(nombre, ruta, temporadas):
            log.info("%s: ya está en %s, no se descarga", nombre, ruta.name)
            continue
        alcance = f"{len(temporadas)} temporadas" if nombre in POR_TEMPORADA else "tabla completa"
        log.info("%s: descargando %s", nombre, alcance)
        tabla = descargar(nombre, temporadas)
        guardar(tabla, ruta)
        log.info("%s (%.1f MB)", resumen(nombre, tabla), ruta.stat().st_size / 1e6)
