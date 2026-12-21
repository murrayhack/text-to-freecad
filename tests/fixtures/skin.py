"""A block with a blind hole from the top stopping argv[2] mm (default 0.3)
above the bed, as a screw's pilot can, for tests/run.sh."""

import sys

import fclib
from fclib import D

ROWS = [("LEN", 20.0, ""), ("WID", 20.0, ""), ("THK", 5.0, ""),
        ("BORE", 6.0, ""),
        ("SKIN", float(sys.argv[2]) if len(sys.argv) > 2 else 0.3, "")]
m = fclib.Model(sys.argv[1], ROWS)
b = m.body("block")
s = b.sketch("block", "XY")
s.rect(D.LEN, D.WID, 0, 0, "block")
b.pad("block", s, D.THK)
s = b.sketch("bore", "XY", offset=D.THK)
s.circle(D.BORE, 0, 0, "bore")
b.pocket("bore", s, D.THK - D.SKIN)
m.save()
