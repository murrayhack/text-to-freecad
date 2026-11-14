"""Checks l_bracket.FCStd for its design intent, measured on the geometry.

    sh fctools/run.sh check.py [l_bracket.FCStd]
"""

import os
import sys

import fclib
from fclib import V

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "l_bracket.FCStd")


def measure(c, doc, v, tag=""):
    shape = doc.getObject("l_bracket").Shape
    bb = shape.BoundBox
    c(f"size{tag}", abs(bb.XLength - v("BASE_L")) < 1e-3 and
      abs(bb.YLength - v("BRACKET_W")) < 1e-3 and
      abs(bb.ZLength - v("UPRIGHT_H")) < 1e-3 and abs(bb.YMin + bb.YMax) < 1e-3,
      f"{bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f} mm, "
      f"centred across: y {bb.YMin:.2f} to {bb.YMax:.2f}")

    t, d = v("THICK"), v("HOLE_D")
    base_pin = fclib.Part.makeCylinder(d / 2 - 0.01, t + 2,
                                       V(v("BASE_HOLE_X"), 0, -1))
    up_pin = fclib.Part.makeCylinder(d / 2 - 0.01, t + 2,
                                     V(-1, 0, v("UP_HOLE_Z")), V(1, 0, 0))
    for name, pin in (("base hole", base_pin), ("upright hole", up_pin)):
        left = pin.common(shape).Volume
        c(f"{name} clear{tag}", left < 1e-6, f"{left:.4f} mm3 in the hole")

    # The holes stay clear of the gusset: a screw head (M4, 7 mm across)
    # sits flat round each.
    g = t + v("GUSSET")
    head = 3.5
    c(f"base hole clear of the gusset{tag}", v("BASE_HOLE_X") - head >= g,
      f"head reaches x {v('BASE_HOLE_X') - head:.2f}, gusset ends at {g:.2f}")
    c(f"upright hole clear of the gusset{tag}", v("UP_HOLE_Z") - head >= g,
      f"head reaches z {v('UP_HOLE_Z') - head:.2f}, gusset ends at {g:.2f}")

    # The gusset is GUSSET_T wide, flush with the +Y side (on the bed);
    # beyond it, the inside corner is rounded.
    gt, half = v("GUSSET_T"), v("BRACKET_W") / 2
    p = t + v("GUSSET") / 4
    inside = shape.isInside(V(p, half - gt / 2, p), 1e-6, True)
    beside = shape.isInside(V(p, half - gt - 0.5, p), 1e-6, True)
    c(f"gusset on the bed side{tag}", inside and not beside,
      f"solid {gt / 2:.1f} mm in from +Y: {inside}; "
      f"{gt + 0.5:.1f} mm in: {beside}")
    q = t + 0.3
    y = -half + 1
    c(f"inside corner rounded{tag}", shape.isInside(V(q, y, q), 1e-6, True),
      f"material 0.3 mm out of the corner at y {y:.1f}")


c = fclib.Checks()
doc, v = fclib.open_model(MODEL)
measure(c, doc, v)
bad = fclib.set_cells(doc, BASE_L=60, UPRIGHT_H=50, BRACKET_W=30)
c("resize recomputes", not bad, ", ".join(bad) or "every feature")
measure(c, doc, v, " (60 x 30 x 50)")
c.done()
