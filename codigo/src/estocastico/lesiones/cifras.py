"""Macros \\cifra... con los números que cita el texto (resultados/tablas/cifras.tex).

Cada macro sale de una tabla procesada o de los datos crudos. Si un número del
documento o de las láminas no está aquí ni en una tabla, no debe aparecer. Se
escriben en la etapa `figuras`, después de las tablas. Las mismas cifras van, sin
escapes de LaTeX, a resultados/tablas/cifras.json para las láminas (presentacion/).
"""

from __future__ import annotations

import json
from collections.abc import Mapping

import polars as pl

from estocastico.config import Config
from estocastico.lesiones import absorcion, actuarial, estados, m3x
from estocastico.lesiones.tablas import escribir, leer, num, pct, valor_p

# Perfil de jugador de ejemplo (actuarial.elegir_ejemplos) → prefijo de su macro.
PERFILES = {
    "estrella más frágil": "Fragil",
    "estrella más durable": "Durable",
    "QB mejor pagado": "QBPagado",
    "RB mejor pagado": "RBPagado",
}


def de_modelo(validacion: pl.DataFrame, modelo: str, columna: str) -> float:
    return float(validacion.filter(pl.col("modelo") == modelo)[columna][0])


def extremos(tabla: pl.DataFrame, columna: str, minimo: str, maximo: str) -> dict[str, str]:
    """Menor y mayor valor de `columna` entre grupos, cada uno con su grupo."""
    orden = tabla.sort(columna)
    menor, mayor = orden.row(0, named=True), orden.row(-1, named=True)
    return {
        minimo: pct(menor[columna]),
        f"{minimo}Grupo": menor["grupo"],
        maximo: pct(mayor[columna]),
        f"{maximo}Grupo": mayor["grupo"],
    }


def principales(datos: Mapping[str, pl.DataFrame], transiciones: float) -> dict[str, str]:
    riesgo, semanas, validacion = datos["riesgo"], datos["semanas"], datos["validacion"]
    h5, semi = datos["h5"], datos["semi"]
    temporada = semanas.filter(
        pl.col("estado_inicial") == "S", pl.col("horizonte") == actuarial.TEMPORADA
    )
    mejora = h5.filter(pl.col("metrica") == "MAE de temporada, M0 − M2+M3").row(0, named=True)
    fragil = h5.filter(pl.col("metrica") == "MAE de temporada, M2 − M2+M3").row(0, named=True)
    mae_cero = de_modelo(validacion, "M0", "mae_temporada")
    return {
        "Transiciones": f"{transiciones:,.0f}",
        "Jugadores": f"{datos['fragilidad'].height:,}",
        **extremos(riesgo, "media", "RiesgoMinimo", "RiesgoMaximo"),
        "RiesgoQB": pct(riesgo.filter(pl.col("grupo") == "QB")["media"][0]),
        **extremos(temporada, "tasa_prima", "PrimaMinima", "PrimaMaxima"),
        "PrimaQB": pct(temporada.filter(pl.col("grupo") == "QB")["tasa_prima"][0]),
        "SemiMarkovMaximo": pct(semi["diferencia"].abs().max()),
        "MaeMcero": num(mae_cero),
        "MaeModelo": num(de_modelo(validacion, "M2+M3", "mae_temporada")),
        "SesgoMcero": num(de_modelo(validacion, "M0", "sesgo_temporada")),
        "MejoraMae": num(mejora["diferencia"]),
        "MejoraMaeInf": num(mejora["inf90"]),
        "MejoraMaeSup": num(mejora["sup90"]),
        "MejoraMaePct": pct(mejora["diferencia"] / mae_cero, 0),
        "MejoraFragilidad": num(fragil["diferencia"], 3),
        "MejoraFragilidadInf": num(fragil["inf90"], 3),
        "MejoraFragilidadSup": num(fragil["sup90"], 3),
    }


def muestra(config: Config) -> dict[str, str]:
    """Evidencia de la selección de temporadas (docs/estados.md), leída de los datos crudos."""
    rosters = pl.read_parquet(config.rutas.crudos / "rosters_weekly.parquet").filter(
        pl.col("game_type") == estados.TIPO_JUEGO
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


def construccion(resumen: pl.DataFrame) -> dict[str, str]:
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


def cadena(analisis: pl.DataFrame) -> dict[str, str]:
    """Medidas de absorción de la liga (M1)."""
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


def credibilidad(m2: pl.DataFrame) -> dict[str, str]:
    """κ por fila de origen (M2)."""
    kappas = dict(m2.select("origen", "kappa").unique().drop_nans().iter_rows())
    return {f"Kappa{estado}": num(kappas[estado], 0) for estado in ("S", "L", "F", "R")}


def fragilidad(previas: pl.DataFrame) -> dict[str, str]:
    """Rango del CV entre jugadores y de b (semanas de credibilidad) entre grupos (M3)."""
    menor_cv = previas.sort("cv").row(0, named=True)
    mayor_cv = previas.sort("cv").row(-1, named=True)
    return {
        "CVMin": num(menor_cv["cv"]),
        "CVMinGrupo": menor_cv["grupo"],
        "CVMax": num(mayor_cv["cv"]),
        "CVMaxGrupo": mayor_cv["grupo"],
        "BMin": num(previas["b"].min(), 0),
        "BMax": num(previas["b"].max(), 0),
        "BMinTemporadas": num(previas["b"].min() / actuarial.TEMPORADA, 1),
        "BMaxTemporadas": num(previas["b"].max() / actuarial.TEMPORADA, 1),
    }


def riesgo_en(riesgo: pl.DataFrame, estado: str, t: int) -> float:
    return float(riesgo.filter(pl.col("estado") == estado, pl.col("t") == t)["riesgo"][0])


def hipotesis(tabla: pl.DataFrame, riesgo: pl.DataFrame) -> dict[str, str]:
    """H1 a H4: estadísticos que cita el texto y los riesgos por duración de H3."""
    h1 = tabla.filter(pl.col("hipotesis") == "H1").row(0, named=True)
    h2 = tabla.filter(pl.col("hipotesis") == "H2", pl.col("detalle") == "cadena completa")
    f = tabla.filter(pl.col("detalle").str.starts_with("permanencia en F")).row(0, named=True)
    dispersion = tabla.filter(pl.col("detalle").str.starts_with("dispersión"))
    binomial = tabla.filter(pl.col("detalle").str.starts_with("Poisson vs BN"))
    constante = dict(riesgo.select("estado", "riesgo_geometrico").unique().iter_rows())
    return {
        "HUnoEstadistico": num(h1["estadistico"], 0),
        "HUnoGl": str(h1["gl"]),
        "HUnoEfecto": num(h1["efecto"], 4),
        "HDosEstadistico": num(h2["estadistico"][0], 0),
        "HDosGl": str(h2["gl"][0]),
        "HDosEfecto": num(h2["efecto"][0], 4),
        "HTresFValorP": valor_p(f["valor_p"]),
        "RecaidaInicio": pct(riesgo_en(riesgo, "S", 1)),
        "RecaidaSiete": pct(riesgo_en(riesgo, "S", 7)),
        "RecaidaConstante": pct(constante["S"]),
        "LimitadoInicio": pct(riesgo_en(riesgo, "L", 1), 0),
        "LimitadoSiete": pct(riesgo_en(riesgo, "L", 7), 0),
        "ReservaUno": pct(riesgo_en(riesgo, "R", 1)),
        "ReservaDos": pct(riesgo_en(riesgo, "R", 2)),
        "ReservaCuatro": pct(riesgo_en(riesgo, "R", 4)),
        "ReservaConstante": pct(constante["R"]),
        "DispersionMin": num(dispersion["efecto"].min()),
        "DispersionMax": num(dispersion["efecto"].max()),
        "BinomialPMax": valor_p(binomial["valor_p"].max()),
    }


def validacion(tabla: pl.DataFrame, calibracion: pl.DataFrame) -> dict[str, str]:
    """Métricas fuera de muestra y el decil donde M0 es más sobreconfiado."""
    sobreconfiado = (
        calibracion.filter(pl.col("modelo") == "M0").sort("predicho").row(-1, named=True)
    )
    return {
        "LogScoreMcero": num(de_modelo(tabla, "M0", "log_score"), 3),
        "LogScoreModelo": num(de_modelo(tabla, "M2+M3", "log_score"), 3),
        "BrierMcero": num(de_modelo(tabla, "M0", "brier"), 3),
        "BrierModelo": num(de_modelo(tabla, "M2+M3", "brier"), 3),
        "CadenasPrueba": f"{int(de_modelo(tabla, 'M0', 'cadenas')):,}",
        "TransicionesPrueba": f"{int(de_modelo(tabla, 'M0', 'transiciones')):,}",
        "CalibracionPredicho": pct(sobreconfiado["predicho"]),
        "CalibracionObservado": pct(sobreconfiado["observado"], 0),
    }


def ejemplos(primas: pl.DataFrame) -> dict[str, str]:
    """Nombre, posición, salario, fragilidad y prima de cada jugador de ejemplo."""
    valores: dict[str, str] = {}
    filas = {PERFILES[fila["perfil"]]: fila for fila in primas.iter_rows(named=True)}
    for prefijo, fila in filas.items():
        valores |= {
            f"{prefijo}Nombre": fila["nombre"],
            f"{prefijo}Grupo": fila["grupo"],
            f"{prefijo}Salario": num(fila["salario"], 1),
            f"{prefijo}Fragilidad": num(fila["fragilidad"]),
            f"{prefijo}Tasa": pct(fila["tasa_prima"]),
            f"{prefijo}Prima": num(fila["prima_pura"], 1),
            f"{prefijo}Recargada": num(fila["prima_recargada"], 1),
        }
    # El texto compara a la estrella más frágil con el QB mejor pagado como dos QB,
    # pero elegir_ejemplos no fija la posición de la primera: si cambia, se detiene.
    fragil, pagado = filas["Fragil"], filas["QBPagado"]
    if fragil["grupo"] != pagado["grupo"]:
        raise ValueError(
            f"La estrella más frágil ahora es {fragil['grupo']}, no QB; "
            "hay que reescribir la comparación de la sección 5."
        )
    valores["RazonFragilQB"] = num(fragil["tasa_prima"] / pagado["tasa_prima"], 1)
    return valores


def efecto(coeficientes: pl.DataFrame, parametro: str) -> tuple[float, float, float]:
    """e^β de una pendiente de M3x y su IC90."""
    fila = coeficientes.filter(pl.col("parametro") == parametro)
    return fila.select("exp_beta", "exp_inf90", "exp_sup90").row(0)


def m3x_efectos(coeficientes: pl.DataFrame) -> dict[str, str]:
    """v2: e^β de edad, rol previo y novato con su IC90 (3 decimales, como la tabla)."""
    edad, edad_inf, edad_sup = efecto(coeficientes, "edad")
    rol, rol_inf, rol_sup = efecto(coeficientes, "rol_previo")
    novato, novato_inf, novato_sup = efecto(coeficientes, "novato")
    return {
        "EdadCentro": str(m3x.EDAD_CENTRO),
        "EdadEfecto": num(edad, 3),
        "EdadEfectoInf": num(edad_inf, 3),
        "EdadEfectoSup": num(edad_sup, 3),
        "EdadPorAnio": pct(edad - 1),
        "EdadDiezAnios": pct(edad**10 - 1, 0),
        "RolEfecto": num(rol, 3),
        "RolEfectoInf": num(rol_inf, 3),
        "RolEfectoSup": num(rol_sup, 3),
        "RolPct": pct(rol - 1, 0),
        "NovatoEfecto": num(novato, 3),
        "NovatoEfectoInf": num(novato_inf, 3),
        "NovatoEfectoSup": num(novato_sup, 3),
    }


def m3x_covariables(covariables: pl.DataFrame) -> dict[str, str]:
    """v2: jugador-temporadas con covariables y cuántas se imputaron (docs/covariables.md)."""
    return {
        "JugadorTemporadas": f"{covariables.height:,}",
        "EdadImputada": f"{covariables['edad_imputada'].sum():,}",
        "RolImputado": f"{covariables['rol_imputado'].sum():,}",
    }


def m3x_hipotesis(previas: pl.DataFrame, hipotesis: pl.DataFrame) -> dict[str, str]:
    """v2: H6, la prueba de las pendientes, la varianza explicada y la que persiste."""
    h6 = hipotesis.filter(pl.col("hipotesis") == "H6")
    pendientes = h6.filter(pl.col("detalle").str.starts_with("pendientes")).row(0, named=True)
    por_grupo = h6.filter(pl.col("detalle").str.starts_with("fragilidad"))
    menor_cv = previas.sort("cv").row(0, named=True)
    mayor_cv = previas.sort("cv").row(-1, named=True)
    # Sin decimales, como en m3x_propension.tex.
    menor_ve = previas.sort("varianza_explicada").row(0, named=True)
    mayor_ve = previas.sort("varianza_explicada").row(-1, named=True)
    return {
        "HSeisEstadistico": num(pendientes["estadistico"], 0),
        "HSeisGl": str(pendientes["gl"]),
        "HSeisValorP": valor_p(pendientes["valor_p"]),
        "VarianzaExplicada": pct(pendientes["efecto"], 0),
        "VarianzaExplicadaMin": pct(menor_ve["varianza_explicada"], 0),
        "VarianzaExplicadaMinGrupo": menor_ve["grupo"],
        "VarianzaExplicadaMax": pct(mayor_ve["varianza_explicada"], 0),
        "VarianzaExplicadaMaxGrupo": mayor_ve["grupo"],
        "HSeisRechazos": str(por_grupo["rechaza"].sum()),
        "HSeisGrupos": str(por_grupo.height),
        "HSeisPMax": valor_p(por_grupo["valor_p"].max()),
        "CVxMin": num(menor_cv["cv"]),
        "CVxMinGrupo": menor_cv["grupo"],
        "CVxMax": num(mayor_cv["cv"]),
        "CVxMaxGrupo": mayor_cv["grupo"],
    }


def m3x_validacion(validacion: pl.DataFrame, h5: pl.DataFrame) -> dict[str, str]:
    """v2: métricas de M2+M3x y su mejora sobre M2+M3 con IC90 bootstrap."""
    mae = h5.filter(pl.col("metrica") == "MAE de temporada, M2+M3 − M2+M3x").row(0, named=True)
    log_score = h5.filter(pl.col("metrica") == "log score semanal, M2+M3x − M2+M3").row(
        0, named=True
    )
    return {
        "LogScoreMtresx": num(de_modelo(validacion, "M2+M3x", "log_score"), 3),
        "BrierMtresx": num(de_modelo(validacion, "M2+M3x", "brier"), 3),
        "MaeMtresx": num(de_modelo(validacion, "M2+M3x", "mae_temporada")),
        "MejoraMtresxMae": num(mae["diferencia"], 3),
        "MejoraMtresxMaeInf": num(mae["inf90"], 3),
        "MejoraMtresxMaeSup": num(mae["sup90"], 3),
        "MejoraMtresxLog": num(log_score["diferencia"], 4),
        "MejoraMtresxLogInf": num(log_score["inf90"], 4),
        "MejoraMtresxLogSup": num(log_score["sup90"], 4),
    }


def m3x_ejemplos(primas: pl.DataFrame) -> dict[str, str]:
    """v2: propensión, riesgo de edad y rol, fragilidad y prima de cada ejemplo con M3x."""
    valores: dict[str, str] = {}
    for fila in primas.iter_rows(named=True):
        prefijo = PERFILES[fila["perfil"]]
        valores |= {
            f"{prefijo}PropensionMtresx": num(fila["propension_m3x"]),
            f"{prefijo}RiesgoMtresx": num(fila["riesgo_m3x"]),
            f"{prefijo}FragilidadMtresx": num(fila["fragilidad_m3x"]),
            f"{prefijo}TasaMtresx": pct(fila["tasa_prima_m3x"]),
        }
    return valores


def mvps(primas: pl.DataFrame) -> dict[str, str]:
    """Los MVP de la presentación (actuarial.MVPS): contrato, fragilidad y prima con M3 y M3x."""
    valores: dict[str, str] = {}
    filas = {fila["perfil"]: fila for fila in primas.iter_rows(named=True)}
    for prefijo, fila in filas.items():
        valores |= {
            f"{prefijo}Nombre": fila["nombre"],
            f"{prefijo}Salario": num(fila["salario"], 1),
            f"{prefijo}Fragilidad": num(fila["fragilidad"]),
            f"{prefijo}Tasa": pct(fila["tasa_prima"]),
            f"{prefijo}Prima": num(fila["prima_pura"], 1),
            f"{prefijo}Recargada": num(fila["prima_recargada"], 1),
            f"{prefijo}PropensionMtresx": num(fila["propension_m3x"]),
            f"{prefijo}RiesgoMtresx": num(fila["riesgo_m3x"]),
            f"{prefijo}TasaMtresx": pct(fila["tasa_prima_m3x"]),
        }
    primero, segundo = (filas[p] for p in actuarial.MVPS.values())
    valores["RazonMvp"] = num(primero["tasa_prima"] / segundo["tasa_prima"], 1)
    return valores


def parametros(config: Config) -> dict[str, str]:
    """Horizonte y percentil del recargo del seguro que menciona el texto."""
    return {
        "Temporada": str(actuarial.TEMPORADA),
        "PercentilRecargo": num(100 * config.percentil_recargo, 0),
    }


def a_latex(valores: Mapping[str, str]) -> str:
    lineas = ["% Generado por `make figuras`; no editar a mano."]
    lineas += [f"\\newcommand{{\\cifra{nombre}}}{{{valor}}}" for nombre, valor in valores.items()]
    return "\n".join(lineas) + "\n"


def plano(texto: str) -> str:
    """Una cifra sin escapes de LaTeX: 14.7% en lugar de 14.7\\% y <0.001 en lugar de $<0.001$."""
    return texto.replace("\\%", "%").replace("$", "")


def a_json(valores: Mapping[str, str]) -> str:
    planos = {nombre: plano(valor) for nombre, valor in valores.items()}
    return json.dumps(planos, ensure_ascii=False, indent=2) + "\n"


def ejecutar(config: Config, riesgo: pl.DataFrame) -> None:
    datos = {
        "riesgo": riesgo,
        "semanas": leer("semanas_esperadas", config),
        "validacion": leer("validacion", config),
        "h5": leer("validacion_h5", config),
        "semi": leer("semi_markov", config),
        "fragilidad": leer("m3_fragilidad", config),
    }
    valores = {
        **principales(datos, float(leer("m1_transiciones", config)["conteo"].sum())),
        **muestra(config),
        **construccion(leer("estados_resumen", config)),
        **cadena(leer("analisis_cadena", config)),
        **credibilidad(leer("m2_transiciones", config)),
        **fragilidad(leer("m3_previas", config)),
        **hipotesis(leer("hipotesis", config), leer("riesgo_permanencia", config)),
        **validacion(datos["validacion"], leer("calibracion", config)),
        **ejemplos(leer("primas", config)),
        **parametros(config),
        # v2 al final, para que las líneas de la v1 en cifras.tex no se muevan.
        **m3x_efectos(leer("m3x_coeficientes", config)),
        **m3x_covariables(leer("covariables", config)),
        **m3x_hipotesis(leer("m3x_previas", config), leer("hipotesis", config)),
        **m3x_validacion(datos["validacion"], datos["h5"]),
        **m3x_ejemplos(leer("primas", config)),
        # Los MVP de la presentación, también al final.
        **mvps(leer("primas_mvp", config)),
    }
    escribir("cifras.tex", a_latex(valores), config)
    escribir("cifras.json", a_json(valores), config)
