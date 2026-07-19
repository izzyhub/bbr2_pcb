"""Fix known atopile-output syntax bugs in generated KiCad boards.

The atopile `mounting-holes` package ships footprints with a corrupted `tags`
field — every character as its own quoted string, e.g.
    (tags "m" "o" "u" "n" "t" "i" "n" "g" ...)
KiCad's s-expression parser rejects this ("Expecting ')'"), so the board won't
open. The bad data lives in the package sources and gets copied into
layouts/*/*.kicad_pcb on every `ato build`.

Run this after every build (it's idempotent and fast):
    python tools/patch_board.py            # patches layouts/**/*.kicad_pcb
    python tools/patch_board.py <files..>  # patches specific files
    python tools/patch_board.py --sweep    # also patches package sources
                                           # (.ato/modules + ../atopile-packages)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent

# (tags "a" "b" ...) with 2+ quoted strings -> (tags "ab...")
MULTI_TAGS = re.compile(r'\(tags\s+((?:"[^"]*"\s*){2,})\)')


def collapse_tags(match: re.Match) -> str:
    parts = re.findall(r'"([^"]*)"', match.group(1))
    return f'(tags "{"".join(parts)}")'


def patch_file(path: Path) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    fixed, n = MULTI_TAGS.subn(collapse_tags, text)
    if n:
        path.write_text(fixed, encoding="utf-8", newline="\n")
        print(f"patched {path} ({n} tags)")
    return bool(n)


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    sweep = "--sweep" in sys.argv

    if args:
        targets = [Path(a) for a in args]
    else:
        targets = sorted((PROJECT / "layouts").glob("**/*.kicad_pcb"))

    if sweep:
        for root in (PROJECT / ".ato" / "modules",
                     PROJECT / "parts",
                     PROJECT.parent / "atopile-packages"):
            if root.is_dir():
                targets += sorted(root.glob("**/*.kicad_mod"))
                targets += sorted(root.glob("**/*.kicad_pcb"))

    patched = sum(patch_file(p) for p in targets)
    print(f"done: {patched} of {len(targets)} files needed patching")
    return 0


if __name__ == "__main__":
    main()
