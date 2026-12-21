"""A block with a 3 mm hole across it and one bottom edge rounded, for
tests/run.sh: the hole is a small hole, the round an overhang."""

import sys

import fclib
from fclib import D

ROWS = [("LEN", 30.0, ""), ("WID", 20.0, ""), ("THK", 10.0, ""),
        ("HOLE", 3.0, ""), ("ROUND", 3.0, "")]
m = fclib.Model(sys.argv[1], ROWS)
b = m.body("block")
s = b.sketch("block", "XY")
s.rect(D.LEN, D.WID, 0, 0, "block")
b.pad("block", s, D.THK)
h = b.sketch("hole", "XZ")
h.circle(D.HOLE, 0, D.THK / 2, "hole")
b.pocket("hole", h, midplane=True, through_all=True)
b.fillet("round", D.ROUND, lambda e: e.BoundBox.ZMax < 1e-6
         and e.BoundBox.XLength > 29 and e.BoundBox.YMin > 9)
m.save()
