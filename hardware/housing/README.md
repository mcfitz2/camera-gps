# Housing

A two-part FDM housing that holds the main board and a 602040 LiPo cell, with the hotshoe foot screwed to its underside. All wiring stays inside. Outside size is about 54.6 × 23.9 mm, and it stands 21.2 mm above the foot's top face (about 19.7 mm above the shoe rails).

`build_housing.py` builds everything in a new Fusion document in direct-modeling mode. `check_housing.py` reports overlaps between the housing parts and what they hold. Both run through the Fusion API.

## Files

| File | What it is |
|---|---|
| `build_housing.py` | Builds the base, lid, light pipe, cell, switch, inserts and screws around the imported boards. Each insert is a full model: lead-in taper, two knurled bands twisted opposite ways, a locking groove and a modelled M2x0.4 thread, in the Brass material. The screws are modelled the same way: ISO 10642-form countersunk hex socket heads (4.0 mm, 90°, 1.3 mm key), modelled M2x0.4 threads, alloy steel with a black oxide finish. The 602040 cell has its aluminium pouch, folded side seals, top seal and taped protection board, with a bulk density that makes it weigh 7.5 g (a typical figure, not measured). Its red B+ and black B- leads (1.0 mm silicone) and the foot's yellow S and black G wires (0.8 mm, 30 AWG silicone) run to their pads with solder joints. The Mill-Max 0926-1-15-20-75-14-11-0 spring pin (gold-plated brass shell and plunger, beryllium copper spring) and the SHOU HAN MSK12C02 slide switch (black LCP base, nickel-plated phosphor bronze cover with four tabs, silver-plated terminals, white nylon actuator) follow their data sheets for every outside size; the pin's bore, piston and spring are not on its data sheet and are drawn to suit |
| Section analyses | The build adds ten named sections under Analysis: three lengthwise (Y 0, Y -4.6, Y 9.0), five across (X 2.2, 5.0, 11.5, 27.3, 50.0) and two plan cuts (Z 9.7, 15.2). Only the centreline one starts on; switch others with their light bulbs |
| `check_housing.py` | Prints overlap volumes. Expect only the inserts, which press into undersized holes |
| `housing-base.stl`, `housing-lid.stl` | Printable halves |
| `light-pipe.stl` | Clear light pipe for a later multi-material print. Print without it for now: its channel in the rear wall stays open |
| `housing-assembly.step` | The whole assembly, for checking in other CAD tools |

The script reads three STEP files that are not committed. To regenerate them:

```bash
kicad-cli pcb export step --subst-models -f --no-dnp -o hardware/housing/main-board.step hardware/main-board/main-board.kicad_pcb
```

```bash
kicad-cli pcb export step --subst-models -f -o hardware/housing/hotshoe-foot.step hardware/hotshoe-foot/hotshoe-foot.kicad_pcb
```

`seeed-xiao-esp32c6.step` comes from Seeed's KiCad project, `XIAO_ESP32_C6_v1.0_SCH&PCB_260114.zip`, linked from the XIAO ESP32-C6 wiki page. Export it with `KICAD7_3DMODEL_DIR` set to KiCad's `3dmodels` folder, so the USB-C receptacle model is found.

## Layout

Coordinates are in mm. X points forward, Y to the photographer's left and Z up. The origin is the foot's rear edge, centreline, top face.

| Feature | Where | Why |
|---|---|---|
| Neck | 11.8 mm wide, Z 0 to 3.5 | Fits between the shoe rails (12.5 mm minimum gap). The body starts 2.0 mm above the 1.5 mm rail top, per ISO 518 |
| Foot screws | Four steel M2 × 8 countersunk, from below into brass inserts at Z 3.6 to 6.6 | The inserts can't sit inside the 11.8 mm neck at ±4.5 mm, so they sit above it. The cell rests on them |
| Cell | Solid floor at Z 6.6. Pocket X 5.4 to 45.9 | 0.2 mm end play, 0.65 mm side play. Tape it to the floor |
| Board | Bottom at Z 13.0. Rests on two rear ribs and the nose block. The lid's edge ribs press it down | No screws through the board. The ribs skip every part on the board |
| Split | Z 14.6, the board's top face | |
| Wires | 1.7 mm gap behind the board, over a 3.4 × 5.8 mm passage through the floor to the foot's S and G pads | Foot and cell wires come up behind the board and land on the S, G, B- and B+ pads. The modelled routes clear the housing, boards, cell, inserts and screws |
| USB-C | Opening follows the receptacle's rounded outline (+0.12 mm). Its face sits flush with the left wall | A moulded plug's overmould rests on the outside of the wall, so no recess is needed. The lid's notch is open below the receptacle so the lid can drop on; a tab on the base fills it up to the receptacle, so the XIAO's edge doesn't show |
| Slide switch | Slot over its full travel, inside a 0.9 mm deep thumb dish | The actuator ends 0.45 mm proud of the dish floor |
| Light pipe | Rises from the LED, turns 45° and leaves through the rear wall at Z 16.6 to 18.6 | Points the status LED at the photographer |
| Closure | Hook on the lid's rear edge, plus one steel M2 × 12 countersunk screw up through the nose into a brass insert in the lid | Hook the rear in, lower the nose, then fit the screw |

## Printing

ASA or ABS. Print both halves split face down: the mating faces stay flat and the outsides stay clean. Each half needs support inside, under its floor or roof. Insert holes are Ø3.0 mm for generic M2 × 3 × 3.2 mm knurled inserts. Press the foot inserts in from inside the base before fitting the cell.

## Not yet verified

- Slide switch actuator: the data sheet gives 1.3 mm wide, 1.0 mm high, 1.45 mm proud and 1.6 mm travel. Check the feel through the thumb dish on a real print.
- The lid's hook clearances, and how the lid rotates on the hook during assembly.
- Whether the light pipe is bright enough with an empty channel.
