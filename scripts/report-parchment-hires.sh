#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

REPORT="assets/c64/hires/parchment_hires_conflicts.json"

if [[ ! -f "$REPORT" ]]; then
    echo "ERROR: falta $REPORT" >&2
    exit 1
fi

"$ROOT/.venv/bin/python" - <<'PY'
import json
from pathlib import Path

report = json.loads(
    Path("assets/c64/hires/parchment_hires_conflicts.json").read_text(
        encoding="utf-8"
    )
)

print("=== Informe hires ===")
print("Celdas conflictivas :", report["conflict_cells"])
print("Píxeles sustituidos :", report["replaced_pixels"])
print("Pérdida porcentual  :", report["loss_percentage"], "%")
print()

for item in sorted(
    report["conflicts"],
    key=lambda value: (-value["replaced_pixels"], value["cell_y"], value["cell_x"]),
)[:20]:
    print(
        "celda ({:02d},{:02d}) px ({:03d},{:03d}) inks={} "
        "seleccion={} sustituidos={}".format(
            item["cell_x"],
            item["cell_y"],
            item["pixel_x"],
            item["pixel_y"],
            item["inks"],
            item["selected_inks"],
            item["replaced_pixels"],
        )
    )
PY
