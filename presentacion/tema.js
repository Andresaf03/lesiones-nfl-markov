// tema.js — Tema, layouts y piezas del estilo de presentación (pptxgenjs → .pptx para Google Slides).
//
// Se copia a la carpeta del deck junto con pptxgenjs instalado. Ver ejemplo.js para cada patrón.
// Diagramas y tablas son formas nativas, editables en Slides; las figuras se insertan a su tamaño
// natural para que el texto quede al tamaño con que se dibujó.

"use strict";

const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const JSZip = require(require.resolve("jszip", { paths: [require.resolve("pptxgenjs")] }));

const FUENTE_TITULOS = "Lora";
const FUENTE_CUERPO = "Source Sans 3";
const COLORES = {
  dk1: "000000", lt1: "FFFFFF", dk2: "404040", lt2: "FAFAFA",
  accent1: "0B5FFF", accent2: "0A2A66", accent3: "6F9BFF", accent4: "A9C4FF",
  accent5: "595959", accent6: "EEF3FF", hlink: "0B5FFF", folHlink: "0A2A66",
};
const LINEA_TABLA = "D6E3FF";

const ANCHO = 10; // 10" × 5.625": el tamaño nativo de Google Slides
const ALTO = 5.625;
const MARGEN = 0.5;
const SUBRAYADO = { x: 0.39, y: 0.86, w: 2.76, h: 0.055 };
const FRANJA_Y = 5.35;
const SIN_LINEA = { type: "none" };

function definirLayouts(pres, C) {
  pres.defineSlideMaster({
    title: "PORTADA",
    background: { color: C.background2 },
    objects: [
      { rect: { x: 0.8, y: 2.62, w: 8.4, h: 0.12, fill: { color: C.accent1 }, line: SIN_LINEA } },
      { placeholder: { options: { name: "titulo", type: "title", x: MARGEN, y: 1.35, w: 9, h: 1.15,
        fontSize: 48, bold: true, color: C.text1, align: "center", valign: "bottom", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "subtitulo", type: "body", x: MARGEN, y: 2.9, w: 9, h: 0.9,
        fontFace: FUENTE_CUERPO, fontSize: 22, color: C.accent5, align: "center", valign: "top", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "autor", type: "body", x: 1.0, y: 4.15, w: 8, h: 0.7,
        fontFace: FUENTE_CUERPO, fontSize: 16, color: C.accent5, align: "center", valign: "top", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "TITULO",
    background: { color: C.background2 },
    objects: [
      { rect: { ...SUBRAYADO, fill: { color: C.accent1 }, line: SIN_LINEA } },
      { rect: { x: 0, y: FRANJA_Y, w: ANCHO, h: ALTO - FRANJA_Y, fill: { color: C.accent1 }, line: SIN_LINEA } },
      { placeholder: { options: { name: "titulo", type: "title", x: MARGEN, y: 0.2, w: 9, h: 0.64,
        fontSize: 30, bold: true, color: C.text1, align: "left", valign: "bottom", margin: 0 }, text: "" } },
    ],
    slideNumber: { x: 9.0, y: FRANJA_Y + 0.02, w: 0.75, h: 0.24, fontSize: 10, color: C.background1,
      align: "right", valign: "middle" },
  });
}

function contarPalabras(t) {
  return t.split(/\s+/).filter((p) => /[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]/.test(p)).length;
}

// pptxgenjs escribe la paleta de Office en el tema; aquí se reemplaza por la del estilo para que
// los colores de esquema (C.accent1, …) resuelvan al azul y la tinta también en Slides.
async function aplicarTema(archivo, nombreTema) {
  const zip = await JSZip.loadAsync(fs.readFileSync(archivo));
  const parte = "ppt/theme/theme1.xml";
  const esquema = `<a:clrScheme name="${nombreTema}">` +
    Object.entries(COLORES).map(([k, v]) => `<a:${k}><a:srgbClr val="${v}"/></a:${k}>`).join("") +
    "</a:clrScheme>";
  const xml = await zip.file(parte).async("string");
  const nuevo = xml.replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, () => esquema);
  if (!nuevo.includes(esquema)) throw new Error(`${parte} no tiene <a:clrScheme>`);
  zip.file(parte, nuevo);
  fs.writeFileSync(archivo, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

// `minutos` fija el tope de las notas de la exposición (125 palabras por minuto); el respaldo no
// cuenta. `guardar` falla si se pasa.
function crearDeck({ titulo, autor, figuras, minutos = null, dpi = 200, nombreTema = "Estilo de presentacion" }) {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.author = autor;
  pres.title = titulo;
  pres.theme = { headFontFace: FUENTE_TITULOS, bodyFontFace: FUENTE_CUERPO };
  const C = pres.SchemeColor;
  definirLayouts(pres, C);
  const conteo = [];
  const secciones = new Set();

  function seccion(nombre) {
    if (nombre && !secciones.has(nombre)) {
      pres.addSection({ title: nombre });
      secciones.add(nombre);
    }
    return nombre;
  }

  function portada({ titulo: t, subtitulo, lineas, nombreSeccion }) {
    const s = pres.addSlide({ masterName: "PORTADA", sectionTitle: seccion(nombreSeccion) });
    s.addText(t, { placeholder: "titulo" });
    s.addText(subtitulo, { placeholder: "subtitulo" });
    s.addText(lineas.map((l, i) => ({ text: l, options: { breakLine: i < lineas.length - 1 } })),
      { placeholder: "autor" });
    return s;
  }

  function lamina(t, nombreSeccion) {
    const s = pres.addSlide({ masterName: "TITULO", sectionTitle: seccion(nombreSeccion) });
    s.addText(t, { placeholder: "titulo" });
    return s;
  }

  // La fuente del cuerpo va explícita en cada texto: Slides y PowerPoint resuelven la del tema,
  // pero LibreOffice (el render de revisión) no, y sustituye por la de los títulos.
  function texto(slide, contenido, opciones) {
    slide.addText(contenido, { fontFace: FUENTE_CUERPO, fontSize: 17, color: C.text1, margin: 0,
      valign: "top", isTextBox: true, ...opciones });
  }

  // Cifra grande en azul con su etiqueta debajo.
  function cifra(slide, { x, y, w, valor, etiqueta, tamano = 36, alto = 0.75, altoEtiqueta = 0.62 }) {
    texto(slide, valor, { x, y, w, h: alto, fontSize: tamano, bold: true, color: C.accent1,
      valign: "bottom", objectName: `cifra ${valor}` });
    texto(slide, etiqueta, { x, y: y + alto + 0.05, w, h: altoEtiqueta, fontSize: 15,
      objectName: `etiqueta ${valor}` });
  }

  // Fuente o aclaración en gris, sobre la franja.
  function pie(slide, contenido, y = 4.95, h = 0.3) {
    texto(slide, contenido, { x: MARGEN, y, w: 9, h, fontSize: 11, color: C.accent5,
      valign: "middle", objectName: "nota al pie" });
  }

  // Caja con relleno y texto dentro: tarjeta, chip o franja de conclusión.
  function caja(slide, { x, y, w, h, relleno = C.accent6, contenido, opciones = {}, nombre }) {
    slide.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: relleno }, line: SIN_LINEA,
      objectName: `caja ${nombre}` });
    texto(slide, contenido, { x: x + 0.15, y, w: w - 0.3, h, valign: "middle",
      objectName: `texto ${nombre}`, ...opciones });
  }

  function flecha(slide, { x1, y1, x2, y2, nombre }) {
    slide.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1),
      h: Math.max(Math.abs(y2 - y1), 0.001), flipV: y2 < y1,
      line: { color: C.accent5, width: 1.5, endArrowType: "triangle" }, objectName: `flecha ${nombre}` });
  }

  // Número grande en Lora con su texto: conclusiones y listas ordenadas.
  function numerado(slide, { x = MARGEN, y, w = 9, numero, contenido, tamano = 20 }) {
    texto(slide, String(numero), { x, y, w: 0.55, h: 0.7, fontFace: FUENTE_TITULOS, fontSize: 32,
      bold: true, color: C.accent1, objectName: `numero ${numero}` });
    texto(slide, contenido, { x: x + 0.6, y: y + 0.07, w: w - 0.6, h: 0.7, fontSize: tamano,
      objectName: `punto ${numero}` });
  }

  // Tabla sin rejilla: solo una línea azul clara bajo cada fila. `estilos` va por columna.
  function tabla(slide, filas, { x = MARGEN, y = 1.2, w = 9, colW, rowH = 0.8, estilos = [], nombre = "tabla" }) {
    const borde = [SIN_LINEA, SIN_LINEA, { pt: 1, color: LINEA_TABLA }, SIN_LINEA];
    const celdas = filas.map((fila) => fila.map((t, j) => ({ text: t, options: { valign: "middle",
      margin: [0, 0.12, 0, 0.12], border: borde, color: C.text1, fontSize: 19, ...estilos[j] } })));
    slide.addTable(celdas, { x, y, w, colW, rowH, fontFace: FUENTE_CUERPO, objectName: nombre });
  }

  function gracias(slide) {
    texto(slide, "Gracias", { x: MARGEN, y: 4.45, w: 9, h: 0.55, fontFace: FUENTE_TITULOS, fontSize: 24,
      bold: true, color: C.accent1, align: "right", valign: "middle", objectName: "gracias" });
  }

  // Figura a su tamaño natural, reducida solo si no cabe. Devuelve sus bordes derecho e inferior.
  function figura(slide, nombre, { x, y, wMax = 9, hMax = 3.75 }) {
    const archivo = path.join(figuras, `${nombre}.png`);
    const b = fs.readFileSync(archivo);
    const natural = { w: b.readUInt32BE(16) / dpi, h: b.readUInt32BE(20) / dpi };
    const escala = Math.min(1, wMax / natural.w, hMax / natural.h);
    const w = natural.w * escala;
    const h = natural.h * escala;
    slide.addImage({ path: archivo, x, y, w, h, objectName: nombre, altText: nombre });
    return { derecha: x + w, abajo: y + h };
  }

  function notas(slide, tituloNota, partes, { respaldo = false } = {}) {
    const t = partes.join(" ");
    slide.addNotes(t);
    conteo.push({ titulo: tituloNota, palabras: contarPalabras(t), respaldo });
  }

  function reportarNotas() {
    conteo.forEach((n, i) => console.log(
      `${String(i + 1).padStart(2)}  ${String(n.palabras).padStart(4)}  ${n.respaldo ? "(respaldo) " : ""}${n.titulo}`));
    const total = conteo.filter((n) => !n.respaldo).reduce((a, n) => a + n.palabras, 0);
    console.log(`notas de la exposición: ${total} palabras`);
    if (minutos !== null && total > minutos * 125) {
      throw new Error(`las notas pasan de ${minutos * 125} palabras (${minutos} min): recorta`);
    }
  }

  async function guardar(salida) {
    reportarNotas();
    await pres.writeFile({ fileName: salida });
    await aplicarTema(salida, nombreTema);
    console.log(`deck en ${salida}`);
  }

  return { pres, C, MARGEN, portada, lamina, texto, cifra, pie, caja, flecha, numerado, tabla, gracias,
    figura, notas, guardar };
}

module.exports = { crearDeck };
