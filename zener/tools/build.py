"""Build the board: evaluate the Zener source, sync the layout, check the result.

Uses the pinned pcbc release. The first run downloads it from GitHub, checks
its SHA-256 and unpacks it into zener/.pcb/toolchain. Later runs are offline.
Set PCBC to use another binary. Needs Python 3.14 (zstd) and KiCad 10.

Save and close the board in KiCad first: the sync rewrites the file.

usage: build.py              build, sync, check, then DRC
       build.py --check-only leave the layout alone
       build.py --no-drc     skip DRC
       build.py --keep-groups  keep the module groups the sync adds
"""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from collections import Counter
from pathlib import Path

from kicad_text import blocks

ZENER = Path(__file__).resolve().parents[1]
BOARD = ZENER / "layout/BBR2/BBR2.kicad_pcb"
VERSION = "0.4.119"
RELEASE = f"https://github.com/diodeinc/pcb/releases/download/v{VERSION}/"
STDLIB = ("stdlib.tar.zst", "1e5ec54897c2f6e7a78b644f46340d57798c2d676dbb93a9734fc906bd0328aa")
BINARIES = {
    ("Windows", "AMD64"): (
        "pcbc-x86_64-pc-windows-msvc.exe",
        "d3dd53f642583db367b413689b122bbf50d58968a71d3c3feb00703c7b9bc710",
    ),
    ("Linux", "x86_64"): (
        "pcbc-x86_64-unknown-linux-musl",
        "a7b07f646d49aa1961b4b5cefc7d9a6c18efbf3507a1ec6866c3aab081a91258",
    ),
}


def download(name, sha256, target):
    print(f"downloading {name}")
    with urllib.request.urlopen(RELEASE + name) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise SystemExit(f"{name}: checksum mismatch, not installed")
    target.write_bytes(data)


def compiler():
    if custom := os.environ.get("PCBC"):
        return custom
    if found := shutil.which("pcbc"):
        return found
    root = ZENER / ".pcb/toolchain" / VERSION
    binary = root / "bin/pcbc.exe"  # the suffix is only needed on Windows
    if not (root / "complete").exists():
        key = (platform.system(), platform.machine())
        if key not in BINARIES:
            raise SystemExit(f"No pinned pcbc for {key}. Install {VERSION} and set PCBC.")
        from compression import zstd

        # pcbc looks for its standard library at ../lib/std.
        (root / "bin").mkdir(parents=True, exist_ok=True)
        (root / "lib/std").mkdir(parents=True, exist_ok=True)
        download(*BINARIES[key], binary)
        binary.chmod(0o755)
        download(*STDLIB, root / "stdlib.tar.zst")
        with zstd.open(root / "stdlib.tar.zst") as stream, tarfile.open(fileobj=stream, mode="r|") as archive:
            archive.extractall(root / "lib/std", filter="data")
        (root / "stdlib.tar.zst").unlink()
        (root / "complete").touch()
    return str(binary)


def kicad_cli():
    if custom := os.environ.get("KICAD_CLI"):
        return custom
    default = Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")
    return str(default) if default.exists() else shutil.which("kicad-cli") or "kicad-cli"


def strip_groups():
    """Remove the module groups that every sync re-creates.

    KiCad adds a new track to the group owning the pad it starts from, so
    deleting a group during rework would also delete unrelated routing.
    """
    text = BOARD.read_text(encoding="utf-8")
    for start, end, kind in reversed(list(blocks(text, 1))):
        if kind == "group":
            text = text[:start] + text[end:]
    BOARD.write_text(text, encoding="utf-8", newline="\n")


def drc():
    report = ZENER / "build/drc.json"
    report.parent.mkdir(exist_ok=True)
    command = [kicad_cli(), "pcb", "drc", "--refill-zones", "--format", "json", "-o", str(report), str(BOARD)]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
    data = json.loads(report.read_text(encoding="utf-8"))
    errors = [v for v in data["violations"] if v["severity"] == "error"]
    warnings = len(data["violations"]) - len(errors)
    print(f"DRC: {len(errors)} errors, {warnings} warnings, {len(data['unconnected_items'])} unconnected")
    for kind, count in Counter(v["type"] for v in errors).most_common():
        print(f"  {count} x {kind}")
    print(f"  details in {report}")
    return not errors and not data["unconnected_items"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--no-drc", action="store_true")
    parser.add_argument("--keep-groups", action="store_true")
    args = parser.parse_args()
    pcbc = compiler()
    subprocess.run([pcbc, "build", "--offline", "BBR2.zen"], cwd=ZENER, check=True)
    if not args.check_only:
        lock = BOARD.with_name(f"~{BOARD.name}.lck")
        if lock.exists():
            raise SystemExit(f"{BOARD.name} is open in KiCad. Save and close it first ({lock.name}).")
        subprocess.run([pcbc, "layout", "--offline", "--no-open", "BBR2.zen"], cwd=ZENER, check=True)
        if not args.keep_groups:
            strip_groups()
    subprocess.run([sys.executable, str(ZENER / "tools/check_board.py")], check=True)
    if not args.no_drc and not drc():
        sys.exit(1)


if __name__ == "__main__":
    main()
