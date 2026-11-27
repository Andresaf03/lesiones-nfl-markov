# Flujo completo del proyecto. Cada objetivo llama a una etapa de la CLI
# (`python -m estocastico <etapa>`), compila el documento con latexmk o arma las
# láminas con pptxgenjs (/estilo-presentacion).

CLI := uv run --project codigo python -m estocastico

.PHONY: ayuda instalar pruebas datos estados modelos figuras codigo documento presentacion todo entregables limpiar

ayuda:
	@echo "make instalar      crea el entorno de codigo/ con uv y el de presentacion/ con npm"
	@echo "make pruebas       corre las pruebas de codigo/tests"
	@echo "make datos         descarga nflverse a datos/crudos"
	@echo "make estados       construye jugador-semana -> estado y covariables"
	@echo "make modelos       ajuste, m3x, hipotesis, actuarial y validacion"
	@echo "make figuras       figuras y tablas en resultados/"
	@echo "make codigo        todas las etapas de codigo en orden"
	@echo "make documento     compila documento/build/main.pdf"
	@echo "make presentacion  arma presentacion/presentacion.pptx, su PDF y discurso.md"
	@echo "make todo          codigo + documento + presentacion"
	@echo "make entregables   copia los PDF y el .pptx a entregables/ (se versionan)"
	@echo "make limpiar       borra auxiliares de LaTeX"

instalar:
	cd codigo && uv sync
	cd presentacion && npm ci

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

# Figuras al tamaño de la lámina, el .pptx (con las notas y discurso.md) y su PDF con
# LibreOffice, que revisar.sh compara contra las fuentes Lora y Source Sans 3.
presentacion:
	cd presentacion && uv run --project ../codigo python figuras.py
	cd presentacion && node presentacion.js
	cd presentacion && bash revisar.sh presentacion.pptx

todo: codigo documento presentacion

# Lo generado no se versiona; estas copias sí, para leerlas desde GitHub e importar el
# .pptx a Google Slides.
entregables: documento presentacion
	mkdir -p entregables
	cp documento/build/main.pdf entregables/documento.pdf
	cp presentacion/presentacion.pdf entregables/presentacion.pdf
	cp presentacion/presentacion.pptx entregables/presentacion.pptx

limpiar:
	cd documento && latexmk -C
