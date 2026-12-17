"""Generates the XIAO ESP32-C6 main board with KiCad's pcbnew API.

Run with KiCad's bundled Python, from this directory:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 gen_main.py

Coordinates are millimetres, x to the right and y down, with y = 0 at the XIAO's top-row pads
and x = 0 at the left edge. The XIAO spans the board with its USB-C end on the left edge, so
the connector overhangs it. A strip above the XIAO (negative y) holds the USB detect divider
and the LED resistors, next to the top-row pins they use. The other parts, the switch, the wire
pads and the status LED sit below it; the LED is in the rear corner, nearest the photographer
when the board points forward over the lens.

Pins (low-power pads can wake the chip from deep sleep; only GPIO0-2 are both low-power and
ADC):
  D0/GPIO0   power switch (low-power)
  D1/GPIO1   USB plugged in, from a 5V divider (low-power)
  D2/GPIO2   battery divider (ADC1)
  D4/GPIO22  shutter
  D8/GPIO19  LED cathode, pad 6 (low = on)
  D9/GPIO20  LED cathode, pad 5 (low = on)
  D10/GPIO18 LED cathode, pad 4 (low = on)
"""

import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "mainboard.pretty")
SEEED = os.path.join(HERE, "seeed.pretty")
KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"

W = 21.0  # The XIAO's length, so the module spans the board.
L = 34.3
TOP = 9.5  # Height of the strip above the XIAO; the board spans y -TOP to L.
R_CORNER = 1.0
XIAO_POS = (W, 18.9)  # Footprint origin; with 90 degrees the module covers y 1.1 to 18.9.
LED_POS = (8.5, 31.4)

ORIGIN = (100.0, 100.0)

_REMOVED = []

# The module's bottom pads 15-22 (JTAG, EN, BOOT, 3V3, GND) are left off the carrier, so keep
# top copper away from them: the XIAO rests on the solder mask there.
XIAO_BOTTOM_KEEPOUT = (0.6, 7.3, 10.9, 12.7)
# The ceramic antenna sits at the module's end away from USB-C; no copper under it on any layer.
ANTENNA_KEEPOUT = (17.5, -TOP, W, 18.9)

SIG_W = 0.25
PWR_W = 0.3
BAT_W = 0.5


def mm(v):
    return pcbnew.FromMM(v)


def vec(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def board_vec(x, y):
    return vec(ORIGIN[0] + x, ORIGIN[1] + y)


def lset(*layers):
    ls = pcbnew.LSET()
    for layer in layers:
        ls.AddLayer(layer)
    return ls


def xiao_footprint(io):
    """Seeed's XIAO-ESP32-C6-SMD with the carrier changes: no pads 15-22, and plated holes under
    the battery pads so they can be soldered from the back with an iron."""
    fp = io.FootprintLoad(SEEED, "XIAO-ESP32-C6-SMD")
    fp.SetFPID(pcbnew.LIB_ID("mainboard", "XIAO-ESP32-C6-Carrier"))
    for p in list(fp.Pads()):
        n = int(p.GetNumber())
        if 15 <= n <= 22:
            fp.Remove(p)
            # SWIG's type table breaks if a removed pad's wrapper is collected, so keep it.
            _REMOVED.append(p)
        elif n in (23, 24):
            p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            p.SetLayerSet(pcbnew.PAD.PTHMask())
            p.SetSize(vec(2.5, 1.6))
            p.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_CIRCLE)
            p.SetDrillSize(vec(0.8, 0.8))
    # Seeed's pin-1 dots print as white circles near the USB-C end, one partly off the board; the
    # overhanging connector already shows which way the module goes.
    for item in list(fp.GraphicalItems()):
        if item.GetShape() == pcbnew.SHAPE_T_CIRCLE and item.GetLayer() == pcbnew.F_SilkS:
            fp.Remove(item)
            _REMOVED.append(item)
    fp.SetLibDescription(
        "Seeed XIAO ESP32-C6 surface mounted on a carrier. From Seeed's OPL KiCad library "
        "(XIAO-ESP32-C6-SMD) without the JTAG/EN/BOOT pads, and with 0.8 mm plated holes under "
        "VBAT (23) and GND (24) for soldering from the back."
    )
    return fp


def wire_pad(name, w, h):
    """A top pad for a soldered wire; the housing or hot glue takes the strain."""
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID("mainboard", name))
    fp.SetReference("J**")
    fp.SetValue(name)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    fp.SetLibDescription("Wire pad for a soldered wire. Relieve the strain with the housing or hot glue.")
    p = pcbnew.PAD(fp)
    p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    p.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT)
    p.SetRoundRectRadiusRatio(0.15)
    p.SetSize(vec(w, h))
    p.SetLayerSet(lset(pcbnew.F_Cu, pcbnew.F_Mask))
    p.SetPosition(vec(0, 0))
    p.SetNumber("1")
    fp.Add(p)
    return fp


def stock(lib, name):
    return pcbnew.FootprintLoad(os.path.join(KICAD_FP, lib + ".pretty"), name)


class Board:
    def __init__(self):
        self.b = pcbnew.BOARD()
        ds = self.b.GetDesignSettings()
        ds.SetBoardThickness(mm(1.6))
        ds.m_CopperEdgeClearance = mm(0.3)
        nc = ds.m_NetSettings.GetDefaultNetclass()
        nc.SetClearance(mm(0.2))
        nc.SetTrackWidth(mm(SIG_W))
        nc.SetViaDiameter(mm(0.6))
        nc.SetViaDrill(mm(0.3))
        self.b.SetCopperLayerCount(2)
        self.nets = {}
        self.fps = {}

    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(n)
            self.nets[name] = n
        return self.nets[name]

    def place(self, ref, fp, x, y, angle, nets, value=""):
        fp.SetReference(ref)
        if value:
            fp.SetValue(value)
        fp.SetPosition(board_vec(x, y))
        fp.SetOrientationDegrees(angle)
        self.b.Add(fp)
        for p in fp.Pads():
            n = nets.get(p.GetNumber())
            if n:
                p.SetNet(self.net(n))
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        self.fps[ref] = fp
        return fp

    def pad(self, ref, num):
        p = self.fps[ref].FindPadByNumber(num).GetPosition()
        return (pcbnew.ToMM(p.x) - ORIGIN[0], pcbnew.ToMM(p.y) - ORIGIN[1])

    def track(self, net, layer, width, pts):
        pts = [self.pad(*p) if isinstance(p[0], str) else p for p in pts]
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.b)
            t.SetLayer(layer)
            t.SetWidth(mm(width))
            t.SetStart(board_vec(*a))
            t.SetEnd(board_vec(*c))
            t.SetNet(self.net(net))
            self.b.Add(t)

    def via(self, net, x, y):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(board_vec(x, y))
        v.SetWidth(mm(0.6))
        v.SetDrill(mm(0.3))
        v.SetNet(self.net(net))
        self.b.Add(v)

    def rect_zone(self, x0, y0, x1, y1):
        z = pcbnew.ZONE(self.b)
        poly = z.Outline()
        poly.NewOutline()
        for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
            poly.Append(*board_vec(x, y))
        return z

    def pour(self, layer, net):
        z = self.rect_zone(0.0, -TOP, W, L)
        z.SetLayer(layer)
        z.SetNet(self.net(net))
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)  # Hand soldering.
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.3))
        z.SetZoneName(net + (" top" if layer == pcbnew.F_Cu else " bottom"))
        self.b.Add(z)

    def keepout(self, name, box, layers, tracks=True):
        z = self.rect_zone(*box)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowZoneFills(True)
        z.SetDoNotAllowTracks(tracks)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetLayerSet(lset(*layers))
        z.SetZoneName(name)
        self.b.Add(z)

    def line(self, layer, a, c, width=0.05):
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(layer)
        s.SetStart(board_vec(*a))
        s.SetEnd(board_vec(*c))
        s.SetWidth(mm(width))
        self.b.Add(s)

    def arc(self, centre, start):
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_ARC)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetCenter(board_vec(*centre))
        s.SetStart(board_vec(*start))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True)
        s.SetWidth(mm(0.05))
        self.b.Add(s)

    def outline(self):
        r = R_CORNER
        t = -TOP
        self.line(pcbnew.Edge_Cuts, (r, t), (W - r, t))
        self.line(pcbnew.Edge_Cuts, (W, t + r), (W, L - r))
        self.line(pcbnew.Edge_Cuts, (W - r, L), (r, L))
        self.line(pcbnew.Edge_Cuts, (0, L - r), (0, t + r))
        self.arc((r, t + r), (0, t + r))
        self.arc((W - r, t + r), (W - r, t))
        self.arc((W - r, L - r), (W, L - r))
        self.arc((r, L - r), (r, L))

    def text(self, layer, s, x, y, size=0.7):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetLayer(layer)
        t.SetMirrored(pcbnew.IsBackLayer(layer))
        t.SetPosition(board_vec(x, y))
        t.SetTextSize(vec(size, size))
        t.SetTextThickness(mm(size * 0.15))
        self.b.Add(t)


def build(io):
    bd = Board()
    bd.outline()

    # XIAO pins used: 1 D0 (switch), 2 D1 (USB detect), 3 D2 (battery), 5 D4 (shutter),
    # 9-11 D8-D10 (LED), 12 3V3, 13 GND, 14 5V, and 23 VBAT and 24 GND on
    # the bottom.
    bd.place(
        "U1",
        xiao_footprint(io),
        *XIAO_POS,
        90,
        {
            "1": "SW_IN",
            "2": "USB_DET",
            "3": "VSENSE",
            "5": "SHUTTER",
            "9": "LED_D8",
            "10": "LED_D9",
            "11": "LED_D10",
            "12": "3V3",
            "13": "GND",
            "14": "VBUS",
            "23": "VBAT",
            "24": "GND",
        },
        "XIAO ESP32-C6",
    )

    # Side-actuated slide switch on the left edge, under the USB-C end; the actuator points out
    # of the board. The shell pads are grounded so a touch on the metal goes to ground.
    bd.place(
        "SW1",
        stock("Button_Switch_SMD", "SW_SPDT_Shouhan_MSK12C02"),
        1.85,
        26.0,
        270,
        {"1": "3V3", "2": "SW_COM", "3": "GND", "SH": "GND"},
        "MSK12C02",
    )
    # Series resistor so a GPIO driven by mistake can't short a rail through the switch.
    bd.place("R5", stock("Resistor_SMD", "R_0805_2012Metric"), 6.6, 26.75, 0, {"1": "SW_COM", "2": "SW_IN"}, "1k")

    # Battery divider: 1M/1M halves VBAT for the ADC and draws about 2 uA; C1 gives the ADC's
    # sample capacitor a low-impedance source.
    bd.place("C1", stock("Capacitor_SMD", "C_0805_2012Metric"), 6.9, 22.9, 270, {"1": "VSENSE", "2": "GND"}, "100n")
    bd.place("R4", stock("Resistor_SMD", "R_0805_2012Metric"), 8.9, 22.9, 270, {"1": "VSENSE", "2": "GND"}, "1M")
    bd.place("R3", stock("Resistor_SMD", "R_0805_2012Metric"), 10.9, 22.9, 270, {"1": "VSENSE", "2": "VBAT"}, "1M")

    # Shutter front end: pull-up on the pin side so the GPIO sees the true closed level, ESD
    # clamp at the pin, and a 1206 series resistor that limits fault current into the GPIO.
    bd.place("R2", stock("Resistor_SMD", "R_1206_3216Metric"), 13.04, 22.3, 270, {"1": "SHUTTER", "2": "SHOE"}, "10k 1206")
    bd.place("R1", stock("Resistor_SMD", "R_0805_2012Metric"), 15.3, 22.6, 270, {"1": "3V3", "2": "SHOE"}, "10k")
    bd.place("D1", stock("Diode_SMD", "D_SOD-523"), 14.4, 25.6, 0, {"1": "SHOE", "2": "GND"}, "ESD5Z5V0")

    # --- Strip above the XIAO ----------------------------------------------------------------
    # USB detect: 100k/150k puts 3.0 V on the pin from 5 V (3.15 V at 5.25 V) and 0 V on battery.
    r0805 = ("Resistor_SMD", "R_0805_2012Metric")
    bd.place("R7", stock(*r0805), 2.88, -1.9, 90, {"1": "VBUS", "2": "USB_DET"}, "100k")
    bd.place("R8", stock(*r0805), 5.42, -1.9, 270, {"1": "USB_DET", "2": "GND"}, "150k")

    # LED resistors sit by their pins; the cathode lines run down the bottom layer to the LED.
    # Red drops about 2 V and blue/green about 2.9 V, so the values differ; tune them to the part.
    bd.place("R6", stock(*r0805), 10.5, -1.9, 90, {"1": "LED_D10", "2": "K4"}, "470")
    bd.place("R9", stock(*r0805), 13.04, -1.9, 90, {"1": "LED_D9", "2": "K5"}, "100")
    bd.place("R10", stock(*r0805), 15.58, -1.9, 90, {"1": "LED_D8", "2": "K6"}, "100")

    # Status LED: a plain 6-pin 5050 RGB LED, wired common-anode from 3V3 with each cathode
    # sunk by a GPIO through its own resistor. It draws nothing when the pins are high or
    # floating, so it needs no power switch for deep sleep. It sits in the rear corner, 0.4 mm
    # from the edge, so a light pipe in the housing can turn it toward the photographer. Turned
    # 180 degrees, its anodes (pads 1-3) face the wire pads and its cathodes face the switch; a
    # part with its anodes on the other side mounts the other way round, and the firmware maps
    # colours.
    bd.place(
        "LED1",
        stock("LED_SMD", "LED_RGB_5050-6"),
        *LED_POS,
        180,
        {"1": "3V3", "2": "3V3", "3": "3V3", "4": "K4", "5": "K5", "6": "K6"},
        "RGB 5050",
    )

    # Wire pads along the rear edge, right of the LED: foot cable (S, G) and battery (B-, B+).
    pad_y = 30.2
    for ref, x, net, val in [
        ("J1", 13.1, "SHOE", "S"),
        ("J2", 15.2, "GND", "G"),
        ("J3", 17.3, "GND", "B-"),
        ("J4", 19.4, "VBAT", "B+"),
    ]:
        bd.place(ref, io.FootprintLoad(LIB, "WirePad_1.6x2.6"), x, pad_y, 0, {"1": net}, val)
        bd.text(pcbnew.F_SilkS, val, x, pad_y - 2.0, 0.8)

    # M2 holes for steel screws: H1 in the rear corner below the switch, and H2 as far below the
    # antenna end as the wire pads allow, so its screw barely detunes it.
    bd.place("H1", stock("MountingHole", "MountingHole_2.2mm_M2"), 2.0, 32.7, 0, {})
    bd.place("H2", stock("MountingHole", "MountingHole_2.2mm_M2"), 19.2, 25.6, 0, {})
    # H3 holds the front end down, in the corner away from the antenna so a steel screw is fine.
    bd.place("H3", stock("MountingHole", "MountingHole_2.2mm_M2"), 2.6, -6.6, 0, {})

    # --- Routing ---------------------------------------------------------------------------
    # 3V3 leaves the XIAO's top row on a via and runs down the bottom layer.
    bd.track("3V3", pcbnew.F_Cu, PWR_W, [("U1", "12"), (7.96, 4.4)])
    bd.via("3V3", 7.96, 4.4)
    bd.track("3V3", pcbnew.B_Cu, PWR_W, [(7.96, 4.4), (7.96, 23.75), (5.6, 23.75)])
    bd.via("3V3", 5.6, 23.75)
    bd.track("3V3", pcbnew.F_Cu, PWR_W, [(5.6, 23.75), ("SW1", "1")])
    # R1 takes 3V3 across the cathode lines on the top layer, under the XIAO.
    bd.via("3V3", 7.96, 15.0)
    bd.track("3V3", pcbnew.F_Cu, PWR_W, [(7.96, 15.0), (15.3, 15.0)])
    bd.via("3V3", 15.3, 15.0)
    bd.track("3V3", pcbnew.B_Cu, PWR_W, [(15.3, 15.0), (15.3, 20.5)])
    bd.via("3V3", 15.3, 20.5)
    bd.track("3V3", pcbnew.F_Cu, PWR_W, [(15.3, 20.5), ("R1", "1")])

    # USB detect: 5V pin up into the divider; the midpoint runs down the bottom layer to D1.
    bd.track("VBUS", pcbnew.F_Cu, SIG_W, [("U1", "14"), ("R7", "1")])
    bd.track("USB_DET", pcbnew.F_Cu, SIG_W, [("R7", "2"), ("R8", "1")])
    bd.track("USB_DET", pcbnew.F_Cu, SIG_W, [(4.15, -2.81), (4.15, -4.2)])
    bd.via("USB_DET", 4.15, -4.2)
    bd.track("USB_DET", pcbnew.B_Cu, SIG_W, [(4.15, -4.2), (4.15, -3.65), (4.4, -3.4), (4.4, 19.28), (5.42, 20.3)])
    bd.track("GND", pcbnew.F_Cu, PWR_W, [("R8", "2"), ("U1", "13")])
    bd.via("USB_DET", 5.42, 20.3)
    bd.track("USB_DET", pcbnew.F_Cu, SIG_W, [(5.42, 20.3), ("U1", "2")])

    # LED. Each cathode drops to the bottom layer beside its resistor and runs down a bundle
    # under the XIAO, left of the battery pads, to the LED in the rear corner. The bundle keeps
    # its order all the way, so no line crosses another: the right-hand line turns off last at
    # the top and first at the bottom.
    for ref, pin, net in (("R6", "11", "LED_D10"), ("R9", "10", "LED_D9"), ("R10", "9", "LED_D8")):
        bd.track(net, pcbnew.F_Cu, SIG_W, [(ref, "1"), ("U1", pin)])
    lx, ly = LED_POS
    for ref, net, via_x, col, pad in (
        ("R6", "K4", 11.77, 9.9, "4"),
        ("R9", "K5", 14.31, 10.35, "5"),
        ("R10", "K6", 16.85, 10.8, "6"),
    ):
        _, pad_y_led = bd.pad("LED1", pad)
        bd.track(net, pcbnew.F_Cu, SIG_W, [(ref, "2"), (via_x, -2.8)])
        bd.via(net, via_x, -2.8)
        bd.track(
            net,
            pcbnew.B_Cu,
            SIG_W,
            [(via_x, -2.8), (via_x, 0.0), (col, via_x - col), (col, pad_y_led), (4.4, pad_y_led)],
        )
        bd.via(net, 4.4, pad_y_led)
        bd.track(net, pcbnew.F_Cu, SIG_W, [(4.4, pad_y_led), ("LED1", pad)])
    # 3V3 branches off the trunk left of the bundle and hops over it to the anodes.
    bd.track("3V3", pcbnew.B_Cu, PWR_W, [(7.96, 21.8), (9.25, 23.09), (9.25, 28.2)])
    bd.via("3V3", 9.25, 28.2)
    bd.track("3V3", pcbnew.F_Cu, PWR_W, [(9.25, 28.2), (lx + 2.4, 28.2), ("LED1", "3"), ("LED1", "1")])

    # Switch: D0 drops to the bottom layer and comes back up beside R5.
    bd.track("SW_IN", pcbnew.F_Cu, SIG_W, [("U1", "1"), (2.88, 20.25)])
    bd.via("SW_IN", 2.88, 20.25)
    bd.track("SW_IN", pcbnew.B_Cu, SIG_W, [(2.88, 20.25), (4.3, 21.67), (4.3, 25.3), (8.5, 26.75)])
    bd.via("SW_IN", 8.5, 26.75)
    bd.track("SW_IN", pcbnew.F_Cu, SIG_W, [(8.5, 26.75), ("R5", "2")])
    bd.track("SW_COM", pcbnew.F_Cu, SIG_W, [("SW1", "2"), ("R5", "1")])

    # Battery sense bus.
    bd.track("VSENSE", pcbnew.F_Cu, SIG_W, [("U1", "3"), (7.96, 21.0)])
    bd.track("VSENSE", pcbnew.F_Cu, SIG_W, [(6.9, 21.0), (10.9, 21.0)])
    for ref in ("C1", "R4", "R3"):
        x, _ = bd.pad(ref, "1")
        bd.track("VSENSE", pcbnew.F_Cu, SIG_W, [(x, 21.0), (ref, "1")])
    x, _ = bd.pad("C1", "2")
    bd.track("GND", pcbnew.F_Cu, PWR_W, [("R4", "2"), ("C1", "2"), (x, 24.9)])
    bd.via("GND", x, 24.9)

    # VBAT: from the plated hole under the XIAO, down the bottom layer to the divider and B+.
    bd.track("VBAT", pcbnew.B_Cu, BAT_W, [("U1", "23"), (16.03, 14.5), (17.0, 15.47), (17.0, 28.0), (18.54, 28.0)])
    bd.via("VBAT", 18.54, 28.0)
    bd.track("VBAT", pcbnew.F_Cu, BAT_W, [(18.54, 28.0), ("J4", "1")])
    bd.track("VBAT", pcbnew.B_Cu, PWR_W, [(17.0, 24.9), (11.6, 24.9)])
    bd.via("VBAT", 11.6, 24.9)
    bd.track("VBAT", pcbnew.F_Cu, PWR_W, [(11.6, 24.9), ("R3", "2")])

    # Shutter.
    bd.track("SHUTTER", pcbnew.F_Cu, SIG_W, [("U1", "5"), ("R2", "1")])
    bd.track("SHOE", pcbnew.F_Cu, SIG_W, [("R2", "2"), (13.04, 25.6), (13.04, 27.6), ("J1", "1")])
    bd.track("SHOE", pcbnew.F_Cu, SIG_W, [(13.04, 25.6), ("D1", "1")])
    bd.track("SHOE", pcbnew.F_Cu, SIG_W, [("R1", "2"), (15.3, 24.3), (13.04, 24.3)])
    # The pour can't reach between the narrow wire pads, so the two ground pads get a via.
    bd.track("GND", pcbnew.F_Cu, PWR_W, [("J2", "1"), ("J3", "1")])
    bd.track("GND", pcbnew.F_Cu, PWR_W, [(16.25, 30.2), (16.25, 32.6)])
    bd.via("GND", 16.25, 32.6)
    x, y = bd.pad("D1", "2")
    bd.track("GND", pcbnew.F_Cu, PWR_W, [("D1", "2"), (x, 26.9)])
    bd.via("GND", x, 26.9)

    # Ground stitching between the pours.
    for x, y in [(3.5, 4.8), (13.6, 5.2), (12.5, 13.4), (5.5, 14.5), (20.0, 32.8), (11.8, 27.6)]:
        bd.via("GND", x, y)

    bd.pour(pcbnew.F_Cu, "GND")
    bd.pour(pcbnew.B_Cu, "GND")
    bd.keepout("XIAO bottom pads", XIAO_BOTTOM_KEEPOUT, [pcbnew.F_Cu])
    bd.keepout("antenna", ANTENNA_KEEPOUT, [pcbnew.F_Cu, pcbnew.B_Cu])

    # Silkscreen.
    bd.text(pcbnew.F_SilkS, "PWR", 5.0, 21.3, 0.8)
    bd.text(pcbnew.B_SilkS, "VBAT/GND: solder here", W / 2 - 2.0, 6.0, 0.8)
    bd.text(pcbnew.B_SilkS, "camera-gps main v0.1", W / 2, 22.6, 0.8)

    t = pcbnew.PCB_TEXT(bd.b)
    t.SetText("camera-gps main board v0.1  |  2-layer 1.6 mm FR-4  |  XIAO ESP32-C6 surface mounted")
    t.SetLayer(pcbnew.Cmts_User)
    t.SetPosition(board_vec(W / 2, L + 4))
    t.SetTextSize(vec(0.8, 0.8))
    bd.b.Add(t)
    return bd.b


def main():
    import wx

    _app = wx.App(False)
    os.makedirs(LIB, exist_ok=True)
    io = pcbnew.PCB_IO_KICAD_SEXPR()
    io.FootprintSave(LIB, wire_pad("WirePad_1.6x2.6", 1.6, 2.6))
    io.FootprintSave(LIB, xiao_footprint(io))
    board = build(io)
    out = os.path.join(HERE, "main-board.kicad_pcb")
    pcbnew.SaveBoard(out, board)
    print("wrote", out)


if __name__ == "__main__":
    main()
