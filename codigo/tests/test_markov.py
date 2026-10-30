"""Pruebas de nucleo.markov.

Los casos principales son ejercicios del cuaderno del curso con respuesta
exacta, resueltos a mano; los demás cubren bordes que sí aparecen en los datos
(huecos en las secuencias, filas sin observaciones, entradas inválidas). Las
pruebas de H1 y H2 simulan cadenas donde se sabe si la hipótesis es cierta.
"""

import numpy as np
import polars as pl
import pytest
from simulacion import markov, simular

from estocastico.nucleo import markov as mk

TRES_ESTADOS = ["A", "B", "C"]
P_TRES = np.array([[0.6, 0.3, 0.1], [0.2, 0.5, 0.3], [0.3, 0.3, 0.4]])


def test_absorcion_ejercicio_32() -> None:
    P = np.array([[1, 0, 0, 0], [0.4, 0.3, 0.2, 0.1], [0.1, 0.3, 0.3, 0.3], [0, 0, 0, 1]])
    Q, R = mk.descomponer_absorbente(P, [1, 2], [0, 3])
    B = mk.probabilidades_absorcion(mk.matriz_fundamental(Q), R)
    np.testing.assert_allclose(B, np.array([[30, 13], [19, 24]]) / 43)


def test_absorcion_y_duracion_ejercicio_33() -> None:
    P = np.array([[1, 0, 0, 0], [1 / 3, 0, 2 / 3, 0], [0, 1 / 2, 0, 1 / 2], [0, 0, 0, 1]])
    Q, R = mk.descomponer_absorbente(P, [1, 2], [0, 3])
    N = mk.matriz_fundamental(Q)
    np.testing.assert_allclose(mk.probabilidades_absorcion(N, R), [[1 / 2, 1 / 2], [1 / 4, 3 / 4]])
    np.testing.assert_allclose(mk.tiempo_esperado_absorcion(N), [5 / 2, 9 / 4])


def test_distribucion_a_n_pasos_ejercicio_28() -> None:
    P = np.array([[0.7, 0.3], [0.4, 0.6]])
    pi0 = np.array([0.5, 0.5])
    np.testing.assert_allclose(mk.distribucion_en(pi0, P, 1), [0.55, 0.45])
    np.testing.assert_allclose(mk.distribucion_en(pi0, P, 2), [0.565, 0.435])


@pytest.mark.parametrize(
    ("P", "clases", "cerradas"),
    [
        (  # ejercicio 14, matriz Q
            [[0, 0.2, 0, 0.8], [0.4, 0.6, 0, 0], [0, 0, 1, 0], [0, 0, 0.3, 0.7]],
            [{0, 1}, {2}, {3}],
            [{2}],
        ),
        (  # ejercicio 19
            [
                [1 / 2, 1 / 2, 0, 0, 0, 0],
                [0, 0, 1, 0, 0, 0],
                [1 / 3, 0, 0, 1 / 3, 1 / 3, 0],
                [0, 0, 0, 1 / 2, 1 / 2, 0],
                [0, 0, 0, 0, 0, 1],
                [0, 0, 0, 0, 1, 0],
            ],
            [{0, 1, 2}, {3}, {4, 5}],
            [{4, 5}],
        ),
    ],
)
def test_clases_y_cerradas_ejercicios_14_y_19(
    P: list[list[float]], clases: list[set[int]], cerradas: list[set[int]]
) -> None:
    matriz = np.array(P)
    obtenidas = mk.clases_comunicacion(matriz)
    assert obtenidas == [frozenset(c) for c in clases]
    assert [c for c in obtenidas if mk.es_cerrada(matriz, c)] == [frozenset(c) for c in cerradas]


def test_primer_paso_dos_estados_ejercicio_23() -> None:
    alfa, beta = 0.3, 0.2
    P = np.array([[1 - alfa, alfa], [beta, 1 - beta]])
    assert mk.tiempos_primer_paso(P, destino=0)[1] == pytest.approx(1 / beta)
    assert mk.tiempos_primer_paso(P, destino=1)[0] == pytest.approx(1 / alfa)


def test_ocupacion_esperada_es_suma_de_probabilidades() -> None:
    P = np.array([[0.9, 0.1], [0.0, 1.0]])
    assert mk.ocupacion_esperada(P, inicio=0, objetivo=[0], horizonte=3) == pytest.approx(
        0.9 + 0.9**2 + 0.9**3
    )


def test_contar_transiciones_corta_en_huecos() -> None:
    secuencias = pl.DataFrame(
        {
            "unidad": ["a", "a", "a", "a", "b", "b"],
            "paso": [0, 1, 3, 4, 0, 1],
            "estado": ["S", "L", "S", "S", "S", "F"],
        }
    )
    conteos = mk.contar_transiciones(secuencias, ["S", "L", "F"])
    # a: S→L, (hueco 1→3), S→S; b: S→F. L→S no existe porque cruza el hueco.
    np.testing.assert_array_equal(conteos, [[1, 1, 1], [0, 0, 0], [0, 0, 0]])


def test_contar_transiciones_rechaza_estados_desconocidos() -> None:
    secuencias = pl.DataFrame({"unidad": ["a", "a"], "paso": [0, 1], "estado": ["S", "Z"]})
    with pytest.raises(ValueError, match="Z"):
        mk.contar_transiciones(secuencias, ["S", "L"])


def test_mle_deja_nan_en_filas_sin_datos() -> None:
    P = mk.estimar_mle(np.array([[2.0, 1, 1], [0, 0, 0], [1, 0, 3]]))
    np.testing.assert_allclose(P[[0, 2]], [[0.5, 0.25, 0.25], [0.25, 0, 0.75]])
    assert np.isnan(P[1]).all()


def test_rechaza_matriz_no_estocastica() -> None:
    with pytest.raises(ValueError, match="sumar 1"):
        mk.potencia(np.array([[0.5, 0.4], [0.5, 0.5]]), 2)


def test_rechaza_absorbente_falso() -> None:
    P = np.array([[0.5, 0.5], [0.2, 0.8]])
    with pytest.raises(ValueError, match="no es absorbente"):
        mk.descomponer_absorbente(P, [0], [1])


@pytest.mark.parametrize(
    ("transitorios", "absorbentes"),
    [([1], [0, 3]), ([1, 2, 2], [0, 3]), ([1, 2, 0], [0, 3])],
    ids=["falta un estado", "estado repetido", "estado en ambos"],
)
def test_rechaza_particion_incompleta_de_estados(
    transitorios: list[int], absorbentes: list[int]
) -> None:
    P = np.array([[1, 0, 0, 0], [0.4, 0.3, 0.2, 0.1], [0.1, 0.3, 0.3, 0.3], [0, 0, 0, 1]])
    with pytest.raises(ValueError, match="una vez"):
        mk.descomponer_absorbente(P, transitorios, absorbentes)


def test_matriz_fundamental_singular_si_no_hay_absorcion() -> None:
    with pytest.raises(ValueError, match="singular"):
        mk.matriz_fundamental(np.array([[1.0]]))


def test_tripletas_a_mano_y_corte_en_huecos() -> None:
    secuencias = pl.DataFrame(
        {
            "unidad": ["a", "a", "a", "a", "b", "b", "b"],
            "paso": [0, 1, 2, 3, 0, 1, 3],
            "estado": ["S", "L", "S", "S", "S", "F", "S"],
        }
    )
    conteos = mk.contar_transiciones_orden2(secuencias, ["S", "L", "F"])
    esperado = np.zeros((3, 3, 3))
    esperado[0, 1, 0] = 1  # a: S → L → S
    esperado[1, 0, 0] = 1  # a: L → S → S; b no tiene tripleta por el hueco
    np.testing.assert_array_equal(conteos, esperado)


def test_conteo_por_grupo_usa_el_grupo_del_origen() -> None:
    secuencias = pl.DataFrame(
        {
            "unidad": ["a", "a", "a"],
            "paso": [0, 1, 2],
            "estado": ["S", "L", "S"],
            "periodo": ["antes", "despues", "despues"],
        }
    )
    por = mk.contar_transiciones_por(secuencias, ["S", "L"], "periodo")
    # S → L cruza la frontera y cuenta en "antes"; no se pierde.
    np.testing.assert_array_equal(por["antes"], [[0, 1], [0, 0]])
    np.testing.assert_array_equal(por["despues"], [[0, 0], [1, 0]])


def test_orden_1_no_se_rechaza_cuando_la_cadena_es_de_orden_1() -> None:
    secuencias = simular(markov(P_TRES), TRES_ESTADOS, 0, 300, 40, np.random.default_rng(7))
    g2, gl, p = mk.razon_verosimilitud_orden(
        mk.contar_transiciones_orden2(secuencias, TRES_ESTADOS)
    )
    assert gl == 3 * (3 - 1) ** 2
    assert p > 0.01


def test_orden_1_se_rechaza_cuando_importa_el_estado_previo() -> None:
    def con_memoria(historia: list[int], rng: np.random.Generator) -> int:
        # Repite el estado de hace dos pasos con probabilidad 0.8.
        if len(historia) >= 2 and rng.random() < 0.8:
            return historia[-2]
        return int(rng.integers(3))

    secuencias = simular(con_memoria, TRES_ESTADOS, 0, 300, 40, np.random.default_rng(7))
    _, _, p = mk.razon_verosimilitud_orden(mk.contar_transiciones_orden2(secuencias, TRES_ESTADOS))
    assert p < 1e-6


@pytest.mark.parametrize(("P_segundo", "rechaza"), [(P_TRES, False), (P_TRES[[1, 2, 0]], True)])
def test_homogeneidad_entre_periodos(P_segundo: np.ndarray, rechaza: bool) -> None:
    rng = np.random.default_rng(11)
    periodos = [
        mk.contar_transiciones(simular(markov(P), TRES_ESTADOS, 0, 200, 30, rng), TRES_ESTADOS)
        for P in (P_TRES, P_segundo)
    ]
    g2, gl, p = mk.prueba_homogeneidad(periodos)
    assert gl == 3 * (2 - 1) * (3 - 1)
    assert (p < 1e-6) if rechaza else (p > 0.01)


@pytest.mark.parametrize("horizonte", [1, 4, 17])
def test_prob_alcanzar_es_geometrica(horizonte: int) -> None:
    p = 0.2
    P = np.array([[1 - p, p], [0.5, 0.5]])  # B no es absorbente: cuenta la primera llegada
    assert mk.prob_alcanzar(P, 0, 1, horizonte) == pytest.approx(1 - (1 - p) ** horizonte)


def test_condicionar_sin_un_estado_cualquiera() -> None:
    P = np.array([[0.5, 0.25, 0.25], [0.2, 0.6, 0.2], [0.0, 0.0, 1.0]])
    condicionada = mk.condicionar_sin(P, 1)
    np.testing.assert_allclose(condicionada[0], [2 / 3, 0, 1 / 3])
    np.testing.assert_allclose(condicionada[1], [0, 1, 0])
    np.testing.assert_allclose(condicionada.sum(axis=1), 1.0)
