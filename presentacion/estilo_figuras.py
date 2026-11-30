"""Estilo de las figuras del deck: misma fuente, fondo y azul que las láminas.

Las figuras no llevan título (va en la lámina) y se dibujan al tamaño final, porque el deck las
inserta a su tamaño natural. Como módulo: `aplicar_estilo()`, `guardar()` y las tres figuras tipo.
Como script dibuja con datos inventados las figuras que usa `ejemplo.js`:

    uv run --with matplotlib --with numpy python estilo_figuras.py
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

log = logging.getLogger(__name__)

FONDO = "#FAFAFA"
AZUL = "#0B5FFF"
AZUL_BANDA = "#D6E3FF"
MARINO = "#0A2A66"
SECUENCIA = (MARINO, AZUL, "#6F9BFF", "#A9C4FF", "#ECEEF2")  # mapas: de oscuro a claro
TINTA = "#000000"
TINTA_2 = "#404040"
REJILLA = "#E3E3E3"
DPI = 200  # el de tema.js: el tamaño natural de una figura es px / DPI pulgadas
CARPETA = Path(__file__).parent / "figuras"


def aplicar_estilo() -> None:
    """Fuente y tinta comunes; Source Sans 3 si está en ~/Library/Fonts."""
    for ttf in (Path.home() / "Library" / "Fonts").glob("SourceSans3-*.ttf"):
        font_manager.fontManager.addfont(str(ttf))
    familia = "Source Sans 3"
    try:
        font_manager.findfont(familia, fallback_to_default=False)
    except ValueError:
        log.warning("Source Sans 3 no está instalada: las figuras usan la fuente por omisión")
        familia = "sans-serif"
    plt.rcParams.update(
        {
            "font.family": familia,
            "font.size": 13,
            "text.color": TINTA,
            "axes.labelcolor": TINTA,
            "axes.edgecolor": REJILLA,
            "xtick.color": TINTA_2,
            "ytick.color": TINTA_2,
            "axes.facecolor": FONDO,
            "figure.facecolor": FONDO,
            "savefig.facecolor": FONDO,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )


def guardar(fig: plt.Figure, nombre: str, carpeta: Path = CARPETA) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{nombre}.png"
    fig.savefig(destino, dpi=DPI, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    log.info("figura %s", destino)
    return destino


def evento(
    e: Sequence[float],
    valor: Sequence[float],
    bajo: Sequence[float],
    alto: Sequence[float],
    etiqueta_x: str,
    etiqueta_y: str,
    banda: float | None = None,
    etiqueta_banda: str = "",
) -> plt.Figure:
    """Estudio de evento: puntos azules e intervalo sombreado, sin unirlo a través del evento."""
    e_, valor_, bajo_, alto_ = (np.asarray(v, dtype=float) for v in (e, valor, bajo, alto))
    fig, ax = plt.subplots(figsize=(5.9, 3.6))
    if banda is not None:
        ax.axhspan(-banda, banda, color=AZUL_BANDA, alpha=0.6, linewidth=0, zorder=0)
        ax.text(e_.min(), banda, etiqueta_banda, va="bottom", fontsize=11, color=TINTA_2)
    ax.axhline(0, color=TINTA_2, linewidth=0.8, linestyle="--", zorder=1)
    ax.axvline(-0.5, color=TINTA_2, linewidth=0.8, linestyle=":", zorder=1)
    for tramo in (e_ < 0, e_ >= 0):
        ax.fill_between(
            e_[tramo], bajo_[tramo], alto_[tramo], color=AZUL, alpha=0.16, linewidth=0, zorder=2
        )
    ax.plot(e_, valor_, "o", color=AZUL, markersize=5, zorder=3)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_xlabel(etiqueta_x)
    ax.set_ylabel(etiqueta_y)
    ax.grid(axis="y", color=REJILLA, linewidth=0.6)
    ax.set_axisbelow(True)
    return fig


def forest(
    nombres: Sequence[str],
    valor: Sequence[float],
    bajo: Sequence[float],
    alto: Sequence[float],
    etiqueta_x: str,
    banda: float | None = None,
    etiqueta_banda: str = "",
) -> plt.Figure:
    """Resumen de efectos: el primer nombre queda arriba; franja opcional de ±banda."""
    y = np.arange(len(nombres))[::-1]
    fig, ax = plt.subplots(figsize=(6.0, 3.6))
    if banda is not None:
        ax.axvspan(-banda, banda, color=AZUL_BANDA, alpha=0.6, linewidth=0, zorder=0)
        ax.text(
            banda,
            1.0,
            etiqueta_banda,
            transform=ax.get_xaxis_transform(),
            ha="right",
            va="bottom",
            fontsize=11,
            color=TINTA_2,
        )
    ax.axvline(0, color=TINTA_2, linewidth=0.8, linestyle="--", zorder=1)
    ax.hlines(y, bajo, alto, color=TINTA, linewidth=1.6, zorder=2)
    ax.plot(
        valor,
        y,
        "o",
        color=AZUL,
        markersize=8,
        markeredgecolor=FONDO,
        markeredgewidth=1.2,
        zorder=3,
    )
    ax.set_yticks(y, nombres, fontsize=13, color=TINTA)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel(etiqueta_x)
    ax.grid(axis="x", color=REJILLA, linewidth=0.6)
    ax.set_axisbelow(True)
    return fig


def ecuacion(lineas: Sequence[str], ancho: float = 7.6, alto_linea: float = 0.77) -> plt.Figure:
    """Ecuaciones como imagen (Slides no importa las de PowerPoint), en mathtext Computer Modern."""
    fig = plt.figure(figsize=(ancho, alto_linea * len(lineas)))
    for i, linea in enumerate(lineas):
        fig.text(
            0.0,
            1 - (i + 0.5) / len(lineas),
            linea,
            fontsize=19,
            color=TINTA,
            va="center",
            math_fontfamily="cm",
        )
    return fig


def _demo() -> None:
    """Datos inventados, solo para mostrar el estilo en `ejemplo.js`."""
    rng = np.random.default_rng(7)
    e = np.arange(-8, 9)
    valor = np.where(e < 0, rng.normal(0, 0.012, e.size), 0.2 + rng.normal(0, 0.015, e.size))
    medio = 0.03 + 0.003 * np.abs(e)
    guardar(
        evento(
            e,
            valor,
            valor - medio,
            valor + medio,
            "Trimestres desde el evento",
            "Resultado por 10 mil adultos",
            banda=0.05,
            etiqueta_banda="±5% de la media previa",
        ),
        "ejemplo_evento",
    )
    guardar(
        forest(
            ["Resultado principal", "Primer sector", "Segundo sector", "Serie corta"],
            [0.7, -0.2, 1.5, -0.1],
            [-0.9, -2.8, -1.3, -1.8],
            [2.4, 2.4, 4.3, 1.5],
            "Efecto (% de la media previa), IC al 90%",
            banda=5,
            etiqueta_banda="±5%",
        ),
        "ejemplo_forest",
    )
    guardar(
        ecuacion(
            [
                r"$ATT(g,t)=\mathbb{E}\,[\,Y_{it}(g)-Y_{it}(0)\mid G_i=g\,]$",
                r"$\theta=\sum_{g}\,\Pr(G=g)\,\frac{1}{\mathcal{T}-g+1}\sum_{t\geq g}ATT(g,t)$",
            ]
        ),
        "ejemplo_ecuacion",
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    aplicar_estilo()
    _demo()
