"""Match orderable parts against the PCB and enforce critical component values."""
import csv
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
board = (root / "layouts/default/default.kicad_pcb").read_text(encoding="utf8")
with (root / "build/builds/default/default.bom.csv").open(encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

order = {}
for row in rows:
    refs = [ref.strip() for ref in row["Designator"].split(",")]
    if len(refs) != int(row["Quantity"]):
        raise SystemExit(f"Incorrect BOM quantity for {refs}")
    for ref in refs:
        if ref in order:
            raise SystemExit(f"Duplicate BOM designator {ref}")
        order[ref] = row
print(f"Checking {len(order)} ordered parts against the PCB")

expected = {
    "power_sys.gauge.bypass_cap": ("100nF", "C1525"),
    "power_sys.gauge.battery_cap": ("1µF", "C52923"),
    "power_sys.charger.battery_cap": ("10µF", "C15850"),
    "power_sys.charger.input_cap": ("10µF", "C15850"),
    "power_sys.charger.system_cap": ("10µF", "C15850"),
    "usb_conn.cc_resistors[0]": ("5.1kΩ", "C25905"),
    "usb_conn.cc_resistors[1]": ("5.1kΩ", "C25905"),
    "power_sys.charger.charge_current_resistor": ("604Ω", "C852865"),
    "power_sys.charger.ilim_vset_resistor": ("18kΩ", "C25762"),
    "power_sys.stat_pullups[0]": ("10kΩ", "C25744"),
    "power_sys.stat_pullups[1]": ("10kΩ", "C25744"),
}
for block in re.split(r'(?m)^\s*\(footprint "', board)[1:]:
    fields = dict(re.findall(r'\(property "([^"]+)" "([^"]*)"', block))
    address = fields.get("atopile_address")
    ref = fields["Reference"]
    if ref in {"TP1", "TP2", "TP3", "TP4", "TP5", "H2", "H3", "H4"}:
        continue  # Bare test pads and mounting holes
    row = order.pop(ref, None)
    if (not row or row["LCSC Part #"] != fields.get("LCSC")
            or row["Partnumber"] != fields.get("Partnumber")):
        raise SystemExit(f"{ref} missing or mismatched in order BOM")
    if address in {"power_sys.ts_resistor", "power_sys.fuse_servo"}:
        raise SystemExit(f"Obsolete component in layout: {address}")
    if address not in expected:
        continue
    target = expected.pop(address)
    pcb = fields["Value"].split()[0], fields["LCSC"]
    bom = row["Value"].split()[0], row["LCSC Part #"]
    if pcb != target or bom != target:
        raise SystemExit(f"{ref} {address} expected {target}, PCB {pcb}, BOM {bom}")
    print(ref, address, target[0].replace("Ω", "ohm"), target[1])
if expected:
    raise SystemExit(f"Missing PCB passives: {list(expected)}")
if order:
    raise SystemExit(f"BOM contains parts missing from PCB: {list(order)}")
