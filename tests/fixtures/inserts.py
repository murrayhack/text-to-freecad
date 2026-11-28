"""A block with two heat-set insert holes, for tests/run.sh: the insert
named by argv[2] (default "M3"), its rows from fclib.insert_rows."""

import sys

import fclib
from fclib import D

ROWS = [("LEN", 30.0, ""), ("WID", 15.0, ""), ("THK", 10.0, "")]
ROWS += fclib.insert_rows(sys.argv[2] if len(sys.argv) > 2 else "M3",
                          near=sys.argv[1])
m = fclib.Model(sys.argv[1], ROWS)
b = m.body("block")
s = b.sketch("block", "XY")
s.rect(D.LEN, D.WID, 0, 0, "block")
b.pad("block", s, D.THK)
b.insert_hole("inserts", centres=[(-8, 0), (8, 0)], at=D.THK)
m.save()
hole = next(f for f in b.shape.Faces
            if f.Surface.__class__.__name__ == "Cylinder")
print("hole", round(2 * hole.Surface.Radius, 3), "deep",
      round(hole.BoundBox.ZLength, 3), "volume", round(b.shape.Volume, 1))
for row in ROWS[3:]:
    print("row", *row)
