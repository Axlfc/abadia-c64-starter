#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -x "$ROOT/.tools/cc65/bin/cl65" ]]; then CL65="$ROOT/.tools/cc65/bin/cl65"; elif command -v cl65 >/dev/null 2>&1; then CL65="$(command -v cl65)"; else echo 'No se encuentra cl65. Ejecuta scripts/bootstrap-cachyos.sh.' >&2; exit 1; fi
mkdir -p "$ROOT/build"
"$CL65" -Oirs -t c64 -o "$ROOT/build/abadia_poc.prg" "$ROOT/src/main.c"
stat --printf='PRG generado: %n
Tamaño: %s bytes
' "$ROOT/build/abadia_poc.prg"
sha256sum "$ROOT/build/abadia_poc.prg"
