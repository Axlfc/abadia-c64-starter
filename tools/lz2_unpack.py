#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path


MEMORY_SIZE = 0x10000
COMPRESSED_LOAD = 0x0100
DESTINATION_END = 0xBFFF
EXPECTED_OUTPUT_START = 0x0200
EXPECTED_OUTPUT_SIZE = 0xBE00

STAGE_EE00_ADDRESS = 0xEE00
STAGE_FE00_ADDRESS = 0xFE00

PATCHES_64K = {
    0x31C5: bytes([0x05]),
    0x3250: bytes([0xCB, 0x32]),  # LD HL,&32CB, little-endian
    0x323C: bytes([0x51, 0x21]),  # LD HL,&2151, little-endian
}


class Lz2Error(RuntimeError):
    pass


@dataclass
class Stats:
    compressed_size: int = 0
    control_bytes: int = 0
    literal_bytes: int = 0
    match_commands: int = 0
    match_bytes: int = 0
    output_bytes: int = 0
    source_start: int = 0
    source_end: int = 0
    destination_start: int = 0
    destination_end: int = DESTINATION_END
    termination_command_address: int = 0


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read8(memory: bytearray, address: int) -> int:
    return memory[address & 0xFFFF]


def write8(memory: bytearray, address: int, value: int) -> None:
    memory[address & 0xFFFF] = value & 0xFF


def copy_backward(
    memory: bytearray,
    destination: int,
    source: int,
    length: int,
) -> int:
    """
    Emula LDDR para el caso usado por LZ2PACKER.

    Devuelve el nuevo DE tras copiar, igual que el Z80: apunta al byte anterior
    al último destino escrito.
    """
    if length <= 0:
        raise Lz2Error(f"Longitud de copia inválida: {length}")

    de = destination & 0xFFFF
    hl = source & 0xFFFF

    for _ in range(length):
        write8(memory, de, read8(memory, hl))
        de = (de - 1) & 0xFFFF
        hl = (hl - 1) & 0xFFFF

    return de


def unpack_lz2(
    compressed: bytes,
    destination_end: int = DESTINATION_END,
) -> tuple[bytearray, Stats]:
    """
    Reimplementación directa de la rutina Z80 situada en &EF0E.

    El flujo comprimido se lee hacia atrás desde el último byte. Los bits de
    control se consumen LSB-first. Los datos se escriben hacia atrás desde
    destination_end.
    """
    if not compressed:
        raise Lz2Error("El flujo comprimido está vacío.")

    if COMPRESSED_LOAD + len(compressed) > MEMORY_SIZE:
        raise Lz2Error("El BIN comprimido no cabe en la memoria Z80 simulada.")

    memory = bytearray(MEMORY_SIZE)
    memory[COMPRESSED_LOAD : COMPRESSED_LOAD + len(compressed)] = compressed

    hl = COMPRESSED_LOAD + len(compressed) - 1
    de = destination_end & 0xFFFF

    stats = Stats(
        compressed_size=len(compressed),
        source_start=COMPRESSED_LOAD,
        source_end=hl,
        destination_end=destination_end,
    )

    while True:
        control_address = hl
        control = read8(memory, hl)
        hl = (hl - 1) & 0xFFFF
        stats.control_bytes += 1

        # La rutina usa un bit centinela en I, pero equivale a consumir
        # exactamente ocho bits del byte de control, desde el menos significativo.
        for bit_index in range(8):
            is_match = (control >> bit_index) & 1

            if not is_match:
                # LDD: un byte literal desde HL hacia DE.
                write8(memory, de, read8(memory, hl))
                hl = (hl - 1) & 0xFFFF
                de = (de - 1) & 0xFFFF
                stats.literal_bytes += 1
                continue

            command_address = hl
            command = read8(memory, hl)
            hl = (hl - 1) & 0xFFFF

            if command == 0:
                stats.termination_command_address = command_address
                stats.destination_start = (de + 1) & 0xFFFF
                stats.output_bytes = (
                    (destination_end - stats.destination_start + 1) & 0xFFFF
                )
                if stats.destination_start <= destination_end:
                    stats.output_bytes = destination_end - stats.destination_start + 1
                return memory, stats

            stats.match_commands += 1

            # Las referencias normales entran en la rutina Z80 por &EF65:
            # INC HL / ADD HL,DE. Por tanto su origen es DE + offset + 1.
            source_bias = 1

            if command & 0x80:
                # 1LLL OOOO + offset_low
                length = ((command >> 4) & 0x07) + 3
                offset = ((command & 0x0F) << 8) | read8(memory, hl)
                hl = (hl - 1) & 0xFFFF

            elif command & 0x40:
                # 01OOOOOO, longitud fija 2
                length = 2
                offset = command & 0x3F

            elif command & 0x20:
                # 001LLLLL + offset_low
                length = (command & 0x1F) + 2
                offset = read8(memory, hl)
                hl = (hl - 1) & 0xFFFF

            elif command & 0x10:
                # 0001OOOO + offset_low + (length - 1)
                offset_low = read8(memory, hl)
                hl = (hl - 1) & 0xFFFF
                length_minus_one = read8(memory, hl)
                hl = (hl - 1) & 0xFFFF

                offset = ((command & 0x0F) << 8) | offset_low
                length = length_minus_one + 1

            else:
                # Los comandos compactos pasan antes por DEC HL y luego INC HL;
                # ambas operaciones se cancelan y el origen es DE + offset.
                source_bias = 0

                # Comandos compactos: distancia y longitud iguales.
                if command == 0x0F:
                    # La variante 0x0F no codifica una distancia normal.
                    # La rutina Z80 conserva en HL la dirección del byte
                    # de longitud y después ejecuta INC HL / ADD HL,DE.
                    length_address = hl
                    value = read8(memory, hl)
                    hl = (hl - 1) & 0xFFFF
                    length = value + 1
                    offset = length_address
                elif command < 2:
                    length = 0x100
                    offset = 0x100
                else:
                    length = command
                    offset = command

            if offset <= 0:
                raise Lz2Error(
                    f"Offset inválido {offset} en comando 0x{command:02X} "
                    f"de 0x{command_address:04X}"
                )

            source = (de + offset + source_bias) & 0xFFFF
            de = copy_backward(memory, de, source, length)
            stats.match_bytes += length

        # Guardia útil contra streams dañados que crucen el inicio del BIN.
        if hl < COMPRESSED_LOAD and de >= EXPECTED_OUTPUT_START:
            raise Lz2Error(
                "El lector ha salido del flujo comprimido antes de encontrar "
                f"el terminador (control en 0x{control_address:04X})."
            )


def apply_loader_state(
    memory: bytearray,
    stage_ee00: bytes,
    stage_fe00: bytes | None,
) -> None:
    if len(stage_ee00) < 0x1BF:
        raise Lz2Error(
            f"stage_ee00.bin tiene {len(stage_ee00)} bytes; se esperaban al menos 447."
        )

    if stage_fe00 is not None:
        if len(stage_fe00) < 0x53:
            raise Lz2Error(
                f"stage_fe00.bin tiene {len(stage_fe00)} bytes; se esperaban 83."
            )
        memory[STAGE_FE00_ADDRESS : STAGE_FE00_ADDRESS + 0x53] = stage_fe00[:0x53]

    memory[STAGE_EE00_ADDRESS : STAGE_EE00_ADDRESS + 0x1BF] = stage_ee00[:0x1BF]

    for address, payload in PATCHES_64K.items():
        memory[address : address + len(payload)] = payload

    # El loader copia los primeros 0x019B bytes de &EE00 a &32AB.
    memory[0x32AB : 0x32AB + 0x019B] = memory[
        STAGE_EE00_ADDRESS : STAGE_EE00_ADDRESS + 0x019B
    ]

    # LDIR deja HL en &EF9B; copia los 0x24 bytes siguientes a &3EC6.
    second_source = STAGE_EE00_ADDRESS + 0x019B
    memory[0x3EC6 : 0x3EC6 + 0x24] = memory[
        second_source : second_source + 0x24
    ]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Descomprime ABADIA64.BIN emulando la rutina LZ2PACKER de &EF0E "
            "y reproduce los parches del loader de 64 KB."
        )
    )
    parser.add_argument(
        "--bin",
        dest="bin_path",
        type=Path,
        default=Path("build/amsdos/files/ABADIA64.BIN"),
    )
    parser.add_argument(
        "--stage-ee00",
        type=Path,
        default=Path("build/analysis/stage_ee00.bin"),
    )
    parser.add_argument(
        "--stage-fe00",
        type=Path,
        default=Path("build/analysis/stage_fe00.bin"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("build/analysis"),
    )
    parser.add_argument(
        "--allow-unexpected-start",
        action="store_true",
        help="No falla si el resultado no empieza exactamente en &0200.",
    )
    args = parser.parse_args()

    for required in (args.bin_path, args.stage_ee00):
        if not required.is_file():
            parser.error(f"No existe el archivo requerido: {required}")

    compressed = args.bin_path.read_bytes()
    stage_ee00 = args.stage_ee00.read_bytes()
    stage_fe00 = args.stage_fe00.read_bytes() if args.stage_fe00.is_file() else None

    memory, stats = unpack_lz2(compressed)

    if (
        stats.destination_start != EXPECTED_OUTPUT_START
        and not args.allow_unexpected_start
    ):
        raise Lz2Error(
            "La descompresión terminó en una dirección inesperada: "
            f"0x{stats.destination_start:04X}; se esperaba 0x{EXPECTED_OUTPUT_START:04X}. "
            "No se han escrito artefactos. Usa --allow-unexpected-start solo para diagnóstico."
        )

    raw_memory = bytes(memory)
    raw_game = raw_memory[stats.destination_start : DESTINATION_END + 1]

    apply_loader_state(memory, stage_ee00, stage_fe00)

    patched_memory = bytes(memory)
    patched_game = patched_memory[EXPECTED_OUTPUT_START : DESTINATION_END + 1]

    args.output.mkdir(parents=True, exist_ok=True)

    raw_game_path = args.output / "abadia_unpacked_raw.bin"
    patched_game_path = args.output / "abadia_unpacked_0200_bfff.bin"
    full_ram_path = args.output / "cpc_ram_before_entry_synthetic.bin"
    report_path = args.output / "lz2_unpack_report.json"

    raw_game_path.write_bytes(raw_game)
    patched_game_path.write_bytes(patched_game)
    full_ram_path.write_bytes(patched_memory)

    report = {
        "input": str(args.bin_path),
        "input_sha256": sha256(compressed),
        "stage_ee00": str(args.stage_ee00),
        "stage_ee00_sha256": sha256(stage_ee00),
        "stage_fe00": str(args.stage_fe00) if stage_fe00 is not None else None,
        "stage_fe00_sha256": sha256(stage_fe00) if stage_fe00 is not None else None,
        "algorithm": "CNGSOFT LZ2PACKER backward stream, routine &EF0E",
        "stats": asdict(stats),
        "expected_entry_point": "0x0200",
        "initial_registers_before_entry": {
            "PC": "0x0200",
            "SP": "0xC000",
            "HL": "0x02F6",
        },
        "patches_64k": {
            f"0x{address:04X}": payload.hex()
            for address, payload in PATCHES_64K.items()
        },
        "outputs": {
            str(raw_game_path): {
                "size": len(raw_game),
                "sha256": sha256(raw_game),
            },
            str(patched_game_path): {
                "size": len(patched_game),
                "sha256": sha256(patched_game),
            },
            str(full_ram_path): {
                "size": len(patched_memory),
                "sha256": sha256(patched_memory),
            },
        },
    }

    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("Descompresión completada")
    print(f"  BIN comprimido      : {len(compressed)} bytes")
    print(f"  Inicio descomprimido: 0x{stats.destination_start:04X}")
    print(f"  Final descomprimido : 0x{stats.destination_end:04X}")
    print(f"  Bytes producidos    : {stats.output_bytes}")
    print(f"  Literales           : {stats.literal_bytes}")
    print(f"  Comandos de copia   : {stats.match_commands}")
    print(f"  Bytes por copia     : {stats.match_bytes}")
    print(f"  Controles           : {stats.control_bytes}")
    print()
    print(f"Juego sin parches     : {raw_game_path}")
    print(f"Juego preparado       : {patched_game_path}")
    print(f"RAM sintética         : {full_ram_path}")
    print(f"Informe               : {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
