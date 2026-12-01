"""Etapa `actuarial`: semanas esperadas disponibles y prima del seguro de salario.

La póliza se compra antes de un partido, con el jugador en el estado i, y paga
el salario de cada uno de los h partidos siguientes en que esté fuera (F) o en
reserva por lesión (R). Las semanas en X no pagan: el seguro cubre lesión, no
salida del roster. Con P la matriz del jugador:
    disponibles  D_i = Σ_{k=1}^{h} Σ_{j∈{S,L}} (P^k)[i, j]
    cubiertas    C_i = Σ_{k=1}^{h} Σ_{j∈{F,R}} (P^k)[i, j]
    prima pura   π_i = (salario / partidos) · C_i
La P del jugador es la de su grupo (M2) con la fila S ajustada por su
fragilidad (M3): S → L, F, R se multiplican por f = λ_j / (a_g / b_g) y S → S
absorbe la diferencia. La incertidumbre sale de muestrear P_g ~ Dirichlet y
λ_j ~ Gamma a la vez; la prima con recargo es el percentil
config.percentil_recargo de esas muestras.

Con M3x (v2) f = u_i · μ_i / μ̄_g: u_i ~ Gamma posterior de lesiones.m3x y μ_i / μ̄_g
el riesgo de su edad y rol. Usa las mismas muestras de P que la v1, así que la
diferencia entre las dos primas es solo la fragilidad, y sortea u_i con
config.semilla_m3x para no mover los sorteos de la v1.

Usamos Markov y no semi-Markov porque, aunque H3 rechaza la falta de memoria,
el riesgo por duración apenas cambia las semanas esperadas (ver
lesiones.hipotesis y semi_markov.parquet).

Salidas en datos/procesados/:
    semanas_esperadas.parquet  grupo, estado_inicial, horizonte, media e IC90 de
                               disponibles, cubiertas y fuera del roster
    primas.parquet             jugadores de ejemplo: salario, fragilidad, prima; y
                               en la v2 la misma prima con M3x para 2024 (edad de
                               2024 y rol de 2023): propension_m3x, riesgo_m3x,
                               fragilidad_m3x y prima_*_m3x
    analisis_cadena.parquet    primer paso, P(R) y matriz fundamental por grupo
                               (lesiones.absorcion)
    primas_mvp.parquet         las mismas columnas que primas.parquet para los MVP
                               que compara la presentación (MVPS)
"""

from __future__ import annotations

import logging
from types import MappingProxyType

import numpy as np
import polars as pl

from estocastico.config import Config
from estocastico.lesiones import absorcion, ajuste, m3x
from estocastico.nucleo import Matriz, Vector, bayes

log = logging.getLogger(__name__)

TEMPORADA = 17  # partidos de una temporada regular desde 2021: el horizonte de la póliza
HORIZONTES = (4, 8, TEMPORADA)  # un mes, media temporada y la temporada completa
# Jugadores de ejemplo: con historial suficiente y contrato de estrella.
EXPOSICION_MINIMA = 50
SALARIO_ESTRELLA = 20.0  # millones de dólares por año (APY)
# Los MVP que compara la presentación (gsis_id → prefijo de sus macros). Van por id porque
# hay otro Lamar Jackson, un DB.
MVPS = MappingProxyType({"00-0034796": "Lamar", "00-0034857": "Allen"})


def con_fragilidad(P: np.ndarray, f: Vector, config: Config) -> np.ndarray:
    """Copia de P (n, m, m) con la fila S ajustada por la fragilidad f (n,)."""
    s = config.estados.indice("S")
    lesion = list(config.estados.indices(config.estados.lesion))
    ajustada = P.copy()
    ajustada[:, s, lesion] = P[:, s, lesion] * f[:, None]
    resto = ajustada[:, s].sum(axis=1) - ajustada[:, s, s]
    if (resto > 1).any():
        raise ValueError("la fragilidad deja la probabilidad de seguir sano por debajo de 0")
    ajustada[:, s, s] = 1 - resto
    return ajustada


def semanas(P: np.ndarray, inicio: int, horizonte: int, config: Config) -> dict[str, Vector]:
    """Semanas esperadas disponibles, cubiertas y fuera del roster para cada P (n, m, m).

    Suma de ocupación: la distribución avanza un paso a la vez desde `inicio` y
    se acumula lo que pasa en cada estado durante los `horizonte` pasos.
    """
    distribucion = np.zeros(P.shape[:2])
    distribucion[:, inicio] = 1.0
    ocupacion = np.zeros(P.shape[:2])
    for _ in range(horizonte):
        distribucion = np.einsum("nm,nmk->nk", distribucion, P)
        ocupacion += distribucion
    e = config.estados
    columnas = {
        "disponibles": e.disponibles,
        "cubiertas": e.cubiertos_por_seguro,
        "fuera": e.absorbentes,
    }
    return {
        nombre: ocupacion[:, list(e.indices(estados))].sum(axis=1)
        for nombre, estados in columnas.items()
    }


def resumen(valores: Vector, prefijo: str, config: Config) -> dict[str, float]:
    """Media e intervalo de las muestras posteriores de una cantidad."""
    inferior, superior = np.quantile(valores, config.cuantiles_intervalo)
    return {
        f"{prefijo}_media": float(valores.mean()),
        f"{prefijo}_inf90": float(inferior),
        f"{prefijo}_sup90": float(superior),
    }


def muestras_grupo(alpha: Matriz, n: int, rng: np.random.Generator, config: Config) -> np.ndarray:
    absorbentes = list(config.estados.indices(config.estados.absorbentes))
    return bayes.muestrear_matrices(alpha, absorbentes, n, rng)


def tabla_semanas(
    alphas: dict[str, Matriz], rng: np.random.Generator, config: Config
) -> pl.DataFrame:
    """Jugador típico (fragilidad 1) de cada grupo, por estado inicial y horizonte."""
    filas = []
    for grupo, alpha in alphas.items():
        P = muestras_grupo(alpha, config.n_muestras_posterior, rng, config)
        for estado in config.estados.transitorios:
            for h in HORIZONTES:
                resultado = semanas(P, config.estados.indice(estado), h, config)
                fila = {"grupo": grupo, "estado_inicial": estado, "horizonte": h}
                for nombre, valores in resultado.items():
                    fila |= resumen(valores, nombre, config)
                filas.append(fila)
    return pl.DataFrame(filas).with_columns(
        (pl.col("cubiertas_media") / pl.col("horizonte")).alias("tasa_prima")
    )


def contratos_vigentes(config: Config) -> pl.DataFrame:
    """Último contrato de cada jugador: nombre y salario anual promedio (millones)."""
    return (
        pl.read_parquet(config.rutas.crudos / "contracts.parquet")
        .filter(pl.col("gsis_id").is_not_null(), pl.col("apy") > 0)
        .sort("gsis_id", "year_signed", "apy", descending=[False, True, True])
        .unique("gsis_id", keep="first", maintain_order=True)
        .select("gsis_id", pl.col("player").alias("nombre"), pl.col("apy").alias("salario"))
    )


def elegir_ejemplos(fragilidad: pl.DataFrame, contratos: pl.DataFrame) -> pl.DataFrame:
    """Cuatro perfiles por regla fija.

    Estrella más frágil, estrella más durable, QB mejor pagado y RB mejor pagado.
    """
    base = fragilidad.join(contratos, on="gsis_id").filter(
        pl.col("exposicion") >= EXPOSICION_MINIMA
    )
    estrellas = base.filter(pl.col("salario") >= SALARIO_ESTRELLA)
    perfiles = [
        ("estrella más frágil", estrellas.sort("fragilidad", descending=True)),
        ("estrella más durable", estrellas.sort("fragilidad")),
        ("QB mejor pagado", base.filter(pl.col("grupo") == "QB").sort("salario", descending=True)),
        ("RB mejor pagado", base.filter(pl.col("grupo") == "RB").sort("salario", descending=True)),
    ]
    elegidos: list[pl.DataFrame] = []
    for perfil, candidatos in perfiles:
        usados = {fila["gsis_id"] for tabla in elegidos for fila in tabla.iter_rows(named=True)}
        libres = candidatos.filter(~pl.col("gsis_id").is_in(list(usados)))
        if libres.height:
            elegidos.append(libres.head(1).with_columns(pl.lit(perfil).alias("perfil")))
    return pl.concat(elegidos)


def prima(P: np.ndarray, f: Vector, salario: float, config: Config) -> dict[str, float]:
    """Prima de una temporada, comprada sano antes de la semana 1, con P (n, m, m) y f (n,)."""
    resultado = semanas(con_fragilidad(P, f, config), config.estados.indice("S"), TEMPORADA, config)
    pago_por_partido = salario / TEMPORADA
    primas = resultado["cubiertas"] * pago_por_partido
    return {
        **resumen(resultado["cubiertas"], "cubiertas", config),
        "prima_pura": float(primas.mean()),
        "prima_recargada": float(np.quantile(primas, config.percentil_recargo)),
        "tasa_prima": float(primas.mean() / salario),
    }


def prima_jugador(
    jugador: dict[str, object],
    P: np.ndarray,
    previa: dict[str, float],
    rng: np.random.Generator,
    config: Config,
) -> dict[str, object]:
    """Distribución de la prima con M3: P muestreada de su grupo y λ_j de su posterior."""
    a_post, b_post = jugador["a_post"], jugador["b_post"]
    f = rng.gamma(a_post, 1 / b_post, size=len(P)) / (previa["a"] / previa["b"])
    return {
        "perfil": jugador["perfil"],
        "nombre": jugador["nombre"],
        "grupo": jugador["grupo"],
        "salario": jugador["salario"],
        "exposicion": jugador["exposicion"],
        "lesiones": jugador["lesiones"],
        "fragilidad": jugador["fragilidad"],
        **prima(P, f, float(jugador["salario"]), config),
    }


def prima_jugador_m3x(
    jugador: dict[str, object],
    P: np.ndarray,
    propension: dict[str, float],
    riesgo: float,
    rng: np.random.Generator,
    config: Config,
) -> dict[str, float]:
    """La misma prima con M3x: f = u_i · riesgo, con u_i ~ Gamma(a_post, b_post) de M3x."""
    a_post, b_post = propension["a_post"], propension["b_post"]
    f = rng.gamma(a_post, 1 / b_post, size=len(P)) * riesgo
    resultado = prima(P, f, float(jugador["salario"]), config)
    return {
        "propension_m3x": a_post / b_post,
        "riesgo_m3x": riesgo,
        "fragilidad_m3x": a_post / b_post * riesgo,
        **{f"{c}_m3x": resultado[c] for c in ("prima_pura", "prima_recargada", "tasa_prima")},
    }


def registrar_temporada(tabla: pl.DataFrame) -> None:
    """Jugador típico de cada grupo, comprado sano, en una temporada completa."""
    temporada = tabla.filter(pl.col("estado_inicial") == "S", pl.col("horizonte") == TEMPORADA)
    for fila in temporada.sort("tasa_prima", descending=True).iter_rows(named=True):
        log.info(
            "%s sano, temporada de %d partidos: %.1f disponibles, %.2f cubiertas"
            " (IC90 %.2f a %.2f), prima pura %.1f%% del salario",
            fila["grupo"].ljust(4),
            TEMPORADA,
            fila["disponibles_media"],
            fila["cubiertas_media"],
            fila["cubiertas_inf90"],
            fila["cubiertas_sup90"],
            100 * fila["tasa_prima"],
        )


def primas_ejemplo(
    alphas: dict[str, Matriz],
    rng: np.random.Generator,
    rng_m3x: np.random.Generator,
    config: Config,
) -> pl.DataFrame:
    """Prima de una temporada para los jugadores de ejemplo (elegir_ejemplos), con M3 y M3x."""
    fragilidad = pl.read_parquet(config.rutas.procesados / "m3_fragilidad.parquet")
    ejemplos = elegir_ejemplos(fragilidad, contratos_vigentes(config))
    return primas_de(ejemplos, alphas, rng, rng_m3x, config)


def primas_mvp(alphas: dict[str, Matriz], config: Config) -> pl.DataFrame:
    """Prima de los MVP de la presentación (MVPS), con el método de primas_ejemplo.

    No salen de una regla: se eligieron para la plática. Su generador es aparte
    (config.semilla_mvp), así que no mueven ningún sorteo de los ejemplos. El perfil
    de cada fila es el prefijo de sus macros en lesiones.cifras.
    """
    fragilidad = pl.read_parquet(config.rutas.procesados / "m3_fragilidad.parquet")
    jugadores = (
        pl.DataFrame({"gsis_id": list(MVPS), "perfil": list(MVPS.values())})
        .join(fragilidad, on="gsis_id", how="left", maintain_order="left")
        .join(contratos_vigentes(config), on="gsis_id", how="left", maintain_order="left")
    )
    if jugadores.null_count().sum_horizontal().item():
        raise ValueError("a un MVP de la presentación le falta fragilidad o contrato")
    rng = np.random.default_rng(config.semilla_mvp)
    return primas_de(jugadores, alphas, rng, rng, config)


def primas_de(
    jugadores: pl.DataFrame,
    alphas: dict[str, Matriz],
    rng: np.random.Generator,
    rng_m3x: np.random.Generator,
    config: Config,
) -> pl.DataFrame:
    """Prima de una temporada con M3 y M3x para cada jugador, en el orden de `jugadores`.

    `jugadores` trae la fragilidad de M3, el contrato y el perfil. La de M3x es para
    la primera temporada de prueba (2024), con su edad de ese año y el rol de
    covariables.parquet, que es el de 2023.
    """
    procesados = config.rutas.procesados
    previas = {
        fila["grupo"]: fila
        for fila in pl.read_parquet(procesados / "m3_previas.parquet").iter_rows(named=True)
    }
    propension = {
        fila["gsis_id"]: fila
        for fila in pl.read_parquet(procesados / "m3x_fragilidad.parquet").iter_rows(named=True)
    }
    riesgo = m3x.riesgo_relativo(
        jugadores.select("gsis_id", "grupo", temporada=pl.lit(config.muestra.prueba[0])),
        pl.read_parquet(procesados / "covariables.parquet"),
        pl.read_parquet(procesados / "m3x_coeficientes.parquet"),
        pl.read_parquet(procesados / "m3x_previas.parquet"),
    )
    filas = []
    for jugador, r in zip(jugadores.iter_rows(named=True), riesgo, strict=True):
        grupo = jugador["grupo"]
        P = muestras_grupo(alphas[grupo], config.n_muestras_posterior, rng, config)
        filas.append(
            prima_jugador(jugador, P, previas[grupo], rng, config)
            | prima_jugador_m3x(jugador, P, propension[jugador["gsis_id"]], r, rng_m3x, config)
        )
    return pl.DataFrame(filas)


def ejecutar(config: Config) -> None:
    procesados = config.rutas.procesados
    rng = np.random.default_rng(config.semilla)
    alphas = ajuste.cargar_alphas(config)

    tabla = tabla_semanas(alphas, rng, config)
    tabla.write_parquet(procesados / "semanas_esperadas.parquet")
    registrar_temporada(tabla)

    primas = primas_ejemplo(alphas, rng, np.random.default_rng(config.semilla_m3x), config)
    primas.write_parquet(procesados / "primas.parquet")
    columnas = ["perfil", "nombre", "grupo", "salario", "fragilidad", "cubiertas_media"]
    with pl.Config(tbl_width_chars=200, tbl_cols=12, tbl_hide_dataframe_shape=True):
        log.info(
            "primas de una temporada (millones de dólares):\n%s",
            primas.select(*columnas, "prima_pura", "prima_recargada", "tasa_prima"),
        )
    absorcion.ejecutar(config, TEMPORADA, rng)
    mvp = primas_mvp(alphas, config)
    mvp.write_parquet(procesados / "primas_mvp.parquet")
    with pl.Config(tbl_width_chars=200, tbl_cols=12, tbl_hide_dataframe_shape=True):
        log.info(
            "primas de los MVP de la presentación (millones de dólares):\n%s",
            mvp.select(*columnas[1:], "prima_pura", "tasa_prima", "tasa_prima_m3x"),
        )
