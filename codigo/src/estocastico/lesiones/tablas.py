"""Tablas .tex (booktabs) para documento/ y presentacion/; las cifras sueltas, en `cifras`.

Ninguna cifra se escribe a mano en LaTeX: las tablas se insertan con
\\tabla{<nombre>} y los números sueltos del texto con las macros de cifras.tex
(lesiones.cifras). Se generan en la etapa `figuras`.

Tablas en resultados/tablas/:
    matriz_liga.tex          P̂ de la liga (M1)
    hipotesis_markov.tex     H1 a H3 con estadístico, gl, valor p y efecto
    propension.tex           H4 por grupo: dispersión, binomial negativa y CV
    primas_posicion.tex      riesgo semanal, semanas cubiertas y prima por grupo
    primas.tex               jugadores de ejemplo
    validacion.tex           M0 a M2+M3 en las temporadas de prueba
    validacion_h5.tex        mejoras de M2+M3 con IC90 bootstrap
    estados_temporada.tex    filas por estado y temporada (entrenamiento y prueba)
    analisis_cadena.tex      primer paso, P(R) y matriz fundamental por grupo
v2 (M3x, H6), en tablas aparte para que las de la v1 no cambien:
    m3x_coeficientes.tex     e^β de edad, rol previo y novato con IC90
    m3x_propension.tex       H6 por grupo: CV sin y con edad y rol, varianza
                             explicada y prueba de a_g = ∞
    m3x_primas.tex           fragilidad y prima de los ejemplos con M3 y con M3x
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping, Sequence

import polars as pl

from estocastico.config import Config
from estocastico.lesiones import absorcion, actuarial, ajuste
from estocastico.nucleo import Matriz

log = logging.getLogger(__name__)

ESPECIALES = {"&": r"\&", "%": r"\%", "_": r"\_", "#": r"\#", "$": r"\$"}
PATRON_GRUPO = re.compile(
    r"(?P<prueba>dispersión|Poisson vs BN) (?P<grupo>\w+) \((?P<n>[\d,]+) jugadores\)"
)
PATRON_H6 = re.compile(r"fragilidad con edad y rol (?P<grupo>\w+) \((?P<n>[\d,]+) jugadores\)")
# Lectura de cada pendiente de M3x: qué cambio multiplica el riesgo por e^β.
CAMBIOS_M3X = {
    "edad": ("Edad", "un año más"),
    "rol_previo": ("Rol previo", "de 0 a 100\\% de los snaps"),
    "novato": ("Novato", "primera temporada"),
}


def escapar(texto: str) -> str:
    return "".join(ESPECIALES.get(c, c) for c in texto)


def pct(valor: float, decimales: int = 1) -> str:
    return f"{100 * valor:.{decimales}f}\\%"


def num(valor: float, decimales: int = 2) -> str:
    return f"{valor:,.{decimales}f}".replace("-", "−")


def valor_p(p: float) -> str:
    return "$<0.001$" if p < 0.001 else f"{p:.3f}"


def tabular(
    encabezados: Sequence[str],
    filas: Sequence[Sequence[str]],
    alineacion: str,
    grupos: str | None = None,
) -> str:
    """Un `tabular` con booktabs; el entorno table y el caption los pone el documento.

    `grupos` es un renglón opcional de encabezados agrupados (con sus cmidrule) que
    va arriba de `encabezados`.
    """
    lineas = [
        f"\\begin{{tabular}}{{{alineacion}}}",
        r"\toprule",
        *([grupos] if grupos else []),
        " & ".join(encabezados) + r" \\",
        r"\midrule",
        *[" & ".join(fila) + r" \\" for fila in filas],
        r"\bottomrule",
        r"\end{tabular}",
    ]
    return "\n".join(lineas) + "\n"


def riesgo_semanal_por_grupo(alphas: Mapping[str, Matriz], config: Config) -> pl.DataFrame:
    """P(lesión en una semana sano) por grupo con IC90 (agregación de la Dirichlet)."""
    filas = [(g, *ajuste.riesgo_semanal(alpha, config)) for g, alpha in alphas.items()]
    return pl.DataFrame(filas, schema=["grupo", "media", "inf90", "sup90"], orient="row")


def probabilidad(p: float) -> str:
    """Como en la figura de la matriz: 0 exacto, menos de 0.1% o con un decimal."""
    if p == 0:
        return "0"
    return pct(p) if p >= 0.001 else "$<0.1$\\%"


def tabla_matriz_liga(P: Matriz, config: Config) -> str:
    estados = config.estados.todos
    filas = [[e, *[probabilidad(p) for p in P[i]]] for i, e in enumerate(estados)]
    return tabular(["", *[f"$\\to$ {e}" for e in estados]], filas, "l" + "r" * len(estados))


# Medidas de efecto de hipotesis.parquet en notación del documento.
def efecto_markov(hipotesis: str, efecto: float) -> str:
    """H1 y H2 se miden en nats por transición; H3, como cambio relativo en semanas."""
    return pct(efecto) if hipotesis == "H3" else num(efecto, 4)


def tabla_hipotesis_markov(hipotesis: pl.DataFrame) -> str:
    columnas = ("hipotesis", "detalle", "estadistico", "gl", "valor_p", "efecto", "medida_efecto")
    filas = [
        [h, escapar(d), num(g2, 1), str(gl), valor_p(p), efecto_markov(h, efecto), escapar(medida)]
        for h, d, g2, gl, p, efecto, medida in hipotesis.filter(
            pl.col("hipotesis").is_in(["H1", "H2", "H3"])
        )
        .select(columnas)
        .iter_rows()
    ]
    encabezados = ["", "Prueba", "Estadístico", "gl", "Valor p", "Efecto", "Medida del efecto"]
    return tabular(encabezados, filas, "llrrrrl")


def tabla_propension(hipotesis: pl.DataFrame) -> str:
    """H4 por grupo; los grupos se leen del detalle de cada prueba."""
    por_grupo: dict[str, dict[str, object]] = {}
    for detalle, g2, p, efecto in (
        hipotesis.filter(pl.col("hipotesis") == "H4")
        .select("detalle", "estadistico", "valor_p", "efecto")
        .iter_rows()
    ):
        coincidencia = PATRON_GRUPO.fullmatch(detalle)
        if coincidencia is None:
            raise ValueError(f"detalle de H4 inesperado: {detalle!r}")
        fila = por_grupo.setdefault(coincidencia["grupo"], {"n": coincidencia["n"]})
        clave = "dispersion" if coincidencia["prueba"] == "dispersión" else "bn"
        fila[clave] = (g2, p, efecto)
    filas = [
        [
            g,
            f["n"],
            num(f["dispersion"][2]),
            valor_p(f["dispersion"][1]),
            num(f["bn"][0], 1),
            valor_p(f["bn"][1]),
            num(f["bn"][2]),
        ]
        for g, f in sorted(por_grupo.items())
    ]
    encabezados = [
        "Grupo",
        "Jugadores",
        "$D/\\text{gl}$",
        "Valor p",
        "RV Poisson vs BN",
        "Valor p",
        "CV",
    ]
    return tabular(encabezados, filas, "lrrrrrr")


def tabla_primas_posicion(riesgo: pl.DataFrame, semanas: pl.DataFrame) -> str:
    temporada = semanas.filter(
        pl.col("estado_inicial") == "S", pl.col("horizonte") == actuarial.TEMPORADA
    )
    datos = temporada.join(riesgo, on="grupo").sort("tasa_prima", descending=True)
    filas = [
        [
            g,
            pct(media),
            f"{num(cub)} ({num(inf)} a {num(sup)})",
            num(disp, 1),
            pct(tasa),
        ]
        for g, media, cub, inf, sup, disp, tasa in datos.select(
            "grupo",
            "media",
            "cubiertas_media",
            "cubiertas_inf90",
            "cubiertas_sup90",
            "disponibles_media",
            "tasa_prima",
        ).iter_rows()
    ]
    encabezados = [
        "Grupo",
        "Riesgo semanal",
        "Semanas cubiertas (IC90)",
        "Disponibles",
        "Prima pura",
    ]
    return tabular(encabezados, filas, "lrrrr")


def tabla_primas(primas: pl.DataFrame) -> str:
    filas = [
        [
            escapar(f["perfil"]),
            escapar(f"{f['nombre']} ({f['grupo']})"),
            num(f["salario"], 1),
            num(f["fragilidad"]),
            num(f["cubiertas_media"]),
            num(f["prima_pura"]),
            num(f["prima_recargada"]),
            pct(f["tasa_prima"]),
        ]
        for f in primas.iter_rows(named=True)
    ]
    grupos = (
        r" & & & & & \multicolumn{3}{c}{Prima} \\"
        "\n"
        r"\cmidrule(lr){6-8}"
    )
    encabezados = [
        "Perfil",
        "Jugador",
        "Salario",
        "Fragilidad",
        "Semanas",
        "pura",
        "recargo",
        "\\% salario",
    ]
    return tabular(encabezados, filas, "llrrrrrr", grupos=grupos)


def tabla_validacion(validacion: pl.DataFrame) -> str:
    filas = [
        [escapar(m), num(ls, 3), num(br, 3), num(mae), num(sesgo)]
        for m, ls, br, mae, sesgo in validacion.select(
            "modelo", "log_score", "brier", "mae_temporada", "sesgo_temporada"
        ).iter_rows()
    ]
    encabezados = ["Modelo", "Log score", "Brier", "MAE de temporada", "Sesgo"]
    return tabular(encabezados, filas, "lrrrr")


def tabla_h5(h5: pl.DataFrame) -> str:
    filas = [
        [escapar(m), num(d, 4), f"{num(inf, 4)} a {num(sup, 4)}"]
        for m, d, inf, sup in h5.iter_rows()
    ]
    return tabular(["Comparación", "Mejora", "IC90 bootstrap"], filas, "lrr")


def tabla_m3x_coeficientes(coeficientes: pl.DataFrame) -> str:
    filas = [
        [*CAMBIOS_M3X[p], num(e, 3), f"{num(inf, 3)} a {num(sup, 3)}"]
        for p, e, inf, sup in coeficientes.filter(pl.col("parametro") != "constante")
        .select("parametro", "exp_beta", "exp_inf90", "exp_sup90")
        .iter_rows()
    ]
    return tabular(["Covariable", "Cambio", "$e^{\\beta}$", "IC90"], filas, "llrr")


def tabla_m3x_propension(previas: pl.DataFrame, hipotesis: pl.DataFrame) -> str:
    """H6 por grupo; la prueba de cada grupo se lee del detalle, como en propension.tex."""
    pruebas: dict[str, tuple[float, float]] = {}
    for detalle, lr, p in (
        hipotesis.filter(
            pl.col("hipotesis") == "H6", pl.col("detalle").str.starts_with("fragilidad")
        )
        .select("detalle", "estadistico", "valor_p")
        .iter_rows()
    ):
        coincidencia = PATRON_H6.fullmatch(detalle)
        if coincidencia is None:
            raise ValueError(f"detalle de H6 inesperado: {detalle!r}")
        pruebas[coincidencia["grupo"]] = (lr, p)
    filas = [
        [
            g,
            f"{n:,}",
            num(cv_sin),
            num(cv),
            pct(explicada, 0),
            num(pruebas[g][0], 1),
            valor_p(pruebas[g][1]),
        ]
        for g, n, cv_sin, cv, explicada in previas.sort("grupo")
        .select("grupo", "jugadores", "cv_sin_covariables", "cv", "varianza_explicada")
        .iter_rows()
    ]
    grupos = (
        r" & & \multicolumn{2}{c}{CV de la propensión} & & & \\"
        "\n"
        r"\cmidrule(lr){3-4}"
    )
    encabezados = [
        "Grupo",
        "Jugadores",
        "sin edad ni rol",
        "con edad y rol",
        "Varianza explicada",
        "RV $a = \\infty$",
        "Valor p",
    ]
    return tabular(encabezados, filas, "lrrrrrr", grupos=grupos)


def tabla_m3x_primas(primas: pl.DataFrame) -> str:
    filas = [
        [
            escapar(f"{f['nombre']} ({f['grupo']})"),
            num(f["fragilidad"]),
            num(f["propension_m3x"]),
            num(f["riesgo_m3x"]),
            num(f["fragilidad_m3x"]),
            pct(f["tasa_prima"]),
            pct(f["tasa_prima_m3x"]),
        ]
        for f in primas.iter_rows(named=True)
    ]
    grupos = (
        r" & & \multicolumn{3}{c}{M3x} & \multicolumn{2}{c}{Prima, \% salario} \\"
        "\n"
        r"\cmidrule(lr){3-5} \cmidrule(lr){6-7}"
    )
    encabezados = [
        "Jugador",
        "Fragilidad M3",
        "propensión",
        "edad y rol",
        "fragilidad",
        "M3",
        "M3x",
    ]
    return tabular(encabezados, filas, "lrrrrrr", grupos=grupos)


def semanas_1(valor: float) -> str:
    return num(valor, 1)


def semanas_0(valor: float) -> str:
    return num(valor, 0)


def tabla_analisis_cadena(analisis: pl.DataFrame) -> str:
    """Una fila por grupo, la liga primero.

    Por ancho, solo P(R) y las semanas en el roster llevan IC90 (y solo en M2, que
    tiene posterior); los intervalos de todas las medidas están en analisis_cadena.parquet.
    """
    valores = {(g, m): (media, inf, sup) for g, m, media, inf, sup in analisis.iter_rows()}
    grupos = sorted({g for g, _ in valores}, key=lambda g: (g != absorcion.LIGA, g))

    def celda(
        grupo: str, medida: str, formato: Callable[[float], str], intervalo: bool = False
    ) -> str:
        media, inf, sup = valores[(grupo, medida)]
        texto = formato(media)
        if not intervalo or inf is None:
            return texto
        return f"{texto} ({formato(inf)} a {formato(sup)})"

    filas = [
        [
            escapar(g),
            celda(g, "regreso_L", semanas_1),
            celda(g, "regreso_F", semanas_1),
            celda(g, "regreso_R", semanas_1),
            celda(g, "vuelve_desde_R", pct),
            celda(g, "reserva_temporada", pct, intervalo=True),
            celda(g, "vida_roster", semanas_0, intervalo=True),
        ]
        for g in grupos
    ]
    grupos_encabezado = (
        r" & \multicolumn{3}{c}{Semanas hasta volver a S}"
        r" & \multicolumn{2}{c}{En una temporada} & Semanas \\"
        "\n"
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}"
    )
    encabezados = [
        "Grupo",
        "desde L",
        "desde F",
        "desde R",
        "vuelve de R",
        "llega a R",
        "en el roster",
    ]
    return tabular(encabezados, filas, "lrrrrrr", grupos=grupos_encabezado)


def tabla_estados_temporada(estados: pl.DataFrame, config: Config) -> str:
    conteo = (
        estados.group_by("temporada", "estado")
        .len()
        .pivot(on="estado", index="temporada", values="len")
        .fill_null(0)
        .sort("temporada")
    )
    orden = config.estados.todos

    def etiqueta(temporada: int) -> str:
        uso = "prueba" if temporada in config.muestra.prueba else "entrenamiento"
        return f"{temporada} ({uso})"

    filas = [
        [etiqueta(fila["temporada"]), *[f"{fila[e]:,}" for e in orden]]
        for fila in conteo.iter_rows(named=True)
    ]
    return tabular(["Temporada", *orden], filas, "l" + "r" * len(orden))


def escribir(nombre: str, contenido: str, config: Config) -> None:
    ruta = config.rutas.tablas / nombre
    ruta.write_text(contenido, encoding="utf-8")
    log.info("tabla %s", ruta.name)


def leer(nombre: str, config: Config) -> pl.DataFrame:
    return pl.read_parquet(config.rutas.procesados / f"{nombre}.parquet")


def ejecutar(config: Config, riesgo: pl.DataFrame) -> None:
    hipotesis, semanas = leer("hipotesis", config), leer("semanas_esperadas", config)
    validacion, h5 = leer("validacion", config), leer("validacion_h5", config)
    primas = leer("primas", config)
    escribir("matriz_liga.tex", tabla_matriz_liga(ajuste.cargar_m1(config), config), config)
    escribir("hipotesis_markov.tex", tabla_hipotesis_markov(hipotesis), config)
    escribir("propension.tex", tabla_propension(hipotesis), config)
    escribir("primas_posicion.tex", tabla_primas_posicion(riesgo, semanas), config)
    escribir("primas.tex", tabla_primas(primas), config)
    escribir("validacion.tex", tabla_validacion(validacion), config)
    escribir("validacion_h5.tex", tabla_h5(h5), config)
    escribir(
        "estados_temporada.tex",
        tabla_estados_temporada(leer("estados", config), config),
        config,
    )
    escribir("analisis_cadena.tex", tabla_analisis_cadena(leer("analisis_cadena", config)), config)
    previas_m3x = leer("m3x_previas", config)
    escribir(
        "m3x_coeficientes.tex", tabla_m3x_coeficientes(leer("m3x_coeficientes", config)), config
    )
    escribir("m3x_propension.tex", tabla_m3x_propension(previas_m3x, hipotesis), config)
    escribir("m3x_primas.tex", tabla_m3x_primas(primas), config)
