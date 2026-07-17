#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

try:
    from PIL import Image
except ImportError as exc:
    raise SystemExit(
        "Falta Pillow. Instálalo con: .venv/bin/python -m pip install pillow"
    ) from exc


SCREEN_BASE_DEFAULT = 0xC000
SCREEN_WIDTH_BYTES = 80
SCREEN_HEIGHT = 200
SCREEN_RAM_SIZE = 0x4000

# Paleta diagnóstica: los índices de tinta se distinguen claramente.
# No pretende reproducir todavía las tintas exactas del Gate Array.
DIAGNOSTIC_PALETTE = [
    (0, 0, 0),
    (255, 255, 255),
    (255, 0, 0),
    (0, 255, 255),
    (255, 255, 0),
    (0, 0, 255),
    (0, 255, 0),
    (255, 0, 255),
    (128, 128, 128),
    (255, 128, 0),
    (128, 0, 255),
    (0, 128, 255),
    (128, 255, 0),
    (255, 0, 128),
    (0, 255, 128),
    (192, 192, 192),
]


def cpc_screen_offset(y: int, x_byte: int) -> int:
    """Offset de pantalla CPC estándar para una línea y un byte horizontal."""
    return ((y & 0x07) << 11) + ((y >> 3) * SCREEN_WIDTH_BYTES) + x_byte


def decode_mode0_byte(value: int) -> tuple[int, int]:
    p0 = (
        ((value >> 7) & 1)
        | (((value >> 3) & 1) << 1)
        | (((value >> 5) & 1) << 2)
        | (((value >> 1) & 1) << 3)
    )
    p1 = (
        ((value >> 6) & 1)
        | (((value >> 2) & 1) << 1)
        | (((value >> 4) & 1) << 2)
        | ((value & 1) << 3)
    )
    return p0, p1


def decode_mode1_byte(value: int) -> tuple[int, int, int, int]:
    return tuple(
        ((value >> (7 - pixel)) & 1)
        | (((value >> (3 - pixel)) & 1) << 1)
        for pixel in range(4)
    )


def decode_mode2_byte(value: int) -> tuple[int, ...]:
    return tuple((value >> bit) & 1 for bit in range(7, -1, -1))


def decode_screen(
    ram: bytes,
    base: int,
    mode: int,
    scale_x: int,
    scale_y: int,
) -> Image.Image:
    if mode == 0:
        width = 160
        decoder = decode_mode0_byte
    elif mode == 1:
        width = 320
        decoder = decode_mode1_byte
    elif mode == 2:
        width = 640
        decoder = decode_mode2_byte
    else:
        raise ValueError(f"Modo CPC no soportado: {mode}")

    image = Image.new("RGB", (width, SCREEN_HEIGHT))
    pixels = image.load()

    for y in range(SCREEN_HEIGHT):
        x_pixel = 0
        for x_byte in range(SCREEN_WIDTH_BYTES):
            address = base + cpc_screen_offset(y, x_byte)
            value = ram[address]
            for ink in decoder(value):
                pixels[x_pixel, y] = DIAGNOSTIC_PALETTE[ink]
                x_pixel += 1

    if scale_x != 1 or scale_y != 1:
        image = image.resize(
            (image.width * scale_x, image.height * scale_y),
            Image.Resampling.NEAREST,
        )

    return image


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Decodifica una captura RAM de Amstrad CPC en modos 0, 1 y 2."
    )
    parser.add_argument(
        "ram",
        type=Path,
        help="Captura de 64 KB, por ejemplo build/analysis/cpc_ram_runtime.bin",
    )
    parser.add_argument(
        "--base",
        type=lambda value: int(value, 0),
        default=SCREEN_BASE_DEFAULT,
        help="Dirección base de pantalla; por defecto 0xC000.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("analysis/screens"),
    )
    args = parser.parse_args()

    if not args.ram.is_file():
        parser.error(f"No existe la captura: {args.ram}")

    ram = args.ram.read_bytes()
    if len(ram) != 0x10000:
        parser.error(
            f"La captura debe medir 65536 bytes y mide {len(ram)}."
        )

    if args.base < 0 or args.base + SCREEN_RAM_SIZE > len(ram):
        parser.error(
            f"La pantalla 0x{args.base:04X}-0x{args.base + SCREEN_RAM_SIZE - 1:04X} "
            "queda fuera de la captura."
        )

    args.output.mkdir(parents=True, exist_ok=True)

    outputs = [
        (0, 2, 2),
        (1, 2, 2),
        (2, 1, 2),
    ]

    print(f"RAM         : {args.ram}")
    print(f"Base pantalla: 0x{args.base:04X}")

    for mode, scale_x, scale_y in outputs:
        image = decode_screen(
            ram=ram,
            base=args.base,
            mode=mode,
            scale_x=scale_x,
            scale_y=scale_y,
        )
        path = args.output / f"cpc_mode{mode}_base_{args.base:04x}.png"
        image.save(path)
        print(f"Modo {mode}      : {path} ({image.width}x{image.height})")

    print()
    print(
        "Los colores son diagnósticos. Primero identifica el modo y el contenido; "
        "después capturaremos las tintas reales."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
