# bbr2_pcb

Brain board for a Michael Baddeley–style BB-R2 mini droid: ESP32-S3 (wakeword-
capable), I2S mic + speaker amp, IMU, 6 servo outputs, addressable lights,
Grove/Qwiic sensor ports (Grove Vision AI V2 camera, mmWave), and a 1S LiPo
power system with USB-C + Qi charging.

This revision requires a cell-mounted NTC and an external switched, protected
5 V supply for servos and LEDs. Charging is enabled only with SW4 off.
See the [wiring and bench checks](docs/DESIGN.md#operating-modes) and
[off-board BOM](docs/harness.csv) before connecting a pack.

**Read [docs/DESIGN.md](docs/DESIGN.md) first** — architecture, part choices,
GPIO map, connector pinouts, and the current workaround for the atopile
registry outage.

Created by Izzy <izzy@izzyhub.com>

## Zener version

[`zener/`](zener/README.md) holds the same board ported from atopile to Zener.
It builds offline with `python zener/tools/build.py` and uses KiCad 10. The
two layouts are separate files, so route new changes in only one of them.

## Building with atopile

Use atopile 0.15.7 and KiCad 9 with its Python bindings. Save and close
the PCB editor before regenerating the layout. The project expects a
sibling checkout of the packages repository. For a new checkout on Windows,
exclude packages with filenames containing asterisks.

```powershell
git clone --no-checkout https://github.com/atopile/packages.git ../atopile-packages
git -C ../atopile-packages sparse-checkout set --no-cone '/packages/*' '!/packages/pin-headers/' '!/packages/pjrc-teensy-4-1/' '!/packages/rj45-connectors/'
git -C ../atopile-packages checkout 38e6b64baece2ec1dcaffbfa1715763b06d3e597
ato sync
python tools/build_board.py
```

The wrapper starts the local parts service on port 8747, updates the design
and BOM, fixes generated tags, reapplies board overrides, refills copper
and runs the BOM, connectivity and KiCad checks. A cold parts cache needs
EasyEDA access. Set `KICAD9_BIN` for a nonstandard Windows installation.

Use `python tools/build_board.py --check-only` to check an existing board and
BOM. Review `build/board-review.rpt` for warnings. The wrapper does not
refresh manufacturing exports. Generate those from the verified layout
after verifying all design changes. Complete the bench and mechanical checks in [DESIGN.md](docs/DESIGN.md).

## Layout

`ato build` emits/updates `layouts/default/default.kicad_pcb`. Open it in
KiCad 9 for placement + routing; re-running the wrapper preserves layout while
syncing netlist changes.

## Project files

| File | Contents |
|---|---|
| `main.ato` | Top-level `App`: ESP32-S3 + all subsystems, GPIO assignments |
| `power.ato` | Battery, BQ25185 charger, MAX17048 gauge, 3V3 + 5V TPS63020 rails, power switch, PTC fusing |
| `max17048.ato`, `bq25185.ato` | Local gauge and charger modules adapted from [atopile packages](docs/atopile-LICENSE.txt) |
| `tps63020_switched.ato` | Local copy of the atopile TPS63020 driver with EN exposed (upstream ties it to VINA) |
| `audio.ato` | MAX98357A amp + speaker connector |
| `servos.ato` | 6x 3-pin servo headers |
| `lights.ato` | Level shifter + on-board SK6805s + LED string connector |
| `expansion.ato` | Grove I2C / Grove UART ports |
| `parts/` | Local atomic parts (amp, connectors, diodes, bulk caps, PTC fuses) |
| `tools/parts_server.py` | Local components-API stand-in |
| `tools/patch_board.py` | Post-build fix for corrupted `(tags ...)` in generated boards |
