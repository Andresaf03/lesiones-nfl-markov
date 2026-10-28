"""Etapa `hipotesis`: H1 a H4 (H5 vive en `validacion`).

    H1  Markov de orden 1 contra orden 2       nucleo.markov.razon_verosimilitud_orden
    H2  homogeneidad: semanas 1-9 contra 10+   nucleo.markov.prueba_homogeneidad
    H3  permanencias geométricas en S y en F   nucleo.poisson.prueba_geometrica
    H4  sobredispersión de lesiones            nucleo.poisson.prueba_dispersion y
        por jugador                            prueba_poisson_vs_binomial_negativa

Salida: datos/procesados/hipotesis.parquet con columnas
    hipotesis, grupo_posicion, estadistico, gl, valor_p, decision
"""

from __future__ import annotations

from estocastico.config import Config


def ejecutar(config: Config) -> None:
    raise NotImplementedError("F2-F3: pruebas H1 a H4")
