# Discurso de la presentación

Generado por `presentacion.js` con las notas de cada lámina; no se edita a mano. Las cifras
salen de `resultados/tablas/cifras.json`. Los minutos son a 125 palabras por minuto.

Total: 2273 palabras, 18.2 minutos.

## 1. Portada (39 palabras, 0.31 min)

Buenas tardes. Soy Andrés Álvarez y les presento mi proyecto final: las lesiones en la NFL vistas como una cadena de Markov multiestado. La pregunta de fondo es cuánto vale la disponibilidad de un jugador y cuánto costaría asegurarla.

## 2. Dos mariscales, dos primas (151 palabras, 1.21 min)

Empiezo con el resultado. Matt Stafford y Patrick Mahomes juegan la misma posición, mariscal de campo, y ganan 55.0 y 64.0 millones de dólares al año. Según nuestro modelo, asegurar el salario de Matt Stafford contra lesiones durante una temporada cuesta 14.7% de lo que cobra; asegurar el de Patrick Mahomes, 5.4%. En proporción a su salario, el primero es 2.7 veces más caro. Ese es el problema: dos jugadores que en el papel se parecen tienen riesgos muy distintos, y la forma en que hoy se mide la disponibilidad no los distingue. Importa porque un equipo firma contratos de decenas de millones y sigue pagando el salario mientras el jugador está fuera, así que una lesión cuesta dinero desde la primera semana. Detrás hay dos preguntas concretas para un equipo o una aseguradora: cuántas semanas podemos esperar que un jugador esté disponible y cuánto cuesta cubrir las semanas que no.

## 3. Hoy se mide con un promedio (136 palabras, 1.09 min)

Hoy la respuesta habitual es el porcentaje de juegos jugados y, cuando es bajo, la etiqueta injury prone, propenso a lesionarse. Esa cifra falla en lo que importa. No separa la suerte de la propensión: un novato que se perdió dos semanas en su única temporada tiene un porcentaje malo sin que eso diga mucho. Tampoco ve el estado actual: un jugador sano y uno que hoy entró a la reserva por lesión pueden tener el mismo porcentaje, y no dice cuánto dura una lesión. Nuestra solución es modelar la disponibilidad semana a semana como una cadena de Markov con los estados de un seguro de incapacidad, con dos capas bayesianas encima: credibilidad por posición y fragilidad por jugador. Las dos son conjugadas, así que las posteriores tienen forma cerrada, sin MCMC y sin caja negra.

## 4. Datos públicos de nflverse (141 palabras, 1.13 min)

La información viene de nflverse, que publica datos abiertos de la NFL: reportes semanales de lesiones, rosters semanales, el calendario de partidos y los contratos de OverTheCap. Para la extensión usamos también la participación en las jugadas, los snaps, y la edad. Con eso construimos 267,853 semanas de jugador en 20,037 cadenas de temporada de 5,892 jugadores. El 99.5% de las designaciones del reporte encuentra su semana en los rosters, así que las dos fuentes cuentan la misma historia. Ajustamos con 2017 a 2019 y 2021 a 2023, y dejamos 2024 y 2025 para validar fuera de muestra. Quitamos 2016 y 2020 porque en esos años los datos se registran con otras reglas, y mezclarlos haría pasar un cambio de definición por un cambio en las lesiones. Y una advertencia desde el inicio: son reportes de los equipos, no diagnósticos médicos.

## 5. Del proceso estocástico a la NFL (150 palabras, 1.20 min)

Esta lámina resume cómo plasmamos el curso en otro campo: cada herramienta tiene una traducción y responde una pregunta concreta. La cadena de Markov es el estado semanal del jugador, y sus potencias dicen dónde estará las próximas semanas. El estado absorbente es la salida del roster, que para el seguro es el fin de la póliza. El análisis de primer paso da cuántas semanas tarda en volver a estar disponible, que es lo que un equipo necesita para decidir si espera al jugador o busca un reemplazo. Sumar las probabilidades de ocupación de los estados que pagan da las semanas cubiertas y, con eso, la prima. La Dirichlet es la credibilidad de Bühlmann, que acerca cada posición a la liga cuando tiene pocos datos. Y la Poisson-Gamma de Greenwood y Yule mide la propensión de cada jugador. Así el problema de negocio se traduce entero a objetos del curso.

## 6. Cinco estados por semana (139 palabras, 1.11 min)

Cada semana con partido el jugador está en uno de cinco estados. S es disponible, sin designación. L es limitado: el reporte de lesiones lo marca como dudoso. F es fuera: el reporte dice que no juega. R es la reserva médica, que incluye la lista de lesionados. Y X es la salida del roster, por corte, retiro o paso al equipo de práctica. X es absorbente: una vez que el jugador sale, la cadena termina, y si vuelve a firmar empieza una cadena nueva. L y F salen del reporte semanal y R de las listas médicas del roster; cuando una semana tiene varias señales, manda la más grave. Es la misma estructura del modelo de incapacidad que usa la actuaría, con estados de sano, enfermo, inválido y muerto, y por eso las herramientas del curso responden directamente.

## 7. Tres capas y una prima (140 palabras, 1.12 min)

El modelo tiene tres capas. M1 es la matriz de la liga por máxima verosimilitud: cuántas veces se pasó de un estado a otro entre todas las salidas del primero. M2 da a cada posición su propia matriz con una previa Dirichlet centrada en la liga; la media posterior pondera la posición y la liga con un peso que crece con los datos. M3 cuenta las lesiones de cada jugador y supone que son Poisson con una tasa propia, que a su vez es Gamma en su posición; su posterior vuelve a ser una credibilidad. La prima pura es el salario por partido por las semanas esperadas en F o R durante los 17 partidos. Los supuestos son tres: Markov de orden uno, probabilidades que no cambian en la temporada y permanencias sin memoria. Los ponemos a prueba más adelante.

## 8. M1: la reserva cuesta el resto del año (158 palabras, 1.26 min)

Con las 183,488 transiciones de entrenamiento estimamos la matriz de la liga. La diagonal domina, como se espera en una escala semanal. Lo interesante sale del análisis de primer paso: desde limitado, volver a estar disponible toma en promedio 3.6 semanas; desde fuera, 7.9; y desde la reserva, 36.5. Ese último número hay que leerlo con cuidado, porque solo el 37% de quienes entran a la reserva vuelve en la misma temporada. Es decir, la reserva casi siempre cuesta el resto del año. Además, un jugador sano llega a la reserva en algún momento de la temporada con probabilidad de 18%, casi uno de cada cinco. La matriz fundamental da otra cifra: un jugador sano pasa en promedio 99 semanas de partido en el roster antes de salir, unas 5.8 temporadas. Hay que leerla como el ritmo de salida dentro de la temporada, no como la duración de una carrera. Todo esto sale de la cadena, sin simular.

## 9. M2: cada posición, su frecuencia (166 palabras, 1.33 min)

Las posiciones se lesionan distinto, pero una matriz por posición deja filas con pocos datos. Por eso cada fila lleva una previa Dirichlet centrada en la liga, con un parámetro kappa que dice cuántas observaciones de la posición valen lo mismo que la liga. La media posterior es la fórmula de credibilidad de Bühlmann: si la posición tiene muchos datos, manda su propia matriz; si tiene pocos, manda la liga. Lo estimamos por Bayes empírico, uno por fila. En la fila de disponible kappa es 323, bajo frente a los miles de semanas de cada posición, así que cada posición conserva su propio riesgo. En las filas de lesión es mucho mayor: 3,481 en limitado, 1,102 en fuera y 4,608 en reserva. La recuperación se parece entre posiciones y el modelo la encoge hacia la liga. En la figura, el riesgo semanal va de 1.6% en equipos especiales a 7.4% en receptores: las posiciones difieren en qué tan seguido se lesionan, no en cómo se recuperan.

## 10. M3: suerte o propensión (137 palabras, 1.10 min)

Dentro de una posición todavía puede haber jugadores más propensos. Contamos las lesiones de cada jugador y su exposición, las semanas que estuvo sano, y suponemos que sus lesiones son Poisson con una tasa propia, Gamma en su posición. Es el modelo de Greenwood y Yule de 1920 para accidentes. La posterior es otra vez una credibilidad: el parámetro b dice a partir de cuántas semanas el historial propio pesa tanto como el de la posición, y va de 37 a 114 semanas, de 2.2 a 6.7 temporadas completas sano. En la figura, los puntos grises son las tasas crudas: a la izquierda, con poca exposición, son extremas. Los azules son la fragilidad posterior, que encoge esos casos hacia uno y solo se separa cuando la exposición lo justifica. Así separamos la propensión de la mala suerte.

## 11. ¿Aguanta Markov? (146 palabras, 1.17 min)

Ahora, ¿se sostienen los supuestos? Con 183,488 transiciones casi todo sale significativo, así que lo que importa es el tamaño del efecto. H1 pregunta si basta el estado actual o importa también el anterior: se rechaza, pero el estado previo aporta apenas 0.0018 nats por transición, casi nada. H2 pregunta si las probabilidades cambian entre la primera y la segunda mitad de la temporada: también se rechaza, con 0.0008 nats, un efecto todavía menor. H3 es la más informativa. En F no se rechaza la falta de memoria, con valor p de 0.188. En la reserva se ven las estancias mínimas de la lista de lesionados y en S una recaída al volver. La pregunta práctica es si esto cambia las cifras: recalculando con el riesgo por duración, las semanas esperadas cambian a lo más 4.6%. Por eso nos quedamos con Markov, que es más sencillo.

## 12. La propensión no es solo edad (151 palabras, 1.21 min)

La siguiente pregunta es si existe el jugador propenso. Si todos en una posición tuvieran la misma tasa, las lesiones serían Poisson y su varianza igual a la media; en todas las posiciones es mayor, y la binomial negativa le gana a Poisson con valores p de a lo más 0.001. Pero hay una objeción natural: quizá el propenso solo es mayor o juega más. Para responderla ajustamos M3x, una regresión de Poisson con fragilidad: la tasa depende de la edad, del rol de la temporada anterior y de si es novato. Cada año de edad multiplica el riesgo por 1.025, y pasar de no jugar a jugar todas las jugadas lo sube 70%. Aun así, edad y rol explican solo el 13% de la varianza de la propensión, y lo que queda sigue siendo significativo en 9 de 9 posiciones. Como el rol está rezagado, ese 13% es un piso.

## 13. La prima, jugador por jugador (163 palabras, 1.30 min)

Con esto ya podemos poner precio. La póliza paga el salario de cada partido en que el jugador esté fuera o en la reserva. Para un jugador típico que la compra sano, la prima va de 4.6% del salario en equipos especiales a 12.2% en corredores, y en mariscales de campo es de 6.6%. Volvamos a los dos del inicio. La posición es la misma, así que la diferencia sale de la fragilidad: Matt Stafford tiene 2.55, más lesiones de las que esperaríamos de un mariscal típico y con exposición suficiente para creerlo, y su prima es 14.7%. Patrick Mahomes tiene 0.83 y su prima es 5.4%. La barra es el intervalo al 90% y el rombo, la prima con recargo, el percentil 90: el precio sube donde hay menos información. Con la extensión, como Matt Stafford es veterano y titular, su edad y su rol multiplican su riesgo por 1.52, pero su propensión sigue en 1.98 y su prima sube a 16.8%.

## 14. Predice mejor que el promedio (179 palabras, 1.43 min)

Falta saber si todo esto predice mejor. Entrenamos hasta 2023 y evaluamos en 2024 y 2025, que el ajuste nunca vio. La métrica que más importa para el seguro es el error en las semanas perdidas de una temporada completa. Con el porcentaje de juegos jugados, el error absoluto medio es de 3.38 semanas; con M2 más M3 baja a 2.47. Es una mejora de 0.91 semanas, 27% menos error, con un intervalo bootstrap por jugador de 0.81 a 1.01. Además, el porcentaje subestima las semanas perdidas: su sesgo es de −0.99 semanas por temporada, y el modelo casi no tiene sesgo. En la calibración, M2 más M3 sigue la diagonal, mientras que el porcentaje promete más de lo que hay: donde predice 99.9% de disponibilidad, se observa 86%. La fragilidad también aporta: frente a M2, baja el error 0.031 semanas, poco en promedio pero con un intervalo que excluye el cero, porque la mayoría de los jugadores es promedio y la fragilidad pesa en los extremos. Con edad y rol, M3x da prácticamente el mismo error, 2.46 semanas.

## 15. El hallazgo (143 palabras, 1.14 min)

Este es el hallazgo del proyecto. La propensión a lesionarse es real: aparece en las 9 posiciones, sobrevive a controlar la edad y el rol, que explican solo el 13% de su variación, y no es ruido de pocas semanas, porque la credibilidad ya descuenta la mala suerte. Y se puede cobrar: dos mariscales de la misma posición tienen primas que difieren 2.7 veces en proporción al salario, y esa diferencia sale de su historial, con su incertidumbre. Lo que hoy es una etiqueta subjetiva, injury prone, se vuelve una cantidad que se estima, se valida fuera de muestra con 27% menos error que el porcentaje de juegos jugados y se tarifica. Para quien firma un contrato o vende un seguro, eso cambia la conversación: ya no se discute si un jugador es frágil, sino cuánto, con qué certeza y cuánto cuesta cubrirlo.

## 16. Conclusiones (134 palabras, 1.07 min)

Para cerrar, tres ideas. Primera: la propensión a lesionarse existe y persiste después de la edad y el rol; la etiqueta injury prone es en parte edad y carga, pero sobre todo es propensión. Segunda, lo que cambia para un equipo o una aseguradora: con la cadena se calculan, desde el estado de hoy, las semanas esperadas y la prima de cada jugador. Un jugador fuera tarda 7.9 semanas en volver, pero uno en la reserva vuelve en la temporada solo con probabilidad 37%, y eso decide si esperarlo o buscar reemplazo. Tercera, los límites: son reportes de los equipos y no diagnósticos, la exposición está en semanas y no en jugadas, y la reserva tiene estancias mínimas. El siguiente paso es un semi-Markov para la reserva y medir la exposición en jugadas. Gracias.
