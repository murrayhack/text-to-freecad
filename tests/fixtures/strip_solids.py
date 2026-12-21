"""Copy a model with its bodies' Solids property removed, as a model made
without fclib would be, for tests/run.sh: argv[1] in, argv[2] out."""

import sys

import FreeCAD as App

doc = App.openDocument(sys.argv[1])
for o in doc.Objects:
    if "Solids" in o.PropertiesList:
        o.removeProperty("Solids")
doc.saveAs(sys.argv[2])
