# Lesiones en la NFL como modelo multiestado

Proyecto final de Procesos Estocásticos (ITAM, otoño 2026). La pregunta es cuántas semanas podemos esperar que un jugador esté disponible y cuánto costaría asegurar su salario contra lesión.

Lo usual es mirar el porcentaje de juegos jugados. Aquí la disponibilidad semanal se modela como una cadena de Markov con los estados de un modelo actuarial de incapacidad. La incertidumbre se maneja con credibilidad bayesiana por posición y con una fragilidad Poisson-Gamma por jugador.

- Especificación completa: [`specs.md`](specs.md)
- Plan por etapas, cada una con su commit: [`PLAN.md`](PLAN.md)
- Ranking de opciones evaluadas: [`docs/opciones.md`](docs/opciones.md)

## Estados

```mermaid
stateDiagram-v2
    direction LR
    S: S disponible
    L: L limitado
    F: F fuera
    R: R reserva (IR)
    X: X salida
    S --> L
    L --> S
    L --> F
    F --> L
    S --> F
    F --> R
    R --> S
    S --> X
    L --> X
    F --> X
    R --> X
```

## Flujo

```mermaid
flowchart LR
    A[descargar<br/>nflreadpy] --> B[estados<br/>jugador-semana]
    B --> C[ajustar<br/>M1 M2 M3]
    C --> D[hipotesis<br/>H1 a H4]
    C --> E[actuarial<br/>semanas y prima]
    C --> F[validar<br/>H5 en 2024 y 2025]
    D --> G[figuras y tablas]
    E --> G
    F --> G
    G --> H[documento/]
    G --> I[presentacion/]
```

Cada etapa lee y escribe Parquet en `datos/`. Las figuras (PDF) y tablas (`.tex`) van a `resultados/`, y de ahí las toman el documento y la presentación. Ninguna cifra se escribe a mano: las tablas se insertan con `\tabla{nombre}` y los números sueltos del texto con las macros de `resultados/tablas/cifras.tex` (por ejemplo, `\cifraMejoraMae`).

## Cómo correrlo

Requiere uv y una distribución de LaTeX con latexmk y biber.

```bash
make instalar
```

```bash
make todo
```

`make ayuda` lista los objetivos sueltos (`pruebas`, `datos`, `estados`, `modelos`, `figuras`, `documento`, `presentacion`, `limpiar`). `make pruebas` corre `codigo/tests/`. Las pruebas comprueban `nucleo/` contra ejercicios del cuaderno del curso con respuesta exacta y contra simulaciones, y las de `lesiones/` revisan el ajuste, la prima, la validación y las tablas en casos que se pueden calcular a mano. Cada etapa también corre sola:

```bash
uv run --project codigo python -m estocastico ajustar
```

## Estructura

```
.
├── specs.md, PLAN.md, Makefile
├── docs/
│   ├── opciones.md           ranking de opciones de proyecto
│   └── estados.md            regla de estados y su evidencia
├── codigo/                   proyecto uv (Python 3.12)
│   ├── scripts/              análisis sueltos (EDA de estados)
│   ├── tests/                pruebas de nucleo/ y lesiones/
│   └── src/estocastico/
│       ├── __main__.py       CLI por etapas
│       ├── config.py         rutas, temporadas, estados, semilla
│       ├── nucleo/           matemática genérica: markov, bayes, poisson
│       └── lesiones/         aplicación NFL: descarga ... figuras
├── datos/                    crudos, intermedios, procesados (no se versiona)
├── resultados/               figuras/ y tablas/ (sí se versiona)
├── documento/                LaTeX: main.tex, secciones/, tikz/, referencias.bib
└── presentacion/             Beamer: main.tex, guion.md
```

`nucleo/` no sabe nada de la NFL. Si se cambia de proyecto, se reemplaza `lesiones/` y lo demás queda igual.

## Entregables

| Entregable | Archivo |
|---|---|
| Código | `codigo/` (corre con `make codigo`) |
| Texto | `documento/build/main.pdf` |
| Presentación (20 min) | `presentacion/build/main.pdf` y `presentacion/guion.md` |

## Estado

Las etapas de código, el documento y la presentación están completos. Falta el ensayo cronometrado de la plática. El avance se marca etapa por etapa en [`PLAN.md`](PLAN.md).
