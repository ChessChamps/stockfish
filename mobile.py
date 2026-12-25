#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the mobile release inputs and optionally prepare the iOS device sources."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
NET = "nn-1a298aa575a0.nnue"
FLAGS = ("-std=gnu++17 -DNDEBUG -DIS_64BIT -DUSE_NEON=8 -DUSE_POPCNT "
         "-fexceptions -fcxx-exceptions -fvisibility=hidden -fvisibility-inlines-hidden")


def verify():
    if not (ROOT / "Upstream" / NET).is_file():
        raise SystemExit(f"Missing {NET}. Run ./fetch-net.sh before building.")
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        digest = hashlib.sha256()
        with (ROOT / name).open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != expected:
            raise SystemExit(f"Checksum mismatch: {name}")

    with ZipFile(ROOT / "Upstream/Stockfish-19.zip") as archive:
        original = {name[len("Stockfish/"):] for name in archive.namelist()
                    if name.startswith("Stockfish/src/") and not name.endswith("/")}
        mirror = {p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*")
                  if p.is_file()}
        if original != mirror:
            raise SystemExit(f"Source file list mismatch: {sorted(original ^ mirror)}")
        for path in sorted(original):
            if (ROOT / path).read_bytes() != archive.read("Stockfish/" + path):
                raise SystemExit(f"Source differs from the release archive: {path}")
    print(f"Mobile inputs verified, including {len(original)} upstream source files.")


def stage_ios(output):
    units = (ROOT / "Sources.txt").read_text(encoding="ascii").splitlines()
    src = ROOT / "src"
    target = output / "ChessStockfish/src"
    output.mkdir(parents=True, exist_ok=False)
    for name in units + [p.relative_to(src).as_posix() for p in src.rglob("*.h")]:
        data = (src / name).read_bytes()
        if name == "shm.h":
            # Chess Champs, 2026-12-22. Use local storage for the iOS device net.
            guard = b" || defined(__APPLE__) || defined(__FreeBSD__)"
            if data.count(guard) != 1:
                raise SystemExit("Unexpected shared-memory configuration")
            data = data.replace(guard, b" || defined(__FreeBSD__)")
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    shutil.copyfile(ROOT / "Bridge.cpp", target / "Bridge.cpp")
    shutil.copyfile(ROOT / "Upstream" / NET, output / NET)
    print(f"Prepared iOS device inputs in {output}")
    return [target / name for name in units + ["Bridge.cpp"]]


def build_ios(output, sources):
    # The assembler resolves the embedded network relative to its working directory.
    sdk = subprocess.check_output(["xcrun", "--sdk", "iphoneos", "--show-sdk-path"],
                                  text=True).strip()
    objects = []
    for source in sources:
        obj = output / (source.stem + ".o")
        subprocess.run(["xcrun", "--sdk", "iphoneos", "clang++", "-isysroot", sdk,
                        "-target", "arm64-apple-ios15.0", "-O3", *FLAGS.split(),
                        "-c", source, "-o", obj], cwd=output, check=True)
        objects.append(obj)
    subprocess.run(["xcrun", "--sdk", "iphoneos", "libtool", "-static", "-o",
                    "libStockfishLib.a", *objects], cwd=output, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ios", type=Path, help="Stage sources in a new directory")
    parser.add_argument("--compile", action="store_true", help="Also build an ARM64 archive with Xcode")
    args = parser.parse_args()
    if args.compile and not args.ios:
        parser.error("--compile requires --ios")
    verify()
    if args.ios:
        dest = args.ios.resolve()
        if dest.exists():
            parser.error("Choose a new iOS output directory")
        files = stage_ios(dest)
        if args.compile:
            build_ios(dest, files)
