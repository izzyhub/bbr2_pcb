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
GPIO map and connector pinouts.

Created by Izzy <izzy@izzyhub.com>

## Status

The layout is not finished. The input and reverse-battery FETs (Q1–Q4) and
R21, R36 and R37 still need placing and routing, and the mic has to move to
the back. [reroute.md](reroute.md) is the checklist.

## Building

The board is written in [Zener](https://github.com/diodeinc/pcb) and needs
Python 3.14 and KiCad 10. Save and close the board in KiCad, then run

```powershell
python zener/tools/build.py
```

This evaluates the source, syncs the netlist into the layout without moving
anything already placed, checks the power nets and key part numbers, and runs
DRC. The first run downloads the pinned Zener compiler. After that a build is
offline. See [zener/README.md](zener/README.md) for the options and how to
change parts, nets and footprints.

Generate manufacturing files only from a layout that passes, and complete the
bench and mechanical checks in [DESIGN.md](docs/DESIGN.md).

## Project files

| Path | Contents |
|---|---|
| `zener/BBR2.zen` | Top level: rails, GPIO assignments, connectors, design rules |
| `zener/modules/` | Power system, charger, gauge, buck-boost, USB-C, ESP32, audio, mic, IMU, lights, servo port |
| `zener/components/` | Symbol, footprint and pin map for each part |
| `zener/catalog.zen` | MPN, manufacturer and LCSC number for each part |
| `zener/layout/BBR2/` | KiCad 10 project |
| `zener/tools/` | Build and check scripts |
| `docs/` | Design document, wiring map and off-board BOM |
| `reroute.md` | Outstanding layout work |
