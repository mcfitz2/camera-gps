# Main board

A 21.0 × 43.8 mm, 2-layer carrier for a surface-mounted Seeed XIAO ESP32-C6. The XIAO spans the board's width with its USB-C end on the left edge, so the connector overhangs the board. Above the XIAO are the USB detect divider and the LED resistors. Below the XIAO are the shutter front end, the battery divider, the power switch, the wire pads for the foot cable and the battery, and the RGB status LED in the rear-left corner.

USB-C and LiPo charging come from the XIAO itself. The battery stays wired to the XIAO all the time, so it charges whenever USB is plugged in. The slide switch is a firmware input: off means deep sleep with no BLE advertising, not a power cut.

## Circuit

| Net | XIAO pin | Parts |
|---|---|---|
| Power switch | D0 / GPIO0 | SW1 (MSK12C02, side-actuated SPDT) common through R5 1 kΩ; its throws go to 3V3 and GND, so the pin is always driven and no pull resistor draws current. GPIO0 is a low-power pad, so it can wake the chip from deep sleep |
| USB detect | D1 / GPIO1 | R7 100 kΩ from the XIAO's 5V pin, R8 150 kΩ to GND: about 3.0 V at the pin with USB plugged in, 0 V on battery. GPIO1 is a low-power pad, so plugging in USB can wake the chip |
| Battery sense | A2 / GPIO2 | R3/R4 1 MΩ divider from VBAT (half VBAT at the pin, about 2 µA) and C1 100 nF to GND |
| Shutter | D4 / GPIO22 | Wire pad S → R1 10 kΩ pull-up to 3V3, D1 ESD5Z5V0 to GND, R2 10 kΩ 1206 in series to the pin. Turn the internal pull-up off |
| Status LED | D8 / GPIO19, D9 / GPIO20, D10 / GPIO18 | LED1, a 6-pin 5050 RGB LED, common-anode from 3V3, in the rear-left corner 0.4 mm from the rear edge. Cathode pads 4, 5 and 6 go through R6, R9 and R10 to D10, D9 and D8; low turns a colour on. The cathode lines run down the bottom layer from the resistors in the top strip. It draws nothing with the pins high or floating, so deep sleep needs no power switch |
| Battery | VBAT pad (bottom of the XIAO) | B+ and B- wire pads. A plated hole under each XIAO battery pad lets you solder it from the back with an iron |

## Layout

| Feature | Value | Why |
|---|---|---|
| Width | 21.0 mm | The XIAO's length; the module spans the board |
| Top strip | 9.5 mm above the XIAO's pins | Holds the USB divider and the LED resistors next to the top-row pins they use, plus H3 |
| XIAO bottom pads | JTAG, EN, BOOT and the second 3V3 pad are left off, and no top copper runs under them | The module rests on solder mask there |
| Antenna strip | No copper on either layer for x > 17.5 mm, from the top edge to the XIAO's bottom row | The XIAO's ceramic antenna is at the end away from USB-C. This position comes from Seeed's photos and has not been measured |
| Switch | Left edge, under the USB-C end; the actuator sticks out about 1 mm | The housing gets both openings on one face |
| Wire pads | S, G, B-, B+ along the rear edge, right of the LED; 1.6 × 2.6 mm at 2.1 mm pitch | No strain-relief holes: the housing or hot glue holds the wires. G and B- are both ground |
| Status LED | Rear-left corner, top-firing | The housing turns its light toward the photographer with a 45° light pipe in the rear wall, or shows it through a thin spot in the lid |
| Battery | 802040 cell under the board, centred across it and running from 1 mm below the top edge to y 31.5, 2.8 mm short of the rear edge so the wires can pass behind it | At 20 mm wide it stays inside the board's 21 mm, so the housing can be as narrow as the board; the stack is about 13 mm tall |
| Housing mount | The board slides into grooves along its edges; the cell is taped underneath | The cell sits under every hole, so screws can't go through to posts below. Groove limits: the XIAO runs flush to both long edges from y 0.5 to 19.4, so there's no room for a top lip there; the USB-C (about y 5.5 to 14.5) and the switch (y 21.5 to 30.5) stick out past the left edge, so the left groove needs gaps there; the cell leaves only 0.5 mm of board overhang on each long side for a lower lip |
| Mounting holes | Three Ø2.2 mm (M2): H1 (2.0, 32.7) in the rear-left corner, H2 (19.2, 25.6), H3 (2.6, -6.6) in the front-left corner | Kept for a later housing or a jig; the grooved housing doesn't use them. Steel screws are fine. H1's courtyard touches the switch's, and an M2 head there must stay under about Ø3.8 mm to clear the LED's vias. H2 is the closest to the antenna, about 5.6 mm below the module's end; keep its screw head no taller than the module |

Coordinates are x from the left edge and y down from the XIAO's top-row pads; the top strip has negative y.

## Bill of materials

| Ref | Part | Package | LCSC |
|---|---|---|---|
| U1 | Seeed XIAO ESP32-C6 | module | |
| SW1 | SHOU HAN MSK12C02 | SMD side slide | C431540 |
| R1 | 10 kΩ | 0805 | |
| R2 | 10 kΩ | 1206 | |
| R3, R4 | 1 MΩ | 0805 | |
| R5 | 1 kΩ | 0805 | |
| R6 | 470 Ω, for red: put it on whichever cathode is red, and 100 Ω on the other two | 0805 | |
| R9, R10 | 100 Ω | 0805 | |
| R7 | 100 kΩ | 0805 | |
| R8 | 150 kΩ | 0805 | |
| LED1 | RGB LED, 6-pin 5050, separate anode and cathode per colour | 5050-6 | |
| C1 | 100 nF | 0805 | |
| D1 | ESD5Z5V0 | SOD-523 | C85708 |
| H1-H3 | M2 steel screw | | |
| Battery | 1-cell LiPo, about 500 mAh, 802040 (8 × 20 × 40 mm), with protection PCB and its leads on a 20 mm end | | |

## Changing it

`gen_main.py` builds the board from `seeed.pretty/XIAO-ESP32-C6-SMD.kicad_mod`, which is Seeed's footprint from their [OPL KiCad library](https://github.com/Seeed-Studio/OPL_Kicad_Library), plus KiCad's stock footprints. Edit the script, then regenerate, refill the zones and check:

```bash
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 gen_main.py
```

```bash
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb drc --refill-zones --save-board --severity-error --exit-code-violations main-board.kicad_pcb
```

The remaining DRC warnings are silkscreen only: Seeed's outline runs to the board edges and over the castellated pads.

## Fab output

```bash
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export gerbers -l F.Cu,B.Cu,F.Mask,B.Mask,F.SilkS,B.SilkS,Edge.Cuts -o fab/ main-board.kicad_pcb
```

```bash
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export drill -o fab/ --excellon-separate-th main-board.kicad_pcb
```

Zip `fab/*.g*` and `fab/*.drl` (`fab/main-board-gerbers.zip`) and upload to JLCPCB: 2 layers, 1.6 mm, FR-4, HASL, no assembly.

## Firmware changes this board needs

- Move the shutter input from GPIO0 to GPIO22.
- Read the switch on GPIO0. When it reads off, stop BLE and go into deep sleep with GPIO0 armed to wake on a high level.
- Read the battery on GPIO2 (ADC1) and multiply by 2.
- Read USB detect on GPIO1. While it is high, stay awake even with the switch off, so the board can be flashed; also arm it as a deep-sleep wake source.
- Drive the LED cathodes on GPIO19, GPIO20 and GPIO18 active low, with LEDC PWM for dimming and mixing. Which colour sits on which pin depends on the LED part; set it in one table. Leave the pins high or floating in deep sleep.
