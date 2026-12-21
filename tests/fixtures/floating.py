"""The paperpod-mini lid's mistake, for tests/run.sh: a lid (plate, wall
and hollow) with a lip ring 0.15 mm inside its wall, over the hollow,
standing on nothing. argv[2] "pieces" declares the body two solids, which
must then build."""

import sys

import fclib
from fclib import D

ROWS = [("LEN", 40.0, ""), ("WID", 30.0, ""), ("PLATE", 2.2, ""),
        ("WALL", 2.2, ""), ("HGT", 4.5, ""), ("CLEAR", 0.15, ""),
        ("RING", 1.2, ""), ("LIP", 2.0, "")]
m = fclib.Model(sys.argv[1], ROWS)
b = m.body("lid", solids=2 if sys.argv[2:] == ["pieces"] else 1)
s = b.sketch("outer", "XY")
s.rect(D.LEN, D.WID, 0, 0, "outer")
b.pad("box", s, D.HGT)
s = b.sketch("hollow", "XY", offset=D.HGT)
s.rect(D.LEN - 2 * D.WALL, D.WID - 2 * D.WALL, 0, 0, "hollow")
b.pocket("hollow", s, D.HGT - D.PLATE)
s = b.sketch("lip", "XY", offset=D.HGT)
inner = D.WALL + D.CLEAR
s.rect(D.LEN - 2 * inner, D.WID - 2 * inner, 0, 0, "lip_out")
s.rect(D.LEN - 2 * (inner + D.RING), D.WID - 2 * (inner + D.RING), 0, 0,
       "lip_in")
b.pad("ring", s, D.LIP)
m.save()
