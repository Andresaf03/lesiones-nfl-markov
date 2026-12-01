// presentacion.js — Láminas del proyecto con /estilo-presentacion (pptxgenjs → .pptx para Slides).
//
// Orden de las notas del profesor: problema, solución, modelo, parámetros, resultado e
// información, y el hallazgo como conclusión. Todas las cifras salen de
// ../resultados/tablas/cifras.json (lesiones.cifras) y las figuras y tablas de respaldo de
// figuras.py. Las notas de cada lámina son el discurso: este script también escribe discurso.md.
//
//   uv run --project ../codigo python figuras.py
//   node presentacion.js

"use strict";

const fs = require("fs");
const path = require("path");
const { crearDeck } = require("./tema");

const RAIZ = path.join(__dirname, "..");
const FIGURAS = path.join(__dirname, "figuras");
const c = JSON.parse(fs.readFileSync(path.join(RAIZ, "resultados", "tablas", "cifras.json"), "utf8"));
const tablas = JSON.parse(fs.readFileSync(path.join(FIGURAS, "tablas.json"), "utf8"));
const PALABRAS_POR_MINUTO = 125;

// Cómo se dice cada grupo de posición en voz alta.
const GRUPO = {
  QB: "mariscales de campo", RB: "corredores", WR: "receptores", TE: "alas cerradas",
  OL: "línea ofensiva", DL: "línea defensiva", LB: "apoyadores", DB: "defensivos secundarios",
  ST: "equipos especiales",
};

const d = crearDeck({
  titulo: "¿Cuánto vale la disponibilidad de un jugador?",
  autor: "Andrés Álvarez Flores",
  figuras: FIGURAS,
  minutos: 20,
});
const { C, MARGEN } = d;
const discurso = [];

// Las notas van a la lámina y, si es de la exposición, al discurso.
function notas(slide, titulo, partes, opciones = {}) {
  d.notas(slide, titulo, partes, opciones);
  if (!opciones.respaldo) discurso.push({ titulo, texto: partes.join(" ") });
}

function portada() {
  const s = d.portada({
    titulo: "¿Cuánto vale un jugador disponible?",
    subtitulo: "Lesiones en la NFL como cadena de Markov multiestado",
    lineas: ["Andrés Álvarez Flores", "Procesos Estocásticos · ITAM · otoño 2026"],
    nombreSeccion: "Problema",
  });
  notas(s, "Portada", [
    "Buenas tardes. Soy Andrés Álvarez y les presento mi proyecto final: las lesiones en la NFL",
    "vistas como una cadena de Markov multiestado. La pregunta de fondo es cuánto vale la",
    "disponibilidad de un jugador y cuánto costaría asegurarla.",
  ]);
}

function dosMvps() {
  const s = d.lamina("Dos MVPs, dos primas", "Problema");
  [
    [c.LamarTasa, `${c.LamarNombre}: prima, % de sus ${c.LamarSalario} M al año`],
    [c.AllenTasa, `${c.AllenNombre}: prima, % de sus ${c.AllenSalario} M`],
    [`${c.RazonMvp}×`, "más cara en proporción al salario"],
  ].forEach(([valor, etiqueta], i) => d.cifra(s, { x: MARGEN + i * 3.1, y: 1.2, w: 2.8, valor, etiqueta }));
  d.texto(s, "Misma posición, primas muy distintas. ¿De dónde sale la diferencia?",
    { x: MARGEN, y: 3.25, w: 9, h: 0.5, fontSize: 20, objectName: "remate" });
  notas(s, "Dos MVPs, dos primas", [
    `Empiezo con el resultado. ${c.LamarNombre} y ${c.AllenNombre} juegan la misma posición,`,
    `mariscal de campo, los dos han sido MVP y ganan ${c.LamarSalario} y ${c.AllenSalario} millones`,
    "de dólares al año. Según nuestro modelo, asegurar",
    `el salario de ${c.LamarNombre} contra lesiones durante una temporada cuesta ${c.LamarTasa} de`,
    `lo que cobra; asegurar el de ${c.AllenNombre}, ${c.AllenTasa}. En proporción a su salario, el`,
    `primero es ${c.RazonMvp} veces más caro.`,
    "Ese es el problema: dos jugadores que en el papel se parecen tienen riesgos muy distintos, y",
    "la forma en que hoy se mide la disponibilidad no los distingue. Importa porque un equipo",
    "firma contratos de decenas de millones y sigue pagando el salario mientras el jugador está",
    "fuera, así que una lesión cuesta dinero desde la primera semana. Detrás hay dos preguntas",
    "concretas para un equipo o una aseguradora: cuántas semanas podemos esperar que un jugador",
    "esté disponible y cuánto cuesta cubrir las semanas que no.",
  ]);
}

function hoyYPropuesta() {
  const s = d.lamina("Hoy se mide con un promedio", "Solución");
  d.texto(s, "¿Cuántas semanas estará disponible y cuánto cuesta cubrir las que no?",
    { x: MARGEN, y: 1.15, w: 9, h: 0.5, fontSize: 22 });
  [
    ["Hoy", "% de juegos jugados: mezcla suerte con propensión y no ve el estado de hoy."],
    ["Propuesta", "Cadena de Markov actuarial, con credibilidad por posición y fragilidad por jugador."],
  ].forEach(([t, cuerpo], i) => d.caja(s, { x: MARGEN + i * 4.65, y: 2.05, w: 4.35, h: 1.9, nombre: t,
    contenido: [{ text: t, options: { bold: true, color: C.accent1, fontSize: 20, breakLine: true } },
      { text: cuerpo, options: { fontSize: 18 } }] }));
  notas(s, "Hoy se mide con un promedio", [
    "Hoy la respuesta habitual es el porcentaje de juegos jugados y, cuando es bajo, la etiqueta",
    "injury prone, propenso a lesionarse. Esa cifra falla en lo que importa. No separa la suerte",
    "de la propensión: un novato que se perdió dos semanas en su única temporada tiene un",
    "porcentaje malo sin que eso diga mucho. Tampoco ve el estado actual: un jugador sano y uno",
    "que hoy entró a la reserva por lesión pueden tener el mismo porcentaje, y no dice cuánto dura",
    "una lesión. Nuestra solución es modelar la disponibilidad semana a semana como una cadena de",
    "Markov con los estados de un seguro de incapacidad, con dos capas bayesianas encima:",
    "credibilidad por posición y fragilidad por jugador. Las dos son conjugadas, así que las",
    "posteriores tienen forma cerrada, sin MCMC y sin caja negra.",
  ]);
}

function datos() {
  const s = d.lamina("Datos públicos de nflverse", "Solución");
  [
    [c.Filas, "semanas de jugador"],
    [c.Cadenas, "cadenas de temporada"],
    [c.JugadoresMuestra, "jugadores"],
  ].forEach(([valor, etiqueta], i) => d.cifra(s, { x: MARGEN + i * 3.1, y: 1.2, w: 2.8, valor, etiqueta }));
  d.texto(s, "Ajuste de 2017 a 2023, sin 2020; validación en 2024 y 2025.",
    { x: MARGEN, y: 3.25, w: 9, h: 0.5, fontSize: 20, objectName: "remate" });
  d.pie(s, "Lesiones, rosters, calendario, contratos y snaps. Son reportes de los equipos, no diagnósticos médicos.");
  notas(s, "Datos públicos de nflverse", [
    "La información viene de nflverse, que publica datos abiertos de la NFL: reportes semanales de",
    "lesiones, rosters semanales, el calendario de partidos y los contratos de OverTheCap. Para la",
    "extensión usamos también la participación en las jugadas, los snaps, y la edad. Con eso",
    `construimos ${c.Filas} semanas de jugador en ${c.Cadenas} cadenas de temporada de`,
    `${c.JugadoresMuestra} jugadores. El ${c.DesignacionesPct} de las designaciones del reporte`,
    "encuentra su semana en los rosters, así que las dos fuentes cuentan la misma historia.",
    "Ajustamos con 2017 a 2019 y 2021 a 2023, y dejamos 2024 y",
    "2025 para validar fuera de muestra. Quitamos 2016 y 2020 porque en esos años los datos se",
    "registran con otras reglas, y mezclarlos haría pasar un cambio de definición por un cambio en",
    "las lesiones. Y una advertencia desde el inicio: son reportes de los equipos, no diagnósticos",
    "médicos.",
  ]);
}

function traduccion() {
  const s = d.lamina("Del proceso estocástico a la NFL", "Modelo");
  d.tabla(s, [
    ["Cadena de Markov", "Estado semanal: S, L, F, R o X", "¿Dónde estará la semana que viene?"],
    ["Estado absorbente", "Salida del roster: fin de la póliza", "¿Hasta cuándo cubre el seguro?"],
    ["Primer paso", "Semanas para volver a S", "¿Lo espero o busco reemplazo?"],
    ["Ocupación Σ Pᵏ", "Semanas en F o R en la temporada", "¿Cuánto cuesta el seguro?"],
    ["Dirichlet", "Credibilidad por posición", "¿Cuánto pesa la posición?"],
    ["Poisson-Gamma", "Fragilidad del jugador", "¿Propenso o con mala suerte?"],
  ], { y: 1.1, rowH: 0.6, colW: [2.4, 3.7, 2.9], estilos: [{ bold: true, color: C.accent1, fontSize: 17 },
    { fontSize: 16 }, { color: C.accent5, fontSize: 15 }] });
  notas(s, "Del proceso estocástico a la NFL", [
    "Esta lámina resume cómo plasmamos el curso en otro campo: cada herramienta tiene una",
    "traducción y responde una pregunta concreta. La cadena de Markov es el estado semanal del",
    "jugador, y sus potencias dicen dónde estará las próximas semanas. El estado absorbente es la",
    "salida del roster, que para el seguro es el fin de la póliza. El análisis de primer paso da",
    "cuántas semanas tarda en volver a S, sin designación, que es lo que un equipo necesita para",
    "decidir si espera al jugador o busca un reemplazo. Sumar las probabilidades de ocupación de",
    "los estados que pagan da las semanas cubiertas y, con eso, la prima. La Dirichlet es la",
    "credibilidad de Bühlmann, que acerca cada posición a la liga cuando tiene pocos datos. Y la",
    "Poisson-Gamma de Greenwood y Yule mide la propensión de cada jugador. Así el problema de",
    "negocio se traduce entero a objetos del curso.",
  ]);
}

function estados() {
  const s = d.lamina("Cinco estados por semana", "Modelo");
  const transitorios = [
    ["S", "Disponible", "sin designación"],
    ["L", "Limitado", "Questionable o Doubtful"],
    ["F", "Fuera", "Out en el reporte"],
    ["R", "Reserva", "IR, PUP o NFI"],
  ];
  const ancho = 2.05;
  const paso = 2.32;
  transitorios.forEach(([letra, nombre, regla], i) => {
    const x = MARGEN + i * paso;
    d.caja(s, { x, y: 1.2, w: ancho, h: 1.35, nombre: letra, contenido: [
      { text: `${letra}  ${nombre}`, options: { bold: true, color: C.accent1, fontSize: 20, breakLine: true } },
      { text: regla, options: { fontSize: 15 } }] });
    d.flecha(s, { x1: x + ancho / 2, y1: 2.55, x2: x + ancho / 2, y2: 3.55, nombre: `${letra} a X` });
  });
  d.caja(s, { x: MARGEN, y: 3.55, w: 9, h: 0.85, relleno: C.accent2, nombre: "X",
    contenido: "X  Salida del roster: absorbente, es el fin de la póliza",
    opciones: { color: C.background1, bold: true, fontSize: 18 } });
  d.pie(s, "Si una semana trae varias señales, manda la más grave: R, F, L, S. Se pasa entre S, L, F y R cada semana.");
  notas(s, "Cinco estados por semana", [
    "Cada semana con partido el jugador está en uno de cinco estados. S es disponible, sin",
    "designación. L es limitado: el reporte de lesiones lo marca como dudoso. F es fuera: el",
    "reporte dice que no juega. R es la reserva médica, que incluye la lista de lesionados. Y X es",
    "la salida del roster, por corte, retiro o paso al equipo de práctica. X es absorbente: una vez",
    "que el jugador sale, la cadena termina, y si vuelve a firmar empieza una cadena nueva. L y F",
    "salen del reporte semanal y R de las listas médicas del roster; cuando una semana tiene varias",
    "señales, manda la más grave. Es la misma estructura del modelo de incapacidad que usa la",
    "actuaría, con estados de sano, enfermo, inválido y muerto, y por eso las herramientas del",
    "curso responden directamente.",
  ]);
}

function capas() {
  const s = d.lamina("Tres capas y una prima", "Modelo");
  d.figura(s, "ecuaciones_modelo", { x: MARGEN, y: 1.15, wMax: 6.0, hMax: 3.6 });
  d.texto(s, "Supuestos", { x: 6.85, y: 1.15, w: 2.65, h: 0.3, fontSize: 16, bold: true });
  ["Markov de orden 1", "Homogénea en la temporada", "Permanencias sin memoria"].forEach((t, i) =>
    d.caja(s, { x: 6.85, y: 1.55 + i * 0.68, w: 2.65, h: 0.55, nombre: t, contenido: t,
      opciones: { fontSize: 15 } }));
  d.caja(s, { x: 6.85, y: 3.75, w: 2.65, h: 0.95, relleno: C.accent1, nombre: "conjugado",
    contenido: "Todo conjugado: sin MCMC", opciones: { color: C.background1, bold: true, fontSize: 17 } });
  notas(s, "Tres capas y una prima", [
    "El modelo tiene tres capas. M1 es la matriz de la liga por máxima verosimilitud: cuántas",
    "veces se pasó de un estado a otro entre todas las salidas del primero. M2 da a cada posición",
    "su propia matriz con una previa Dirichlet centrada en la liga; la media posterior pondera la",
    "posición y la liga con un peso que crece con los datos. M3 cuenta las lesiones de cada",
    "jugador y supone que son Poisson con una tasa propia, que a su vez es Gamma en su posición; su",
    "posterior vuelve a ser una credibilidad. La prima pura es el salario por partido por las",
    `semanas esperadas en F o R durante los ${c.Temporada} partidos. Los supuestos son tres: Markov`,
    "de orden uno, probabilidades que no cambian en la temporada y permanencias sin memoria. Los",
    "ponemos a prueba más adelante.",
  ]);
}

function m1() {
  const s = d.lamina("M1: la reserva cuesta el resto del año", "Parámetros");
  d.figura(s, "matriz_liga", { x: 0.35, y: 1.05, wMax: 5.7, hMax: 3.85 });
  d.cifra(s, { x: 6.5, y: 1.1, w: 3.0, valor: c.RegresoF, etiqueta: "semanas para volver a S desde F" });
  d.cifra(s, { x: 6.5, y: 2.65, w: 3.0, valor: c.VuelveR, etiqueta: `de quienes entran a R vuelve en ${c.Temporada} partidos` });
  d.pie(s, `Matriz de la liga con ${c.Transiciones} transiciones; primer paso sobre la cadena sin X.`);
  notas(s, "M1: la reserva cuesta el resto del año", [
    `Con las ${c.Transiciones} transiciones de entrenamiento estimamos la matriz de la liga. La`,
    "diagonal domina, como se espera en una escala semanal. Lo interesante sale del análisis de",
    `primer paso: desde limitado, volver a S, sin designación, toma en promedio ${c.RegresoL}`,
    `semanas; desde fuera, ${c.RegresoF}; y desde la reserva, ${c.RegresoR}. Ese último número hay`,
    `que leerlo con cuidado, porque solo el ${c.VuelveR} de quienes entran a la reserva vuelve en`,
    `los ${c.Temporada} partidos siguientes, lo que dura una temporada. Es decir, la reserva casi`,
    "siempre cuesta el resto del año. Además, un jugador",
    "sano llega a la reserva en algún momento de la temporada con probabilidad de",
    `${c.ReservaTemporada}, casi uno de cada cinco. La matriz fundamental da otra cifra: un jugador`,
    `sano pasa en promedio ${c.VidaRoster} semanas de partido en el roster antes de salir, unas`,
    `${c.VidaRosterTemporadas} temporadas. Hay que leerla como el ritmo de salida dentro de la`,
    "temporada, no como la duración de una carrera. Todo esto sale de la cadena, sin simular.",
  ]);
}

function m2() {
  const s = d.lamina("M2: cada posición, su frecuencia", "Parámetros");
  d.figura(s, "riesgo_semanal", { x: 0.35, y: 1.05, wMax: 5.95, hMax: 3.8 });
  d.cifra(s, { x: 6.6, y: 1.1, w: 2.9, valor: c.KappaS, etiqueta: "κ de la fila S: cada posición conserva su riesgo" });
  d.cifra(s, { x: 6.6, y: 2.65, w: 2.9, valor: c.KappaR, etiqueta: "κ de la fila R: la recuperación se parece" });
  d.pie(s, "P(S → L, F o R) en una semana, por posición, con IC90 exacto de la Dirichlet.");
  notas(s, "M2: cada posición, su frecuencia", [
    "Las posiciones se lesionan distinto, pero una matriz por posición deja filas con pocos datos.",
    "Por eso cada fila lleva una previa Dirichlet centrada en la liga, con un parámetro kappa que",
    "dice cuántas observaciones de la posición valen lo mismo que la liga. La media posterior es la",
    "fórmula de credibilidad de Bühlmann: si la posición tiene muchos datos, manda su propia",
    "matriz; si tiene pocos, manda la liga. Lo estimamos por Bayes",
    `empírico, uno por fila. En la fila de disponible kappa es ${c.KappaS}, bajo frente a los`,
    "miles de semanas de cada posición, así que cada posición conserva su propio riesgo. En las",
    `filas de lesión es mucho mayor: ${c.KappaL} en limitado, ${c.KappaF} en fuera y ${c.KappaR}`,
    "en reserva. La recuperación se parece entre posiciones y el modelo la encoge hacia la liga.",
    `En la figura, el riesgo semanal va de ${c.RiesgoMinimo} en ${GRUPO[c.RiesgoMinimoGrupo]} a`,
    `${c.RiesgoMaximo} en ${GRUPO[c.RiesgoMaximoGrupo]}: las posiciones difieren en qué tan`,
    "seguido se lesionan, no en cómo se recuperan.",
  ]);
}

function m3() {
  const s = d.lamina("M3: suerte o propensión", "Parámetros");
  d.figura(s, "credibilidad", { x: 0.35, y: 1.05, wMax: 5.95, hMax: 3.8 });
  d.cifra(s, { x: 6.6, y: 1.1, w: 2.9, valor: `${c.BMin} a ${c.BMax}`, tamano: 30,
    etiqueta: "semanas sano para que el historial pese como la posición" });
  d.cifra(s, { x: 6.6, y: 2.75, w: 2.9, valor: `${c.CVMin} a ${c.CVMax}`, tamano: 30,
    etiqueta: "variación (CV) de la tasa entre jugadores" });
  d.pie(s, "Gris: tasa cruda; azul: fragilidad posterior. Ambas relativas a su posición y topadas en 4.");
  notas(s, "M3: suerte o propensión", [
    "Dentro de una posición todavía puede haber jugadores más propensos. Contamos las lesiones de",
    "cada jugador y su exposición, las semanas que estuvo sano, y suponemos que sus lesiones son",
    "Poisson con una tasa propia, Gamma en su posición. Es el modelo de Greenwood y Yule de 1920",
    "para accidentes. La posterior es otra vez una credibilidad: el parámetro b dice a partir de",
    "cuántas semanas el historial propio pesa tanto como el de la posición, y va de",
    `${c.BMin} a ${c.BMax} semanas, de ${c.BMinTemporadas} a ${c.BMaxTemporadas} temporadas`,
    "completas sano. En la figura, los puntos grises son las tasas crudas: a la izquierda, con poca",
    "exposición, son extremas. Los azules son la fragilidad posterior, que encoge esos casos hacia",
    "uno y solo se separa cuando la exposición lo justifica. Así separamos la propensión de la mala",
    "suerte.",
  ]);
}

function aguanta() {
  const s = d.lamina("¿Aguanta Markov?", "Resultados");
  d.figura(s, "riesgo_permanencia", { x: 0.35, y: 1.05, wMax: 6.1, hMax: 3.8 });
  d.texto(s, [{ text: "Efecto de cada rechazo:", options: { bold: true, breakLine: true } },
    ...[`H1 orden 1: ${c.HUnoEfecto} nats`, `H2 homogénea: ${c.HDosEfecto} nats`,
      `H3 en F: sin memoria (p = ${c.HTresFValorP})`, `Con duración: ≤ ${c.SemiMarkovMaximo} en semanas`]
      .map((t, i, a) => ({ text: t, options: { breakLine: i < a.length - 1 } }))],
  { x: 6.75, y: 1.3, w: 2.8, h: 2.8, fontSize: 16, paraSpaceAfter: 8 });
  d.pie(s, "Riesgo de salir de cada estado según las semanas que lleva en él, contra el constante de Markov.");
  notas(s, "¿Aguanta Markov?", [
    `Ahora, ¿se sostienen los supuestos? Con ${c.Transiciones} transiciones casi todo sale`,
    "significativo, así que lo que importa es el tamaño del efecto. H1 pregunta si basta el estado",
    "actual o importa también el anterior: se rechaza, pero el estado previo aporta apenas",
    `${c.HUnoEfecto} nats por transición, casi nada. H2 pregunta si las probabilidades cambian entre`,
    `la primera y la segunda mitad de la temporada: también se rechaza, con ${c.HDosEfecto} nats,`,
    "un efecto todavía menor.",
    "H3 es la más informativa. En F no se rechaza la falta de memoria, con valor p de",
    `${c.HTresFValorP}. En la reserva se ven las estancias mínimas de la lista de lesionados y en S`,
    "una recaída al volver. La pregunta práctica es si esto cambia las cifras: recalculando con el",
    `riesgo por duración, las semanas esperadas cambian a lo más ${c.SemiMarkovMaximo}. Por eso nos`,
    "quedamos con Markov, que es más sencillo.",
  ]);
}

function propension() {
  const s = d.lamina("La propensión no es solo edad", "Resultados");
  d.figura(s, "covariables", { x: 0.35, y: 1.1, wMax: 5.95, hMax: 3.6 });
  d.cifra(s, { x: 6.6, y: 1.1, w: 2.9, valor: `${c.HSeisRechazos} de ${c.HSeisGrupos}`,
    etiqueta: "posiciones donde la propensión persiste" });
  d.cifra(s, { x: 6.6, y: 2.65, w: 2.9, valor: c.VarianzaExplicada, etiqueta: "de su varianza la explican edad y rol" });
  d.pie(s, `Riesgo semanal relativo a ${c.EdadCentro} años y a no haber jugado (M3x); banda: IC90 de Wald.`);
  notas(s, "La propensión no es solo edad", [
    "La siguiente pregunta es si existe el jugador propenso. Si todos en una posición tuvieran la",
    "misma tasa, las lesiones serían Poisson y su varianza igual a la media; en todas las",
    "posiciones es mayor, y la binomial negativa le gana a Poisson con valores p de a lo más",
    `${c.BinomialPMax}. Pero hay una objeción natural: quizá el propenso solo es mayor o juega más.`,
    "Para responderla ajustamos M3x, una regresión de Poisson con fragilidad: la tasa depende de la",
    "edad, del rol de la temporada anterior y de si es novato. Cada año de edad multiplica el",
    `riesgo por ${c.EdadEfecto}, y pasar de no jugar a jugar todas las jugadas lo sube`,
    `${c.RolPct}. Aun así, edad y rol explican solo el ${c.VarianzaExplicada} de la varianza de la`,
    `propensión, y lo que queda sigue siendo significativo en ${c.HSeisRechazos} de`,
    `${c.HSeisGrupos} posiciones. Como el rol está rezagado, ese ${c.VarianzaExplicada} es un piso.`,
  ]);
}

function primaJugador() {
  const s = d.lamina("La prima, jugador por jugador", "Resultados");
  d.figura(s, "primas_ejemplo", { x: 0.35, y: 1.2, wMax: 5.95, hMax: 3.5 });
  d.cifra(s, { x: 6.6, y: 1.1, w: 2.9, valor: `${c.PrimaMinima} a ${c.PrimaMaxima}`, tamano: 28,
    etiqueta: `jugador típico, de ${c.PrimaMinimaGrupo} a ${c.PrimaMaximaGrupo}` });
  d.cifra(s, { x: 6.6, y: 2.65, w: 2.9, valor: c.PrimaQB, etiqueta: "QB típico: los dos MVPs pagan más" });
  d.pie(s, `Prima de una temporada, comprada sano. Rombo: con recargo, el percentil ${c.PercentilRecargo} de la posterior.`);
  notas(s, "La prima, jugador por jugador", [
    "Con esto ya podemos poner precio. La póliza paga el salario de cada partido en que el jugador",
    "esté fuera o en la reserva. Para un jugador típico que la compra sano, la prima va de",
    `${c.PrimaMinima} del salario en ${GRUPO[c.PrimaMinimaGrupo]} a ${c.PrimaMaxima} en`,
    `${GRUPO[c.PrimaMaximaGrupo]}, y en mariscales de campo es de ${c.PrimaQB}. Volvamos a los dos`,
    "del inicio. La posición es la misma, así que la diferencia sale de la fragilidad:",
    `${c.LamarNombre} tiene ${c.LamarFragilidad}, más lesiones de las que esperaríamos de un`,
    `mariscal típico y con exposición suficiente para creerlo, y su prima es ${c.LamarTasa}.`,
    `${c.AllenNombre} tiene ${c.AllenFragilidad}, un poco arriba del típico, y su prima es`,
    `${c.AllenTasa}.`,
    "La barra es el intervalo al 90% y el rombo, la prima con recargo, el percentil",
    `${c.PercentilRecargo}: el precio sube donde hay menos información. Con la extensión, como`,
    `${c.LamarNombre} juega casi todas las jugadas, su edad y su rol multiplican su riesgo por`,
    `${c.LamarRiesgoMtresx}, pero su propensión sigue en ${c.LamarPropensionMtresx} y su prima sube a`,
    `${c.LamarTasaMtresx}.`,
  ]);
}

function prediccion() {
  const s = d.lamina("Predice mejor que el promedio", "Resultados");
  d.figura(s, "calibracion", { x: 0.6, y: 1.05, wMax: 4.6, hMax: 3.8 });
  d.cifra(s, { x: 5.9, y: 1.1, w: 3.6, valor: c.MejoraMaePct, etiqueta: "menos error en semanas perdidas que el % de juegos jugados" });
  d.cifra(s, { x: 5.9, y: 2.65, w: 3.6, valor: c.SesgoMcero, etiqueta: "sesgo del % de juegos jugados, semanas por temporada" });
  d.pie(s, `2024 y 2025, fuera de muestra: error de ${c.MaeMcero} a ${c.MaeModelo} semanas (IC90 de la mejora: ${c.MejoraMaeInf} a ${c.MejoraMaeSup}).`);
  notas(s, "Predice mejor que el promedio", [
    "Falta saber si todo esto predice mejor. Entrenamos hasta 2023 y evaluamos en 2024 y 2025, que",
    "el ajuste nunca vio. La métrica que más importa para el seguro es el error en las semanas",
    "perdidas de una temporada completa. Con el porcentaje de juegos jugados, el error absoluto",
    `medio es de ${c.MaeMcero} semanas; con M2 más M3 baja a ${c.MaeModelo}. Es una mejora de`,
    `${c.MejoraMae} semanas, ${c.MejoraMaePct} menos error, con un intervalo bootstrap por jugador`,
    `de ${c.MejoraMaeInf} a ${c.MejoraMaeSup}. Además, el porcentaje subestima las semanas`,
    `perdidas: su sesgo es de ${c.SesgoMcero} semanas por temporada, y el modelo casi no tiene`,
    "sesgo. En la calibración, M2 más M3 sigue la diagonal, mientras que el porcentaje promete más",
    `de lo que hay: donde predice ${c.CalibracionPredicho} de disponibilidad, se observa`,
    `${c.CalibracionObservado}. La fragilidad también aporta: frente a M2, baja el error`,
    `${c.MejoraFragilidad} semanas, poco en promedio pero con un intervalo que excluye el cero,`,
    "porque la mayoría de los jugadores es promedio y la fragilidad pesa en los extremos. Con",
    `edad y rol, M3x da prácticamente el mismo error, ${c.MaeMtresx} semanas.`,
  ]);
}

function hallazgo() {
  const s = d.lamina("El hallazgo", "Conclusión");
  [
    [`${c.HSeisRechazos} de ${c.HSeisGrupos}`, "posiciones con propensión después de edad y rol"],
    [c.VarianzaExplicada, "de la propensión la explican edad y rol"],
    [`${c.RazonMvp}×`, `más cara la prima de ${c.LamarNombre} que la de ${c.AllenNombre}`],
  ].forEach(([valor, etiqueta], i) => d.cifra(s, { x: MARGEN + i * 3.1, y: 1.15, w: 2.8, valor, etiqueta }));
  d.caja(s, { x: MARGEN, y: 3.45, w: 9, h: 0.95, relleno: C.accent2, nombre: "hallazgo",
    contenido: "La propensión a lesionarse es real, persiste y se puede cobrar.",
    opciones: { color: C.background1, bold: true, fontSize: 22, align: "center" } });
  notas(s, "El hallazgo", [
    "Este es el hallazgo del proyecto. La propensión a lesionarse es real: aparece en las",
    `${c.HSeisGrupos} posiciones, sobrevive a controlar la edad y el rol, que explican solo el`,
    `${c.VarianzaExplicada} de su variación, y no es ruido de pocas semanas, porque la credibilidad`,
    "ya descuenta la mala suerte. Y se puede cobrar: dos MVPs de la misma posición tienen",
    `primas que difieren ${c.RazonMvp} veces en proporción al salario, y esa diferencia sale de`,
    "su historial, con su incertidumbre. Lo que hoy es una etiqueta subjetiva, injury prone, se",
    `vuelve una cantidad que se estima, se valida fuera de muestra con ${c.MejoraMaePct} menos error`,
    "que el porcentaje de juegos jugados y se tarifica. Para quien firma un contrato o vende un",
    "seguro, eso cambia la conversación: ya no se discute si un jugador es frágil, sino cuánto,",
    "con qué certeza y cuánto cuesta cubrirlo.",
  ]);
}

function conclusiones() {
  const s = d.lamina("Conclusiones", "Conclusión");
  [
    "La propensión a lesionarse es real y persiste después de la edad y el rol.",
    `Cada jugador tiene su prima: el salario de las semanas que se espera que pierda, con ${c.MejoraMaePct} menos error que el promedio.`,
    "Límite: son reportes, no diagnósticos. Siguiente: que salir de la reserva dependa de cuánto lleva ahí (semi-Markov).",
  ].forEach((p, i) => d.numerado(s, { y: 1.25 + i * 1.0, numero: i + 1, contenido: p }));
  d.gracias(s);
  notas(s, "Conclusiones", [
    "Para cerrar, tres ideas. Primera: la propensión a lesionarse existe y persiste después de la",
    "edad y el rol. Segunda: cada jugador tiene su prima. La cadena calcula cuántas de las",
    `${c.Temporada} semanas se espera que pase fuera o en la reserva, que son las que cubre el`,
    "seguro, y la prima es su salario de esas semanas. Por eso la prima de",
    `${c.LamarNombre}, ${c.LamarTasa}, quiere decir que se espera que pase fuera o en la reserva`,
    `el ${c.LamarTasa} de sus partidos. Esas semanas el modelo las predice con`,
    `${c.MejoraMaePct} menos error que el porcentaje de juegos jugados. Tercera, los límites: son`,
    "reportes de los equipos y no diagnósticos, y la reserva tiene una estancia mínima que Markov no",
    "ve, porque supone que la probabilidad de salir no depende de cuánto lleva el jugador ahí. Eso",
    `cambia las cifras a lo más ${c.SemiMarkovMaximo}; el siguiente paso es un modelo semi-Markov,`,
    "donde sí depende. Gracias.",
  ]);
}

// Respaldo: no cuenta en el tiempo ni va al discurso.

// Tabla de respaldo: encabezado en gris y filas de tablas.json, con los mismos anchos.
function tablaRespaldo(s, encabezados, filas, { y = 1.1, colW, rowH = 0.32, fontSize = 12 }) {
  d.tabla(s, [encabezados], { y, colW, rowH, nombre: "encabezado",
    estilos: encabezados.map(() => ({ bold: true, color: C.accent5, fontSize })) });
  d.tabla(s, filas, { y: y + rowH, colW, rowH, estilos: encabezados.map(() => ({ fontSize })) });
  return y + rowH * (filas.length + 1);
}

function respaldoLimitaciones() {
  const s = d.lamina("Respaldo: limitaciones", "Respaldo");
  d.texto(s, [
    `Datos: reportes de los equipos, no diagnósticos. De 2017 a 2019 toda reserva cuenta como lesión (${c.ReservaNoMedicaMin} a ${c.ReservaNoMedicaMax} no lo son).`,
    "Exposición: en semanas, no en jugadas; M3x controla el rol previo, no la carga de cada semana.",
    `Modelo: la reserva tiene estancias mínimas; un semi-Markov sería más fiel (cambio ≤ ${c.SemiMarkovMaximo}).`,
    "Salida: X junta cortes, retiros y practice squad; el seguro no los cubre.",
  ].map((t, i, a) => ({ text: t, options: { bullet: true, breakLine: i < a.length - 1 } })),
  { x: MARGEN, y: 1.2, w: 9, h: 3.5, fontSize: 17, paraSpaceAfter: 10 });
  notas(s, "Respaldo: limitaciones", ["En orden de importancia; las mismas del documento, sección 6."], { respaldo: true });
}

function respaldoDerivaciones() {
  const s = d.lamina("Respaldo: derivaciones", "Respaldo");
  d.figura(s, "ecuaciones_respaldo", { x: MARGEN, y: 1.1, wMax: 9, hMax: 3.8 });
  notas(s, "Respaldo: derivaciones", ["Primer paso, matriz fundamental y conjugados; detalle en el apéndice A."], { respaldo: true });
}

function respaldoPrimaPosicion() {
  const s = d.lamina("Respaldo: prima por posición", "Respaldo");
  d.figura(s, "prima_posicion", { x: 0.35, y: 1.05, wMax: 5.95, hMax: 3.8 });
  d.cifra(s, { x: 6.6, y: 1.1, w: 2.9, valor: c.PrimaQB, etiqueta: "QB típico, comprado sano" });
  d.pie(s, "Prima pura de una temporada como % del salario, media e IC90 de la posterior.");
  notas(s, "Respaldo: prima por posición", ["Si preguntan por una posición en particular."], { respaldo: true });
}

function respaldoPrimas() {
  const s = d.lamina("Respaldo: primas de los ejemplos", "Respaldo");
  const fin = tablaRespaldo(s, ["Perfil", "Jugador", "Salario", "Fragilidad", "Semanas", "Pura", "Recargo", "% salario"],
    tablas.primas, { colW: [1.55, 1.95, 0.8, 1.0, 0.95, 0.7, 0.9, 1.15], fontSize: 11 });
  tablaRespaldo(s, ["Jugador", "Frag. M3", "Propensión", "Edad y rol", "Frag. M3x", "Prima M3", "Prima M3x"],
    tablas.m3x_primas, { y: fin + 0.3, colW: [2.4, 1.0, 1.1, 1.1, 1.1, 1.1, 1.2], fontSize: 11 });
  d.pie(s, "Millones de dólares; semanas cubiertas en F o R. M3x con la edad de 2024 y el rol de 2023.");
  notas(s, "Respaldo: primas de los ejemplos", ["Regla fija: estrella más frágil, estrella más durable, QB y RB mejor pagados."], { respaldo: true });
}

function respaldoMvps() {
  const s = d.lamina("Respaldo: los dos MVPs", "Respaldo");
  const fin = tablaRespaldo(s, ["Jugador", "Salario", "Fragilidad", "Semanas", "Pura", "Recargo", "% salario"],
    tablas.primas_mvp, { colW: [2.4, 0.95, 1.1, 1.05, 0.95, 1.1, 1.45], fontSize: 11 });
  tablaRespaldo(s, ["Jugador", "Frag. M3", "Propensión", "Edad y rol", "Frag. M3x", "Prima M3", "Prima M3x"],
    tablas.m3x_primas_mvp, { y: fin + 0.3, colW: [2.4, 1.0, 1.1, 1.1, 1.1, 1.1, 1.2], fontSize: 11 });
  d.pie(s, "Millones de dólares; semanas en F o R; M3x con la edad de 2024 y el rol de 2023.");
  notas(s, "Respaldo: los dos MVPs", ["Los elegí para la plática, no por la regla fija; mismo método que los ejemplos."],
    { respaldo: true });
}

function respaldoH6() {
  const s = d.lamina("Respaldo: H6 por posición", "Respaldo");
  tablaRespaldo(s, ["Grupo", "Jugadores", "CV sin edad ni rol", "CV con edad y rol", "Var. explicada", "RV a = ∞", "Valor p"],
    tablas.m3x_propension, { colW: [0.8, 1.15, 1.65, 1.65, 1.4, 1.1, 1.25], rowH: 0.33, fontSize: 12 });
  d.pie(s, "Valor p con la mezcla de Self y Liang (1987), porque a = ∞ está en la frontera.");
  notas(s, "Respaldo: H6 por posición", ["La propensión persiste en todas las posiciones."], { respaldo: true });
}

function respaldoValidacion() {
  const s = d.lamina("Respaldo: validación", "Respaldo");
  const fin = tablaRespaldo(s, ["Modelo", "Log score", "Brier", "MAE de temporada", "Sesgo"],
    tablas.validacion, { colW: [2.2, 1.6, 1.6, 2.0, 1.6], rowH: 0.26, fontSize: 11 });
  tablaRespaldo(s, ["Comparación", "Mejora", "IC90 bootstrap"], tablas.validacion_h5,
    { y: fin + 0.2, colW: [4.4, 1.6, 3.0], rowH: 0.26, fontSize: 11 });
  d.pie(s, "2024 y 2025, entre jugadores que siguen en el roster; el bootstrap remuestrea jugadores.");
  notas(s, "Respaldo: validación", ["El log score de M0 depende del piso numérico; la conclusión se apoya en Brier y MAE."], { respaldo: true });
}

function respaldoAbsorcion() {
  const s = d.lamina("Respaldo: absorción por posición", "Respaldo");
  tablaRespaldo(s, ["Grupo", "Desde L", "Desde F", "Desde R", "Vuelve de R", "Llega a R", "En el roster"],
    tablas.analisis_cadena, { colW: [1.1, 0.85, 0.85, 0.85, 1.15, 2.25, 1.95], rowH: 0.3, fontSize: 11 });
  d.pie(s, `Semanas hasta volver a S (primer paso), probabilidades en ${c.Temporada} partidos y semanas en el roster.`);
  notas(s, "Respaldo: absorción por posición", ["Intervalos al 90% de la posterior de M2."], { respaldo: true });
}

function escribirDiscurso() {
  const palabras = (t) => t.split(/\s+/).filter((p) => /[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]/.test(p)).length;
  const total = discurso.reduce((n, l) => n + palabras(l.texto), 0);
  const partes = [
    "# Discurso de la presentación",
    "",
    "Generado por `presentacion.js` con las notas de cada lámina; no se edita a mano. Las cifras",
    "salen de `resultados/tablas/cifras.json`. Los minutos son a 125 palabras por minuto.",
    "",
    `Total: ${total} palabras, ${(total / PALABRAS_POR_MINUTO).toFixed(1)} minutos.`,
    ...discurso.flatMap((l, i) => ["", `## ${i + 1}. ${l.titulo} (${palabras(l.texto)} palabras, ` +
      `${(palabras(l.texto) / PALABRAS_POR_MINUTO).toFixed(2)} min)`, "", l.texto]),
  ];
  fs.writeFileSync(path.join(__dirname, "discurso.md"), partes.join("\n") + "\n");
}

[portada, dosMvps, hoyYPropuesta, datos, traduccion, estados, capas, m1, m2, m3, aguanta,
  propension, primaJugador, prediccion, hallazgo, conclusiones, respaldoPrimas, respaldoMvps, respaldoValidacion,
  respaldoAbsorcion, respaldoLimitaciones, respaldoDerivaciones, respaldoPrimaPosicion, respaldoH6].forEach((f) => f());

escribirDiscurso();
d.guardar(path.join(__dirname, "presentacion.pptx")).catch((err) => {
  console.error(err);
  process.exit(1);
});
