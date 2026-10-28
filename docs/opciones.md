# Opciones de proyecto

Ocho ideas evaluadas antes de elegir. Los criterios son los del curso y los nuestros: cubrir el temario (Markov y Poisson pesan 10; martingalas y browniano pesan 8), meter bayesiana, poder hacerlo solo en unas dos semanas y que no sea finanzas. Además, cada idea tiene que resolver algo que hoy se hace de una forma más burda.

Para cada opción: el problema, cómo se hace hoy, qué haríamos, qué parte del temario usa, datos, complejidad, tiempo, riesgos y cuándo conviene elegirla. Al final hay una matriz comparativa.

**Escalas.** Complejidad de 1 (cuaderno de ejercicios) a 5 (tema de posgrado). Tiempo en días efectivos de trabajo individual. Cobertura del temario: núcleo = la opción gira alrededor de ese tema; parcial = aparece en un componente; nada = no aparece.

---

## 1. Lesiones NFL como modelo multiestado actuarial (elegida para empezar)

**Problema.** ¿Cuántas semanas estará disponible un jugador y cuánto costaría asegurar su salario contra lesión?

**Cómo se hace hoy.** Se usa el porcentaje de juegos jugados y la etiqueta *injury prone*. Ese número mezcla mala suerte con propensión real, ignora el estado actual del jugador (no es lo mismo estar en IR que estar Questionable) y con pocas temporadas es muy ruidoso.

**Qué haríamos.**

- Cadena semanal con cinco estados: S disponible, L limitado, F fuera, R reserva por lesión y X salida (absorbente). Es la cadena sano, lesionado, incapacitado y muerto del modelo actuarial de incapacidad (Haberman y Pitacco, 1999).
- Las filas de la matriz tienen previa Dirichlet centrada en la liga y posterior por posición. Esto es credibilidad de Bühlmann en versión bayesiana.
- Las lesiones por jugador son Poisson con tasa Gamma. Es el modelo de propensión a accidentes de Greenwood y Yule (1920), el origen histórico de la binomial negativa.
- Con la cadena se calculan semanas esperadas disponibles (P^n), tiempo de regreso (primer paso), esperanza de vida en la liga (matriz fundamental) y la prima pura de un seguro de salario.

**Temario.** Markov núcleo: clasificación de estados, absorción, matriz fundamental y primer paso. Poisson parcial: conteos Poisson-Gamma y la prueba de que la permanencia es geométrica, que es el análogo discreto de la exponencial sin memoria. Martingalas y browniano: nada.

**Bayesiana.** Fuerte y toda conjugada: Dirichlet-multinomial y Gamma-Poisson.

**Datos.** `nflreadpy` trae `load_injuries` (desde 2009), `load_rosters_weekly` (desde 2002) y `load_contracts`. Son menos de 150 MB, en Polars directo, y ya los usaste en la tesis. La limpieza principal es traducir códigos de roster a estados.

**Complejidad.** 2.5 de 5. Álgebra de matrices y conjugados; lo delicado es la definición de estados.

**Tiempo.** De 8 a 10 días.

**Riesgos.**

- Los códigos de roster pueden ser ambiguos (IR, PUP, NFI, suspensión).
- Las reglas de IR cambiaron: hay mínimos de semanas fuera, y eso rompe la falta de memoria. Si H3 se rechaza por eso, es un hallazgo y no un fracaso.
- Cercanía con la tesis. Se mitiga porque aquí no hay *tracking* ni jugadas.

**Presentación.** Muy contable: "¿Cuánto cobrarías por asegurar el salario de este jugador?" se entiende sin saber de fútbol americano.

**Elígela si** quieres la combinación más redonda de temario, bayesiana y velocidad, con datos que ya dominas.

---

## 2. Ecobici: cuántas bicis dejar en cada estación

**Problema.** Las estaciones se vacían o se llenan en hora pico; el usuario no encuentra bici o no puede dejarla.

**Cómo se hace hoy.** El rebalanceo con camiones usa promedios históricos o reglas fijas tipo "dejarla a la mitad".

**Qué haríamos.**

- Retiros y arribos por estación son procesos de Poisson no homogéneos con tasa por hora. La tasa se estima con Gamma-Poisson para no sobreajustar estaciones con pocos datos.
- El inventario de la estación es una cadena de nacimiento y muerte entre 0 y la capacidad.
- Para cada nivel inicial a las 6 a.m. se calcula la probabilidad de quedar vacía o llena durante la mañana. El nivel óptimo es el que minimiza viajes perdidos esperados (idea de Raviv y Kolka, 2013).
- Se valida reproduciendo los viajes reales de un mes con distintos niveles iniciales.

**Temario.** Poisson núcleo: no homogéneo, superposición y adelgazamiento. Markov núcleo: nacimiento y muerte, que puede hacerse en tiempo discreto si el curso no llega a tiempo continuo. Martingalas y browniano: nada.

**Bayesiana.** Media: Gamma-Poisson por estación y hora.

**Datos.** Datos abiertos de Ecobici: un CSV por mes de unos 100 MB con estación, fecha y hora de retiro y arribo. Las capacidades vienen del GBFS en vivo. Uno o dos meses bastan. El formato de columnas cambia entre años.

**Complejidad.** 3 de 5. La cadena con tasas que cambian por hora requiere resolver ecuaciones de Kolmogorov o simular.

**Tiempo.** De 9 a 11 días.

**Riesgos.**

- Demanda censurada: cuando la estación está vacía nadie puede retirar, así que los datos subestiman la demanda justo donde importa.
- El inventario real no se observa.
- Las capacidades actuales pueden no ser las de la fecha estudiada.

**Presentación.** La más visual: mapa de la CDMX, problema cotidiano, recomendación accionable por estación.

**Elígela si** quieres la cobertura más pura de los dos temas de mayor peso y alejarte de la NFL, aceptando un dominio nuevo.

---

## 3. Homicidios municipales: rankings que engañan

**Problema.** Las listas de "municipios más violentos" ordenan por tasa cruda. Un municipio de 3,000 habitantes con 2 homicidios aparece arriba por puro ruido, y la lista no dice si la violencia es persistente o pasajera.

**Cómo se hace hoy.** Tasa por 100 mil habitantes, ordenada.

**Qué haríamos.**

- Homicidios por municipio y año como Poisson con tasa Gamma. El posterior encoge las tasas de municipios chicos hacia la media del estado: es el problema clásico de los mapas de tasas de cáncer.
- Con las tasas encogidas se discretiza en niveles (bajo, medio, alto, crítico) y se estima la cadena de transición año con año.
- Con la cadena se obtiene la persistencia, el tiempo esperado para salir del nivel crítico (primer paso) y la distribución estacionaria, es decir, hacia dónde converge el país si nada cambia.

**Temario.** Markov núcleo: estacionaria, primer paso, ergodicidad. Poisson parcial: conteos agregados, no tiempos de llegada. Martingalas y browniano: nada.

**Bayesiana.** Fuerte: Bayes empírico Gamma-Poisson.

**Datos.** SESNSP incidencia municipal 2015 a 2025 (ya la bajaste en PPII; son carpetas, no víctimas) y proyecciones de población de CONAPO. Hay que cruzar claves INEGI.

**Complejidad.** 2.5 de 5.

**Tiempo.** De 8 a 10 días.

**Riesgos.**

- Carpetas de investigación no son víctimas, y hay subregistro.
- Los cortes de nivel son arbitrarios, así que hace falta análisis de sensibilidad.
- La propiedad de Markov en niveles anuales es discutible.
- Tema pesado para una presentación.

**Presentación.** Fuerte en mensaje (el ranking oficial engaña) pero sombría.

**Elígela si** te interesa más la política pública que el deporte y quieres reutilizar lo que aprendiste del SESNSP.

---

## 4. ¿Por qué siempre tiembla el 19 de septiembre?

**Problema.** En México se cree que septiembre es "mes de sismos" porque 1985, 2017 y 2022 cayeron el 19. Además, la probabilidad de un sismo grande en los próximos años se comunica mal.

**Cómo se hace hoy.** Anécdota y miedo; en el otro extremo, modelos sismológicos especializados.

**Qué haríamos.**

- Sismos de magnitud 7 o más en México como proceso de Poisson. Por la uniformidad condicional de los tiempos de llegada se calcula qué tan raro es que tres caigan en la misma fecha en 40 años: es un problema de cumpleaños.
- Se prueba estacionalidad comparando Poisson homogéneo contra no homogéneo por mes.
- Un posterior Gamma de la tasa da la probabilidad predictiva de al menos un sismo M7 o más en los próximos N años, que es la cantidad que usa un bono catastrófico.

**Temario.** Poisson núcleo y de libro: uniformidad condicional, adelgazamiento por magnitud, superposición. Markov casi nada. Martingalas y browniano: nada.

**Bayesiana.** Media: Gamma-Poisson y predictiva binomial negativa.

**Datos.** Catálogo del USGS por API, por región, o catálogo del SSN. Muy chico.

**Complejidad.** 1.5 a 2 de 5.

**Tiempo.** De 5 a 6 días.

**Riesgos.**

- Delgado para un proyecto final: casi no usa Markov.
- Las réplicas violan independencia, así que hay que quitarlas con un método estándar (Gardner y Knopoff).
- La completitud del catálogo cambia con los años.

**Presentación.** La más llamativa de todas; se engancha a cualquiera.

**Elígela si** el tiempo se aprieta mucho o quieres un proyecto muy vistoso y muy seguro, aceptando poca profundidad en Markov.

---

## 5. ¿Las probabilidades en vivo se mueven de más? (martingalas y browniano)

**Problema.** Las probabilidades de victoria en vivo (nflfastR, ESPN) y los precios de Polymarket se critican por "volátiles": 95% y al final pierden.

**Cómo se hace hoy.** Se evalúan con calibración y Brier score al final del partido.

**Qué haríamos.**

- Si la probabilidad es una creencia racional, es martingala. Entonces la suma esperada de sus cambios al cuadrado debe ser p₀(1 − p₀) (prueba de exceso de movimiento de Augenblick y Rabin, 2021). Se aplica a la probabilidad de victoria de nflfastR por partido y, opcionalmente, a mercados de Polymarket.
- Como referencia, el modelo browniano de diferencia de marcador de Stern (1994) da una probabilidad de victoria cerrada con la normal.

**Temario.** Martingalas núcleo: incrementos ortogonales y paro opcional. Browniano parcial a núcleo: modelo con deriva y probabilidad de cruce. Markov y Poisson: nada.

**Bayesiana.** Baja; podría añadirse una calibración bayesiana.

**Datos.** El *play-by-play* de nflverse trae `wp` y `vegas_wp`. La API de Polymarket para historiales de precio tiene límites de peticiones, pero ya la usaste.

**Complejidad.** 3 de 5. La inferencia es sutil por la dependencia serial; hay que hacer *bootstrap* por partido.

**Tiempo.** De 7 a 9 días.

**Riesgos.**

- Usa los temas que pesan 8 y que todavía no ves en clase: habría que adelantarse.
- Polymarket se acerca a finanzas.

**Presentación.** Muy buena: "¿Tu app de apuestas exagera?"

**Elígela si** quieres lo más elegante en teoría y no te importa adelantar temario.

---

## 6. Goles como proceso de Poisson en vivo (fútbol)

**Problema.** ¿Cómo cambia la probabilidad de ganar durante el partido, después de un gol o una roja?

**Cómo se hace hoy.** Dixon y Coles (1997): Poisson estático sobre el marcador final.

**Qué haríamos.**

- Goles de cada equipo como Poisson no homogéneos cuya intensidad depende del minuto, del marcador y de las expulsiones.
- La diferencia de goles es una cadena en tiempo continuo; de ahí sale la probabilidad de victoria en vivo.
- Se compara contra el modelo estático y, opcionalmente, se revisa si la probabilidad resultante es martingala.

**Temario.** Poisson núcleo: no homogéneo, superposición, adelgazamiento. Markov parcial: proceso de marcador. Martingalas opcional.

**Bayesiana.** Media: ataque y defensa por equipo con previa Gamma, que si se hace jerárquico ya pide MCMC.

**Datos.** StatsBomb *open data* (Mundiales, Euros, algunas ligas), en JSON y por competencia. Los datos de Liga MX del hackathon no se pueden reutilizar porque tienen licencia del evento.

**Complejidad.** 3 de 5.

**Tiempo.** De 9 a 11 días.

**Riesgos.**

- Pocos goles por partido, estimaciones ruidosas.
- Sesgo de selección en *open data*.
- Choque con el hackathon (fútbol, misma semana, desgaste).

**Presentación.** Muy buena con el Mundial 2026 fresco.

**Elígela si** prefieres fútbol a la NFL y el desgaste del hackathon no te preocupa.

---

## 7. Llamadas al 911 en la CDMX: cuántos operadores por hora

**Problema.** Dimensionar operadores del C5 para que el tiempo de espera no se dispare en las horas pico.

**Cómo se hace hoy.** Turnos fijos según volumen promedio.

**Qué haríamos.**

- Llamadas como Poisson no homogéneo por hora y día, con tasa Gamma-Poisson.
- Cola M/M/c (cadena de nacimiento y muerte) para calcular la espera y la probabilidad de esperar más de un minuto.
- Con eso, operadores mínimos por hora.

**Temario.** Poisson núcleo. Markov parcial: cola como cadena de nacimiento y muerte, que es más de tiempo continuo de lo que quizá cubra el curso.

**Bayesiana.** Media.

**Datos.** Portal de datos abiertos de la CDMX, llamadas al 911 del C5. No hay tiempos de atención ni plantilla real, así que no hay con qué validar la cola.

**Complejidad.** 3 de 5.

**Tiempo.** De 8 a 10 días.

**Riesgos.** El supuesto de servicio exponencial no se puede contrastar; el resultado es un ejercicio y no una propuesta validada.

**Presentación.** Media.

**Elígela si** te atrae la operación de servicios públicos y aceptas una validación débil.

---

## 8. Hospitalización como modelo multiestado (datos abiertos de salud)

**Problema.** Trayectorias de pacientes: ambulatorio, hospitalizado, intubado, defunción o alta, con probabilidades por edad y comorbilidad.

**Cómo se hace hoy.** Tasas de letalidad crudas o regresión logística de defunción.

**Qué haríamos.** Es la misma cadena multiestado que la opción 1, pero en salud, con Dirichlet por grupo de edad.

**Temario.** Markov núcleo. Poisson poco.

**Bayesiana.** Fuerte.

**Datos.** Datos abiertos de la Secretaría de Salud (base COVID). Es de 1 a 2 GB por año, pesada con tu red. Solo trae fechas de síntomas, ingreso y defunción; no hay fechas de intubación ni de UCI, así que las transiciones intermedias no se observan en el tiempo.

**Complejidad.** 2.5 de 5.

**Tiempo.** De 9 a 11 días.

**Riesgos.** Faltan fechas intermedias, el tema COVID está muy visto y la descarga es lenta.

**Presentación.** Media.

**Elígela si** la opción 1 se cae por la cercanía con la tesis y quieres conservar el enfoque actuarial.

---

## Matriz comparativa

Para cobertura del temario: núcleo = 1, parcial = 0.5, nada = 0. Puntaje = 10·Markov + 10·Poisson + 8·Martingalas + 8·Browniano. El máximo posible es 36; un proyecto bien enfocado ronda 15 a 20.

| # | Opción | Markov | Poisson | Mart. | BM | Puntaje temario | Bayes | Datos (facilidad) | Complejidad | Días | Riesgo principal |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Lesiones NFL | núcleo | parcial | nada | nada | 15 | fuerte | 5/5 | 2.5 | 8 a 10 | Códigos de roster; cercanía con tesis |
| 2 | Ecobici | núcleo | núcleo | nada | nada | 20 | media | 4/5 | 3 | 9 a 11 | Demanda censurada |
| 3 | Homicidios | núcleo | parcial | nada | nada | 15 | fuerte | 4/5 | 2.5 | 8 a 10 | Cortes arbitrarios; tema pesado |
| 4 | Sismos 19-S | casi nada | núcleo | nada | nada | 10 | media | 5/5 | 1.5 a 2 | 5 a 6 | Delgado |
| 5 | Martingala en vivo | nada | nada | núcleo | parcial | 12 | baja | 4/5 | 3 | 7 a 9 | Temario adelantado |
| 6 | Goles en vivo | parcial | núcleo | opcional | nada | 15 | media | 3/5 | 3 | 9 a 11 | Choque con hackathon |
| 7 | 911 CDMX | parcial | núcleo | nada | nada | 15 | media | 3/5 | 3 | 8 a 10 | Validación débil |
| 8 | Hospitalización | núcleo | poco | nada | nada | 12.5 | fuerte | 2/5 | 2.5 | 9 a 11 | Faltan fechas |

## Lectura de la matriz

- **Ecobici (2)** es la que mejor cubre el temario: los dos temas de 10 son núcleo. Cuesta un dominio nuevo y el problema de la demanda censurada.
- **Lesiones NFL (1)** empata en temario con varias, pero gana en bayesiana, en facilidad de datos y en afinidad contigo. Es la más segura para dos semanas y la que más conecta con lo que viste en la clase de actuaría.
- **Homicidios (3)** es la gemela de la 1 en política pública: misma matemática, datos un poco más sucios y un tema más pesado.
- **Sismos (4)** es el plan de emergencia: rápido y vistoso, pero delgado.
- **Martingala en vivo (5)** es la más elegante, pero apuesta por temas que todavía no ves.
- **Goles (6), 911 (7) y hospitalización (8)** son variantes razonables, cada una con un defecto concreto (desgaste del hackathon, falta de validación, falta de fechas).

**Recomendación.** Seguir con la 1. Si a mitad de F1 los códigos de roster no permiten construir estados limpios, el cambio natural es a la 2 (Ecobici): reutiliza `nucleo/` completo (Markov, Gamma-Poisson) y solo cambia `lesiones/` por un módulo `ecobici/`.
