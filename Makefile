# Flujo completo del proyecto. Cada objetivo llama a una etapa de la CLI
# (`python -m estocastico <etapa>`) o compila un PDF con latexmk.

CLI := uv run --project codigo python -m estocastico

.PHONY: ayuda instalar pruebas datos estados modelos figuras codigo documento presentacion todo entregables limpiar

ayuda:
	@echo "make instalar      crea el entorno de codigo/ con uv"
	@echo "make pruebas       corre las pruebas de codigo/tests"
	@echo "make datos         descarga nflverse a datos/crudos"
	@echo "make estados       construye jugador-semana -> estado y covariables"
	@echo "make modelos       ajuste, m3x, hipotesis, actuarial y validacion"
	@echo "make figuras       figuras y tablas en resultados/"
	@echo "make codigo        todas las etapas de codigo en orden"
	@echo "make documento     compila documento/build/main.pdf"
	@echo "make presentacion  compila presentacion/build/main.pdf"
	@echo "make todo          codigo + documento + presentacion"
	@echo "make entregables   copia los dos PDF a entregables/ (se versionan)"
	@echo "make limpiar       borra auxiliares de LaTeX"

instalar:
	cd codigo && uv sync

pruebas:
	cd codigo && uv run pytest -q

datos:
	$(CLI) descargar

estados:
	$(CLI) estados
	$(CLI) covariables

modelos:
	$(CLI) ajustar
	$(CLI) m3x
	$(CLI) hipotesis
	$(CLI) actuarial
	$(CLI) validar

figuras:
	$(CLI) figuras

codigo:
	$(CLI) todo

documento:
	cd documento && latexmk

presentacion:
	cd presentacion && latexmk

todo: codigo documento presentacion

# Los PDF de build/ no se versionan; estas copias sí, para leerlos desde GitHub.
entregables: documento presentacion
	mkdir -p entregables
	cp documento/build/main.pdf entregables/documento.pdf
	cp presentacion/build/main.pdf entregables/presentacion.pdf

limpiar:
	cd documento && latexmk -C
	cd presentacion && latexmk -C
