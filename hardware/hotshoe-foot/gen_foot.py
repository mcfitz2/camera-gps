"""Generates the ISO 518 hotshoe foot plate footprint and board with KiCad's pcbnew API.

Run with KiCad's bundled Python, from this directory:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 gen_foot.py

Coordinates are millimetres with the origin at the leading edge's left corner, x across the
foot and y towards the rear. The leading edge is the one that meets the shoe's stopping plane.
"""

import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "hotshoe.pretty")
FP_NAME = "ISO518_Foot_18.2x20"

# Plate. ISO 518 slot is 18.6 +0.2/0 wide; 18.2 leaves room for the fab's routing tolerance.
W = 18.2
L = 20.0
R_FRONT = 1.5  # Larger lead-in radius on the corners that enter the shoe first.
R_REAR = 1.0

# Centre contact: ISO 518 puts it 8.7 0/-0.4 behind the stopping plane; 8.5 is mid-range.
PIN_X = W / 2
PIN_Y = 8.5
PIN_HOLE = 1.70  # Non-plated: a plated barrel would put copper on the bottom face.
PIN_KEEPOUT_R = 2.5  # Keeps the ground pour away from the signal ring around the pin.
# Top-only signal ring around the pin hole. A flange-mounted pin (Mill-Max 0926-1, flange
# 2.16 mm) solders to it; pins held higher by the housing get a short jumper to it. The inner
# edge stays 0.2 mm off the unplated hole so the fab doesn't drill through copper.
SIG_RING_ID = PIN_HOLE + 0.4
SIG_RING_OD = 3.4

# Ground strips sit under the rails. Rail gap is 12.5 +0.4/0, so with the plate centred the rails
# overhang 2.85 mm or more from each plate edge; stop the strips short of that.
STRIP_X0 = 0.5
STRIP_X1 = 2.5
STRIP_Y0 = 1.2  # Clears the 1.5 mm lead-in corner radius.
STRIP_Y1 = 16.0  # ISO 518 shoe length is 16 +3/-2.

# Housing screws: M2 flat heads (90 degree) from the bottom into heat-set inserts in the
# housing. One near each corner of the 12.0 mm neck for an even clamp, all outside the ISO
# insulated channel behind the pin. The countersink goes on the bottom face, to 4.0 mm, so the
# head sits flush; nylon screws keep metal off the bottom face near dedicated flash contacts.
SCREW_HOLE = 2.2  # M2 close clearance.
SCREW_CSK = 4.0  # Countersink diameter at the bottom face, 90 degrees.
SCREWS = [(4.6, 4.0), (13.6, 4.0), (4.6, 15.0), (13.6, 15.0)]

# Connector: two top-face pads at 2.54 mm pitch for an SMD pin header or soldered wires.
# Through-hole parts are out: their leads and plated barrels would reach the bottom face.
HDR_Y = 17.6
HDR_PITCH = 2.54
HDR_PAD = (1.5, 2.6)  # width, height
HDR_SIG_X = PIN_X - HDR_PITCH / 2
HDR_GND_X = PIN_X + HDR_PITCH / 2
TRACE_W = 0.4

ORIGIN = (100.0, 100.0)  # Board placement on the KiCad sheet.


def mm(v):
    return pcbnew.FromMM(v)


def vec(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def rounded_outline(fp):
    """Adds the plate outline to Edge.Cuts as lines and corner arcs."""
    corners = [
        (0, 0, R_FRONT),
        (W, 0, R_FRONT),
        (W, L, R_REAR),
        (0, L, R_REAR),
    ]
    segs = [
        ((R_FRONT, 0), (W - R_FRONT, 0)),
        ((W, R_FRONT), (W, L - R_REAR)),
        ((W - R_REAR, L), (R_REAR, L)),
        ((0, L - R_REAR), (0, R_FRONT)),
    ]
    for a, b in segs:
        s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(vec(*a))
        s.SetEnd(vec(*b))
        s.SetWidth(mm(0.05))
        fp.Add(s)
    # Arc centre, start point; each arc sweeps 90 degrees counter-clockwise in screen terms.
    arcs = [
        ((R_FRONT, R_FRONT), (0, R_FRONT)),
        ((W - R_FRONT, R_FRONT), (W - R_FRONT, 0)),
        ((W - R_REAR, L - R_REAR), (W, L - R_REAR)),
        ((R_REAR, L - R_REAR), (R_REAR, L)),
    ]
    for c, start in arcs:
        s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_ARC)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetCenter(vec(*c))
        s.SetStart(vec(*start))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True)
        s.SetWidth(mm(0.05))
        fp.Add(s)


def npth(fp, x, y, d):
    p = pcbnew.PAD(fp)
    p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
    p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    p.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_CIRCLE)
    p.SetSize(vec(d, d))
    p.SetDrillSize(vec(d, d))
    p.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
    p.SetPosition(vec(x, y))
    p.SetNumber("")
    fp.Add(p)


def smd(fp, num, x, y, w, h):
    p = pcbnew.PAD(fp)
    p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    p.SetShape(pcbnew.PAD_SHAPE_RECT)
    p.SetSize(vec(w, h))
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.F_Mask)  # Exposed for ENIG; no F_Paste, nothing is reflowed here.
    p.SetLayerSet(ls)
    p.SetPosition(vec(x, y))
    p.SetNumber(num)
    fp.Add(p)
    return p


def ring_points(cx, cy, r, n=48):
    import math

    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def sig_ring(fp):
    """Adds the top-only annular signal pad around the unplated pin hole."""
    r_mid = (SIG_RING_ID + SIG_RING_OD) / 4
    # The anchor sits on the ring's rear edge, where the trace to the header leaves.
    ax, ay = PIN_X, PIN_Y + r_mid
    p = pcbnew.PAD(fp)
    p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CUSTOM)
    p.SetAnchorPadShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CIRCLE)
    w = (SIG_RING_OD - SIG_RING_ID) / 2
    p.SetSize(pcbnew.F_Cu, vec(w * 0.9, w * 0.9))
    ring = pcbnew.SHAPE_POLY_SET()
    ring.NewOutline()
    for x, y in ring_points(PIN_X - ax, PIN_Y - ay, SIG_RING_OD / 2):
        ring.Append(mm(x), mm(y))
    ring.NewHole()
    for x, y in reversed(ring_points(PIN_X - ax, PIN_Y - ay, SIG_RING_ID / 2)):
        ring.Append(mm(x), mm(y), 0, 0)
    p.AddPrimitivePoly(pcbnew.F_Cu, ring, 0, True)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.F_Mask)
    p.SetLayerSet(ls)
    p.SetPosition(vec(ax, ay))
    p.SetNumber("2")
    fp.Add(p)


def text(fp, layer, s, x, y, size=0.8):
    t = pcbnew.PCB_TEXT(fp)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetMirrored(pcbnew.IsBackLayer(layer))
    t.SetPosition(vec(x, y))
    t.SetTextSize(vec(size, size))
    t.SetTextThickness(mm(size * 0.15))
    fp.Add(t)


def rect(fp, layer, x0, y0, x1, y1, width=0.1):
    s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_RECTANGLE)
    s.SetLayer(layer)
    s.SetStart(vec(x0, y0))
    s.SetEnd(vec(x1, y1))
    s.SetWidth(mm(width))
    fp.Add(s)


def circle(fp, layer, x, y, r, width=0.1):
    s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_CIRCLE)
    s.SetLayer(layer)
    s.SetCenter(vec(x, y))
    s.SetEnd(vec(x + r, y))
    s.SetWidth(mm(width))
    fp.Add(s)


def keepout(fp, cx, cy, r):
    """Adds a no-copper rule area around the signal pin on both copper layers."""
    z = pcbnew.ZONE(fp)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(False)  # The signal trace leaves the ring through here.
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    poly = z.Outline()
    poly.NewOutline()
    n = 32
    import math

    for i in range(n):
        a = 2 * math.pi * i / n
        poly.Append(mm(cx + r * math.cos(a)), mm(cy + r * math.sin(a)))
    z.SetZoneName("pin keep-out")
    fp.Add(z)


def build_footprint():
    fp = pcbnew.FOOTPRINT(None)
    fp.SetFPID(pcbnew.LIB_ID("hotshoe", FP_NAME))
    fp.SetReference("FOOT1")
    fp.SetValue(FP_NAME)
    fp.Reference().SetLayer(pcbnew.F_Fab)
    fp.Reference().SetPosition(vec(W / 2, -1.5))
    fp.Value().SetLayer(pcbnew.F_Fab)
    fp.Value().SetPosition(vec(W / 2, L + 1.5))
    fp.SetLibDescription(
        "ISO 518 hotshoe foot plate, 18.2 x 20 mm, for a 1.6 mm board. Unplated centre-pin hole "
        "8.5 mm behind the leading edge, exposed ground strips under the rails on the top face, "
        "no copper on the bottom face."
    )
    fp.SetKeywords("hotshoe hot shoe ISO 518 flash foot camera")
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)

    rounded_outline(fp)
    npth(fp, PIN_X, PIN_Y, PIN_HOLE)
    for x, y in SCREWS:
        npth(fp, x, y, SCREW_HOLE)
        circle(fp, pcbnew.B_Fab, x, y, SCREW_CSK / 2, 0.05)

    sy = (STRIP_Y0 + STRIP_Y1) / 2
    sh = STRIP_Y1 - STRIP_Y0
    sw = STRIP_X1 - STRIP_X0
    smd(fp, "1", (STRIP_X0 + STRIP_X1) / 2, sy, sw, sh)
    smd(fp, "1", W - (STRIP_X0 + STRIP_X1) / 2, sy, sw, sh)
    smd(fp, "1", HDR_GND_X, HDR_Y, *HDR_PAD)
    smd(fp, "2", HDR_SIG_X, HDR_Y, *HDR_PAD)
    sig_ring(fp)

    keepout(fp, PIN_X, PIN_Y, PIN_KEEPOUT_R)

    # Fab drawing: rail overlap, neck, and the ISO bottom-face insulated zone.
    neck_x0 = (W - 12.0) / 2
    rect(fp, pcbnew.F_Fab, neck_x0, 0, W - neck_x0, L)
    circle(fp, pcbnew.B_Fab, PIN_X, PIN_Y, 4.0)
    rect(fp, pcbnew.B_Fab, PIN_X - 2.5, PIN_Y, PIN_X + 2.5, L)
    text(fp, pcbnew.F_Fab, "12.0 neck", W / 2, 2.0, 0.7)
    text(fp, pcbnew.B_Fab, "ISO 518 insulated zone", W / 2, L - 1.0, 0.6)

    rect(fp, pcbnew.F_CrtYd, -0.25, -0.25, W + 0.25, L + 0.25, 0.05)
    rect(fp, pcbnew.B_CrtYd, -0.25, -0.25, W + 0.25, L + 0.25, 0.05)

    # Top silkscreen only; it sits under the printed housing, never on the bottom face.
    arrow = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_POLY)
    arrow.SetLayer(pcbnew.F_SilkS)
    arrow.SetPolyPoints(
        [vec(PIN_X, 1.2), vec(PIN_X - 0.9, 2.6), vec(PIN_X + 0.9, 2.6)]
    )
    arrow.SetFilled(True)
    arrow.SetWidth(mm(0.1))
    fp.Add(arrow)
    text(fp, pcbnew.F_SilkS, "FRONT", PIN_X, 3.6, 0.8)
    text(fp, pcbnew.F_SilkS, "S", HDR_SIG_X - 1.6, HDR_Y, 0.8)
    text(fp, pcbnew.F_SilkS, "G", HDR_GND_X + 1.6, HDR_Y, 0.8)
    return fp


def build_board(fp):
    board = pcbnew.BOARD()
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(1.6))
    ds.m_CopperEdgeClearance = mm(0.3)  # JLCPCB routes to 0.2-0.3 mm of copper.
    board.SetCopperLayerCount(2)

    gnd = pcbnew.NETINFO_ITEM(board, "GND")
    board.Add(gnd)
    sig = pcbnew.NETINFO_ITEM(board, "SIG")
    board.Add(sig)

    fp.SetPosition(vec(*ORIGIN))
    board.Add(fp)
    for p in fp.Pads():
        if p.GetNumber() == "1":
            p.SetNet(gnd)
        elif p.GetNumber() == "2":
            p.SetNet(sig)

    ox, oy = ORIGIN
    r_mid = (SIG_RING_ID + SIG_RING_OD) / 4
    path = [
        (PIN_X, PIN_Y + r_mid),
        (PIN_X, HDR_Y - HDR_PAD[1] / 2 - 1.2),
        (HDR_SIG_X, HDR_Y - HDR_PAD[1] / 2 + 0.2),
    ]
    for a, b in zip(path, path[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetLayer(pcbnew.F_Cu)
        t.SetWidth(mm(TRACE_W))
        t.SetStart(vec(ox + a[0], oy + a[1]))
        t.SetEnd(vec(ox + b[0], oy + b[1]))
        t.SetNet(sig)
        board.Add(t)

    # Top ground pour ties the strips and the wire pad together; it stays under solder mask.
    z = pcbnew.ZONE(board)
    z.SetLayer(pcbnew.F_Cu)
    z.SetNet(gnd)
    z.SetLocalClearance(mm(0.3))
    z.SetMinThickness(mm(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    poly = z.Outline()
    poly.NewOutline()
    inset = 0.3
    for x, y in [(inset, inset), (W - inset, inset), (W - inset, L - inset), (inset, L - inset)]:
        poly.Append(mm(ox + x), mm(oy + y))
    z.SetZoneName("GND top")
    board.Add(z)

    t = pcbnew.PCB_TEXT(board)
    t.SetText(
        "camera-gps hotshoe foot v0.1  |  1.6 mm FR-4, ENIG, no bottom copper  |  "
        "4x 2.2 mm holes: 90 deg countersink to 4.0 mm on BOTTOM for M2 flat heads"
    )
    t.SetLayer(pcbnew.Cmts_User)
    t.SetPosition(vec(ox + W / 2, oy + L + 4))
    t.SetTextSize(vec(0.8, 0.8))
    board.Add(t)

    # ZONE_FILLER segfaults outside the KiCad GUI; kicad-cli refills zones instead (see README).
    return board


def main():
    # pcbnew needs a wx application object when run outside KiCad.
    import wx

    _app = wx.App(False)
    if not os.path.isdir(LIB):
        os.makedirs(LIB)
    fp = build_footprint()
    io = pcbnew.PCB_IO_KICAD_SEXPR()
    io.FootprintSave(LIB, fp)

    board = build_board(io.FootprintLoad(LIB, FP_NAME))
    out = os.path.join(HERE, "hotshoe-foot.kicad_pcb")
    pcbnew.SaveBoard(out, board)
    print("wrote", out)


if __name__ == "__main__":
    main()
