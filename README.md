# ¿Cuánto vale un jugador disponible? Lesiones en la NFL como cadena de Markov

¿Cuántas semanas va a estar disponible un jugador de la NFL y cuánto cuesta asegurar su salario
contra lesión? Casi siempre se contesta con su porcentaje de juegos jugados y, si sale bajo, con la
etiqueta *injury prone*. Ese número no sabe si el jugador está sano hoy, mezcla una mala racha con un
patrón de varias temporadas y no dice qué tan confiable es. Este proyecto lo cambia por una cadena de Markov
semanal con los estados de un seguro de incapacidad, credibilidad bayesiana por posición y una
fragilidad propia de cada jugador. Con eso sale la prima de un seguro de salario, jugador por jugador.

Andrés Álvarez Flores, ITAM, otoño de 2026. Empezó como proyecto final de Procesos Estocásticos.

**[Documento (PDF)](entregables/documento_entregado.pdf)** ·
**[Presentación (PDF)](entregables/presentacion_entregada.pdf)** ·
[Documento (.docx)](entregables/documento.docx) · [Presentación (.pptx)](entregables/presentacion_entregada.pptx) ·
[Lo que se dice en cada lámina](presentacion/discurso.md)

Lo mismo como lo genera `make`, con el mismo texto y las mismas cifras:
[documento en LaTeX](entregables/documento.pdf) · [láminas](entregables/presentacion.pdf)
([.pptx](entregables/presentacion.pptx))

![Prima pura de una temporada como porcentaje del salario por posición](resultados/figuras/png/prima_posicion.png)

*Prima pura de una temporada como porcentaje del salario, para un jugador típico de cada posición
que compra la póliza estando sano. El punto es la media posterior y la barra, el intervalo de 90 %.*

## La respuesta corta

1. **La posición manda en la prima.** Un RB típico cuesta 12.2 % de su salario por temporada, un QB
   6.6 % y un especialista (ST) 4.6 %. El riesgo semanal del QB es menos de la mitad que el de un WR.
2. **Importa dónde está el jugador hoy.** Desde L vuelve a S, sin designación, en 3.6 semanas en
   promedio y desde F en 7.9. El 18 % de los jugadores sanos llega a la reserva en una temporada, y
   solo el 37 % de los que entran regresa en los 17 partidos siguientes.
3. **La propensión a lesionarse existe y se puede separar de la suerte.** Las lesiones por jugador
   están sobredispersas en las nueve posiciones, y el historial propio pesa la mitad después de 37 a
   114 semanas sano. Stafford y Mahomes son QB, pero Stafford cuesta 2.7 veces más por unidad de
   salario.
4. **No es solo edad ni carga de juego.** La edad y el rol de la temporada anterior explican el 13 %
   de la varianza de la propensión, y lo que queda sigue siendo significativo en las nueve
   posiciones (p ≤ 0.002).
5. **Predice mejor que el porcentaje de juegos jugados.** En 2024 y 2025, temporadas que el modelo
   nunca vio, el error de las semanas perdidas baja de 3.38 a 2.47 (27 %) y desaparece el sesgo de
   casi una semana por temporada del método de siempre.

Los supuestos de Markov no se cumplen al pie de la letra. Con 183,488 transiciones casi cualquier
diferencia sale significativa, pero usar el riesgo por duración en vez del constante cambia las
semanas esperadas en a lo más 4.6 %, así que la cadena alcanza para tarificar.

## Cómo funciona

### Cinco estados por semana

Cada paso es una semana en que juega el equipo del jugador. Las semanas de descanso se saltan y un
traspaso no corta la cadena.

```mermaid
flowchart LR
    S((S<br/>disponible)) -->|3.4%| L((L<br/>limitado))
    S -->|1.5%| F((F<br/>fuera))
    S -->|1.0%| R((R<br/>reserva))
    L -->|59.4%| S
    L -->|6.1%| F
    L -->|2.7%| R
    F -->|22.7%| S
    F -->|25.9%| L
    F -->|6.7%| R
    R -->|2.3%| S
    S -->|1.0%| X(((X<br/>salida)))
    R -->|1.3%| X
```

*Probabilidades semanales de la liga, 2017 a 2023. Se omiten la permanencia en el mismo estado y las
transiciones menores a 1 %.*

| Estado | Cuándo |
|---|---|
| S disponible | en el roster principal (activo o inactivo del partido), sin designación |
| L limitado | *Questionable* o *Doubtful* en el reporte de lesiones |
| F fuera | *Out* en el reporte |
| R reserva | lista de lesionados (IR), PUP o NFI |
| X salida | corte, retiro o paso al *practice squad*; absorbente |

### Una capa a la vez

Cada modelo arregla una falla del anterior. Las capas bayesianas (M2, M3 y M3x) tienen posterior
conjugada, así que nada necesita MCMC.

| Modelo | Qué es | Qué agrega |
|---|---|---|
| M0 | % de semanas disponibles del jugador | la línea base contra la que se compara todo |
| M1 | cadena de Markov de la liga, por máxima verosimilitud | el estado de hoy importa |
| M2 | Dirichlet por posición, con κ por fila estimado por Bayes empírico | cada posición se aleja de la liga según cuántos datos tiene |
| M3 | fragilidad Gamma-Poisson por jugador | la propensión individual, con su incertidumbre |
| M3x | regresión de Poisson con fragilidad: edad, rol previo y novato en la tasa | cuánto de la propensión es edad y carga de juego |

De la cadena salen las semanas esperadas en cada estado, los tiempos de regreso por análisis de
primer paso y la matriz fundamental $N = (I - Q)^{-1}$. La póliza paga salario/17 por cada semana en
F o R. La prima pura es lo que se espera pagar y el recargo sale del percentil 90 de su distribución
posterior.

## Resultados

Todas las cifras salen de `resultados/tablas/`, las mismas tablas que usan el documento y la
presentación.

### La prima por posición

| Posición | Riesgo semanal | Semanas en F o R (IC90) | Semanas disponibles | Prima pura |
|---|---:|---:|---:|---:|
| RB | 6.6 % | 2.07 (1.90 a 2.25) | 13.3 | 12.2 % |
| WR | 7.4 % | 2.02 (1.88 a 2.17) | 13.2 | 11.9 % |
| DB | 7.2 % | 2.02 (1.91 a 2.13) | 13.5 | 11.9 % |
| OL | 6.0 % | 1.94 (1.82 a 2.07) | 14.1 | 11.4 % |
| TE | 6.0 % | 1.94 (1.76 a 2.13) | 13.8 | 11.4 % |
| LB | 5.9 % | 1.94 (1.81 a 2.07) | 13.7 | 11.4 % |
| DL | 5.6 % | 1.59 (1.48 a 1.71) | 14.0 | 9.4 % |
| QB | 3.3 % | 1.12 (0.95 a 1.30) | 14.9 | 6.6 % |
| ST | 1.6 % | 0.78 (0.64 a 0.93) | 14.6 | 4.6 % |

*Riesgo semanal: probabilidad de pasar de S a L, F o R en una semana. Semanas sobre una temporada de
17, empezando sano.*

### El estado de hoy

![Matriz de transición semanal de la liga](resultados/figuras/png/matriz_liga.png)

La diagonal domina y las filas de lesión muestran la recuperación. R es casi absorbente dentro de una
temporada: quien entra a la lista de lesionados rara vez vuelve antes de que acabe. Esa diferencia
decide si conviene esperar a un jugador o buscarle reemplazo, y el porcentaje de juegos jugados no
la ve.

### Markov se rechaza, pero importa poco

| Hipótesis | Prueba | Resultado | Efecto |
|---|---|---|---|
| H1 orden 1 | razón de verosimilitud contra orden 2 | se rechaza (G² = 601, 48 gl) | 0.0018 nats por transición |
| H2 homogeneidad | semanas 1 a 9 contra 10 en adelante | se rechaza (G² = 279, 16 gl) | 0.0008 nats por transición |
| H3 sin memoria | permanencias geométricas por estado | F no se rechaza (p = 0.188); S, L y R sí | a lo más 4.6 % en semanas esperadas |

![Riesgo de salir de cada estado según cuántas semanas lleva ahí](resultados/figuras/png/riesgo_permanencia.png)

El riesgo de salir de un estado sí depende de cuánto lleva el jugador en él. En S se ve la recaída al
volver (11.2 % la primera semana contra 7.7 % a la séptima) y en R la estancia mínima de la lista de
lesionados (casi nadie sale en las semanas 1 y 2, y luego 9.9 % en la cuarta). Aun así, el cambio en
las semanas esperadas es chico.

### Suerte o propensión

En las nueve posiciones las lesiones por jugador están sobredispersas (índice de dispersión de 1.33
a 1.98) y la binomial negativa le gana a Poisson (p ≤ 0.001). El coeficiente de variación de la tasa
de lesión entre jugadores va de 0.40 (TE) a 0.76 (ST).

![Tasa cruda y fragilidad posterior contra exposición](resultados/figuras/png/credibilidad.png)

*Naranja: la tasa cruda del jugador entre la de su posición. Azul: la fragilidad posterior de M3. Con
poca exposición la posterior se encoge hacia 1; con mucha, se queda cerca de la cruda.*

El historial de un jugador pesa la mitad después de 37 a 114 semanas sano, de 2.2 a 6.7 temporadas
según la posición. Así se ve en cuatro jugadores elegidos con una regla fija:

| Perfil | Jugador | Salario (M USD) | Fragilidad | Prima pura (M) | Con recargo (M) | % del salario |
|---|---|---:|---:|---:|---:|---:|
| estrella más frágil | Matt Stafford (QB) | 55.0 | 2.55 | 8.07 | 10.81 | 14.7 % |
| estrella más durable | Jake Matthews (OL) | 22.5 | 0.41 | 1.13 | 1.94 | 5.0 % |
| QB mejor pagado | Patrick Mahomes (QB) | 64.0 | 0.83 | 3.46 | 5.66 | 5.4 % |
| RB mejor pagado | Saquon Barkley (RB) | 20.6 | 0.97 | 2.43 | 3.38 | 11.8 % |

Es la etiqueta *injury prone* convertida en una cantidad con incertidumbre que se puede cobrar.

### Edad y rol

La fragilidad de M3 compara a cada jugador con su posición, así que un veterano o un titular parece
propenso aunque solo esté más expuesto. M3x mete en la tasa de lesión la edad, el rol de la temporada
anterior (fracción de snaps en los partidos que jugó) y si es novato, y deja a la fragilidad lo que
sobra. Es la regresión con efecto aleatorio Gamma de Hausman, Hall y Griliches (1984), con
verosimilitud cerrada y posterior conjugada.

![Riesgo semanal relativo según M3x contra la edad y contra el rol previo](resultados/figuras/png/covariables.png)

| Covariable | Cambio | Riesgo × | IC90 |
|---|---|---:|---:|
| Edad | un año más | 1.025 | 1.017 a 1.033 |
| Rol previo | de 0 a 100 % de los snaps | 1.703 | 1.583 a 1.832 |
| Novato | primera temporada | 0.994 | 0.926 a 1.066 |

Edad y rol explican el 13 % de la varianza de la propensión, de 3 % en LB a 26 % en QB. Como el rol es
el de la temporada anterior y la exposición sigue en semanas, ese 13 % es más bien un piso de lo que
explica la carga de juego. Fuera de muestra M3x casi no mueve la predicción (0.008 semanas menos de
error, IC90 de −0.001 a 0.018), pero sí cambia la prima de un veterano titular. La fragilidad de
Stafford pasa a ser su propensión, 1.98, por el riesgo de su edad y su rol, 1.52, y su prima sube de
14.7 % a 16.8 % del salario, porque su historial ahora se encoge hacia el riesgo de un veterano
titular y no hacia el promedio de los QB.

### Fuera de muestra

Los modelos se entrenan hasta 2023 y se evalúan en 2024 y 2025, con 63,782 transiciones y 3,559
cadenas de temporada completa.

| Modelo | Log score | Brier | MAE de temporada (semanas) | Sesgo |
|---|---:|---:|---:|---:|
| M0 | −0.942 | 0.162 | 3.38 | −0.99 |
| M1 | −0.156 | 0.037 | 2.53 | 0.08 |
| M2 | −0.155 | 0.037 | 2.50 | 0.08 |
| M2+M3 | −0.154 | 0.037 | 2.47 | 0.05 |
| M2+M3x | −0.154 | 0.037 | 2.46 | 0.05 |

La mejora frente a M0 tiene un IC90 bootstrap por jugador de 0.81 a 1.01 semanas. M0 se queda corto
por casi una semana perdida por temporada; M2+M3 casi no tiene sesgo. La fragilidad de M3 agrega
0.031 semanas sobre M2, poco pero con el intervalo lejos de cero (0.018 a 0.043).

<img src="resultados/figuras/png/calibracion.png" alt="Calibración por decil de M0 y M2+M3" width="420">

M0 es sobreconfiado. En el decil donde predice 99.9 % de disponibilidad se observa 86 %, mientras
que M2+M3 sigue la diagonal.

## Datos y decisiones

Todo sale de [nflverse](https://github.com/nflverse) con `nflreadpy`: rosters semanales, reportes de
lesiones, calendario, contratos, *snap counts* y datos de jugadores. La muestra final tiene 267,853
semanas-jugador en 20,037 cadenas de 5,892 jugadores. Los datos no se versionan; `make datos` los
descarga.

| Decisión | Elección | Por qué |
|---|---|---|
| Temporadas | 2017 a 2019 y 2021 a 2025 | 2016 trae una semana 1 inflada (unos 700 jugadores que aparecerían como salidas falsas) y en 2020 la reserva no distingue lesión de COVID hasta la semana 8 |
| Partición | entrenamiento hasta 2023, prueba 2024 y 2025 | temporal: el modelo nunca ve el futuro |
| Paso | semana en que juega el equipo del jugador | el descanso no es una semana de riesgo |
| *Practice squad* | se quitan las subidas temporales, tramos de hasta 3 semanas en el activo entre dos en el *practice squad* (2,307 semanas) | cada una terminaría en una salida X falsa |
| Reserva no médica | lista COVID y suspensiones cortan la cadena (censura) | una ausencia no es una lesión |
| Grupo de posición | 9 grupos, fijados en la primera semana de la cadena | suficientes datos por grupo para la credibilidad |
| Prior de M2 | κ por fila de origen, por Bayes empírico | cada fila tiene distinta cantidad de datos y distinta dispersión entre posiciones |
| Rol de M3x | snaps de la temporada anterior, promediados en los partidos que jugó; en prueba, los de 2023 | el rol actual no se conoce al vender la póliza, y promediar sobre todos los partidos haría que una lesión bajara el rol |
| Edad en M3x | lineal, centrada en 26 años | la joroba de la tasa cruda por edad desaparece al controlar el rol (G² = 0.2 del término cuadrático) |

La regla de estados y su evidencia, tabla por tabla, están en [docs/estados.md](docs/estados.md); las
covariables de M3x, en [docs/covariables.md](docs/covariables.md).

## Reproducir

Requiere [uv](https://docs.astral.sh/uv/), una distribución de LaTeX con LuaLaTeX, latexmk y biber y,
para las láminas, Node 22, LibreOffice (`soffice`) y las fuentes Lora y Source Sans 3.

```bash
make instalar
```

```bash
make todo
```

`make todo` descarga los datos (unos minutos la primera vez), corre todas las etapas, compila el
documento y arma las láminas. `make entregables` copia a `entregables/` el PDF del documento, el de
las láminas y su `.pptx`, que se abre en Google Slides con Archivo → Importar diapositivas. La versión
entregada (`documento_entregado.pdf`, `documento.docx`, `presentacion_entregada.pdf` y su `.pptx`)
parte de esos archivos con el formato hecho a mano en Google Docs y Slides. Tiene el mismo texto y las
mismas cifras, y `make` no la regenera. `make ayuda` lista el resto de los objetivos, y cada etapa
también corre sola:

```bash
uv run --project codigo python -m estocastico ajustar
```

```mermaid
flowchart LR
    A[descargar<br/>nflreadpy] --> B[estados<br/>jugador-semana]
    B --> C[ajustar<br/>M1 M2 M3]
    B --> J[covariables<br/>edad y rol]
    J --> K[m3x<br/>fragilidad con covariables]
    C --> K
    K --> D[hipotesis<br/>H1 a H4 y H6]
    K --> E
    K --> F
    C --> E[actuarial<br/>semanas y prima]
    C --> F[validar<br/>H5 en 2024 y 2025]
    D --> G[figuras<br/>tablas y cifras]
    E --> G
    F --> G
    G --> H[documento/]
    G --> I[presentacion/]
```

Cada etapa lee y escribe Parquet en `datos/`. Las figuras y tablas van a `resultados/`, y de ahí las
toman el documento, las láminas y este README. Ningún número del documento está escrito a mano: las
tablas entran con `\tabla{nombre}` y las cifras del texto con macros de `resultados/tablas/cifras.tex`
(por ejemplo, `\cifraMejoraMae`). Las láminas leen esas mismas cifras de `cifras.json`. Dos corridas
seguidas de `make codigo` dejan `resultados/` idéntico byte a byte.

`make pruebas` corre las pruebas de `codigo/tests/`. Las de `nucleo/` comprueban la matemática contra
ejercicios con respuesta exacta y contra simulaciones; las de `lesiones/` revisan la construcción de
estados en una temporada de juguete, el ajuste, la prima, la validación y las tablas en casos que se
resuelven a mano.

## Estructura

```
.
├── codigo/                   proyecto uv (Python 3.12, Polars, NumPy, SciPy)
│   ├── scripts/              EDA de estados y de covariables
│   ├── tests/                pruebas de nucleo/ y lesiones/
│   └── src/estocastico/
│       ├── __main__.py       CLI por etapas
│       ├── config.py         rutas, temporadas, estados, semilla
│       ├── nucleo/           matemática genérica: markov, bayes, poisson, regresion
│       └── lesiones/         la parte de la NFL: descarga, estados, covariables, ajuste,
│                             m3x, hipótesis, absorción, actuarial, validación, figuras
├── resultados/               figuras (PDF y png/) y tablas (.tex, cifras.tex, cifras.json)
├── documento/                LaTeX: main.tex, secciones/, tikz/, referencias.bib
├── presentacion/             láminas con pptxgenjs: presentacion.js, figuras.py, guion.md
│                             y discurso.md (notas de cada lámina, generado)
├── entregables/              versión entregada (documento_entregado.pdf, documento.docx,
│                             presentacion_entregada.pdf y .pptx) y lo que copia make
├── docs/                     regla de estados, covariables y opciones evaluadas
├── specs.md, PLAN.md         alcance y bitácora del proyecto
└── datos/                    crudos y procesados (no se versiona)
```

`nucleo/` no sabe nada de la NFL: son cadenas de Markov, Bayes conjugado y pruebas de conteo
genéricas. Para otro problema se reemplaza `lesiones/` y lo demás se queda igual.

## Limitaciones

- Los reportes de lesiones los publican los equipos, no son diagnósticos médicos, y *Questionable*
  puede tener un componente estratégico. De 2017 a 2019 toda reserva cuenta como lesión, lo que
  etiqueta mal entre el 2.3 % y el 5.4 % de ellas.
- La exposición se mide en semanas, no en jugadas. M3x controla el rol de la temporada anterior, pero
  no las jugadas de cada semana, así que la propensión que queda puede incluir algo de carga.
- La cadena no modela la pretemporada: el regreso desde R y las semanas en el roster extrapolan lo
  que pasa dentro de una temporada.
- X junta cortes, retiros y pasos al *practice squad*, y el seguro no cubre esas salidas.

El siguiente paso es que la salida de la reserva dependa de cuántas semanas lleva el jugador en ella,
que es justo lo que muestra la figura de R. Eso es un modelo semi-Markov, y cabe en la misma cadena
si R se parte en un estado por semana de estancia.

## Versiones

| Versión | Qué tiene | Dónde |
|---|---|---|
| v1.0 | M0 a M3, H1 a H5, la prima y la validación | rama `v1` y etiqueta `v1.0` |
| v2.0 | lo anterior más M3x y H6 (¿la propensión persiste después de edad y rol?) | etiqueta `v2.0` |
| v2.1 | la entrega final: las mismas cifras, láminas en `.pptx`, conclusiones más claras y el documento en `.docx` | etiqueta `v2.1`; la rama `v2` suma la revisión final del texto y la versión entregada con formato de Docs y Slides |

## Licencia

[MIT](LICENSE). Los datos son de [nflverse](https://github.com/nflverse) y conservan su propia
licencia.
