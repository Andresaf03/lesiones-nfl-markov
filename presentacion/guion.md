# Guion de la presentación (20 min)

Las láminas están en `presentacion.pptx` (con `/estilo-presentacion`; se importan a Google Slides con Archivo → Importar diapositivas) y su PDF en `entregables/presentacion.pdf`. Siguen el orden de las notas del profesor: problema, solución, modelo, parámetros, resultado e información, y el hallazgo como conclusión.

Lo que se dice en cada lámina va en sus notas, que `presentacion.js` también escribe en [`discurso.md`](discurso.md) con las cifras de `resultados/tablas/cifras.json`. Los minutos de abajo son las palabras de cada nota a 125 por minuto más unos 5 segundos de transición; suman 19.8. Las cifras no se repiten aquí: se leen de la lámina y de sus notas.

| # | Nota del profesor | Lámina | Min | Acumulado | Mensaje que debe quedar |
|---|---|---|---|---|---|
| 1 | | Portada | 0.4 | 0.4 | |
| 2 | Problema | Dos MVPs, dos primas | 1.3 | 1.7 | Misma posición, primas muy distintas: ¿de dónde sale la diferencia? |
| 3 | Problema y solución | Hoy se mide con un promedio | 1.2 | 2.9 | El porcentaje mezcla suerte con propensión y no ve el estado; la propuesta es la cadena actuarial con dos capas conjugadas |
| 4 | Información | Datos públicos de nflverse | 1.2 | 4.1 | Datos abiertos, consistentes entre fuentes; son reportes, no diagnósticos |
| 5 | Modelo | Del proceso estocástico a la NFL | 1.3 | 5.4 | Cada herramienta del curso tiene una traducción y responde una pregunta de negocio |
| 6 | Modelo | Cinco estados por semana | 1.2 | 6.6 | S, L, F, R y X: la cadena de incapacidad de la actuaría |
| 7 | Modelo | Tres capas y una prima | 1.2 | 7.8 | M1, M2, M3 y la prima, con sus tres supuestos |
| 8 | Parámetros | M1: la reserva cuesta el resto del año | 1.4 | 9.2 | El primer paso y la matriz fundamental, sin simular |
| 9 | Parámetros | M2: cada posición, su frecuencia | 1.4 | 10.6 | Las posiciones difieren en qué tan seguido se lesionan, no en cómo se recuperan |
| 10 | Parámetros | M3: suerte o propensión | 1.2 | 11.8 | El historial propio pesa solo con exposición suficiente |
| 11 | Resultado | ¿Aguanta Markov? | 1.3 | 13.1 | Se rechaza con efectos pequeños; la duración casi no cambia las cifras |
| 12 | Resultado | La propensión no es solo edad | 1.3 | 14.4 | Edad y rol suben el riesgo, pero la propensión persiste |
| 13 | Resultado | La prima, jugador por jugador | 1.4 | 15.8 | Vuelta a la lámina 2: la fragilidad explica la diferencia |
| 14 | Resultado | Predice mejor que el promedio | 1.5 | 17.3 | Menos error, sin sesgo y bien calibrado frente al porcentaje |
| 15 | **Conclusión** | **El hallazgo** | 1.2 | 18.5 | La propensión a lesionarse es real, persiste y se puede cobrar |
| 16 | Conclusión | Conclusiones | 1.3 | 19.8 | Cada jugador tiene su prima, el salario de las semanas que se espera que pierda; límites y siguiente paso |

Las ocho láminas de respaldo (primas de los ejemplos, los dos MVPs, validación, absorción por posición, limitaciones, derivaciones, prima por posición y H6 por posición) van después de «Gracias», no cuentan en el tiempo y se usan solo si preguntan. Si en el ensayo falta tiempo, se acorta primero el detalle de los estados (lámina 6); si sobra, lo aprovechan mejor la traducción del curso (lámina 5) y el hallazgo (lámina 15).

## Ensayo

Falta el ensayo en voz alta de Andrés con cronómetro (E6.2). Las notas dan 18.5 minutos a 125 palabras por minuto; con las transiciones, 19.8. A más de 135 palabras por minuto quedaría corto, así que conviene no acelerar.

## Preguntas probables

- **¿Por qué Markov si se rechaza?** Por el tamaño del efecto: el riesgo por duración cambia poco las semanas esperadas. Lámina 11.
- **¿Qué sería el semi-Markov?** Un modelo en el que la probabilidad de salir de un estado depende de cuántas semanas lleva el jugador en él, como pasa en la reserva por su estancia mínima. Se puede armar dentro de una cadena de Markov partiendo R en estados por duración (primera semana, segunda, y así). Lámina 11 y respaldo de limitaciones.
- **¿Qué es exactamente la prima?** La prima pura es lo que el seguro espera pagar: el salario por partido por las semanas que se espera que el jugador pase en F o R. Como porcentaje del salario, es la fracción esperada de partidos en F o R. La prima con recargo es un percentil alto de su posterior, el que dice el pie de la lámina 13. Láminas 7 y 13.
- **¿Por qué no un modelo de aprendizaje automático?** Porque las preguntas son de tiempos y probabilidades de estado, que la cadena responde en forma cerrada y explicable. Además, el objetivo es tarificar con incertidumbre, no solo predecir.
- **¿Cómo se eligieron los jugadores de ejemplo?** Lamar Jackson y Josh Allen, para la plática: los dos han sido MVP y su prima sale con el mismo método. Los cuatro del documento salen de una regla fija en el código: estrella más frágil, estrella más durable, QB mejor pagado y RB mejor pagado. Respaldo de los dos MVPs y de primas.
- **¿Qué pasa con quienes salen del roster?** La validación los quita y renormaliza; el seguro no cubre esas salidas. Respaldo de limitaciones.
- **¿No será que los propensos son los veteranos o los titulares?** Es justo H6: edad y rol suben el riesgo pero explican poco de la variación, y la propensión persiste. Lámina 12 y respaldo de H6.
- **¿Por qué el rol de la temporada anterior y no el de la actual?** Porque el actual no se conoce al vender la póliza y depende de las lesiones de esa misma temporada; promediarlo sobre todos los partidos haría que una lesión bajara el rol.
- **Derivaciones de primer paso, matriz fundamental o conjugados:** respaldo de derivaciones.
