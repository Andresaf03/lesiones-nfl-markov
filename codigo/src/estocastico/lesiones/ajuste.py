"""Etapa `ajustar`: M1 agrupado y M2 por posición (M3 fragilidad llega en E3.1).

    M1  P̂ por máxima verosimilitud con todas las transiciones de entrenamiento.
    M2  por grupo de posición g y fila de origen i: α_g,i = κ_i·p̂_liga,i + n_g,i.
        κ_i por Bayes empírico con la fila i de todos los grupos. Se usa un κ
        por fila porque la escala cambia mucho entre filas (PLAN.md, E2.2).
    M3  lesiones por jugador N_j ~ Poisson(λ_j e_j), λ_j ~ Gamma(a_g, b_g);
        posterior Gamma(a_g + n_j, b_g + e_j). Una lesión es una transición
        S → {L, F, R}; la exposición e_j son semanas en S.
X es absorbente por definición: su fila es e_X y no se estima.

Salidas en datos/procesados/, en formato largo (una fila por transición):
    m1_transiciones.parquet  origen, destino, conteo, p
    m2_transiciones.parquet  grupo, origen, destino, conteo, kappa, z,
                             alpha, media, inf90, sup90
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import polars as pl

from estocastico.config import Config
from estocastico.nucleo import Matriz, Vector, bayes, markov

log = logging.getLogger(__name__)

NIVEL_INTERVALO = 0.9
LESION = ("L", "F", "R")


@dataclass(frozen=True)
class AjusteM2:
    kappas: Vector  # por fila de origen; NaN en absorbentes
    alphas: Mapping[str, Matriz]  # posterior Dirichlet por grupo de posición


def entrenamiento(config: Config) -> pl.DataFrame:
    tabla = pl.read_parquet(config.rutas.procesados / "estados.parquet")
    return grupo_de_inicio(
        tabla.filter(pl.col("temporada").is_in(list(config.muestra.entrenamiento)))
    )


def grupo_de_inicio(estados: pl.DataFrame) -> pl.DataFrame:
    """Un solo grupo de posición por cadena: el de su primera semana.

    Algunos jugadores cambian de posición a mitad de temporada (DE ↔ OLB). Si
    se filtrara fila por fila, sus cadenas quedarían con huecos y M2 perdería
    transiciones que M1 sí cuenta. Como en un seguro, el riesgo se suscribe
    con la posición al inicio de la póliza.
    """
    return estados.sort("cadena", "paso").with_columns(
        pl.col("grupo_posicion").first().over("cadena")
    )


def con_absorbentes(P: Matriz, config: Config) -> Matriz:
    """Copia de P con las filas absorbentes fijas en e_a."""
    completa = P.copy()
    for a in config.estados.indices(config.estados.absorbentes):
        completa[a] = np.eye(P.shape[0])[a]
    return completa


def contar(estados: pl.DataFrame, config: Config) -> Matriz:
    return markov.contar_transiciones(estados, config.estados.todos, unidad="cadena")


def ajustar_m1(estados: pl.DataFrame, config: Config) -> tuple[Matriz, Matriz]:
    """(conteos, P̂) de la liga completa."""
    conteos = contar(estados, config)
    P = con_absorbentes(markov.estimar_mle(conteos), config)
    markov.validar_estocastica(P)
    return conteos, P


def ajustar_m2(grupos: Mapping[str, Matriz], p_liga: Matriz, config: Config) -> AjusteM2:
    """κ por fila de origen y posterior Dirichlet de cada grupo de posición."""
    transitorios = config.estados.indices(config.estados.transitorios)
    kappas = np.full(p_liga.shape[0], np.nan)
    for i in transitorios:
        kappas[i] = bayes.estimar_kappa([n[[i]] for n in grupos.values()], p_liga[[i]])
    previa = np.zeros_like(p_liga)
    for i in transitorios:
        previa[i] = bayes.previa_credibilidad(p_liga[[i]], kappas[i])[0]
    alphas = {g: bayes.posterior_dirichlet(previa, n) for g, n in grupos.items()}
    return AjusteM2(kappas=kappas, alphas=alphas)


def a_tabla(matrices: Mapping[str, Matriz], estados: tuple[str, ...]) -> pl.DataFrame:
    """Matrices m×m con el mismo índice → tabla larga origen, destino, <nombre>."""
    origen = np.repeat(estados, len(estados)).tolist()
    destino = np.tile(estados, len(estados)).tolist()
    columnas = {nombre: matriz.ravel() for nombre, matriz in matrices.items()}
    return pl.DataFrame({"origen": origen, "destino": destino, **columnas})


def tabla_m2(grupos: Mapping[str, Matriz], m2: AjusteM2, config: Config) -> pl.DataFrame:
    estados = config.estados.todos
    piezas = []
    for g, conteos in grupos.items():
        alpha = m2.alphas[g]
        inferior, superior = bayes.intervalos_dirichlet(alpha, NIVEL_INTERVALO)
        media = con_absorbentes(bayes.media_dirichlet(alpha), config)
        markov.validar_estocastica(media)
        por_fila = conteos.sum(axis=1)
        z = np.where(np.isnan(m2.kappas), np.nan, por_fila / (por_fila + m2.kappas))
        columnas = {
            "conteo": conteos,
            "kappa": np.repeat(m2.kappas[:, None], len(estados), axis=1),
            "z": np.repeat(z[:, None], len(estados), axis=1),
            "alpha": alpha,
            "media": media,
            "inf90": inferior,
            "sup90": superior,
        }
        piezas.append(a_tabla(columnas, estados).with_columns(pl.lit(g).alias("grupo")))
    return pl.concat(piezas).select("grupo", pl.exclude("grupo"))


def riesgo_semanal(alpha: Matriz, config: Config) -> tuple[float, float, float]:
    """P(S → L, F o R) en una semana: media e intervalo.

    Por la propiedad de agregación de la Dirichlet, la suma de componentes es
    Beta(α_L + α_F + α_R, resto).
    """
    fila = alpha[config.estados.indice("S")]
    lesion = fila[list(config.estados.indices(LESION))].sum()
    colapsada = np.array([[lesion, fila.sum() - lesion]])
    inferior, superior = bayes.intervalos_dirichlet(colapsada, NIVEL_INTERVALO)
    return lesion / fila.sum(), float(inferior[0, 0]), float(superior[0, 0])


def resumir(p_liga: Matriz, grupos: Mapping[str, Matriz], m2: AjusteM2, config: Config) -> None:
    estados = config.estados.todos
    log.info("M1, P̂ de la liga (filas = origen %s):\n%s", estados, np.round(p_liga, 3))
    for i in config.estados.indices(config.estados.transitorios):
        zs = [n[i].sum() / (n[i].sum() + m2.kappas[i]) for n in grupos.values()]
        log.info(
            "fila %s: κ = %s, Z de %.2f a %.2f",
            estados[i],
            f"{m2.kappas[i]:,.0f}",
            min(zs),
            max(zs),
        )
    filas = sorted(
        ((g, *riesgo_semanal(m2.alphas[g], config)) for g in grupos),
        key=lambda fila: fila[1],
        reverse=True,
    )
    for g, media, inferior, superior in filas:
        log.info(
            "M2 %s: P(lesión en una semana sano) = %.2f%% (IC90 %.2f%% a %.2f%%)",
            g.ljust(4),
            100 * media,
            100 * inferior,
            100 * superior,
        )


def ajustar_m3(estados: pl.DataFrame, config: Config) -> pl.DataFrame:
    """Una fila por jugador: grupo, n_lesiones, exposicion, a_post, b_post."""
    raise NotImplementedError("E3.1: M3 fragilidad")


def ejecutar(config: Config) -> None:
    estados = entrenamiento(config)
    conteos_liga, p_liga = ajustar_m1(estados, config)
    grupos = {
        g: contar(estados.filter(pl.col("grupo_posicion") == g), config)
        for g in sorted(estados["grupo_posicion"].unique())
    }
    m2 = ajustar_m2(grupos, p_liga, config)
    procesados = config.rutas.procesados
    a_tabla({"conteo": conteos_liga, "p": p_liga}, config.estados.todos).write_parquet(
        procesados / "m1_transiciones.parquet"
    )
    tabla_m2(grupos, m2, config).write_parquet(procesados / "m2_transiciones.parquet")
    log.info(
        "M1 y M2 ajustados con %s transiciones de %d temporadas",
        f"{int(conteos_liga.sum()):,}",
        len(config.muestra.entrenamiento),
    )
    resumir(p_liga, grupos, m2, config)
