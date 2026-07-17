#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image


LOGICAL_WIDTH = 320
LOGICAL_HEIGHT = 200
MC_WIDTH = 160

# Colores usados por cpc_screen_decode.py para los cuatro inks de modo 1.
DIAGNOSTIC = (
    (0, 0, 0),         # ink 0
    (255, 255, 255),   # ink 1
    (255, 0, 0),       # ink 2
    (0, 255, 255),     # ink 3
)

# Índices de la paleta estándar C64:
# 0 negro, 1 blanco, 2 rojo, 3 cian.
C64_RGB = (
    (0, 0, 0),
    (255, 255, 255),
    (136, 0, 0),
    (170, 255, 238),
)


def nearest_ink(pixel: tuple[int, int, int]) -> int:
    return min(
        range(4),
        key=lambda index: sum(
            (pixel[channel] - DIAGNOSTIC[index][channel]) ** 2
            for channel in range(3)
        ),
    )


def normalize_image(path: Path) -> Image.Image:
    image = Image.open(path).convert("RGB")

    if image.size == (640, 400):
        # cpc_screen_decode duplica cada píxel lógico 2x2.
        image = image.resize(
            (LOGICAL_WIDTH, LOGICAL_HEIGHT),
            Image.Resampling.NEAREST,
        )
    elif image.size != (LOGICAL_WIDTH, LOGICAL_HEIGHT):
        raise ValueError(
            "La imagen debe medir 640x400 (salida escalada) o 320x200 "
            f"(lógica CPC); mide {image.width}x{image.height}."
        )

    return image


def resolve_pair(left: int, right: int, x: int, y: int) -> int:
    if left == right:
        return left

    # Conserva trazos finos contra el fondo.
    if left == 0:
        return right
    if right == 0:
        return left

    # Cuando chocan dos tintas no negras, alterna para conservar ambas
    # visualmente sin introducir un quinto color.
    return left if ((x + y) & 1) == 0 else right


def build_multicolor_indices(image: Image.Image) -> list[list[int]]:
    source = [
        [nearest_ink(image.getpixel((x, y))) for x in range(LOGICAL_WIDTH)]
        for y in range(LOGICAL_HEIGHT)
    ]

    target: list[list[int]] = []

    for y in range(LOGICAL_HEIGHT):
        row: list[int] = []
        for x in range(MC_WIDTH):
            left = source[y][x * 2]
            right = source[y][x * 2 + 1]
            row.append(resolve_pair(left, right, x, y))
        target.append(row)

    return target


def encode_bitmap(indices: list[list[int]]) -> bytes:
    bitmap = bytearray(8000)

    for cell_y in range(25):
        for cell_x in range(40):
            for line in range(8):
                y = cell_y * 8 + line
                byte = 0

                for pixel in range(4):
                    ink = indices[y][cell_x * 4 + pixel] & 0x03
                    byte |= ink << (6 - pixel * 2)

                offset = cell_y * 320 + cell_x * 8 + line
                bitmap[offset] = byte

    return bytes(bitmap)


def make_preview(indices: list[list[int]], scale: int) -> Image.Image:
    image = Image.new("RGB", (320, 200))
    pixels = image.load()

    for y, row in enumerate(indices):
        for x, ink in enumerate(row):
            colour = C64_RGB[ink]
            pixels[x * 2, y] = colour
            pixels[x * 2 + 1, y] = colour

    if scale != 1:
        image = image.resize(
            (image.width * scale, image.height * scale),
            Image.Resampling.NEAREST,
        )

    return image


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Convierte una captura CPC Mode 1 de cuatro tintas a bitmap "
            "multicolor nativo del Commodore 64."
        )
    )
    parser.add_argument("png", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("assets/c64"),
    )
    parser.add_argument(
        "--prefix",
        default="parchment",
    )
    parser.add_argument(
        "--preview-scale",
        type=int,
        default=2,
    )
    args = parser.parse_args()

    if not args.png.is_file():
        parser.error(f"No existe: {args.png}")
    if args.preview_scale < 1:
        parser.error("--preview-scale debe ser >= 1")

    image = normalize_image(args.png)
    indices = build_multicolor_indices(image)

    bitmap = encode_bitmap(indices)

    # 00=background negro, 01=blanco, 10=rojo, 11=cian.
    # En bitmap multicolor:
    # 01 toma el nibble alto de screen RAM,
    # 10 toma el nibble bajo,
    # 11 toma Color RAM.
    screen = bytes([0x12]) * 1000
    colour = bytes([0x03]) * 1000

    args.output.mkdir(parents=True, exist_ok=True)

    bitmap_path = args.output / f"{args.prefix}_bitmap.bin"
    screen_path = args.output / f"{args.prefix}_screen.bin"
    colour_path = args.output / f"{args.prefix}_color.bin"
    preview_path = args.output / f"{args.prefix}_preview.png"
    metadata_path = args.output / f"{args.prefix}_metadata.json"

    bitmap_path.write_bytes(bitmap)
    screen_path.write_bytes(screen)
    colour_path.write_bytes(colour)
    make_preview(indices, args.preview_scale).save(preview_path)

    metadata = {
        "source": str(args.png),
        "source_mode": "Amstrad CPC Mode 1 diagnostic PNG",
        "target_mode": "Commodore 64 multicolor bitmap",
        "bitmap_size": len(bitmap),
        "screen_size": len(screen),
        "color_size": len(colour),
        "vic_bank": 0,
        "screen_address": "0x0400",
        "bitmap_address": "0x2000",
        "background_color": 0,
        "screen_byte": "0x12",
        "color_ram_byte": "0x03",
        "mapping": {
            "00": "C64 black",
            "01": "C64 white",
            "10": "C64 red",
            "11": "C64 cyan",
        },
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("Conversión completada")
    print(f"  Bitmap : {bitmap_path} ({len(bitmap)} bytes)")
    print(f"  Screen : {screen_path} ({len(screen)} bytes)")
    print(f"  Color  : {colour_path} ({len(colour)} bytes)")
    print(f"  Preview: {preview_path}")
    print(f"  Datos  : {metadata_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
