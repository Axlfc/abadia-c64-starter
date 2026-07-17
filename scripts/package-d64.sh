#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
command -v c1541 >/dev/null 2>&1 || { echo 'No se encuentra c1541.' >&2; exit 1; }
PRG="$ROOT/build/abadia_poc.prg"; D64="$ROOT/build/abadia_poc.d64"
[[ -f "$PRG" ]] || "$ROOT/scripts/build.sh"
rm -f "$D64"
c1541 -format 'abadia,64' d64 "$D64" -write "$PRG" 'abadia-poc'
echo "D64 generado: $D64"
