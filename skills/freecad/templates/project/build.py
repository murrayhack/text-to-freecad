"""Builds __NAME__.FCStd: PartDesign bodies of fully constrained sketches,
every dimension an expression on the Dims spreadsheet (dims.py).

    sh fctools/run.sh build.py [__NAME__.FCStd]

Rebuilding overwrites the model: a change made only in FreeCAD's window is
lost unless it also goes into dims.py or here.
"""

import os
import sys

import fclib
from fclib import D

import dims

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "__NAME__.FCStd")

m = fclib.Model(OUT, dims.ROWS)

b = m.body("plate")
s = b.sketch("outline", "XY")
s.rounded_rect(D.WIDTH, D.DEPTH, D.CORNER_R, 0, 0, "outline")
b.pad("plate", s, D.THICK)

s = b.sketch("holes", "XY", offset=D.THICK)
for sx in (1, -1):
    for sy in (1, -1):
        s.circle(D.HOLE_D, sx * D.HOLE_DX, sy * D.HOLE_DY,
                 f"hole_{'r' if sx > 0 else 'l'}{'b' if sy > 0 else 'f'}")
b.pocket("holes", s, through_all=True)

m.save()
