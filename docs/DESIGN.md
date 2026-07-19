# BB-R2 Brain Board — Design

A single controller PCB that upgrades a Michael Baddeley–style mini droid (starting
with the BB-R2 in the `droids` Fusion 360 project) from an RC toy into a small
autonomous droid with personality: it can hear, speak, see (via an external camera
module), sense motion, drive its servos, and recharge without disassembly.

## Goals

- **Brain**: ESP32-S3 with 8 MB PSRAM + 16 MB flash — enough for ESP-SR wakeword
  (WakeNet) + command recognition (MultiNet), Wi-Fi/BLE networking (ESPHome/MQTT or
  custom firmware), and personality logic.
- **Hearing**: I2S MEMS microphone suitable for wakeword work.
- **Voice**: I2S class-D amp + small speaker for droid noises.
- **Sight** (committed for v1): Seeed Grove Vision AI V2 module on the Grove I2C
  port (person/cat detection runs on the camera's own NPU; results come back over
  I2C). The camera looks out through an aperture in the dome eye — already test
  printed with a negative volume in the Fusion model.
- **Spatial sense** (optional): connector for a UART mmWave presence sensor
  (LD2410-class or Seeed Grove mmWave).
- **Motion**: 6 servo outputs (2 continuous-rotation drive servos + dome + spares).
- **Feeling**: on-board IMU for pickup/shake/tilt detection.
- **Lights**: addressable LEDs on board + connector for a dome/body LED string.
- **Power**: 1S LiPo, USB-C charging, plus an aux 5 V input so an off-the-shelf Qi
  receiver coil can be glued into the shell for wireless charging.

Non-goals for v1: camera soldered onto this PCB (the Vision AI V2 stays a separate
module so the camera can sit at the eye independent of board placement), Qi coil
electronics on the PCB (use a ready-made 5 V receiver module), motor H-bridges
(Baddeley minis use hobby servos, not bare DC motors).

## System architecture

```mermaid
flowchart LR
    subgraph power [Power]
        USBC[USB-C 5V] -->|schottky| CHG[BQ25185 charger + power path]
        QI[AUX 5V in / Qi receiver] -->|schottky| CHG
        BATT[1S LiPo JST-PH] --- CHG
        CHG -->|VSYS| BB1[TPS63020 → 3V3]
        CHG -->|VSYS| BB2[TPS63020 → 5V servo rail]
        GAUGE[MAX17048 fuel gauge]
    end

    subgraph brain [ESP32-S3-WROOM-1-N16R8]
        MCU[ESP32-S3]
    end

    USBC -->|D+/D-| MCU
    BB1 --> MCU
    MIC[ICS-43434 I2S mic] -->|I2S1| MCU
    MCU -->|I2S0| AMP[MAX98357A] --> SPK[Speaker JST-PH]
    MCU -->|I2C| IMU[LSM6DS3TR-C]
    GAUGE -->|I2C| MCU
    MCU -->|I2C| GROVE1[Grove port: Vision AI V2]
    MCU -->|I2C| QWIIC[Qwiic port]
    MCU -->|UART1| GROVE2[Grove port: mmWave / aux]
    MCU -->|PWM x6| SERVOS[Servo headers]
    BB2 --> SERVOS
    MCU -->|level shift| LEDS[SK6805 x2 + LED string JST]
```

## Key part choices

| Function | Part | Why |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N16R8 | The exact flash/PSRAM combo needed for ESP-SR wakeword models; octal PSRAM. atopile first-party package with boot/reset circuitry built in. |
| Charger | TI BQ25185 | 1S linear charger **with power path** — droid runs while charging, and the system doesn't brown out on a dead battery. 3–18 V input tolerates cheap Qi modules. |
| Fuel gauge | MAX17048 | Battery % over I2C so the droid can complain when hungry. Powered from 3V3 (keeps its I2C pull-ups at 3.3 V), senses the cell directly. |
| 3V3 rail | TPS63020 buck-boost | Full battery range (2.7–4.2 V) → stable 3.3 V for MCU/camera/mic even at low battery. ~2 A capable. |
| 5V servo rail | TPS63020 buck-boost | Boosts 1S to a real 5 V so SG90/FS90R servos have torque even at low battery (stock builds run them at battery voltage and get sluggish). |
| Mic | TDK ICS-43434 | 24-bit I2S output, works directly with ESP-SR; in the atopile `microphones` package. |
| Amp | MAX98357A (LCSC C910544) | The classic I2S class-D amp; no MCLK needed, runs on the 5 V rail (~3 W into 4 Ω). Local part (not in registry). |
| IMU | LSM6DS3TR-C | Cheap 6-axis accel+gyro, interrupt-driven wake on motion/pickup/shake. First-party package. |
| Vision | Grove Vision AI V2 (in v1, mounted at the dome eye) | Himax WiseEye2 NPU runs person/cat detection on-module; ESP32 just polls results over I2C (SSCMA protocol, addr 0x62). Plugs into the Grove I2C port; its OV5647 camera is on a CSI ribbon, so the little camera puck sits behind the printed eye aperture while the module body mounts wherever convenient. |
| mmWave | LD2410-class (external) | UART presence sensing through the Grove UART port. Optional. |
| LEDs | SK6805-EC20 ×2 on board + JST-PH 3-pin string connector | WS2812-protocol; data level-shifted to 5 V through a 74LVC1T45. |
| USB | USB-C 16-pin (first-party package) | Charging input + native USB (programming, logs, improv-wifi). Has CC resistors, ESD protection, 500 mA fuse. |
| Battery | 1S LiPo, JST-PH 2-pin (side entry) | Bring-your-own cell; see battery notes below. |

## Power design

Power tree: `USB-C / AUX 5V → (schottky OR) → BQ25185 IN`; `BQ25185 SYS (VSYS)` feeds
both TPS63020 converters; battery hangs on `BQ25185 BAT`.

- **Charge current**: 450–550 mA (ISET). Matches the USB connector's 500 mA fuse and
  is a safe rate for ≥1000 mAh cells. The Qi path is typically 5 W modules — also fine.
- **Battery NTC**: most hobby packs are 2-wire, so TS is planted with a fixed 10 k
  resistor (always "25 °C"). If you ever use a pack with a thermistor, swap it in.
- **3V3 rail** (~0.7 A worst case): ESP32-S3 Wi-Fi bursts ~350 mA + Grove Vision AI V2
  ~160 mA + mic/IMU/gauge crumbs.
- **5V rail** (bursty): two drive servos + dome servo (FS90R stall ≈ 0.7 A each),
  amp peaks ~0.7 A, LED string ~0.15 A, mmWave ~0.1 A. Worst-case theoretical ~3 A
  exceeds the TPS63020's ~2–2.5 A boost capability — mitigated with bulk
  electrolytics (2×100 µF) on the rail and firmware that doesn't slam all servos
  while shouting at full volume. **Upgrade path** if v1 browns out: dedicated
  TPS61088 boost or an external BEC for the servo rail.
- **Battery**: a quality 1S pack ≥1000 mAh (or a 18650 holder in the shell). Worst
  case draw from the cell is ~4 A transient — use a cell rated for it.

## GPIO map (ESP32-S3-WROOM-1, octal PSRAM ⇒ IO35–37 unusable)

| GPIO | Function | | GPIO | Function |
|---|---|---|---|---|
| 0 | BOOT button (pkg) | | 15, 16 | Servo 5–6 |
| 1 | Grove UART TX | | 17 | Amp I2S BCLK |
| 2 | Grove UART RX | | 18 | Amp I2S LRCLK |
| 3 | Fuel gauge /ALERT | | 21 | Amp I2S DIN |
| 4–7 | Servo 1–4 | | 38 | Amp /SD (mute) |
| 8 | I2C SDA | | 39 | LED data (→ 5 V shift) |
| 9 | I2C SCL | | 40 | Mic I2S SD |
| 10, 11 | IMU INT1/INT2 | | 41 | Mic I2S SCK |
| 12, 13 | Charger STAT1/STAT2 | | 42 | Mic I2S WS |
| 14 | User button | | 43, 44 | UART0 debug header |
| 19, 20 | USB D−/D+ | | 45–48 | Spare |

I2C bus (0x36 gauge, 0x6A IMU, 0x62 Vision AI V2, Qwiic + Grove external): one bus,
400 kHz. Combined pull-ups from gauge and IMU modules ≈ 5 kΩ — in spec.

## Connectors

| Connector | Type | Pinout |
|---|---|---|
| Battery | JST-PH 2p side entry | 1=BAT+, 2=GND (verify your pack before plugging in!) |
| Speaker | JST-PH 2p top entry | OUT+ / OUT− (4–8 Ω, ≥2 W recommended) |
| AUX 5V in (Qi) | JST-PH 2p top entry | 1=GND, 2=+5 V |
| LED string | JST-PH 3p | 1=GND, 2=DATA (5 V), 3=+5 V |
| Servos ×6 | 2.54 mm 1×3 | 1=GND, 2=+5 V, 3=SIG (standard servo pigtail) |
| Grove I2C | HY2.0-4P | 1=SCL, 2=SDA, 3=3V3, 4=GND |
| Grove UART | HY2.0-4P | 1=ESP RX, 2=ESP TX, 3=3V3, 4=GND |
| Qwiic | JST-SH 4p | standard Qwiic |
| Debug UART | 2.54 mm 1×3 | 1=GND, 2=TX0, 3=RX0 |

## Dome integration (physical plan)

Measured against the BB-R2 Fusion model (dome ≈ 131 mm hemisphere, z 91–192;
dome-drive servo gear tops out at z ≈ 114; rotation ring at the perimeter):

- **Board location**: horizontal on standoffs above the servo gear, z ≈ 125–145,
  where there's 120+ mm of clear diameter — target outline ~70×60 mm.
- **Wire pass-through**: four leads cross the neck from the body (battery,
  2 drive servos, Qi coil). Dome rotation is servo-limited (~±90°, not
  continuous), so a service loop through the ring center works — no slip ring.
  Keep the board's center region clear (offset placement or cutout); size the
  loop for full sweep +20%, anchor both ends, silicone wire.
- **Camera**: Vision AI V2 camera puck behind the eye aperture (test print done);
  module body near the board, short HY2.0-4P cable to the Grove I2C port.
- **Mic/speaker/LEDs**: mic under a dome grille opening, speaker firing through
  dome vents, on-board SK6805s behind the PSI/logic-display holes; LED string
  connector feeds any body lights down the same service loop.
- **USB-C**: orient so lifting the dome exposes the connector for flashing.

## Firmware notes (later phase)

- ESP-IDF + ESP-SR: WakeNet9 wakeword ("hey artoo…" via custom training or an
  off-the-shelf wakeword), MultiNet for a few voice commands. N16R8 is the
  reference config for this.
- Seeed SSCMA library for the Vision AI V2: poll detections (person/cat classes)
  over I2C; feed a small behavior tree that turns head, chirps, wanders.
- LEDC peripheral for the six 50 Hz servo channels; I2S0 TX for the amp, I2S1 RX
  for the mic (both can run concurrently on the S3).
- Sounds: store droid chirps as 16 kHz WAV/ADPCM in the 16 MB flash.

## Open questions / assumptions

1. **Board outline + mounting**: dome placement is decided (see Dome integration);
   exact outline and standoff positions still need measuring against the dome
   inner wall at the chosen height. M3 mounting holes for now.
2. **Servo count**: BB-R2 uses 2 drive + 1 dome; 6 headers gives room for arms/
   periscope gimmicks on other droids (BD-1, Chopper are servo-hungrier).
3. **Layer count**: start layout as 4-layer (cheap at JLC, much easier RF/switcher
   grounding); drop to 2 only if cost really matters.
4. **Wakeword on-device** is the plan; if it's too tight alongside everything else,
   fall back to streaming audio to Home Assistant / a server for wake + STT.
5. Same JST-PH 2-pin is used for speaker and AUX-in — label silkscreen loudly, or
   change one housing type in a spin if it bites.

## Build system notes (July 2026)

The atopile package registry + components API hosts (`*.atopileapi.com`) currently
don't resolve in DNS (upstream migration/outage). This project works around it:

- Dependencies are vendored from a clone of `github.com/atopile/packages` at
  `D:\pcbs\atopile-packages` and installed with `file://` specs (see `ato.yaml`).
- Local parts (amp, connectors) were created by fetching EasyEDA CAD data directly
  (see `tools/`) instead of `ato create part`.
- Generic passives (R/C/L) are picked by a **local components-API stand-in**
  (`tools/parts_server.py`) that serves a curated catalog of real JLC-stocked
  jellybean parts harvested from the vendored packages. `ato.yaml` points
  `services.components.url` at it. Start it before building: see README.
- When the upstream registry returns, delete the `services:` override and swap
  `file://` deps for registry deps if desired.
