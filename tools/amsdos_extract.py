from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from tools.dsk_inspect import DskError, parse_dsk


BLOCK_SIZE = 1024
DIRECTORY_SIZE = 2048
RECORD_SIZE = 128


class AmsdosError(ValueError):
    """Error al reconstruir el sistema de archivos CP/M/AMSDOS."""


@dataclass(frozen=True)
class DirectoryEntry:
    user: int
    name: str
    extension: str
    extent: int
    records: int
    blocks: list[int]
    slot: int

    @property
    def filename(self) -> str:
        return self.name if not self.extension else f"{self.name}.{self.extension}"


def clean_component(raw: bytes) -> str:
    return bytes(value & 0x7F for value in raw).decode(
        "ascii", errors="replace"
    ).rstrip(" ")


def valid_component(raw: bytes, allow_empty: bool = False) -> bool:
    cleaned = bytes(value & 0x7F for value in raw)
    stripped = cleaned.rstrip(b" ")

    if not stripped:
        return allow_empty

    return all(0x21 <= value <= 0x7E for value in stripped)


def parse_directory(directory: bytes) -> list[DirectoryEntry]:
    if len(directory) < DIRECTORY_SIZE:
        raise AmsdosError("El directorio no contiene los 2048 bytes esperados.")

    entries: list[DirectoryEntry] = []

    for slot in range(64):
        raw = directory[slot * 32 : (slot + 1) * 32]
        user = raw[0]

        if user == 0xE5 or user > 0x0F:
            continue
        if not valid_component(raw[1:9]):
            continue
        if not valid_component(raw[9:12], allow_empty=True):
            continue

        extent = ((raw[14] & 0x3F) << 5) | (raw[12] & 0x1F)
        records = raw[15]
        blocks = [value for value in raw[16:32] if value != 0]

        entries.append(
            DirectoryEntry(
                user=user,
                name=clean_component(raw[1:9]),
                extension=clean_component(raw[9:12]),
                extent=extent,
                records=records,
                blocks=blocks,
                slot=slot,
            )
        )

    return entries


def identify_layout(report) -> tuple[str, int, int]:
    first_track = min(
        report.tracks,
        key=lambda track: (track.track, track.side),
    )
    sector_ids = {sector.r for sector in first_track.sectors}

    if 0xC1 in sector_ids:
        return "data", 0, 0xC1
    if 0x41 in sector_ids:
        return "system", 2, 0x41
    if 0x01 in sector_ids:
        return "ibm-or-custom", 0, 0x01

    shown = ", ".join(f"0x{value:02X}" for value in sorted(sector_ids))
    raise AmsdosError(
        "No se reconoce el formato por sus identificadores de sector: "
        f"{shown}"
    )


def build_allocation_area(report, payloads, reserved_tracks: int) -> bytes:
    chunks: list[bytes] = []

    for track in sorted(report.tracks, key=lambda item: (item.track, item.side)):
        if track.track < reserved_tracks:
            continue

        for sector in sorted(track.sectors, key=lambda item: item.r):
            key = (sector.track, sector.side, sector.r)
            chunks.append(payloads[key])

    return b"".join(chunks)


def parse_amsdos_header(raw: bytes) -> dict | None:
    if len(raw) < 128:
        return None

    calculated = sum(raw[0:67]) & 0xFFFF
    stored = int.from_bytes(raw[67:69], "little")

    if calculated != stored:
        return None

    length_24 = int.from_bytes(raw[64:67], "little")
    logical_length = int.from_bytes(raw[24:26], "little")

    return {
        "valid": True,
        "header_filename": clean_component(raw[1:9]),
        "header_extension": clean_component(raw[9:12]),
        "file_type": raw[18],
        "data_length_16": int.from_bytes(raw[19:21], "little"),
        "load_address": int.from_bytes(raw[21:23], "little"),
        "logical_length": logical_length,
        "execution_address": int.from_bytes(raw[26:28], "little"),
        "length_24": length_24,
        "checksum_stored": stored,
        "checksum_calculated": calculated,
    }


def reconstruct_files(
    allocation_area: bytes,
    entries: list[DirectoryEntry],
    output: Path,
) -> list[dict]:
    grouped: dict[tuple[int, str, str], list[DirectoryEntry]] = defaultdict(list)

    for entry in entries:
        grouped[(entry.user, entry.name, entry.extension)].append(entry)

    raw_dir = output / "raw"
    files_dir = output / "files"
    raw_dir.mkdir(parents=True, exist_ok=True)
    files_dir.mkdir(parents=True, exist_ok=True)

    manifest: list[dict] = []

    for key, extents in sorted(grouped.items()):
        user, name, extension = key
        extents.sort(key=lambda item: item.extent)

        raw_file = bytearray()
        extent_manifest: list[dict] = []
        warnings: list[str] = []

        for extent in extents:
            extent_data = bytearray()

            for block in extent.blocks:
                start = block * BLOCK_SIZE
                end = start + BLOCK_SIZE

                if end > len(allocation_area):
                    warnings.append(
                        f"Bloque {block} fuera del área de asignación."
                    )
                    continue

                extent_data.extend(allocation_area[start:end])

            expected = extent.records * RECORD_SIZE
            if len(extent_data) < expected:
                warnings.append(
                    f"Extent {extent.extent}: {len(extent_data)} bytes "
                    f"disponibles, {expected} esperados."
                )

            raw_file.extend(extent_data[:expected])
            extent_manifest.append(asdict(extent))

        filename = name if not extension else f"{name}.{extension}"
        raw_path = raw_dir / f"{filename}.raw"
        raw_path.write_bytes(raw_file)

        header = parse_amsdos_header(raw_file)

        if header:
            declared_length = header["length_24"] or header["logical_length"]
            available = max(0, len(raw_file) - 128)
            payload_length = min(declared_length, available)

            if declared_length > available:
                warnings.append(
                    f"Cabecera declara {declared_length} bytes, "
                    f"pero solo hay {available} disponibles."
                )

            payload = bytes(raw_file[128 : 128 + payload_length])
        else:
            declared_length = len(raw_file)
            payload = bytes(raw_file)

        payload_path = files_dir / filename
        payload_path.write_bytes(payload)

        item = {
            "user": user,
            "filename": filename,
            "raw_path": str(raw_path),
            "payload_path": str(payload_path),
            "raw_size": len(raw_file),
            "payload_size": len(payload),
            "declared_length": declared_length,
            "amsdos_header": header,
            "extents": extent_manifest,
            "warnings": warnings,
        }
        manifest.append(item)

        print(
            f"{filename:<12} raw={len(raw_file):>6} "
            f"payload={len(payload):>6} "
            f"header={'sí' if header else 'no'}"
        )

        if header:
            print(
                f"  type={header['file_type']} "
                f"load=0x{header['load_address']:04X} "
                f"exec=0x{header['execution_address']:04X} "
                f"length={header['length_24']}"
            )

        for warning in warnings:
            print(f"  AVISO: {warning}")

    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extrae archivos CP/M/AMSDOS desde una imagen DSK de CPC."
    )
    parser.add_argument("dsk", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("build/amsdos"),
    )
    args = parser.parse_args()

    if not args.dsk.is_file():
        parser.error(f"No existe la imagen: {args.dsk}")

    try:
        report, payloads = parse_dsk(args.dsk)
        layout, reserved_tracks, first_sector = identify_layout(report)
        allocation_area = build_allocation_area(
            report,
            payloads,
            reserved_tracks,
        )
        entries = parse_directory(allocation_area[:DIRECTORY_SIZE])
    except (DskError, AmsdosError) as exc:
        parser.error(str(exc))

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "directory.bin").write_bytes(
        allocation_area[:DIRECTORY_SIZE]
    )

    print(f"Formato detectado     : {layout}")
    print(f"Pistas reservadas     : {reserved_tracks}")
    print(f"Primer sector         : 0x{first_sector:02X}")
    print(f"Entradas válidas      : {len(entries)}")
    print()

    manifest = reconstruct_files(allocation_area, entries, args.output)

    report_data = {
        "source": str(args.dsk),
        "source_sha256": report.sha256,
        "layout": layout,
        "reserved_tracks": reserved_tracks,
        "first_sector": first_sector,
        "block_size": BLOCK_SIZE,
        "directory_size": DIRECTORY_SIZE,
        "entries": [asdict(entry) for entry in entries],
        "files": manifest,
    }

    manifest_path = args.output / "manifest.json"
    manifest_path.write_text(
        json.dumps(report_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print()
    print(f"Manifest              : {manifest_path}")
    print(f"Archivos reconstruidos: {args.output / 'files'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
