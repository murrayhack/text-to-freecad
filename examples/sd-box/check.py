"""Checks sd_box.FCStd for its design intent, measured on the geometry.

    sh fctools/run.sh check.py [sd_box.FCStd]
"""

import os
import sys

import fclib
from fclib import V

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "sd_box.FCStd")


def measure(c, doc, v, tag=""):
    box = doc.getObject("box").Shape
    lid = doc.getObject("lid").Shape
    both = box.fuse(lid).BoundBox
    c(f"outside size, box + lid{tag}",
      abs(both.XLength - v("LENGTH")) < 1e-3 and
      abs(both.YLength - v("WIDTH")) < 1e-3 and
      abs(both.ZLength - v("TOTAL_H")) < 1e-3 and abs(both.ZMin) < 1e-6,
      f"{both.XLength:.2f} x {both.YLength:.2f} x {both.ZLength:.2f} mm")
    lb = lid.BoundBox
    c(f"lid height{tag}", abs(lb.ZLength - v("LID_H")) < 1e-3,
      f"{lb.ZLength:.2f} mm, z {lb.ZMin:.2f} to {lb.ZMax:.2f}")

    # Wall: probe the middle of a long wall, and the cavity beside it.
    w, hx, hy = v("WALL"), v("LENGTH") / 2, v("WIDTH") / 2
    z = v("BOX_H") / 2
    c(f"wall is solid, WALL thick{tag}",
      box.isInside(V(0, hy - w + 0.05, z), 1e-6, True) and
      box.isInside(V(0, hy - 0.05, z), 1e-6, True) and
      not box.isInside(V(0, hy - w - 0.05, z), 1e-6, True), "probes across the +Y wall")
    c(f"floor is FLOOR_T thick{tag}",
      box.isInside(V(0, 0, v("FLOOR_T") - 0.05), 1e-6, True) and
      not box.isInside(V(0, 0, v("FLOOR_T") + 0.05), 1e-6, True), "probes at the floor top")

    # Outside corner radius 4: a probe 0.2 mm inside the sharp corner's
    # diagonal is empty, one inside the arc is solid.
    r = v("OUT_R")
    k = r * (1 - 2 ** -0.5)               # arc's distance from the sharp corner, per axis
    c(f"corner rounded to OUT_R{tag}",
      not box.isInside(V(hx - k * 0.5, hy - k * 0.5, z), 1e-6, True) and
      box.isInside(V(hx - k - 0.1, hy - k - 0.1, z), 1e-6, True),
      f"arc at {k:.2f} mm from the sharp corner on each axis")

    # Fit. No interference, and the lid plate rests on the rim.
    ov = fclib.overlaps({"box": box, "lid": lid})
    c(f"lid does not interfere with the box{tag}", not ov, str(ov) or "no shared volume")
    lipzone = fclib.Part.makeBox(v("LENGTH") + 2, v("WIDTH") + 2, v("LIP_H"),
                                 V(-hx - 1, -hy - 1, v("BOX_H") - v("LIP_H")))
    lip = lid.common(lipzone)
    c(f"lip is LIP_H deep{tag}", abs(lip.BoundBox.ZLength - v("LIP_H")) < 1e-3 and
      abs(lip.BoundBox.ZMin - (v("BOX_H") - v("LIP_H"))) < 1e-3,
      f"z {lip.BoundBox.ZMin:.2f} to {lip.BoundBox.ZMax:.2f}")
    side = lip.distToShape(box)[0]        # the closest the lip comes to the box
    c(f"lip to wall clearance = LIP_CLEAR{tag}", abs(side - v("LIP_CLEAR")) < 1e-3,
      f"{side:.3f} mm per side (LIP_CLEAR {v('LIP_CLEAR'):.2f})")
    c(f"lid plate rests on the rim{tag}", abs(fclib.gap(box, lid)) < 1e-6 and
      abs(lid.BoundBox.ZMax - box.BoundBox.ZMax - v("PLATE_T")) < 1e-3,
      f"gap box-lid {fclib.gap(box, lid):.4f}")
    # Removal: the lid, seated, lifts straight off (the reverse of putting it on).
    worst = fclib.sweep(lid, box, V(0, 0, 1), 10)
    c(f"lid lifts straight off{tag}", worst < 1e-3, f"worst overlap on the way {worst:.4f} mm3")
    # Friction: loose enough to lift off, tight enough to hold.
    c(f"fit is a friction fit (0.05 .. 0.2 mm per side){tag}",
      0.05 <= side <= 0.2 + 1e-9, f"{side:.2f} mm per side; unmeasured by a test print")


c = fclib.Checks()
doc, v = fclib.open_model(MODEL)
measure(c, doc, v)
bad = fclib.set_cells(doc, LENGTH=70, WIDTH=50, TOTAL_H=30)
c("resize recomputes", not bad, ", ".join(bad) or "every feature")
measure(c, doc, v, " (70 x 50 x 30)")
c.done()
