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
        USBC[USB-C 5V] -->|P-FET OR| CHG[BQ25185 charger + power path]
        QI[AUX 5V in / Qi receiver] -->|P-FET OR| CHG
        BATT[Protected 1S pack] ---|U6, reverse-polarity FETs and F4| CHG
        BATT -->|Separate fuse and UVLO| BOOST[Switched 5 V boost in body]
        BOOST --> LIMIT[Current limiter with fault shutdown]
        LIMIT -->|TP3 and TP4| MOTION[Servo and LED rail]
        SW[SW4 on] -->|TP5 enable| BOOST
        SW -->|Inhibit charge| CHG
        NTC[Cell NTC] ---|TP1 and TP2| CHG
        CHG -->|VSYS| BB1[TPS63020 → 3V3]
        CHG -->|VSYS| BB2[TPS63020 → 5V audio]
        BATT -->|U6 and F4 to VDD| GAUGE[MAX17048 fuel gauge]
        BB1 -->|I2C and alert pull-ups| GAUGE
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
    BB2 --> AMP
    MOTION --> SERVOS
    MOTION --> LEDS
    MCU -->|level shift| LEDS[SK6805 x2 + LED string JST]
```

## Key part choices

| Function | Part | Why |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N16R8 | The exact flash/PSRAM combo needed for ESP-SR wakeword models; octal PSRAM. atopile first-party package with boot/reset circuitry built in. |
| Charger | TI BQ25185 | 1S linear charger with power path. Charge with SW4 off. Use a regulated 5 V USB or Qi input. |
| Fuel gauge | MAX17048 | VDD senses the fused cell continuously. The I²C and alert pull-ups use switched 3.3 V. |
| 3V3 rail | TPS63020 buck-boost | Full battery range (2.7–4.2 V) → stable 3.3 V for MCU/camera/mic even at low battery. ~2 A capable. |
| 5V servo rail | External protected boost | Feed TP3 and TP4 from a body-mounted converter. U9 powers audio only. |
| Mic | TDK ICS-43434 | 24-bit I2S output, works directly with ESP-SR. Local copy of the atopile `microphones` part with a 0.6 mm sound hole (TDK minimum is 0.5 mm). Bottom-port: it goes on the back of the board so the hole faces the dome grille. |
| Amp | MAX98357A (LCSC C910544) | The classic I2S class-D amp; no MCLK needed, runs on the 5 V rail (~3 W into 4 Ω). Local part (not in registry). BCLK/LRCLK/DIN have 33 Ω source terminations at the ESP32 end — the lines are ~80 mm long. |
| IMU | LSM6DS3TR-C | Cheap 6-axis accel+gyro, interrupt-driven wake on motion/pickup/shake. First-party package. |
| Vision | Grove Vision AI V2 (in v1, mounted at the dome eye) | Himax WiseEye2 NPU runs person/cat detection on-module; ESP32 just polls results over I2C (SSCMA protocol, addr 0x62). Plugs into the Grove I2C port; its OV5647 camera is on a CSI ribbon, so the little camera puck sits behind the printed eye aperture while the module body mounts wherever convenient. |
| mmWave | LD2410-class (external) | UART presence sensing through the Grove UART port. Optional. |
| LEDs | SK6805-EC20 ×2 on board + JST-PH 3-pin string connector | WS2812-protocol; data level-shifted to 5 V through a 74LVC1T45. |
| USB | USB-C 16-pin (first-party package) | Charging input + native USB (programming, logs, improv-wifi). Has CC resistors, ESD protection, 500 mA fuse. |
| Battery | 1S LiPo, JST-PH 2-pin (side entry) | Bring-your-own cell; see battery notes below. |

## Power design

### Operating modes

![Front-side wiring map for the remote NTC, 5 V servo input and enable wire](power-harness.svg)

**SW4 off** grounds EN and U7 /CE. USB-C or Qi can charge the cell.
Both onboard regulators and the external servo boost must be off. The
ESP32 cannot report live charging status while its 3.3 V rail is off.

**SW4 on** drives EN, TP5 and U7 /CE from VSYS. U7 still supplies SYS
but charging is inhibited. This keeps the direct pack load out of charge
termination. R7 and R26 pull the common node low between switch positions.
R19 and R20 are 10 kΩ status pull-ups per the [BQ25185 pin table](https://www.ti.com/lit/ds/symlink/bq25185.pdf).
USB CC1 and CC2 each have an independent 5.1 kΩ pull-down.

### Fuel gauge and charger bypass

The [MAX17048 pin table and VCELL register](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX17048-MAX17049.pdf)
specify U10 pin 3 (VDD) as the voltage input. Both pins 2 and 3 connect
to the cell after F4. C32 provides 100 nF at VDD and C31 adds 1 µF.
R15–R17 keep ALRT, SCL and SDA in the ESP32 logic domain. The gauge
remains powered with SW4 off. The ESP32 cannot read it in that state.
Use a battery simulator with USB and Qi disconnected. With SW4 on, compare
VCELL against a meter at U10 VDD at two different simulated cell voltages.
Check the 3.3 V rail stays off with SW4 off.

C14 (BAT), C15 (IN) and C16 (SYS) use 10 µF 25 V 0805 capacitors.
Confirm effective capacitance above 1 µF under bias, temperature and
tolerance per the [BQ25185 capacitor guidance](https://www.ti.com/lit/ds/symlink/bq25185.pdf).
Check SYS transients and charger temperature during bench qualification.

### Temperature and charging

R6 = 604 Ω programs about 497 mA nominal. R8 = 18 kΩ selects a 500 mA
input limit and 4.20 V battery regulation. Use a compatible protected 1S
pack. Confirm its specified charging current and temperature limits.

R21 has been removed. Fit an **external** [SEMITEC 103AT-2](https://www.semitec-global.com/products/thermistor_at/)
or equivalent 10 kΩ at 25 °C, B25/85 = 3435 K sensor across TP1 and TP2.
Use an insulated sensor in thermal contact with the cell, strain-relieved
at both ends, away from the coil and converter. Do not solder to the cell,
pierce its wrap or put the sensor under clamping pressure. An integrated
pack NTC is preferable if the curve and return connection match. Never
parallel the two sensors or add a fixed shunt. The PCB BOM excludes
off-board items. See [harness BOM](harness.csv).

U7 suspends charging outside its TS voltage window. At 38 µA the typical
0.115 V and 1.0075 V thresholds correspond to about 3.03 kΩ and 26.5 kΩ.
The simple beta model gives approximately 60 °C and 2 °C. **This does
not enforce a 45 °C maximum.** If the pack requires a narrower range,
use independent charge-temperature protection matching its limits or
revise the charger before charging. Check actual limits over component
tolerances with the sensor manufacturer's resistance table. TS also
serves as manual reset. Keep its pair away from PWM and switch nodes.

### Power budget and body harness

At a loaded 3.3 V and an assumed 90% conversion efficiency, excluding
harness losses, the design estimates are as follows.

| Branch | Simultaneous load assumption | Battery current |
|---|---|---:|
| U6 logic and audio | 0.70 A at 3.3 V plus 0.70 A at 5 V | 1.96 A |
| Body boost | 3 × 0.70 A stalled plus 0.15 A lights at 5 V | 3.79 A |
| Pack | Both branches | 5.74 A |

At 3.0 V and 85% efficiency the same estimates become 2.28 A and
4.41 A. Treat both as stress cases. Aim for a protected pack rated at
least 8 A continuous including its protection board, leads and connector.
Measure the actual stall current before connecting more than three servos.
Use a high-current pack connector and split the harness in the body.
Protect each positive lead near the split. Run the logic pair to U6 and
the second pair directly to the body boost. Use a dedicated 5 V return
from TP4 to that boost. Account for shared ground paths when measuring
return currents. Never feed raw battery voltage or a second 5 V source
into the servo headers. Keep the board-side and external 5 V outputs separate.

The [JST PH](https://www.jst-mfg.com/product/pdf/eng/ePH.pdf) logic
connector is rated 2 A with AWG 24. U7 BAT to SYS is rated 3.125 A DC.
Use a protected logic branch and limit audio at low voltage. For example,
at 3.0 V and 85% efficiency a 1.5 A input budget with 0.7 A on 3.3 V
leaves about 0.30 A on the audio rail. If more is required, upgrade U6,
its harness and protection or offload audio. Do not rely on F4 alone.

A [Pololu U3V70F5](https://www.pololu.com/product/2891) is a candidate
for bench testing. Verify 2.25 A output at minimum loaded pack voltage
and enclosure temperature. Require true shutdown, cell-appropriate
undervoltage lockout and a separate current-limited 5 V output with fault
shutdown upstream of TP3. The raw boost input is unsuitable for the PH
connector. TP5 is a VSYS-level enable signal only. Require fail-low
behavior with the cable disconnected. The Pololu has a 100 kΩ enable
pull-up. Add a 4.7 kΩ pull-down at its enable input. With the 1 kΩ in
series with TP5 that divides the high level to 0.82 × VSYS. Verify low and
high levels, no backfeed and shutdown leakage before attaching the pack.
A [TPS2595 series eFuse](https://www.ti.com/product/TPS2595) with latch-off
is a candidate for the external protection stage. Start with a nominal
2.7 A output limit for bench evaluation and check tolerance, motor startup,
wire ratings and overload response. These are external requirements.
The board contains neither the body boost nor its protection circuitry.

### Input OR-ing and reverse-battery protection

USB and the aux input are OR-ed by two cross-coupled AO3401A P-FETs
(`orfet_usb`, `orfet_aux`) instead of schottky diodes. Each FET's gate sits
on the other input, held low by 10 kΩ when that input is absent. With one
source present its FET is on at about 45 mΩ and the other blocks back-feed.
With both present both FETs are off and their body diodes share the load at
about 0.7 V drop, so charging is slower in that case. U7 needs roughly
4.55 V at IN to charge at full rate near 4.2 V and disables termination
below that, which is why the diode drop had to go. The AO3401A gate limit is
±12 V: keep the aux input at or below 12 V even though U7 itself takes 18 V.

Two more AO3401A in parallel (`reverse_fets`) sit in the positive battery
lead between U6 and F4, drain toward the connector and gate on ground. A
reversed pack leaves them off. They add at most about 45 mΩ at 3.0 V.
Still check pack polarity before plugging in.

### Fusing

F1 uses an 0805 package. F2 through F4 use the
[BHFUSE 1812 series](https://datasheet.lcsc.com/datasheet/pdf/5d64a96d2854b34a986411c86a560ca3.pdf?productCode=C883139).
R1 max is the maximum resistance under the specified recovery conditions.

| Fuse | Part (LCSC) | Hold / trip | R1 max | Circuit |
|---|---|---|---|---|
| `fuse_batt` | BSMD1812-400-16V (C47263807) | 4 A / 8 A | 25 mΩ | The cell — the only source that can deliver tens of amps into a fault. Charger BAT and gauge VDD and CELL are both downstream, so nothing bypasses it. |
| `fuse_aux` | BSMD1812-110-16V (C883148) | 1.1 A / 2.2 A | 250 mΩ | Aux 5 V / Qi input wiring and `orfet_aux`. |
| `fuse_3v3_ext` | BSMD1812-050-15V (C883139) | 500 mA / 1 A | 1.4 Ω | Grove I2C, Grove UART and Qwiic. |

The USB leg keeps the 500 mA PTC that ships inside the `usb-connectors` package.

Rail split, and why it is not one fuse per rail:

- `power_5v` (unfused) feeds **only the audio amp**, so no fuse resistance lands in
  series with the amp's supply — it already sits at the far end of the 5 V trunk.
- `power_5v_servo` enters at TP3 after external protection. C12 and C13
  provide 200 µF locally. The former F5 connection to U9 is removed.
- `power_3v3` (unfused) feeds MCU, mic, IMU and the gauge's digital pull-ups.
- `power_3v3_ext` (500 mA PTC) feeds the three expansion connectors.

### Fuse coordination review

- F1 sits at its 500 mA hold rating at nominal full input. Check hot hold
  current and voltage drop through F1 and `orfet_usb` at minimum USB voltage.
- F3 is upstream of `orfet_aux`. Verify Qi receiver fault limiting. A 1.1 A hold PTC may never trip on a current-limited receiver.
- F2 serves about 260 mA of external loads. Its 150 mΩ is the minimum.
  At 1.4 Ω the drop is 364 mV, leaving 2.94 V before wiring losses. Test inrush and a branch fault
  with a current-limited fixture while monitoring the ESP32 rail.
- F4 cannot protect the PH harness from sustained overload at 2–4 A.
  Select pack-side protection for the actual wire, connector and cell.
- F5 was a 4 A hold / 8 A trip PTC. It could remain below trip during
  converter current limiting. The body harness now requires active protection.

### Bring-up before connecting a real pack

1. Check polarity, continuity and isolation between TP3 and U9 output.
   Inspect the completed harness for pinched wires through the entire dome sweep.
2. With a battery simulator and current-limited input, verify SW4 off permits
   charging with a 10 kΩ simulator on TP1–TP2. Substitute 33 kΩ, 2.55 kΩ
   and open circuit separately. Verify actual charge current stops and
   recovers at room-temperature resistance. Check the pack-specific limits.
3. Verify SW4 on inhibits charging and enables both local rails. Test TP5
   disconnected, connected and off. Verify no servo voltage when off.
4. With current-limited supplies and electronic loads, test startup, sag,
   stall pulses, overcurrent shutdown and recovery. Check logic and servo
   return currents, connector heating, 3.3 V integrity and audio noise.
   Verify USB and Qi individually at full charge current in the enclosure.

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
| Remote cell sensor | TP1 / TP2, 0.7 mm holes | TS/MR and ground, nonpolar NTC |
| Servo and LED input | TP3 / TP4, 1.5 mm holes | +5 V regulated and return |
| Body boost enable | TP5, 0.7 mm hole | SW4 switched VSYS through 1 kΩ, signal only |
| Speaker | JST-PH 2p top entry | OUT+ / OUT− (4–8 Ω, ≥2 W recommended) |
| AUX 5V in (Qi) | JST-PH 2p top entry | 1=GND, 2=+5 V |
| LED string | JST-PH 3p | 1=GND, 2=DATA (5 V), 3=+5 V |
| Servos ×6 | 2.54 mm 1×3 | 1=GND, 2=+5 V, 3=SIG (standard servo pigtail); SIG has a 220 Ω series resistor so a reversed plug cannot short a GPIO |
| Grove I2C | HY2.0-4P | 1=SCL, 2=SDA, 3=3V3, 4=GND |
| Grove UART | HY2.0-4P | 1=ESP RX, 2=ESP TX, 3=3V3, 4=GND |
| Qwiic | JST-SH 4p | standard Qwiic |
| Debug UART | 2.54 mm 1×3 | 1=GND, 2=TX0, 3=RX0 |
| Power switch | MSK12C02 slide | pin 2 = pole (EN), pin 3 = VSYS (ON), pin 1 = GND (OFF) — verify ON direction with a meter before labelling the silk |

## Dome integration (physical plan)

Measured against the BB-R2 Fusion model (dome ≈ 131 mm hemisphere, z 91–192;
dome-drive servo gear tops out at z ≈ 114; rotation ring at the perimeter):

- **Board location**: horizontal on standoffs above the servo gear, z ≈ 125–145,
  where the estimate is 120+ mm of clear diameter. The routed board is a
  92 mm diameter circle centered at (229.5, 110.5) mm. Relative to the
  center, M3 holes H2, H3 and H4 are at (−35, 20), (0, −40) and
  (34.64, 20) mm in KiCad coordinates with positive Y down. Use the
  actual coordinates for standoffs. Check antenna and connector overhangs.
- **Battery and boost fit**. The Fusion BB-R2 battery placeholder measures
  about 51 × 14.3 × 56 mm in XYZ. Temporary centered test solids measuring
  50 × 7.3 × 60 mm and 52 × 9.3 × 62 mm had zero intersection volume with
  other modeled bodies. A 46 × 12 × 21 mm boost envelope centered at
  (2, −83, 53) mm also cleared the model. Verify mounts, insulation, leads,
  swelling clearance, thermal separation and dynamic motion separately.
- **Alternative 18650 location**. With the original battery replaced, an
  80 × 24 × 24 mm holder envelope centered at (2, −54, 48) mm cleared
  the modeled solids and the proposed boost envelope. A protected
  [KeepPower P1835J](https://www.keeppower.com.cn/products_detail.php?id=677)
  fits inside this envelope dimensionally. Check holder length, retention,
  polarity protection, contact ratings and temperature sensing. The cell
  requires 0–45 °C charging. Do not use the unmodified TS window alone.
- **Neck wiring** includes the U6 battery pair, NTC pair, servo 5 V pair,
  TP5 enable, drive servos and Qi input. Anchor a flexible service loop
  clear of the gear and ring over the full ±90° rotation plus margin.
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

1. Check the 92 mm assembly against the dome at the chosen height, including
   standoff clearance, mating connectors, harness bends and moving parts.
2. **Servo count**: BB-R2 uses 2 drive + 1 dome; 6 headers gives room for arms/
   periscope gimmicks on other droids (BD-1, Chopper are servo-hungrier).
3. The layout uses two copper layers. Validate radio range, regulator ripple
   and USB operation with the actual stackup and enclosure.
4. **Wakeword on-device** is the plan; if it's too tight alongside everything else,
   fall back to streaming audio to Home Assistant / a server for wake + STT.
5. Same JST-PH 2-pin is used for speaker and AUX-in — label silkscreen loudly, or
   change one housing type in a spin if it bites.

## Build system notes (July 2026)

The atopile package registry + components API hosts (`*.atopileapi.com`) currently
don't resolve in DNS (upstream migration/outage). This project works around it:

- Dependencies are vendored from a clone of `github.com/atopile/packages` at
  `../atopile-packages` using file dependencies (see `ato.yaml`).
- Local parts (amp, connectors) were created by fetching EasyEDA CAD data directly
  (see `tools/`) instead of `ato create part`.
- Generic passives (R/C/L) are picked by a **local components-API stand-in**
  (`tools/parts_server.py`) that serves a curated catalog of real JLC-stocked
  jellybean parts harvested from the vendored packages. `ato.yaml` points
  `services.components.url` at it. The build wrapper starts the service (see README).
- When the upstream registry returns, delete the `services:` override and swap
  `file://` deps for registry deps if desired.
