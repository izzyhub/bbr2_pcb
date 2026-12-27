"""Just enough KiCad board parsing for the tools here. Needs no KiCad install."""

import math
import re


def block_end(text, start):
    """Index just past the s-expression opening at start."""
    depth, i = 0, start
    while True:
        c = text[i]
        if c == '"':
            i += 1
            while text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1


def blocks(text, indent):
    """Yield (start, end, kind) of the expressions at the given tab depth."""
    pattern, i = re.compile(r"\n" + "\t" * indent + r"\((\w+)"), 0
    while match := pattern.search(text, i):
        i = block_end(text, match.start() + 1 + indent)
        yield match.start(), i, match[1]


def reference(fp):
    return re.search(r'\(property "Reference" "([^"]+)"', fp)[1]


def footprints(text):
    return {reference(text[a:b]): text[a:b] for a, b, kind in blocks(text, 1) if kind == "footprint"}


def pads(fp):
    """Yield (number, net name, absolute centre, radius) for each pad.

    The radius encloses the pad's bounding rectangle along its longer side.
    """
    at = re.search(r"\n\t\t\(at ([^)]+)\)", fp)[1].split()
    x, y = float(at[0]), float(at[1])
    angle = math.radians(float(at[2])) if len(at) > 2 else 0.0
    for a, b, kind in blocks(fp, 2):
        if kind != "pad":
            continue
        pad = fp[a:b]
        px, py = map(float, re.search(r"\(at (\S+) ([^\s)]+)", pad).groups())
        net = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', pad)
        yield (
            re.search(r'\(pad "([^"]*)"', pad)[1],
            net[1] if net else "",
            (x + px * math.cos(angle) + py * math.sin(angle), y - px * math.sin(angle) + py * math.cos(angle)),
            max(map(float, re.search(r"\(size (\S+) ([^\s)]+)\)", pad).groups())) / 2,
        )


def fields(fp):
    """Footprint fields by lower-case name."""
    return {k.lower(): v for k, v in re.findall(r'\n\t\t\(property "([^"]+)" "((?:[^"\\]|\\.)*)"', fp)}
