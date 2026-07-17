#!/usr/bin/env bash
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MISSING=0
check(){ local label="$1" req="$2"; shift 2; local p=""; for c in "$@"; do if [[ "$c" == */* ]]; then [[ -x "$c" ]] && p="$c" && break; elif command -v "$c" >/dev/null 2>&1; then p="$(command -v "$c")"; break; fi; done; if [[ -n "$p" ]]; then printf '[ OK ] %-18s %s
' "$label" "$p"; elif [[ "$req" == yes ]]; then printf '[FAIL] %-18s obligatorio
' "$label"; MISSING=1; else printf '[ -- ] %-18s opcional
' "$label"; fi; }
check Python yes python python3
check Git yes git
check Make yes make
check 'cc65 / cl65' yes "$ROOT/.tools/cc65/bin/cl65" cl65
check 'VICE / x64sc' yes x64sc x64
check 'VICE / c1541' no c1541
check MAME no mame
if [[ ! -x "$ROOT/.venv/bin/python" ]]; then echo '[FAIL] .venv              ejecuta bootstrap-cachyos.sh'; MISSING=1; else echo "[ OK ] .venv              $ROOT/.venv/bin/python"; fi
(( MISSING )) && exit 1
echo 'Entorno mínimo correcto.'
