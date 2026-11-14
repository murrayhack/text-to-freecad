"""A sketch left with freedom, built through fclib: Model.save() must
refuse to write it."""

import sys

import Part

import fclib

m = fclib.Model(sys.argv[1], [("SIZE", 10.0, "")])
b = m.body("loose")
s = b.sketch("loose", "XY")
s.sk.addGeometry(Part.Circle(fclib.V(0, 0, 0), fclib.V(0, 0, 1), 5))
b.pad("loose", s, 2)
m.save()
