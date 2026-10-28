"""Etapa `actuarial`: semanas esperadas disponibles y prima del seguro.

Jugador en el estado i con h semanas restantes en la temporada:
    disponibles esperadas  D_i = Σ_{k=1}^{h} Σ_{j∈{S,L}} (P^k)[i, j]
    cubiertas esperadas    C_i = Σ_{k=1}^{h} Σ_{j∈{F,R}} (P^k)[i, j]
    prima pura             π_i = (salario / juegos de la temporada) · C_i
Con config.n_muestras_posterior matrices del posterior se obtiene la
distribución de π_i; la prima con recargo es su percentil
config.percentil_recargo. Las semanas en X no pagan: el seguro cubre lesión,
no salida de la liga.

Salida: datos/procesados/primas.parquet
"""

from __future__ import annotations

import numpy as np

from estocastico.config import Config
from estocastico.nucleo import Matriz, Vector


def prima_pura(
    P: Matriz, inicio: int, horizonte: int, pago_semanal: float, config: Config
) -> float:
    raise NotImplementedError("F3: prima pura")


def distribucion_prima(
    muestras_P: np.ndarray, inicio: int, horizonte: int, pago_semanal: float, config: Config
) -> Vector:
    """Prima pura evaluada en cada matriz muestreada del posterior."""
    raise NotImplementedError("F3: distribución posterior de la prima")


def prima_con_recargo(distribucion: Vector, percentil: float) -> float:
    raise NotImplementedError("F3: prima con recargo")


def ejecutar(config: Config) -> None:
    raise NotImplementedError("F3: tabla de semanas esperadas y primas")
