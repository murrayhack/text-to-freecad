"""Plants problems in a good model, for tests/run.sh: a free circle in a
sketch (3 degrees of freedom) and a width too small for its corner radius
(the outline no longer solves). Writes a copy; the original is untouched."""

import sys

import FreeCAD as App
import Part

src, dst = sys.argv[1], sys.argv[2]
doc = App.openDocument(src)
sk = next(o for o in doc.Objects if o.TypeId == "Sketcher::SketchObject"
          and o.Label == "holes")
sk.addGeometry(Part.Circle(App.Vector(0, 6, 0), App.Vector(0, 0, 1), 1))
sheet = doc.getObject("Dims")
sheet.set(sheet.getCellFromAlias("WIDTH"), "1")
doc.saveAs(dst)
