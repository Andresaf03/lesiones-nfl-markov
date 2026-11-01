"""CLI por etapas: `python -m estocastico <etapa>`.

Cada etapa vive en `estocastico.lesiones.<modulo>` y expone `ejecutar(config)`.
`todo` corre las etapas en orden y se detiene en la primera que falle.
"""

from __future__ import annotations

import argparse
import importlib
import logging
import sys
from dataclasses import dataclass

from estocastico.config import CONFIG, Config

log = logging.getLogger("estocastico")


@dataclass(frozen=True)
class Etapa:
    nombre: str
    modulo: str
    descripcion: str


ETAPAS: tuple[Etapa, ...] = (
    Etapa("descargar", "descarga", "nflverse a datos/crudos/*.parquet"),
    Etapa("estados", "estados", "jugador-semana a estado (S, L, F, R, X)"),
    Etapa("covariables", "covariables", "v2: edad, rol previo y novato por jugador-temporada"),
    Etapa("ajustar", "ajuste", "M1 agrupado, M2 por posición, M3 fragilidad"),
    Etapa("m3x", "m3x", "v2: fragilidad ajustada por edad y rol"),
    Etapa("hipotesis", "hipotesis", "pruebas H1 a H4 y H6"),
    Etapa("actuarial", "actuarial", "semanas esperadas y prima del seguro"),
    Etapa("validar", "validacion", "H5: M0 contra M2+M3 en temporadas de prueba"),
    Etapa("figuras", "figuras", "figuras PDF y tablas .tex en resultados/"),
)


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m estocastico",
        description="Lesiones NFL como cadena de Markov multiestado.",
    )
    sub = parser.add_subparsers(dest="etapa", required=True, metavar="etapa")
    for etapa in ETAPAS:
        sub.add_parser(etapa.nombre, help=etapa.descripcion)
    sub.add_parser("todo", help="todas las etapas en orden")
    return parser


def correr(etapa: Etapa, config: Config) -> None:
    modulo = importlib.import_module(f"estocastico.lesiones.{etapa.modulo}")
    log.info("=== %s ===", etapa.nombre)
    modulo.ejecutar(config)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )
    args = construir_parser().parse_args(argv)
    seleccion = (
        ETAPAS if args.etapa == "todo" else tuple(e for e in ETAPAS if e.nombre == args.etapa)
    )
    CONFIG.rutas.crear()
    for etapa in seleccion:
        try:
            correr(etapa, CONFIG)
        except Exception:
            log.exception("Etapa '%s' falló", etapa.nombre)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
