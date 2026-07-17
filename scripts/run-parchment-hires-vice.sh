#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VICE="${VICE:-$(command -v x64sc || true)}"

if [[ -z "$VICE" ]]; then
    echo "ERROR: no se encuentra x64sc." >&2
    exit 1
fi

exec "$VICE" -autostart build/parchment_hires_demo.prg
