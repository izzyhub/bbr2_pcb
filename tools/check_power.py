"""Verify the assembled power topology using KiCad 9's Python interpreter."""
from pathlib import Path
from math import dist

import pcbnew


board = pcbnew.LoadBoard(str(Path(__file__).resolve().parents[1] /
                            "layouts/default/default.kicad_pcb"))
parts = {fp.GetReference(): fp for fp in board.GetFootprints()}


def net(pin):
    ref, number = pin.split(".")
    name = parts[ref].FindPadByNumber(number).GetNetname()
    if not name:
        raise SystemExit(f"Unassigned pad {pin}")
    return name


groups = {
    "ground": "TP2.1 TP4.1 U7.5 U7.11 U6.2 SW4.1 R7.2 R26.2 C12.2 C13.2 R6.2 R8.2 R22.2 R23.2 CN4.1 U10.1 U10.4 U10.9 C31.2 C32.2 C14.2 C15.2 C16.2 Q3.1 Q4.1 R21.2 R36.2 C23.2 C30.2",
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
    "alert": "U10.5 R15.1 U2.15",
    "SCL": "U10.7 R16.2 U2.17 U3.13",
    "SDA": "U10.8 R17.2 U2.12 U3.14",
    "audio": "U9.4 U9.5 U1.7 U1.8",
    "servo": "TP3.1 C12.1 C13.1 U4.6 LED1.1 LED2.1 CN4.3 H6.2 H7.2 H8.2 H9.2 H10.2 H11.2",
    "charge current": "R6.1 U7.8",
    "input limit": "R8.1 U7.7",
    "CC1": "USB1.4 R22.1",
    "CC2": "USB1.10 R23.1",
}
used = {}
if parts["U10"].GetFieldByName("Partnumber").GetText() != "MAX17048G+T10":
    raise SystemExit("Recheck battery sensing for the selected gauge variant")
for label, pins in groups.items():
    names = {net(pin) for pin in pins.split()}
    if len(names) != 1:
        raise SystemExit(f"{label} split across {names}")
    name = names.pop()
    if name in used:
        raise SystemExit(f"{label} tied to {used[name]}")
    used[name] = label

sensor = {fp.GetReference() for fp in parts.values() for pad in fp.Pads()
          if pad.GetNetname() == net("TP1.1")}
if sensor != {"TP1", "U7"}:
    raise SystemExit(f"Unexpected TS/MR connection: {sensor}")

# Board-specific limits on pad-center separation, in mm. Routing still needs DRC.
for ref, pin, cap, limit in [
    ("U10", "3", "C32", 1.3), ("U7", "2", "C14", 4.0),
    ("U7", "10", "C15", 2.6), ("U7", "1", "C16", 2.2),
]:
    start = parts[ref].FindPadByNumber(pin).GetPosition()
    end = parts[cap].FindPadByNumber("1").GetPosition()
    if dist(pcbnew.ToMM(start), pcbnew.ToMM(end)) > limit:
        raise SystemExit(f"{cap} too far from {ref}.{pin} (limit {limit} mm)")
print(f"Verified {len(groups)} distinct nets, bypass placement and unshunted TS/MR.")

