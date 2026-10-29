"""Etapa `validar`: H5, ¿el modelo predice mejor que el porcentaje de juegos jugados?

Todo se ajusta con las temporadas de entrenamiento y se evalúa en las de prueba
(2024 y 2025), que el ajuste nunca vio. Se comparan cuatro modelos:
    M0     fracción histórica de semanas disponibles del jugador (S o L entre
           S, L, F, R); sin historia, la de su grupo. Lo que se usa hoy.
    M1     matriz de la liga.
    M2     matriz de su grupo de posición (media posterior).
    M2+M3  la de M2 con la fila S ajustada por su fragilidad (media posterior).
La evaluación es entre jugadores que siguen en la liga: las salidas (X) se
quitan y las filas de las matrices se renormalizan sin X.

Métricas:
    semanal    log score y Brier de "disponible la semana siguiente", en cada
               transición observada (log score más alto es mejor).
    temporada  semanas en F o R predichas desde la semana 1 contra las
               observadas, en cadenas que juegan la temporada completa (MAE y
               sesgo; el sesgo es predicho − observado).
H5 compara M2+M3 contra M0 con intervalos bootstrap que remuestrean jugadores,
porque las semanas de un mismo jugador no son independientes.

Salidas en datos/procesados/:
    validacion.parquet     modelo, log_score, brier, transiciones, mae_temporada,
                           sesgo_temporada, temporadas
    validacion_h5.parquet  metrica, diferencia, inf90, sup90 (M2+M3 − M0)
    calibracion.parquet    modelo, decil, predicho, observado, transiciones
"""

from __future__ import annotations

import logging

import numpy as np
import polars as pl

from estocastico.config import Config
from estocastico.lesiones import actuarial, ajuste
from estocastico.nucleo import Matriz, Vector

log = logging.getLogger(__name__)

MODELOS = ("M0", "M1", "M2", "M2+M3")
DISPONIBLE = ("S", "L")
N_BOOTSTRAP = 2000
PISO_PROBABILIDAD = 1e-6  # para que un 0 o 1 exacto no dé log score infinito


def sin_salida(P: np.ndarray, config: Config) -> np.ndarray:
    """P (…, m, m) condicionada a seguir en la liga: sin X y filas renormalizadas."""
    x = config.estados.indice("X")
    condicionada = P.copy()
    condicionada[..., x] = 0.0
    sumas = condicionada.sum(axis=-1, keepdims=True)
    # La fila X queda en ceros (solo iba a X); se repone como absorbente abajo.
    condicionada = np.divide(condicionada, sumas, out=np.zeros_like(condicionada), where=sumas > 0)
    condicionada[..., x, :] = np.eye(P.shape[-1])[x]
    return condicionada


def prob_disponible(P: np.ndarray, origen: Vector, config: Config) -> Vector:
    """P(S o L la semana siguiente) para cada fila: P (n, m, m) condicionada, origen (n,)."""
    disponibles = list(config.estados.indices(DISPONIBLE))
    filas = P[np.arange(len(origen)), origen]
    return filas[:, disponibles].sum(axis=1)


def historial_m0(entrenamiento: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Fracción de semanas disponibles por jugador y, como respaldo, por grupo."""
    semanas = entrenamiento.filter(pl.col("estado") != "X").with_columns(
        pl.col("estado").is_in(DISPONIBLE).alias("disponible")
    )
    por_jugador = semanas.group_by("gsis_id").agg(pl.col("disponible").mean().alias("p0"))
    por_grupo = semanas.group_by("grupo_posicion").agg(
        pl.col("disponible").mean().alias("p0_grupo")
    )
    return por_jugador, por_grupo


def transiciones_prueba(prueba: pl.DataFrame) -> pl.DataFrame:
    """Cada paso de prueba con su estado siguiente, sin las salidas a X."""
    return (
        prueba.sort("cadena", "paso")
        .with_columns(pl.col("estado").shift(-1).over("cadena").alias("siguiente"))
        .filter(pl.col("siguiente").is_not_null(), pl.col("siguiente") != "X")
        .with_columns(pl.col("siguiente").is_in(DISPONIBLE).cast(pl.Float64).alias("y"))
    )


def matrices_por_fila(
    tabla: pl.DataFrame,
    matrices: dict[str, Matriz],
    fragilidad: dict[str, float] | None,
    config: Config,
) -> np.ndarray:
    """La matriz condicionada de cada fila: la de su grupo, con su fragilidad si se pide."""
    P = np.stack([matrices[g] for g in tabla["grupo_posicion"].to_list()])
    if fragilidad is not None:
        f = np.array([fragilidad.get(j, 1.0) for j in tabla["gsis_id"].to_list()])
        P = actuarial.con_fragilidad(P, f, config)
    return sin_salida(P, config)


def predecir(tabla: pl.DataFrame, insumos: dict[str, object], config: Config) -> dict[str, Vector]:
    """P(disponible la semana siguiente) de cada modelo para cada fila de `tabla`."""
    origen = np.array([config.estados.indice(e) for e in tabla["estado"].to_list()])
    m1 = {g: insumos["m1"] for g in insumos["m2"]}
    p0 = (
        # El orden debe ser el de `tabla`: M0 se alinea por posición con las demás predicciones.
        tabla.join(insumos["p0"], on="gsis_id", how="left", maintain_order="left")
        .join(insumos["p0_grupo"], on="grupo_posicion", how="left", maintain_order="left")
        .select(pl.coalesce("p0", "p0_grupo"))
        .to_series()
        .to_numpy()
    )
    return {
        "M0": p0,
        "M1": prob_disponible(matrices_por_fila(tabla, m1, None, config), origen, config),
        "M2": prob_disponible(
            matrices_por_fila(tabla, insumos["m2"], None, config), origen, config
        ),
        "M2+M3": prob_disponible(
            matrices_por_fila(tabla, insumos["m2"], insumos["fragilidad"], config), origen, config
        ),
    }


def log_score(probabilidades: Vector, observado: Vector) -> Vector:
    """log P(lo observado) de cada predicción binaria."""
    p = np.clip(probabilidades, PISO_PROBABILIDAD, 1 - PISO_PROBABILIDAD)
    return observado * np.log(p) + (1 - observado) * np.log(1 - p)


def cadenas_completas(prueba: pl.DataFrame) -> pl.DataFrame:
    """Cadenas que empiezan en la semana 1 y terminan por fin de temporada.

    Columnas: cadena, gsis_id, grupo_posicion, estado (inicial), horizonte, observadas
    (semanas en F o R después de la primera).
    """
    return (
        prueba.sort("cadena", "paso")
        .group_by("cadena", maintain_order=True)
        .agg(
            pl.col("gsis_id").first(),
            pl.col("grupo_posicion").first(),
            pl.col("estado").first(),
            pl.col("semana").first().alias("primera_semana"),
            pl.col("desenlace").last().alias("fin"),
            (pl.len() - 1).alias("horizonte"),
            pl.col("estado").slice(1).is_in(["F", "R"]).sum().alias("observadas"),
        )
        .filter(pl.col("primera_semana") == 1, pl.col("fin") == "fin_temporada")
        .drop("primera_semana", "fin")
    )


def predecir_temporada(
    cadenas: pl.DataFrame, insumos: dict[str, object], config: Config
) -> dict[str, Vector]:
    """Semanas en F o R predichas para cada cadena completa, por modelo."""
    disponible = predecir(cadenas, insumos, config)["M0"]
    salida = {"M0": (1 - disponible) * cadenas["horizonte"].to_numpy()}
    m1 = {g: insumos["m1"] for g in insumos["m2"]}
    opciones = {"M1": (m1, None), "M2": (insumos["m2"], None)}
    opciones["M2+M3"] = (insumos["m2"], insumos["fragilidad"])
    for modelo, (matrices, fragilidad) in opciones.items():
        P = matrices_por_fila(cadenas, matrices, fragilidad, config)
        salida[modelo] = np.array(
            [
                actuarial.semanas(P[[n]], config.estados.indice(e), h, config)["cubiertas"][0]
                for n, (e, h) in enumerate(cadenas.select("estado", "horizonte").iter_rows())
            ]
        )
    return salida


def diferencia_bootstrap(
    jugadores: Vector, mejora: Vector, rng: np.random.Generator
) -> tuple[float, float, float]:
    """Media de `mejora` y su intervalo al 90% remuestreando jugadores completos."""
    ids, indice = np.unique(jugadores, return_inverse=True)
    sumas = np.bincount(indice, weights=mejora)
    conteos = np.bincount(indice).astype(float)
    elegidos = rng.integers(0, len(ids), size=(N_BOOTSTRAP, len(ids)))
    remuestras = sumas[elegidos].sum(axis=1) / conteos[elegidos].sum(axis=1)
    return (
        float(mejora.mean()),
        float(np.quantile(remuestras, 0.05)),
        float(np.quantile(remuestras, 0.95)),
    )


def calibracion(tabla: pl.DataFrame, predicciones: dict[str, Vector]) -> pl.DataFrame:
    """Por decil de probabilidad predicha: media predicha contra frecuencia observada."""
    piezas = []
    for modelo in ("M0", "M2+M3"):
        piezas.append(
            pl.DataFrame({"predicho": predicciones[modelo], "y": tabla["y"].to_numpy()})
            .with_columns(
                pl.col("predicho")
                .qcut(10, labels=[str(d) for d in range(1, 11)], allow_duplicates=True)
                .cast(pl.String)
                .cast(pl.Int32)
                .alias("decil")
            )
            .group_by("decil")
            .agg(
                pl.col("predicho").mean(),
                pl.col("y").mean().alias("observado"),
                pl.len().alias("transiciones"),
            )
            .with_columns(pl.lit(modelo).alias("modelo"))
        )
    return (
        pl.concat(piezas)
        .select("modelo", "decil", "predicho", "observado", "transiciones")
        .sort("modelo", "decil")
    )


def insumos_modelo(config: Config) -> dict[str, object]:
    procesados = config.rutas.procesados
    p0, p0_grupo = historial_m0(ajuste.entrenamiento(config))
    fragilidad = pl.read_parquet(procesados / "m3_fragilidad.parquet")
    return {
        "m1": ajuste.cargar_m1(config),
        "m2": ajuste.cargar_m2(config, "media"),
        "fragilidad": dict(fragilidad.select("gsis_id", "fragilidad").iter_rows()),
        "p0": p0,
        "p0_grupo": p0_grupo,
    }


def ejecutar(config: Config) -> None:
    procesados = config.rutas.procesados
    rng = np.random.default_rng(config.semilla)
    insumos = insumos_modelo(config)
    prueba = ajuste.cargar_estados(config, config.muestra.prueba)

    tabla = transiciones_prueba(prueba)
    predicciones = predecir(tabla, insumos, config)
    y = tabla["y"].to_numpy()
    cadenas = cadenas_completas(prueba)
    temporada = predecir_temporada(cadenas, insumos, config)
    observadas = cadenas["observadas"].to_numpy()

    filas = []
    for modelo in MODELOS:
        error = temporada[modelo] - observadas
        filas.append(
            {
                "modelo": modelo,
                "log_score": float(log_score(predicciones[modelo], y).mean()),
                "brier": float(((predicciones[modelo] - y) ** 2).mean()),
                "transiciones": len(y),
                "mae_temporada": float(np.abs(error).mean()),
                "sesgo_temporada": float(error.mean()),
                "temporadas": len(observadas),
            }
        )
    resultados = pl.DataFrame(filas)
    resultados.write_parquet(procesados / "validacion.parquet")

    filas_h5 = []
    for base in ("M0", "M2"):
        mejora_log = log_score(predicciones["M2+M3"], y) - log_score(predicciones[base], y)
        mejora_mae = np.abs(temporada[base] - observadas) - np.abs(temporada["M2+M3"] - observadas)
        filas_h5 += [
            (
                f"log score semanal, M2+M3 − {base}",
                *diferencia_bootstrap(tabla["gsis_id"].to_numpy(), mejora_log, rng),
            ),
            (
                f"MAE de temporada, {base} − M2+M3",
                *diferencia_bootstrap(cadenas["gsis_id"].to_numpy(), mejora_mae, rng),
            ),
        ]
    h5 = pl.DataFrame(filas_h5, schema=["metrica", "diferencia", "inf90", "sup90"], orient="row")
    h5.write_parquet(procesados / "validacion_h5.parquet")
    calibracion(tabla, predicciones).write_parquet(procesados / "calibracion.parquet")

    with pl.Config(tbl_width_chars=160, tbl_hide_dataframe_shape=True, fmt_str_lengths=40):
        log.info("validación en %s:\n%s", config.muestra.prueba, resultados)
        log.info("H5, mejora de M2+M3 (positivo = M2+M3 mejor):\n%s", h5)
