"""Pruebas de lesiones.tablas: formato de números para LaTeX y lectura de la tabla de H4."""

import polars as pl
import pytest

from estocastico.lesiones import tablas


def test_escapa_caracteres_especiales_de_latex() -> None:
    assert tablas.escapar("A&B 50% x_1 #2 $3") == r"A\&B 50\% x\_1 \#2 \$3"


@pytest.mark.parametrize(
    ("p", "texto"), [(0.0004, "$<0.001$"), (0.001, "0.001"), (0.1876, "0.188")]
)
def test_valor_p_con_frontera(p: float, texto: str) -> None:
    assert tablas.valor_p(p) == texto


@pytest.mark.parametrize(("p", "texto"), [(0.0, "0"), (0.0002, r"$<0.1$\%"), (0.931, r"93.1\%")])
def test_probabilidad_como_en_la_figura(p: float, texto: str) -> None:
    assert tablas.probabilidad(p) == texto


def test_tabular_con_booktabs() -> None:
    texto = tablas.tabular(["a", "b"], [["1", "2"]], "lr")
    assert texto.splitlines() == [
        r"\begin{tabular}{lr}",
        r"\toprule",
        r"a & b \\",
        r"\midrule",
        r"1 & 2 \\",
        r"\bottomrule",
        r"\end{tabular}",
    ]


def _h4(detalles: list[str]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "hipotesis": ["H4"] * len(detalles),
            "detalle": detalles,
            "estadistico": [10.0] * len(detalles),
            "valor_p": [0.0001] * len(detalles),
            "efecto": [1.5, 0.4][: len(detalles)],
        }
    )


def test_propension_lee_el_grupo_del_detalle() -> None:
    texto = tablas.tabla_propension(
        _h4(["dispersión QB (183 jugadores)", "Poisson vs BN QB (183 jugadores)"])
    )
    assert r"QB & 183 & 1.50 & $<0.001$ & 10.0 & $<0.001$ & 0.40 \\" in texto


def test_propension_falla_con_detalle_inesperado() -> None:
    with pytest.raises(ValueError, match="inesperado"):
        tablas.tabla_propension(_h4(["dispersión de QB"]))
