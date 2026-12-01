# Plan de trabajo

Este archivo manda: se sigue en orden, una etapa a la vez, y cada etapa termina en un commit. Calendario de unas dos semanas a partir del 28 de octubre de 2026; del 5 al 6 de noviembre hay colchón por el hackathon ISAC. Si algo se atrasa se recorta de las extensiones de `specs.md`, nunca del MVP. La v1 está congelada en el release `v1.0`; la v2 (F7) se trabaja en la rama `v2`.

## Cómo trabajamos

Cada etapa sigue el mismo ciclo:

1. **Implementar** lo mínimo que cierra la etapa, nada de la siguiente.
2. **Verificar**:
   - correr la etapa (`make ...` o `python -m estocastico ...`);
   - `ruff check` y `ruff format`;
   - pruebas si la etapa las tiene (se proponen antes de escribirlas).
3. **Revisar**:
   - el diff contra los principios de `specs.md`: resolver el problema, sentido, lógica, poder, sencillez y explicabilidad;
   - `/code-review` de todo lo hecho en la etapa, siempre, antes de proponer el commit. Los hallazgos y su resolución se reportan junto con la propuesta.
4. **Pulir** lo que la revisión encuentre, incluida la documentación que la etapa vuelva vieja.
5. **Commit**: Claude marca la casilla aquí y propone los archivos y el mensaje; Andrés revisa y corre `git add` y `git commit` (en este equipo Claude no puede commitear).
6. **Continuar** con la siguiente etapa solo después del commit.

Formato del mensaje: `tipo(alcance): explicación corta`, una línea, en inglés.

Etapas de la CLI: `descargar → estados → ajustar → hipotesis → actuarial → validar → figuras`.

## F0 · Andamiaje (28 oct)

- [x] **E0.1** Estructura, specs, plan, opciones, *stubs*, LaTeX y Beamer · `chore(repo): scaffold injury multistate project` (e34b5fa)
- [x] **E0.2** Ranking de opciones, ciclo por etapas y principios · `docs(plan): rank options and define staged workflow`

## F1 · Datos y estados (29 a 30 oct)

- [x] **E1.1** Descarga idempotente de injuries, rosters semanales y contratos a `datos/crudos/`, con registro de filas por temporada · `feat(datos): download nflverse injuries, rosters and contracts`
  - Hecha cuando `make datos` dos veces seguidas descarga solo la primera vez.
  - Resultado: 15 MB en unos 15 s. Injuries tiene 76,469 filas, rosters semanales 593,677 y contratos 53,513.
- [x] **E1.2** EDA de códigos: `status` del roster contra designación del reporte, cobertura por temporada y semanas de descanso. La regla de estados queda escrita en `docs/estados.md` y se cierra esa decisión abierta en specs · `docs(estados): document roster codes and state rule`
  - Hecha cuando cada código observado tiene un estado asignado y justificado.
  - Resultado:
    - La muestra empieza en 2016, porque antes cambian Probable, las filas de descanso y los códigos de traspaso. E1.3 la afinó a 2017–2019 y 2021–2025.
    - R son los subcódigos médicos; lo administrativo (COVID, suspensión) censura la cadena.
    - Salir del roster es X, y si el jugador vuelve a firmar empieza una cadena nueva.
    - Evidencia en `codigo/scripts/eda_estados.py`.
- [x] **E1.3** `lesiones/estados.py`: tabla jugador-semana → estado con grupo de posición · `feat(estados): build player-week state table`
  - Hecha cuando `datos/procesados/estados.parquet` existe y la tabla de frecuencias por estado y temporada tiene sentido.
  - Agrega `schedules` (`nflreadpy.load_schedules`) a la descarga. El paso son las semanas con partido del equipo, porque en 2020 cuatro equipos tienen filas en su semana sin partido.
  - Debe registrar qué fracción de designaciones del reporte encuentra su fila de roster, y cuántas cadenas terminan en X contra censura.
  - Resultado: 267,853 filas en 20,037 cadenas; 99.5% de las designaciones encuentran su fila.
  - Al construir aparecieron tres anomalías y se corrigieron, con evidencia en las tablas 9 a 11 del EDA:
    - Se sacó 2016, porque su semana 1 viene inflada.
    - Se sacó 2020, porque no tiene subcódigos hasta la semana 8.
    - Se excluyen las subidas temporales desde el *practice squad*.

    Con eso X queda estable (248 a 331 por temporada).
  - `validar()` rechaza la tabla si hay estados inválidos, nulos, X fuera del final o jugadores duplicados por semana. Detectó y obligó a corregir dos casos: traspasos con distinto descanso y posiciones vacías.

## F2 · Cadena de Markov (31 oct a 2 nov)

- [x] **E2.1** `nucleo/markov.py` (conteos, MLE, P^n, absorción, primer paso), con pruebas sobre un ejercicio del cuaderno del curso · `feat(markov): estimate and analyze discrete chains`
  - Resultado: 16 pruebas pasan (`make pruebas`).
    - Ejercicios 14, 19, 23, 28, 32 y 33 del cuaderno, con respuesta exacta.
    - Bordes: huecos en la secuencia, estados desconocidos, filas sin datos, P no estocástica, absorbente falso, I − Q singular y partición incompleta de estados.
  - El orden 2 y la homogeneidad (H1, H2) quedan para E2.4.
- [x] **E2.2** `nucleo/bayes.py`: Dirichlet-multinomial, credibilidad y κ por Bayes empírico · `feat(bayes): dirichlet credibility and empirical kappa`
  - Resultado:
    - Además de la previa, el posterior y la media, incluye intervalos exactos (la marginal de una Dirichlet es una Beta) y muestras del posterior.
    - 9 pruebas nuevas, 25 en total.
    - Con datos simulados con κ = 50, el estimador recupera 46.2.
  - Prueba con los datos de entrenamiento, con κ por fila de origen:

    | Fila | κ | Z |
    |---|---|---|
    | S | 321 | 0.96 a 0.99 |
    | L | 2,996 | 0.03 a 0.40 |
    | F | 944 | 0.04 a 0.53 |
    | R | 4,601 | 0.13 a 0.52 |

    En la fila S las posiciones difieren de verdad; en L, F y R se parecen a la liga y la credibilidad las encoge.
- [x] **E2.3** Ajuste de M1 agrupado y M2 por posición · `feat(ajuste): fit pooled and position chains`
  - Usar un κ por fila de origen, no uno global: los datos de E2.2 muestran escalas muy distintas.
  - Resultado:
    - M1 y M2 usan las mismas 183,488 transiciones de entrenamiento. Cada cadena lleva el grupo de su primera semana; si no, las 140 cadenas que cambian de posición quedaban con huecos.
    - κ por fila: S 323, L 3,481, F 1,102, R 4,608.
    - Salen `m1_transiciones.parquet` y `m2_transiciones.parquet`, en formato largo, con conteo, κ, Z, α, media e IC90 por transición.
    - Probabilidad de lesionarse en una semana estando sano (S → L, F o R; propiedad de agregación de la Dirichlet):

      | Grupo | Media | IC90 |
      |---|---|---|
      | WR | 7.4% | 7.1 a 7.7 |
      | DB | 7.2% | 7.0 a 7.5 |
      | RB | 6.6% | 6.3 a 7.0 |
      | TE | 6.0% | 5.6 a 6.4 |
      | OL | 6.0% | 5.7 a 6.2 |
      | LB | 5.9% | 5.6 a 6.2 |
      | DL | 5.6% | 5.3 a 5.8 |
      | QB | 3.3% | 3.0 a 3.7 |
      | ST | 1.6% | 1.4 a 1.8 |
- [x] **E2.4** H1 (orden), H2 (homogeneidad) y H3 (permanencias geométricas) · `feat(hipotesis): test markov order, homogeneity and sojourns`
  - Hecha cuando hay matrices P por posición con intervalos y las tres pruebas tienen estadístico, valor p e interpretación.
  - Resultado: `hipotesis.parquet` y `riesgo_permanencia.parquet`. Con más de 180 mil transiciones casi todo es significativo, así que cada prueba reporta también el tamaño del efecto.
    - **H1:** se rechaza (G² = 601, 48 gl), pero solo gana 0.0018 nats por transición. La memoria está en L: desde S, P(L → S) es 63%; si ya venía de L, 50%.
    - **H2:** se rechaza (G² = 279, 16 gl), con efecto chico. Lo más distinto entre mitades de temporada son las filas F y R.
    - **H3 en F:** no se rechaza (p = 0.19). Estar fuera no tiene memoria.
    - **H3 en S:** se rechaza, con efecto chico. Hay recaída: tras volver, el riesgo de salir de S es 11.2% la primera semana y 7.7% a la séptima, contra q̂ = 9.3% constante. Según la matriz de la liga, 85% de las salidas de S son lesión y 15% salida del roster.
    - **H3 en L:** se rechaza con efecto fuerte. El riesgo de salir de L baja de 73% a 22% con la duración.
    - **H3 en R:** se rechaza. Hay estancias mínimas de IR: el riesgo de salir es 1.0% y 0.4% en las semanas 1–2, sube a 9.9% en la 4, y q̂ = 4.3%.
  - Consecuencia: Markov es buena aproximación en S y F. En R la geométrica sobreestima las salidas tempranas, así que puede subestimar las semanas cubiertas a horizonte corto. E3.2 debe medirlo; si pesa, se activa la extensión semi-Markov de `specs.md`.
  - 12 pruebas nuevas, 37 en total: cadenas simuladas con y sin memoria, rachas censuradas y truncadas, el desbordamiento u32 (que se corrigió) y q̂ = 1 − p̂_ii.

## F3 · Fragilidad y actuarial (3 a 4 nov)

- [x] **E3.1** `nucleo/poisson.py`, M3 Gamma-Poisson por jugador y H4 · `feat(fragilidad): gamma-poisson frailty and overdispersion test`
  - Resultado: M3 ajusta la previa Gamma de cada grupo por Bayes empírico (máxima verosimilitud de la binomial negativa) y el posterior de 4,522 jugadores. Salen `m3_previas.parquet` y `m3_fragilidad.parquet`.
    - El coeficiente de variación de la tasa entre jugadores va de 0.40 (TE) a 0.76 (ST).
    - b va de 37 a 114 semanas: con esa exposición, el historial propio del jugador ya pesa lo mismo que su posición (Z = 0.5).
    - El ranking crudo de "más propensos" lo encabezan jugadores con 1 o 2 semanas observadas y 100% de lesión (Z ≈ 0.02). El posterior los regresa a ~8%. Con credibilidad, los más propensos son OL con 14 lesiones en ~45 semanas: λ ≈ 0.20, más de 3 veces su grupo.
  - **H4:** se rechaza en los 9 grupos.
    - El índice de dispersión D/gl va de 1.3 a 2.0, y la binomial negativa gana a Poisson con p < 0.003 en todos.
    - El jugador propenso existe. Salvedad: la exposición está en semanas, no en jugadas, y parte de la heterogeneidad puede ser el rol (titular contra suplente).
  - 12 pruebas nuevas, 49 en total. Incluyen el conjugado Gamma y su credibilidad, cuantiles exactos, la recuperación de (a, b) simulados, Poisson contra Gamma-Poisson simulados y la exposición por jugador hecha a mano.
- [x] **E3.2** `lesiones/actuarial.py`: semanas esperadas, prima pura, distribución posterior y recargo · `feat(actuarial): expected availability and insurance premium`
  - Hecha cuando existe la tabla de primas para 3 o 4 jugadores de ejemplo.
  - Resultado: `semanas_esperadas.parquet`, `primas.parquet` y `semi_markov.parquet`.
    - **Semi-Markov no hace falta.** Usar el riesgo por duración de H3 cambia las semanas esperadas de una racha en 4.6% como máximo (R a 4 semanas). Lo estadísticamente significativo no es relevante para la prima, así que se queda Markov.
    - **Jugador típico, comprado sano, temporada de 17 partidos:**

      | Posición | Semanas cubiertas | Prima (% del salario) |
      |---|---|---|
      | RB | 2.07 | 12.2% |
      | WR y DB | 2.02 | 11.9% |
      | OL, TE y LB | 1.94 | 11.4% |
      | DL | 1.59 | 9.4% |
      | QB | 1.12 | 6.6% |
      | ST | 0.78 | 4.6% |

    - **Jugadores de ejemplo** (regla fija, millones de dólares, prima pura / con recargo p90):

      | Perfil | Jugador | Salario | Fragilidad | Prima | % del salario |
      |---|---|---|---|---|---|
      | Estrella más frágil | Matt Stafford (QB) | 55 | 2.55 | 8.1 / 10.8 | 14.7% |
      | Estrella más durable | Jake Matthews (OL) | 22.5 | 0.41 | 1.1 / 1.9 | 5.0% |
      | QB mejor pagado | Patrick Mahomes | 64 | 0.83 | 3.5 / 5.7 | 5.4% |
      | RB mejor pagado | Saquon Barkley | 20.6 | 0.97 | 2.4 / 3.4 | 11.8% |

  - 6 pruebas nuevas, 55 en total: el cálculo en lote coincide con `markov.ocupacion_esperada`, una lesión permanente cubre todo el horizonte, la fragilidad solo toca la fila S, el riesgo constante da diferencia semi-Markov 0, y los ejemplos no repiten jugador.

- [x] **E3.3** Análisis de la cadena por posición: semanas esperadas hasta volver a estar disponible (primer paso), probabilidad de llegar a R en la temporada y semanas esperadas en el roster antes de salir (matriz fundamental) · `feat(actuarial): first passage and fundamental matrix by position`
  - Salió del `/code-review` de E5.1. `specs.md` promete estas tres salidas y la sección 1 del documento cita el primer paso, pero ninguna etapa las producía. Las funciones ya existen y están probadas en `nucleo/markov.py`.
  - Resultado: el nuevo módulo `lesiones/absorcion.py` corre dentro de la etapa `actuarial`, al final, para no cambiar la secuencia aleatoria de las primas. Salen `analisis_cadena.parquet`, `analisis_cadena.tex` y las cifras `\cifraRegreso...`, `\cifraVidaRoster...`, etc.
    - **Liga (M1):** volver a S toma 3.6 semanas desde L, 7.9 desde F y 36.5 desde R. Esas 36.5 semanas hay que leerlas junto con que solo 37% vuelve desde R antes del fin de temporada, porque la cadena no modela la pretemporada.
    - P(llegar a R en una temporada empezando sano) es 18%.
    - Las semanas de partido esperadas en el roster son 99, unas 5.8 temporadas.
    - **Por posición:** P(R) va de 9.2% (ST) a 21.0% (RB). La vida en el roster va de 79 semanas (WR) a 136 (QB) y 133 (OL).
    - Cuidado al interpretar la vida en el roster: no es la duración de una carrera. Es la tasa de salida a mitad de temporada, extrapolada como si las semanas fueran consecutivas. Por eso no debe compararse con carreras reales; por ejemplo, ST sale con 86 semanas aunque los pateadores suelen durar mucho en la liga. En el documento se presenta como "semanas de partido esperadas antes de salir del roster, al ritmo de salida observado dentro de la temporada".
  - Se agregaron `markov.condicionar_sin` (antes vivía en `validacion.sin_salida`, que ahora lo llama) y `markov.prob_alcanzar`. La tabla lleva un encabezado agrupado para caber en la página.
  - 5 pruebas nuevas, 76 en total: P(alcanzar) contra la geométrica, `condicionar_sin` y una cadena de 5 estados con fórmulas cerradas para las seis medidas.

## Colchón (5 a 6 nov)

Hackathon ISAC. No se planea nada del proyecto.

## F4 · Validación y figuras (7 a 8 nov)

- [x] **E4.1** H5: M0 contra M2+M3 en 2024 y 2025 · `feat(validacion): out-of-sample comparison against naive`
  - Resultado: `validacion.parquet`, `validacion_h5.parquet` y `calibracion.parquet`. Son 63,782 transiciones semanales y 3,559 cadenas de temporada completa. Todo es entre jugadores que siguen en la liga (sin X, filas renormalizadas).

    | Modelo | Log score semanal | Brier | MAE de temporada (semanas) | Sesgo |
    |---|---|---|---|---|
    | M0 (porcentaje de juegos jugados) | −0.942 | 0.162 | 3.38 | −0.99 |
    | M1 (liga) | −0.156 | 0.037 | 2.53 | +0.08 |
    | M2 (posición) | −0.155 | 0.037 | 2.50 | +0.08 |
    | M2+M3 | −0.154 | 0.037 | 2.47 | +0.05 |

  - **H5 se sostiene.** Frente a M0, M2+M3 baja el MAE de temporada en 0.91 semanas (IC90 0.81 a 1.01), un 27%, y quita el sesgo de casi una semana que tiene M0. Lo semanal es enorme (+0.79 en log score), pero es en buena parte porque M0 ignora el estado actual del jugador. La comparación justa para el seguro es la de temporada.
  - **M3 aporta fuera de muestra, aunque poco en promedio:** frente a M2, baja el MAE 0.031 semanas (IC90 0.018 a 0.043), con un intervalo que excluye el 0. La mayoría de los jugadores son promedio; la fragilidad pesa en los extremos.
  - **Calibración:** M2+M3 coincide con lo observado en cada decil (por ejemplo, 38.5% predicho contra 39.9% observado). M0 es sobreconfiado: donde predice 99.9% de disponibilidad, se observa 86%.
  - 6 pruebas nuevas, 61 en total: condicionamiento sin X, probabilidad de disponible a mano, log score exacto y su piso, bootstrap degenerado y los filtros de transiciones y cadenas completas.
- [x] **E4.2** Figuras PDF y tablas `.tex` en `resultados/` · `feat(figuras): figures and latex tables`
  - Hecha cuando `make codigo` regenera todo `resultados/` desde cero.
  - Resultado: `make codigo` corre las 7 etapas en unos 7 s.
    - **7 figuras:** matriz de la liga, riesgo semanal por posición, riesgo por duración (H3), credibilidad (M3), prima por posición, primas de ejemplo y calibración (H5).
    - **7 tablas `.tex` con booktabs, más `cifras.tex`:** las macros `\cifra...` llevan al texto cada número que se cita, así que nada se escribe a mano.
  - Estilo según la guía de visualización:
    - Paleta azul y naranja validada con su script (ΔE daltonismo 24.7, contraste ≥ 3:1).
    - Rampa azul de un solo tono, rejilla discreta y leyenda en las figuras de dos series.
    - Cada figura se revisó renderizada. Se corrigió la leyenda que tapaba la figura de H3 y la notación de la medida de efecto.
  - Las tablas compilan con el mismo preámbulo del documento (LuaLaTeX).
  - No se pudo borrar `datos/procesados` antes de la corrida (sin permiso para `rm -rf`). Cada etapa reescribe sus salidas, así que la corrida igual comprueba la cadena completa.
  - Las salidas son reproducibles byte a byte: dos corridas dan PDF y `.tex` idénticos (sin fecha de creación en los PDF), así que git solo ve cambios reales.
  - El horizonte de temporada sale de `actuarial.TEMPORADA`, no de un 17 repetido.
  - 10 pruebas nuevas, 71 en total: escapado de LaTeX, valor p en frontera, la regla de probabilidades, el tabular con booktabs y la lectura de grupos de H4.

## F5 · Documento (9 a 11 nov)

- [x] **E5.1** Secciones i a iv (problema, hipótesis, fuentes, modelos disponibles) · `docs(documento): problem, hypotheses, sources and models`
  - Resultado: 5 páginas en prosa, con la voz de `~/Documents/ITAM/tesis/writing_style/ESTILO.md`.
    - Ninguna cifra está escrita a mano. La etapa `estados` ahora guarda sus diagnósticos en `estados_resumen.parquet`, y `tablas.py` agrega cifras de la muestra y de la construcción, más la tabla `estados_temporada.tex`.
    - Se agregaron 6 referencias (Kaplan-Meier, Cox, Cameron-Trivedi, Janssen-Manca, Rossi et al. y el diccionario de nflverse).
    - Ajustes de cleveref en español ("tabla" y "sección" en lugar de "cuadro" y "apartado") y columnas de texto alineadas a la izquierda.
- [x] **E5.2** Secciones v y vi, apéndice y resumen; verificar referencias y quitar `\nocite{*}` · `docs(documento): results, proposal and appendix`
  - Resultado: documento completo de 16 páginas, sin cajas desbordadas ni referencias rotas.
    - Las cifras del texto salen de `lesiones/cifras.py`, separado de `tablas.py`. Genera 106 macros, entre ellas los cuatro jugadores de ejemplo (elegidos con una regla fija), el horizonte de la temporada y el percentil del recargo. Si la estrella más frágil deja de ser QB, la etapa se detiene, porque el texto la compara con el QB mejor pagado.
    - La sección v reúne los resultados de M0 a M3, las hipótesis, las primas y la validación. La sección vi contiene la propuesta, las limitaciones y las conclusiones. El apéndice deriva el primer paso, la matriz fundamental, la prima como suma de ocupación, la credibilidad Dirichlet y la binomial negativa.
    - Se quitó `\nocite{*}` porque cada referencia ya está citada en el texto, y se restauró la referencia a `tab:primas` en la sección 1.
    - La tabla de primas usa un encabezado agrupado y letra `\footnotesize` para caber en el ancho de página.

## F6 · Presentación (11 a 12 nov)

- [x] **E6.1** Láminas con figuras de `resultados/` y `guion.md` con tiempos · `docs(presentacion): slides and script`
  - Resultado: 16 láminas cronometradas y 4 de respaldo, sin cajas desbordadas. Usan las 7 figuras de `resultados/` y las mismas macros `\cifra...` que el documento, así que tampoco aquí hay cifras a mano.
    - La plática abre con el resultado: dos QB con primas muy distintas. Después explica de dónde sale la diferencia y regresa a ellos en la lámina 13.
    - `guion.md` reparte los 20 minutos lámina por lámina, dice qué decir en cada una sin repetir cifras y lista preguntas probables.
    - Al preparar las láminas apareció un error en el documento: la sección v daba a QB como el extremo inferior del riesgo y de la prima, pero el extremo es ST. Ahora `cifras.py` calcula el mínimo y el máximo con su grupo. También se agregó en la sección iii la definición de los nueve grupos de posición, que las tablas usaban sin explicar. Además, el texto sobre $b_g$ decía "entre una y varias temporadas", y en realidad son de 2.2 a 6.7 temporadas sano; ahora esa conversión sale de una macro.
- [ ] **E6.2** Ensayo cronometrado (18 a 20 min), pulido final y `make todo` desde cero · `chore(entrega): final polish`
  - Avance del 1 de noviembre, con la v2. `make todo` desde cero y el pulido final ya se hicieron en E7.7 y E7.8. Nuevo `presentacion/discurso.md` con el texto literal de las 16 láminas (2,352 palabras), cronometrado con la voz de síntesis en español de macOS y escalado a ritmo de exposición: 18.5 minutos a 135 palabras por minuto y 19.2 a 130. `guion.md` toma esos tiempos por lámina (suman 18.75) y documenta el ensayo.
  - Falta el ensayo en voz alta de Andrés; con sus tiempos reales se ajusta `guion.md` y se cierra esta etapa.
  - Avance del 30 oct:
    - `make limpiar && make todo` corre sin errores en unos 30 s, compilación de LaTeX incluida. Regenera los datos procesados, las figuras, las tablas, las macros y los dos PDF. Git no ve cambios en `resultados/`, así que las figuras, tablas y macros versionadas salen idénticas byte a byte. No se volvió a descargar nflverse: `descargar` se salta los crudos que ya existen.
    - README y specs quedaron al día: estado final, LuaLaTeX, H2 y H3 como se implementaron, κ cerrada y criterios de aceptación marcados. Ninguna cifra a mano en el documento ni en las láminas, y ni palabras repetidas ni macros sin expandir en los PDF.
    - Revisión final con `/code-review` y un revisor independiente:
      - Sin errores críticos. La matemática se verificó contra SciPy y no hay fugas entre entrenamiento y prueba.
      - **H3:** el riesgo constante de la figura se llamaba "Markov", pero se ajusta a las mismas rachas; en S es 9.3% contra el 6.9% de la cadena. Además, el efecto `máx |h_t − q̂|` lo dominaban renglones con pocos casos. Ahora el efecto es el cambio relativo en semanas de racha, y el cálculo semi-Markov pasó de `actuarial` a `hipotesis`.
      - **Log score de M0:** depende del piso numérico, y ahora el texto lo dice. La conclusión se apoya en el Brier y el MAE.
      - **Código:** `config` sin código muerto y con el nivel del intervalo y los estados de lesión en un solo lugar; `validacion` con un `Insumos` tipado y funciones más cortas; el valor p de Self-Liang corregido cuando el estadístico es 0; dos invariantes nuevos (ninguna cadena termina en "continua" y los grupos suman los conteos de la liga); docstrings precisos sobre la cadena sin X.
      - **Texto:** X es salida del roster, no de la liga. La lámina de datos explica las siglas de las posiciones.
      - Tras el refactor solo cambiaron la tabla de H3, la etiqueta de su figura y una macro renombrada. Todo lo demás en `resultados/` quedó idéntico byte a byte.
    - 20 pruebas nuevas, 96 en total:
      - `test_estados.py` cubre la clase de cada estatus del roster, los traspasos en la misma semana, las subidas del practice squad, la designación más grave y una temporada de juguete con descanso, reserva, corte, ausencia y traspaso. También comprueba que `validar` detecte una cadena cortada.
      - En `test_poisson.py` se agregó el valor p de Self-Liang con estadístico 0.
      - Se comprobó que las pruebas atrapan errores reales: quitar la regla del traspaso, la de las subidas o la prioridad de la designación hace fallar cada caso.
    - Falta el ensayo cronometrado de Andrés y ajustar los tiempos de `guion.md` si hace falta.

## F7 · v2: propensión con edad y rol (31 oct a 4 nov)

La v1 quedó congelada en el release `v1.0` (commit `0bcee5f`). Esta fase trabaja en la rama `v2`. El alcance y el criterio de entrega están en `specs.md`, sección 11. E6.2 (ensayo) se hace después de E7.7, con la versión que se entregue. Mismo ciclo por etapa; además, en cada una las cifras de la v1 deben salir idénticas.

- [x] **E7.0** Release v1.0, rama `v2`, alcance en specs y esta fase · `docs(plan): v2 scope and staged plan`
- [x] **E7.1** Covariables por jugador-temporada: edad al 1 de septiembre, rol de la temporada anterior (% de snaps) y novato. Descarga de `snap_counts` y `players`, etapa de CLI `covariables` y `docs/covariables.md` con definición, cobertura y forma de la edad · `feat(covariables): age and prior-season role per player-season`
  - Resultado: `lesiones/covariables.py` escribe 18,356 jugador-temporadas con edad, rol previo y novato (3,182 novatos). Faltan 25 fechas de nacimiento y 54 ids de PFR, que se imputan con su grupo y temporada. `descargar` baja `snap_counts` desde 2016 (nuevo `DESDE` por tabla) y `players`.
    - Cambio respecto al plan: el rol se promedia en los partidos que el jugador jugó, no en todos los de su equipo, para que una lesión de la temporada anterior no baje el rol y contamine la covariable con la propensión.
    - Edad lineal: la tasa cruda tiene joroba (pico a los 31), pero con rol y novato el término cuadrático no mejora el ajuste (G² = 0.2, p = 0.67). El riesgo crece con el rol, de 4.5% (novato o sin jugar) a 7.9% por semana sano (más de 0.8 de los snaps). Evidencia en `codigo/scripts/eda_covariables.py` y `docs/covariables.md`.
    - 6 pruebas nuevas en `test_covariables.py`; romper el rezago del rol o la regla de ST las hace fallar. `make codigo` deja `resultados/` sin cambios.
- [x] **E7.2** `nucleo/regresion.py`: Gamma-Poisson con covariables y fragilidad por unidad (marginal cerrada, máxima verosimilitud, IC de Wald, posterior conjugada), con pruebas: contiene a M3, recupera parámetros simulados y la posterior es la fórmula de credibilidad · `feat(regresion): gamma-poisson frailty with covariates`
  - Resultado: `Panel` (filas con unidad y grupo), `ajustar` (L-BFGS-B con gradiente exacto; covarianza de Wald con el Hessiano por diferencias centrales del gradiente), `intervalos`, `posterior` y `log_verosimilitud`. `ajustar(panel, sin_fragilidad={g})` fija a_g = ∞: es la nula de H6 por grupo, que así se prueba volviendo a ajustar β y no con β fijo como decía el plan.
    - 6 pruebas nuevas en `test_regresion.py`. Romper la marginal, el límite de Poisson, la posterior, la covarianza o el gradiente hace fallar al menos una.
    - Sanidad con los datos de entrenamiento (12,519 jugador-temporadas, 4,522 jugadores), sin escribir nada: converge en 0.2 s; sin covariables, a_g coincide con la de M3 a 0.1 %. Con covariables, e^β de la edad es 1.025 por año, la del rol 1.70 y la del novato 0.99. La razón de verosimilitud de las pendientes da 312.
- [x] **E7.3** Ajuste de M3x y H6 (pendientes, propensión que persiste y varianza explicada) · `feat(fragilidad): frailty adjusted for age and role`
  - Resultado: nuevo `lesiones/m3x.py` con su etapa de CLI `m3x`, después de `ajustar` y dentro de `make modelos`. Escribe `m3x_coeficientes`, `m3x_previas` y `m3x_fragilidad.parquet`. `hipotesis` agrega 10 filas H6 a `hipotesis.parquet`; `poisson.valor_p_frontera` sale de la prueba de H4 para usarse en las dos.
    - Cambio respecto al plan: M3x va en su propio módulo y no en `ajuste.py`, que de la v1 solo cambia en `lesiones_por_jugador(..., por=...)`. Así `hipotesis` lo importa sin ciclos y la v1 queda casi intacta.
    - Resultados: e^β de la edad es 1.025 por año (IC90 1.017 a 1.033), la del rol 1.70 (1.58 a 1.83) y la del novato 0.99 (0.93 a 1.07). Las pendientes dan G² = 312 con 3 gl. Edad y rol explican el 13% de la varianza de la propensión en total, del 3% (LB) al 26% (QB) por grupo. La propensión persiste en los 9 grupos: la nula a_g = ∞ se rechaza en todos (valor p de 0.002 en ST a 10⁻³² en OL).
    - Verificado: M3x tiene las mismas lesiones por jugador que M3, su E[u_i] media es 1.000 y su fragilidad correlaciona 0.97 con la de M3. `make codigo` dos veces deja `resultados/` y los parquet de la v1 idénticos a antes de E7.3.
    - Arreglo de E7.1: `covariables.parquet` cambiaba entre corridas en el orden de las filas y en el último bit del rol, porque los joins y el `group_by` no fijan el orden. Ahora es estable. `calibracion.parquet` de la v1 cambiaba en el último bit de sus medias; se arregla en E7.4, que toca `validacion.py`.
    - `specs.md` se alinea con lo implementado: novato es la primera temporada, el rol se promedia en los partidos jugados y la nula de H6 vuelve a ajustar las pendientes.
- [x] **E7.4** M2+M3x en H5 sin fuga y primas de ejemplo con M3x · `feat(validacion): compare covariate frailty out of sample`
  - Resultado: M2+M3x entra a `validacion` con f = E[u_i] · μ_is / μ̄_g (`m3x.riesgo_relativo` y `validacion.multiplicador_m3x`). H5 suma dos filas, M2+M3x contra M2+M3, que sortean con `config.semilla_m3x`. `primas.parquet` suma la prima con M3x de los cuatro ejemplos: mismas muestras de P que la v1 (números aleatorios comunes), u_i con su propio generador, edad de 2024 y rol de 2023.
    - Sin fuga: `covariables` toma el rol de min(temporada − 1, 2023). Entrenamiento y 2024 no cambian; en 2025 cambian 1,810 de 2,311 filas, que ahora usan 2023 y no 2024. Prueba nueva en `test_covariables.py`, y en `test_validacion.py` la del jugador típico (f = 1). Romper el tope del rol, la división entre μ̄_g o la propensión hace fallar una prueba.
    - Resultados: M2+M3x mejora poco y sin significancia sobre M2+M3. Log score +0.0002 por transición (IC90 −0.0001 a 0.0004) y MAE de temporada 0.008 semanas menos (IC90 −0.001 a 0.018); Brier 0.03681 contra 0.03682. Edad y rol cambian el riesgo dentro de muestra, pero la propensión de M3 ya capturaba casi todo lo que predicen. En las primas sube la de los cuatro ejemplos, que son mayores y titulares (riesgo de edad y rol entre 1.27 y 1.52): Stafford pasa de 14.7% a 16.8% del salario.
    - Sanidad: en entrenamiento μ/μ̄ promedia 1 exacto por grupo y f, ponderada por exposición, entre 0.94 y 1.00, el mismo patrón que la fragilidad de M3 (0.94 a 0.99): quien se lesiona menos acumula más semanas.
    - Reproducibilidad: la calibración se promedia con `math.fsum` y ya no cambia entre corridas; `calibracion.pdf` queda idéntico a la v1. Dos `make codigo` seguidos dan los mismos archivos. Contra la v1, `resultados/` solo cambia en las filas nuevas de `validacion.tex` y `validacion_h5.tex`; la lámina de respaldo con las dos tablas sigue cabiendo.
- [x] **E7.5** Tabla de coeficientes, columnas nuevas en propensión, validación y primas, macros y figura de efectos · `feat(figuras): covariate effects table and figure`
  - Resultado: tres tablas nuevas, `m3x_coeficientes.tex` (e^β con IC90), `m3x_propension.tex` (H6 por grupo: CV sin y con edad y rol, varianza explicada y prueba de a_g = ∞) y `m3x_primas.tex` (fragilidad y prima de los ejemplos con M3 y M3x). La figura `covariables.pdf`/`.png` muestra el multiplicador del riesgo contra la edad (22 a 36, relativo a 26 años) y contra el rol previo (relativo a 0), con banda IC90. `cifras.tex` gana 52 macros de la v2 al final del archivo.
    - Cambio respecto al plan: M3x va en tablas propias y no en columnas nuevas de `propension.tex` y `primas.tex`. Así las tablas de la v1 no cambian ni un byte, y `primas.tex`, que ya tiene 8 columnas y en la lámina va con `resizebox`, no se ensancha. Dónde va cada tabla se decide en E7.6.
    - Las macros tienen los mismos decimales que las tablas (e^β con 3, varianza explicada sin decimales), para que el texto y las tablas digan lo mismo.
    - Verificado: dos `make codigo` dan los mismos archivos y `git diff v1.0 -- resultados/` solo tiene inserciones (`cifras.tex`, `validacion.tex` y `validacion_h5.tex`) más los archivos nuevos. Las tres tablas compilan en un documento de prueba y caben en el ancho de página.
- [x] **E7.6** Documento (H6, fuentes, modelo, resultados, conclusiones, apéndice), lámina nueva, guion, README y artifact · `docs(v2): age and role extension`
  - Resultado, en el documento: H6 en la sección 2; *snap counts*, jugadores y una subsección de covariables en la 3; regresión con fragilidad en la 4, citando a Lawless (1987) y a Hausman, Hall y Griliches (1984), ambas verificadas; la subsección 5.8 de M3x con dos tablas, la figura, H6, validación y primas; propuesta, limitaciones, conclusiones y trabajo futuro en la 6; la derivación de la marginal y la posterior en el apéndice; una frase en el resumen. Queda en 20 páginas, con 0 cajas desbordadas, 0 referencias indefinidas y 0 avisos de biber.
    - Láminas: una nueva, la 12, sobre H6, más dos de respaldo (H6 por posición y primas con M3x); la de validación, datos, limitaciones y conclusiones al día. Son 17 láminas más 6 de respaldo. En `guion.md`, M1, M2, H1 a H3 y la prima por posición se acortan para que el total siga en 20.0 minutos.
    - README (modelos, hallazgo de la v2, validación, flujo, decisiones, estructura, limitaciones y versiones) y artifact (sección v2, versión 3 en la misma URL) al día. `cifras.py` agrega `EdadCentro` y la cobertura de covariables, que el texto cita.
    - La revisión de afirmaciones corrigió tres cosas: la relación entre las dos citas (1984 no extiende a 1987), quiénes se imputan (solo veteranos sin id) y desde cuándo hay *snap counts*.
    - Los PDF de `entregables/` siguen siendo los de la v1.0 hasta la decisión de E7.7. En el sandbox de Claude, biber necesita `TMPDIR` en el scratchpad; en la máquina de Andrés `make documento` corre normal.
- [x] **E7.7** `/code-review` profundo con revisor, `make limpiar && make todo` y decisión de entrega con el criterio de specs. Si entra: merge a `main`, `make entregables` y release `v2.0`
  - Resultado: el revisor no encontró problemas críticos ni altos. Comprobó el gradiente contra diferencias finitas, la cobertura del IC de Wald en 60 réplicas, el tamaño del valor p de frontera, que no haya fuga en la validación, la alineación de los joins, que los sorteos de la v1 no cambien y que existan las 124 macros que usa el texto. De sus cuatro hallazgos medios se atendieron tres:
    - Matiz de H6 en el resumen, la sección 5.8, las conclusiones, las láminas 12 y 17, el guion, el README y el artifact: la propensión persiste después de controlar la edad y el rol de la temporada anterior, y el 13% explicado es un piso de lo que explica la carga, porque el rol está rezagado y la exposición sigue en semanas.
    - `covariables.validar_cobertura` detiene la etapa si en alguna temporada menos de la mitad de los veteranos tiene rol positivo (cruce de ids roto) o si más del 2% de las edades se imputan (tabla de jugadores vieja). Se comprobó que salta en ambos casos y que la tabla real pasa. `docs/covariables.md` corrige los veteranos con rol 0 (2,157 desde que 2025 usa el rol de 2023).
    - El texto aclara que la prueba de la edad cuadrática se hizo con una regresión de Poisson.
    - El cuarto hallazgo, pruebas para `m3x.py`, H6 y `primas_ejemplo`, queda a decisión de Andrés por la regla de preguntar antes de escribir pruebas.
  - Criterio de `specs.md`, sección 11: se cumple completo. Desde cero, `make limpiar && make todo` deja `resultados/` idéntico al commit; contra `v1.0` solo hay inserciones (97 líneas, 0 borradas); pasan 110 pruebas; documento (20 páginas) y láminas (23) compilan con 0 cajas desbordadas y 0 referencias indefinidas; el guion suma 20.0 minutos.
  - Recomendación: entregar la v2. Falta que Andrés haga el merge a `main`, corra `make entregables` y cree el release `v2.0`.
- [x] **E7.8** Revisión integral contra `specs.md` (1 nov) y versiones: Andrés conserva la v1 y la v2 y probablemente entrega la v2 · `docs(v2): integral review against specs`
  - Resultado: dos incumplimientos medibles se corrigieron sin perder contenido.
    - El documento tenía unas 17.5 páginas de cuerpo contra el objetivo de 10 a 15. Ahora tiene 15. Se agregó un apéndice B de tablas complementarias con seis elementos de apoyo que el texto sigue citando: estados por temporada, absorción por posición, primas de ejemplo (tabla y figura), coeficientes de M3x y primas con M3x. Cuatro figuras quedaron a su tamaño natural, tres tablas pasaron a `\footnotesize` y se condensaron tres frases repetidas.
    - Las láminas eran 17 contra el objetivo de 14 a 16. Ahora son 16, más 6 de respaldo: el diagnóstico de hoy y la propuesta se juntaron en la lámina 3. El guion se renumeró y H1 a H3 recuperó su medio minuto; suma 20.0 minutos.
    - `specs.md` se puso al día (H6, M3x, extensión y láminas). Ninguna cifra está escrita a mano en LaTeX (solo definiciones como 90% o 100%). No hay secretos ni archivos de más de 1 MB versionados. Documento y láminas compilan con 0 cajas desbordadas y 0 referencias indefinidas.
  - Versiones: la v1 queda en el tag y release `v1.0` y en una rama `v1`; la v2, en la rama `v2` con el release `v2.0`. `entregables/` de la rama `v2` trae los PDF de la v2; `main` sigue en la v1 hasta que Andrés decida qué entrega.
- [x] **E7.9** Revisión integral final por áreas, con un commit por área (1 nov) · `fix(m3x): align posteriors by player id and add tests`, `docs(documento): clarity and flow review`, `docs(presentacion): accuracy and wording review` y `docs(readme): consistency review of readme and docs`
  - Código: `m3x.fragilidad` asignaba cada posterior por la posición de la fila y no por `gsis_id`. Con los datos reales no fallaba porque la tabla llega ordenada, pero con filas desordenadas cada jugador recibía la posterior de otro. Ahora ordena por `gsis_id`. Dos pruebas nuevas en `test_m3x.py` (112 en total) cierran el hallazgo de pruebas que quedó pendiente en E7.7. Dos `make codigo` dejan `resultados/` idéntico byte a byte, y contra `v1.0` solo hay inserciones.
  - Documento: redacción y términos («la posterior», «ya salió del roster», la propuesta en orden). El cuerpo sigue en 15 páginas.
  - Láminas y discurso: el discurso ya no dice «sin simulación», porque el recargo y los IC90 sí muestrean la posterior; los *snap counts* son participación en jugadas. El guion sigue en 18.75 minutos y el discurso tiene unas 2,350 palabras.
  - README y `docs/`: la regla de las subidas del *practice squad*, `discurso.md` en la estructura y en los entregables, y notas que habían quedado viejas.
- [x] **E7.10** Láminas con `/estilo-presentacion` y la estructura que pidió el profesor (27 nov) · `feat(presentacion): rebuild slides with house style`
  - El Beamer se reemplaza por un `.pptx` para Google Slides, hecho con pptxgenjs (`presentacion/presentacion.js`). Sigue las notas del profesor: problema (dos mariscales y lo que se hace hoy), solución e información (datos), modelo (una lámina nueva que traduce cada herramienta del curso a la NFL, los estados y las ecuaciones), parámetros (M1 a M3), resultados (H1 a H4, H6, prima y validación) y una lámina propia para el hallazgo antes de las conclusiones. Son 16 láminas más 7 de respaldo.
  - Cifras: `lesiones.cifras` escribe además `resultados/tablas/cifras.json`, sin escapes de LaTeX, y el deck solo lee de ahí; contra `v1.0`, `resultados/` sigue con solo inserciones. Las figuras se redibujan con el estilo y a su tamaño final (`presentacion/figuras.py`), y las tablas de respaldo toman sus filas de los `.tex` de `resultados/tablas/`.
  - Las notas de cada lámina son el discurso: `presentacion.js` escribe `discurso.md`. Suman 2,273 palabras, 18.2 minutos a 125 por minuto y 19.6 con transiciones; `guion.md` lleva esos tiempos.
  - `make presentacion` arma figuras, `.pptx` y PDF (`revisar.sh` comprueba Lora y Source Sans 3); `make entregables` copia el PDF y el `.pptx`. Falta el ensayo en voz alta de Andrés.
- [x] **E7.11** Conclusiones más claras y documento en `.docx` (29 nov) · `docs(presentacion): clearer conclusions and docx export`
  - Lámina 16: la segunda conclusión dice qué es la prima (el salario de las semanas que se espera que el jugador pase en F o R) y que esas semanas se predicen con menos error que el porcentaje de juegos jugados; la tercera explica el semi-Markov en palabras (que salir de la reserva dependa de cuánto lleva ahí). Las notas usan la prima de Stafford como ejemplo. El guion sube a 19.7 minutos (18.4 a 125 palabras por minuto) y suma dos preguntas probables, semi-Markov y prima.
  - `entregables/documento.docx`: exportación con el pandoc de Quarto para editar en Google Docs, con el formato del trabajo final de Tópicos de Política Pública II (Palatino 11 negro, títulos centrados, resumen sangrado, tablas a 10 pt y número de página), a renglón seguido. Las cifras, tablas y referencias cruzadas se resuelven antes de convertir; las fórmulas en línea van como texto para que Docs no agrande los renglones, las de bloque como ecuaciones de Word y el diagrama de estados como PNG. Pandoc corre desde `documento/` con rutas relativas y cada figura lleva su pie como texto alternativo, así que el archivo no guarda rutas de la máquina. Las citas salen en Chicago autor-fecha, no en APA. `make` no la regenera.
- [x] **E7.12** Revisión final con `/code-review` sobre `v1.0...v2` y todo el repo (29 nov) · `docs(review): fix reserve return and availability wording`
  - Código: sin errores de lógica ni fugas. Se revisaron otra vez la marginal y el gradiente de `nucleo/regresion.py`, el orden de las posteriores de `m3x.py`, la prima con M3x, la validación sin fuga y las macros. Lo único fue un comentario impreciso en `absorcion.py`; además ruff queda limpio en `presentacion/*.py` con la configuración de `codigo/` (orden de imports y una línea larga).
  - Texto, sin mover cifras:
    - `vuelve_desde_R` es P(volver a S en 17 partidos) y no «antes de que termine la temporada», que da menos para quien entra a media temporada. Se corrigió en las secciones 5.2 y 6.1, en el apéndice, en las láminas 8 y 23, en las notas y en el README.
    - El primer paso lleva a S, pero el texto decía «volver a estar disponible» desde L, que ya cuenta como disponible. Ahora dice «volver a S» en el documento, las láminas 5 y 8 y el README.
    - En 5.8, el efecto del rol daba el punto en % y el IC90 como multiplicador; ahora los dos van como multiplicador.
    - En el README, la tabla de versiones suma la v2.1 y la de M3x usa los decimales de `m3x_coeficientes.tex`. En `specs.md` se cierra la decisión v1 o v2.
  - Verificado: pasan 112 pruebas; ruff limpio; dos `make codigo` dejan `resultados/` idéntico entre sí y a HEAD, y contra `v1.0` solo hay inserciones. El documento tiene 20 páginas con cuerpo de 15, 0 cajas desbordadas y 0 referencias indefinidas. Las láminas son 23 (16 + 7). El discurso tiene 2,302 palabras (18.4 min) y el guion sube a 19.8 minutos porque la lámina 8 pasa a 1.4.
  - `entregables/documento.docx` no se rehízo: no trae las tres frases corregidas del documento.
  - Extensiones: no hacen falta. Las dos baratas, M2+M3x en jugadores sin historial y el regreso desde R dentro de la misma temporada, quedan como trabajo futuro.
- [x] **E7.13** Versión entregada de Andrés en Docs y Slides (30 nov) · `docs(entrega): sync final text with delivered Docs and Slides`
  - Andrés le dio formato a mano al documento en Google Docs y a las láminas en Google Slides. Al compararlos con la v2.1, sus cambios de texto fueron pocos:
    - En el documento: la fecha (2 de diciembre de 2026), «excluyendo 2020» en el resumen y quitar de las conclusiones la frase sobre las herramientas del curso.
    - En las láminas: quitar los pies de las láminas 2 y 5 y reordenar el respaldo (primas, validación, absorción, limitaciones, derivaciones, prima por posición y H6).
  - Esos cambios pasaron a `main.tex`, `06_propuesta_conclusiones.tex`, `presentacion.js` y `guion.md`. El cuerpo sigue en 15 páginas y no se mueve ninguna cifra.
  - En Drive, con reemplazos de texto que conservan su formato, entraron las correcciones de E7.12 en el Doc y las Slides:
    - Las notas de la lámina 16 eran las de antes de E7.11; ahora son las de `discurso.md`.
    - «1 de septiembre de 2026» (error) quedó como «1 de septiembre de esa temporada», también en `03_fuentes.tex`.
    - Se quitó un «Released.» suelto en la referencia de nflreadpy.
  - Después Andrés corrigió a mano en el Doc el pie repetido de la tabla 5 y la ecuación de M3x, que se salía del margen (ahora va en dos renglones). Su versión quedó en `entregables/`, exportada de Drive y sin metadatos personales: `documento_entregado.pdf`, `documento.docx` (reemplaza la exportación de pandoc), `presentacion_entregada.pdf` y su `.pptx`. Lo que genera `make` (`documento.pdf`, `presentacion.pdf` y `.pptx`) se queda junto, con el mismo texto y las mismas cifras; el README enlaza las dos.
- [x] **E7.14** Lámina 2 con dos MVPs, Lamar Jackson contra Josh Allen (1 dic) · `feat(presentacion): compare two MVPs in the premium slides`
  - Andrés pidió abrir con Lamar Jackson contra Josh Allen. `actuarial.primas_mvp` calcula su prima con el mismo método que los ejemplos (`primas_de`, que salió de `primas_ejemplo` sin cambiar el orden de los sorteos) y con su propio generador (`config.semilla_mvp`). Los jugadores van por `gsis_id` (`actuarial.MVPS`), porque hay otro Lamar Jackson, un DB. El resultado se escribe en `primas_mvp.parquet`, y `cifras.py` agrega sus macros al final.
    - Resultados: Lamar 2.44 de fragilidad y 14.2% del salario (15.6% con M3x); Allen 1.18 y 7.5% (8.7% con M3x); la razón es 1.9.
  - Láminas:
    - La 2 es «Dos MVPs, dos primas».
    - La 13 suma a los dos en la figura de primas; ya no dice «uno paga más y otro menos», porque los dos pagan más que el QB típico.
    - La 15 lleva el 1.9×.
    - Las notas de la 2, la 13, la 15 y la 16 hablan de ellos.
    - Hay un respaldo nuevo, «Los dos MVPs», así que son 16 láminas más 8 de respaldo. El guion sigue en 19.8 minutos.
  - El documento no cambia: sus ejemplos siguen saliendo de la regla fija.
  - Verificado:
    - Dos `make codigo` dan `resultados/` idéntico, y contra `v1.0` solo hay inserciones (las macros nuevas).
    - Pasan 112 pruebas y ruff está limpio.
  - En las Slides de Andrés en Drive ya cambiaron el texto y las notas de las láminas 2, 13, 15 y 16. Falta que él importe la figura de la 13 y el respaldo nuevo.
  - Andrés importó a sus Slides la lámina 13 y el respaldo de los MVPs y borró una copia de la 2 que había entrado de más. Quedan 24 láminas. `entregables/presentacion_entregada.pdf` y su `.pptx` se volvieron a exportar de Drive. Sus notas son las de `discurso.md`, más una frase suya en la portada (de dónde surgió el proyecto), que lleva las notas a unos 20.0 minutos a 125 palabras por minuto.
