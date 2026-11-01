# Covariables de la v2

Este documento define las tres covariables de M3x (edad, rol previo y novato), dice de dónde salen y justifica sus decisiones con datos (etapa E7.1). El modelo y la hipótesis H6 están en `specs.md`, sección 11.

Las cifras de evidencia salen de `codigo/scripts/eda_covariables.py`; las de cobertura, del registro de `make estados`, que ahora también corre la etapa `covariables`.

```bash
uv run --project codigo python codigo/scripts/eda_covariables.py
```

## Definiciones

Hay una fila por jugador y temporada de `estados.parquet`, de entrenamiento y de prueba, en `datos/procesados/covariables.parquet`.

| Covariable | Definición | Fuente |
|---|---|---|
| edad | Años, con decimales, al 1 de septiembre de la temporada | `players.birth_date` |
| rol previo | Carga de la temporada anterior: promedio, en los partidos que jugó (al menos un snap), de la fracción de snaps de su equipo. ST usa equipos especiales; los demás grupos, la mayor entre ofensiva y defensiva. Vale 0 si no jugó | `snap_counts`, cruzado por `players.pfr_id` |
| novato | Es su primera temporada | `players.rookie_season` |

El grupo de posición de cada fila es el más frecuente del jugador en esa temporada, y decide qué fracción de snaps cuenta como su rol.

## Decisiones

### 1. El rol se promedia en los partidos jugados

Si se promediara sobre todos los partidos del equipo, con 0 en los que no jugó, quien se perdió media temporada por lesión tendría la mitad de rol por haberse lesionado. La covariable cargaría con la misma propensión que M3x quiere separar. Promediada en los partidos jugados, mide cuánto juega cuando está disponible: titular, rotación o reserva.

### 2. El rol es el de la temporada anterior

El de la misma temporada no se conoce cuando se vende la póliza, antes de la semana 1, y también depende de las lesiones de esa temporada. Por eso los snap counts se bajan desde 2016, el rezago de 2017. En las temporadas de prueba el rol es el de 2023, la última de entrenamiento: para 2024 es la temporada anterior, como siempre, y 2025 también usa 2023 y no 2024. Así ninguna temporada de prueba entra a la predicción de otra, igual que en M0 a M3; la regla está en `covariables.construir` y la comprueba `test_covariables.py`.

### 3. Faltantes

| Caso | Filas | Tratamiento |
|---|---:|---|
| Sin fecha de nacimiento | 25 | mediana de edad de su grupo y temporada |
| Sin id de PFR y sin ser novato | 54 | media de rol de los veteranos de su grupo y temporada |
| Sin snaps en la temporada del rol, sin ser novato | 2,157 | rol 0: estuvo fuera o no jugó (en 2025 la temporada del rol es 2023, así que aquí también entran los novatos de 2024) |
| Novatos | 3,182 | rol 0 por definición |

Son 18,356 jugador-temporadas en total. Las columnas `edad_imputada` y `rol_imputado` marcan lo imputado. `covariables.validar_cobertura` detiene la etapa si en alguna temporada menos de la mitad de los veteranos tiene rol positivo (hoy son de 75% a 92%), lo que indicaría que se rompió el cruce de ids, o si más del 2% de las edades se imputan, lo que indicaría que la tabla de jugadores quedó vieja.

### 4. La edad entra lineal

La tasa cruda por edad tiene joroba: sube de 4.9% a los 22 años a 7.6% a los 31 y baja a 4.0% a los 35 o más. Pero la joroba no es de la edad. Con el rol y el novato en una regresión de Poisson con constante por grupo, el término cuadrático no mejora el ajuste (G² = 0.2, 1 gl, valor p 0.67). Los jugadores de 30 años o más tienen un rol previo medio de 0.56, contra 0.33 de los más jóvenes. Además, entre los de 33 o más, el 43% son ST o QB, las dos posiciones de menor riesgo, contra el 9% de toda la muestra. M3x usa la edad lineal, centrada en 26 años.

| Rol previo (fracción de snaps) | Tasa de lesión por semana sano |
|---|---:|
| novato | 4.5% |
| 0, no jugó | 4.5% |
| hasta 0.2 | 5.3% |
| 0.2 a 0.4 | 4.6% |
| 0.4 a 0.6 | 6.3% |
| 0.6 a 0.8 | 7.8% |
| más de 0.8 | 7.9% |

El riesgo crece con la carga: con más de 0.8 de los snaps, un jugador se lesiona 1.8 veces más por semana que un novato. Esta es la parte de la etiqueta *injury prone* que puede ser rol y no propensión física, y la que H6 mide.
