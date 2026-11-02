"""Etapa `figuras`: figuras PDF y tablas .tex que consumen documento/ y presentacion/.

Figuras en resultados/figuras/ (y en PNG en resultados/figuras/png/ para el README):
    matriz_liga.pdf         P̂ de la liga (M1), mapa de calor anotado
    riesgo_semanal.pdf      P(lesión en una semana sano) por posición con IC90 (M2)
    riesgo_permanencia.pdf  riesgo de salir por duración contra el constante (H3)
    credibilidad.pdf        tasa cruda y fragilidad posterior contra exposición (M3)
    prima_posicion.pdf      prima pura como % del salario por posición (E3.2)
    primas_ejemplo.pdf      prima de los jugadores de ejemplo, IC90 y recargo
    calibracion.pdf         predicho contra observado por decil, M0 y M2+M3 (H5)
    covariables.pdf         v2: multiplicador del riesgo semanal de M3x por edad y por
                            rol previo, con IC90
Las tablas y cifras salen de `lesiones.tablas`.

Estilo (guía de visualización, modo claro para impresión): azul para la serie
principal y naranja para la de comparación (par validado: ΔE daltonismo 24.7),
rampa azul de un solo tono para magnitudes, rejilla y ejes discretos y texto en
tinta neutra. El diagrama de estados no sale de aquí: es TikZ en documento/tikz/.
"""

from __future__ import annotations

import logging

import matplotlib.pyplot as plt
import numpy as np
import polars as pl
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from estocastico.config import Config
from estocastico.lesiones import actuarial, ajuste, cifras, m3x, tablas
from estocastico.lesiones.tablas import leer

log = logging.getLogger(__name__)

AZUL, NARANJA = "#2a78d6", "#eb6834"
TINTA, TINTA_2, TENUE = "#0b0b0b", "#52514e", "#898781"
REJILLA, EJE = "#e1e0d9", "#c3c2b7"
RAMPA_AZUL = (
    "#f4f8fd",
    "#cde2fb",
    "#9ec5f4",
    "#6da7ec",
    "#3987e5",
    "#256abf",
    "#184f95",
    "#0d366b",
)
ANCHO = 6.0
DPI_PNG = 200
EDADES = (22, 36)  # figura de M3x: donde está casi toda la muestra
NOMBRES = {
    "S": "S disponible",
    "L": "L limitado",
    "F": "F fuera",
    "R": "R reserva",
    "X": "X salida",
}


def estilo() -> None:
    plt.switch_backend("Agg")  # solo archivos, sin ventana
    logging.getLogger("fontTools").setLevel(logging.WARNING)  # subsetting de fuentes del PDF
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.size": 9,
            "axes.edgecolor": EJE,
            "axes.labelcolor": TINTA_2,
            "axes.titlecolor": TINTA,
            "axes.titlesize": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": REJILLA,
            "grid.linewidth": 0.6,
            "xtick.color": TENUE,
            "ytick.color": TENUE,
            "xtick.labelcolor": TINTA_2,
            "ytick.labelcolor": TINTA_2,
            "legend.frameon": False,
            "lines.linewidth": 1.5,
            "pdf.fonttype": 42,
            "savefig.bbox": "tight",
            "figure.facecolor": "white",
        }
    )


def guardar(fig: Figure, nombre: str, config: Config) -> None:
    """PDF para el documento y las láminas; PNG en una subcarpeta para el README."""
    # Sin fecha de creación: dos corridas iguales dan PDF idénticos y git no ve cambios falsos.
    fig.savefig(config.rutas.figuras / f"{nombre}.pdf", metadata={"CreationDate": None})
    fig.savefig(config.rutas.figuras_png / f"{nombre}.png", dpi=DPI_PNG)
    plt.close(fig)
    log.info("figura %s", nombre)


def porcentaje(ax: plt.Axes, eje: str = "x") -> None:
    formato = PercentFormatter(xmax=1, decimals=0)
    (ax.xaxis if eje == "x" else ax.yaxis).set_major_formatter(formato)


def puntos_con_intervalo(
    ax: plt.Axes, etiquetas: list[str], media: np.ndarray, inf: np.ndarray, sup: np.ndarray
) -> None:
    """Puntos horizontales con su intervalo, ordenados de menor a mayor hacia arriba."""
    y = np.arange(len(etiquetas))
    ax.hlines(y, inf, sup, color=AZUL, linewidth=2.0, alpha=0.45)
    ax.plot(media, y, "o", color=AZUL, markersize=5.5, markeredgecolor="white", markeredgewidth=1)
    ax.set_yticks(y, etiquetas)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)


def figura_matriz_liga(P: np.ndarray, config: Config) -> None:
    estados = config.estados.todos
    mapa = LinearSegmentedColormap.from_list("azul", RAMPA_AZUL)
    fig, ax = plt.subplots(figsize=(4.4, 3.4))
    ax.imshow(P, cmap=mapa, vmin=0, vmax=1)
    for i in range(len(estados)):
        for j in range(len(estados)):
            valor = P[i, j]
            texto = "0" if valor == 0 else f"{100 * valor:.1f}%" if valor >= 0.001 else "<0.1%"
            color = "white" if valor > 0.55 else TINTA
            ax.text(j, i, texto, ha="center", va="center", fontsize=8, color=color)
    etiquetas = [NOMBRES[e] for e in estados]
    ax.set_xticks(range(len(estados)), etiquetas, rotation=30, ha="right")
    ax.set_yticks(range(len(estados)), etiquetas)
    ax.set_xlabel("estado la semana siguiente")
    ax.set_ylabel("estado esta semana")
    ax.grid(False)
    ax.tick_params(length=0)
    for lado in ax.spines.values():
        lado.set_visible(False)
    guardar(fig, "matriz_liga", config)


def figura_riesgo_semanal(riesgo: pl.DataFrame, config: Config) -> None:
    datos = riesgo.sort("media")
    fig, ax = plt.subplots(figsize=(ANCHO, 2.8))
    puntos_con_intervalo(
        ax,
        datos["grupo"].to_list(),
        datos["media"].to_numpy(),
        datos["inf90"].to_numpy(),
        datos["sup90"].to_numpy(),
    )
    porcentaje(ax)
    ax.set_xlim(0, None)
    ax.set_xlabel("probabilidad de lesionarse en una semana estando sano (media e IC90)")
    guardar(fig, "riesgo_semanal", config)


def figura_riesgo_permanencia(riesgo: pl.DataFrame, config: Config) -> None:
    estados = config.estados.transitorios
    fig, ejes = plt.subplots(1, len(estados), figsize=(ANCHO, 2.6), sharex=True)
    for ax, estado in zip(ejes, estados, strict=True):
        tabla = riesgo.filter(pl.col("estado") == estado).sort("t")
        t = tabla["t"].to_numpy()
        ax.plot(t, tabla["riesgo"].to_numpy(), "-o", color=AZUL, markersize=4, label="por duración")
        ax.axhline(
            tabla["riesgo_geometrico"][0],
            color=NARANJA,
            linestyle="--",
            linewidth=1.3,
            label="constante, como en Markov",
        )
        ax.set_title(NOMBRES[estado])
        marcas = [1, 3, 5, int(t.max())]
        ax.set_xticks(marcas, [*map(str, marcas[:-1]), f"{marcas[-1]}+"])
        ax.set_ylim(0, None)
        porcentaje(ax, "y")
    ejes[0].set_ylabel("riesgo de salir del estado")
    fig.supxlabel("semanas en el estado", fontsize=9, color=TINTA_2)
    manijas, etiquetas = ejes[0].get_legend_handles_labels()
    fig.legend(
        manijas, etiquetas, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=2, fontsize=8
    )
    fig.tight_layout()
    guardar(fig, "riesgo_permanencia", config)


def figura_credibilidad(fragilidad: pl.DataFrame, previas: pl.DataFrame, config: Config) -> None:
    datos = fragilidad.join(previas.select("grupo", "tasa_media"), on="grupo").with_columns(
        (pl.col("tasa_cruda") / pl.col("tasa_media")).alias("relativa_cruda")
    )
    tope = 4.0
    exposicion = datos["exposicion"].to_numpy()
    fig, ax = plt.subplots(figsize=(ANCHO, 3.0))
    ax.scatter(
        exposicion,
        np.minimum(datos["relativa_cruda"].to_numpy(), tope),
        s=5,
        color=NARANJA,
        alpha=0.3,
        linewidths=0,
        label="tasa cruda / tasa de su posición",
    )
    ax.scatter(
        exposicion,
        np.minimum(datos["fragilidad"].to_numpy(), tope),
        s=5,
        color=AZUL,
        alpha=0.5,
        linewidths=0,
        label="fragilidad posterior (M3)",
    )
    ax.axhline(1.0, color=TINTA_2, linewidth=0.8)
    ax.set_ylim(0, tope + 0.1)
    ax.set_xlim(0, None)
    ax.set_xlabel("semanas sano observadas (exposición)")
    ax.set_ylabel(f"tasa relativa a su posición (tope {tope:.0f})")
    ax.legend(loc="upper right", markerscale=3)
    guardar(fig, "credibilidad", config)


def figura_prima_posicion(semanas: pl.DataFrame, config: Config) -> None:
    datos = semanas.filter(
        pl.col("estado_inicial") == "S", pl.col("horizonte") == actuarial.TEMPORADA
    ).sort("tasa_prima")
    h = datos["horizonte"].to_numpy()
    fig, ax = plt.subplots(figsize=(ANCHO, 2.8))
    puntos_con_intervalo(
        ax,
        datos["grupo"].to_list(),
        datos["tasa_prima"].to_numpy(),
        datos["cubiertas_inf90"].to_numpy() / h,
        datos["cubiertas_sup90"].to_numpy() / h,
    )
    porcentaje(ax)
    ax.set_xlim(0, None)
    ax.set_xlabel("prima pura de una temporada como % del salario (jugador típico, comprado sano)")
    guardar(fig, "prima_posicion", config)


def figura_primas_ejemplo(primas: pl.DataFrame, config: Config) -> None:
    datos = primas.sort("tasa_prima")
    salario = datos["salario"].to_numpy()
    pago = salario / actuarial.TEMPORADA
    etiquetas = [
        f"{n} ({g}, {s:.1f} M)"
        for n, g, s in datos.select("nombre", "grupo", "salario").iter_rows()
    ]
    fig, ax = plt.subplots(figsize=(ANCHO, 2.2))
    puntos_con_intervalo(
        ax,
        etiquetas,
        datos["tasa_prima"].to_numpy(),
        datos["cubiertas_inf90"].to_numpy() * pago / salario,
        datos["cubiertas_sup90"].to_numpy() * pago / salario,
    )
    y = np.arange(datos.height)
    ax.plot(
        datos["prima_recargada"].to_numpy() / salario,
        y,
        "D",
        color=NARANJA,
        markersize=5,
        label="prima con recargo (p90)",
    )
    ax.plot([], [], "o", color=AZUL, markersize=5.5, label="prima pura (media) e IC90")
    porcentaje(ax)
    ax.set_xlim(0, None)
    ax.set_xlabel("prima de una temporada como % del salario")
    ax.legend(loc="lower right", fontsize=7.5)
    guardar(fig, "primas_ejemplo", config)


def figura_calibracion(calibracion: pl.DataFrame, config: Config) -> None:
    fig, ax = plt.subplots(figsize=(3.6, 3.4))
    ax.plot([0, 1], [0, 1], color=EJE, linewidth=1, linestyle="--", label="calibración perfecta")
    for modelo, color, nombre in (
        ("M0", NARANJA, "M0 % de juegos jugados"),
        ("M2+M3", AZUL, "M2+M3"),
    ):
        datos = calibracion.filter(pl.col("modelo") == modelo).sort("predicho")
        ax.plot(
            datos["predicho"].to_numpy(),
            datos["observado"].to_numpy(),
            "-o",
            color=color,
            markersize=4,
            label=nombre,
        )
    porcentaje(ax)
    porcentaje(ax, "y")
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("P(disponible) predicha, por decil")
    ax.set_ylabel("frecuencia observada")
    ax.legend(loc="upper left", fontsize=7.5)
    guardar(fig, "calibracion", config)


def figura_covariables(coeficientes: pl.DataFrame, config: Config) -> None:
    """e^{β·Δ} contra la referencia de M3x (EDAD_CENTRO, sin rol previo), con su IC90 de Wald."""
    fig, (ax_edad, ax_rol) = plt.subplots(1, 2, figsize=(ANCHO, 2.4), sharey=True)
    paneles = (
        (
            ax_edad,
            "edad",
            np.linspace(*EDADES, 100),
            m3x.EDAD_CENTRO,
            f"Edad, relativo a {m3x.EDAD_CENTRO} años",
            "edad al 1 de septiembre",
        ),
        (
            ax_rol,
            "rol_previo",
            np.linspace(0, 1, 100),
            0.0,
            "Rol previo, relativo a no haber jugado",
            "fracción de snaps, temporada anterior",
        ),
    )
    for ax, parametro, x, referencia, titulo, etiqueta in paneles:
        efecto, inferior, superior = cifras.efecto(coeficientes, parametro)
        delta = x - referencia
        ax.fill_between(x, inferior**delta, superior**delta, color=AZUL, alpha=0.18, linewidth=0)
        ax.plot(x, efecto**delta, color=AZUL)
        ax.axhline(1, color=EJE, linewidth=1, linestyle="--")
        ax.annotate(
            f"×{efecto ** delta[-1]:.2f}",
            (x[-1], efecto ** delta[-1]),
            xytext=(-4, 6),
            textcoords="offset points",
            ha="right",
            color=TINTA_2,
            fontsize=8,
        )
        ax.set_title(titulo, loc="left")
        ax.set_xlabel(etiqueta)
    porcentaje(ax_rol)
    ax_edad.set_ylabel("riesgo semanal relativo")
    guardar(fig, "covariables", config)


def ejecutar(config: Config) -> None:
    estilo()
    riesgo_semanal = tablas.riesgo_semanal_por_grupo(ajuste.cargar_alphas(config), config)
    figura_matriz_liga(ajuste.cargar_m1(config), config)
    figura_riesgo_semanal(riesgo_semanal, config)
    figura_riesgo_permanencia(leer("riesgo_permanencia", config), config)
    figura_credibilidad(leer("m3_fragilidad", config), leer("m3_previas", config), config)
    figura_prima_posicion(leer("semanas_esperadas", config), config)
    figura_primas_ejemplo(leer("primas", config), config)
    figura_calibracion(leer("calibracion", config), config)
    figura_covariables(leer("m3x_coeficientes", config), config)
    tablas.ejecutar(config, riesgo_semanal)
    cifras.ejecutar(config, riesgo_semanal)
