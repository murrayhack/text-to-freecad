"""Builds sd_box.FCStd: an SD-card box and its lid, two bodies, the lid
placed on the box (assembled). Each prints in its own orientation
(freecad-project.toml).

    sh fctools/run.sh build.py [sd_box.FCStd]
"""

import os
import sys

import fclib
from fclib import D

import dims

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "sd_box.FCStd")

m = fclib.Model(OUT, dims.ROWS)

# --- The box: z = 0 .. BOX_H, open at the top.
box = m.body("box")
s = box.sketch("outside", "XY")
s.rounded_rect(D.LENGTH, D.WIDTH, D.OUT_R, 0, 0, "outside")
box.pad("shell", s, D.BOX_H)
s = box.sketch("opening", "XY", offset=D.BOX_H)
s.rounded_rect(D.IN_L, D.IN_W, D.IN_R, 0, 0, "opening")
box.pocket("opening", s, D.BOX_H - D.FLOOR_T)       # cuts down from the rim
# Chamfer on the bed edge (the outside of the bottom face).
box.chamfer("bed_edge", D.EDGE_CH, fclib.edges_at("z", 0))

# --- The lid, in place: lip z = BOX_H - LIP_H .. BOX_H, plate above to TOTAL_H.
lid = m.body("lid")
s = lid.sketch("lip", "XY", offset=D.BOX_H - D.LIP_H)
s.rounded_rect(D.LIP_L, D.LIP_W, D.LIP_R, 0, 0, "lip_out")
s.rounded_rect(D.LIP_IN_L, D.LIP_IN_W, D.LIP_IN_R, 0, 0, "lip_in")
lid.pad("lip", s, D.LIP_H)
s = lid.sketch("plate", "XY", offset=D.BOX_H)
s.rounded_rect(D.LENGTH, D.WIDTH, D.OUT_R, 0, 0, "plate")
lid.pad("plate", s, D.PLATE_T)
# Chamfer on the plate's top edge: it lies on the bed (lid printed upside down).
lid.chamfer("bed_edge", D.EDGE_CH, fclib.edges_at("z", m.ev(D.TOTAL_H)))

m.save()
