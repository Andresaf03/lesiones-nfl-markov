"""Configuración compartida: rutas, muestra, estados, semilla y niveles.

Aquí vive lo que usan varias etapas. Las constantes de un solo tema se quedan en
su módulo, junto a la lógica que explican (por ejemplo, la temporada de la
póliza en `lesiones.actuarial`). Las rutas se resuelven desde la raíz del
repositorio, así que el código corre igual desde `make` en la raíz o desde `codigo/`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

# config.py → estocastico → src → codigo → raíz del repositorio
RAIZ = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Rutas:
    crudos: Path = RAIZ / "datos" / "crudos"
    procesados: Path = RAIZ / "datos" / "procesados"
    figuras: Path = RAIZ / "resultados" / "figuras"
    figuras_png: Path = RAIZ / "resultados" / "figuras" / "png"  # para el README
    tablas: Path = RAIZ / "resultados" / "tablas"

    def crear(self) -> None:
        for ruta in (self.crudos, self.procesados, self.figuras, self.figuras_png, self.tablas):
            ruta.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class Estados:
    """Espacio de estados de la cadena (specs.md, sección 3). El orden fija los índices."""

    todos: tuple[str, ...] = ("S", "L", "F", "R", "X")
    transitorios: tuple[str, ...] = ("S", "L", "F", "R")
    absorbentes: tuple[str, ...] = ("X",)
    # Una lesión es salir de S hacia cualquiera de estos; M3 cuenta esas salidas.
    lesion: tuple[str, ...] = ("L", "F", "R")
    # El jugador cuenta como disponible en S y en L; el seguro paga en F y en R.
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

    @property
    def todas(self) -> tuple[int, ...]:
        return self.entrenamiento + self.prueba


@dataclass(frozen=True)
class Config:
    rutas: Rutas = field(default_factory=Rutas)
    estados: Estados = field(default_factory=Estados)
    muestra: Muestra = field(default_factory=Muestra)
    semilla: int = 20261028
    # Generador aparte para lo que agrega M3x (v2): así no se mueven los sorteos de la v1.
    semilla_m3x: int = 20261031
    # Y otro para las primas de los MVP de la presentación (actuarial.primas_mvp).
    semilla_mvp: int = 20261201
    n_muestras_posterior: int = 4000
    # Todos los intervalos que se reportan (posterior, bootstrap) son al 90%.
    nivel_intervalo: float = 0.90
    percentil_recargo: float = 0.90

    @property
    def cuantiles_intervalo(self) -> tuple[float, float]:
        """Cuantiles inferior y superior del intervalo central, (0.05, 0.95) al 90%."""
        cola = round((1 - self.nivel_intervalo) / 2, 10)
        return cola, 1 - cola


CONFIG = Config()
