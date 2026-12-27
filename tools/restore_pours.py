"""Restore BB-R2 board overrides after atopile refreshes footprints."""
import argparse
from pathlib import Path

import pcbnew as k


SOLID_GROUND = {
    "imu.package": "6",
    "imu.power_caps[0]": "2",
    "audio.bulk_cap": "2",
    "esp32.c_en": "2",
    "esp32.ic": "1",
    "power_sys.ntc_return": "1",
    "power_sys.enable_pulldown": "2",
    "power_sys.battery_conn": "2",
    "power_sys.charger.package": "11",
    "power_sys.charger.input_cap": "2",
    "usb_conn.esd_protection.decoupling_capacitor": "2",
}

# Keep crowded body outlines in the assembly drawing. U4 and U10 have
# separate board-level pin-one dots outside the neighboring solder masks.
FAB_OUTLINES = {
    "lights.leds[0].decoupling_cap", "lights.leds[1].decoupling_cap",
    "lights.shifter.shifter.decoupling_caps[0]",
    "lights.shifter.shifter.decoupling_caps[1]",
    "power_sys.charger.battery_cap", "power_sys.charger.input_cap",
    "power_sys.charger.system_cap", "power_sys.battery_conn",
    "power_sys.conv_3v3.feedback_divider.chain.resistors[1]",
    "power_sys.gauge.i2c_pullups[1]", "esp32.r_en",
    "audio.i2s_series[2]", "usb_conn.connector.package",
}


def restore_graphics(fp, address):
    for item in fp.GraphicalItems():
        if not isinstance(item, k.PCB_SHAPE) or item.GetLayer() != k.F_SilkS:
            continue
        move = address in FAB_OUTLINES
        if address in {"power_sys.gauge.package", "lights.shifter.shifter.package"}:
            move = item.GetShape() in {k.SHAPE_T_CIRCLE, k.SHAPE_T_ARC}
        if address == "esp32.ic":
            # Antenna overhang on the left edge of the 92 mm board.
            move = min(item.GetStart().x, item.GetEnd().x) <= k.FromMM(186)
        if move:
            item.SetLayer(k.F_Fab)


def restore(path):
    board = k.LoadBoard(str(path.resolve()))
    pending = SOLID_GROUND.copy()
    for fp in board.GetFootprints():
        if not fp.HasFieldByName("atopile_address"):
            continue
        address = fp.GetFieldByName("atopile_address").GetText()
        restore_graphics(fp, address)
        if address == "mic.mic":
            # The upstream library defines the sound port as a plated hole.
            ports = [pad for pad in fp.Pads() if not pad.GetNumber()]
            if len(ports) != 1 or ports[0].GetDrillSize().x != k.FromMM(0.4):
                raise SystemExit("Review changed ICS-43434 acoustic port")
            ports[0].SetAttribute(k.PAD_ATTRIB_NPTH)
        if address not in pending:
            continue
        pad = fp.FindPadByNumber(pending.pop(address))
        if not pad or pad.GetNetname() != "lv":
            raise SystemExit(f"Expected a ground pad on {address}. No file saved.")
        pad.SetLocalZoneConnection(k.ZONE_CONNECTION_FULL)
    if pending:
        raise SystemExit(f"Missing footprints {list(pending)}. No file saved.")
    k.ZONE_FILLER(board).Fill(board.Zones())
    if not k.SaveBoard(str(path.resolve()), board):
        raise SystemExit(f"Could not save {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path, nargs="?",
                        default=Path(__file__).resolve().parents[1] /
                        "layouts/default/default.kicad_pcb")
    restore(parser.parse_args().board)
