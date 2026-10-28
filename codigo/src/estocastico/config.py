"""Configuración central: rutas, muestra, estados y semilla.

Ninguna etapa define constantes propias; todo sale de aquí. Las rutas se
resuelven desde la raíz del repositorio, así que el código corre igual desde
`make` en la raíz o desde `codigo/`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

# config.py → estocastico → src → codigo → raíz del repositorio
RAIZ = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Rutas:
    crudos: Path = RAIZ / "datos" / "crudos"
    intermedios: Path = RAIZ / "datos" / "intermedios"
    procesados: Path = RAIZ / "datos" / "procesados"
    figuras: Path = RAIZ / "resultados" / "figuras"
    tablas: Path = RAIZ / "resultados" / "tablas"

    def crear(self) -> None:
        for ruta in (self.crudos, self.intermedios, self.procesados, self.figuras, self.tablas):
            ruta.mkdir(parents=True, exist_ok=True)


ETIQUETAS_ESTADO = MappingProxyType(
    {
        "S": "Disponible",
        "L": "Limitado (Questionable/Doubtful)",
        "F": "Fuera (Out)",
        "R": "Reserva por lesión (IR/PUP)",
        "X": "Salida del roster",
    }
)


@dataclass(frozen=True)
class Estados:
    """Espacio de estados de la cadena (specs.md, sección 3). El orden fija los índices."""

    todos: tuple[str, ...] = ("S", "L", "F", "R", "X")
    transitorios: tuple[str, ...] = ("S", "L", "F", "R")
    absorbentes: tuple[str, ...] = ("X",)
    disponibles: tuple[str, ...] = ("S", "L")
    cubiertos_por_seguro: tuple[str, ...] = ("F", "R")

    def indice(self, estado: str) -> int:
        return self.todos.index(estado)

    def indices(self, estados: tuple[str, ...]) -> tuple[int, ...]:
        return tuple(self.indice(e) for e in estados)


@dataclass(frozen=True)
class Muestra:
    # Desde 2017 y sin 2020 (docs/estados.md): antes de 2016 cambian "Probable", las
    # filas de descanso y los códigos; 2016 trae la semana 1 inflada y en 2020 los
    # subcódigos de reserva empiezan en la semana 8.
    entrenamiento: tuple[int, ...] = (2017, 2018, 2019, 2021, 2022, 2023)
    prueba: tuple[int, ...] = (2024, 2025)
    # Se bajan también las temporadas excluidas: el EDA de docs/estados.md las usa
    # como evidencia de por qué quedan fuera.
    descarga: tuple[int, ...] = tuple(range(2012, 2026))
    tipo_juego: str = "REG"
    # 16 juegos y 17 semanas hasta 2020; 17 juegos y 18 semanas desde 2021.
    juegos_desde_2021: int = 17
    juegos_hasta_2020: int = 16

    @property
    def todas(self) -> tuple[int, ...]:
        return self.entrenamiento + self.prueba

    def juegos(self, temporada: int) -> int:
        return self.juegos_desde_2021 if temporada >= 2021 else self.juegos_hasta_2020


@dataclass(frozen=True)
class Config:
    rutas: Rutas = field(default_factory=Rutas)
    estados: Estados = field(default_factory=Estados)
    muestra: Muestra = field(default_factory=Muestra)
    semilla: int = 20261028
    n_muestras_posterior: int = 4000
    percentil_recargo: float = 0.90


CONFIG = Config()
