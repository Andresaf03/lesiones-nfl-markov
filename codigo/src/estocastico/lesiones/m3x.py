"""Etapa `m3x` (v2): la fragilidad de M3 ajustada por edad, rol previo y novato.

    M3x  por jugador i y temporada de entrenamiento s:
             n_is ~ Poisson(u_i e_is μ_is),  u_i ~ Gamma(a_g, a_g),
             log μ_is = β_g + β_edad (edad − 26) + β_rol rol_{i,s−1} + β_nov novato_is.
         Lesión y exposición son las de M3, contadas por temporada; g es el grupo del
         jugador en M3 (el más frecuente en entrenamiento) y las covariables salen de
         covariables.parquet. Las pendientes son comunes a todos los grupos; β_g y a_g
         van por grupo (nucleo.regresion). Sin pendientes es M3: mismas a_g.
u_i es la propensión que queda después de la edad y el rol; su CV es 1/√a_g. La
varianza explicada por grupo es 1 − CV²(M3x) / CV²(sin pendientes) = 1 − a_sin / a.

Para predecir (validacion, actuarial) el multiplicador de la fila S de un jugador en
una temporada es f_is = E[u_i] · μ_is / μ̄_g, con μ̄_g la μ media del grupo en
entrenamiento: el jugador típico tiene f ≈ 1, como en M3. Sin historial, E[u_i] = 1.

Salidas en datos/procesados/:
    m3x_coeficientes.parquet  parametro, grupo (solo en las constantes), beta, ee,
                              exp_beta, exp_inf90, exp_sup90 (IC de Wald)
    m3x_previas.parquet       grupo, jugadores, a, cv, a_sin_covariables,
                              cv_sin_covariables, varianza_explicada, tasa_media
                              (μ media del grupo, ponderada por exposición)
    m3x_fragilidad.parquet    gsis_id, grupo, lesiones, esperadas (Σ e μ), a_post,
                              b_post, z, fragilidad (E[u_i]), fragilidad_inf90,
                              fragilidad_sup90
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import polars as pl

from estocastico.config import Config
from estocastico.lesiones import ajuste
from estocastico.nucleo import Matriz, Vector, bayes, regresion

log = logging.getLogger(__name__)

EDAD_CENTRO = 26  # β_g es el riesgo a los 26 años, sin rol previo y sin ser novato
PENDIENTES = ("edad", "rol_previo", "novato")


@dataclass(frozen=True)
class DatosM3x:
    """Jugador-temporadas en el orden del panel; unidad = jugador, grupo = grupo de M3."""

    tabla: pl.DataFrame
    panel: regresion.Panel
    grupos: tuple[str, ...]


def matriz(tabla: pl.DataFrame) -> Matriz:
    """Columnas de PENDIENTES: edad centrada en EDAD_CENTRO, rol previo y novato (0 o 1)."""
    return tabla.select(
        pl.col("edad") - EDAD_CENTRO, pl.col("rol_previo"), pl.col("novato").cast(pl.Float64)
    ).to_numpy()


def jugador_temporadas(
    estados: pl.DataFrame, covariables: pl.DataFrame, config: Config
) -> pl.DataFrame:
    """Lesiones y exposición de M3 por jugador-temporada, con su grupo de M3 y covariables."""
    grupo = ajuste.lesiones_por_jugador(estados, config).select("gsis_id", "grupo")
    tabla = (
        ajuste.lesiones_por_jugador(estados, config, por=("gsis_id", "temporada"))
        .drop("grupo")
        .join(grupo, on="gsis_id")
        .join(
            covariables.select("gsis_id", "temporada", *PENDIENTES),
            on=["gsis_id", "temporada"],
            how="left",
        )
        .sort("gsis_id", "temporada")
    )
    faltan = tabla.select(PENDIENTES).null_count().sum_horizontal().item()
    if faltan:
        raise ValueError(f"m3x: {faltan} covariables faltantes; corre antes `covariables`")
    return tabla


def preparar(tabla: pl.DataFrame) -> DatosM3x:
    """Códigos de jugador y de grupo (en orden alfabético) para nucleo.regresion."""
    grupos = tuple(sorted(tabla["grupo"].unique()))
    codigos = tabla.select(
        (pl.col("gsis_id").rank("dense") - 1).cast(pl.Int64).alias("unidad"),
        pl.col("grupo").replace_strict(grupos, list(range(len(grupos))), return_dtype=pl.Int64),
    )
    panel = regresion.Panel(
        tabla["lesiones"].to_numpy().astype(float),
        tabla["exposicion"].to_numpy().astype(float),
        matriz(tabla),
        codigos["unidad"].to_numpy(),
        codigos["grupo"].to_numpy(),
    )
    return DatosM3x(tabla, panel, grupos)


def ajustar(datos: DatosM3x) -> tuple[regresion.Ajuste, regresion.Ajuste]:
    """M3x y el mismo panel sin pendientes, que es M3 contado por temporada."""
    p = datos.panel
    sin_pendientes = regresion.Panel(p.conteos, p.exposiciones, p.X[:, :0], p.unidad, p.grupo)
    return regresion.ajustar(p), regresion.ajustar(sin_pendientes)


def coeficientes(datos: DatosM3x, m3x: regresion.Ajuste, config: Config) -> pl.DataFrame:
    """β, error estándar y e^β con su IC de Wald: constantes por grupo y pendientes."""
    inferior, superior = regresion.intervalos(m3x, config.nivel_intervalo)
    beta = np.concatenate([m3x.constantes, m3x.pendientes])
    return pl.DataFrame(
        {
            "parametro": ["constante"] * len(datos.grupos) + list(PENDIENTES),
            "grupo": [*datos.grupos, *[None] * len(PENDIENTES)],
            "beta": beta,
            "ee": np.sqrt(np.diag(m3x.covarianza)),
            "exp_beta": np.exp(beta),
            "exp_inf90": np.exp(inferior),
            "exp_sup90": np.exp(superior),
        }
    )


def previas(datos: DatosM3x, m3x: regresion.Ajuste, base: regresion.Ajuste) -> pl.DataFrame:
    """Por grupo: a y CV con y sin pendientes, varianza explicada y μ media."""
    p = datos.panel
    mu = regresion.tasa(m3x.constantes, m3x.pendientes, p.X, p.grupo)
    esperadas = np.bincount(p.grupo, weights=p.exposiciones * mu)
    return pl.DataFrame(
        {
            "grupo": datos.grupos,
            "jugadores": np.bincount(p.grupo_de_unidad),
            "a": m3x.a,
            "cv": 1 / np.sqrt(m3x.a),
            "a_sin_covariables": base.a,
            "cv_sin_covariables": 1 / np.sqrt(base.a),
            "varianza_explicada": 1 - base.a / m3x.a,
            "tasa_media": esperadas / np.bincount(p.grupo, weights=p.exposiciones),
        }
    )


def varianza_explicada_total(previas: pl.DataFrame) -> float:
    """1 − CV² medio con pendientes / CV² medio sin ellas, promediando por jugador."""
    con = (previas["jugadores"] * previas["cv"] ** 2).sum()
    sin = (previas["jugadores"] * previas["cv_sin_covariables"] ** 2).sum()
    return float(1 - con / sin)


def fragilidad(datos: DatosM3x, m3x: regresion.Ajuste, config: Config) -> pl.DataFrame:
    """Posterior de u_i por jugador: la razón observado/esperado con credibilidad."""
    post = regresion.posterior(datos.panel, m3x)
    inferior, superior = bayes.intervalo_gamma(post.a_post, post.b_post, config.nivel_intervalo)
    a = m3x.a[datos.panel.grupo_de_unidad]
    # Las posteriores van en el orden de los códigos de unidad, que es el de gsis_id.
    jugadores = datos.tabla.group_by("gsis_id").agg(pl.col("grupo").first()).sort("gsis_id")
    return jugadores.with_columns(
        pl.Series("lesiones", post.observados).cast(pl.Int64),
        pl.Series("esperadas", post.esperados),
        pl.Series("a_post", post.a_post),
        pl.Series("b_post", post.b_post),
        pl.Series("z", post.esperados / (post.esperados + a)),
        pl.Series("fragilidad", post.a_post / post.b_post),
        pl.Series("fragilidad_inf90", inferior),
        pl.Series("fragilidad_sup90", superior),
    )


def riesgo_relativo(
    filas: pl.DataFrame,
    covariables: pl.DataFrame,
    coeficientes: pl.DataFrame,
    previas: pl.DataFrame,
) -> Vector:
    """μ_is / μ̄_g de cada fila (gsis_id, temporada, grupo), en el orden de `filas`.

    μ_is usa las covariables de esa temporada; en las de prueba, covariables.parquet
    ya trae el rol de la última temporada de entrenamiento.
    """
    constantes = coeficientes.filter(pl.col("parametro") == "constante").select(
        "grupo", pl.col("beta").alias("constante")
    )
    pendientes = dict(
        coeficientes.filter(pl.col("parametro") != "constante")
        .select("parametro", "beta")
        .iter_rows()
    )
    datos = (
        filas.select("gsis_id", "temporada", "grupo")
        .join(
            covariables.select("gsis_id", "temporada", *PENDIENTES),
            on=["gsis_id", "temporada"],
            how="left",
            maintain_order="left",
        )
        .join(constantes, on="grupo", how="left", maintain_order="left")
        .join(previas.select("grupo", "tasa_media"), on="grupo", how="left", maintain_order="left")
    )
    faltan = datos.null_count().sum_horizontal().item()
    if faltan:
        raise ValueError(f"m3x: {faltan} valores faltantes al predecir (covariables o grupo)")
    eta = datos["constante"].to_numpy() + matriz(datos) @ np.array(
        [pendientes[p] for p in PENDIENTES]
    )
    return np.exp(eta) / datos["tasa_media"].to_numpy()


def ejecutar(config: Config) -> None:
    procesados = config.rutas.procesados
    covariables = pl.read_parquet(procesados / "covariables.parquet")
    datos = preparar(jugador_temporadas(ajuste.entrenamiento(config), covariables, config))
    m3x, base = ajustar(datos)
    tabla_coeficientes = coeficientes(datos, m3x, config)
    tabla_previas = previas(datos, m3x, base)
    tabla_coeficientes.write_parquet(procesados / "m3x_coeficientes.parquet")
    tabla_previas.write_parquet(procesados / "m3x_previas.parquet")
    fragilidad(datos, m3x, config).write_parquet(procesados / "m3x_fragilidad.parquet")
    resumir(datos, tabla_coeficientes, tabla_previas)


def resumir(datos: DatosM3x, coeficientes: pl.DataFrame, previas: pl.DataFrame) -> None:
    log.info(
        "M3x con %s jugador-temporadas de %s jugadores",
        f"{datos.tabla.height:,}",
        f"{datos.panel.n_unidades:,}",
    )
    for nombre, e, inferior, superior in (
        coeficientes.filter(pl.col("parametro") != "constante")
        .select("parametro", "exp_beta", "exp_inf90", "exp_sup90")
        .iter_rows()
    ):
        log.info("M3x %s: e^β = %.3f (IC90 %.3f a %.3f)", nombre, e, inferior, superior)
    for g, cv, cv_sin, explicada in previas.select(
        "grupo", "cv", "cv_sin_covariables", "varianza_explicada"
    ).iter_rows():
        log.info(
            "M3x %s: CV %.3f sin covariables, %.3f con edad y rol; varianza explicada %.1f%%",
            g.ljust(4),
            cv_sin,
            cv,
            100 * explicada,
        )
    log.info("M3x varianza explicada en total: %.1f%%", 100 * varianza_explicada_total(previas))
