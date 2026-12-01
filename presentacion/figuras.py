"""Figuras y tablas de respaldo de las láminas (presentacion.js), con /estilo-presentacion.

Lee las salidas de `make codigo` (datos/procesados/ y resultados/tablas/) y dibuja cada figura
sin título y a su tamaño final, porque el deck la inserta a su tamaño natural. Las filas de las
tablas de respaldo salen de los .tex de resultados/tablas/, ya formateadas por
`lesiones.tablas`, y van a figuras/tablas.json para que el deck las arme con formas nativas.

    uv run --project ../codigo python figuras.py
"""

from __future__ import annotations

import json
import logging

import estilo_figuras as ef
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
from estocastico.config import CONFIG
from estocastico.lesiones import actuarial, ajuste, cifras, m3x, tablas
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import PercentFormatter

log = logging.getLogger(__name__)

GRIS = "#8C8C8C"  # la serie de comparación: tasa cruda, riesgo constante, M0
NOMBRES = {
    "S": "S disponible",
    "L": "L limitado",
    "F": "F fuera",
    "R": "R reserva",
    "X": "X salida",
}
TOPE_CREDIBILIDAD = 4.0
EDADES = (22, 36)


def leer(nombre: str) -> pl.DataFrame:
    return tablas.leer(nombre, CONFIG)


def porcentaje(eje) -> None:
    eje.set_major_formatter(PercentFormatter(xmax=1, decimals=0))


def rejilla(ax, eje: str) -> None:
    ax.grid(axis=eje, color=ef.REJILLA, linewidth=0.6)
    ax.set_axisbelow(True)


def puntos_con_intervalo(ax, etiquetas: list[str], media, inf, sup) -> None:
    """Puntos horizontales con su IC, de menor (abajo) a mayor (arriba)."""
    y = np.arange(len(etiquetas))
    ax.hlines(y, inf, sup, color=ef.TINTA, linewidth=1.6)
    ax.plot(media, y, "o", color=ef.AZUL, markersize=8, markeredgecolor=ef.FONDO)
    ax.set_yticks(y, etiquetas)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    porcentaje(ax.xaxis)
    ax.set_xlim(0, None)
    rejilla(ax, "x")


def matriz_liga() -> None:
    P = ajuste.cargar_m1(CONFIG)
    estados = CONFIG.estados.todos
    mapa = LinearSegmentedColormap.from_list("azul", ["#EEF3FF", "#A9C4FF", ef.AZUL, ef.MARINO])
    fig, ax = plt.subplots(figsize=(4.9, 3.7))
    ax.imshow(P, cmap=mapa, vmin=0, vmax=1)
    for i in range(len(estados)):
        for j in range(len(estados)):
            p = P[i, j]
            texto = "0" if p == 0 else f"{100 * p:.1f}%" if p >= 0.001 else "<0.1%"
            color = ef.FONDO if p > 0.5 else ef.TINTA
            ax.text(j, i, texto, ha="center", va="center", fontsize=11, color=color)
    etiquetas = [NOMBRES[e] for e in estados]
    ax.set_xticks(range(len(estados)), etiquetas, rotation=30, ha="right")
    ax.set_yticks(range(len(estados)), etiquetas)
    ax.set_xlabel("la semana siguiente")
    ax.tick_params(length=0)
    for lado in ax.spines.values():
        lado.set_visible(False)
    ef.guardar(fig, "matriz_liga")


def riesgo_semanal() -> None:
    riesgo = tablas.riesgo_semanal_por_grupo(ajuste.cargar_alphas(CONFIG), CONFIG).sort("media")
    fig, ax = plt.subplots(figsize=(5.9, 3.6))
    puntos_con_intervalo(
        ax, riesgo["grupo"].to_list(), riesgo["media"], riesgo["inf90"], riesgo["sup90"]
    )
    ax.set_xlabel("P(lesión en una semana estando sano), IC90")
    ef.guardar(fig, "riesgo_semanal")


def credibilidad() -> None:
    datos = leer("m3_fragilidad").join(leer("m3_previas").select("grupo", "tasa_media"), on="grupo")
    exposicion = datos["exposicion"].to_numpy()
    cruda = (datos["tasa_cruda"] / datos["tasa_media"]).to_numpy()
    fig, ax = plt.subplots(figsize=(5.9, 3.6))
    for valores, color, alfa, etiqueta in (
        (cruda, GRIS, 0.3, "tasa cruda"),
        (datos["fragilidad"].to_numpy(), ef.AZUL, 0.5, "fragilidad posterior (M3)"),
    ):
        ax.scatter(
            exposicion,
            np.minimum(valores, TOPE_CREDIBILIDAD),
            s=6,
            color=color,
            alpha=alfa,
            linewidths=0,
            label=etiqueta,
        )
    ax.axhline(1, color=ef.TINTA_2, linewidth=0.8)
    ax.set_ylim(0, TOPE_CREDIBILIDAD + 0.1)
    ax.set_xlim(0, None)
    ax.set_xlabel("semanas sano observadas")
    ax.set_ylabel("relativa a su posición")
    ax.legend(loc="upper right", markerscale=3, frameon=False, fontsize=12)
    rejilla(ax, "y")
    ef.guardar(fig, "credibilidad")


def permanencia() -> None:
    riesgo = leer("riesgo_permanencia")
    estados = CONFIG.estados.transitorios
    fig, ejes = plt.subplots(2, 2, figsize=(6.1, 3.7), sharex=True)
    for ax, estado in zip(ejes.flat, estados, strict=True):
        tabla = riesgo.filter(pl.col("estado") == estado).sort("t")
        t = tabla["t"].to_numpy()
        ax.plot(t, tabla["riesgo"], "-o", color=ef.AZUL, markersize=4, label="por duración")
        ax.axhline(
            tabla["riesgo_geometrico"][0],
            color=GRIS,
            linestyle="--",
            linewidth=1.4,
            label="constante (Markov)",
        )
        ax.set_title(NOMBRES[estado], fontsize=13, loc="left")
        marcas = [1, 3, 5, int(t.max())]
        ax.set_xticks(marcas, [*map(str, marcas[:-1]), f"{marcas[-1]}+"])
        ax.set_ylim(0, None)
        porcentaje(ax.yaxis)
        rejilla(ax, "y")
    fig.supxlabel("semanas en el estado", fontsize=13)
    manijas, etiquetas = ejes.flat[0].get_legend_handles_labels()
    fig.legend(
        manijas,
        etiquetas,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.0),
        ncol=2,
        frameon=False,
        fontsize=12,
    )
    fig.tight_layout()
    ef.guardar(fig, "riesgo_permanencia")


def covariables() -> None:
    coeficientes = leer("m3x_coeficientes")
    fig, (ax_edad, ax_rol) = plt.subplots(1, 2, figsize=(5.9, 3.3), sharey=True)
    paneles = (
        (ax_edad, "edad", np.linspace(*EDADES, 100), m3x.EDAD_CENTRO, "edad (años)"),
        (
            ax_rol,
            "rol_previo",
            np.linspace(0, 1, 100),
            0.0,
            "% de snaps, temporada anterior",
        ),
    )
    for ax, parametro, x, referencia, etiqueta in paneles:
        efecto, inferior, superior = cifras.efecto(coeficientes, parametro)
        delta = x - referencia
        ax.fill_between(x, inferior**delta, superior**delta, color=ef.AZUL, alpha=0.16, linewidth=0)
        ax.plot(x, efecto**delta, color=ef.AZUL, linewidth=2)
        ax.axhline(1, color=ef.TINTA_2, linewidth=0.8, linestyle="--")
        ax.annotate(
            f"×{efecto ** delta[-1]:.2f}",
            (x[-1], efecto ** delta[-1]),
            xytext=(-4, 8),
            textcoords="offset points",
            ha="right",
            fontsize=12,
        )
        ax.set_xlabel(etiqueta)
        rejilla(ax, "y")
    porcentaje(ax_rol.xaxis)
    ax_edad.set_ylabel("riesgo semanal relativo")
    ef.guardar(fig, "covariables")


def primas_ejemplo() -> None:
    """Los ejemplos de la regla fija y los dos MVP de la lámina 2, de menor a mayor prima."""
    primas = pl.concat([leer("primas"), leer("primas_mvp")]).sort("tasa_prima")
    salario = primas["salario"].to_numpy()
    escala = 1 / actuarial.TEMPORADA  # semanas cubiertas → fracción del salario
    etiquetas = [f"{n} ({g})" for n, g in primas.select("nombre", "grupo").iter_rows()]
    fig, ax = plt.subplots(figsize=(5.9, 3.4))
    puntos_con_intervalo(
        ax,
        etiquetas,
        primas["tasa_prima"].to_numpy(),
        primas["cubiertas_inf90"].to_numpy() * escala,
        primas["cubiertas_sup90"].to_numpy() * escala,
    )
    y = np.arange(primas.height)
    ax.plot(
        primas["prima_recargada"].to_numpy() / salario,
        y,
        "D",
        color=ef.MARINO,
        markersize=7,
        label="con recargo (p90)",
    )
    ax.plot([], [], "o", color=ef.AZUL, markersize=8, label="prima pura e IC90")
    ax.set_xlabel("prima de una temporada, % del salario")
    ax.legend(loc="lower right", frameon=False, fontsize=12)
    ef.guardar(fig, "primas_ejemplo")


def prima_posicion() -> None:
    semanas = (
        leer("semanas_esperadas")
        .filter(pl.col("estado_inicial") == "S", pl.col("horizonte") == actuarial.TEMPORADA)
        .sort("tasa_prima")
    )
    h = semanas["horizonte"].to_numpy()
    fig, ax = plt.subplots(figsize=(5.9, 3.6))
    puntos_con_intervalo(
        ax,
        semanas["grupo"].to_list(),
        semanas["tasa_prima"].to_numpy(),
        semanas["cubiertas_inf90"].to_numpy() / h,
        semanas["cubiertas_sup90"].to_numpy() / h,
    )
    ax.set_xlabel("prima pura de una temporada, % del salario (jugador típico)")
    ef.guardar(fig, "prima_posicion")


def calibracion() -> None:
    datos = leer("calibracion")
    fig, ax = plt.subplots(figsize=(4.3, 3.6))
    ax.plot([0, 1], [0, 1], color=ef.TINTA_2, linewidth=0.8, linestyle="--")
    for modelo, color, nombre in (
        ("M0", GRIS, "M0, % de juegos jugados"),
        ("M2+M3", ef.AZUL, "M2+M3"),
    ):
        serie = datos.filter(pl.col("modelo") == modelo).sort("predicho")
        ax.plot(
            serie["predicho"],
            serie["observado"],
            "-o",
            color=color,
            markersize=5,
            label=nombre,
        )
    porcentaje(ax.xaxis)
    porcentaje(ax.yaxis)
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("P(disponible) predicha")
    ax.set_ylabel("observada")
    ax.legend(loc="upper left", frameon=False, fontsize=12)
    rejilla(ax, "both")
    ef.guardar(fig, "calibracion")


def ecuaciones() -> None:
    h = actuarial.TEMPORADA
    ef.guardar(
        ef.ecuacion(
            [
                r"M1   $\hat p_{ij} = n_{ij}\,/\,n_{i\cdot}$",
                r"M2   $\mathbf{p}_{g,i} \sim \mathrm{Dir}"
                r"(\kappa_i\,\hat{\mathbf{p}}_{\mathrm{liga},i} + \mathbf{n}_{g,i})$",
                r"M3   $\lambda_j \sim \mathrm{Gamma}(a_g + N_j,\ b_g + e_j)$",
                rf"Prima   $\frac{{\mathrm{{salario}}}}{{{h}}}\sum_{{k=1}}^{{{h}}}"
                r"\,P(X_k \in \{F, R\} \mid X_0 = S)$",
            ],
            ancho=6.0,
        ),
        "ecuaciones_modelo",
    )
    ef.guardar(
        ef.ecuacion(
            [
                r"Primer paso   $m_i = 1 + \sum_{j \neq d} p_{ij}\, m_j,\quad m_d = 0$",
                r"Matriz fundamental   $N = (I - Q)^{-1},\quad t = N\mathbf{1}$",
                r"Credibilidad   $E[\mathbf{p}\mid\mathbf{n}] = Z\,\hat{\mathbf{p}} + (1 - Z)\,"
                r"\mathbf{p}_0,\quad Z = n/(n + \kappa)$",
                r"Gamma-Poisson   $\mathrm{Var}(N) = \frac{ae}{b}\left(1 + \frac{e}{b}\right)$",
                r"M3x   $u_i \mid \mathrm{datos} \sim \mathrm{Gamma}(a_g + N_i,\ a_g + M_i)$",
            ],
            ancho=8.4,
        ),
        "ecuaciones_respaldo",
    )


def filas_tex(nombre: str) -> list[list[str]]:
    """Filas de un tabular de resultados/tablas/ (entre \\midrule y \\bottomrule), sin LaTeX."""
    lineas = (CONFIG.rutas.tablas / f"{nombre}.tex").read_text(encoding="utf-8").splitlines()
    cuerpo = lineas[lineas.index(r"\midrule") + 1 : lineas.index(r"\bottomrule")]
    return [
        [cifras.plano(c.strip()) for c in linea.removesuffix(r"\\").split(" & ")]
        for linea in cuerpo
    ]


def filas_mvp() -> dict[str, list[list[str]]]:
    """Los MVP de la presentación con el formato de primas.tex y de m3x_primas.tex."""
    primas = leer("primas_mvp").iter_rows(named=True)
    m3, m3x = [], []
    for f in primas:
        jugador = f"{f['nombre']} ({f['grupo']})"
        tasa = cifras.plano(tablas.pct(f["tasa_prima"]))
        m3.append(
            [
                jugador,
                tablas.num(f["salario"], 1),
                tablas.num(f["fragilidad"]),
                tablas.num(f["cubiertas_media"]),
                tablas.num(f["prima_pura"]),
                tablas.num(f["prima_recargada"]),
                tasa,
            ]
        )
        m3x.append(
            [
                jugador,
                tablas.num(f["fragilidad"]),
                tablas.num(f["propension_m3x"]),
                tablas.num(f["riesgo_m3x"]),
                tablas.num(f["fragilidad_m3x"]),
                tasa,
                cifras.plano(tablas.pct(f["tasa_prima_m3x"])),
            ]
        )
    return {"primas_mvp": m3, "m3x_primas_mvp": m3x}


def tablas_respaldo() -> None:
    nombres = (
        "primas",
        "m3x_primas",
        "m3x_propension",
        "validacion",
        "validacion_h5",
        "analisis_cadena",
    )
    contenido = {n: filas_tex(n) for n in nombres} | filas_mvp()
    destino = ef.CARPETA / "tablas.json"
    destino.write_text(json.dumps(contenido, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log.info("tablas %s", destino)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ef.aplicar_estilo()
    for dibujar in (
        matriz_liga,
        riesgo_semanal,
        credibilidad,
        permanencia,
        covariables,
        primas_ejemplo,
        prima_posicion,
        calibracion,
        ecuaciones,
    ):
        dibujar()
    tablas_respaldo()


if __name__ == "__main__":
    main()
