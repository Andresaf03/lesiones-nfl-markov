"""Pruebas de lesiones.hipotesis: el efecto de H3 sobre las semanas de racha."""

import numpy as np
import polars as pl

from estocastico.lesiones import hipotesis


def test_riesgo_constante_no_cambia_las_semanas() -> None:
    riesgo = pl.DataFrame(
        {
            "estado": ["R"] * 3,
            "t": [1, 2, 3],
            "riesgo": [0.2, 0.2, 0.2],
            "riesgo_geometrico": [0.2, 0.2, 0.2],
        }
    )
    tabla = hipotesis.impacto_semi_markov(riesgo)
    np.testing.assert_allclose(tabla["diferencia"].to_numpy(), 0.0, atol=1e-12)
