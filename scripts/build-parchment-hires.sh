#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

CL65="${CL65:-$(command -v cl65 || true)}"

if [[ -z "$CL65" || ! -x "$CL65" ]]; then
    if [[ -x "$ROOT/.tools/cc65/bin/cl65" ]]; then
        CL65="$ROOT/.tools/cc65/bin/cl65"
    else
        echo "ERROR: no se encuentra cl65." >&2
        exit 1
    fi
fi

for required in \
    assets/c64/hires/parchment_hires_bitmap.bin \
    assets/c64/hires/parchment_hires_screen.bin
do
    if [[ ! -f "$required" ]]; then
        echo "ERROR: falta $required" >&2
        echo "Ejecuta primero scripts/generate-parchment-hires.sh" >&2
        exit 1
    fi
done

mkdir -p build

"$CL65" \
    -t c64 \
    -Oirs \
    -o build/parchment_hires_demo.prg \
    src/parchment_hires_demo.c \
    src/parchment_hires_assets.s

echo "Generado: build/parchment_hires_demo.prg"
