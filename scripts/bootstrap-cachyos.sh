#!/usr/bin/env bash
set -euo pipefail
WITH_MAME=0
if [[ "${1:-}" == "--with-mame" ]]; then WITH_MAME=1
elif [[ $# -gt 0 ]]; then echo "Uso: $0 [--with-mame]" >&2; exit 2
fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS="$ROOT/.tools"
CC65_DIR="$TOOLS/cc65"
PACKAGES=(base-devel git python python-pip vice)
(( WITH_MAME )) && PACKAGES+=(mame)
sudo pacman -Syu --needed "${PACKAGES[@]}"
python -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/python" -m pip install --upgrade pip
"$ROOT/.venv/bin/python" -m pip install -r "$ROOT/requirements-dev.txt"
mkdir -p "$TOOLS"
if [[ ! -d "$CC65_DIR/.git" ]]; then
  git clone --depth 1 https://github.com/cc65/cc65.git "$CC65_DIR"
else
  git -C "$CC65_DIR" pull --ff-only
fi
make -C "$CC65_DIR" -j"$(nproc)"
echo "Entorno preparado. Ejecuta: ./scripts/doctor.sh"
