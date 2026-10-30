"""Tablas .tex (booktabs) y cifras para documento/ y presentacion/.

Ninguna cifra se escribe a mano en LaTeX: las tablas se insertan con
\\tabla{<nombre>} y los números sueltos del texto con las macros de cifras.tex
(por ejemplo \\cifraMejoraMae). Se generan en la etapa `figuras`.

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
    cifras.tex               macros \\cifra... con los números del texto
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping, Sequence

import polars as pl

from estocastico.config import Config
from estocastico.lesiones import absorcion, actuarial, ajuste, estados
from estocastico.nucleo import Matriz

log = logging.getLogger(__name__)

ESPECIALES = {"&": r"\&", "%": r"\%", "_": r"\_", "#": r"\#", "$": r"\$"}
PATRON_GRUPO = re.compile(
    r"(?P<prueba>dispersión|Poisson vs BN) (?P<grupo>\w+) \((?P<n>[\d,]+) jugadores\)"
)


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
MEDIDAS = {"máx |h_t − q̂|": r"$\max_t |h_t - \hat q|$"}


def tabla_hipotesis_markov(hipotesis: pl.DataFrame) -> str:
    filas = [
        [
            h,
            escapar(d),
            num(g2, 1),
            str(gl),
            valor_p(p),
            num(efecto, 4),
            MEDIDAS.get(medida, escapar(medida)),
        ]
        for h, d, g2, gl, p, _, efecto, medida in hipotesis.filter(
            pl.col("hipotesis").is_in(["H1", "H2", "H3"])
        ).iter_rows()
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
    encabezados = [
        "Perfil",
        "Jugador",
        "Salario",
        "Fragilidad",
        "Semanas cubiertas",
        "Prima pura",
        "Con recargo",
        "\\% del salario",
    ]
    return tabular(encabezados, filas, "llrrrrrr")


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


def de_modelo(validacion: pl.DataFrame, modelo: str, columna: str) -> float:
    return float(validacion.filter(pl.col("modelo") == modelo)[columna][0])


def cifras(datos: Mapping[str, pl.DataFrame], transiciones: float, extra: Mapping[str, str]) -> str:
    """Macros con los números que el texto cita; cada una sale de una tabla procesada."""
    riesgo, semanas, validacion = datos["riesgo"], datos["semanas"], datos["validacion"]
    h5, semi = datos["h5"], datos["semi"]
    temporada = semanas.filter(
        pl.col("estado_inicial") == "S", pl.col("horizonte") == actuarial.TEMPORADA
    )
    mejora = h5.filter(pl.col("metrica") == "MAE de temporada, M0 − M2+M3").row(0, named=True)
    fragil = h5.filter(pl.col("metrica") == "MAE de temporada, M2 − M2+M3").row(0, named=True)
    valores = {
        "Transiciones": f"{transiciones:,.0f}",
        "Jugadores": f"{datos['fragilidad'].height:,}",
        "RiesgoMaximo": pct(riesgo["media"].max()),
        "RiesgoQB": pct(riesgo.filter(pl.col("grupo") == "QB")["media"][0]),
        "PrimaMaxima": pct(temporada["tasa_prima"].max()),
        "PrimaQB": pct(temporada.filter(pl.col("grupo") == "QB")["tasa_prima"][0]),
        "SemiMarkovMaximo": pct(semi["diferencia"].abs().max()),
        "MaeMcero": num(de_modelo(validacion, "M0", "mae_temporada")),
        "MaeModelo": num(de_modelo(validacion, "M2+M3", "mae_temporada")),
        "SesgoMcero": num(de_modelo(validacion, "M0", "sesgo_temporada")),
        "MejoraMae": num(mejora["diferencia"]),
        "MejoraMaeInf": num(mejora["inf90"]),
        "MejoraMaeSup": num(mejora["sup90"]),
        "MejoraMaePct": pct(mejora["diferencia"] / de_modelo(validacion, "M0", "mae_temporada"), 0),
        "MejoraFragilidad": num(fragil["diferencia"], 3),
        **extra,
    }
    lineas = ["% Generado por `make figuras`; no editar a mano."]
    lineas += [f"\\newcommand{{\\cifra{nombre}}}{{{valor}}}" for nombre, valor in valores.items()]
    return "\n".join(lineas) + "\n"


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


def cifras_muestra(config: Config) -> dict[str, str]:
    """Evidencia de la selección de temporadas (docs/estados.md), leída de los datos crudos."""
    rosters = pl.read_parquet(config.rutas.crudos / "rosters_weekly.parquet").filter(
        pl.col("game_type") == "REG"
    )
    activos = (
        rosters.filter(
            pl.col("status") == "ACT",
            pl.col("season").is_between(2016, 2019),
            pl.col("week") <= 4,
        )
        .group_by("season", "week")
        .len()
    )
    inflada = activos.filter(pl.col("season") == 2016, pl.col("week") == 1)["len"][0]
    resto = activos.filter(~((pl.col("season") == 2016) & (pl.col("week") == 1)))["len"]
    primera_r01 = rosters.filter(
        pl.col("season") == 2020, pl.col("status_description_abbr") == "R01"
    )["week"].min()
    # Error de tratar toda reserva como lesión (2017-2019), medido donde sí hay
    # subcódigos y ya sin listas COVID: fracción de filas RES no médicas, 2022-2025.
    no_medica = (
        rosters.filter(pl.col("season").is_between(2022, 2025), pl.col("status") == "RES")
        .group_by("season")
        .agg((~pl.col("status_description_abbr").is_in(estados.SUBCODIGOS_MEDICOS)).mean())
        .to_series(1)
    )
    return {
        "ActivosSemanaUno": f"{inflada:,}",
        "ActivosMinimo": f"{resto.min():,}",
        "ActivosMaximo": f"{resto.max():,}",
        "SemanaSubcodigos": str(primera_r01),
        "ReservaNoMedicaMin": pct(no_medica.min()),
        "ReservaNoMedicaMax": pct(no_medica.max()),
    }


def cifras_cadena(analisis: pl.DataFrame) -> dict[str, str]:
    """Medidas de la liga (M1) que cita el texto."""
    liga = dict(
        analisis.filter(pl.col("grupo") == absorcion.LIGA).select("medida", "media").iter_rows()
    )
    return {
        "RegresoL": num(liga["regreso_L"], 1),
        "RegresoF": num(liga["regreso_F"], 1),
        "RegresoR": num(liga["regreso_R"], 1),
        "VuelveR": pct(liga["vuelve_desde_R"], 0),
        "ReservaTemporada": pct(liga["reserva_temporada"], 0),
        "VidaRoster": num(liga["vida_roster"], 0),
        "VidaRosterTemporadas": num(liga["vida_roster"] / actuarial.TEMPORADA, 1),
    }


def cifras_construccion(resumen: pl.DataFrame) -> dict[str, str]:
    valor = dict(resumen.iter_rows())
    return {
        "Filas": f"{valor['filas']:,.0f}",
        "Cadenas": f"{valor['cadenas']:,.0f}",
        "JugadoresMuestra": f"{valor['jugadores']:,.0f}",
        "SubidasPS": f"{valor['subidas_practice_squad']:,.0f}",
        "DesignacionesPct": pct(valor["designaciones_emparejadas"] / valor["designaciones"]),
        "FinTemporada": f"{valor['fin_fin_temporada']:,.0f}",
        "FinSalida": f"{valor['fin_X']:,.0f}",
        "FinAusencia": f"{valor['fin_ausencia']:,.0f}",
    }


def escribir(nombre: str, contenido: str, config: Config) -> None:
    ruta = config.rutas.tablas / nombre
    ruta.write_text(contenido, encoding="utf-8")
    log.info("tabla %s", ruta.name)


def leer(nombre: str, config: Config) -> pl.DataFrame:
    return pl.read_parquet(config.rutas.procesados / f"{nombre}.parquet")


def ejecutar(config: Config, riesgo: pl.DataFrame) -> None:
    hipotesis, semanas = leer("hipotesis", config), leer("semanas_esperadas", config)
    validacion, h5 = leer("validacion", config), leer("validacion_h5", config)
    primas, m1 = leer("primas", config), leer("m1_transiciones", config)
    escribir("matriz_liga.tex", tabla_matriz_liga(ajuste.cargar_m1(config), config), config)
    escribir("hipotesis_markov.tex", tabla_hipotesis_markov(hipotesis), config)
    escribir("propension.tex", tabla_propension(hipotesis), config)
    escribir("primas_posicion.tex", tabla_primas_posicion(riesgo, semanas), config)
    escribir("primas.tex", tabla_primas(primas), config)
    escribir("validacion.tex", tabla_validacion(validacion), config)
    escribir("validacion_h5.tex", tabla_h5(h5), config)
    datos = {
        "riesgo": riesgo,
        "semanas": semanas,
        "validacion": validacion,
        "h5": h5,
        "semi": leer("semi_markov", config),
        "fragilidad": leer("m3_fragilidad", config),
    }
    escribir(
        "estados_temporada.tex",
        tabla_estados_temporada(leer("estados", config), config),
        config,
    )
    analisis = leer("analisis_cadena", config)
    escribir("analisis_cadena.tex", tabla_analisis_cadena(analisis), config)
    extra = {
        **cifras_muestra(config),
        **cifras_construccion(leer("estados_resumen", config)),
        **cifras_cadena(analisis),
    }
    escribir("cifras.tex", cifras(datos, float(m1["conteo"].sum()), extra), config)
