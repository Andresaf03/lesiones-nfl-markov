#!/usr/bin/env bash
# Revisa un deck: PDF con las fuentes reales y una cuadrícula de láminas para leerla de un vistazo.
#   bash revisar.sh deck.pptx
# Deja deck.pdf y deck_cuadricula.png junto al .pptx. Falla si el PDF no usa Lora y Source Sans 3.
set -euo pipefail

pptx="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
base="${pptx%.pptx}"
aqui="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
perfil="$(mktemp -d)"
laminas="$(mktemp -d)"
trap 'rm -rf "$perfil" "$laminas"' EXIT

FONTCONFIG_FILE="$aqui/fonts.conf" SAL_USE_VCLPLUGIN=svp soffice \
  "-env:UserInstallation=file://$perfil" --headless --convert-to pdf \
  --outdir "$(dirname "$pptx")" "$pptx" >/dev/null

fuentes="$(pdffonts "$base.pdf")"
for fuente in Lora SourceSans3; do
  if ! grep -q "$fuente" <<<"$fuentes"; then
    echo "El PDF no usa $fuente: instálala en ~/Library/Fonts" >&2
    exit 1
  fi
done

pdftoppm -r 60 -png "$base.pdf" "$laminas/l"
uv run --quiet --with pillow python - "$laminas" "${base}_cuadricula.png" <<'EOF'
import glob
import os
import sys

from PIL import Image

origen, destino = sys.argv[1:]
imagenes = [Image.open(f) for f in sorted(glob.glob(os.path.join(origen, "l-*.png")))]
ancho, alto = imagenes[0].size
columnas = 3
filas = (len(imagenes) + columnas - 1) // columnas
cuadricula = Image.new("RGB", (ancho * columnas, alto * filas), "white")
for i, imagen in enumerate(imagenes):
    cuadricula.paste(imagen, ((i % columnas) * ancho, (i // columnas) * alto))
cuadricula.save(destino)
EOF
echo "PDF: $base.pdf"
echo "Cuadrícula: ${base}_cuadricula.png"
