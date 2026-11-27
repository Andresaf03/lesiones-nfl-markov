# Lesiones en la NFL como modelo multiestado

¿Cuántas semanas estará disponible un jugador de la NFL y cuánto cuesta asegurar su salario contra
lesión? Lo usual es mirar su porcentaje de juegos jugados y ponerle, o no, la etiqueta *injury
prone*. Este proyecto cambia esa cifra por una cadena de Markov semanal con los estados de un modelo
actuarial de incapacidad, credibilidad bayesiana por posición y fragilidad Poisson-Gamma por
jugador. Con eso se calcula la prima de un seguro de salario.

Andrés Álvarez. ITAM, Procesos Estocásticos (prof. Mario Cooper), otoño 2026.

**[Documento (PDF)](entregables/documento.pdf)** · **[Láminas (PDF)](entregables/presentacion.pdf)** ·
[Láminas (.pptx)](entregables/presentacion.pptx) · [Guion](presentacion/guion.md) ·
[Discurso](presentacion/discurso.md)

![Prima pura de una temporada como porcentaje del salario por posición](resultados/figuras/png/prima_posicion.png)

*Prima pura de una temporada como porcentaje del salario, para un jugador típico de cada posición
que compra la póliza estando sano. El punto es la media posterior y la barra, el intervalo de 90 %.*

## La pregunta

El porcentaje de juegos jugados falla en tres cosas que importan a quien firma un contrato o vende
un seguro:

- **No sabe dónde está el jugador hoy.** Uno que acaba de entrar a la lista de lesionados y uno sano
  con el mismo historial reciben la misma cifra.
- **No separa la mala suerte de la propensión.** Dos semanas malas en un historial corto pesan igual
  que un patrón de varias temporadas.
- **No da incertidumbre.** No hay forma de cobrar más donde se sabe menos.

La propuesta resuelve cada punto con una herramienta del curso:

| Modelo | Qué es | Qué agrega |
|---|---|---|
| M0 | % de semanas disponibles del jugador | la línea base |
| M1 | cadena de Markov de la liga, por máxima verosimilitud | el estado actual importa |
| M2 | Dirichlet por posición, con κ por fila estimado por Bayes empírico | credibilidad: cada posición se aleja de la liga según cuántos datos tiene |
| M3 | fragilidad Gamma-Poisson por jugador | la propensión individual, con su incertidumbre |
| M3x (v2) | regresión de Poisson con fragilidad: edad, rol previo y novato en la tasa | cuánto de la propensión es edad y carga de juego (H6) |

Con la cadena se obtienen las semanas esperadas en cada estado, los tiempos de regreso por primer
paso y la matriz fundamental $N = (I - Q)^{-1}$. La póliza paga salario/17 por cada semana en F o
R; la prima pura es su valor esperado y el recargo sale del percentil 90 de su distribución
posterior.

## Estados

Un paso es una semana en que juega el equipo del jugador; las semanas de descanso se saltan.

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

*Probabilidades semanales de M1 (liga, 2017 a 2023). Se omiten la permanencia en el mismo estado
y las transiciones menores a 1 %.*

| Estado | Cuándo |
|---|---|
| S disponible | en el roster principal (activo o inactivo del partido), sin designación |
| L limitado | *Questionable* o *Doubtful* en el reporte de lesiones |
| F fuera | *Out* en el reporte |
| R reserva | lista de lesionados (IR), PUP o NFI |
| X salida | corte, retiro o paso al *practice squad*; absorbente |

## Hallazgos principales

Las cifras de esta sección salen de `resultados/tablas/` y del documento, que las toma de las
mismas tablas.

### La prima depende sobre todo de la posición

Un RB típico cuesta 12.2 % de su salario por temporada y un especialista (ST), 4.6 %. El QB queda
en 6.6 %: su riesgo semanal es menos de la mitad que el de un WR.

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

*Riesgo semanal: probabilidad de pasar de S a L, F o R en una semana. Semanas sobre una temporada
de 17, empezando sano.*

### El estado de hoy cambia todo

![Matriz de transición semanal de la liga](resultados/figuras/png/matriz_liga.png)

La diagonal domina y las filas de lesión muestran la recuperación. Desde L el jugador vuelve a
estar disponible en 3.6 semanas en promedio y desde F en 7.9. R es casi absorbente dentro de una
temporada: el 18 % de los jugadores sanos llega a R en una temporada y solo el 37 % de los que
entran vuelve antes de que acabe. Esa diferencia es la que decide si conviene esperar a un jugador
o buscar reemplazo, y el porcentaje de juegos jugados no la ve.

### Los supuestos de Markov se rechazan, pero importan poco

Con 183,488 transiciones casi cualquier diferencia es significativa, así que cada prueba reporta
también el tamaño del efecto.

| Hipótesis | Prueba | Resultado | Efecto |
|---|---|---|---|
| H1 orden 1 | razón de verosimilitud contra orden 2 | se rechaza (G² = 601, 48 gl) | 0.0018 nats por transición |
| H2 homogeneidad | semanas 1 a 9 contra 10 en adelante | se rechaza (G² = 279, 16 gl) | 0.0008 nats por transición |
| H3 sin memoria | permanencias geométricas por estado | F no se rechaza (p = 0.188); S, L y R sí | a lo más 4.6 % en semanas esperadas |

![Riesgo de salir de cada estado según cuántas semanas lleva ahí](resultados/figuras/png/riesgo_permanencia.png)

El riesgo de salir sí depende de la duración: en S se ve la recaída al volver (11.2 % la primera
semana contra 7.7 % a la séptima) y en R la estancia mínima de la lista de lesionados (casi nadie
sale en las semanas 1 y 2, y luego 9.9 % en la cuarta). Aun así, usar el riesgo por duración en vez
del constante cambia las semanas esperadas en a lo más 4.6 %. La cadena de Markov basta para la
prima.

### La propensión existe, y la credibilidad la separa de la suerte

En las nueve posiciones las lesiones por jugador están sobredispersas (índice de dispersión de 1.33
a 1.98) y la binomial negativa le gana a Poisson (p ≤ 0.001). El coeficiente de variación de la
tasa de lesión entre jugadores va de 0.40 (TE) a 0.76 (ST).

![Tasa cruda y fragilidad posterior contra exposición](resultados/figuras/png/credibilidad.png)

*Naranja: la tasa cruda del jugador entre la de su posición. Azul: la fragilidad posterior de M3. Con
poca exposición la posterior se encoge hacia 1; con mucha, se queda cerca de la cruda.*

El historial de un jugador pesa la mitad después de 37 a 114 semanas sano, es decir, de 2.2 a 6.7
temporadas según la posición. Así se ve en cuatro jugadores elegidos por una regla fija:

| Perfil | Jugador | Salario (M USD) | Fragilidad | Prima pura (M) | Con recargo (M) | % del salario |
|---|---|---:|---:|---:|---:|---:|
| estrella más frágil | Matt Stafford (QB) | 55.0 | 2.55 | 8.07 | 10.81 | 14.7 % |
| estrella más durable | Jake Matthews (OL) | 22.5 | 0.41 | 1.13 | 1.94 | 5.0 % |
| QB mejor pagado | Patrick Mahomes (QB) | 64.0 | 0.83 | 3.46 | 5.66 | 5.4 % |
| RB mejor pagado | Saquon Barkley (RB) | 20.6 | 0.97 | 2.43 | 3.38 | 11.8 % |

Stafford y Mahomes juegan la misma posición, pero el primero cuesta 2.7 veces más por unidad de
salario. Esa es la etiqueta *injury prone* convertida en una cantidad con incertidumbre que se puede
tarificar.

### Edad y rol suben el riesgo, pero la propensión persiste (v2)

La fragilidad de M3 compara a cada jugador con su posición, así que un veterano o un titular parece
propenso aunque solo esté más expuesto. M3x pone en la tasa de lesión la edad, el rol de la temporada
anterior (fracción de snaps en los partidos que jugó, de los *snap counts* de nflverse) y si es
novato, y deja a la fragilidad lo que sobra. Es la regresión con efecto aleatorio Gamma de Hausman,
Hall y Griliches (1984), con verosimilitud cerrada y posterior conjugada.

![Riesgo semanal relativo según M3x contra la edad y contra el rol previo](resultados/figuras/png/covariables.png)

| Covariable | Cambio | Riesgo × | IC90 |
|---|---|---:|---:|
| Edad | un año más | 1.025 | 1.017 a 1.033 |
| Rol previo | de 0 a 100 % de los snaps | 1.70 | 1.58 a 1.83 |
| Novato | primera temporada | 0.99 | 0.93 a 1.07 |

Edad y rol explican el 13 % de la varianza de la propensión, de 3 % en LB a 26 % en QB, y la
propensión que queda sigue siendo significativa en las nueve posiciones (H6, p ≤ 0.002). Como el rol
es el de la temporada anterior y la exposición sigue en semanas, ese 13 % es más bien un piso de lo
que explica la carga de juego. Fuera de muestra M2+M3x casi no cambia la predicción (0.008 semanas
menos de error, IC90 de −0.001 a 0.018). Donde sí cambia es en la prima de un veterano titular: con
M3x la fragilidad de Stafford es su propensión, 1.98, por el riesgo de su edad y su rol, 1.52, y su
prima pasa de 14.7 % a 16.8 % del salario, porque la credibilidad encoge su historial hacia el
riesgo de un veterano titular y no hacia el promedio de los QB.

### Fuera de muestra, el modelo le gana al porcentaje de juegos jugados

Los modelos se entrenan hasta 2023 y se evalúan en 2024 y 2025, con 63,782 transiciones y 3,559
cadenas de temporada completa.

| Modelo | Log score | Brier | MAE de temporada (semanas) | Sesgo |
|---|---:|---:|---:|---:|
| M0 | −0.942 | 0.162 | 3.38 | −0.99 |
| M1 | −0.156 | 0.037 | 2.53 | 0.08 |
| M2 | −0.155 | 0.037 | 2.50 | 0.08 |
| M2+M3 | −0.154 | 0.037 | 2.47 | 0.05 |
| M2+M3x (v2) | −0.154 | 0.037 | 2.46 | 0.05 |

El error de las semanas perdidas en una temporada baja de 3.38 a 2.47, un 27 % (IC90 bootstrap por
jugador de la mejora: 0.81 a 1.01 semanas). M0 subestima las semanas perdidas por casi una semana
por temporada; M2+M3 casi no tiene sesgo. La fragilidad de M3 agrega 0.031 semanas sobre M2, poco
pero con el intervalo lejos de cero (0.018 a 0.043).

<img src="resultados/figuras/png/calibracion.png" alt="Calibración por decil de M0 y M2+M3" width="420">

M0 es sobreconfiado: en el decil donde predice 99.9 % de disponibilidad, se observa 86 %. M2+M3
sigue la diagonal.

## Datos y decisiones

Todo sale de [nflverse](https://github.com/nflverse) con `nflreadpy`: rosters semanales, reportes
de lesiones, calendario, contratos y, para M3x, *snap counts* y datos de jugadores. La muestra
final tiene 267,853 semanas-jugador en 20,037 cadenas de 5,892 jugadores.

| Decisión | Elección | Por qué |
|---|---|---|
| Temporadas | 2017 a 2019 y 2021 a 2025 | 2016 trae una semana 1 inflada (unos 700 jugadores que aparecerían como salidas falsas) y en 2020 la reserva no distingue lesión de COVID hasta la semana 8 |
| Partición | entrenamiento hasta 2023, prueba 2024 y 2025 | temporal: el modelo nunca ve el futuro |
| Paso | semana en que juega el equipo del jugador | el descanso no es una semana de riesgo; un traspaso no corta la cadena |
| *Practice squad* | se quitan las subidas temporales, tramos de hasta 3 semanas en el activo entre dos en el *practice squad* (2,307 semanas) | cada una terminaría en una salida X falsa |
| Reserva no médica | lista COVID y suspensiones cortan la cadena (censura) | una ausencia no es una lesión |
| Grupo de posición | 9 grupos, fijados en la primera semana de la cadena | suficientes datos por grupo para la credibilidad |
| Prior de M2 | κ por fila de origen, por Bayes empírico | cada fila tiene distinta cantidad de datos y distinta dispersión entre posiciones |
| Rol de M3x | snaps de la temporada anterior, promediados en los partidos que jugó; en prueba, los de 2023 | el rol actual no se conoce al vender la póliza, y promediar sobre todos los partidos haría que una lesión bajara el rol |
| Edad en M3x | lineal, centrada en 26 años | la joroba de la tasa cruda por edad desaparece al controlar el rol (G² = 0.2 del término cuadrático) |

La regla de estados y su evidencia, tabla por tabla, están en [docs/estados.md](docs/estados.md); las covariables de M3x, en [docs/covariables.md](docs/covariables.md).

## Flujo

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

Cada etapa lee y escribe Parquet en `datos/`. Las figuras (PDF y PNG) y las tablas (`.tex`) van a
`resultados/`, y de ahí las toman el documento, la presentación y este README. En LaTeX ninguna
cifra se escribe a mano: las tablas entran con `\tabla{nombre}` y los números del texto con las
macros de `resultados/tablas/cifras.tex` (por ejemplo, `\cifraMejoraMae`). Las láminas leen las
mismas cifras de `resultados/tablas/cifras.json`. Dos corridas seguidas de `make codigo` dejan
`resultados/` idéntico byte a byte.

## Cómo correrlo

Requiere [uv](https://docs.astral.sh/uv/), una distribución de LaTeX con LuaLaTeX, latexmk y
biber y, para las láminas, Node 22, LibreOffice (`soffice`) y las fuentes Lora y Source Sans 3.

```bash
make instalar
```

```bash
make todo
```

`make todo` descarga los datos (unos minutos la primera vez), corre las etapas, compila el
documento y arma las láminas. `make entregables` copia los dos PDF y el `.pptx` a `entregables/`,
que sí se versiona; el `.pptx` se importa a Google Slides con Archivo → Importar diapositivas.
`make ayuda` lista los objetivos sueltos, y cada etapa también corre sola:

```bash
uv run --project codigo python -m estocastico ajustar
```

`make pruebas` corre las pruebas de `codigo/tests/`. Las de `nucleo/` comprueban la matemática
contra ejercicios del cuaderno del curso con respuesta exacta y contra simulaciones; las de
`lesiones/` revisan la construcción de estados en una temporada de juguete, el ajuste, la prima, la
validación y las tablas en casos que se resuelven a mano.

## Estructura

```
.
├── README.md, specs.md, PLAN.md, Makefile
├── docs/
│   ├── estados.md            regla de estados y su evidencia
│   ├── covariables.md        edad, rol previo y novato de M3x, y su evidencia
│   └── opciones.md           opciones de proyecto evaluadas
├── codigo/                   proyecto uv (Python 3.12, Polars, NumPy, SciPy)
│   ├── scripts/              EDA de estados y de covariables
│   ├── tests/                pruebas de nucleo/ y lesiones/
│   └── src/estocastico/
│       ├── __main__.py       CLI por etapas
│       ├── config.py         rutas, temporadas, estados, semilla
│       ├── nucleo/           matemática genérica: markov, bayes, poisson, regresion
│       └── lesiones/         aplicación NFL: descarga, estados, covariables, ajuste,
│                             m3x, hipótesis, absorción, actuarial, validación, figuras
├── datos/                    crudos y procesados (no se versiona)
├── resultados/
│   ├── figuras/              PDF para LaTeX y png/ para este README
│   └── tablas/               tablas .tex y cifras.tex
├── documento/                LaTeX: main.tex, secciones/, tikz/, referencias.bib
├── presentacion/             láminas con pptxgenjs: presentacion.js, figuras.py, guion.md
│                             (tiempos) y discurso.md (notas de cada lámina, generado)
└── entregables/              documento.pdf y presentacion.pdf
```

`nucleo/` no sabe nada de la NFL: cadenas de Markov, Bayes conjugado y pruebas de conteo
genéricas. Para otro problema se reemplaza `lesiones/` y lo demás se queda igual.

## Limitaciones

- Los reportes de lesiones los publican los equipos, no son diagnósticos médicos, y *Questionable*
  puede tener un componente estratégico. De 2017 a 2019 toda reserva cuenta como lesión, lo que
  etiqueta mal entre el 2.3 % y el 5.4 % de ellas.
- La exposición se mide en semanas, no en jugadas. M3x controla el rol de la temporada anterior,
  pero no las jugadas de cada semana, así que la propensión que queda puede incluir algo de carga.
- La cadena no modela la pretemporada: el regreso desde R y las semanas en el roster extrapolan lo
  que pasa dentro de una temporada.
- X junta cortes, retiros y pasos al *practice squad*; el seguro no cubre esas salidas.

La extensión natural es un semi-Markov para la reserva, que cabe en una cadena de Markov partiendo
R en estados por duración.

## Versiones

Las dos versiones se conservan. Los PDF de `entregables/` son los de la versión de cada rama.

| Versión | Qué tiene | Dónde |
|---|---|---|
| v1.0 | M0 a M3, H1 a H5, prima y validación; documento y láminas completos | rama `v1` y release [`v1.0`](https://github.com/Andresaf03/lesiones-nfl/releases/tag/v1.0), con los PDF adjuntos |
| v2.0 | Lo de la v1.0 más M3x (fragilidad ajustada por edad y rol) y H6, ¿la propensión persiste?; documento de 15 páginas más apéndice y 16 láminas | rama `v2` y release [`v2.0`](https://github.com/Andresaf03/lesiones-nfl/releases/tag/v2.0), con los PDF adjuntos; alcance en [`specs.md`](specs.md), sección 11 |

## Entregables

| Entregable | Archivo |
|---|---|
| Código | [`codigo/`](codigo/) (corre con `make codigo`) |
| Documento | [`entregables/documento.pdf`](entregables/documento.pdf), fuente en [`documento/`](documento/) |
| Presentación (20 min) | [`entregables/presentacion.pdf`](entregables/presentacion.pdf), [`entregables/presentacion.pptx`](entregables/presentacion.pptx), [`presentacion/guion.md`](presentacion/guion.md) y [`presentacion/discurso.md`](presentacion/discurso.md) |
| Especificación y plan | [`specs.md`](specs.md) y [`PLAN.md`](PLAN.md) |
