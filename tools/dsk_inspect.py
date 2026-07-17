from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable


STANDARD_SIGNATURE = b"MV - CPCEMU Disk-File\r\nDisk-Info\r\n"
EXTENDED_SIGNATURE = b"EXTENDED CPC DSK File\r\nDisk-Info\r\n"
TRACK_SIGNATURE = b"Track-Info\r\n"


class DskError(ValueError):
    """Error de formato DSK."""


@dataclass(frozen=True)
class SectorInfo:
    track: int
    side: int
    c: int
    h: int
    r: int
    n: int
    st1: int
    st2: int
    size: int
    offset: int
    sha256: str


@dataclass(frozen=True)
class TrackInfo:
    track: int
    side: int
    offset: int
    size: int
    sector_count: int
    gap3: int
    filler: int
    sectors: list[SectorInfo]


@dataclass(frozen=True)
class DirectoryEntry:
    source_track: int
    source_side: int
    slot: int
    user: int
    filename: str
    extension: str
    extent: int
    records: int
    blocks: list[int]


@dataclass(frozen=True)
class DskReport:
    path: str
    format: str
    creator: str
    size: int
    sha256: str
    declared_tracks: int
    declared_sides: int
    tracks: list[TrackInfo]
    directory_candidates: list[DirectoryEntry]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_ascii(raw: bytes) -> str:
    chars = bytes(byte & 0x7F for byte in raw)
    return chars.decode("ascii", errors="replace").rstrip(" ")


def looks_like_filename(raw: bytes) -> bool:
    cleaned = bytes(byte & 0x7F for byte in raw)
    if not any(byte not in (0x00, 0x20) for byte in cleaned):
        return False
    return all(byte == 0x20 or 0x21 <= byte <= 0x7E for byte in cleaned)


def parse_directory_candidate(
    data: bytes, track: int, side: int
) -> list[DirectoryEntry]:
    entries: list[DirectoryEntry] = []
    for slot in range(0, len(data) // 32):
        entry = data[slot * 32 : slot * 32 + 32]
        if len(entry) != 32:
            continue

        user = entry[0]
        if user == 0xE5 or user > 0x0F:
            continue

        name_raw = entry[1:9]
        ext_raw = entry[9:12]
        if not looks_like_filename(name_raw):
            continue
        if not all((byte & 0x7F) == 0x20 or 0x21 <= (byte & 0x7F) <= 0x7E for byte in ext_raw):
            continue

        entries.append(
            DirectoryEntry(
                source_track=track,
                source_side=side,
                slot=slot,
                user=user,
                filename=clean_ascii(name_raw),
                extension=clean_ascii(ext_raw),
                extent=entry[12],
                records=entry[15],
                blocks=[value for value in entry[16:32] if value != 0],
            )
        )
    return entries


def parse_dsk(path: Path) -> tuple[DskReport, dict[tuple[int, int, int], bytes]]:
    raw = path.read_bytes()
    if len(raw) < 256:
        raise DskError("La imagen es demasiado pequeña para contener una cabecera DSK.")

    if raw.startswith(EXTENDED_SIGNATURE):
        dsk_format = "extended"
    elif raw.startswith(b"MV - CPC"):
        dsk_format = "standard"
    else:
        raise DskError("Firma DSK desconocida.")

    creator = raw[0x22:0x30].decode("ascii", errors="replace").rstrip("\x00 ")
    declared_tracks = raw[0x30]
    declared_sides = raw[0x31]
    if declared_tracks == 0 or declared_sides == 0:
        raise DskError("Geometría inválida en la cabecera.")

    total_track_slots = declared_tracks * declared_sides
    offset = 256
    tracks: list[TrackInfo] = []
    sector_payloads: dict[tuple[int, int, int], bytes] = {}

    if dsk_format == "standard":
        common_track_size = int.from_bytes(raw[0x32:0x34], "little")
        track_sizes = [common_track_size] * total_track_slots
    else:
        table = raw[0x34 : 0x34 + total_track_slots]
        if len(table) != total_track_slots:
            raise DskError("Tabla de tamaños de pista truncada.")
        track_sizes = [unit * 256 for unit in table]

    for slot, declared_track_size in enumerate(track_sizes):
        logical_track = slot // declared_sides
        logical_side = slot % declared_sides

        if declared_track_size == 0:
            continue
        if offset + declared_track_size > len(raw):
            raise DskError(
                f"Pista {logical_track}/{logical_side} excede el final de la imagen."
            )

        track_block = raw[offset : offset + declared_track_size]
        if not track_block.startswith(TRACK_SIGNATURE):
            raise DskError(
                f"Cabecera de pista inválida en offset 0x{offset:06X}."
            )
        if len(track_block) < 256:
            raise DskError("Cabecera de pista truncada.")

        track_number = track_block[0x10]
        side_number = track_block[0x11]
        sector_count = track_block[0x15]
        gap3 = track_block[0x16]
        filler = track_block[0x17]

        descriptors_end = 0x18 + sector_count * 8
        if descriptors_end > 256:
            raise DskError("La tabla de sectores no cabe en la cabecera de pista.")

        data_cursor = 256
        sectors: list[SectorInfo] = []

        for index in range(sector_count):
            desc = track_block[0x18 + index * 8 : 0x20 + index * 8]
            c, h, r, n, st1, st2 = desc[:6]

            if dsk_format == "extended":
                sector_size = int.from_bytes(desc[6:8], "little")
                if sector_size == 0:
                    sector_size = 128 << n
            else:
                sector_size = 128 << n

            if data_cursor + sector_size > len(track_block):
                raise DskError(
                    f"Sector R={r:02X} truncado en pista {track_number}/{side_number}."
                )

            payload = track_block[data_cursor : data_cursor + sector_size]
            absolute_offset = offset + data_cursor
            info = SectorInfo(
                track=track_number,
                side=side_number,
                c=c,
                h=h,
                r=r,
                n=n,
                st1=st1,
                st2=st2,
                size=sector_size,
                offset=absolute_offset,
                sha256=sha256_bytes(payload),
            )
            sectors.append(info)
            sector_payloads[(track_number, side_number, r)] = payload
            data_cursor += sector_size

        tracks.append(
            TrackInfo(
                track=track_number,
                side=side_number,
                offset=offset,
                size=declared_track_size,
                sector_count=sector_count,
                gap3=gap3,
                filler=filler,
                sectors=sectors,
            )
        )
        offset += declared_track_size

    directory_candidates: list[DirectoryEntry] = []
    for track in tracks:
        ordered = sorted(track.sectors, key=lambda sector: sector.r)
        if len(ordered) < 4:
            continue
        first_four = b"".join(
            sector_payloads[(sector.track, sector.side, sector.r)]
            for sector in ordered[:4]
        )
        found = parse_directory_candidate(first_four, track.track, track.side)
        if found:
            directory_candidates.extend(found)

    report = DskReport(
        path=str(path),
        format=dsk_format,
        creator=creator,
        size=len(raw),
        sha256=sha256_bytes(raw),
        declared_tracks=declared_tracks,
        declared_sides=declared_sides,
        tracks=tracks,
        directory_candidates=directory_candidates,
    )
    return report, sector_payloads


def dump_sectors(
    destination: Path,
    tracks: Iterable[TrackInfo],
    payloads: dict[tuple[int, int, int], bytes],
) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for track in tracks:
        for sector in track.sectors:
            filename = (
                f"t{sector.track:02d}_s{sector.side}_"
                f"r{sector.r:02X}_n{sector.n}_{sector.size}.bin"
            )
            payload = payloads[(sector.track, sector.side, sector.r)]
            (destination / filename).write_bytes(payload)


def print_summary(report: DskReport) -> None:
    sector_total = sum(track.sector_count for track in report.tracks)
    print(f"Archivo              : {report.path}")
    print(f"Formato              : DSK {report.format}")
    print(f"Creador              : {report.creator or '(sin identificar)'}")
    print(f"Tamaño               : {report.size} bytes")
    print(f"SHA256               : {report.sha256}")
    print(f"Geometría declarada  : {report.declared_tracks} pistas, "
          f"{report.declared_sides} cara(s)")
    print(f"Pistas formateadas   : {len(report.tracks)}")
    print(f"Sectores encontrados : {sector_total}")
    print(f"Entradas candidatas  : {len(report.directory_candidates)}")

    for entry in report.directory_candidates[:30]:
        qualified = entry.filename
        if entry.extension:
            qualified += "." + entry.extension
        print(
            f"  T{entry.source_track:02d}/S{entry.source_side} "
            f"U{entry.user:02d} {qualified:<12} "
            f"extent={entry.extent} records={entry.records}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspecciona una imagen Amstrad CPC DSK estándar o extendida."
    )
    parser.add_argument("dsk", type=Path)
    parser.add_argument("--json", dest="json_path", type=Path)
    parser.add_argument("--dump-sectors", type=Path)
    args = parser.parse_args()

    if not args.dsk.is_file():
        parser.error(f"No existe la imagen: {args.dsk}")

    try:
        report, payloads = parse_dsk(args.dsk)
    except DskError as exc:
        parser.error(str(exc))

    print_summary(report)

    if args.json_path:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(
            json.dumps(asdict(report), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"Informe JSON         : {args.json_path}")

    if args.dump_sectors:
        dump_sectors(args.dump_sectors, report.tracks, payloads)
        print(f"Sectores volcados    : {args.dump_sectors}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
