#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

HOST="${U64_HOST:-192.168.1.64}"
PRG="${1:-build/parchment_hires_demo.prg}"

if [[ ! -f "$PRG" ]]; then
    echo "ERROR: no existe $PRG" >&2
    exit 1
fi

headers=(
    -H "Content-Type: application/octet-stream"
    -H "Content-Disposition: attachment; filename=$(basename "$PRG")"
)

if [[ -n "${U64_PASSWORD:-}" ]]; then
    headers+=(-H "X-Password: $U64_PASSWORD")
fi

curl \
    --fail \
    --show-error \
    -X POST \
    "${headers[@]}" \
    --data-binary "@$PRG" \
    "http://${HOST}/v1/runners:run_prg"

echo
echo "Enviado al Ultimate 64: ${HOST}"
