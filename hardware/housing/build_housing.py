"""Builds the camera-gps housing in a new Fusion direct-modeling document.

Run it through the Fusion API (Scripts and Add-Ins, or an MCP script call). It imports the
board STEP files that sit next to this script, places them in the housing frame, and builds
the base, lid, light pipe, cell, switch, inserts and screws as separate components.

Housing frame, in mm: X points forward (toward the lens), Y to the photographer's left,
Z up. The origin is the rear edge of the hotshoe foot, on its centreline, on its top face.
"""

import os
import adsk.core
import adsk.fusion

HERE = '/Users/micah/Documents/GitHub/camera-gps/hardware/housing/'
XIAO_STEP = HERE + 'seeed-xiao-esp32c6.step'

# Stack heights (Z, mm).
NECK_TOP = 3.5          # ISO 518: shoe top is at most 1.5, plus 2.0 of clearance
FLOOR_TOP = 6.6         # top of the foot-screw inserts; the cell sits here
BOARD_BOT = 13.0
SPLIT = 14.6            # board top: base below, lid above
TOP = 21.2              # outer top; USB-C reaches 19.54
WALL = 1.3
HALF_W = 11.95          # outer half width; USB-C face is at Y 11.94
NOSE_C, NOSE_A = 47.0, 7.5   # nose ellipse centre X and length

BOARD_REAR = 3.0        # board rear edge X: rear wall + 1.7 mm wire gap
CELL = (5.7, 45.7, -10.0, 10.0, 6.7, 12.7)   # 602040, X0 X1 Y0 Y1 Z0 Z1
FOOT_SCREWS = [(5.0, 4.5), (5.0, -4.5), (16.0, 4.5), (16.0, -4.5)]
NOSE_SCREW = (50.0, 0.0)
NOSE_HEAD_Z = 5.5       # underside of the countersunk head seat
PIN_X = 11.5            # spring pin, 8.5 mm behind the foot's front edge
LED = (5.9, 2.0)        # LED centre on the board, housing XY
SWITCH_ACT = (9.875, 12.775)  # actuator X range over its full travel


def P(x, y, z):
    return adsk.core.Point3D.create(x / 10, y / 10, z / 10)


def V(x, y, z):
    return adsk.core.Vector3D.create(x, y, z)


class Kit:
    """Wraps the temporary B-rep manager with mm-based primitives."""

    def __init__(self):
        self.t = adsk.fusion.TemporaryBRepManager.get()

    def box(self, x0, x1, y0, y1, z0, z1):
        obb = adsk.core.OrientedBoundingBox3D.create(
            P((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), V(1, 0, 0), V(0, 1, 0),
            (x1 - x0) / 10, (y1 - y0) / 10, (z1 - z0) / 10)
        return self.t.createBox(obb)

    def rbox(self, cx, cz, y0, y1, length, height, deg):
        """Box centred at (cx, cz) in XZ, rotated about Y by deg, spanning y0..y1."""
        import math
        a = math.radians(deg)
        obb = adsk.core.OrientedBoundingBox3D.create(
            P(cx, (y0 + y1) / 2, cz), V(math.cos(a), 0, math.sin(a)), V(0, 1, 0),
            length / 10, (y1 - y0) / 10, height / 10)
        return self.t.createBox(obb)

    def cyl(self, x, y, z0, z1, d0, d1=None):
        return self.t.createCylinderOrCone(P(x, y, z0), d0 / 20, P(x, y, z1), (d1 or d0) / 20)

    def ycyl(self, x, z, y0, y1, d):
        return self.t.createCylinderOrCone(P(x, y0, z), d / 20, P(x, y1, z), d / 20)

    def stadium(self, x0, x1, z0, z1, y0, y1, grow=0.0):
        """Rounded-end slot in the XZ plane (like a USB-C face), grown by grow, spanning y0..y1."""
        x0, x1, z0, z1 = x0 - grow, x1 + grow, z0 - grow, z1 + grow
        r = (z1 - z0) / 2
        zc = (z0 + z1) / 2
        return self.join(self.box(x0 + r, x1 - r, y0, y1, z0, z1),
                         self.ycyl(x0 + r, zc, y0, y1, 2 * r), self.ycyl(x1 - r, zc, y0, y1, 2 * r))

    def copy(self, b):
        return self.t.copy(b)

    def join(self, a, *bs):
        for b in bs:
            self.t.booleanOperation(a, b, adsk.fusion.BooleanTypes.UnionBooleanType)
        return a

    def cut(self, a, *bs):
        for b in bs:
            self.t.booleanOperation(a, b, adsk.fusion.BooleanTypes.DifferenceBooleanType)
        return a

    def meet(self, a, b):
        self.t.booleanOperation(a, b, adsk.fusion.BooleanTypes.IntersectionBooleanType)
        return a


def place(occ, xa, ya, o):
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(P(*o), V(*xa), V(*ya), V(0, 0, 1))
    occ.transform2 = m


def world_box(body):
    bb = body.boundingBox
    return [bb.minPoint.x * 10, bb.maxPoint.x * 10, bb.minPoint.y * 10, bb.maxPoint.y * 10,
            bb.minPoint.z * 10, bb.maxPoint.z * 10]


def new_part(root, name, bodies, color=None, opacity=None):
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = name
    for b in bodies:
        body = occ.component.bRepBodies.add(b)
        if color:
            body.appearance = color
    if opacity is not None:
        occ.opacity = opacity
    return occ


def frame(origin, xa, ya):
    """Returns a placement matrix; Z follows from X and Y, so (1,0,0),(0,-1,0) flips it."""
    xv, yv = V(*xa), V(*ya)
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(P(*origin), xv, yv, xv.crossProduct(yv))
    return m


# Generic M2 x 3 x 3.2 knurled brass insert, local Z 0 at the lead-in end.
INSERT_OD, INSERT_L = 3.2, 3.0
INSERT_BANDS = ((0.5, 1.35, 30), (1.75, 2.8, -30))   # Z0, Z1, knurl twist in degrees
INSERT_TEETH = 18


def heat_set_insert(app, design, root, k):
    """Models one knurled brass insert with a modelled M2x0.4 thread; returns its occurrence."""
    import math
    r = INSERT_OD / 2
    body = k.join(k.cyl(0, 0, 0, 0.5, 2.7, 2.95),                  # lead-in taper
                  k.cyl(0, 0, 0.5, 1.35, INSERT_OD),
                  k.cyl(0, 0, 1.35, 1.75, 2.6),                    # groove that locks into the plastic
                  k.cyl(0, 0, 1.75, 2.8, INSERT_OD),
                  k.cyl(0, 0, 2.8, INSERT_L, INSERT_OD, 2.9))      # top chamfer
    # Straight-sided V grooves, tilted so the two bands twist opposite ways like a diamond knurl.
    side, depth = 0.4, 0.15
    centre_r = r - depth + side / math.sqrt(2)
    for z0, z1, twist in INSERT_BANDS:
        t = math.radians(twist)
        for i in range(INSERT_TEETH):
            a = 2 * math.pi * i / INSERT_TEETH
            rad = V(math.cos(a), math.sin(a), 0)
            tan = V(-math.sin(a), math.cos(a), 0)
            axis = V(tan.x * math.sin(t), tan.y * math.sin(t), math.cos(t))
            w = axis.crossProduct(rad)
            width = V((rad.x + w.x) / math.sqrt(2), (rad.y + w.y) / math.sqrt(2), (rad.z + w.z) / math.sqrt(2))
            obb = adsk.core.OrientedBoundingBox3D.create(
                P(centre_r * rad.x, centre_r * rad.y, (z0 + z1) / 2), axis, width,
                (z1 - z0) / math.cos(t) / 10 + 0.02, side / 10, side / 10)
            k.cut(body, k.t.createBox(obb))
    k.cut(body, k.cyl(0, 0, -1, INSERT_L + 1, 1.6),                 # tap drill for M2x0.4
          k.cyl(0, 0, -0.01, 0.25, 2.1, 1.6), k.cyl(0, 0, INSERT_L - 0.25, INSERT_L + 0.01, 1.6, 2.1))

    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = 'Brass heat-set insert M2 x 3 x 3.2'
    comp.bRepBodies.add(body)
    b = comp.bRepBodies.item(0)
    b.name = 'Insert'

    bore = None
    for f in b.faces:
        g = f.geometry
        if isinstance(g, adsk.core.Cylinder) and abs(g.radius - 0.08) < 1e-4:
            bore = f
    tf = comp.features.threadFeatures
    info = tf.createThreadInfo(True, 'ISO Metric profile', 'M2x0.4', '6H')
    ti = tf.createInput(bore, info)
    ti.isModeled = True
    ti.isFullLength = True
    tf.add(ti)

    mats = app.materialLibraries.itemByName('Fusion Material Library')
    brass = design.materials.itemByName('Brass') or design.materials.addByCopy(mats.materials.itemByName('Brass'), 'Brass')
    looks = app.materialLibraries.itemByName('Fusion Appearance Library')
    shine = design.appearances.itemByName('Brass - Polished') or \
        design.appearances.addByCopy(looks.appearances.itemByName('Brass - Polished'), 'Brass - Polished')
    b = comp.bRepBodies.item(0)
    b.material = brass
    b.appearance = shine
    return occ


# Steel M2 countersunk hex socket screw (ISO 10642 form): 90 degree head, 4.0 mm across.
SCREW_HEAD_D, SCREW_LAND, SCREW_HEX = 4.0, 0.2, 1.3


# Board pads, housing XY at the pad centre: S, G, B-, B+ (KiCad J1-J4, carrier y 30.2).
PAD_X = 7.1
PAD_Y = {'S': -2.6, 'G': -4.7, 'B-': -6.8, 'B+': -8.9}
FOOT_PAD = {'S': (2.4, 1.27), 'G': (2.4, -1.27)}   # foot S and G pads, top face
CELL_MASS_G = 7.5       # typical 350 mAh 602040 with its protection board


def library(app, design, kind, name):
    """Returns a material or appearance by name, copied into the design on first use."""
    pool = design.materials if kind == 'material' else design.appearances
    found = pool.itemByName(name)
    if found:
        return found
    lib = app.materialLibraries.itemByName('Fusion Material Library' if kind == 'material' else 'Fusion Appearance Library')
    src = lib.materials.itemByName(name) if kind == 'material' else lib.appearances.itemByName(name)
    return pool.addByCopy(src, name)


def smooth(pts, step=0.35):
    """Samples a Catmull-Rom curve through pts (mm) about every step mm."""
    import math
    ext = [pts[0]] + list(pts) + [pts[-1]]
    out = [pts[0]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        n = max(1, int(math.dist(p1, p2) / step))
        for s in range(1, n + 1):
            t = s / n
            out.append(tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                                    + (-a + 3 * b - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def wire(app, design, comp, k, pts, d, colour):
    """Builds a round wire of diameter d along a smooth curve through pts (mm).

    Short cylinders with spheres at the joints; Fusion's pipe feature on a 3D spline crashed it.
    """
    path = smooth(pts)
    body = k.t.createSphere(P(*path[0]), d / 20)
    for a, b in zip(path, path[1:]):
        k.join(body, k.t.createCylinderOrCone(P(*a), d / 20, P(*b), d / 20), k.t.createSphere(P(*b), d / 20))
    body = comp.bRepBodies.add(body)
    body.material = library(app, design, 'material', 'Rubber, Silicone')
    body.appearance = library(app, design, 'appearance', colour)
    return body


def solder(app, design, comp, k, x, y, z, length):
    """A flattened solder fillet over a wire end lying along X on a pad whose top is at z."""
    blob = k.join(k.cyl(x - length / 2, y, z, z + 0.45, 1.5, 1.2),
                  k.cyl(x - length / 2 + 0.3, y, z, z + 0.45, 1.5, 1.2))
    k.join(blob, k.box(x - length / 2, x + length / 2 - 0.4, y - 0.75, y + 0.75, z, z + 0.25))
    body = comp.bRepBodies.add(blob)
    body.name = 'Solder'
    body.material = library(app, design, 'material', 'Tin-Aluminium-Copper (Sn-Ag-Cu)')
    body.appearance = library(app, design, 'appearance', 'Silver - Satin')


def lipo_cell(app, design, root, k):
    """Models a 602040 pouch cell: cup, folded side seals, top seal, taped protection board, leads."""
    x0, x1, y0, y1, z0, z1 = CELL
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = 'LiPo cell 602040'
    head = x0 + 3.9                         # protection board zone at the lead end

    pouch = comp.bRepBodies.add(k.box(head, x1, y0 + 0.7, y1 - 0.7, z0, z1))
    pouch.name = 'Pouch'
    fil = comp.features.filletFeatures
    fi = fil.createInput()
    edges = adsk.core.ObjectCollection.create()
    for e in pouch.edges:
        edges.add(e)
    fi.edgeSetInputs.addConstantRadiusEdgeSet(edges, adsk.core.ValueInput.createByReal(0.09), True)
    fil.add(fi)
    pouch = comp.bRepBodies.itemByName('Pouch')

    foil = library(app, design, 'appearance', 'Aluminum - Satin')
    parts = []
    for side in (-1, 1):                    # side seals, folded up against the cup
        yy = y1 - 0.45 if side > 0 else y0 + 0.2
        parts.append(('Side seal', k.box(head + 0.3, x1 - 0.5, yy, yy + 0.25, z0 + 0.2, z1 - 1.4)))
    parts.append(('Top seal', k.box(head - 0.6, head + 0.2, y0 + 0.3, y1 - 0.3, z0 + 0.2, z0 + 0.5)))
    for name, b in parts:
        body = comp.bRepBodies.add(b)
        body.name = name
        body.appearance = foil

    # Protection board folded onto the top seal and wrapped in polyimide tape.
    wrap = comp.bRepBodies.add(k.box(x0, head - 0.1, y0 + 1.4, y1 - 1.4, z0 + 0.6, z1 - 1.0))
    wrap.name = 'Protection board in polyimide tape'
    wrap.material = library(app, design, 'material', 'Polymide (Kapton)')
    wrap.appearance = library(app, design, 'appearance', 'Polymide (Kapton)')

    # Leads leave the board's rear face, drop back to the wire gap, rise behind the main board
    # and lie forward onto their pads.
    zc = (z0 + z1) / 2
    for name, ly, colour in (('B+', -7.6, 'Plastic - Glossy (Red)'), ('B-', -6.0, 'Plastic - Glossy (Black)')):
        py = PAD_Y[name]
        pts = [(x0 + 1.0, ly, zc), (x0 - 0.3, ly, zc), (3.6, (ly + py) / 2, zc + 0.2), (2.3, py, zc + 1.6),
               (2.2, py, 13.2), (2.6, py, 14.9), (3.6, py, 15.25), (5.0, py, 15.15), (PAD_X + 0.9, py, 15.1)]
        wire(app, design, comp, k, pts, 1.0, colour).name = f'Lead {name}'
        solder(app, design, comp, k, PAD_X, py, BOARD_BOT + 1.6, 2.4)
    return occ


def set_cell_mass(app, design):
    """Gives the cell's pouch a bulk density so the cell, without its leads, weighs CELL_MASS_G."""
    comp = design.allComponents.itemByName('LiPo cell 602040')
    pouch = comp.bRepBodies.itemByName('Pouch')
    wrap = comp.bRepBodies.itemByName('Protection board in polyimide tape')
    # Pouch density chosen so the whole cell weighs what a typical 602040 does.
    mat = design.materials.itemByName('LiPo cell, bulk')
    if not mat:
        mat = design.materials.addByCopy(
            app.materialLibraries.itemByName('Fusion Material Library').materials.itemByName('Aluminum'),
            'LiPo cell, bulk')
    other = wrap.volume * 1.42                       # grams, polyimide-wrapped board
    mat.materialProperties.itemById('structural_Density').value = (CELL_MASS_G - other) / pouch.volume * 1000
    pouch.material = mat
    for b in comp.bRepBodies:
        if b.name in ('Side seal', 'Top seal'):
            b.material = mat



def foot_wires(app, design, root, k):
    """Models the foot's S and G wires, from the foot pads up the wire passage to the board pads."""
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = 'Foot wires, 30 AWG silicone'
    for name, colour in (('S', 'Plastic - Glossy (Yellow)'), ('G', 'Plastic - Glossy (Black)')):
        fx, fy = FOOT_PAD[name]
        py = PAD_Y[name]
        pts = [(fx + 1.1, fy, 0.4), (fx, fy, 0.42), (1.75, fy, 1.4), (1.75, fy * 0.6 + py * 0.1, 5.5),
               (1.9, (fy + py) / 2, 9.5), (2.05, py, 12.8), (2.5, py, 14.9), (3.6, py, 15.2),
               (5.0, py, 15.1), (PAD_X + 0.9, py, 15.05)]
        wire(app, design, comp, k, pts, 0.8, colour).name = f'Wire {name}'
        solder(app, design, comp, k, fx + 0.4, fy, 0.0, 1.6)
        solder(app, design, comp, k, PAD_X, py, BOARD_BOT + 1.6, 2.4)
    return occ


def countersunk_screw(app, design, root, k, length):
    """Models one black-oxide M2 countersunk screw with a modelled thread; returns its occurrence."""
    import math
    head = SCREW_LAND + (SCREW_HEAD_D - 2.0) / 2           # land plus the 90 degree cone
    body = k.join(k.cyl(0, 0, 0, SCREW_LAND, SCREW_HEAD_D),
                  k.cyl(0, 0, SCREW_LAND, head, SCREW_HEAD_D, 2.0),
                  k.cyl(0, 0, head, length - 0.2, 2.0),
                  k.cyl(0, 0, length - 0.2, length, 2.0, 1.6))   # lead-in chamfer on the tip
    # Hex socket: three slabs 60 degrees apart meet in a hexagon, with a cone at the bottom.
    hexa = None
    for i in range(3):
        a = math.radians(60 * i)
        obb = adsk.core.OrientedBoundingBox3D.create(
            P(0, 0, 0.4), V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0),
            0.3, SCREW_HEX / 10, 0.1)
        slab = k.t.createBox(obb)
        hexa = slab if hexa is None else k.meet(hexa, slab)
    k.cut(body, hexa, k.cyl(0, 0, 0.8, 1.15, SCREW_HEX * 1.15, 0.2))

    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = f'Steel M2 x {length:g} countersunk hex socket screw'
    comp.bRepBodies.add(body)
    b = comp.bRepBodies.item(0)
    b.name = 'Screw'
    shank = None
    for f in b.faces:
        g = f.geometry
        if isinstance(g, adsk.core.Cylinder) and abs(g.radius - 0.1) < 1e-4:
            shank = f
    tf = comp.features.threadFeatures
    ti = tf.createInput(shank, tf.createThreadInfo(False, 'ISO Metric profile', 'M2x0.4', '6g'))
    ti.isModeled = True
    ti.isFullLength = True
    tf.add(ti)

    mats = app.materialLibraries.itemByName('Fusion Material Library')
    steel = design.materials.itemByName('Steel, Alloy') or \
        design.materials.addByCopy(mats.materials.itemByName('Steel, Alloy'), 'Steel, Alloy')
    looks = app.materialLibraries.itemByName('Fusion Appearance Library')
    black = design.appearances.itemByName('Coating - Black Oxide') or \
        design.appearances.addByCopy(looks.appearances.itemByName('Coating - Black Oxide'), 'Coating - Black Oxide')
    b = comp.bRepBodies.item(0)
    b.material = steel
    b.appearance = black
    return occ


# Section analyses: (name, base plane, offset in mm along housing X, Y or Z). The first one starts on.
SECTIONS = [
    ('Lengthwise, centreline (Y 0)', 'y', 0.0),
    ('Lengthwise, foot screws and G wire (Y -4.6)', 'y', -4.6),
    ('Lengthwise, slide switch and USB-C (Y 9.0)', 'y', 9.0),
    ('Across, rear wire gap (X 2.2)', 'x', 2.2),
    ('Across, rear foot screws (X 5.0)', 'x', 5.0),
    ('Across, spring pin and slide switch (X 11.5)', 'x', 11.5),
    ('Across, USB-C (X 27.3)', 'x', 27.3),
    ('Across, nose screw (X 50.0)', 'x', 50.0),
    ('Plan, cell and leads (Z 9.7)', 'z', 9.7),
    ('Plan, above the board (Z 15.2)', 'z', 15.2),
]


def add_sections(design):
    """Adds the named section analyses; switch between them with the light bulbs under Analysis."""
    root = design.rootComponent
    planes = {'x': root.yZConstructionPlane, 'y': root.xZConstructionPlane, 'z': root.xYConstructionPlane}
    axis = {'x': 0, 'y': 1, 'z': 2}
    sa = design.analyses.sectionAnalyses
    for i, (name, a, off) in enumerate(SECTIONS):
        n = planes[a].geometry.normal.asArray()[axis[a]]   # the XZ plane's normal may point along -Y
        si = sa.createInput(planes[a], off / 10 * (1 if n > 0 else -1))
        si.isHatchShown = True
        sec = sa.add(si)
        sec.name = name
    # Adding a section switches the others off, so set visibility once they all exist.
    for i in range(sa.count):
        sa.item(i).isLightBulbOn = i == 0


def finish(app, design, comp, body, name, material, appearance):
    """Adds a temporary body to comp with a name, material and appearance from Fusion's libraries."""
    b = comp.bRepBodies.add(body)
    b.name = name
    b.material = library(app, design, 'material', material)
    b.appearance = library(app, design, 'appearance', appearance)
    return b


def spring_pin(app, design, root, k):
    """Models the Mill-Max 0926-1-15-20-75-14-11-0 spring pin, mounted upside down in the foot.

    Outside sizes are from the Mill-Max data sheet. The pin hangs from its flange on the foot's
    top face, plunger down through the 1.70 mm hole, tail up into the base's pocket, plunger free.
    The data sheet gives no inside sizes, so the bore, piston and spring are drawn to suit.
    """
    x, y = PIN_X, 0.0
    shell = k.join(k.cyl(x, y, 0.254, 1.932, 1.778),                 # tail, .070 dia
                   k.cyl(x, y, 1.932, 2.032, 1.778, 1.578),          # tail end chamfer
                   k.cyl(x, y, 0.0, 0.254, 2.159),                   # flange, .085 dia x .010
                   k.cyl(x, y, -0.254, 0.0, 1.626),                  # collar, .064 dia
                   k.cyl(x, y, -1.55, -0.254, 1.499))                # barrel, .059 dia
    k.cut(shell, k.cyl(x, y, -1.6, -1.35, 1.12),                      # crimped mouth
          k.cyl(x, y, -1.35, 1.8, 1.25))                              # bore
    tip_r = 0.5335                                                     # plunger .042 dia, round end
    tip_z = -3.175 + tip_r                                             # .125 below the flange at rest
    plunger = k.join(k.cyl(x, y, tip_z, -0.9, 2 * tip_r),
                     k.cyl(x, y, -1.3, -0.9, 1.2),                    # piston, held by the crimp
                     k.t.createSphere(P(x, y, tip_z), tip_r / 10))
    spring = None
    for i in range(12):
        zc = -0.825 + i * 0.2318                                      # one coil turn per ring
        ring = k.cut(k.cyl(x, y, zc - 0.075, zc + 0.075, 1.15), k.cyl(x, y, zc - 0.1, zc + 0.1, 0.85))
        spring = ring if spring is None else k.join(spring, ring)
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = 'Spring pin Mill-Max 0926-1-15-20-75-14-11-0'
    # Brass 360 shell and plunger with 20 uin gold over nickel; beryllium copper spring with 10 uin gold.
    finish(app, design, comp, shell, 'Shell', 'Brass', 'Gold - Polished')
    finish(app, design, comp, plunger, 'Plunger', 'Brass', 'Gold - Polished')
    finish(app, design, comp, spring, 'Spring', 'Copper, Alloy', 'Gold - Polished')
    return occ


# SHOU HAN MSK12C02 centre in the housing frame, from SW1 at (101.85, 126, -90 deg) on the carrier.
SW_X, SW_Y = 11.325, 8.65


def slide_switch(app, design, root, k):
    """Models the SHOU HAN MSK12C02 slide switch from its data sheet, actuator toward +Y.

    Body 6.7 x 2.8 x 1.4, tabs 8.0 across, actuator 1.3 wide, 1.0 high and 1.45 proud with
    1.6 mm travel, terminals 1, 2 and 3 on 1.5 and 3.0 mm spacing, two 0.75 mm posts 3.0 apart.
    The actuator is drawn at the -X end of its travel, the end SWITCH_ACT starts at.
    """
    z = SPLIT
    x0, x1 = SW_X - 3.35, SW_X + 3.35
    y0, y1 = SW_Y - 1.4, SW_Y + 1.4
    a0 = SWITCH_ACT[0]
    base = k.box(x0 + 0.2, x1 - 0.2, y0, y1, z, z + 1.2)
    k.cut(base, k.box(SWITCH_ACT[0], SWITCH_ACT[1], y1 - 0.45, y1 + 0.1, z + 0.2, z + 1.2))   # actuator slot
    for px in (SW_X - 1.5, SW_X + 1.5):                                # locating posts, 0.55 below
        k.join(base, k.cyl(px, SW_Y, z - 0.4, z + 0.1, 0.75), k.cyl(px, SW_Y, z - 0.55, z - 0.4, 0.45, 0.75))
    cover = k.join(k.box(x0, x1, y0, y1, z + 1.2, z + 1.4),            # 0.2 cover plate
                   k.box(x0, x0 + 0.2, y0, y1, z, z + 1.2),
                   k.box(x1 - 0.2, x1, y0, y1, z, z + 1.2))
    for ty in (SW_Y - 1.1, SW_Y + 1.1):                                # four gull-wing tabs, 8.0 across
        for ex, sx in ((x0, -1), (x1, 1)):
            k.join(cover, k.box(min(ex, ex + sx * 0.425), max(ex, ex + sx * 0.425), ty - 0.225, ty + 0.225, z, z + 0.15),
                   k.cyl(ex + sx * 0.425, ty, z, z + 0.15, 0.45))
    legs = None                                                        # terminals 1, 2, 3, 1.0 out
    for lx in (SW_X + 2.25, SW_X - 0.75, SW_X - 2.25):
        leg = k.join(k.box(lx - 0.2, lx + 0.2, y0 - 1.0, y0, z, z + 0.15),
                     k.box(lx - 0.2, lx + 0.2, y0 - 0.15, y0, z, z + 0.6))
        legs = leg if legs is None else k.join(legs, leg)
    actuator = k.box(a0, a0 + 1.3, y1 - 0.45, y1 + 1.45, z + 0.2, z + 1.2)
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    comp = occ.component
    comp.name = 'Slide switch SHOU HAN MSK12C02'
    finish(app, design, comp, base, 'Base, black LCP', 'LCP Plastic', 'Plastic - Matte (Black)')
    finish(app, design, comp, cover, 'Cover, nickel-plated phosphor bronze', 'Bronze', 'Nickel - Satin')
    finish(app, design, comp, legs, 'Terminals, silver-plated phosphor bronze', 'Bronze', 'Silver - Satin')
    finish(app, design, comp, actuator, 'Actuator, white nylon', 'Nylon 6/6', 'Nylon 6-6 (White)')
    return occ


def outer_shell(root):
    """Builds the outer capsule as a filleted solid; returns that body."""
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.isComputeDeferred = True
    L, A = sk.sketchCurves.sketchLines, sk.sketchCurves.sketchArcs
    r = 3.0
    L.addByTwoPoints(P(0, -HALF_W + r, 0), P(0, HALF_W - r, 0))
    A.addByCenterStartSweep(P(r, HALF_W - r, 0), P(0, HALF_W - r, 0), -3.14159265 / 2)
    L.addByTwoPoints(P(r, HALF_W, 0), P(NOSE_C, HALF_W, 0))
    A.addByCenterStartSweep(P(r, -HALF_W + r, 0), P(0, -HALF_W + r, 0), 3.14159265 / 2)
    L.addByTwoPoints(P(r, -HALF_W, 0), P(NOSE_C, -HALF_W, 0))
    sk.sketchCurves.sketchEllipses.add(P(NOSE_C, 0, 0), P(NOSE_C, HALF_W, 0), P(NOSE_C + NOSE_A, 0, 0))
    sk.isComputeDeferred = False
    profs = adsk.core.ObjectCollection.create()
    for p in sk.profiles:
        profs.add(p)
    ext = root.features.extrudeFeatures
    ei = ext.createInput(profs, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    ei.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(adsk.core.ValueInput.createByReal(TOP / 10)),
                        adsk.fusion.ExtentDirections.PositiveExtentDirection)
    body = ext.add(ei).bodies.item(0)
    if body.boundingBox.maxPoint.x * 10 < NOSE_C + NOSE_A - 0.5:
        raise RuntimeError('nose profile missing')

    # Side elevation: flat top that rolls down toward the nose, flat underside that sweeps up.
    sk2 = root.sketches.add(root.xZConstructionPlane)
    sk2.isComputeDeferred = True
    m = lambda x, z: sk2.modelToSketchSpace(P(x, 0, z))
    L2, A2 = sk2.sketchCurves.sketchLines, sk2.sketchCurves.sketchArcs
    pts_bot = [(-2, NECK_TOP), (44, NECK_TOP)]
    L2.addByTwoPoints(m(-2, NECK_TOP), m(44, NECK_TOP))
    A2.addByThreePoints(m(44, NECK_TOP), m(50.5, 4.36), m(57, 7.15))
    L2.addByTwoPoints(m(57, 7.15), m(57, 17.40))
    A2.addByThreePoints(m(57, 17.40), m(46.5, TOP - 0.93), m(36, TOP))
    L2.addByTwoPoints(m(36, TOP), m(-2, TOP))
    L2.addByTwoPoints(m(-2, TOP), m(-2, NECK_TOP))
    sk2.isComputeDeferred = False
    ei2 = ext.createInput(sk2.profiles.item(0), adsk.fusion.FeatureOperations.IntersectFeatureOperation)
    ei2.setSymmetricExtent(adsk.core.ValueInput.createByReal(3.0), True)
    ei2.participantBodies = [body]
    ext.add(ei2)
    body = root.bRepBodies.item(root.bRepBodies.count - 1)

    # Fillet: 2.5 mm round the top, 1 mm round the underside, skip tangent seams.
    top_edges = adsk.core.ObjectCollection.create()
    bot_edges = adsk.core.ObjectCollection.create()
    for e in body.edges:
        f1, f2 = e.faces.item(0), e.faces.item(1)
        pt = e.pointOnEdge
        _, n1 = f1.evaluator.getNormalAtPoint(pt)
        _, n2 = f2.evaluator.getNormalAtPoint(pt)
        if n1.angleTo(n2) < 0.17:
            continue
        if n1.z < -0.5 or n2.z < -0.5:
            bot_edges.add(e)
        elif n1.z > 0.3 or n2.z > 0.3:
            top_edges.add(e)
    fil = root.features.filletFeatures
    fi = fil.createInput()
    fi.edgeSetInputs.addConstantRadiusEdgeSet(top_edges, adsk.core.ValueInput.createByReal(0.25), True)
    fi.edgeSetInputs.addConstantRadiusEdgeSet(bot_edges, adsk.core.ValueInput.createByReal(0.10), True)
    fil.add(fi)
    return root.bRepBodies.item(root.bRepBodies.count - 1)


def run(_context: str):
    app = adsk.core.Application.get()
    old = [d for d in app.documents if d.attributes.itemByName('cameragps', 'housing')]
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    doc.attributes.add('cameragps', 'housing', '1')
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.DirectDesignType
    root = design.rootComponent
    k = Kit()

    # Boards, placed in the housing frame. KiCad's STEP puts board coordinates in mm with Y flipped.
    im = app.importManager
    for f in (HERE + 'hotshoe-foot.step', HERE + 'main-board.step', XIAO_STEP):
        im.importToTarget(im.createSTEPImportOptions(f), root)
    for occ in list(root.occurrences):
        n = occ.component.name
        occ.isGroundToParent = False
        if n.startswith('hotshoe'):
            occ.component.name = 'Hotshoe foot'
            place(occ, (0, -1, 0), (1, 0, 0), (120, 109.1, -1.6))
        elif n.startswith('main-board'):
            occ.component.name = 'Main board'
            place(occ, (0, -1, 0), (1, 0, 0), (137.325, 110.5, BOARD_BOT))
        else:
            occ.component.name = 'Seeed XIAO ESP32-C6'
            # Seeed's board sits rotated 180 degrees on the carrier; this maps its pads onto ours.
            place(occ, (0, 1, 0), (-1, 0, 0), (-45.5335, -108.398, SPLIT))

    usb = None
    keep_out = []   # component boxes the lid ribs must clear
    for o in root.allOccurrences:
        for b in o.bRepBodies:
            wb = world_box(b)
            if o.component.name.startswith('USB_C'):
                usb = wb if usb is None else [min(usb[0], wb[0]), max(usb[1], wb[1]), min(usb[2], wb[2]),
                                              max(usb[3], wb[3]), min(usb[4], wb[4]), max(usb[5], wb[5])]
            if o.component.name != 'main-board_PCB' and wb[5] > SPLIT - 0.01 and wb[4] > -1.0:
                keep_out.append(wb)

    # The receptacle's face outline, from a thin slice just behind its front edge.
    face = None
    for o in root.allOccurrences:
        if o.component.name.startswith('USB_C'):
            for b in o.bRepBodies:
                x = k.copy(b)
                if k.t.booleanOperation(x, k.box(usb[0] - 1, usb[1] + 1, 11.6, 11.85, 10, 25),
                                        adsk.fusion.BooleanTypes.IntersectionBooleanType) and x.volume > 0:
                    wb = [v * 10 for v in (x.boundingBox.minPoint.x, x.boundingBox.maxPoint.x,
                                           x.boundingBox.minPoint.z, x.boundingBox.maxPoint.z)]
                    face = wb if face is None else [min(face[0], wb[0]), max(face[1], wb[1]),
                                                     min(face[2], wb[2]), max(face[3], wb[3])]
    fx0, fx1, fz0, fz1 = face
    fzc = (fz0 + fz1) / 2

    # Outer capsule, then a 1.3 mm shell.
    outer = outer_shell(root)
    solid = k.copy(outer)
    sh = root.features.shellFeatures
    si = sh.createInput(adsk.core.ObjectCollection.createWithArray([outer]), False)
    si.insideThickness = adsk.core.ValueInput.createByReal(WALL / 10)
    sh.add(si)
    shell = k.copy(root.bRepBodies.item(root.bRepBodies.count - 1))
    for b in list(root.bRepBodies):
        b.deleteMe()
    for s in list(root.sketches):
        s.deleteMe()

    def inside(b):
        return k.meet(b, k.copy(solid))

    # ---- Base ---------------------------------------------------------------------------
    base = k.meet(k.copy(shell), k.box(-5, 70, -20, 20, -5, SPLIT))
    k.join(base,
           inside(k.box(-1, 70, -20, 20, 0, FLOOR_TOP)),                 # solid floor
           k.box(0, 19.5, -5.9, 5.9, 0, NECK_TOP + 0.5),                 # neck between the rails
           inside(k.box(45.9, 70, -20, 20, 0, BOARD_BOT)),               # nose block, front board rest
           k.box(2.9, 5.4, 3.3, 10.7, FLOOR_TOP - 0.1, BOARD_BOT),       # rear-left board rest, cell stop
           k.box(2.9, 5.4, -10.7, -9.9, FLOOR_TOP - 0.1, BOARD_BOT),     # rear-right board rest
           k.box(WALL - 0.1, 1.7, 3.3, 9.7, FLOOR_TOP - 0.1, SPLIT),     # thickens the rear wall at the hook
           # Fills the lid's USB-C notch up to the receptacle, hiding the XIAO's edge.
           k.cut(inside(k.box(fx0 - 0.05, fx1 + 0.05, HALF_W - WALL, 13, SPLIT - 0.1, fzc)),
                 k.stadium(fx0, fx1, fz0, fz1, 0, 14, 0.2)))
    for x, y in FOOT_SCREWS:
        k.cut(base, k.cyl(x, y, FLOOR_TOP - 3.0, FLOOR_TOP + 1, 3.0),    # insert pilot, kept above the neck
              k.cyl(x, y, -1, FLOOR_TOP, 2.3))                            # screw clearance
    k.cut(base,
          k.cyl(PIN_X, 0, -1, 2.6, 3.6),                                  # spring pin tail and flange
          k.box(1.0, 4.4, -2.9, 2.9, -1, FLOOR_TOP + 1),                  # foot wire joints and passage
          k.box(0.9, 1.75, 3.3, 9.7, 11.8, 13.2),                         # hook slot
          k.cyl(*NOSE_SCREW, -1, NOSE_HEAD_Z + SCREW_LAND, 4.2),          # nose screw head counterbore
          k.cyl(*NOSE_SCREW, NOSE_HEAD_Z + SCREW_LAND, NOSE_HEAD_Z + SCREW_LAND + 1.05, 4.2, 2.1),  # 90 deg
          k.cyl(*NOSE_SCREW, NOSE_HEAD_Z, SPLIT + 1, 2.3))

    # ---- Lid ----------------------------------------------------------------------------
    lid = k.meet(k.copy(shell), k.box(-5, 70, -20, 20, SPLIT, 30))
    ribs = k.join(k.box(3.1, 46.7, 9.75, 10.7, SPLIT, 30),
                  k.box(9.5, 46.7, -10.7, -9.75, SPLIT, 30),
                  k.box(45.9, 46.7, -10.7, 10.7, SPLIT, 30))
    for wb in keep_out:
        k.cut(ribs, k.box(wb[0] - 0.3, wb[1] + 0.3, wb[2] - 0.3, wb[3] + 0.3, SPLIT - 1, wb[5] + 0.3))
    k.cut(ribs, k.box(7.0, 15.65, 7.0, 12, SPLIT - 1, 16.4))              # slide switch, tabs 8.0 across
    k.join(lid, inside(ribs),
           inside(k.cyl(*NOSE_SCREW, SPLIT, 30, 5.2)),                    # nose insert boss
           k.box(1.75, 2.7, 3.5, 9.5, 12.0, SPLIT + 0.1),                 # hook tongue
           k.box(1.0, 1.75, 3.5, 9.5, 12.0, 12.9))                        # hook lip
    k.cut(lid,
          k.cyl(*NOSE_SCREW, SPLIT - 1, SPLIT + 3.4, 3.0),                # nose insert pilot
          k.box(fx0 - 0.12, fx1 + 0.12, HALF_W - 3, 14, SPLIT - 1, fzc),  # USB-C notch, closed by the base
          k.stadium(fx0, fx1, fz0, fz1, HALF_W - 3, 14, 0.12),
          k.box(SWITCH_ACT[0] - 0.3, SWITCH_ACT[1] + 0.3, HALF_W - 3, 14, SPLIT - 1, 16.3),
          k.box(-1, WALL + 0.5, 0.35, 3.65, 16.45, 18.75))                # light pipe exit
    # Thumb dish round the switch so the actuator stands proud of the wall.
    dish = k.join(k.ycyl(SWITCH_ACT[0], 15.3, HALF_W - 0.9, 14, 3.4),
                  k.ycyl(SWITCH_ACT[1], 15.3, HALF_W - 0.9, 14, 3.4),
                  k.box(SWITCH_ACT[0], SWITCH_ACT[1], HALF_W - 0.9, 14, 13.6, 17.0))
    k.cut(lid, k.copy(dish))
    k.cut(base, dish)

    # ---- Parts ----------------------------------------------------------------------------
    lib = app.materialLibraries.itemByName('Fusion Appearance Library')
    def look(name):
        a = design.appearances.itemByName(name)
        return a or design.appearances.addByCopy(lib.appearances.itemByName(name), name)
    abs_look = look('Plastic - Matte (Black)') if lib.appearances.itemByName('Plastic - Matte (Black)') else None

    new_part(root, 'Housing base', [base], abs_look)
    new_part(root, 'Housing lid', [lid], abs_look, 0.35)

    pipe = k.join(k.box(0, 4.4, 0.5, 3.5, 16.6, 18.6), k.box(4.4, 7.4, 0.5, 3.5, 16.4, 19.7))
    k.cut(pipe, k.rbox(7.4, 19.7, 0, 4, 6, 3, 45))                        # 45 degree mirror face
    new_part(root, 'Light pipe', [pipe])

    lipo_cell(app, design, root, k)
    foot_wires(app, design, root, k)
    slide_switch(app, design, root, k)
    spring_pin(app, design, root, k)
    # Inserts go in lead-in first: downward into the base floor, upward into the lid's nose boss.
    insert = heat_set_insert(app, design, root, k)
    # Moving the modelling occurrence in direct mode would drag the component's geometry with it,
    # so every placed insert is a fresh occurrence and the modelling one is removed.
    for x, y in FOOT_SCREWS:
        root.occurrences.addExistingComponent(insert.component, frame((x, y, FLOOR_TOP - 3.0), (1, 0, 0), (0, 1, 0)))
    root.occurrences.addExistingComponent(insert.component, frame((*NOSE_SCREW, SPLIT + 3.0), (1, 0, 0), (0, -1, 0)))
    insert.deleteMe()
    # Screws point up: the foot ones from the foot's underside, the nose one from the nose underside.
    up = ((1, 0, 0), (0, 1, 0))
    foot = countersunk_screw(app, design, root, k, 8.0)
    for x, y in FOOT_SCREWS:
        root.occurrences.addExistingComponent(foot.component, frame((x, y, -1.6), *up))
    foot.deleteMe()
    nose = countersunk_screw(app, design, root, k, 12.0)
    root.occurrences.addExistingComponent(nose.component, frame((*NOSE_SCREW, NOSE_HEAD_Z), *up))
    nose.deleteMe()

    set_cell_mass(app, design)
    add_sections(design)
    for d in old:
        d.close(False)
    vp = app.activeViewport
    cam = vp.camera
    cam.viewOrientation = adsk.core.ViewOrientations.IsoTopLeftViewOrientation
    cam.isFitView = True
    vp.camera = cam
    print('usb', [round(v, 2) for v in usb])
    for o in root.occurrences:
        print(o.component.name, [round(v, 2) for v in world_box(o)])
