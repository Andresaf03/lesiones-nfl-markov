"""Etapa `validar`: H5, M0 contra M2+M3 fuera de muestra (temporadas de prueba).

Ambos modelos predicen lo mismo: la probabilidad de estar disponible (S o L)
la semana siguiente.
    M0     fracción histórica de semanas disponibles del jugador; sin
           historia, la de su grupo de posición.
    M2+M3  (P_g)[i, {S, L}] con la fila S escalada por la fragilidad λ_j.
Métricas:
    log score binario de disponibilidad semanal (más alto es mejor)
    MAE de semanas no disponibles por jugador-temporada

Salida: datos/procesados/validacion.parquet
"""

from __future__ import annotations

import polars as pl

from estocastico.config import Config
from estocastico.nucleo import Vector


def log_score(probabilidades: Vector, observado: Vector) -> float:
    raise NotImplementedError("F4: log score binario")


def mae_semanas_perdidas(predicciones: pl.DataFrame, observado: pl.DataFrame) -> float:
    raise NotImplementedError("F4: MAE de semanas perdidas")


def ejecutar(config: Config) -> None:
    raise NotImplementedError("F4: validación fuera de muestra")
