"""Reports overlaps between the housing parts and everything they hold, in mm^3.

Run it in Fusion after build_housing.py. Inserts and screws are meant to sit in their holes,
so they are checked against the parts they must clear rather than the ones they thread into.
"""

import adsk.core
import adsk.fusion

SHELLS = ['Housing base', 'Housing lid', 'Light pipe']
CONTENTS = ['Hotshoe foot', 'Main board', 'Seeed XIAO ESP32-C6', 'LiPo cell 602040',
            'Slide switch SHOU HAN MSK12C02', 'Spring pin Mill-Max 0926-1-15-20-75-14-11-0',
            'Brass heat-set insert M2 x 3 x 3.2',
            'Steel M2 x 8 countersunk hex socket screw', 'Steel M2 x 12 countersunk hex socket screw',
            'Foot wires, 30 AWG silicone']


def bodies(root, name):
    out = []
    for o in root.allOccurrences:
        top = o
        while top.assemblyContext:
            top = top.assemblyContext
        if top.component.name == name:
            out.extend(o.bRepBodies)
    return out


def run(_context: str):
    root = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct).rootComponent
    t = adsk.fusion.TemporaryBRepManager.get()
    names = SHELLS + CONTENTS
    groups = {n: [t.copy(b) for b in bodies(root, n)] for n in names}
    pairs = [(a, b) for a in SHELLS for b in names if a != b and not (a in SHELLS and b in SHELLS[:names.index(a)])]
    found = False
    for a, b in pairs:
        vol = 0.0
        for ba in groups[a]:
            for bb in groups[b]:
                x = t.copy(ba)
                if t.booleanOperation(x, t.copy(bb), adsk.fusion.BooleanTypes.IntersectionBooleanType):
                    vol += x.volume * 1000
        if vol > 0.01:
            found = True
            print(f'{a} x {b}: {vol:.2f} mm^3')
    if not found:
        print('no overlaps')
