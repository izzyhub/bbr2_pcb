# Routing and placement checklist

The board is `zener/layout/BBR2/BBR2.kicad_pcb`. New parts start just above the outline.

### New parts
- [ ] Q2 (USB OR-FET) + R21: place where D2 was; drain to F1/USB side, source to U7 IN
- [ ] Q1 (aux OR-FET) + R36: place where D1 was; drain to F3, source to U7 IN
- [ ] Route the two cross-coupled gates (Q2 gate to F3 side, Q1 gate to USB side), 0.2 mm is fine
- [ ] Q3 + Q4 (reverse protection): between U6 pin 1 and F4, drains to U6, sources to F4, gates to ground
- [ ] Keep the battery path through Q3/Q4 at 1.5 mm, split evenly between the two FETs
- [ ] R37: next to TP5, between the EN net and the TP5 pad
- [x] Remove the tracks that would bypass Q3/Q4 and R37 (done in the Zener port)
- [ ] Clean up the dangling track ends left by D1/D2

### Mic
- [x] U5 has the 0.6 mm hole footprint
- [ ] Fix the U5 footprint: its ground pad copper is 0.20 mm from the hole, and the rule is 0.25 mm
- [ ] Flip U5 to the back of the board so the hole faces the dome grille
- [ ] Re-route WS/SCK/SD/3V3 to it and move C34 alongside (same side, within 2 mm)
- [ ] No solder paste or via in the sound hole

### Charger input
- [ ] Widen VBUS → F1 → Q2 → U7 IN to 0.5 mm (currently 0.2 mm, ~58 mm, 5 vias)
- [ ] Widen aux CN5 → F3 → Q1 → U7 IN to 0.5 mm throughout

### Decoupling and thermal
- [ ] C2 (100 nF) within 1–2 mm of U1 pins 7/8; C1 (10 µF) within ~3 mm
- [ ] C14 next to U7 pin 2 (re-measure; it moved when it became an 0805)
- [ ] Confirm C23 and C30 pad 2 have a solid path to ground (DRC reports them connected)
- [ ] Add 2–4 ground vias under U7's pad; add 2–3 more under U8 and U9

### Spacing and widths
- [ ] Move TP1/TP2 to at least 2.54 mm apart (currently 1.91 mm)
- [ ] Speaker OUTP/OUTN to 0.5 mm
- [ ] 3V3 expansion feed (F2 to CN2/CN3/CN6) to 0.4–0.5 mm
- [ ] Tie U3 pins 2 and 3 (SDx/SCx) to ground

### Mechanical
- [ ] Re-centre the cutout (see below)
- [ ] Check H2 position against the printed standoffs (see below)

### Finish
- [ ] Fix silk overlaps: R17/U10, R24/R29, U4/C10/C11, R10/C21/C22, R35 ref on H11
- [ ] Refill zones, run DRC, run `python zener/tools/build.py --check-only`
