"""Checks parts of a FreeCAD model for FDM printing, laid on the bed the
way they will print, against the project's print profile.

    sh run.sh print_check.py model.FCStd [--part NAME ...] [--up NAME=+z ...]
        [--profile freecad-project.toml] [--candidates] [--json out.json]

--part picks bodies (Name or Label); the default is every body. --up says
which of a part's own axes faces up on the bed (+z, -z, +x, -x, +y, -y;
NAME=AXIS for one part, AXIS alone for all; default the profile's part
entry, else +z). The part is turned so, and lowered onto the bed.

The profile is the [print] table of freecad-project.toml, found from the
model's folder upwards unless --profile names one.

For each part:
  fits        its laid-out box inside the printer's build volume
  bed         area flat on the bed (none: it stands on an edge or a point)
  overhangs   downward faces steeper than max_overhang_deg from vertical,
              not on the bed; a flat ceiling no wider than max_bridge_mm is
              a bridge, and a horizontal hole up to max_round_hole_mm across
              prints with a little sag (both warnings). With supports = false an overhang is an
              error, with supports = true a warning
  walls       sampled wall thickness: under one line width an error, under
              min_wall_mm a warning
With --candidates, the six axis orientations are ranked by overhang area
and bed contact instead, and nothing is judged.

The last line leads with the state: OK (exit 0; warnings may remain),
FAILED (exit 1), NOT CHECKED (exit 3: no profile, no solid, a part that
did not recompute). What it does not check: bridges' real supports, the
slicer's own behaviour, fits between parts, strength along the layers.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tomllib

import FreeCAD as App
import Part

from fclib import AXES, laid_out

V = App.Vector

DEFAULTS = {
    "process": "fdm",
    "nozzle": 0.4,
    "layer_height": 0.2,
    "build_volume": [220, 220, 250],
    "max_overhang_deg": 45.0,
    "max_bridge_mm": 10.0,
    "supports": False,
    "max_round_hole_mm": 8.0,
}
MIN_AREA = 0.5      # mm2: an overhang smaller than this is not reported


def find_profile(start, explicit):
    if explicit:
        return os.path.abspath(explicit)
    d = os.path.dirname(os.path.abspath(start))
    while True:
        p = os.path.join(d, "freecad-project.toml")
        if os.path.exists(p):
            return p
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def overhangs(s, prof):
    """Downward faces needing support, and bridges, as lists of dicts."""
    # A face exactly at the limit (a 45 degree chamfer) prints: the small
    # margin keeps rounding from flagging it.
    limit = math.cos(math.radians(90 - prof["max_overhang_deg"])) + 1e-3
    lh = prof["layer_height"]
    found = []
    for i, f in enumerate(s.Faces):
        pts, tris = f.tessellate(0.05)
        area = 0.0
        flat = True
        for t in tris:
            a, b, c = (pts[k] for k in t)
            cen = (a + b + c) * (1 / 3)
            if cen.z < lh / 2:
                continue        # on the bed
            tri = (b - a).cross(c - a)
            ar = tri.Length / 2
            if ar < 1e-9:
                continue
            u, v = f.Surface.parameter(cen)
            n = f.normalAt(u, v)
            if -n.z > limit:
                area += ar
                flat = flat and -n.z > 0.9999
        if area < MIN_AREA:
            continue
        bb = f.BoundBox
        span = min(bb.XLength, bb.YLength)
        kind = "overhang"
        if flat and isinstance(f.Surface, Part.Plane):
            kind = "bridge" if span <= prof["max_bridge_mm"] else "ceiling"
        elif isinstance(f.Surface, Part.Cylinder) and \
                abs(f.Surface.Axis.z) < 1e-6:
            # A small round hole prints with a little sag at its top.
            kind = "small hole" if 2 * f.Surface.Radius <= \
                prof["max_round_hole_mm"] else "horizontal round"
        found.append({"face": f"Face{i + 1}", "kind": kind,
                      "area": round(area, 2), "z": round(bb.ZMin, 2),
                      "span": round(span, 2),
                      "at": [round(x, 2) for x in (bb.Center.x, bb.Center.y,
                                                   bb.Center.z)]})
    return found


def bed_contact(s, prof):
    area = 0.0
    for f in s.Faces:
        if isinstance(f.Surface, Part.Plane) and f.BoundBox.ZMax < 1e-4:
            area += f.Area
    return area


def walls(s, prof, budget=4000):
    """Sampled thickness under min_wall: [(thickness, face, point)]."""
    line = prof["nozzle"] * 1.125
    min_wall = prof["min_wall_mm"]
    total = sum(f.Area for f in s.Faces) or 1
    thin = []
    for i, f in enumerate(s.Faces):
        n_pts = max(4, int(budget * f.Area / total))
        side = max(2, int(math.sqrt(n_pts)))
        u0, u1, v0, v1 = f.ParameterRange
        edges = Part.Compound(f.Edges)
        for a in range(side):
            for b in range(side):
                u = u0 + (u1 - u0) * (a + 0.5) / side
                v = v0 + (v1 - v0) * (b + 0.5) / side
                if not f.isPartOfDomain(u, v):
                    continue
                p = f.valueAt(u, v)
                # Near the face's edges an inward ray leaves through the
                # neighbouring face: a corner, not a thin wall.
                if edges.distToShape(Part.Vertex(p))[0] < min_wall:
                    continue
                n = f.normalAt(u, v)
                if s.isInside(p - n * min_wall, 1e-4, True) and \
                        s.isInside(p - n * (min_wall / 2), 1e-4, True):
                    continue
                lo, hi = 0.0, min_wall      # bisect the exit depth
                for _ in range(10):
                    mid = (lo + hi) / 2
                    if all(s.isInside(p - n * (mid * k / 4), 1e-4, True)
                           for k in range(1, 5)):
                        lo = mid
                    else:
                        hi = mid
                thin.append((round(lo, 2), f"Face{i + 1}",
                             [round(x, 2) for x in (p.x, p.y, p.z)]))
    return thin, line


def check_part(name, s, prof, out):
    bb = s.BoundBox
    vol = prof["build_volume"]
    fits = bb.XLength <= vol[0] and bb.YLength <= vol[1] and \
        bb.ZLength <= vol[2]
    out("PASS" if fits else "FAIL", f"{name}: fits",
        f"{bb.XLength:.1f} x {bb.YLength:.1f} x {bb.ZLength:.1f} mm in "
        f"{vol[0]} x {vol[1]} x {vol[2]}")

    contact = bed_contact(s, prof)
    footprint = bb.XLength * bb.YLength or 1
    if contact <= 0:
        out("FAIL", f"{name}: bed", "nothing flat on the bed: it stands on an "
            "edge or a point")
    elif contact / footprint < 0.1:
        out("WARN", f"{name}: bed", f"{contact:.0f} mm2 on the bed, "
            f"{100 * contact / footprint:.0f}% of its footprint: a brim, or "
            "another orientation")
    else:
        out("PASS", f"{name}: bed", f"{contact:.0f} mm2 on the bed")

    oh = overhangs(s, prof)
    soft = ("bridge", "small hole")
    hard = [o for o in oh if o["kind"] not in soft]
    sev = "WARN" if prof["supports"] else "FAIL"
    for o in oh:
        status = "WARN" if o["kind"] in soft else sev
        what = (f"bridge {o['span']} mm wide" if o["kind"] == "bridge"
                else f"{o['kind']}, {o['area']} mm2")
        out(status, f"{name}: overhang {o['face']}",
            f"{what} at z {o['z']} (centre {o['at']})")
    if not hard:
        out("PASS", f"{name}: overhangs",
            f"none steeper than {prof['max_overhang_deg']} deg from vertical"
            + (f"; {len(oh)} bridge(s) or small hole(s)" if oh else ""))

    thin, line = walls(s, prof)
    errors = [t for t in thin if t[0] < line]
    by_face = {}
    for t in thin:
        by_face.setdefault(t[1], []).append(t)
    for face, ts in sorted(by_face.items(), key=lambda kv: min(kv[1])[0]):
        worst = min(ts)
        out("FAIL" if worst[0] < line else "WARN", f"{name}: wall {face}",
            f"{worst[0]} mm thick at {worst[2]}, {len(ts)} thin sample(s) "
            f"(min {prof['min_wall_mm']}, one line {line:.2f})")
    if not thin:
        out("PASS", f"{name}: walls",
            f"no sampled wall under {prof['min_wall_mm']} mm")
    return {"part": name, "box": [bb.XLength, bb.YLength, bb.ZLength],
            "bed_contact": contact, "overhangs": oh,
            "thin": [{"thickness": t[0], "face": t[1], "at": t[2]}
                     for t in thin], "thin_errors": len(errors)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--part", nargs="*", default=[])
    ap.add_argument("--up", nargs="*", default=[])
    ap.add_argument("--profile")
    ap.add_argument("--candidates", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()

    results = []

    def out(status, check, detail):
        results.append({"status": status, "check": check, "detail": detail})
        print(status, check, "-", detail)

    def finish(state, code, extra=None):
        print(state)
        if a.json:
            with open(a.json, "w") as f:
                json.dump({"model": a.model, "status": state.split()[0]
                           .lower().replace("not", "not_checked"),
                           "results": results, **(extra or {})}, f, indent=2)
        sys.stdout.flush()
        sys.exit(code)

    path = find_profile(a.model, a.profile)
    if not path:
        print("no freecad-project.toml with a [print] table: nothing says "
              "this part is printed, or with what")
        finish("NOT CHECKED: no print profile", 3)
    with open(path, "rb") as f:
        data = tomllib.load(f)
    if "print" not in data:
        finish(f"NOT CHECKED: {path} has no [print] table", 3)
    prof = {**DEFAULTS, **data["print"]}
    prof.setdefault("min_wall_mm", round(prof["nozzle"] * 2, 2))
    parts_cfg = data.get("parts", {})
    print(f"profile: {path} ({prof.get('printer', 'printer not named')}, "
          f"{prof['nozzle']} mm nozzle, {prof.get('material', 'material not named')})")

    doc = App.openDocument(os.path.abspath(a.model))
    doc.recompute()
    bodies = [o for o in doc.Objects if o.TypeId == "PartDesign::Body"]
    if a.part:
        bodies = [b for b in bodies if b.Name in a.part or b.Label in a.part]
    if not bodies:
        finish("NOT CHECKED: no matching body", 3)

    ups = {}
    for item in a.up:
        k, _, v = item.rpartition("=")
        ups[k or "*"] = v
    reports = []
    for b in bodies:
        if "Invalid" in b.State or any("Invalid" in o.State for o in b.Group):
            out("FAIL", f"{b.Label}: recompute", "the body did not recompute: "
                "its shape is the last good one, not this model")
            finish("NOT CHECKED: a part did not recompute", 3)
        shape = b.Shape
        if len(shape.Solids) != 1:
            finish(f"NOT CHECKED: {b.Label} is {len(shape.Solids)} solids", 3)
        if a.candidates:
            rows = []
            for up in AXES:
                s = laid_out(shape, up)
                oh = overhangs(s, prof)
                rows.append((sum(o["area"] for o in oh
                                 if o["kind"] not in ("bridge", "small hole")),
                             -bed_contact(s, prof), up, s.BoundBox.ZLength))
            for area, neg_contact, up, h in sorted(rows):
                print(f"{b.Label} up {up}: overhang {area:.0f} mm2, bed "
                      f"{-neg_contact:.0f} mm2, height {h:.1f} mm")
            continue
        up = ups.get(b.Label, ups.get(b.Name, ups.get(
            "*", parts_cfg.get(b.Label, {}).get("up", "+z"))))
        print(f"{b.Label}: printed with its {up} up")
        reports.append(check_part(b.Label, laid_out(shape, up), prof, out))

    App.closeDocument(doc.Name)
    if a.candidates:
        finish("OK candidates ranked: nothing judged", 0)
    fails = [r for r in results if r["status"] == "FAIL"]
    warns = [r for r in results if r["status"] == "WARN"]
    if fails:
        finish(f"FAILED: {len(fails)} error(s), {len(warns)} warning(s)", 1,
               {"parts": reports})
    finish(f"OK: {len(warns)} warning(s)", 0, {"parts": reports})


main()
