"""Etapa `validar`: H5, ¿el modelo predice mejor que el porcentaje de juegos jugados?

Todo se ajusta con las temporadas de entrenamiento y se evalúa en las de prueba
(2024 y 2025), que el ajuste nunca vio. Se comparan cuatro modelos:
    M0     fracción histórica de semanas disponibles del jugador (S o L entre
           S, L, F, R); sin historia, la de su grupo. Lo que se usa hoy.
    M1     matriz de la liga.
    M2     matriz de su grupo de posición (media posterior).
    M2+M3  la de M2 con la fila S ajustada por su fragilidad (media posterior).
La evaluación es entre jugadores que siguen en el roster: las salidas (X) se
quitan y las filas de las matrices se renormalizan sin X.

Métricas:
    semanal    log score y Brier de "disponible la semana siguiente", en cada
               transición observada (log score más alto es mejor).
    temporada  semanas en F o R predichas desde la semana 1 contra las
               observadas, en cadenas que juegan la temporada completa (MAE y
               sesgo; el sesgo es predicho − observado).
H5 compara M2+M3 contra M0 con intervalos bootstrap que remuestrean jugadores,
porque las semanas de un mismo jugador no son independientes.

M0 le da probabilidad 1 a quien nunca dejó de estar disponible en el
entrenamiento, así que su log score depende del piso PISO_PROBABILIDAD cuando
ese jugador se lesiona. Por eso la conclusión de H5 descansa en el Brier y el
MAE de temporada, que no dependen del piso.

Salidas en datos/procesados/:
    validacion.parquet     modelo, log_score, brier, transiciones, mae_temporada,
                           sesgo_temporada, cadenas
    validacion_h5.parquet  metrica, diferencia, inf90, sup90 (M2+M3 − M0)
    calibracion.parquet    modelo, decil, predicho, observado, transiciones
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import polars as pl

from estocastico.config import Config
from estocastico.lesiones import actuarial, ajuste
from estocastico.nucleo import Matriz, Vector, markov

log = logging.getLogger(__name__)

MODELOS = ("M0", "M1", "M2", "M2+M3")
N_BOOTSTRAP = 2000
PISO_PROBABILIDAD = 1e-6  # para que un 0 o 1 exacto no dé log score infinito


@dataclass(frozen=True)
class Insumos:
    """Lo que cada modelo necesita, todo estimado con las temporadas de entrenamiento."""

    m1: Matriz  # matriz de la liga
    m2: dict[str, Matriz]  # media posterior por grupo de posición
    fragilidad: dict[str, float]  # fragilidad posterior por jugador (M3)
    p0: pl.DataFrame  # M0 por jugador: gsis_id, p0
    p0_grupo: pl.DataFrame  # M0 de respaldo por grupo: grupo_posicion, p0_grupo

    def matrices(self, modelo: str) -> tuple[dict[str, Matriz], dict[str, float] | None]:
        """Matriz por grupo y, si aplica, fragilidad por jugador de un modelo de cadena."""
        if modelo == "M1":
            return {g: self.m1 for g in self.m2}, None
        if modelo == "M2":
            return self.m2, None
        return self.m2, self.fragilidad


def sin_salida(P: np.ndarray, config: Config) -> np.ndarray:
    """P (…, m, m) sin X: en cada paso se condiciona a no salir del roster."""
    return markov.condicionar_sin(P, config.estados.indice("X"))


def prob_disponible(P: np.ndarray, origen: Vector, config: Config) -> Vector:
    """P(S o L la semana siguiente) para cada fila: P (n, m, m) condicionada, origen (n,)."""
    disponibles = list(config.estados.indices(config.estados.disponibles))
    filas = P[np.arange(len(origen)), origen]
    return filas[:, disponibles].sum(axis=1)


def historial_m0(entrenamiento: pl.DataFrame, config: Config) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Fracción de semanas disponibles por jugador y, como respaldo, por grupo."""
    semanas = entrenamiento.filter(pl.col("estado") != "X").with_columns(
        pl.col("estado").is_in(config.estados.disponibles).alias("disponible")
    )
    por_jugador = semanas.group_by("gsis_id").agg(pl.col("disponible").mean().alias("p0"))
    por_grupo = semanas.group_by("grupo_posicion").agg(
        pl.col("disponible").mean().alias("p0_grupo")
    )
    return por_jugador, por_grupo


def transiciones_prueba(prueba: pl.DataFrame, config: Config) -> pl.DataFrame:
    """Cada paso de prueba con su estado siguiente, sin las salidas a X."""
    return (
        prueba.sort("cadena", "paso")
        .with_columns(pl.col("estado").shift(-1).over("cadena").alias("siguiente"))
        .filter(pl.col("siguiente").is_not_null(), pl.col("siguiente") != "X")
        .with_columns(
            pl.col("siguiente").is_in(config.estados.disponibles).cast(pl.Float64).alias("y")
        )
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


def prediccion_m0(tabla: pl.DataFrame, insumos: Insumos) -> Vector:
    """P(disponible) según M0 para cada fila de `tabla`, en el mismo orden."""
    return (
        # El orden debe ser el de `tabla`: M0 se alinea por posición con las demás predicciones.
        tabla.join(insumos.p0, on="gsis_id", how="left", maintain_order="left")
        .join(insumos.p0_grupo, on="grupo_posicion", how="left", maintain_order="left")
        .select(pl.coalesce("p0", "p0_grupo"))
        .to_series()
        .to_numpy()
    )


def predecir(tabla: pl.DataFrame, insumos: Insumos, config: Config) -> dict[str, Vector]:
    """P(disponible la semana siguiente) de cada modelo para cada fila de `tabla`."""
    origen = np.array([config.estados.indice(e) for e in tabla["estado"].to_list()])
    predicciones = {"M0": prediccion_m0(tabla, insumos)}
    for modelo in MODELOS[1:]:
        P = matrices_por_fila(tabla, *insumos.matrices(modelo), config)
        predicciones[modelo] = prob_disponible(P, origen, config)
    return predicciones


def log_score(probabilidades: Vector, observado: Vector) -> Vector:
    """log P(lo observado) de cada predicción binaria."""
    p = np.clip(probabilidades, PISO_PROBABILIDAD, 1 - PISO_PROBABILIDAD)
    return observado * np.log(p) + (1 - observado) * np.log(1 - p)


def cadenas_completas(prueba: pl.DataFrame, config: Config) -> pl.DataFrame:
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
            pl.col("estado")
            .slice(1)
            .is_in(config.estados.cubiertos_por_seguro)
            .sum()
            .alias("observadas"),
        )
        .filter(pl.col("primera_semana") == 1, pl.col("fin") == "fin_temporada")
        .drop("primera_semana", "fin")
    )


def predecir_temporada(
    cadenas: pl.DataFrame, insumos: Insumos, config: Config
) -> dict[str, Vector]:
    """Semanas en F o R predichas para cada cadena completa, por modelo."""
    horizontes = cadenas["horizonte"].to_numpy()
    salida = {"M0": (1 - prediccion_m0(cadenas, insumos)) * horizontes}
    for modelo in MODELOS[1:]:
        P = matrices_por_fila(cadenas, *insumos.matrices(modelo), config)
        salida[modelo] = np.array(
            [
                actuarial.semanas(P[[n]], config.estados.indice(e), h, config)["cubiertas"][0]
                for n, (e, h) in enumerate(cadenas.select("estado", "horizonte").iter_rows())
            ]
        )
    return salida


def diferencia_bootstrap(
    jugadores: Vector, mejora: Vector, rng: np.random.Generator, config: Config
) -> tuple[float, float, float]:
    """Media de `mejora` y su intervalo remuestreando jugadores completos."""
    ids, indice = np.unique(jugadores, return_inverse=True)
    sumas = np.bincount(indice, weights=mejora)
    conteos = np.bincount(indice).astype(float)
    elegidos = rng.integers(0, len(ids), size=(N_BOOTSTRAP, len(ids)))
    remuestras = sumas[elegidos].sum(axis=1) / conteos[elegidos].sum(axis=1)
    inferior, superior = np.quantile(remuestras, config.cuantiles_intervalo)
    return float(mejora.mean()), float(inferior), float(superior)


def calibracion(tabla: pl.DataFrame, predicciones: dict[str, Vector]) -> pl.DataFrame:
    """Por decil de probabilidad predicha: media predicha contra frecuencia observada.

    Con empates (M0 da 1.0 a muchos jugadores) algunos deciles se juntan y
    quedan menos de diez grupos.
    """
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


def insumos_modelo(config: Config) -> Insumos:
    p0, p0_grupo = historial_m0(ajuste.entrenamiento(config), config)
    fragilidad = pl.read_parquet(config.rutas.procesados / "m3_fragilidad.parquet")
    return Insumos(
        m1=ajuste.cargar_m1(config),
        m2=ajuste.cargar_m2(config, "media"),
        fragilidad=dict(fragilidad.select("gsis_id", "fragilidad").iter_rows()),
        p0=p0,
        p0_grupo=p0_grupo,
    )


def metricas(
    predicciones: dict[str, Vector], y: Vector, temporada: dict[str, Vector], observadas: Vector
) -> pl.DataFrame:
    """Una fila por modelo con las métricas semanales y de temporada."""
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
                "cadenas": len(observadas),
            }
        )
    return pl.DataFrame(filas)


def mejoras_h5(
    tabla: pl.DataFrame,
    predicciones: dict[str, Vector],
    cadenas: pl.DataFrame,
    temporada: dict[str, Vector],
    rng: np.random.Generator,
    config: Config,
) -> pl.DataFrame:
    """Mejora de M2+M3 sobre M0 (H5) y sobre M2 (lo que aporta M3), con IC bootstrap."""
    y, observadas = tabla["y"].to_numpy(), cadenas["observadas"].to_numpy()
    filas = []
    for base in ("M0", "M2"):
        mejora_log = log_score(predicciones["M2+M3"], y) - log_score(predicciones[base], y)
        mejora_mae = np.abs(temporada[base] - observadas) - np.abs(temporada["M2+M3"] - observadas)
        filas += [
            (
                f"log score semanal, M2+M3 − {base}",
                *diferencia_bootstrap(tabla["gsis_id"].to_numpy(), mejora_log, rng, config),
            ),
            (
                f"MAE de temporada, {base} − M2+M3",
                *diferencia_bootstrap(cadenas["gsis_id"].to_numpy(), mejora_mae, rng, config),
            ),
        ]
    return pl.DataFrame(filas, schema=["metrica", "diferencia", "inf90", "sup90"], orient="row")


def ejecutar(config: Config) -> None:
    procesados = config.rutas.procesados
    rng = np.random.default_rng(config.semilla)
    insumos = insumos_modelo(config)
    prueba = ajuste.cargar_estados(config, config.muestra.prueba)

    tabla = transiciones_prueba(prueba, config)
    predicciones = predecir(tabla, insumos, config)
    cadenas = cadenas_completas(prueba, config)
    temporada = predecir_temporada(cadenas, insumos, config)

    resultados = metricas(
        predicciones, tabla["y"].to_numpy(), temporada, cadenas["observadas"].to_numpy()
    )
    resultados.write_parquet(procesados / "validacion.parquet")
    h5 = mejoras_h5(tabla, predicciones, cadenas, temporada, rng, config)
    h5.write_parquet(procesados / "validacion_h5.parquet")
    calibracion(tabla, predicciones).write_parquet(procesados / "calibracion.parquet")

    with pl.Config(tbl_width_chars=160, tbl_hide_dataframe_shape=True, fmt_str_lengths=40):
        log.info("validación en %s:\n%s", config.muestra.prueba, resultados)
        log.info("H5, mejora de M2+M3 (positivo = M2+M3 mejor):\n%s", h5)
