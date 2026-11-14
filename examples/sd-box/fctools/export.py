"""Exports parts of a FreeCAD model, headless: STEP for CAD, STL or 3MF
for slicing.

    sh run.sh export.py model.FCStd OUT_DIR [--part NAME ...]
        [--formats step,stl,3mf] [--tolerance 0.02] [--laid-out]
        [--assembly NAME.step]

Each body (or each --part, by Name or Label) is written as
OUT_DIR/<FORMAT>/<label>.<ext>. --tolerance is the mesh's largest
deviation from the surface in mm, for STL and 3MF (0.02 is fine for
printing; coarser makes facets on curves). --laid-out writes STL and 3MF
turned and lowered onto the bed as the project's freecad-project.toml
says each part prints ([parts.<label>] up = "-z"), so the slicer opens
it ready to print; STEP stays in the model's frame. --assembly also
writes every finished object in one STEP, in place.

Colours are not written: the command line has none. A coloured STEP needs
FreeCAD's window (see the skill's export reference).
"""

from __future__ import annotations

import argparse
import os
import sys
import tomllib

import FreeCAD as App
import Mesh
import MeshPart
import Part

import fclib


def profile_parts(model):
    d = os.path.dirname(os.path.abspath(model))
    while True:
        p = os.path.join(d, "freecad-project.toml")
        if os.path.exists(p):
            with open(p, "rb") as f:
                return tomllib.load(f).get("parts", {})
        if os.path.dirname(d) == d:
            return {}
        d = os.path.dirname(d)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("out")
    ap.add_argument("--part", nargs="*", default=[])
    ap.add_argument("--formats", default="step,stl")
    ap.add_argument("--tolerance", type=float, default=0.02)
    ap.add_argument("--laid-out", action="store_true")
    ap.add_argument("--assembly")
    a = ap.parse_args()

    doc = App.openDocument(os.path.abspath(a.model))
    doc.recompute()
    bad = [o.Label for o in doc.Objects if "Invalid" in o.State]
    if bad:
        print("not exported: these did not recompute, so their shapes are "
              "stale:", ", ".join(bad))
        sys.stdout.flush()
        sys.exit(1)
    bodies = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"]
    if a.part:
        bodies = [o for o in doc.Objects
                  if (o.Name in a.part or o.Label in a.part)
                  and hasattr(o, "Shape")]
    parts_cfg = profile_parts(a.model) if a.laid_out else {}
    formats = [f.strip().lower() for f in a.formats.split(",")]

    for o in bodies:
        shape = o.Shape
        for fmt in formats:
            folder = os.path.join(a.out, fmt.upper())
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, f"{o.Label}.{fmt}")
            if fmt == "step":
                shape.exportStep(path)
            elif fmt in ("stl", "3mf"):
                s = shape
                if a.laid_out:
                    up = parts_cfg.get(o.Label, {}).get("up", "+z")
                    s = fclib.laid_out(shape, up)
                mesh = MeshPart.meshFromShape(
                    Shape=s, LinearDeflection=a.tolerance,
                    AngularDeflection=0.25, Relative=False)
                Mesh.Mesh(mesh).write(path)
            else:
                print(f"unknown format {fmt}")
                sys.stdout.flush()
                sys.exit(2)
            print("wrote", path)

    if a.assembly:
        shapes = [o.Shape for o in fclib.finished(doc)]
        path = os.path.join(a.out, "STEP", a.assembly)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        Part.makeCompound(shapes).exportStep(path)
        print("wrote", path)
    App.closeDocument(doc.Name)
    sys.stdout.flush()


main()
