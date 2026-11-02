"""EDA de E7.1: evidencia para las covariables de la v2 (docs/covariables.md).

Cruza covariables.parquet con las lesiones por jugador-temporada de
entrenamiento (salidas de S hacia L, F o R, como M3) e imprime la tasa cruda
por edad, por rol previo y por novato, y una prueba de si la edad necesita un
término cuadrático. La prueba usa una regresión de Poisson sin fragilidad, con
constante por grupo: basta para decidir la forma, no para reportar efectos.

    uv run --project codigo python codigo/scripts/eda_covariables.py
"""

from __future__ import annotations

import numpy as np
import polars as pl
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import chi2

from estocastico.config import CONFIG
from estocastico.lesiones.m3x import EDAD_CENTRO


def lesiones_por_temporada() -> pl.DataFrame:
    estados = pl.read_parquet(CONFIG.rutas.procesados / "estados.parquet").filter(
        pl.col("temporada").is_in(list(CONFIG.muestra.entrenamiento))
    )
    return (
        estados.sort("cadena", "paso")
        .with_columns(pl.col("estado").shift(-1).over("cadena").alias("destino"))
        .filter(pl.col("estado") == "S", pl.col("destino").is_not_null())
        .group_by("gsis_id", "temporada")
        .agg(
            pl.col("destino").is_in(CONFIG.estados.lesion).sum().alias("lesiones"),
            pl.len().alias("exposicion"),
        )
    )


def tasa_por(tabla: pl.DataFrame, columna: str) -> pl.DataFrame:
    return (
        tabla.group_by(columna)
        .agg(
            (pl.col("lesiones").sum() / pl.col("exposicion").sum()).round(4).alias("tasa"),
            pl.col("exposicion").sum().alias("semanas_sano"),
            pl.len().alias("jugador_temporadas"),
        )
        .sort(columna)
    )


def poisson_log_verosimilitud(tabla: pl.DataFrame, columnas: list[str]) -> float:
    """Máximo de la log-verosimilitud de Poisson con constante por grupo y `columnas`."""
    grupos = tabla.select("grupo").to_dummies().to_numpy().astype(float)
    X = np.hstack([grupos, tabla.select(columnas).to_numpy().astype(float)])
    n = tabla["lesiones"].to_numpy().astype(float)
    log_e = np.log(tabla["exposicion"].to_numpy().astype(float))

    def negativa(beta: np.ndarray) -> float:
        eta = log_e + X @ beta
        return float(-(n * eta - np.exp(eta) - gammaln(n + 1)).sum())

    def gradiente(beta: np.ndarray) -> np.ndarray:
        return -X.T @ (n - np.exp(log_e + X @ beta))

    inicio = np.zeros(X.shape[1])
    inicio[: grupos.shape[1]] = np.log(n.sum() / np.exp(log_e).sum())
    resultado = minimize(negativa, inicio, jac=gradiente, method="BFGS")
    return -resultado.fun


def main() -> None:
    covariables = pl.read_parquet(CONFIG.rutas.procesados / "covariables.parquet")
    tabla = lesiones_por_temporada().join(covariables, on=["gsis_id", "temporada"])
    print(f"jugador-temporadas de entrenamiento con lesiones y covariables: {tabla.height:,}")
    print(covariables.select(pl.col("edad_imputada", "rol_imputado", "novato").sum()))

    con_bandas = tabla.with_columns(
        pl.col("edad").floor().clip(21, 35).cast(pl.Int32).alias("edad_entera"),
        pl.when(pl.col("novato"))
        .then(pl.lit("novato"))
        .when(pl.col("rol_previo") == 0)
        .then(pl.lit("0 (no jugó)"))
        .otherwise((pl.col("rol_previo") * 5).ceil().clip(1, 5).cast(pl.Int32).cast(pl.String))
        .alias("rol_quinto"),
    )
    print("\nTasa por edad (21 = 21 o menos, 35 = 35 o más):")
    print(tasa_por(con_bandas, "edad_entera"))
    print("\nTasa por rol previo (quintos de la fracción de snaps):")
    print(tasa_por(con_bandas, "rol_quinto"))

    base = tabla.with_columns(
        (pl.col("edad") - EDAD_CENTRO).alias("edad_c"),
        ((pl.col("edad") - EDAD_CENTRO) ** 2).alias("edad_c2"),
        pl.col("novato").cast(pl.Float64),
    )
    lineal = poisson_log_verosimilitud(base, ["edad_c", "rol_previo", "novato"])
    cuadratica = poisson_log_verosimilitud(base, ["edad_c", "edad_c2", "rol_previo", "novato"])
    g2 = 2 * (cuadratica - lineal)
    print(f"\nEdad cuadrática contra lineal: G² = {g2:.1f}, 1 gl, valor p = {chi2.sf(g2, 1):.2g}")


if __name__ == "__main__":
    with pl.Config(tbl_rows=30):
        main()
