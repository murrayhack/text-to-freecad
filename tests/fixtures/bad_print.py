"""A model with known printing problems, for tests/run.sh: a T whose bar
overhangs on both sides (two ceilings), a 6 mm horizontal hole (a small
hole), and a 0.3 mm fin (thinner than one line)."""

import sys

import fclib
from fclib import D

ROWS = [("STEM", 10.0, ""), ("BAR", 40.0, ""), ("STEM_H", 20.0, ""),
        ("BAR_T", 5.0, ""), ("DEPTH", 20.0, ""), ("FIN", 0.3, "too thin"),
        ("HOLE_D", 6.0, "")]
m = fclib.Model(sys.argv[1], ROWS)
b = m.body("tee")
s = b.sketch("profile", "XZ")
hs, hb = D.STEM / 2, D.BAR / 2
s.polygon([(-hs, 0), (hs, 0), (hs, D.STEM_H), (hb, D.STEM_H),
           (hb, D.STEM_H + D.BAR_T), (-hb, D.STEM_H + D.BAR_T),
           (-hb, D.STEM_H), (-hs, D.STEM_H)], "tee")
b.pad("tee", s, D.DEPTH, reversed=True)
s = b.sketch("hole", "YZ")
s.circle(D.HOLE_D, D.DEPTH / 2, D.STEM_H / 2, "hole")
b.pocket("hole", s, length=D.STEM + 2, midplane=True)
f = m.body("fin")
s = f.sketch("fin", "XY")
s.rect(D.FIN, 20, 30, 0, "fin")
f.pad("fin", s, 10)
m.save()
