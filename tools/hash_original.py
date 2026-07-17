from __future__ import annotations

import argparse
import hashlib
from pathlib import Path


def digest(path: Path, algorithm: str) -> str:
    hasher = hashlib.new(algorithm)
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Calcula hashes del original de referencia.")
    parser.add_argument("path", type=Path)
    args = parser.parse_args()

    if not args.path.is_file():
        parser.error(f"No existe el archivo: {args.path}")

    print(f"Archivo : {args.path}")
    print(f"Tamaño  : {args.path.stat().st_size} bytes")
    print(f"MD5     : {digest(args.path, 'md5')}")
    print(f"SHA1    : {digest(args.path, 'sha1')}")
    print(f"SHA256  : {digest(args.path, 'sha256')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
