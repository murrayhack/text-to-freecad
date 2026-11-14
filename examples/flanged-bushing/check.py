"""Design intent of flanged_bushing.FCStd, measured on the geometry."""

import os
import sys

import fclib

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "flanged_bushing.FCStd")
V = fclib.V
Part = fclib.Part

c = fclib.Checks()
doc, v = fclib.open_model(MODEL)
sh = doc.getObject("bushing").Shape
bb = sh.BoundBox

c("overall size (flange 20 x 20, 17.5 tall)",
  abs(bb.XLength - 20) < 1e-3 and abs(bb.YLength - 20) < 1e-3 and abs(bb.ZLength - 17.5) < 1e-3,
  f"{bb.XLength:.3f} x {bb.YLength:.3f} x {bb.ZLength:.3f}")
c("flange on z=0", abs(bb.ZMin) < 1e-6, f"ZMin {bb.ZMin:.4f}")

def radius_at(z, along=V(1, 0, 0)):
    """Outer radius of the solid at height z: slice and take the largest extent."""
    wires = sh.slice(V(0, 0, 1), z)
    return max(w.BoundBox.XLength for w in wires) / 2

c("body outer D 12", abs(2 * radius_at(10) - 12) < 1e-3, f"{2 * radius_at(10):.3f}")
c("flange D 20 at mid-flange", abs(2 * radius_at(1.5) - 20) < 1e-3, f"{2 * radius_at(1.5):.3f}")

# Flange thickness: material at r=9 just under 2.5, none just over.
c("flange 2.5 thick",
  sh.isInside(V(9, 0, 2.45), 1e-6, True) and not sh.isInside(V(9, 0, 2.55), 1e-6, True),
  "probe r=9 at z 2.45 / 2.55")

# Chamfer on bed-side outer edge: corner at r=9.9, z=0.05 is cut away, top edge corner is not.
c("bed-side chamfer present",
  not sh.isInside(V(9.9, 0, 0.05), 1e-6, True) and sh.isInside(V(9.9, 0, 2.4), 1e-6, True),
  "probe r=9.9 at z 0.05 (empty) and 2.4 (solid)")
c("chamfer is 0.5 at the bed",
  abs(2 * radius_at(0.001) - (20 - 2 * v("FLANGE_CHAMFER"))) < 0.01,
  f"bed footprint D {2 * radius_at(0.001):.3f}")

# Shaft: a real 8 mm steel cylinder passes all the way through with room.
shaft = Part.makeCylinder(4.0, 30, V(0, 0, -5))
c("8 mm shaft passes through", shaft.common(sh).Volume < 1e-6,
  f"{shaft.common(sh).Volume:.5f} mm3 interference")
gap = fclib.gap(shaft, sh)
c("radial clearance to 8 mm shaft 0.2-0.5 mm (drawn, before print shrink)",
  0.2 <= gap <= 0.5, f"{gap:.3f} mm")
bore = 2 * min(w.BoundBox.XLength for w in sh.slice(V(0, 0, 1), 10)) / 2
c("printed bore estimate still > shaft + 0.2",
  bore - v("HOLE_COMP") >= 8.2, f"drawn {bore:.3f}, printed ~{bore - v('HOLE_COMP'):.3f}")
c("wall >= 1.2 mm (3 lines)", (12 - bore) / 2 >= 1.2, f"{(12 - bore) / 2:.3f}")

# Resize: widen the shaft cell, bore follows.
bad = fclib.set_cells(doc, SHAFT_D=10, BODY_D=14)
bb2 = doc.getObject("bushing").Shape
w = [x for x in bb2.slice(V(0, 0, 1), 10)]
inner = min(x.BoundBox.XLength for x in w)
c("resize SHAFT_D=10: bore follows", not bad and abs(inner - (10 + 0.5 + 0.15)) < 1e-3,
  f"{len(bad)} failed; bore {inner:.3f}")

c.done()
