"""Cadenas de Markov en tiempo discreto: estimación y análisis.

Todo opera sobre matrices NumPy indexadas según un orden de estados dado; este
módulo no sabe nada de la NFL. Ninguna función modifica sus argumentos.

Notación (Norris, 1997; cuaderno del curso):
    P      matriz de transición, P[i, j] = P(X_{n+1} = j | X_n = i)
    Q, R   bloques de P = [[Q, R], [0, I]] con los transitorios primero
    N      matriz fundamental N = (I - Q)^{-1}
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import polars as pl
from scipy.sparse.csgraph import connected_components

from estocastico.nucleo import Matriz, Vector

TOLERANCIA = 1e-9


def validar_estocastica(P: Matriz) -> None:
    """Falla si P no es cuadrada, tiene entradas negativas o filas que no suman 1."""
    if P.ndim != 2 or P.shape[0] != P.shape[1]:
        raise ValueError(f"P debe ser cuadrada; tiene forma {P.shape}")
    if (P < -TOLERANCIA).any():
        raise ValueError("P tiene entradas negativas")
    sumas = P.sum(axis=1)
    if not np.allclose(sumas, 1.0, atol=1e-6):
        raise ValueError(f"las filas de P deben sumar 1; suman {np.round(sumas, 6)}")


def contar_transiciones(
    secuencias: pl.DataFrame,
    estados: Sequence[str],
    *,
    unidad: str = "unidad",
    paso: str = "paso",
    estado: str = "estado",
) -> Matriz:
    """Conteos n_ij de transiciones i → j entre pasos consecutivos de la misma unidad.

    Un hueco en `paso` corta la secuencia: no se inventan transiciones.
    """
    desconocidos = set(secuencias[estado].unique().to_list()) - set(estados)
    if desconocidos:
        raise ValueError(f"estados fuera del espacio {list(estados)}: {sorted(desconocidos)}")
    indice = {e: i for i, e in enumerate(estados)}
    pares = (
        secuencias.sort(unidad, paso)
        .with_columns(
            pl.col(estado).shift(-1).over(unidad).alias("_destino"),
            pl.col(paso).shift(-1).over(unidad).alias("_paso_destino"),
        )
        .filter(pl.col("_paso_destino") == pl.col(paso) + 1)
        .group_by(estado, "_destino")
        .len()
    )
    conteos = np.zeros((len(estados), len(estados)))
    for origen, destino, n in pares.iter_rows():
        conteos[indice[origen], indice[destino]] = n
    return conteos


def estimar_mle(conteos: Matriz) -> Matriz:
    """Máxima verosimilitud p_ij = n_ij / n_i.

    Filas sin observaciones quedan en NaN para que el llamador decida; no se
    rellenan en silencio.
    """
    if (conteos < 0).any():
        raise ValueError("los conteos no pueden ser negativos")
    totales = conteos.sum(axis=1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(totales > 0, conteos / totales, np.nan)


def potencia(P: Matriz, n: int) -> Matriz:
    """P^n (Chapman-Kolmogorov): P^n[i, j] = P(X_n = j | X_0 = i)."""
    validar_estocastica(P)
    if n < 0:
        raise ValueError("n debe ser no negativo")
    return np.linalg.matrix_power(P, n)


def distribucion_en(pi0: Vector, P: Matriz, n: int) -> Vector:
    """π_n = π_0 P^n."""
    if not np.isclose(pi0.sum(), 1.0) or (pi0 < 0).any():
        raise ValueError("π_0 debe ser una distribución de probabilidad")
    return pi0 @ potencia(P, n)


def ocupacion_esperada(P: Matriz, inicio: int, objetivo: Sequence[int], horizonte: int) -> float:
    """Pasos esperados en `objetivo` durante 1..h: Σ_{k=1}^{h} Σ_{j∈objetivo} (P^k)[inicio, j]."""
    validar_estocastica(P)
    distribucion = np.eye(P.shape[0])[inicio]
    total = 0.0
    for _ in range(horizonte):
        distribucion = distribucion @ P
        total += distribucion[list(objetivo)].sum()
    return float(total)


def clases_comunicacion(P: Matriz) -> list[frozenset[int]]:
    """Clases de comunicación: componentes fuertemente conexas del grafo p_ij > 0.

    Ordenadas por su estado más pequeño.
    """
    validar_estocastica(P)
    _, etiquetas = connected_components(P > TOLERANCIA, directed=True, connection="strong")
    clases = {}
    for estado, etiqueta in enumerate(etiquetas):
        clases.setdefault(etiqueta, set()).add(estado)
    return sorted((frozenset(c) for c in clases.values()), key=min)


def es_cerrada(P: Matriz, clase: frozenset[int]) -> bool:
    """Una clase es cerrada si desde ella no se puede salir: Σ_{j∈C} p_ij = 1 para todo i∈C."""
    indices = sorted(clase)
    return bool(np.allclose(P[np.ix_(indices, indices)].sum(axis=1), 1.0, atol=1e-6))


def descomponer_absorbente(
    P: Matriz, transitorios: Sequence[int], absorbentes: Sequence[int]
) -> tuple[Matriz, Matriz]:
    """Bloques Q (transitorio → transitorio) y R (transitorio → absorbente).

    Transitorios y absorbentes deben cubrir todos los estados una sola vez; si
    faltara uno, las filas de B = N R no sumarían 1 y nadie se enteraría.
    """
    validar_estocastica(P)
    todos = [*transitorios, *absorbentes]
    if sorted(todos) != list(range(P.shape[0])):
        ultimo = P.shape[0] - 1
        raise ValueError(
            f"transitorios y absorbentes deben cubrir 0..{ultimo} una vez; se dieron {todos}"
        )
    for a in absorbentes:
        if not np.isclose(P[a, a], 1.0):
            raise ValueError(f"el estado {a} no es absorbente: P[{a}, {a}] = {P[a, a]}")
    return P[np.ix_(transitorios, transitorios)], P[np.ix_(transitorios, absorbentes)]


def matriz_fundamental(Q: Matriz) -> Matriz:
    """N = (I − Q)^{-1}; N[i, j] = visitas esperadas a j empezando en i antes de absorberse."""
    identidad = np.eye(Q.shape[0])
    try:
        return np.linalg.solve(identidad - Q, identidad)
    except np.linalg.LinAlgError as error:
        raise ValueError(
            "I − Q es singular: algún transitorio no llega a un estado absorbente"
        ) from error


def probabilidades_absorcion(N: Matriz, R: Matriz) -> Matriz:
    """B = N R; B[i, a] = P(absorberse en a | X_0 = i)."""
    return N @ R


def tiempo_esperado_absorcion(N: Matriz) -> Vector:
    """t = N 1; pasos esperados antes de absorberse desde cada transitorio."""
    return N.sum(axis=1)


def tiempos_primer_paso(P: Matriz, destino: int) -> Vector:
    """m_i = E[T_destino | X_0 = i], con T el primer tiempo n ≥ 0 en el destino.

    Por primer paso, m_d = 0 y m_i = 1 + Σ_{j≠d} p_ij m_j, es decir,
    (I − P_{−d,−d}) m = 1. Si desde algún estado no se llega al destino con
    certeza, el sistema es singular y se reporta.
    """
    validar_estocastica(P)
    otros = [i for i in range(P.shape[0]) if i != destino]
    sistema = np.eye(len(otros)) - P[np.ix_(otros, otros)]
    try:
        m_otros = np.linalg.solve(sistema, np.ones(len(otros)))
    except np.linalg.LinAlgError as error:
        raise ValueError(f"no todos los estados llegan con certeza al estado {destino}") from error
    tiempos = np.zeros(P.shape[0])
    tiempos[otros] = m_otros
    return tiempos


def contar_transiciones_orden2(
    secuencias: pl.DataFrame,
    estados: Sequence[str],
    *,
    unidad: str = "unidad",
    paso: str = "paso",
    estado: str = "estado",
) -> np.ndarray:
    """Conteos n_ijk de tripletas consecutivas i → j → k; arreglo de forma (m, m, m)."""
    raise NotImplementedError("E2.4: conteo de transiciones de orden 2")


def razon_verosimilitud_orden(
    conteos_orden1: Matriz, conteos_orden2: np.ndarray
) -> tuple[float, int, float]:
    """H1: G² = 2 Σ n_ijk log(p̂_ijk / p̂_jk) contra Markov de orden 1.

    Anderson y Goodman (1957). Devuelve (G², grados de libertad, valor p).
    """
    raise NotImplementedError("E2.4: razón de verosimilitud de orden")


def prueba_homogeneidad(conteos_por_periodo: Sequence[Matriz]) -> tuple[float, int, float]:
    """H2: ji cuadrada de igualdad de filas entre periodos. Devuelve (χ², gl, valor p)."""
    raise NotImplementedError("E2.4: prueba de homogeneidad temporal")
