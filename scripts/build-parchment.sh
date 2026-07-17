#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

CL65="${CL65:-$ROOT/.tools/cc65/bin/cl65}"

if [[ ! -x "$CL65" ]]; then
    CL65="$(command -v cl65 || true)"
fi

if [[ -z "${CL65:-}" || ! -x "$CL65" ]]; then
    echo "ERROR: no se encuentra cl65." >&2
    exit 1
fi

for required in \
    assets/c64/parchment_bitmap.bin \
    assets/c64/parchment_screen.bin \
    assets/c64/parchment_color.bin
do
    if [[ ! -f "$required" ]]; then
        echo "ERROR: falta $required" >&2
        exit 1
    fi
done

mkdir -p build

"$CL65" \
    -t c64 \
    -Oirs \
    -o build/parchment_demo.prg \
    src/parchment_demo.c \
    src/parchment_assets.s

echo "Generado: build/parchment_demo.prg"
