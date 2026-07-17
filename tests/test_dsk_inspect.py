from pathlib import Path

from tools.dsk_inspect import STANDARD_SIGNATURE, parse_dsk


def make_standard_dsk() -> bytes:
    header = bytearray(256)
    header[: len(STANDARD_SIGNATURE)] = STANDARD_SIGNATURE
    header[0x22:0x30] = b"PYTEST        "[:14]
    header[0x30] = 1
    header[0x31] = 1

    track_size = 256 + 512
    header[0x32:0x34] = track_size.to_bytes(2, "little")

    track = bytearray(track_size)
    track[: len(b"Track-Info\r\n")] = b"Track-Info\r\n"
    track[0x10] = 0
    track[0x11] = 0
    track[0x14] = 2
    track[0x15] = 1
    track[0x16] = 0x4E
    track[0x17] = 0xE5

    track[0x18:0x20] = bytes(
        [
            0,      # C
            0,      # H
            0xC1,   # R
            2,      # N => 512 bytes
            0,      # ST1
            0,      # ST2
            0, 0,
        ]
    )
    track[256:] = bytes([0xE5]) * 512
    return bytes(header + track)


def test_parse_standard_dsk(tmp_path: Path) -> None:
    path = tmp_path / "sample.dsk"
    path.write_bytes(make_standard_dsk())

    report, payloads = parse_dsk(path)

    assert report.format == "standard"
    assert report.declared_tracks == 1
    assert report.declared_sides == 1
    assert len(report.tracks) == 1
    assert report.tracks[0].sector_count == 1
    assert report.tracks[0].sectors[0].r == 0xC1
    assert len(payloads[(0, 0, 0xC1)]) == 512
