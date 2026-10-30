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
from scipy.special import xlogy
from scipy.stats import chi2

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
    _validar_estados(secuencias, estados, estado)
    return _matriz_de_conteos(_pares(secuencias, unidad, paso, estado), estado, estados)


def contar_transiciones_por(
    secuencias: pl.DataFrame,
    estados: Sequence[str],
    por: str,
    *,
    unidad: str = "unidad",
    paso: str = "paso",
    estado: str = "estado",
) -> dict[object, Matriz]:
    """Conteos n_ij separados por el valor de `por` en el paso de origen.

    La transición t → t+1 cuenta en el grupo del paso t, así que ninguna se
    pierde en la frontera entre grupos (por ejemplo, de la semana 9 a la 10).
    """
    _validar_estados(secuencias, estados, estado)
    pares = _pares(secuencias, unidad, paso, estado)
    return {
        valor: _matriz_de_conteos(pares.filter(pl.col(por) == valor), estado, estados)
        for valor in sorted(pares[por].unique().to_list())
    }


def _validar_estados(secuencias: pl.DataFrame, estados: Sequence[str], estado: str) -> None:
    desconocidos = set(secuencias[estado].unique().to_list()) - set(estados)
    if desconocidos:
        raise ValueError(f"estados fuera del espacio {list(estados)}: {sorted(desconocidos)}")


def _pares(secuencias: pl.DataFrame, unidad: str, paso: str, estado: str) -> pl.DataFrame:
    """Una fila por transición observada, con su destino en `_destino`."""
    return (
        secuencias.sort(unidad, paso)
        .with_columns(
            pl.col(estado).shift(-1).over(unidad).alias("_destino"),
            pl.col(paso).shift(-1).over(unidad).alias("_paso_destino"),
        )
        .filter(pl.col("_paso_destino") == pl.col(paso) + 1)
    )


def _matriz_de_conteos(pares: pl.DataFrame, estado: str, estados: Sequence[str]) -> Matriz:
    indice = {e: i for i, e in enumerate(estados)}
    conteos = np.zeros((len(estados), len(estados)))
    for origen, destino, n in pares.group_by(estado, "_destino").len().iter_rows():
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


def condicionar_sin(P: np.ndarray, estado: int) -> np.ndarray:
    """P (…, m, m) sin la columna de `estado` y con cada fila renormalizada.

    Cada paso queda condicionado a no entrar a `estado` en ese paso, por ejemplo,
    a que el jugador no salga del roster esta semana. Si entrar a `estado` es raro,
    se parece mucho a condicionar a no entrar nunca. La fila de `estado` queda
    como absorbente.
    """
    condicionada = P.copy()
    condicionada[..., estado] = 0.0
    sumas = condicionada.sum(axis=-1, keepdims=True)
    condicionada = np.divide(condicionada, sumas, out=np.zeros_like(condicionada), where=sumas > 0)
    condicionada[..., estado, :] = np.eye(P.shape[-1])[estado]
    return condicionada


def prob_alcanzar(P: Matriz, inicio: int, destino: int, horizonte: int) -> float:
    """P(llegar a `destino` en a lo más `horizonte` pasos desde `inicio`).

    Se vuelve absorbente el destino; entonces (P^h)[inicio, destino] es la
    probabilidad de haber llegado en alguno de los pasos 0..h, sin importar qué
    pasó después.
    """
    validar_estocastica(P)
    absorbente = P.copy()
    absorbente[destino] = np.eye(P.shape[0])[destino]
    return float(np.linalg.matrix_power(absorbente, horizonte)[inicio, destino])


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
    _validar_estados(secuencias, estados, estado)
    indice = {e: i for i, e in enumerate(estados)}
    tripletas = (
        secuencias.sort(unidad, paso)
        .with_columns(
            pl.col(estado).shift(-1).over(unidad).alias("_e1"),
            pl.col(estado).shift(-2).over(unidad).alias("_e2"),
            pl.col(paso).shift(-1).over(unidad).alias("_p1"),
            pl.col(paso).shift(-2).over(unidad).alias("_p2"),
        )
        .filter(pl.col("_p1") == pl.col(paso) + 1, pl.col("_p2") == pl.col(paso) + 2)
        .group_by(estado, "_e1", "_e2")
        .len()
    )
    conteos = np.zeros((len(estados),) * 3)
    for i, j, k, n in tripletas.iter_rows():
        conteos[indice[i], indice[j], indice[k]] = n
    return conteos


def razon_verosimilitud_orden(conteos_orden2: np.ndarray) -> tuple[float, int, float]:
    """H1 (Anderson y Goodman, 1957): orden 1 contra orden 2.

    H0: p_ijk = p_jk, es decir, el estado previo i no cambia la transición
    j → k. Con n_ijk las tripletas observadas,
        G² = 2 Σ n_ijk log(n_ijk n_·j· / (n_ij· n_·jk)) ~ χ²(gl),
        gl = Σ_j (a_j − 1)(b_j − 1),
    con a_j los orígenes i y b_j los destinos k observados alrededor de j (los
    ceros estructurales no cuentan). Devuelve (G², gl, valor p).
    """
    n = conteos_orden2
    n_ij = n.sum(axis=2, keepdims=True)
    n_jk = n.sum(axis=0, keepdims=True)
    n_j = n.sum(axis=(0, 2))[None, :, None]
    razon = np.divide(n * n_j, n_ij * n_jk, out=np.ones_like(n), where=n > 0)
    g2 = 2 * float(xlogy(n, razon).sum())
    origenes = (n.sum(axis=2) > 0).sum(axis=0)
    destinos = (n.sum(axis=0) > 0).sum(axis=1)
    gl = int((np.clip(origenes - 1, 0, None) * np.clip(destinos - 1, 0, None)).sum())
    return g2, gl, float(chi2.sf(g2, gl)) if gl > 0 else float("nan")


def homogeneidad_por_fila(conteos_por_periodo: Sequence[Matriz]) -> list[tuple[float, int, float]]:
    """H2 fila por fila: ¿la fila i es la misma en todos los periodos?

    Para cada fila i, tabla periodos × destinos con
        G² = 2 Σ_t Σ_j n_ij(t) log(n_ij(t) / e_ij(t)),
    e_ij(t) el esperado si todos los periodos comparten la fila agrupada, y
    gl = (T_i − 1)(c_i − 1) con los periodos y destinos observados. Una fila
    sin variación posible da (0, 0, NaN).
    """
    conteos = np.stack(conteos_por_periodo)
    resultados = []
    for i in range(conteos.shape[1]):
        tabla = conteos[:, i, :]
        tabla = tabla[tabla.sum(axis=1) > 0][:, tabla.sum(axis=0) > 0]
        gl = (tabla.shape[0] - 1) * (tabla.shape[1] - 1) if tabla.size else 0
        if gl <= 0:
            resultados.append((0.0, 0, float("nan")))
            continue
        esperado = tabla.sum(axis=1, keepdims=True) * tabla.sum(axis=0, keepdims=True) / tabla.sum()
        g2 = 2 * float(xlogy(tabla, tabla / esperado).sum())
        resultados.append((g2, gl, float(chi2.sf(g2, gl))))
    return resultados


def prueba_homogeneidad(conteos_por_periodo: Sequence[Matriz]) -> tuple[float, int, float]:
    """H2 para la cadena completa: suma de las pruebas por fila. Devuelve (G², gl, valor p)."""
    filas = homogeneidad_por_fila(conteos_por_periodo)
    g2 = sum(f[0] for f in filas)
    gl = sum(f[1] for f in filas)
    return g2, gl, float(chi2.sf(g2, gl)) if gl > 0 else float("nan")
