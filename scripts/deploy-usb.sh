#!/usr/bin/env bash
set -euo pipefail
[[ $# -eq 1 ]] || { echo "Uso: $0 /punto/de/montaje" >&2; exit 2; }
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; DEST="$1"
[[ -d "$DEST" && -w "$DEST" ]] || { echo "Destino no válido o no escribible: $DEST" >&2; exit 1; }
[[ -f "$ROOT/build/abadia_poc.prg" ]] || { echo 'Compila primero.' >&2; exit 1; }
install -m 0644 "$ROOT/build/abadia_poc.prg" "$DEST/"
[[ -f "$ROOT/build/abadia_poc.d64" ]] && install -m 0644 "$ROOT/build/abadia_poc.d64" "$DEST/"
sync
echo "Copiado a $DEST"
