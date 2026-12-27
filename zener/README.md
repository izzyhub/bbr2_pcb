# BB-R2 in Zener

The board is written in [Zener](https://github.com/diodeinc/pcb) and laid out in
KiCad. The reasons behind the circuit are in [docs/DESIGN.md](../docs/DESIGN.md).

## Build

Needs Python 3.14 and **KiCad 10**: Zener writes KiCad 10 board files, which
KiCad 9 cannot open. Save and close the board in KiCad first.

```powershell
python zener/tools/build.py               # evaluate, sync layout, check, DRC
python zener/tools/build.py --check-only  # leave the layout alone
```

The first run downloads the pinned `pcbc` 0.4.119 and checks its SHA-256.
After that a build is offline. The script fails while DRC reports errors or
unconnected items.

## Files

| Path | Contents |
|---|---|
| `BBR2.zen` | Board: rails, GPIO map, connectors, design rules |
| `modules/` | One file per circuit: power system, charger, gauge, buck-boost, USB-C, ESP32, audio, mic, IMU, lights, servo port |
| `components/` | One folder per part: pin map, symbol, footprint with its 3D model embedded |
| `catalog.zen` | MPN, manufacturer, LCSC number and footprint for every part |
| `layout/BBR2/` | KiCad project |
| `tools/build.py` | The command above |
| `tools/check_board.py` | Power nets by physical pin, key part numbers, bypass distances |

## Working on it

- **Passives** are picked by value and package from `catalog.zen`. For a new
  value, add its row there first.
- **Designators** come from instance names, so `Resistor(name="R8", ...)` is R8.
  Modules used more than once take their numbers as parameters.
- **Footprints**: the board keeps its own copy, which carries the silkscreen
  edits and solid ground pads. `pcb layout --sync-footprints` and KiCad's
  "Update Footprints from Library" both discard those.
- **Net classes** match by net name in `BBR2.kicad_pro`. After renaming a net
  in the source, rename its pattern there too.
- **Groups**: every sync adds one KiCad group per module. `build.py` removes
  them, since deleting a group also deletes tracks drawn from its pads.

## History

The board was designed in atopile and ported in December 2026. The commit
"Snapshot the atopile design before the Zener port" holds the last atopile
sources and layout. Several symbols, footprints and circuits come from
[atopile's packages](https://github.com/atopile/packages) under the
[MIT license](../docs/atopile-LICENSE.txt).
