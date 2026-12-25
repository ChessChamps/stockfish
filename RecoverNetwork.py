"""Restore Stockfish 19's official NNUE file from a native Chess binary, APK or AAB."""
# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import argparse
import hashlib
import zipfile

DIGEST = "1a298aa575a085434d29027978dc36867fe9c5bcea9376654b7a8eba1e52dfc2"
HEADER = bytes.fromhex("fa8a446a05225ba8540000004e6574776f726b20747261696e65642077697468")
LENGTH = 98511183


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "Upstream")
    args = parser.parse_args()
    if zipfile.is_zipfile(args.binary):
        with zipfile.ZipFile(args.binary) as archive:
            path = next(p for p in archive.namelist() if p.endswith("/libStockfishLib.so"))
            payload = archive.read(path)
    else:
        payload = args.binary.read_bytes()
    start = payload.find(HEADER)
    if start < 0:
        raise ValueError("Missing embedded Stockfish 19 network")
    net = memoryview(payload)[start:start + LENGTH]
    if hashlib.sha256(net).hexdigest() != DIGEST:
        raise ValueError("Unexpected network checksum")
    args.out.mkdir(parents=True, exist_ok=True)
    file = args.out / f"nn-{DIGEST[:12]}.nnue"
    if file.exists():
        if hashlib.sha256(file.read_bytes()).hexdigest() != DIGEST:
            raise FileExistsError(f"Different file already exists at {file}")
    else:
        with file.open("xb") as target:
            target.write(net)
    print(f"{DIGEST}  {file}")


if __name__ == "__main__":
    main()
