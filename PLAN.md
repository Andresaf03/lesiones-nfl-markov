# Plan de trabajo

Calendario de unas dos semanas a partir del 28 de octubre de 2026. El hackathon ISAC se entrega el 6 de noviembre, así que del 5 al 6 hay colchón. Cada fase termina con algo verificable; si una se atrasa, se recorta de las extensiones de `specs.md`, nunca del MVP.

Etapas de la CLI: `descargar → estados → ajustar → hipotesis → actuarial → validar → figuras`.

## F0 · Andamiaje (28 oct) ✅

- [x] Repo local, estructura y `Makefile`
- [x] `specs.md`, `PLAN.md`, `README.md`, `docs/opciones.md`
- [x] Módulos *stub* con la matemática en docstrings y la CLI cableada
- [x] Documento y presentación compilan vacíos
- [x] Confirmar proyecto tras leer `docs/opciones.md` (Lesiones NFL, 28 oct)

## F1 · Datos y estados (29 a 30 oct)

- [ ] `lesiones/descarga.py`: injuries, rosters semanales y contratos a `datos/crudos/` (idempotente)
- [ ] EDA rápido: códigos de `status` del roster, cobertura por temporada, semanas de descanso
- [ ] `lesiones/estados.py`: tabla jugador-semana → estado, con grupo de posición
- [ ] Cerrar la decisión abierta sobre qué cuenta como R

**Hecha cuando** `datos/procesados/estados.parquet` existe y la tabla de frecuencias por estado y temporada tiene sentido.

## F2 · Cadena de Markov (31 oct a 2 nov)

- [ ] `nucleo/markov.py`: conteos, MLE, P^n, absorción, primer paso
- [ ] `nucleo/bayes.py`: Dirichlet-multinomial y κ por Bayes empírico
- [ ] M1 agrupado y M2 por posición
- [ ] H1 (orden), H2 (homogeneidad), H3 (permanencias geométricas)
- [ ] Proponer pruebas de `nucleo/` con un ejercicio del cuaderno del curso (preguntar antes de escribirlas)

**Hecha cuando** hay matrices P por posición con intervalos y las tres pruebas tienen estadístico y valor p.

## F3 · Fragilidad y actuarial (3 a 4 nov)

- [ ] `nucleo/poisson.py`: dispersión y Poisson contra binomial negativa
- [ ] M3 Gamma-Poisson por jugador y H4
- [ ] `lesiones/actuarial.py`: semanas esperadas, prima pura, distribución posterior y recargo

**Hecha cuando** existe la tabla de primas para 3 o 4 jugadores de ejemplo.

## Colchón (5 a 6 nov)

Hackathon ISAC. Aquí no se planea nada del proyecto.

## F4 · Validación y figuras (7 a 8 nov)

- [ ] `lesiones/validacion.py`: M0 contra M2+M3 en 2024 y 2025 (H5)
- [ ] `lesiones/figuras.py`: diagrama de la cadena, heatmaps de P por posición, curvas de semanas esperadas, distribución de la prima
- [ ] Tablas `.tex` en `resultados/tablas/`

**Hecha cuando** `make codigo` regenera todo `resultados/` desde cero.

## F5 · Documento (9 a 11 nov)

- [ ] Seis secciones redactadas en prosa
- [ ] Apéndice con derivaciones (primer paso, matriz fundamental, conjugados)
- [ ] Verificar cada referencia de `referencias.bib` y quitar `\nocite{*}`

## F6 · Presentación (11 a 12 nov)

- [ ] De 14 a 16 láminas con figuras de `resultados/`
- [ ] `guion.md` con el tiempo de cada lámina
- [ ] Ensayo cronometrado (18 a 20 min)
