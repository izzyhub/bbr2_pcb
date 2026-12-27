#!/usr/bin/env python3
"""Remove atopile-generated groups from a KiCad PCB.

KiCad adds newly drawn tracks to whichever group owns the pad they start from,
so a stray "delete group" during rework wipes out unrelated routing. atopile
re-creates these groups on every `ato build` (footprint membership only, see
faebryk/exporters/pcb/layout/layout_sync.py:sync_groups), so re-run this after
each build while hand-routing.

Usage:
    python scripts/strip_pcb_groups.py [path/to/board.kicad_pcb] [--dry-run]

Only the `(group ...)` blocks are removed; nothing else in the file is touched.
A timestamped backup is written next to the board before saving.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

DEFAULT_BOARD = Path("layouts/default/default.kicad_pcb")


def find_group_spans(text: str) -> list[tuple[int, int, str]]:
    """Return (start, end, name) for every top-level (group ...) block."""
    spans: list[tuple[int, int, str]] = []
    idx = 0
    while True:
        start = text.find("(group ", idx)
        if start == -1:
            return spans

        # Walk the s-expression, tracking quoted strings so parens inside
        # names/uuids don't throw off the depth count.
        depth = 0
        pos = start
        in_string = False
        while pos < len(text):
            ch = text[pos]
            if in_string:
                if ch == "\\":
                    pos += 2
                    continue
                if ch == '"':
                    in_string = False
            elif ch == '"':
                in_string = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            pos += 1

        if pos >= len(text):
            raise ValueError(f"unterminated (group ...) block at offset {start}")

        end = pos + 1
        name = text[start + 7 : text.find("\n", start)].strip().strip('"')

        # Swallow the leading indentation and the trailing newline so we don't
        # leave a blank line behind.
        line_start = text.rfind("\n", 0, start) + 1
        if text[line_start:start].strip() == "":
            start = line_start
        if text[end : end + 1] == "\n":
            end += 1

        spans.append((start, end, name))
        idx = end


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", nargs="?", type=Path, default=DEFAULT_BOARD)
    parser.add_argument(
        "--dry-run", action="store_true", help="report what would be removed"
    )
    args = parser.parse_args()

    board: Path = args.board
    if not board.is_file():
        print(f"error: {board} not found", file=sys.stderr)
        return 1

    text = board.read_text(encoding="utf-8")
    spans = find_group_spans(text)

    if not spans:
        print(f"{board}: no groups found, nothing to do")
        return 0

    for _, _, name in spans:
        print(f"  removing group {name!r}")

    if args.dry_run:
        print(f"{board}: {len(spans)} group(s) would be removed (dry run)")
        return 0

    out = []
    cursor = 0
    for start, end, _ in spans:
        out.append(text[cursor:start])
        cursor = end
    out.append(text[cursor:])

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = board.with_name(f"{board.stem}.{stamp}.groups.bak")
    shutil.copy2(board, backup)

    board.write_text("".join(out), encoding="utf-8")
    print(f"{board}: removed {len(spans)} group(s) (backup: {backup.name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
