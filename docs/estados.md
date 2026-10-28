# Regla de estados

Este documento traduce los códigos de nflverse a los cinco estados de la cadena y justifica cada decisión con datos (etapa E1.2). Las cifras salen de `codigo/scripts/eda_estados.py`; el número de tabla entre paréntesis se refiere a la salida de ese script:

```bash
uv run --project codigo python codigo/scripts/eda_estados.py
```

## Decisiones

### 1. Muestra: temporadas regulares 2016 a 2025

Antes de 2016 los datos funcionan con otras reglas, y mezclar los dos regímenes metería cambios de definición disfrazados de cambios en las lesiones.

- **"Probable" desaparece en 2016** (tabla 1). Hasta 2015 había unas 2,500 designaciones Probable por temporada; desde 2016, cero. Esos jugadores hoy no llevan designación o van como Questionable, así que antes y después de 2016 los estados L y S significan cosas distintas.
- **Las semanas de descanso tienen filas hasta 2015** (tabla 4). De 2012 a 2015 cada equipo tiene 17 semanas con filas, incluida la de descanso. Desde 2016 la semana de descanso normalmente no aparece; las excepciones de 2020 están en el punto 2.
- **Los estatus TRC, TRD y TRT** (cientos por temporada hasta 2015, casi cero después) desaparecen (tabla 2).

Por eso entrenamos con 2016 a 2023 (8 temporadas) y probamos con 2024 y 2025.

### 2. Universo y paso

- **Universo:** jugadores en el roster de 53 (estatus ACT o INA) o en una reserva por lesión. El *practice squad* (DEV) queda fuera: el seguro cubre contratos del roster principal.
- **Unidad:** jugador-temporada, siguiendo al jugador aunque cambie de equipo (`gsis_id`).
- **Paso:** cada semana en que el equipo del jugador tiene partido según el calendario oficial (`nflreadpy.load_schedules`, que se agrega a la descarga en E1.3). Las semanas sin partido se saltan y la transición conecta con la siguiente. No basta con ver qué semanas tienen filas en el roster: en 2020, DEN, NE, PIT y TEN tienen filas en todas las semanas (tabla 8) porque sus partidos pospuestos por COVID movieron el descanso. Esa semana sin partido aparecería como un paso falso en S.

### 3. Estados

Se asigna uno por jugador-semana. Si hay varias señales, manda la primera de la tabla.

| Estado | Regla | Fuente |
|---|---|---|
| R reserva por lesión | **2016 a 2019:** estatus RES (cualquier subcódigo), PUP o RSN. **2020 a 2025:** RES con subcódigo R01, R48, R04 o R05 | Roster |
| F fuera | Designación Out | Reporte de lesiones |
| L limitado | Designación Questionable o Doubtful | Reporte de lesiones |
| S disponible | ACT o INA sin designación | Roster |

INA sin designación es un inactivo por decisión técnica: el jugador estaba sano y disponible. INA solo existe desde 2019 (tabla 2); antes esos jugadores aparecen como ACT, y con esta regla ambos casos caen en S, así que el cambio no afecta.

### 4. Salida (X) y censura

**X, salida (absorbente).** El jugador estaba en el universo y en la siguiente semana de juego de su equipo pasa a una de estas situaciones:

- no aparece en ningún roster;
- aparece como CUT, DEV, RET, UFA, RFA, NWT, TRC, TRD, TRT o RSR;
- aparece como RES con subcódigo R02 (retiro).

En términos actuariales es el fin de la póliza. Si después el jugador vuelve a firmar con alguien, empieza una cadena nueva, igual que un contrato nuevo sería una póliza nueva.

**Censura (la cadena se corta sin registrar transición).**

- Fin de temporada.
- Ausencias que no son lesión ni salida: SUS, EXE, E01, E14.
- Desde 2020, RES con cualquier subcódigo no médico: R59 (lista COVID), R62 (*opt-out* 2020), R40, R27, R30, R33, R03, R06, W03, A01, I01 y RES sin subcódigo.

Censurar es más honesto que forzarlas a S o a F: no dicen nada sobre lesiones.

## Evidencia de la regla de reserva

**Qué subcódigos son médicos (desde 2020).** El diccionario oficial de nflverse documenta los estatus, pero no los subcódigos (`status_description_abbr`). Su significado se infirió de la nomenclatura de transacciones de la NFL y se confirmó con su perfil (tabla 6):

| Subcódigo | Lectura | Lo que lo confirma |
|---|---|---|
| R01 | IR | El más común (3,025 jugador-temporadas); mediana de 6 semanas; solo 27% vuelve a activo |
| R48 | IR con designación para regresar | Mediana de 2 semanas; 77% vuelve a activo |
| R04 | PUP | 90% empieza en la semana 1 (viene de la pretemporada); mediana de 9 semanas |
| R05 | NFI (lesión fuera del fútbol) | 74% empieza en la semana 1; mediana de 12 semanas |
| R59 | Lista COVID | Solo 2020 y 2021; mediana de 1 semana; 74% vuelve |
| R62 | *Opt-out* COVID | Solo 2020; temporada completa; nadie vuelve |

**Las entradas a reserva médica vienen precedidas de designaciones (tabla 5).** De las entradas de ACT o INA a R01, 54% tuvo una designación de lesión esa semana o las dos previas. En los subcódigos administrativos la cifra es mucho menor: 19% en R59 y 9% en R40.

**Antes de 2020, RES se trata como lesión.** No hay subcódigos útiles. Aun así, las entradas a RES de 2016 a 2019 tienen entre 40% y 88% de designación previa según el subcódigo (tabla 5): en el rango de R01 o por encima, y lejos de los administrativos.

Además, ya sin listas COVID (de 2022 a 2025), entre 95% y 98% de las filas RES de cada temporada tienen subcódigo médico (tabla 7). En 2020 y 2021 baja a 54% y 85% por las listas COVID.

Antes de 2020, PUP, NFI (RSN) y suspensión (SUS) tenían estatus propios (tabla 2). Por eso, el error de etiquetar todo RES como R en 2016 a 2019 debería rondar entre 2% y 5%.

**El salto de filas en 2017 no afecta** (pista de E1.1). De 2017 a 2019 los cortados siguen apareciendo cada semana como CUT (unos 12 mil por temporada) y desde 2017 aparece el *practice squad* DEV (tabla 2). Ambos son X o están fuera del universo, así que solo engordan la tabla cruda.

## Supuestos y riesgos

- Los subcódigos se leen por perfil, no por diccionario oficial. R27 tiene 76% de designación previa pero solo 42 jugador-temporadas y significado incierto; se censura. Si F2 lo pide, se hace un análisis de sensibilidad con R27 como R.
- El periodo 2016 a 2019 etiqueta como R entre 2% y 5% de reservas no médicas (estimado con 2022 a 2025, tabla 7).
- Los reportes son del equipo, no diagnósticos médicos; Questionable no implica que el jugador no juegue.
- Se usa la designación del reporte de la semana, no la participación real en el partido. E1.3 debe registrar qué fracción de designaciones encuentra su fila de roster.
