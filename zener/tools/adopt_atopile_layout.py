"""One-off migration: carry the atopile board's placement and routing over.

Zener's layout sync matches footprints by their `Path` property and KIID path,
which atopile boards lack. For every footprint with a counterpart of the same
designator on a freshly generated Zener board, this:

  * adds the Path, KIID path and footprint ID. With a matching ID the sync
    keeps the board's copy, so silkscreen and pad edits survive. Designators
    given with --from-library keep the old ID and are refreshed instead.
  * points the 3D model at the copy embedded in the Zener footprint.
  * drops atopile-only fields.

Nets take their Zener names. A track that ends on a pad whose net has since
been split off is removed, because it would bypass the part now in between.
Footprints without a counterpart are removed, and so are atopile's groups.
Net class patterns in the .kicad_pro follow the renamed nets.

Run `pcb layout` afterwards. It places new parts, fixes pad nets and adds the
module groups. The source files are only read.

usage: adopt_atopile_layout.py <atopile.kicad_pcb> <fresh.kicad_pcb> <out.kicad_pcb>
           [--from-library U5,...]
"""

import argparse
import json
import re
import uuid
from collections import Counter, defaultdict
from math import dist
from pathlib import Path

from kicad_text import blocks, footprints, pads, reference


def adopt(fp, fresh, keep_copy):
    keep = set(re.findall(r'\n\t\t\(property "([^"]+)"', fresh)) - {"Path"}
    out, i = [], 0
    for a, b, kind in blocks(fp, 2):
        out.append(fp[i:a])
        i = b
        name = re.match(r'\s*\(property "([^"]+)"', fp[a:b])
        if kind in ("path", "model", "embedded_files") or (name and name[1] not in keep):
            continue
        out.append(fp[a:b])
    tail = fp[i:]
    extra = [
        fresh[a:b]
        for a, b, kind in blocks(fresh, 2)
        if kind in ("path", "embedded_files", "model") or fresh[a:b].lstrip().startswith('(property "Path"')
    ]
    fp = "".join(out + extra) + tail
    if keep_copy:
        fpid = re.search(r'\(footprint "([^"]+)"', fresh)[1]
        fp = re.sub(r'\(footprint "[^"]+"', lambda _: f'(footprint "{fpid}"', fp, count=1)
    return fp


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("fresh", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--from-library", default="", metavar="REFS")
    args = parser.parse_args()
    refresh = set(filter(None, args.from_library.split(",")))
    src = args.source.read_text(encoding="utf-8")
    fresh_text = args.fresh.read_text(encoding="utf-8")
    old, new = footprints(src), footprints(fresh_text)

    # Rename each net after the Zener net that most of its pads now belong to.
    new_net = {(ref, num): net for ref, fp in new.items() for num, net, *_ in pads(fp)}
    votes, landings = defaultdict(Counter), []
    for ref, fp in old.items():
        for num, net, centre, radius in pads(fp):
            if net and (ref, num) in new_net:
                votes[net][new_net[ref, num]] += 1
                landings.append((net, ref, num, centre, radius))
    rename = {}
    for net, count in votes.items():
        # A tie is a net split in two. Prefer the side of the connector (U6).
        best = max(count.values())
        tied = [n for n, c in count.items() if c == best]
        at_connector = [new_net[r, p] for r, p in new_net if r == "U6" and new_net[r, p] in tied]
        rename[net] = (at_connector or sorted(tied))[0]
        if len(count) > 1:
            print(f"split net {net!r} -> {rename[net]!r}; pads elsewhere: {dict(count)}")
    groups = defaultdict(list)
    for net in sorted(votes, key=lambda n: -votes[n].total()):
        groups[rename[net]].append(net)
    for name, nets in groups.items():
        if len(nets) > 1:
            print(f"merged nets {nets} -> {name!r}")

    number = dict(re.findall(r'\n\t\(net (\d+) "([^"]*)"\)', src))
    out, i, stats = [], 0, Counter()
    for a, b, kind in blocks(src, 1):
        out.append(src[i:a])
        i, item = b, src[a:b]
        if kind == "group":
            stats["groups dropped"] += 1
            continue
        if kind == "footprint":
            ref = reference(item)
            if ref not in new:
                print(f"removed {ref}: not in the Zener design")
                continue
            item = adopt(item, new[ref], ref not in refresh)
            stats["footprints adopted"] += 1
        elif kind == "segment":
            old_net = number[re.search(r"\(net (\d+)\)", item)[1]]
            net = rename.get(old_net)
            points = [tuple(map(float, p)) for p in re.findall(r"\((?:start|end) (\S+) ([^\s)]+)\)", item)]
            wrong = [
                f"{ref}.{num}"
                for pad_net, ref, num, centre, radius in landings
                if pad_net == old_net and new_net[ref, num] != net and any(dist(p, centre) < radius for p in points)
            ]
            if wrong:
                print(f"cut {net} track {points}: it ends on {wrong[0]}, now a different net")
                continue
        out.append(item)
    out.append(src[i:])
    text = "".join(out)
    # Merged nets must share one net number.
    code = {net: num for num, net in number.items()}
    for nets in groups.values():
        for net in nets[1:]:
            text = re.sub(rf"\n\t\(net {code[net]} [^\n]*", "", text)
            text = re.sub(rf"\(net {code[net]}(?=[ )])", f"(net {code[nets[0]]}", text)
    text = re.sub(r'(\((?:net \d+|net_name) )"([^"]*)"\)', lambda m: f'{m[1]}"{rename.get(m[2], m[2])}")', text)
    embedded = [fresh_text[a:b] for a, b, kind in blocks(fresh_text, 1) if kind == "embedded_files"]
    end = text.rstrip().rindex(")")
    text = text[:end].rstrip() + "".join(embedded) + "\n)\n"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")

    project = json.loads(args.source.with_suffix(".kicad_pro").read_text(encoding="utf-8"))
    patterns = []
    for entry in project["net_settings"]["netclass_patterns"]:
        if entry["pattern"] in rename:
            patterns.append(entry | {"pattern": rename[entry["pattern"]]})
        else:
            print(f"dropped net class pattern {entry['pattern']!r}: matches no net")
    # Both halves of a split net keep its width.
    for net, count in votes.items():
        for entry in project["net_settings"]["netclass_patterns"]:
            if entry["pattern"] == net:
                patterns += [entry | {"pattern": n} for n, c in count.items() if n != rename[net]]
    project["net_settings"]["netclass_patterns"] = patterns
    project["meta"]["filename"] = args.out.with_suffix(".kicad_pro").name
    args.out.with_suffix(".kicad_pro").write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(dict(stats))


if __name__ == "__main__":
    main()
