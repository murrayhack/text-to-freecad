"""Builds flanged_bushing.FCStd: one revolved half-section, every dimension
an expression on Dims.

    sh fctools/run.sh build.py [flanged_bushing.FCStd]
"""

import os
import sys

import fclib
from fclib import D

import dims

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "flanged_bushing.FCStd")

m = fclib.Model(OUT, dims.ROWS)
b = m.body("bushing")

# Half-section on XZ (sketch x = X radius, sketch y = Z), revolved about Z.
# Flange on the bed at z = 0, its bed-side outer edge chamfered.
s = b.sketch("section", "XZ")
s.polygon([
    (D.BORE_D / 2, 0),
    (D.FLANGE_D / 2 - D.FLANGE_CHAMFER, 0),
    (D.FLANGE_D / 2, D.FLANGE_CHAMFER),
    (D.FLANGE_D / 2, D.FLANGE_T),
    (D.BODY_D / 2, D.FLANGE_T),
    (D.BODY_D / 2, D.TOTAL_H),
    (D.BORE_D / 2, D.TOTAL_H),
], "section")
b.revolve("bushing", s, 360, "V_Axis")

m.save()
