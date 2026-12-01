# Especificaciones del proyecto

Proyecto final de **Procesos Estocásticos** (ITAM, otoño 2026, prof. Mario Cooper). Modalidad individual. Entrega aproximada: dos semanas a partir del 28 de octubre de 2026 (fecha exacta por confirmar).

## Principios

Cada etapa se revisa contra estas seis preguntas antes de su commit (ver el ciclo en `PLAN.md`).

| Principio | Pregunta de revisión |
|---|---|
| Resolver el problema | ¿Esta pieza acerca la respuesta a la pregunta del proyecto, o es adorno? |
| Sentido | ¿Cada número se lee en semanas, probabilidades o pesos, con una interpretación clara? |
| Lógica | ¿Los supuestos están escritos y, cuando se puede, probados (H1 a H6)? |
| Poder | ¿El resultado sirve para decidir algo (roster, contrato, seguro) mejor que el porcentaje de juegos jugados? |
| Sencillez | ¿Es lo mínimo que responde? Conjugados antes que MCMC, Markov antes que semi-Markov. |
| Explicabilidad | ¿Se explica en una frase a alguien que no ve fútbol americano? |

## 1. Entregables

| # | Entregable | Dónde vive | Formato |
|---|---|---|---|
| 1 | Código | `codigo/` | Python 3.12 + uv; corre de cero con `make todo` |
| 2 | Texto | `documento/` | LaTeX (LuaLaTeX + biber), PDF en `documento/build/main.pdf` |
| 3 | Presentación | `presentacion/` | `.pptx` con `/estilo-presentacion` (pptxgenjs) para Google Slides, 20 minutos, guion en `presentacion/guion.md` |

### 1.1 Código

- Reproducible desde cero: `make instalar` y después `make todo` regeneran datos, modelos, figuras, tablas y ambos PDF.
- Modular: la matemática genérica (`nucleo/`) no sabe nada de la NFL; la aplicación (`lesiones/`) la usa.
- Ninguna cifra se escribe a mano en LaTeX: las tablas salen como `.tex` en `resultados/tablas/` y las figuras como PDF en `resultados/figuras/`.
- Semilla fija en `config.py` para todo lo que muestree.

### 1.2 Texto (las seis secciones pedidas en clase)

| Sección | Archivo | Qué debe contener |
|---|---|---|
| i. Descripción del problema | `secciones/01_problema.tex` | Qué se quiere resolver, por qué importa, cómo se hace hoy y qué le falta |
| ii. Hipótesis | `secciones/02_hipotesis.tex` | H1 a H5 (abajo) y H6 de la v2 (sección 11), cada una con la prueba que la contrasta |
| iii. Fuentes de información | `secciones/03_fuentes.tex` | nflverse: cobertura, variables, limpieza, definición de estados |
| iv. Modelos disponibles | `secciones/04_modelos_disponibles.tex` | Revisión de alternativas (logística, supervivencia, ML, conteos, multiestado) y por qué no bastan |
| v. Modelos a implementar | `secciones/05_modelos_implementados.tex` | M0 a M3 y la extensión M3x de la v2, derivaciones, resultados y validación |
| vi. Propuesta y conclusiones | `secciones/06_propuesta_conclusiones.tex` | Propuesta concreta (tabla de primas, regla de decisión), limitaciones y trabajo futuro |

Extensión objetivo: de 10 a 15 páginas más apéndice con derivaciones y tablas complementarias.

### 1.3 Presentación

- 20 minutos, de 14 a 16 láminas, con el tiempo de cada lámina anotado en `guion.md`.
- Orden de las notas del profesor: problema, solución, modelo, parámetros, resultado e información (cómo se plasma lo estocástico en otro campo), y sobre todo la conclusión, el hallazgo.
- Estilo de `/estilo-presentacion`; las notas de cada lámina son el discurso y sus cifras salen de `resultados/tablas/cifras.json`.
- Debe poder entenderla alguien que no ve fútbol americano: el ejemplo de jugador se explica en una lámina.
- Ensayo cronometrado al menos una vez antes de la entrega.

## 2. Proyecto elegido

**Lesiones en la NFL como modelo multiestado actuarial.**

**Pregunta.** ¿Cuántas semanas podemos esperar que un jugador esté disponible durante el resto de la temporada y cuánto costaría asegurar su salario contra lesión?

**Cómo se hace hoy.** Equipos y medios usan el porcentaje de juegos jugados y la etiqueta *injury prone*. Ese número no distingue entre mala suerte y propensión real, no dice nada sobre el estado actual del jugador y con pocas temporadas es muy ruidoso.

**Qué proponemos.** Modelar la disponibilidad semanal como una cadena de Markov con los estados de un modelo actuarial de incapacidad (sano, limitado, fuera, reserva por lesión, salida). La incertidumbre se maneja con credibilidad bayesiana por posición y con una fragilidad Poisson-Gamma por jugador. Las preguntas de negocio (semanas esperadas, prima de un seguro) se responden con la teoría de cadenas absorbentes vista en clase.

**Por qué este y no otro.** Cubre a fondo los dos temas de mayor peso (Markov y Poisson), incorpora bayesiana y la cadena actuarial vista en clase, usa datos chicos que ya conocemos (nflverse) y no es finanzas. La comparación completa con las otras opciones está en [`docs/opciones.md`](docs/opciones.md).

**Diferencia con la tesis.** La tesis estudia la selección de receptor en pases con datos de *tracking*. Este proyecto no usa *tracking* ni jugadas: solo reportes semanales de lesiones y *rosters*.

## 3. Datos

| Fuente | Función de `nflreadpy` | Cobertura | Uso |
|---|---|---|---|
| Reportes de lesiones | `load_injuries` | 2009 en adelante | Designación semanal (Questionable, Doubtful, Out) |
| *Rosters* semanales | `load_rosters_weekly` | 2002 en adelante | Estatus del roster (activo, reserva, cortado) y posición |
| Contratos | `load_contracts` | OverTheCap | Salario anual promedio para la prima |
| Calendario | `load_schedules` | 1999 en adelante | Semanas con partido por equipo (el paso de la cadena); se agrega en E1.3 |

- Muestra: temporadas regulares de 2017 a 2019 y de 2021 a 2025. Se entrena con 2017–2019 y 2021–2023 y se prueba con 2024 y 2025. Quedan fuera:
  - antes de 2016, porque cambian Probable, las filas de descanso y los códigos;
  - 2016, porque su semana 1 viene inflada;
  - 2020, porque no tiene subcódigos de reserva hasta la semana 8.

  La justificación está en [`docs/estados.md`](docs/estados.md).
- La descarga real fue de 15 MB.

**Estados por jugador-semana.** La regla completa y su evidencia están en [`docs/estados.md`](docs/estados.md). En resumen, si hay varias señales en la misma semana, manda la primera fila de la tabla:

| Estado | Significado | Regla |
|---|---|---|
| R | Reserva por lesión | RES (2017 a 2019), PUP o RSN; desde 2021, RES con subcódigo R01, R48, R04 o R05 |
| F | Fuera | Out en el reporte de lesiones |
| L | Limitado | Questionable o Doubtful |
| S | Disponible | ACT o INA sin designación |
| X | Salida (absorbente) | Sale del roster: no aparece, o aparece como cortado, retirado o en *practice squad* |

- Las semanas de descanso se saltan.
- La cadena se censura al fin de temporada y ante ausencias no médicas (suspensión, COVID, exento).
- Si el jugador vuelve a firmar después de salir, empieza una cadena nueva.

## 4. Hipótesis

| Id | Hipótesis | Prueba |
|---|---|---|
| H1 | La disponibilidad es Markov de orden 1 | Razón de verosimilitud orden 1 contra orden 2 (Anderson y Goodman, 1957) |
| H2 | La cadena es homogénea en el tiempo | Primera contra segunda mitad de temporada, razón de verosimilitud por fila |
| H3 | Los tiempos de permanencia no tienen memoria | Riesgo de salida por duración contra riesgo constante en S, L, F y R, con censura |
| H4 | Existe propensión individual a lesionarse | Sobredispersión de lesiones por jugador; Poisson contra binomial negativa |
| H5 | El modelo propuesto predice mejor que el porcentaje de juegos jugados | *Log score* de transiciones y MAE de semanas perdidas en 2024 y 2025 |

Un rechazo también sirve: si H3 falla (por ejemplo, por los mínimos de semanas en IR), es un hallazgo y abre la extensión semi-Markov.

## 5. Modelos

| Id | Modelo | Papel |
|---|---|---|
| M0 | Porcentaje histórico de semanas disponibles del jugador | Lo que se hace hoy; línea base |
| M1 | Cadena de Markov homogénea agrupada, estimada por máxima verosimilitud | Referencia sin incertidumbre |
| M2 | Cadena bayesiana por posición: cada fila con Dirichlet(κ·p_liga + n_pos) | Credibilidad: posiciones con pocos datos se acercan a la liga |
| M3 | Fragilidad: lesiones N_i ~ Poisson(λ_i·e_i), con λ_i ~ Gamma(a_pos, b_pos) | Propensión individual, posterior conjugado |

Todos los posteriores son conjugados, así que no hace falta MCMC ni Stan.

**Salidas.**

- Semanas esperadas disponibles en las próximas h semanas desde el estado i: suma de P^k[i, {S, L}] para k de 1 a h.
- Tiempo esperado de regreso de F a S, por análisis de primer paso.
- Probabilidad de llegar a R antes de que termine la temporada.
- "Esperanza de vida en la liga" por posición: matriz fundamental N = (I − Q)^(-1).
- Prima pura de un seguro que paga salario/17 por cada semana en F o R, con su distribución posterior y un recargo por percentil.

## 6. Alcance

**Mínimo obligatorio (MVP):** M0 a M3, H1 a H5, tabla de primas para 3 o 4 jugadores de ejemplo, documento y presentación completos.

**Extensiones (solo si sobra tiempo):**

1. Semi-Markov: permanencias con distribución discreta no geométrica (si H3 se rechaza).
2. Covariables simples por fila: edad o semana de temporada. Se hace como v2 con edad y rol (sección 11).
3. Prima por la duración del contrato (varias temporadas, con descuento).
4. Comparación con un modelo de supervivencia (Kaplan-Meier al tiempo de primera lesión).

## 7. Criterios de aceptación

- [x] `make todo` corre de cero sin intervención y sin errores. Se verificó en E6.2 y otra vez en E7.7 con los datos crudos ya descargados, y las figuras, tablas y macros de `resultados/` salieron idénticas byte a byte.
- [x] Cada hipótesis H1 a H6 tiene estadístico, valor p o intervalo y una frase de interpretación.
- [x] Toda cifra del documento y de las láminas viene de `resultados/`. Solo quedan a mano definiciones, como el orden de la cadena, los años de la muestra o el nivel del 90%.
- [x] El documento tiene las seis secciones pedidas, en ese orden, en 15 páginas más apéndice.
- [x] La presentación tiene 16 láminas (más 8 de respaldo) y el guion suma 19.8 minutos, con margen hasta 20.
- [ ] La presentación dura entre 18 y 20 minutos en ensayo. Las notas de `presentacion/discurso.md` dan 18.5 minutos a 125 palabras por minuto y 19.8 con las transiciones (E7.14); falta el ensayo en voz alta de Andrés.
- [x] Las limitaciones están escritas sin maquillaje (datos de reportes, no diagnósticos médicos).

## 8. No objetivos

- No predecir lesiones para decisiones médicas ni hacer afirmaciones causales.
- No usar *machine learning* de caja negra: el punto es la cadena interpretable.
- No usar MCMC donde basta un conjugado.
- No escribir números a mano.
- No reciclar material de la tesis.

## 9. Restricciones técnicas

- Python 3.12, uv, Polars, Parquet, NumPy y SciPy, Matplotlib. Sin pandas salvo que una librería lo exija.
- LaTeX con TinyTeX para el documento: LuaLaTeX y biber.
- Láminas: Node 22 con pptxgenjs, LibreOffice para el PDF y las fuentes Lora y Source Sans 3.
- Mac con 8 GB de RAM: todo cabe en memoria con holgura.

## 10. Decisiones abiertas

| Decisión | Cuándo se cierra |
|---|---|
| Fecha exacta de entrega | Al confirmarla con el profesor |
| ~~Se entrega v1.0 o v2~~ | Cerrada: la v2 cumplió el criterio de la sección 11 en E7.7 y se entrega con el release `v2.1` |
| ~~Códigos de roster que cuentan como R~~ | Cerrada en E1.2: `docs/estados.md` |
| ~~Cómo fijar κ: Bayes empírico o elicitado~~ | Cerrada en E2.2: Bayes empírico, con un κ por fila de origen |
| ~~Horizonte de la prima~~ | Cerrada en E3.2: una temporada de 17 partidos, comprada sano antes de la semana 1. Por contrato queda como extensión 3 |
| ~~Jugadores de ejemplo para la presentación~~ | Cerrada en E3.2: regla fija en `actuarial.elegir_ejemplos` (estrella más frágil, estrella más durable, QB y RB mejor pagados) |

## 11. Versión 2: propensión con edad y rol

La v1 está congelada en el release [`v1.0`](https://github.com/Andresaf03/lesiones-nfl/releases/tag/v1.0), con los dos PDF adjuntos. La v2 se trabaja en la rama `v2` y atiende una limitación de la v1: la fragilidad M3 mide la exposición en semanas, así que mezcla lo físico con el rol del jugador, y no considera la edad.

**Pregunta:** ¿la propensión individual a lesionarse persiste después de controlar la edad y el rol, o la etiqueta *injury prone* era en parte edad y carga de juego?

**Modelo M3x.** Por jugador $i$ y temporada $s$ de entrenamiento:

$$n_{is} \sim \text{Poisson}(u_i\, e_{is}\, \mu_{is}), \qquad \log \mu_{is} = \beta_g + \beta_{\text{edad}}(\text{edad}_{is} - 26) + \beta_{\text{rol}}\, \text{rol}_{i,s-1} + \beta_{\text{nov}}\, \text{novato}_{is}, \qquad u_i \sim \text{Gamma}(a_g, a_g).$$

- La exposición $e_{is}$ sigue en semanas sano, así que la cadena y la prima no cambian de estructura.
- Las pendientes son comunes a las posiciones; la constante $\beta_g$ y la dispersión $a_g$ van por grupo. Se estiman por máxima verosimilitud de la marginal, que es cerrada (Bayes empírico, como κ).
- La posterior de cada jugador es conjugada, $\text{Gamma}(a_g + N_i, a_g + M_i)$, con $N_i$ lesiones y $M_i = \sum_s e_{is}\mu_{is}$ lesiones esperadas. Su media es la razón observado/esperado con credibilidad $Z = M_i/(M_i + a_g)$.
- Con las pendientes en cero es exactamente M3.

**Covariables** (definición y cobertura en `docs/covariables.md`): edad al 1 de septiembre de la temporada; rol como el promedio del % de snaps de la temporada anterior, en los partidos que jugó (`st_pct` para ST, el mayor entre ofensiva y defensiva para los demás); novato si es su primera temporada (`rookie_season`). Datos de `nflreadpy.load_players` y `load_snap_counts`.

**H6:** la propensión persiste después de controlar edad y rol. Se reporta la razón de verosimilitud de las pendientes (χ²₃), la de $a_g \to \infty$ por grupo, volviendo a ajustar las pendientes (mezcla ½χ²₀ + ½χ²₁), y, como tamaño del efecto, la fracción de la varianza de la fragilidad que explican edad y rol, $1 - CV^2_{v2}/CV^2_{v1}$.

**Validación.** M2+M3x entra a H5 junto a los otros modelos, sin fuga: en 2024 y 2025 la edad es la de esa temporada y el rol es el de 2023, la última temporada de entrenamiento.

**Criterio de entrega (E7.7, 4 de noviembre).** La v2 sustituye a la v1 en la entrega solo si:

- [x] E7.1 a E7.6 tienen commit y todas las pruebas pasan.
- [x] Las cifras de la v1 (M1, M2, M3, H1 a H5 y primas) salen idénticas: `git diff v1.0 -- resultados/` solo muestra lo nuevo.
- [x] Documento y láminas compilan sin cajas desbordadas ni referencias indefinidas.
- [x] El guion sigue cabiendo en 20 minutos.

Si algo falla, se entrega `v1.0` y la rama `v2` queda para después. Un resultado nulo (edad y rol no explican nada) no es motivo para descartarla: también es un hallazgo.
