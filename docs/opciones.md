# Opciones de proyecto

Ranking final del autor (28 de octubre de 2026). Se implementa la opción 1; las demás quedan documentadas como respaldo y como registro de por qué se eligió así.

Criterios: cubrir el temario (Markov y Poisson pesan 10; martingalas y browniano pesan 8), meter bayesiana, poder hacerlo solo en unas dos semanas, no ser finanzas y resolver algo que hoy se hace de forma más burda.

Para cada opción se describe el problema, cómo se hace hoy, qué haríamos, qué parte del temario usa, datos, complejidad, tiempo, riesgos y cuándo conviene. Al final hay una matriz comparativa.

**Escalas.**

- **Complejidad:** de 1 (cuaderno de ejercicios) a 5 (tema de posgrado).
- **Tiempo:** días efectivos de trabajo individual.
- **Cobertura del temario:** núcleo = la opción gira alrededor de ese tema; parcial = aparece en un componente; nada = no aparece.

---

## 1. Lesiones NFL como modelo multiestado actuarial (en implementación)

**Problema.** ¿Cuántas semanas estará disponible un jugador y cuánto costaría asegurar su salario contra lesión?

**Cómo se hace hoy.** Se usa el porcentaje de juegos jugados y la etiqueta *injury prone*. Ese número mezcla mala suerte con propensión real, ignora el estado actual del jugador (no es lo mismo estar en IR que estar Questionable) y con pocas temporadas es muy ruidoso.

**Qué haríamos.**

- Una cadena semanal con cinco estados: S disponible, L limitado, F fuera, R reserva por lesión y X salida (absorbente). Es la cadena sano, lesionado, incapacitado y muerto del modelo actuarial de incapacidad (Haberman y Pitacco, 1999).
- Cada fila de la matriz tiene previa Dirichlet centrada en la liga y posterior por posición. Esto es credibilidad de Bühlmann en versión bayesiana.
- Las lesiones por jugador son Poisson con tasa Gamma. Es el modelo de propensión a accidentes de Greenwood y Yule (1920), el origen histórico de la binomial negativa.
- Con la cadena salen las semanas esperadas disponibles (P^n), el tiempo de regreso (primer paso), la esperanza de vida en la liga (matriz fundamental) y la prima pura de un seguro de salario.

**Temario.**

- Markov: núcleo (clasificación de estados, absorción, matriz fundamental, primer paso).
- Poisson: parcial (conteos Poisson-Gamma y la prueba de que la permanencia es geométrica, el análogo discreto de la exponencial sin memoria).
- Martingalas y browniano: nada.

**Bayesiana.** Fuerte y toda conjugada: Dirichlet-multinomial y Gamma-Poisson.

**Datos.** `nflreadpy` trae `load_injuries` (desde 2009), `load_rosters_weekly` (desde 2002) y `load_contracts`. Pesan menos de 150 MB, se leen en Polars directo y ya los usaste en la tesis. La limpieza principal es traducir códigos de roster a estados.

**Complejidad.** 2.5 de 5. Álgebra de matrices y conjugados; lo delicado es la definición de estados.

**Tiempo.** 8 a 10 días.

**Riesgos.**

- Los códigos de roster pueden ser ambiguos (IR, PUP, NFI, suspensión).
- Las reglas de IR imponen semanas mínimas fuera, lo que rompe la falta de memoria. Si H3 se rechaza por eso, es un hallazgo, no un fracaso.
- Cercanía con la tesis. Se mitiga porque aquí no hay *tracking* ni jugadas.

**Presentación.** Muy contable: "¿Cuánto cobrarías por asegurar el salario de este jugador?" se entiende sin saber de fútbol americano.

**Elígela si** quieres la combinación más redonda de temario, bayesiana y velocidad, con datos que ya dominas.

---

## 2. Goles como proceso de Poisson en vivo (fútbol)

**Problema.** ¿Cómo cambia la probabilidad de ganar durante el partido, después de un gol o de una roja?

**Cómo se hace hoy.** Dixon y Coles (1997): un Poisson estático sobre el marcador final.

**Qué haríamos.**

- Los goles de cada equipo son procesos de Poisson no homogéneos. Su intensidad depende del minuto, del marcador y de las expulsiones.
- La diferencia de goles es una cadena en tiempo continuo, y de ahí sale la probabilidad de victoria en vivo.
- Se compara contra el modelo estático. Opcionalmente se revisa si la probabilidad resultante es martingala.

**Temario.**

- Poisson: núcleo (no homogéneo, superposición, adelgazamiento).
- Markov: parcial (el proceso de marcador).
- Martingalas: opcional.

**Bayesiana.** Media. Ataque y defensa por equipo con previa Gamma; si se hace jerárquico, ya pide MCMC.

**Datos.** StatsBomb *open data* (Mundiales, Euros, algunas ligas), en JSON por competencia. Los datos de Liga MX del hackathon no se pueden reutilizar porque tienen licencia del evento.

**Complejidad.** 3 de 5.

**Tiempo.** 9 a 11 días.

**Riesgos.**

- Pocos goles por partido, así que las estimaciones son ruidosas.
- Sesgo de selección en *open data*.
- Choque con el hackathon: es fútbol la misma semana, con el desgaste que eso implica.

**Presentación.** Muy buena con el Mundial 2026 fresco.

**Elígela si** prefieres fútbol a la NFL. Es el plan B: reutiliza `nucleo/` (Gamma-Poisson y cadenas) y solo cambia el módulo de aplicación.

---

## 3. Homicidios municipales: rankings que engañan

**Problema.** Las listas de "municipios más violentos" ordenan por tasa cruda. Un municipio de 3,000 habitantes con 2 homicidios aparece arriba por puro ruido, y la lista no dice si la violencia es persistente o pasajera.

**Cómo se hace hoy.** Tasa por 100 mil habitantes, ordenada.

**Qué haríamos.**

- Homicidios por municipio y año como Poisson con tasa Gamma. El posterior encoge las tasas de los municipios chicos hacia la media de su estado; es el problema clásico de los mapas de tasas de cáncer.
- Con las tasas encogidas se discretiza en niveles (bajo, medio, alto y crítico) y se estima la cadena de transición año con año.
- La cadena da la persistencia, el tiempo esperado para salir del nivel crítico (primer paso) y la distribución estacionaria, es decir, hacia dónde converge el país si nada cambia.

**Temario.**

- Markov: núcleo (estacionaria, primer paso, ergodicidad).
- Poisson: parcial (conteos agregados, no tiempos de llegada).
- Martingalas y browniano: nada.

**Bayesiana.** Fuerte: Bayes empírico Gamma-Poisson.

**Datos.** Incidencia municipal del SESNSP 2015 a 2025 (ya la bajaste en PPII; cuenta carpetas, no víctimas) y proyecciones de población de CONAPO. Hay que cruzar claves INEGI.

**Complejidad.** 2.5 de 5.

**Tiempo.** 8 a 10 días.

**Riesgos.**

- Las carpetas no son víctimas, y hay subregistro.
- Los cortes de nivel son arbitrarios y piden análisis de sensibilidad.
- La propiedad de Markov en niveles anuales es discutible.
- El tema es pesado para presentar.

**Presentación.** Fuerte en mensaje (el ranking oficial engaña), pero sombría.

**Elígela si** te interesa más la política pública que el deporte.

---

## 4. ¿Por qué siempre tiembla el 19 de septiembre?

**Problema.** En México se cree que septiembre es "mes de sismos" porque 1985, 2017 y 2022 cayeron el 19. Además, la probabilidad de un sismo grande se comunica mal.

**Cómo se hace hoy.** Con anécdota y miedo. En el otro extremo, con modelos sismológicos especializados.

**Qué haríamos.**

- Los sismos de magnitud 7 o más en México son un proceso de Poisson. Por la uniformidad condicional de los tiempos de llegada se calcula qué tan raro es que tres caigan en la misma fecha en 40 años, un problema de cumpleaños.
- Se prueba la estacionalidad comparando Poisson homogéneo contra no homogéneo por mes.
- Un posterior Gamma de la tasa da la probabilidad predictiva de al menos un sismo M7+ en los próximos N años, que es la cantidad que usa un bono catastrófico.

**Temario.**

- Poisson: núcleo y de libro (uniformidad condicional, adelgazamiento por magnitud, superposición).
- Markov: casi nada.
- Martingalas y browniano: nada.

**Bayesiana.** Media: Gamma-Poisson y predictiva binomial negativa.

**Datos.** Catálogo del USGS por API, por región, o catálogo del SSN. Muy chico.

**Complejidad.** 1.5 a 2 de 5.

**Tiempo.** 5 a 6 días.

**Riesgos.**

- Es delgado para un proyecto final: casi no usa Markov.
- Las réplicas violan independencia; hay que quitarlas con un método estándar (Gardner y Knopoff).
- La completitud del catálogo cambia con los años.

**Presentación.** La más llamativa de todas; engancha a cualquiera.

**Elígela si** el tiempo se aprieta mucho: es el plan de emergencia.

---

## 5. ¿Las probabilidades en vivo se mueven de más? (martingalas y browniano)

**Problema.** Las probabilidades de victoria en vivo (nflfastR, ESPN) y los precios de Polymarket se critican por "volátiles": 95% y al final pierden.

**Cómo se hace hoy.** Se evalúan con calibración y Brier score al final del partido.

**Qué haríamos.**

- Si la probabilidad es una creencia racional, es martingala. Entonces la suma esperada de sus cambios al cuadrado debe ser p₀(1 − p₀); es la prueba de exceso de movimiento de Augenblick y Rabin (2021). Se aplica a la probabilidad de victoria de nflfastR por partido y, opcionalmente, a mercados de Polymarket.
- Como referencia, el modelo browniano de diferencia de marcador de Stern (1994) da una probabilidad de victoria cerrada con la normal.

**Temario.**

- Martingalas: núcleo (incrementos ortogonales, paro opcional).
- Browniano: parcial a núcleo (modelo con deriva, probabilidad de cruce).
- Markov y Poisson: nada.

**Bayesiana.** Baja; se podría añadir una calibración bayesiana.

**Datos.** El *play-by-play* de nflverse trae `wp` y `vegas_wp`. La API de Polymarket tiene límites de peticiones, pero ya la usaste.

**Complejidad.** 3 de 5. La inferencia es sutil por la dependencia serial y pide *bootstrap* por partido.

**Tiempo.** 7 a 9 días.

**Riesgos.**

- Usa los temas de peso 8, que todavía no ves en clase: habría que adelantarse.
- Polymarket se acerca a finanzas.

**Presentación.** Muy buena: "¿Tu app de apuestas exagera?"

**Elígela si** quieres lo más elegante en teoría y no te importa adelantar temario.

---

## 6. ¿Existe la mano caliente en los pateadores de la NFL?

**Problema.** Tras dos fallos seguidos, aficionados y a veces el propio equipo piden cortar al pateador porque "está frío". ¿Un fallo predice el siguiente o es azar?

**Cómo se hace hoy.** Con el porcentaje de acierto de la temporada y las rachas recientes vistas a ojo. En la literatura está el debate de la mano caliente (Gilovich, Vallone y Tversky, 1985) y su corrección por el sesgo de muestras finitas (Miller y Sanjurjo, 2018).

**Qué haríamos.**

- Cada intento de gol de campo es un paso de una cadena de dos estados: acierto o fallo. Como la dificultad cambia con la distancia, la probabilidad base de cada intento sale de una logística por distancia, y lo que se modela es la desviación respecto a esa base.
- La prueba central es si la cadena es de orden 1 o si los intentos son independientes: razón de verosimilitud (Anderson y Goodman) y prueba de rachas con la corrección de Miller y Sanjurjo.
- Bajo independencia, la suma acumulada de (acierto − probabilidad base) es una martingala. Un detector tipo CUSUM sobre esa suma avisa cuando un pateador se sale de lo esperable.
- La habilidad de cada pateador tiene previa Beta. Así se encoge a los pateadores con pocos intentos hacia la liga y se separa "es malo" de "tuvo mala racha".

**Temario.**

- Markov: núcleo (orden de la cadena, rachas, estacionaria).
- Martingalas: parcial (suma de residuos y CUSUM).
- Poisson y browniano: nada.

**Bayesiana.** Fuerte y simple: Beta-Binomial.

**Datos.** *Play-by-play* de nflverse (`field_goal_attempt`, `kick_distance`, `field_goal_result`), de 1999 a 2025, con unos 1,000 intentos por temporada. Ya lo conoces.

**Complejidad.** 2 de 5.

**Tiempo.** 5 a 7 días.

**Riesgos.**

- Lo más probable es que no haya mano caliente. Un resultado nulo sigue siendo útil, pero es menos vistoso.
- Pocos intentos por pateador y temporada.
- Viento y estadio confunden la dificultad.

**Presentación.** Muy buena: "¿Cortarías a tu pateador después de dos fallos?"

**Elígela si** quieres el proyecto más corto y limpio con NFL, con un debate famoso detrás.

---

## Matriz comparativa (en orden del ranking)

Cobertura: núcleo = 1, parcial = 0.5, nada u opcional = 0. Puntaje = 10·Markov + 10·Poisson + 8·Martingalas + 8·Browniano. El máximo es 36; un proyecto bien enfocado ronda 15 a 20.

| Rank | Opción | Markov | Poisson | Mart. | BM | Puntaje temario | Bayes | Datos (facilidad) | Complejidad | Días | Riesgo principal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Lesiones NFL | núcleo | parcial | nada | nada | 15 | fuerte | 5/5 | 2.5 | 8 a 10 | Códigos de roster |
| 2 | Goles en vivo | parcial | núcleo | opcional | nada | 15 | media | 3/5 | 3 | 9 a 11 | Choque con hackathon |
| 3 | Homicidios | núcleo | parcial | nada | nada | 15 | fuerte | 4/5 | 2.5 | 8 a 10 | Cortes arbitrarios |
| 4 | Sismos 19-S | casi nada | núcleo | nada | nada | 10 | media | 5/5 | 1.5 a 2 | 5 a 6 | Delgado |
| 5 | Martingala en vivo | nada | nada | núcleo | parcial | 12 | baja | 4/5 | 3 | 7 a 9 | Temario adelantado |
| 6 | Mano caliente | núcleo | nada | parcial | nada | 14 | fuerte | 5/5 | 2 | 5 a 7 | Resultado nulo |

## Lectura del ranking

1. **Lesiones NFL** gana por equilibrio: temario, bayesiana, datos conocidos y una pregunta con respuesta en semanas y en dinero.
2. **Goles en vivo** es la de Poisson más fuerte y es deporte. Es el plan B si F1 no logra estados limpios.
3. **Homicidios** es la misma matemática que la 1, aplicada a política pública; tiene datos más sucios y un tema más pesado.
4. **Sismos** es el plan de emergencia: rápido y vistoso, pero delgado.
5. **Martingala en vivo** es la más elegante, pero se adelanta al temario.
6. **Mano caliente** es la más corta y limpia, pero lo más probable es que dé un resultado nulo.

## Fuera del ranking

- **Llamadas al 911 de la CDMX** (Poisson no homogéneo más una cola M/M/c para dimensionar operadores): no hay tiempos de atención para validar la cola.
- **Hospitalización multiestado** (datos abiertos de la Secretaría de Salud): mismo enfoque que la 1, pero la base pesa de 1 a 2 GB por año y no trae fechas de las transiciones intermedias.
