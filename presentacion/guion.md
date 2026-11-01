# Guion de la presentación (20 min)

Una fila por lámina de `main.tex`. Los tiempos suman 20 minutos y se ajustan después del ensayo cronometrado de E6.2. Las cifras no se repiten aquí: se leen de la lámina, que las toma de `resultados/tablas/cifras.tex`.

| # | Lámina | Min | Acumulado | Mensaje que debe quedar |
|---|---|---|---|---|
| 1 | Título | 0.5 | 0.5 | |
| 2 | Dos mariscales de campo, dos primas | 1.0 | 1.5 | Misma posición, primas muy distintas: ¿de dónde sale la diferencia? |
| 3 | Cómo se hace hoy | 1.0 | 2.5 | El porcentaje de juegos jugados mezcla suerte con propensión e ignora el estado actual |
| 4 | La propuesta | 1.0 | 3.5 | Cadena actuarial más dos capas bayesianas conjugadas |
| 5 | Datos | 1.0 | 4.5 | nflverse; por qué fuera 2016 y 2020; son reportes, no diagnósticos |
| 6 | Los estados | 1.5 | 6.0 | S, L, F, R y X: la cadena de incapacidad de actuaría |
| 7 | M1: la cadena de la liga | 1.25 | 7.25 | Primer paso: la reserva casi siempre cuesta el resto del año |
| 8 | M2: credibilidad por posición | 1.25 | 8.5 | Las posiciones difieren en qué tan seguido se lesionan, no en cómo se recuperan |
| 9 | M3: fragilidad Poisson-Gamma | 1.5 | 10.0 | El historial propio pesa solo cuando hay exposición suficiente |
| 10 | ¿Se sostiene Markov? H1 a H3 | 1.5 | 11.5 | Se rechaza con efectos pequeños; el riesgo por duración casi no cambia las cifras |
| 11 | ¿Existe el jugador propenso? H4 | 1.0 | 12.5 | Sí, en todas las posiciones |
| 12 | ¿Propensión o edad y rol? H6 | 1.5 | 14.0 | Edad y rol suben el riesgo, pero la propensión persiste |
| 13 | La prima por posición | 1.0 | 15.0 | La respuesta para un jugador típico |
| 14 | La prima por jugador | 1.5 | 16.5 | Vuelta a la lámina 2: la fragilidad explica la diferencia |
| 15 | Validación fuera de muestra: H5 | 1.5 | 18.0 | Menos error, sin sesgo y bien calibrado frente a M0 |
| 16 | Limitaciones | 1.0 | 19.0 | Sin maquillaje |
| 17 | Conclusiones | 1.0 | 20.0 | *Injury prone* se vuelve una cantidad que se puede tarificar |

La lámina 12 es de la v2. Para hacerle espacio, M1, M2, H1 a H3 y la prima por posición se acortaron; si en el ensayo sobra tiempo, se devuelve primero a H1 a H3. Las seis láminas de respaldo (derivaciones, primas de los jugadores de ejemplo, absorción por posición, H6 por posición, primas con M3x y validación) no cuentan en el tiempo y se usan solo si preguntan.

## Qué decir en cada lámina

**2. Dos mariscales de campo.** Empezar con el resultado. Son dos QB titulares y asegurar el salario de uno cuesta varias veces más, en proporción, que el del otro. La plática es para explicar de dónde sale esa diferencia y por qué el porcentaje de juegos jugados no la ve. Cerrar con las dos preguntas del proyecto.

**3. Cómo se hace hoy.** Los tres defectos, cada uno con un ejemplo de una línea. Un novato con dos semanas perdidas en su única temporada tiene un porcentaje malo sin que eso diga nada. Un jugador sano y uno que hoy entró a la reserva tienen el mismo porcentaje. Y el porcentaje no dice cuánto dura una lesión.

**4. La propuesta.** Leer el diagrama de izquierda a derecha. M1 da la dinámica, M2 ajusta por posición y M3 por jugador. Insistir en que todo es conjugado, así que no hay simulación MCMC ni caja negra. M0 es la práctica actual y sirve de línea base.

**5. Datos.** Las cuatro tablas en una frase. Explicar por qué no están 2016 y 2020: en esos años los datos se registran con otras reglas, y mezclarlos haría pasar un cambio de definición por un cambio en las lesiones. Ajuste hasta 2023 y validación en 2024 y 2025. Leer de pasada la nota de los nueve grupos de posición, porque las figuras de después usan esas siglas.

**6. Los estados.** Recorrer la cadena. L y F salen del reporte semanal; R de las listas médicas del roster. X es absorbente y equivale al fin de la póliza. Decir que es la misma estructura que el modelo de incapacidad de un seguro de salud: sano, enfermo, inválido y muerto.

**7. M1.** La diagonal domina, como se espera en escala semanal. Leer los tres tiempos de regreso y quedarse en el de la reserva: el promedio es alto, pero lo importante es que pocos vuelven en la misma temporada. Mencionar que todo sale de la matriz fundamental y del análisis de primer paso del curso.

**8. M2.** La fórmula es la de credibilidad de Bühlmann: la media posterior pondera la posición y la liga con Z. El dato interesante son las κ. En la fila S es baja, así que cada posición conserva su riesgo; en las filas de lesión es alta, así que la recuperación se parece entre posiciones. Señalar en la figura las dos posiciones de los extremos.

**9. M3.** Es el modelo de Greenwood y Yule de 1920 para accidentes. La credibilidad aparece otra vez, ahora con las semanas sano. En la figura: los puntos naranjas a la izquierda son jugadores con poca exposición y tasas extremas; los azules los encoge hacia 1. Solo a la derecha la fragilidad se separa de 1.

**10. H1 a H3.** Con tantas transiciones todo sale significativo, así que lo relevante es el efecto. H1 y H2 se rechazan con efectos mínimos. En H3, F no tiene memoria; R muestra las estancias mínimas de la lista de lesionados y S una recaída al volver. Remate: recalculando con el riesgo por duración, las semanas esperadas apenas cambian, así que nos quedamos con Markov por sencillez.

**11. H4.** Si la tasa fuera común, la varianza sería igual a la media; en todas las posiciones es mayor. La binomial negativa gana y el valor p usa la mezcla de Self y Liang porque la nula está en la frontera. Advertir que la exposición está en semanas y no en jugadas.

**12. H6.** La pregunta natural después de H4: ¿el propenso es solo mayor o más titular que los demás? M3x mete edad, rol previo y novato en la tasa de lesión, y la fragilidad se queda con lo que sobra. En la figura, la edad sube el riesgo poco a poco y el rol pesa más. Pero juntas explican una parte pequeña de la variación entre jugadores, y la propensión persiste en todas las posiciones. Precisar que el rol es el de la temporada anterior: la carga de cada semana no se mide, así que lo explicado es un piso. Si preguntan por la predicción: fuera de muestra M3x casi no cambia nada; donde sí cambia es en la prima de un veterano titular (respaldo de primas con M3x).

**13. Prima por posición.** Explicar la fórmula: salario por partido por las semanas esperadas en F o R, sumando probabilidades de ocupación. Leer los extremos y el valor de QB, que conecta con la lámina 2.

**14. Prima por jugador.** Volver a los dos QB. La posición es la misma, así que la diferencia sale toda de la fragilidad. El intervalo muestra la incertidumbre y el recargo la cobra, de modo que el precio sube donde hay menos información.

**15. Validación.** Primero el error de temporada, que es la métrica relevante para el seguro, con su intervalo bootstrap por jugador. Luego el sesgo: M0 subestima las semanas perdidas. En la figura, M2+M3 sigue la diagonal y M0 promete más disponibilidad de la que hay. La línea de M2+M3x solo se menciona: con edad y rol el error es prácticamente el mismo.

**16. Limitaciones.** Decirlas sin rodeos y en orden de importancia: reportes de los equipos, exposición en semanas (M3x controla el rol previo, no las jugadas de cada semana), estancias mínimas de la reserva y el estado de salida que el seguro no cubre.

**17. Conclusiones.** Cuatro ideas: el modelo responde las dos preguntas, los supuestos se sostienen en lo que importa, la propensión persiste después de edad y rol, y gana fuera de muestra. Cerrar con la frase de la lámina: la etiqueta *injury prone* se vuelve una cantidad con incertidumbre que se puede tarificar.

## Preguntas probables

- **¿Por qué Markov si se rechaza?** Por el tamaño del efecto: el riesgo por duración cambia poco las semanas esperadas. Lámina 10.
- **¿Por qué no un modelo de aprendizaje automático?** Porque las preguntas son de tiempos y probabilidades de estado, que la cadena responde en forma cerrada y explicable. Además, el objetivo es tarificar con incertidumbre, no solo predecir.
- **¿Cómo se eligieron los jugadores de ejemplo?** Con una regla fija en el código: estrella más frágil, estrella más durable, QB mejor pagado y RB mejor pagado. Respaldo de primas.
- **¿Qué pasa con quienes salen del roster?** La validación los quita y renormaliza; el seguro no cubre esas salidas. Lámina 16.
- **¿No será que los propensos son los veteranos o los titulares?** Es justo H6: edad y rol suben el riesgo pero explican poco de la variación, y la propensión persiste. Lámina 12 y respaldo de H6.
- **¿Por qué el rol de la temporada anterior y no el de la actual?** Porque el actual no se conoce al vender la póliza y depende de las lesiones de esa misma temporada; promediarlo sobre todos los partidos haría que una lesión bajara el rol.
- **Derivaciones de primer paso, matriz fundamental o conjugados:** lámina de respaldo.
