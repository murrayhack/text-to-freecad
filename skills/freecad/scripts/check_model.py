"""Checks any FreeCAD model for what every parametric model owes: it
recomputes, its sketches are fully constrained, its bodies are valid solids,
and its dimensions come from the spreadsheet.

    sh run.sh check_model.py model.FCStd [--resize ALIAS=VALUE ...] [--json out.json]

1. recompute     every object recomputes (no Invalid or Error state)
2. sketches      every sketch fully constrained (0 degrees of freedom), with
                 no conflicting, redundant or malformed constraints
3. bodies        every PartDesign Body is one valid, closed solid
4. driven        every dimensional constraint is driven by an expression
                 (a warning, not a failure: a plain number is a dimension
                 the spreadsheet cannot change)
5. resize        with --resize, the aliases are set, the model recomputed
                 and 1-3 run again; nothing is saved

Each check prints PASS, WARN or FAIL with its detail; the last line is PASS
alone only when nothing failed. Exit 0 pass, 1 fail, 3 not checked (the file
did not open).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import FreeCAD as App

from fclib import pieces

DIMENSIONAL = {"Distance", "DistanceX", "DistanceY", "Radius", "Diameter",
               "Angle"}

results = []


def report(status, name, detail):
    results.append({"status": status, "check": name, "detail": detail})
    print(status, name, "-", detail)


def sketch_problems(sk):
    out = []
    sk.solve()
    for kind in ("Conflicting", "Redundant", "PartiallyRedundant",
                 "Malformed"):
        ids = list(getattr(sk, f"{kind}Constraints", []) or [])
        if ids:
            out.append(f"{kind.lower()} {ids}")
    if not sk.FullyConstrained:
        out.append(f"{sk.DoF} degrees of freedom")
    return out


def structural(doc, tag=""):
    doc.recompute()
    bad = [f"{o.Label} ({', '.join(s for s in o.State if s != 'Touched')})"
           for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
    report("FAIL" if bad else "PASS", f"recompute{tag}",
           f"{len(doc.Objects)} objects" + (f"; failed: {', '.join(bad)}"
                                            if bad else ""))

    sketches = [o for o in doc.Objects if o.TypeId == "Sketcher::SketchObject"]
    loose = [(sk.Label, p) for sk in sketches if (p := sketch_problems(sk))]
    for label, probs in loose:
        report("FAIL", f"sketch {label}{tag}", "; ".join(probs))
    if not loose:
        report("PASS", f"sketches{tag}",
               f"{len(sketches)} sketches, all fully constrained")

    bodies = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"]
    for b in bodies:
        s = b.Shape
        if s.isNull():
            report("FAIL", f"body {b.Label}{tag}", "no shape")
            continue
        n = len(s.Solids)
        want = getattr(b, "Solids", 1)     # fclib's m.body(name, solids=N)
        closed = all(sol.isClosed() for sol in s.Solids)
        ok = s.isValid() and n == want and closed and s.Volume > 0
        report("PASS" if ok else "FAIL", f"body {b.Label}{tag}",
               f"{n} solid(s)" + ("" if n == want else f", not {want}")
               + f", valid {s.isValid()}, closed {closed}, "
               f"volume {s.Volume:.1f} mm3, "
               f"{s.BoundBox.XLength:.2f} x {s.BoundBox.YLength:.2f} x "
               f"{s.BoundBox.ZLength:.2f} mm"
               + (f"; pieces: {pieces(s)}" if n != want else ""))
    return sketches


def driven(sketches, doc):
    """A dimension is driven when its expression reads a spreadsheet."""
    sheets = [o.Name for o in doc.Objects if o.TypeId == "Spreadsheet::Sheet"]

    def from_sheet(obj):
        return {path for path, expr in obj.ExpressionEngine
                if any(f"{n}." in expr for n in sheets)}

    plain = []
    total = 0
    for sk in sketches:
        exprs = from_sheet(sk)
        for i, c in enumerate(sk.Constraints):
            if c.Type not in DIMENSIONAL or not c.Driving:
                continue
            total += 1
            path = f".Constraints.{c.Name}" if c.Name else None
            if path not in exprs:
                plain.append(f"{sk.Label}:{c.Name or f'#{i + 1}'}")
    features = []
    for o in doc.Objects:
        if not o.TypeId.startswith("PartDesign::") or o.TypeId == \
                "PartDesign::Body":
            continue
        exprs = from_sheet(o)
        for prop in ("Length", "Radius", "Size", "Angle"):
            if prop == "Angle" and o.TypeId == "PartDesign::Chamfer" and \
                    o.ChamferType != "Distance and Angle":
                continue
            # A full turn is not a dimension anyone changes.
            if prop == "Angle" and o.TypeId in ("PartDesign::Revolution",
                                                "PartDesign::Groove") and \
                    abs(float(o.Angle) - 360) < 1e-9:
                continue
            if prop in o.PropertiesList and prop not in exprs:
                if o.TypeId.endswith(("Pocket", "Pad")) and \
                        getattr(o, "Type", "Length") != "Length":
                    continue
                features.append(f"{o.Label}.{prop}")
    detail = f"{total - len(plain)} of {total} sketch dimensions driven"
    if plain or features:
        report("WARN", "driven", detail + "; plain numbers: "
               + ", ".join(plain + features))
    else:
        report("PASS", "driven", detail + ", and every feature size")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--resize", nargs="*", default=[],
                    metavar="ALIAS=VALUE")
    ap.add_argument("--json")
    a = ap.parse_args()

    try:
        doc = App.openDocument(os.path.abspath(a.model))
    except Exception as exc:
        print(f"NOT CHECKED - {a.model} did not open: {exc}")
        sys.stdout.flush()
        sys.exit(3)
    print("model:", a.model)
    sketches = structural(doc)
    driven(sketches, doc)

    if a.resize:
        sheets = [o for o in doc.Objects if o.TypeId == "Spreadsheet::Sheet"]
        changes = []
        for item in a.resize:
            alias, value = item.split("=", 1)
            sheet = next((s for s in sheets if s.getCellFromAlias(alias)),
                         None)
            if sheet is None:
                report("FAIL", f"resize {alias}", "no such alias")
                continue
            cell = sheet.getCellFromAlias(alias)
            changes.append(f"{alias} {sheet.get(cell)} -> {value}")
            sheet.set(cell, value)
        print("resize:", "; ".join(changes))
        structural(doc, " (resized)")

    App.closeDocument(doc.Name)
    failed = [r for r in results if r["status"] == "FAIL"]
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"model": a.model, "status": "failed" if failed
                       else "ok", "results": results}, f, indent=2)
    print("PASS" if not failed else f"{len(failed)} FAIL")
    # freecadcmd drops buffered output when the script calls sys.exit.
    sys.stdout.flush()
    sys.exit(1 if failed else 0)


main()
