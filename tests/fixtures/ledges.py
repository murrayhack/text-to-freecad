"""Two tubes, each with a flat shelf on one inside wall at the top, as
paperpod-mini's hook grooves are, for tests/run.sh: "short" 0.6 mm out (a
ledge, prints), "deep" 4 mm out (a ceiling)."""

import sys

import fclib
from fclib import D

ROWS = [("TUBE", 24.0, ""), ("BORE", 20.0, ""), ("HGT", 10.0, ""),
        ("SHELF_T", 2.0, ""), ("SHORT", 0.6, ""), ("DEEP", 4.0, "")]
m = fclib.Model(sys.argv[1], ROWS)
for name, out, x in (("short", D.SHORT, -20), ("deep", D.DEEP, 20)):
    b = m.body(name)
    s = b.sketch("tube", "XY")
    s.rect(D.TUBE, D.TUBE, x, 0, "tube")
    b.pad("tube", s, D.HGT)
    s = b.sketch("bore", "XY", offset=D.HGT)
    s.rect(D.BORE, D.BORE, x, 0, "bore")
    b.pocket("bore", s, through_all=True)
    s = b.sketch("shelf", "XY", offset=D.HGT - D.SHELF_T)
    s.rect(out + 1, D.BORE, x - D.BORE / 2 + (out - 1) / 2, 0, "shelf")
    b.pad("shelf", s, D.SHELF_T)
m.save()
