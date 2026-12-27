"""Rebuild the design and BOM, restore board overrides, and verify the result."""
import argparse
import os
from pathlib import Path
import re
from shutil import copyfile
import subprocess
import sys
from threading import Thread

import parts_server

ROOT = Path(__file__).resolve().parents[1]
BOARD = "layouts/default/default.kicad_pcb"


def run(*args):
    subprocess.run(args, cwd=ROOT, check=True)


def rebuild():
    if not parts_server.VENDOR.is_dir():
        raise SystemExit("Missing ../atopile-packages/packages (see README.md)")
    # Prefer populated part numbers on a rebuild, independent of filesystem
    # enumeration order. Keep other candidates available for design changes.
    current = set(re.findall(r'\(property "LCSC" "C(\d+)"',
                             (ROOT / BOARD).read_text(encoding="utf8")))
    parts_server.CATALOG = sorted(parts_server.harvest(),
                                  key=lambda part: str(part.lcsc) not in current)
    with parts_server.ThreadingHTTPServer(("127.0.0.1", 8747), parts_server.Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run("ato", "build", "-t", "bom")
        finally:
            server.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true",
                        help="Check the current board and existing BOM without rebuilding")
    args = parser.parse_args()
    if os.name == "nt":
        bin_dir = Path(os.environ.get("KICAD9_BIN", r"C:\Program Files\KiCad\9.0\bin"))
        python, cli = bin_dir / "python.exe", bin_dir / "kicad-cli.exe"
    else:
        python, cli = "/usr/bin/python3", "kicad-cli"
    (ROOT / "build").mkdir(exist_ok=True)
    run(python, "-c", "import pcbnew")
    run(cli, "version")
    if not args.check_only:
        rebuild()
        run(sys.executable, "tools/patch_board.py", BOARD)
        run(python, "tools/restore_pours.py", BOARD)
    run(sys.executable, "tools/check_resistors.py")
    run(python, "tools/check_power.py")
    run(cli, "pcb", "drc", "--exit-code-violations", "--severity-error",
        "-o", "build/power-errors.rpt", BOARD)
    run(cli, "pcb", "drc", "-o", "build/board-review.rpt", BOARD)
    if not args.check_only:
        copyfile(ROOT / BOARD, ROOT / "build/builds/default/default.kicad_pcb")


if __name__ == "__main__":
    main()
