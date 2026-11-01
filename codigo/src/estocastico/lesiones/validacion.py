"""Etapa `validar`: H5, ¿el modelo predice mejor que el porcentaje de juegos jugados?

Todo se ajusta con las temporadas de entrenamiento y se evalúa en las de prueba
(2024 y 2025), que el ajuste nunca vio. Se comparan cinco modelos:
    M0     fracción histórica de semanas disponibles del jugador (S o L entre
           S, L, F, R); sin historia, la de su grupo. Lo que se usa hoy.
    M1     matriz de la liga.
    M2     matriz de su grupo de posición (media posterior).
    M2+M3  la de M2 con la fila S ajustada por su fragilidad (media posterior).
    M2+M3x (v2) la de M2 con la fila S ajustada por f = E[u_i] · μ_is / μ̄_g de
           lesiones.m3x: su propensión después de edad y rol, por el riesgo de su
           edad, rol y novato en esa temporada. La edad es la de la temporada y el
           rol, el de 2023 (covariables), así que 2024 no entra a predecir 2025.
La evaluación es entre jugadores que siguen en el roster: las salidas (X) se
quitan y las filas de las matrices se renormalizan sin X.

Métricas:
    semanal    log score y Brier de "disponible la semana siguiente", en cada
               transición observada (log score más alto es mejor).
    temporada  semanas en F o R predichas desde la semana 1 contra las
               observadas, en cadenas que juegan la temporada completa (MAE y
               sesgo; el sesgo es predicho − observado).
H5 compara M2+M3 contra M0 con intervalos bootstrap que remuestrean jugadores,
porque las semanas de un mismo jugador no son independientes. La v2 agrega
M2+M3x contra M2+M3 con su propio generador (config.semilla_m3x), para que los
sorteos de la v1 no cambien.

M0 le da probabilidad 1 a quien nunca dejó de estar disponible en el
entrenamiento, así que su log score depende del piso PISO_PROBABILIDAD cuando
ese jugador se lesiona. Por eso la conclusión de H5 descansa en el Brier y el
MAE de temporada, que no dependen del piso.

Salidas en datos/procesados/:
    validacion.parquet     modelo, log_score, brier, transiciones, mae_temporada,
                           sesgo_temporada, cadenas
    validacion_h5.parquet  metrica, diferencia, inf90, sup90 (M2+M3 − M0, M2+M3 − M2
                           y M2+M3x − M2+M3)
    calibracion.parquet    modelo, decil, predicho, observado, transiciones
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import numpy as np
import polars as pl

from estocastico.config import Config
from estocastico.lesiones import actuarial, ajuste, m3x
from estocastico.nucleo import Matriz, Vector, markov

log = logging.getLogger(__name__)

MODELOS = ("M0", "M1", "M2", "M2+M3", "M2+M3x")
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
    propension_m3x: dict[str, float]  # E[u_i] por jugador (M3x)
    covariables: pl.DataFrame  # edad, rol previo y novato por jugador-temporada
    m3x_coeficientes: pl.DataFrame
    m3x_previas: pl.DataFrame

    def matrices(self, modelo: str) -> dict[str, Matriz]:
        """Matriz por grupo de un modelo de cadena: la de la liga en M1, la del grupo si no."""
        return {g: self.m1 for g in self.m2} if modelo == "M1" else self.m2

    def fragilidad_por_fila(self, modelo: str, tabla: pl.DataFrame) -> Vector | None:
        """Multiplicador de la fila S en cada fila de `tabla`; None si el modelo no lo usa."""
        if modelo == "M2+M3":
            return np.array([self.fragilidad.get(j, 1.0) for j in tabla["gsis_id"].to_list()])
        if modelo == "M2+M3x":
            return multiplicador_m3x(
                tabla,
                self.propension_m3x,
                self.covariables,
                self.m3x_coeficientes,
                self.m3x_previas,
            )
        return None


def multiplicador_m3x(
    tabla: pl.DataFrame,
    propension: dict[str, float],
    covariables: pl.DataFrame,
    coeficientes: pl.DataFrame,
    previas: pl.DataFrame,
) -> Vector:
    """f = E[u_i] · μ_is / μ̄_g en cada fila, con el grupo de la fila; sin historial E[u_i] = 1."""
    filas = tabla.select("gsis_id", "temporada", pl.col("grupo_posicion").alias("grupo"))
    riesgo = m3x.riesgo_relativo(filas, covariables, coeficientes, previas)
    return np.array([propension.get(j, 1.0) for j in tabla["gsis_id"].to_list()]) * riesgo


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
    tabla: pl.DataFrame, modelo: str, insumos: Insumos, config: Config
) -> np.ndarray:
    """La matriz condicionada de cada fila: la de su grupo, con fragilidad si el modelo la usa."""
    matrices = insumos.matrices(modelo)
    P = np.stack([matrices[g] for g in tabla["grupo_posicion"].to_list()])
    f = insumos.fragilidad_por_fila(modelo, tabla)
    if f is not None:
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
        P = matrices_por_fila(tabla, modelo, insumos, config)
        predicciones[modelo] = prob_disponible(P, origen, config)
    return predicciones


def log_score(probabilidades: Vector, observado: Vector) -> Vector:
    """log P(lo observado) de cada predicción binaria."""
    p = np.clip(probabilidades, PISO_PROBABILIDAD, 1 - PISO_PROBABILIDAD)
    return observado * np.log(p) + (1 - observado) * np.log(1 - p)


def cadenas_completas(prueba: pl.DataFrame, config: Config) -> pl.DataFrame:
    """Cadenas que empiezan en la semana 1 y terminan por fin de temporada.

    Columnas: cadena, gsis_id, temporada, grupo_posicion, estado (inicial), horizonte,
    observadas (semanas en F o R después de la primera).
    """
    return (
        prueba.sort("cadena", "paso")
        .group_by("cadena", maintain_order=True)
        .agg(
            pl.col("gsis_id").first(),
            pl.col("temporada").first(),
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
        P = matrices_por_fila(cadenas, modelo, insumos, config)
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
    quedan menos de diez grupos. Las medias usan la suma exacta de math.fsum, que no
    depende del orden: el group_by de Polars suma en paralelo y cambiaba el último
    bit entre corridas.
    """
    y = tabla["y"].to_numpy()
    piezas = []
    for modelo in ("M0", "M2+M3"):
        predicho = predicciones[modelo]
        decil = (
            pl.Series(predicho)
            .qcut(10, labels=[str(d) for d in range(1, 11)], allow_duplicates=True)
            .cast(pl.String)
            .cast(pl.Int32)
            .to_numpy()
        )
        deciles = np.unique(decil)
        en = [decil == d for d in deciles]
        piezas.append(
            pl.DataFrame(
                {
                    "modelo": modelo,
                    "decil": deciles.astype(np.int32),
                    "predicho": [math.fsum(predicho[g]) / g.sum() for g in en],
                    "observado": [math.fsum(y[g]) / g.sum() for g in en],
                    "transiciones": np.array([g.sum() for g in en], dtype=np.uint32),
                }
            )
        )
    return pl.concat(piezas).sort("modelo", "decil")


def insumos_modelo(config: Config) -> Insumos:
    p0, p0_grupo = historial_m0(ajuste.entrenamiento(config), config)
    procesados = config.rutas.procesados
    fragilidad = pl.read_parquet(procesados / "m3_fragilidad.parquet")
    propension = pl.read_parquet(procesados / "m3x_fragilidad.parquet")
    return Insumos(
        m1=ajuste.cargar_m1(config),
        m2=ajuste.cargar_m2(config, "media"),
        fragilidad=dict(fragilidad.select("gsis_id", "fragilidad").iter_rows()),
        p0=p0,
        p0_grupo=p0_grupo,
        propension_m3x=dict(propension.select("gsis_id", "fragilidad").iter_rows()),
        covariables=pl.read_parquet(procesados / "covariables.parquet"),
        m3x_coeficientes=pl.read_parquet(procesados / "m3x_coeficientes.parquet"),
        m3x_previas=pl.read_parquet(procesados / "m3x_previas.parquet"),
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
    rng_m3x: np.random.Generator,
    config: Config,
) -> pl.DataFrame:
    """Mejora de M2+M3 sobre M0 (H5) y sobre M2 (lo que aporta M3), y de M2+M3x sobre
    M2+M3 (lo que aportan edad y rol), con IC bootstrap. Cada generador sortea en orden."""
    y, observadas = tabla["y"].to_numpy(), cadenas["observadas"].to_numpy()
    comparaciones = [("M2+M3", "M0", rng), ("M2+M3", "M2", rng), ("M2+M3x", "M2+M3", rng_m3x)]
    filas = []
    for modelo, base, generador in comparaciones:
        mejora_log = log_score(predicciones[modelo], y) - log_score(predicciones[base], y)
        mejora_mae = np.abs(temporada[base] - observadas) - np.abs(temporada[modelo] - observadas)
        filas += [
            (
                f"log score semanal, {modelo} − {base}",
                *diferencia_bootstrap(tabla["gsis_id"].to_numpy(), mejora_log, generador, config),
            ),
            (
                f"MAE de temporada, {base} − {modelo}",
                *diferencia_bootstrap(cadenas["gsis_id"].to_numpy(), mejora_mae, generador, config),
            ),
        ]
    return pl.DataFrame(filas, schema=["metrica", "diferencia", "inf90", "sup90"], orient="row")


def ejecutar(config: Config) -> None:
    procesados = config.rutas.procesados
    rng = np.random.default_rng(config.semilla)
    rng_m3x = np.random.default_rng(config.semilla_m3x)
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
    h5 = mejoras_h5(tabla, predicciones, cadenas, temporada, rng, rng_m3x, config)
    h5.write_parquet(procesados / "validacion_h5.parquet")
    calibracion(tabla, predicciones).write_parquet(procesados / "calibracion.parquet")

    with pl.Config(tbl_width_chars=160, tbl_hide_dataframe_shape=True, fmt_str_lengths=40):
        log.info("validación en %s:\n%s", config.muestra.prueba, resultados)
        log.info("H5, mejora del primer modelo de cada fila (positivo = mejor):\n%s", h5)
