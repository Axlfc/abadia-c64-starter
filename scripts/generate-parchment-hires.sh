#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
RAM="${1:-build/analysis/cpc_ram_runtime.bin}"

if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: no existe $PYTHON" >&2
    exit 1
fi

if [[ ! -f "$RAM" ]]; then
    echo "ERROR: no existe la captura RAM: $RAM" >&2
    exit 1
fi

mkdir -p assets/c64/hires

"$PYTHON" tools/cpc_mode1_to_c64_hires.py \
    "$RAM" \
    --base 0xC000 \
    --ink-map 10,9,0,2 \
    --priority 4,2,10,7 \
    --output assets/c64/hires \
    --prefix parchment_hires

echo
echo "Abre la vista previa:"
echo "  xdg-open assets/c64/hires/parchment_hires_preview.png"
echo "  xdg-open assets/c64/hires/parchment_hires_conflict_mask.png"
