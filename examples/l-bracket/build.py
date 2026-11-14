"""Builds l_bracket.FCStd: an L-bracket with a gusset and one M4 hole in
each leg, printed on its side so the layers run round the L.

    sh fctools/run.sh build.py [l_bracket.FCStd]

Rebuilding overwrites the model: a change made only in FreeCAD's window is
lost unless it also goes into dims.py or here.
"""

import os
import sys

import fclib
from fclib import D

import dims

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "l_bracket.FCStd")

m = fclib.Model(OUT, dims.ROWS)
b = m.body("l_bracket")

# The L, as a section on the front plane (sketch x = X, y = Z), padded
# both ways across the bracket. Its corners are rounded in the sketch, not
# by a fillet feature: a radius in a sketch survives every resize, where a
# fillet's edges are named and can be lost.
s = b.sketch("section", "XZ")
s.outline([(0, 0, D.OUTER_R), (D.BASE_L, 0), (D.BASE_L, D.THICK),
           (D.THICK, D.THICK, D.INNER_R), (D.THICK, D.UPRIGHT_H),
           (0, D.UPRIGHT_H)], "l")
b.pad("l", s, D.BRACKET_W, midplane=True)

# The gusset: a triangle in the inside corner, flush with the side that
# lies on the bed (+Y; the bracket prints with -Y up). In the middle of the
# width its far face would be a ceiling over air.
s = b.sketch("gusset", "XZ", offset=-D.BRACKET_W / 2)
s.polygon([(D.THICK, D.THICK), (D.THICK + D.GUSSET, D.THICK),
           (D.THICK, D.THICK + D.GUSSET)], "gusset")
b.pad("gusset", s, D.GUSSET_T)

# One hole in each leg, through.
s = b.sketch("base_hole", "XY", offset=D.THICK)
s.circle(D.HOLE_D, D.BASE_HOLE_X, 0, "base_hole")
b.pocket("base_hole", s, through_all=True)
s = b.sketch("upright_hole", "YZ", offset=D.THICK)
s.circle(D.HOLE_D, 0, D.UP_HOLE_Z, "upright_hole")
b.pocket("upright_hole", s, through_all=True)

# Every outside edge of the two side faces (y = +-W/2), chamfered: on the
# bed they hide the first layer and none is an overhang.
w = m.ev(D.BRACKET_W) / 2


def side_outline(e):
    return isinstance(e.Curve, fclib.Part.Line) and any(
        all(abs(v.Point.y - y) < 1e-6 for v in e.Vertexes) for y in (w, -w))


b.chamfer("side_edges", D.EDGE_CHAMFER, side_outline)
m.save()
