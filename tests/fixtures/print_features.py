"""Printing features for tests/run.sh, as the project's [features] say: a
block printed with a 10 mm cavity on the bed and a 3.4 mm hole above it
(Body.floating_hole), a 10 x 12 mm cavity whose 8 mm hole takes the octagon
step, and a 5 mm horizontal hole (Sketch.teardrop)."""

import sys

import fclib
from fclib import D

ROWS = [("LEN", 50.0, ""), ("WID", 24.0, ""), ("HT", 12.0, ""),
        ("CAV_D", 10.0, ""), ("CAV_H", 3.0, ""), ("HOLE_D", 3.4, ""),
        ("CAV2", 10.0, ""), ("HOLE2_D", 8.0, ""), ("TD_D", 5.0, "")]
m = fclib.Model(sys.argv[1], ROWS)
b = m.body("block")
s = b.sketch("block", "XY")
s.rect(D.LEN, D.WID, 0, 0, "block")
b.pad("block", s, D.HT)
s = b.sketch("cavity", "XY")
s.circle(D.CAV_D, -15, 0, "cavity")
s.rect(D.CAV2, D.CAV2 + 2, 2, 0, "cavity2")
b.pocket("cavity", s, D.CAV_H, reversed=True)
b.floating_hole("hole", D.HOLE_D, D.CAV_D, at=D.CAV_H, cx=-15)
b.floating_hole("hole2", D.HOLE2_D, (D.CAV2, D.CAV2 + 2), at=D.CAV_H, cx=2)
s = b.sketch("cross", "XZ")
s.teardrop(D.TD_D, 18, D.HT / 2, "cross")
b.pocket("cross", s, D.WID + 2, midplane=True)
m.save()
