"""Check the board's power topology, key values and bypass placement.

The expected nets are written out by physical pin, independent of the Zener
source, so a mistake in a module shows up here. Reads the board file only.

usage: check_board.py [board.kicad_pcb]
"""

import sys
from math import dist
from pathlib import Path

from kicad_text import fields, footprints, pads

BOARD = Path(__file__).resolve().parents[1] / "layout/BBR2/BBR2.kicad_pcb"

# Each group is one net, and no two groups share a net.
NETS = {
    "ground": "TP2.1 TP4.1 U7.5 U7.11 U6.2 SW4.1 SW4.4 R7.2 R26.2 C12.2 C13.2 R6.2 R8.2 R22.2 R23.2 CN4.1"
    " U10.1 U10.4 U10.9 C31.2 C32.2 C14.2 C15.2 C16.2 Q3.1 Q4.1 R21.2 R36.2 C23.2 C30.2"
    " USB1.13 USB1.14 USB1.15 USB1.16",
    # Reverse-polarity FETs: drains at the connector, sources at the fuse.
    "cell": "U6.1 Q3.3 Q4.3",
    "cell after reverse FETs": "Q3.2 Q4.2 F4.1",
    # MAX17048 measures VDD (3). Checking CELL (2) alone misses a broken gauge.
    "fused cell": "F4.2 U7.2 U10.2 U10.3 C31.1 C32.1 C14.1",
    "charger input": "U7.10 C15.1 Q1.2 Q2.2",
    # Cross-coupled OR-ing: each gate sits on the other source.
    "USB input": "F1.2 Q2.3 Q1.1 R21.1",
    "aux input": "F3.2 Q1.3 Q2.1 R36.1",
    "system": "U7.1 C16.1 SW4.3 U8.10 U8.11 U9.10 U9.11",
    "switch and charge inhibit": "SW4.2 R37.1 U7.4 U8.12 U9.12 R7.1 R26.1",
    "boost enable wire": "TP5.1 R37.2",
    "remote NTC": "TP1.1 U7.6",
    "logic": "U8.4 U8.5 U2.2 R19.1 R20.1 R15.2 R16.1 R17.1",
    "expansion": "F2.2 CN2.3 CN3.3 CN6.2",
    "alert": "U10.5 R15.1 U2.15",
    "SCL": "U10.7 R16.2 U2.17 U3.13 CN2.1 CN6.4",
    "SDA": "U10.8 R17.2 U2.12 U3.14 CN2.2 CN6.3",
    "audio": "U9.4 U9.5 U1.7 U1.8",
    "servo": "TP3.1 C12.1 C13.1 U4.6 LED1.1 LED2.1 CN4.3 H6.2 H7.2 H8.2 H9.2 H10.2 H11.2",
    "charge current": "R6.1 U7.8",
    "input limit": "R8.1 U7.7",
    "CC1": "USB1.4 R22.1",
    "CC2": "USB1.10 R23.1",
}

# TS/MR must see the remote sensor and nothing else.
ONLY = {"remote NTC": {"TP1", "U7"}}

# LCSC part numbers of the values that set voltages, currents and charging.
PARTS = {
    "C1525": "C32",  # 100nF
    "C52923": "C31",  # 1uF
    "C15850": "C14 C15 C16",  # 10uF
    "C25905": "R22 R23",  # 5.1k
    "C852865": "R6",  # 604
    "C25762": "R8",  # 18k
    "C25744": "R19 R20 R21 R36",  # 10k
    "C25743": "R9",  # 107k
    "C2998158": "R10",  # 19.1k
    "C2933066": "R12",  # 102k
    "C25851": "R13",  # 11.3k
    "C2682616": "U10",  # MAX17048, which senses on VDD. The MAX17049 does not.
}

# Largest pad-centre distance in mm. Routing still needs DRC.
BYPASS = [("U10.3", "C32.1", 1.3), ("U7.2", "C14.1", 4.0), ("U7.10", "C15.1", 2.6), ("U7.1", "C16.1", 2.2)]


def check(path):
    text = path.read_text(encoding="utf-8")
    parts = footprints(text)
    net, position, errors = {}, {}, []
    for ref, fp in parts.items():
        for number, name, centre, _ in pads(fp):
            pin = f"{ref}.{number}"
            if net.setdefault(pin, name) != name:
                errors.append(f"{pin}: its pads are on both {net[pin]} and {name}")
            position.setdefault(pin, centre)

    owner = {}
    for label, pins in NETS.items():
        names = {pin: net.get(pin, "") for pin in pins.split()}
        if len(set(names.values())) != 1 or "" in names.values():
            errors.append(f"{label}: expected one net, found {names}")
            continue
        name = names[pins.split()[0]]
        if name in owner:
            errors.append(f"{label} is tied to {owner[name]} ({name})")
        owner[name] = label
        users = {pin.split(".")[0] for pin, n in net.items() if n == name}
        if label in ONLY and users != ONLY[label]:
            errors.append(f"{label}: unexpected connections {sorted(users)}")

    for lcsc, refs in PARTS.items():
        for ref in refs.split():
            found = fields(parts[ref]).get("lcsc") if ref in parts else "no footprint"
            if found != lcsc:
                errors.append(f"{ref}: expected {lcsc}, found {found}")

    for pin, cap, limit in BYPASS:
        gap = dist(position[pin], position[cap])
        if gap > limit:
            errors.append(f"{cap} is {gap:.2f} mm from {pin} (limit {limit} mm)")
    return errors


if __name__ == "__main__":
    board = Path(sys.argv[1]) if len(sys.argv) > 1 else BOARD
    problems = check(board)
    for problem in problems:
        print("ERROR", problem)
    if problems:
        sys.exit(1)
    print(f"{len(NETS)} nets, {sum(len(r.split()) for r in PARTS.values())} key parts and bypass placement verified")
