# Hotshoe foot plate

A 1.6 mm PCB that slides into an ISO 518 camera hotshoe. A spring pin drops through the centre hole onto the camera's X-sync contact. The exposed gold strips on the top face touch the underside of the shoe rails, which are camera ground.

The design plan and the research behind it are in the "Hotshoe PCB foot plan" artifact and in `reports/` at the repo root.

## Layout

| Feature | Value | Why |
|---|---|---|
| Plate | 18.2 × 20.0 mm, 1.6 mm FR-4 | ISO 518 slot is 18.6 +0.2/0 wide and 2.0 +0.15/0 high; 18.2 leaves room for routing tolerance |
| Corners | 1.5 mm radius at the front, 1.0 mm at the rear | Lead-in for sliding into the shoe |
| Pin hole | Ø1.70 mm, unplated, centred, 8.5 mm behind the front edge | ISO puts the contact 8.3–8.7 mm behind the stop; a plated hole would put copper on the bottom face |
| Signal ring | Top-only annular pad around the pin hole, Ø2.1–3.4 mm | A flange-mounted pin (Mill-Max 0926-1) solders to it; pins held higher by the housing get a short jumper to it |
| Pin keep-out | No ground copper within 2.5 mm of the pin hole | Keeps ground away from the signal ring |
| Ground strips | Top face, x 0.5–2.5 mm from each edge, y 1.2–16.0 mm | Under the rails, which overhang at least 2.85 mm |
| Screw holes | Four Ø2.2 mm, unplated, at x 4.6 and 13.6, y 4.0 and 15.0. Countersink 90° to Ø4.0 mm on the **bottom** face | M2 flat-head screws from below into heat-set inserts in the housing; one near each corner of the neck spreads the clamp load evenly. Use nylon screws so no metal sits on the bottom face near the dedicated flash contacts. Heads must end flush or slightly below the bottom face |
| Connector | Two top pads at 2.54 mm pitch, centred at y 17.6: S at x 7.83, G at x 10.37 | Takes an SMD 1×2 pin header for jumper wires, or two soldered wires. A 0.4 mm top trace links S to the ring |
| Bottom face | Solid solder mask, no copper | Copper there could bridge the dedicated flash contacts on Canon, Minolta, Nikon and Pentax shoes. This is also why there are no through-hole parts: their leads and plated barrels reach the bottom, and there is only about 0.4 mm of space under the plate in the shoe |

Coordinates are from the front-left corner, x across, y towards the rear.

## Changing it

Edit the constants at the top of `gen_foot.py`, then regenerate, refill the zone and check:

```bash
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 gen_foot.py
```

```bash
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb drc --refill-zones --save-board --exit-code-violations hotshoe-foot.kicad_pcb
```

The script writes the footprint (`hotshoe.pretty/ISO518_Foot_18.2x20.kicad_mod`) and the board. It does not fill the ground zone, because pcbnew's zone filler crashes outside the KiCad GUI; the `--refill-zones` step does that.

## Fab output

```bash
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export gerbers -l F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,Edge.Cuts -o fab/ hotshoe-foot.kicad_pcb
```

```bash
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export drill -o fab/ --excellon-separate-th hotshoe-foot.kicad_pcb
```

Zip `fab/*.g*` and `fab/*.drl` and upload to JLCPCB with:

- 2 layers, 1.6 mm thickness, FR-4
- Surface finish: ENIG (the ground strips rub against the rails)
- No assembly, no stencil
- Any solder mask colour

Countersinks: do them by hand with a 90° countersink bit, from the bottom face, until an M2 flat head sits flush (about Ø4.0 mm). JLCPCB offers countersinking as an optional extra; to use it, ask for "NPTH countersink, 90°, Ø4.0 mm on bottom, 4 holes" and check the price at order time.
