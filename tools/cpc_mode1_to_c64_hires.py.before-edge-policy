#!/usr/bin/env python3
from __future__ import annotations

import argparse
import itertools
import json
from collections import Counter
from dataclasses import dataclass, asdict
from pathlib import Path

from PIL import Image


WIDTH = 320
HEIGHT = 200
SCREEN_WIDTH_BYTES = 80
SCREEN_BASE_DEFAULT = 0xC000
BITMAP_SIZE = 8000
SCREEN_SIZE = 1000

# Paleta aproximada para la vista previa.
# Índices estándar C64.
C64_PALETTE = (
    (0x00, 0x00, 0x00),  # 0 black
    (0xFF, 0xFF, 0xFF),  # 1 white
    (0x88, 0x00, 0x00),  # 2 red
    (0xAA, 0xFF, 0xEE),  # 3 cyan
    (0xCC, 0x44, 0xCC),  # 4 purple
    (0x00, 0xCC, 0x55),  # 5 green
    (0x00, 0x00, 0xAA),  # 6 blue
    (0xEE, 0xEE, 0x77),  # 7 yellow
    (0xDD, 0x88, 0x55),  # 8 orange
    (0x66, 0x44, 0x00),  # 9 brown
    (0xFF, 0x77, 0x77),  # 10 light red
    (0x33, 0x33, 0x33),  # 11 dark gray
    (0x77, 0x77, 0x77),  # 12 gray
    (0xAA, 0xFF, 0x66),  # 13 light green
    (0x00, 0x88, 0xFF),  # 14 light blue
    (0xBB, 0xBB, 0xBB),  # 15 light gray
)

# Correspondencia deducida al comparar la captura diagnóstica con MAME:
# ink 0 -> pergamino salmón
# ink 1 -> fondo rojo oscuro
# ink 2 -> contorno/texto negro
# ink 3 -> iniciales y palabras rojas
DEFAULT_INK_MAP = (10, 9, 0, 2)

# En celdas con 3/4 tintas priorizamos texto y contorno.
DEFAULT_PRIORITY = (4, 2, 10, 7)


@dataclass
class CellConflict:
    cell_x: int
    cell_y: int
    pixel_x: int
    pixel_y: int
    inks: list[int]
    counts: dict[str, int]
    selected_inks: list[int]
    selected_c64: list[int]
    replaced_pixels: int
    weighted_error: int


def parse_four_ints(value: str, label: str, minimum: int, maximum: int) -> tuple[int, int, int, int]:
    parts = [part.strip() for part in value.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError(f"{label} requiere cuatro enteros separados por comas.")
    try:
        numbers = tuple(int(part, 0) for part in parts)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{label} contiene un entero inválido.") from exc
    if any(number < minimum or number > maximum for number in numbers):
        raise argparse.ArgumentTypeError(
            f"{label} debe contener valores entre {minimum} y {maximum}."
        )
    return numbers  # type: ignore[return-value]


def screen_offset(y: int, x_byte: int) -> int:
    return ((y & 7) << 11) + ((y >> 3) * SCREEN_WIDTH_BYTES) + x_byte


def decode_mode1_byte(value: int) -> tuple[int, int, int, int]:
    return tuple(
        ((value >> (7 - pixel)) & 1)
        | (((value >> (3 - pixel)) & 1) << 1)
        for pixel in range(4)
    )


def decode_inks(ram: bytes, base: int) -> list[list[int]]:
    pixels = [[0] * WIDTH for _ in range(HEIGHT)]

    for y in range(HEIGHT):
        x = 0
        for x_byte in range(SCREEN_WIDTH_BYTES):
            address = base + screen_offset(y, x_byte)
            for ink in decode_mode1_byte(ram[address]):
                pixels[y][x] = ink
                x += 1

    return pixels


def rgb_distance_squared(left: tuple[int, int, int], right: tuple[int, int, int]) -> int:
    return sum((left[channel] - right[channel]) ** 2 for channel in range(3))


def select_pair(
    counts: Counter[int],
    ink_map: tuple[int, int, int, int],
    priority: tuple[int, int, int, int],
) -> tuple[tuple[int, int], dict[int, int], int]:
    present = sorted(counts)

    if len(present) == 1:
        only = present[0]
        return (only, only), {only: only}, 0

    if len(present) == 2:
        low, high = sorted(present, key=lambda ink: (-counts[ink], -priority[ink], ink))
        return (low, high), {low: low, high: high}, 0

    best: tuple[int, int, tuple[int, int], dict[int, int]] | None = None

    for pair in itertools.combinations(present, 2):
        mapping: dict[int, int] = {}
        error = 0

        for ink in present:
            if ink in pair:
                mapping[ink] = ink
                continue

            ink_rgb = C64_PALETTE[ink_map[ink]]
            replacement = min(
                pair,
                key=lambda candidate: (
                    rgb_distance_squared(ink_rgb, C64_PALETTE[ink_map[candidate]]),
                    -priority[candidate],
                    candidate,
                ),
            )
            mapping[ink] = replacement
            error += (
                counts[ink]
                * priority[ink]
                * rgb_distance_squared(
                    ink_rgb,
                    C64_PALETTE[ink_map[replacement]],
                )
            )

        # En empate conservamos las tintas de mayor prioridad.
        retained_priority = sum(priority[ink] for ink in pair)
        ordering = tuple(
            sorted(pair, key=lambda ink: (-counts[ink], -priority[ink], ink))
        )
        candidate = (error, -retained_priority, ordering, mapping)

        if best is None or candidate[:3] < best[:3]:
            best = candidate

    assert best is not None
    return best[2], best[3], best[0]


def encode_hires(
    inks: list[list[int]],
    ink_map: tuple[int, int, int, int],
    priority: tuple[int, int, int, int],
) -> tuple[bytes, bytes, list[list[int]], list[CellConflict]]:
    bitmap = bytearray(BITMAP_SIZE)
    screen = bytearray(SCREEN_SIZE)
    rendered = [[0] * WIDTH for _ in range(HEIGHT)]
    conflicts: list[CellConflict] = []

    for cell_y in range(25):
        for cell_x in range(40):
            cell_pixels = [
                inks[cell_y * 8 + local_y][cell_x * 8 + local_x]
                for local_y in range(8)
                for local_x in range(8)
            ]
            counts = Counter(cell_pixels)
            selected, replacement_map, error = select_pair(counts, ink_map, priority)

            # Política específica del pergamino:
            #
            # 0 = interior salmón
            # 1 = exterior rojo oscuro
            # 2 = contorno/texto negro
            # 3 = texto resaltado rojo
            #
            # En el contorno exterior preferimos convertir el pequeño
            # fragmento exterior en negro antes que extender el salmón.
            signature = frozenset(counts)

            if signature == frozenset((0, 1, 2)):
                selected = (0, 2)
                replacement_map = {
                    0: 0,
                    1: 2,
                    2: 2,
                }
                error = 0

            elif signature == frozenset((0, 2, 3)):
                # Solo existen dos celdas de este tipo. Conservamos la
                # legibilidad del texto negro; el rojo se recuperará después
                # al separar la fuente del gráfico de fondo.
                selected = (0, 2)
                replacement_map = {
                    0: 0,
                    2: 2,
                    3: 2,
                }
                error = 0

            low_ink, high_ink = selected
            low_colour = ink_map[low_ink]
            high_colour = ink_map[high_ink]
            screen[cell_y * 40 + cell_x] = (high_colour << 4) | low_colour

            replaced = 0

            for local_y in range(8):
                value = 0
                for local_x in range(8):
                    x = cell_x * 8 + local_x
                    y = cell_y * 8 + local_y
                    source_ink = inks[y][x]
                    rendered_ink = replacement_map[source_ink]
                    rendered[y][x] = rendered_ink

                    if rendered_ink != source_ink:
                        replaced += 1

                    if rendered_ink == high_ink:
                        value |= 1 << (7 - local_x)

                bitmap[cell_y * 320 + cell_x * 8 + local_y] = value

            if len(counts) > 2:
                conflicts.append(
                    CellConflict(
                        cell_x=cell_x,
                        cell_y=cell_y,
                        pixel_x=cell_x * 8,
                        pixel_y=cell_y * 8,
                        inks=sorted(counts),
                        counts={str(key): counts[key] for key in sorted(counts)},
                        selected_inks=[low_ink, high_ink],
                        selected_c64=[low_colour, high_colour],
                        replaced_pixels=replaced,
                        weighted_error=error,
                    )
                )

    return bytes(bitmap), bytes(screen), rendered, conflicts


def make_preview(
    rendered: list[list[int]],
    ink_map: tuple[int, int, int, int],
    scale: int,
) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT))
    pixels = image.load()

    for y in range(HEIGHT):
        for x in range(WIDTH):
            pixels[x, y] = C64_PALETTE[ink_map[rendered[y][x]]]

    if scale != 1:
        image = image.resize(
            (WIDTH * scale, HEIGHT * scale),
            Image.Resampling.NEAREST,
        )

    return image


def make_conflict_mask(conflicts: list[CellConflict], scale: int) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), (0, 0, 0))
    pixels = image.load()

    for conflict in conflicts:
        intensity = min(255, 64 + conflict.replaced_pixels * 3)
        for y in range(conflict.pixel_y, conflict.pixel_y + 8):
            for x in range(conflict.pixel_x, conflict.pixel_x + 8):
                pixels[x, y] = (intensity, 0, 0)

    if scale != 1:
        image = image.resize(
            (WIDTH * scale, HEIGHT * scale),
            Image.Resampling.NEAREST,
        )

    return image


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Convierte directamente RAM CPC Mode 1 a bitmap hires del C64, "
            "con informe de celdas que usan más de dos tintas."
        )
    )
    parser.add_argument("ram", type=Path, help="Captura RAM CPC de 65536 bytes.")
    parser.add_argument(
        "--base",
        type=lambda value: int(value, 0),
        default=SCREEN_BASE_DEFAULT,
        help="Base de pantalla CPC. Por defecto: 0xC000.",
    )
    parser.add_argument(
        "--ink-map",
        type=lambda value: parse_four_ints(value, "--ink-map", 0, 15),
        default=DEFAULT_INK_MAP,
        help=(
            "Colores C64 para inks CPC 0,1,2,3. "
            "Por defecto: 10,9,0,2 (salmón,marrón,negro,rojo)."
        ),
    )
    parser.add_argument(
        "--priority",
        type=lambda value: parse_four_ints(value, "--priority", 1, 100),
        default=DEFAULT_PRIORITY,
        help="Prioridad de conservación de inks 0,1,2,3.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("assets/c64/hires"),
    )
    parser.add_argument("--prefix", default="parchment_hires")
    parser.add_argument("--preview-scale", type=int, default=2)
    args = parser.parse_args()

    if not args.ram.is_file():
        parser.error(f"No existe: {args.ram}")
    ram = args.ram.read_bytes()
    if len(ram) != 0x10000:
        parser.error(f"La captura debe medir 65536 bytes; mide {len(ram)}.")
    if args.base < 0 or args.base + 0x4000 > len(ram):
        parser.error("La pantalla CPC queda fuera de la captura.")
    if args.preview_scale < 1:
        parser.error("--preview-scale debe ser >= 1.")

    inks = decode_inks(ram, args.base)
    bitmap, screen, rendered, conflicts = encode_hires(
        inks,
        args.ink_map,
        args.priority,
    )

    args.output.mkdir(parents=True, exist_ok=True)

    bitmap_path = args.output / f"{args.prefix}_bitmap.bin"
    screen_path = args.output / f"{args.prefix}_screen.bin"
    inks_path = args.output / f"{args.prefix}_inks.bin"
    preview_path = args.output / f"{args.prefix}_preview.png"
    conflict_mask_path = args.output / f"{args.prefix}_conflict_mask.png"
    report_path = args.output / f"{args.prefix}_conflicts.json"

    bitmap_path.write_bytes(bitmap)
    screen_path.write_bytes(screen)
    inks_path.write_bytes(bytes(ink for row in inks for ink in row))
    make_preview(rendered, args.ink_map, args.preview_scale).save(preview_path)
    make_conflict_mask(conflicts, args.preview_scale).save(conflict_mask_path)

    total_replaced = sum(item.replaced_pixels for item in conflicts)
    report = {
        "source_ram": str(args.ram),
        "screen_base": f"0x{args.base:04X}",
        "mode": 1,
        "resolution": [WIDTH, HEIGHT],
        "ink_to_c64": list(args.ink_map),
        "priority": list(args.priority),
        "conflict_cells": len(conflicts),
        "total_cells": 1000,
        "replaced_pixels": total_replaced,
        "total_pixels": WIDTH * HEIGHT,
        "loss_percentage": round(total_replaced * 100 / (WIDTH * HEIGHT), 6),
        "conflicts": [asdict(item) for item in conflicts],
    }
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("Conversión CPC Mode 1 -> C64 hires completada")
    print(f"  RAM origen         : {args.ram}")
    print(f"  Base CPC           : 0x{args.base:04X}")
    print(f"  Ink -> C64         : {','.join(map(str, args.ink_map))}")
    print(f"  Bitmap             : {bitmap_path} ({len(bitmap)} bytes)")
    print(f"  Screen             : {screen_path} ({len(screen)} bytes)")
    print(f"  Índices CPC        : {inks_path} ({WIDTH * HEIGHT} bytes)")
    print(f"  Preview            : {preview_path}")
    print(f"  Máscara conflictos : {conflict_mask_path}")
    print(f"  Celdas conflictivas: {len(conflicts)}/1000")
    print(f"  Píxeles sustituidos: {total_replaced}/{WIDTH * HEIGHT}")
    print(f"  Informe            : {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
