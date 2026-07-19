# bbr2_pcb

Brain board for a Michael Baddeley–style BB-R2 mini droid: ESP32-S3 (wakeword-
capable), I2S mic + speaker amp, IMU, 6 servo outputs, addressable lights,
Grove/Qwiic sensor ports (Grove Vision AI V2 camera, mmWave), and a 1S LiPo
power system with USB-C + Qi charging.

**Read [docs/DESIGN.md](docs/DESIGN.md) first** — architecture, part choices,
GPIO map, connector pinouts, and the current workaround for the atopile
registry outage.

Created by Izzy <izzy@izzyhub.com>

## Building

The upstream atopile components API is currently unreachable (July 2026), so
parts are served by a local stand-in that must be running during builds:

```powershell
# Terminal 1 — parts server (needs ../atopile-packages checkout, see below)
python tools/parts_server.py

# Terminal 2 — build, then fix atopile's broken mounting-hole tags syntax
# (KiCad refuses to open the board without the patch)
ato build
python tools/patch_board.py
```

Dependencies are vendored via `file://` specs from a sparse clone of
`github.com/atopile/packages` at `../atopile-packages`. To recreate it:

```powershell
git clone --depth 1 https://github.com/atopile/packages.git ..\atopile-packages
# (a few files with '*' in their names fail to checkout on Windows; harmless)
```

## Layout

`ato build` emits/updates `layouts/default/default.kicad_pcb`. Open it in
KiCad 9 for placement + routing; re-running `ato build` preserves layout while
syncing netlist changes.

## Project files

| File | Contents |
|---|---|
| `main.ato` | Top-level `App`: ESP32-S3 + all subsystems, GPIO assignments |
| `power.ato` | Battery, BQ25185 charger, MAX17048 gauge, 3V3 + 5V TPS63020 rails |
| `audio.ato` | MAX98357A amp + speaker connector |
| `servos.ato` | 6x 3-pin servo headers |
| `lights.ato` | Level shifter + on-board SK6805s + LED string connector |
| `expansion.ato` | Grove I2C / Grove UART ports |
| `parts/` | Local atomic parts (amp, connectors, diodes, bulk caps) |
| `tools/parts_server.py` | Offline components-API stand-in |
| `tools/patch_board.py` | Post-build fix for corrupted `(tags ...)` in generated boards |
