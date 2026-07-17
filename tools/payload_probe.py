from __future__ import annotations

import argparse
import hashlib
import math
import re
from collections import Counter
from pathlib import Path


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = Counter(data)
    total = len(data)
    return -sum((count / total) * math.log2(count / total) for count in counts.values())


def hexdump(data: bytes, limit: int = 128) -> str:
    lines: list[str] = []
    clipped = data[:limit]
    for offset in range(0, len(clipped), 16):
        row = clipped[offset : offset + 16]
        hex_part = " ".join(f"{value:02X}" for value in row)
        ascii_part = "".join(chr(value) if 32 <= value <= 126 else "." for value in row)
        lines.append(f"{offset:04X}  {hex_part:<47}  {ascii_part}")
    return "\n".join(lines)


def ascii_strings(data: bytes, minimum: int = 4) -> list[tuple[int, str]]:
    pattern = re.compile(rb"[\x20-\x7E]{%d,}" % minimum)
    return [
        (match.start(), match.group().decode("ascii", errors="replace"))
        for match in pattern.finditer(data)
    ]


def render_basic_body(body: bytes) -> str:
    out: list[str] = []
    index = 0
    in_string = False

    while index < len(body):
        value = body[index]

        if value == 0x22:
            in_string = not in_string
            out.append('"')
            index += 1
            continue

        if in_string and 32 <= value <= 126:
            out.append(chr(value))
            index += 1
            continue

        if 32 <= value <= 126:
            out.append(chr(value))
        elif value == 0xFF and index + 1 < len(body):
            out.append(f"<FF{body[index + 1]:02X}>")
            index += 1
        else:
            out.append(f"<{value:02X}>")
        index += 1

    return "".join(out)


def probe_basic(data: bytes, base_address: int = 0x0170, max_lines: int = 300) -> None:
    print("\n== Posible programa Locomotive BASIC tokenizado ==")
    print(f"Dirección base asumida: 0x{base_address:04X}")

    offset = 0
    seen_offsets: set[int] = set()
    parsed = 0

    while offset + 4 <= len(data) and parsed < max_lines:
        if offset in seen_offsets:
            print(f"AVISO: bucle en offset 0x{offset:04X}")
            break
        seen_offsets.add(offset)

        next_address = int.from_bytes(data[offset : offset + 2], "little")
        if next_address == 0:
            print(f"Fin BASIC en offset 0x{offset:04X}")
            break

        line_number = int.from_bytes(data[offset + 2 : offset + 4], "little")
        terminator = data.find(b"\x00", offset + 4)
        if terminator < 0:
            print(f"AVISO: línea {line_number} sin terminador.")
            break

        body = data[offset + 4 : terminator]
        expected_offset = next_address - base_address

        status = ""
        if not (offset + 5 <= expected_offset <= len(data)):
            status = f" [puntero extraño -> 0x{next_address:04X}]"
            next_offset = terminator + 1
        else:
            next_offset = expected_offset
            if next_offset != terminator + 1:
                status = (
                    f" [puntero=0x{next_address:04X}, "
                    f"terminador siguiente=0x{base_address + terminator + 1:04X}]"
                )

        print(f"{line_number:5d}: {render_basic_body(body)}{status}")
        parsed += 1

        if next_offset <= offset:
            print("AVISO: el siguiente offset no avanza.")
            break
        offset = next_offset

    if parsed == 0:
        print("No se pudo reconocer una cadena de líneas BASIC.")


def probe_file(path: Path) -> None:
    data = path.read_bytes()
    print("=" * 78)
    print(f"Archivo : {path}")
    print(f"Tamaño  : {len(data)} bytes")
    print(f"SHA256  : {sha256(data)}")
    print(f"Entropía: {entropy(data):.4f} bits/byte")
    print("\nPrimeros 128 bytes:")
    print(hexdump(data, 128))

    strings = ascii_strings(data)
    print(f"\nCadenas ASCII ({len(strings)} encontradas; primeras 60):")
    for offset, text in strings[:60]:
        print(f"  0x{offset:04X}: {text}")

    if path.suffix.upper() == ".BAS":
        probe_basic(data)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sondea los payloads AMSDOS extraídos y prueba a recorrer BASIC tokenizado."
    )
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()

    for path in args.paths:
        if not path.is_file():
            parser.error(f"No existe: {path}")
        probe_file(path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
