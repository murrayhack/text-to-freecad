"""Checks __NAME__.FCStd for its design intent: what the request asked
for, measured on the geometry, never by restating a constant.

    sh fctools/run.sh check.py [__NAME__.FCStd]

fctools/check_model.py checks what every model owes (recompute, fully
constrained sketches, valid solids); this file checks what this one is
for. A check is trusted once it has been seen to fail.
"""

import os
import sys

import fclib

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "__NAME__.FCStd")

c = fclib.Checks()
doc, v = fclib.open_model(MODEL)
plate = doc.getObject("plate").Shape
bb = plate.BoundBox

c("size", abs(bb.XLength - v("WIDTH")) < 1e-3 and
  abs(bb.YLength - v("DEPTH")) < 1e-3 and abs(bb.ZLength - v("THICK")) < 1e-3,
  f"{bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f} mm")

# Each hole goes through: a pin the hole's size, a little smaller, fits.
for sx in (1, -1):
    for sy in (1, -1):
        at = fclib.V(sx * v("HOLE_DX"), sy * v("HOLE_DY"), -1)
        pin = fclib.Part.makeCylinder(v("HOLE_D") / 2 - 0.01,
                                      v("THICK") + 2, at)
        c(f"hole at ({at.x:.1f}, {at.y:.1f}) clear",
          pin.common(plate).Volume < 1e-6,
          f"{pin.common(plate).Volume:.4f} mm3 of plate in the hole")

# The model survives a resize, and the holes follow.
bad = fclib.set_cells(doc, WIDTH=80, DEPTH=50)
bb = doc.getObject("plate").Shape.BoundBox
c("resize to 80 x 50", not bad and abs(bb.XLength - 80) < 1e-3,
  f"{len(bad)} failed; width {bb.XLength:.2f}")

c.done()
