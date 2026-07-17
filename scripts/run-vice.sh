#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PRG="$ROOT/build/abadia_poc.prg"
[[ -f "$PRG" ]] || "$ROOT/scripts/build.sh"
if command -v x64sc >/dev/null 2>&1; then VICE=x64sc; elif command -v x64 >/dev/null 2>&1; then VICE=x64; else echo "No se encuentra VICE" >&2; exit 1; fi
exec "$VICE" -autostart "$PRG"
