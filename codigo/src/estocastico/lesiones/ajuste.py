"""Etapa `ajustar`: M1 agrupado, M2 por posición y M3 fragilidad por jugador.

    M1  P̂ por máxima verosimilitud con todas las transiciones de entrenamiento.
    M2  por grupo de posición g y fila de origen i: α_g,i = κ_i·p̂_liga,i + n_g,i.
        κ_i por Bayes empírico con la fila i de todos los grupos. Se usa un κ
        por fila porque la escala cambia mucho entre filas (PLAN.md, E2.2).
    M3  lesiones por jugador N_j ~ Poisson(λ_j e_j), λ_j ~ Gamma(a_g, b_g);
        posterior Gamma(a_g + n_j, b_g + e_j). Una lesión es una transición
        S → {L, F, R}; la exposición e_j son las transiciones observadas desde
        S (semanas sano con semana siguiente). (a_g, b_g) por Bayes empírico.
X es absorbente por definición: su fila es e_X y no se estima.

Salidas en datos/procesados/:
    m1_transiciones.parquet  origen, destino, conteo, p
    m2_transiciones.parquet  grupo, origen, destino, conteo, kappa, z,
                             alpha, media, inf90, sup90
    m3_previas.parquet       grupo, a, b, tasa_media, cv
    m3_fragilidad.parquet    gsis_id, grupo, lesiones, exposicion, tasa_cruda,
                             a_post, b_post, z, lambda_media, lambda_inf90,
                             lambda_sup90, fragilidad (λ posterior / tasa del grupo)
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


@dataclass(frozen=True)
class AjusteM2:
    kappas: Vector  # por fila de origen; NaN en absorbentes
    alphas: Mapping[str, Matriz]  # posterior Dirichlet por grupo de posición


def cargar_estados(config: Config, temporadas: tuple[int, ...]) -> pl.DataFrame:
    tabla = pl.read_parquet(config.rutas.procesados / "estados.parquet")
    return grupo_de_inicio(tabla.filter(pl.col("temporada").is_in(list(temporadas))))


def entrenamiento(config: Config) -> pl.DataFrame:
    return cargar_estados(config, config.muestra.entrenamiento)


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


def a_matriz(filas: pl.DataFrame, columna: str, config: Config) -> Matriz:
    """Inverso de `a_tabla`: filas origen, destino, <columna> → matriz en el orden de estados."""
    m = len(config.estados.todos)
    orden = {e: i for i, e in enumerate(config.estados.todos)}
    matriz = np.zeros((m, m))
    for origen, destino, valor in filas.select("origen", "destino", columna).iter_rows():
        matriz[orden[origen], orden[destino]] = valor
    return matriz


def cargar_m1(config: Config) -> Matriz:
    tabla = pl.read_parquet(config.rutas.procesados / "m1_transiciones.parquet")
    return a_matriz(tabla, "p", config)


def cargar_m2(config: Config, columna: str) -> dict[str, Matriz]:
    """Una matriz por grupo con la columna pedida de m2_transiciones (α o media)."""
    tabla = pl.read_parquet(config.rutas.procesados / "m2_transiciones.parquet")
    return {
        g: a_matriz(filas, columna, config)
        for (g,), filas in tabla.group_by("grupo", maintain_order=True)
    }


def cargar_alphas(config: Config) -> dict[str, Matriz]:
    return cargar_m2(config, "alpha")


def tabla_m2(grupos: Mapping[str, Matriz], m2: AjusteM2, config: Config) -> pl.DataFrame:
    estados = config.estados.todos
    piezas = []
    for g, conteos in grupos.items():
        alpha = m2.alphas[g]
        inferior, superior = bayes.intervalos_dirichlet(alpha, config.nivel_intervalo)
        media = con_absorbentes(bayes.media_dirichlet(alpha), config)
        markov.validar_estocastica(media)
        # Z = n / (n + κ) de cada fila (bayes.factor_credibilidad); X no tiene κ.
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
    lesion = fila[list(config.estados.indices(config.estados.lesion))].sum()
    colapsada = np.array([[lesion, fila.sum() - lesion]])
    inferior, superior = bayes.intervalos_dirichlet(colapsada, config.nivel_intervalo)
    return lesion / fila.sum(), float(inferior[0, 0]), float(superior[0, 0])


def resumir(p_liga: Matriz, grupos: Mapping[str, Matriz], m2: AjusteM2, config: Config) -> None:
    estados = config.estados.todos
    log.info("M1, P̂ de la liga (filas = origen %s):\n%s", estados, np.round(p_liga, 3))
    for i in config.estados.indices(config.estados.transitorios):
        zs = [bayes.factor_credibilidad(n[i].sum(), m2.kappas[i]) for n in grupos.values()]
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


def lesiones_por_jugador(
    estados: pl.DataFrame, config: Config, por: tuple[str, ...] = ("gsis_id",)
) -> pl.DataFrame:
    """Por jugador: grupo más frecuente, lesiones (S → L, F o R) y exposición (pasos desde S).

    `por` cambia la unidad; M3x cuenta por ("gsis_id", "temporada").
    """
    desde_sano = (
        estados.sort("cadena", "paso")
        .with_columns(pl.col("estado").shift(-1).over("cadena").alias("destino"))
        .filter(pl.col("estado") == "S", pl.col("destino").is_not_null())
    )
    return (
        desde_sano.group_by(*por)
        .agg(
            pl.col("grupo_posicion").mode().sort().first().alias("grupo"),
            pl.col("destino").is_in(config.estados.lesion).sum().cast(pl.Int64).alias("lesiones"),
            pl.len().cast(pl.Int64).alias("exposicion"),
        )
        .sort(*por)
    )


def ajustar_m3(jugadores: pl.DataFrame, config: Config) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Previa Gamma(a_g, b_g) por grupo (Bayes empírico) y posterior de cada jugador."""
    previas = []
    for (g,), datos in jugadores.group_by("grupo", maintain_order=True):
        a, b = bayes.ajustar_gamma(
            datos["lesiones"].to_numpy().astype(float), datos["exposicion"].to_numpy().astype(float)
        )
        previas.append({"grupo": g, "a": a, "b": b, "tasa_media": a / b, "cv": 1 / np.sqrt(a)})
    previa = pl.DataFrame(previas).sort("grupo")
    tabla = jugadores.join(previa.select("grupo", "a", "b"), on="grupo")
    # Cada jugador trae la previa de su grupo.
    a_post, b_post = bayes.posterior_gamma(
        tabla["a"].to_numpy(),
        tabla["b"].to_numpy(),
        tabla["lesiones"].to_numpy(),
        tabla["exposicion"].to_numpy(),
    )
    inferior, superior = bayes.intervalo_gamma(a_post, b_post, config.nivel_intervalo)
    fragilidad = tabla.with_columns(
        (pl.col("lesiones") / pl.col("exposicion")).alias("tasa_cruda"),
        pl.Series("a_post", a_post),
        pl.Series("b_post", b_post),
        # Credibilidad del historial propio: Z = e / (e + b).
        (pl.col("exposicion") / (pl.col("exposicion") + pl.col("b"))).alias("z"),
        pl.Series("lambda_media", a_post / b_post),
        pl.Series("lambda_inf90", inferior),
        pl.Series("lambda_sup90", superior),
    ).with_columns((pl.col("lambda_media") / (pl.col("a") / pl.col("b"))).alias("fragilidad"))
    return fragilidad.drop("a", "b"), previa


def ejecutar(config: Config) -> None:
    estados = entrenamiento(config)
    conteos_liga, p_liga = ajustar_m1(estados, config)
    grupos = {
        g: contar(estados.filter(pl.col("grupo_posicion") == g), config)
        for g in sorted(estados["grupo_posicion"].unique())
    }
    # Con un grupo por cadena (grupo_de_inicio), los grupos reparten las transiciones de M1.
    if not np.array_equal(sum(grupos.values()), conteos_liga):
        raise ValueError("los conteos por grupo no suman los de la liga: hay cadenas partidas")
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
    fragilidad, previas = ajustar_m3(lesiones_por_jugador(estados, config), config)
    previas.write_parquet(procesados / "m3_previas.parquet")
    fragilidad.write_parquet(procesados / "m3_fragilidad.parquet")
    resumir_m3(fragilidad, previas)


def resumir_m3(fragilidad: pl.DataFrame, previas: pl.DataFrame) -> None:
    """Previas por grupo y el contraste entre ranking crudo y ranking con credibilidad."""
    for g, b, tasa, cv in previas.select("grupo", "b", "tasa_media", "cv").iter_rows():
        log.info(
            "M3 %s: tasa media %.2f%% por semana sano, CV entre jugadores %.2f, b = %.0f semanas",
            g.ljust(4),
            100 * tasa,
            cv,
            b,
        )
    columnas = ["gsis_id", "grupo", "lesiones", "exposicion", "tasa_cruda", "lambda_media", "z"]
    with pl.Config(tbl_rows=10, tbl_width_chars=140, tbl_hide_dataframe_shape=True):
        log.info(
            "M3, los 5 más propensos por tasa cruda:\n%s",
            fragilidad.sort("tasa_cruda", "exposicion", descending=True).head(5).select(columnas),
        )
        log.info(
            "M3, los 5 más propensos por media posterior:\n%s",
            fragilidad.sort("lambda_media", descending=True).head(5).select(columnas),
        )
