#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; DSK="${1:-$ROOT/originals/abadia64.dsk}"
command -v mame >/dev/null 2>&1 || { echo 'Instala MAME: sudo pacman -S --needed mame' >&2; exit 1; }
[[ -f "$DSK" ]] || { echo "No existe $DSK" >&2; exit 1; }
exec mame cpc6128 -flop1 "$DSK" -debug
