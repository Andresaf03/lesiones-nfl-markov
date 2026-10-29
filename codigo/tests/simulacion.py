"""Cadenas simuladas para las pruebas: secuencias con la forma (unidad, paso, estado)."""

from collections.abc import Callable, Sequence

import numpy as np
import polars as pl

Siguiente = Callable[[list[int], np.random.Generator], int]


def simular(
    siguiente: Siguiente,
    estados: Sequence[str],
    inicio: int,
    n_unidades: int,
    n_pasos: int,
    rng: np.random.Generator,
) -> pl.DataFrame:
    """Simula unidades independientes; `siguiente` recibe la historia y da el próximo estado."""
    filas = []
    for u in range(n_unidades):
        historia = [inicio]
        for _ in range(n_pasos - 1):
            historia.append(siguiente(historia, rng))
        filas.extend((f"u{u}", t, estados[e]) for t, e in enumerate(historia))
    return pl.DataFrame(filas, schema=["unidad", "paso", "estado"], orient="row")


def markov(P: np.ndarray) -> Siguiente:
    """Cadena de orden 1 con matriz P."""
    return lambda historia, rng: int(rng.choice(len(P), p=P[historia[-1]]))
