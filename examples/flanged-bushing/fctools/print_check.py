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
  pieces      a part declared as several (m.body(name, solids=N)): each
              piece starts on the bed
  solids      a body that is not the solid(s) it should be: each piece's
              volume and place, then NOT CHECKED
  overhangs   downward faces steeper than max_overhang_deg from vertical,
              not on the bed; a flat ceiling over an opening no wider than
              max_bridge_mm is a bridge, and a horizontal hole up to max_round_hole_mm across
              prints with a little sag (both warnings; a convex round, a fillet
              on a bottom edge, is an overhang). A bridge resting on
              the step one to three layers below it is a hole-in-hole step,
              counted, not warned. An overhang sticking out no further
              than max_ledge_mm (2 line widths) past the part under it is a
              ledge (a warning). With supports = false an overhang is an
              error, with supports = true (in [print], or for one part in
              its [parts] entry) a warning
  walls       sampled wall thickness: under one line width an error, under
              min_wall_mm a warning. A flat skin, measured up through it,
              prints in layers: an error only under one layer. One as thick
              as a sacrificial layer, when [features] makes them, is a
              membrane, not a wall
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

from fclib import AXES, FEATURES, laid_out, pieces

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
# max_ledge_mm, unless [print] sets it: 2 line widths (nozzle x 1.125 each)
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
    # Flat downward faces, for telling a hole-in-hole step (bridged from
    # the step a few layers below it) from a bridge over open air.
    flats = [f.BoundBox for f in s.Faces
             if isinstance(f.Surface, Part.Plane) and f.BoundBox.ZMin > lh / 2
             and f.BoundBox.ZLength < 1e-6
             and f.normalAt(*f.Surface.parameter(f.CenterOfMass)).z < -0.9999]
    sections = {}
    found = []
    for i, f in enumerate(s.Faces):
        pts, tris = f.tessellate(0.05)
        area = 0.0
        flat = True
        steep = []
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
                # corners, edge middles and centre: a ledge's far edge
                # can run from wall to wall, its corners held
                steep += (a, b, c, (a + b) * 0.5, (b + c) * 0.5,
                          (c + a) * 0.5, cen)
        if area < MIN_AREA:
            continue
        bb = f.BoundBox
        span = min(bb.XLength, bb.YLength)
        kind = "overhang"
        if flat and isinstance(f.Surface, Part.Plane):
            if is_step(bb, flats, lh):
                kind = "bridge step"
            else:
                span = opening(s, bb, lh, sections) or span
                kind = "bridge" if span <= prof["max_bridge_mm"] else \
                    "ceiling"
        elif isinstance(f.Surface, Part.Cylinder) and \
                abs(f.Surface.Axis.z) < 1e-6 and concave(f):
            # A small round hole prints with a little sag at its top. A
            # convex round (a fillet on a bottom edge) is no hole: it stays
            # an overhang.
            kind = "small hole" if 2 * f.Surface.Radius <= \
                prof["max_round_hole_mm"] else "horizontal round"
        if kind in ("overhang", "ceiling", "horizontal round"):
            r = reach(s, steep, lh, sections)
            if r <= prof["max_ledge_mm"]:
                kind, span = "ledge", r
        found.append({"face": f"Face{i + 1}", "kind": kind,
                      # a hole that starts in mid-air, on this face
                      "holes": len(f.Wires) - 1 if kind == "bridge" else 0,
                      "area": round(area, 2), "z": round(bb.ZMin, 2),
                      "span": round(span, 2),
                      "at": [round(x, 2) for x in (bb.Center.x, bb.Center.y,
                                                   bb.Center.z)]})
    return found


def concave(f):
    """A cylindrical face whose material lies outside the cylinder, as a
    hole's does: the part's outward normal points towards the axis."""
    c = f.Surface
    u, v = f.Surface.parameter(f.CenterOfMass)
    p = f.valueAt(u, v)
    axis = c.Axis
    radial = (p - c.Center) - axis * (p - c.Center).dot(axis)
    return f.normalAt(u, v).dot(radial) < 0


def reach(s, steep, lh, sections, samples=60):
    """How far an overhang sticks out past the part under it: the largest
    horizontal distance from its steep places to the part's section half a
    layer below its lowest one (the first layer's, for a face starting on
    the bed). A short ledge, held along the wall it comes out of, prints
    as it is drawn, however steep."""
    z = max(min(c.z for c in steep) - lh / 2, lh / 2)
    key = ("faces", round(z, 6))
    if key not in sections:
        wires = s.slice(V(0, 0, 1), z)
        try:
            sections[key] = Part.makeFace(wires, "Part::FaceMakerBullseye") \
                if wires else None
        except Part.OCCError:
            sections[key] = None
    sec = sections[key]
    if sec is None:
        return math.inf
    step = max(1, len(steep) // samples)
    return round(max(sec.distToShape(Part.Vertex(V(c.x, c.y, z)))[0]
                     for c in steep[::step]), 2)


def opening(s, bb, lh, sections, tol=1e-3):
    """The span of the opening under a flat downward face: the shorter side
    of the smallest hole in the part's section half a layer below that
    holds the face. A ceiling cut by a hole, or split into pieces by a
    hole-in-hole slot, bridges the whole opening, not each piece. None
    when the face is over no closed hole (an outer overhang, a groove open
    to a side)."""
    z = round(bb.ZMin - lh / 2, 6)
    if z not in sections:
        sections[z] = [w.BoundBox for w in s.slice(V(0, 0, 1), z)]
    holding = sorted((w for w in sections[z]
                      if w.XMin - tol <= bb.XMin and w.XMax + tol >= bb.XMax
                      and w.YMin - tol <= bb.YMin and w.YMax + tol >= bb.YMax),
                     key=lambda w: w.XLength * w.YLength)
    # The outline holds every face inside the part: a hole needs a second.
    if len(holding) < 2:
        return None
    return min(holding[0].XLength, holding[0].YLength)


def is_step(bb, flats, lh, tol=1e-3):
    """A bridge whose ends rest on a step one to three layers below it,
    as Body.floating_hole draws them: inside the box of the flat downward
    faces at that height."""
    for k in (1, 2, 3):
        below = [b for b in flats if abs(b.ZMin - (bb.ZMin - k * lh)) < tol]
        if below and \
                min(b.XMin for b in below) - tol <= bb.XMin and \
                max(b.XMax for b in below) + tol >= bb.XMax and \
                min(b.YMin for b in below) - tol <= bb.YMin and \
                max(b.YMax for b in below) + tol >= bb.YMax:
            return True
    return False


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
                             [round(x, 2) for x in (p.x, p.y, p.z)],
                             abs(n.z) > 0.9999))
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
    if len(s.Solids) > 1:
        # A part of several pieces (m.body(name, solids=N)): each must
        # start on the bed, or it is printed in the air.
        def in_air(p):
            return p.BoundBox.ZMin > prof["layer_height"] / 2
        up_in_air = [p for p in s.Solids if in_air(p)]
        out("FAIL" if up_in_air else "PASS", f"{name}: pieces",
            f"{len(up_in_air)} of {len(s.Solids)} pieces start above the "
            f"bed: {pieces(s, in_air)}" if up_in_air else
            f"{len(s.Solids)} pieces, each on the bed")

    oh = overhangs(s, prof)
    soft = ("bridge", "small hole", "bridge step", "ledge")
    hard = [o for o in oh if o["kind"] not in soft]
    steps = [o for o in oh if o["kind"] == "bridge step"]
    sev = "WARN" if prof["supports"] else "FAIL"
    for o in oh:
        if o["kind"] == "bridge step":
            continue
        status = "WARN" if o["kind"] in soft else sev
        what = (f"bridge {o['span']} mm wide" if o["kind"] == "bridge"
                else f"ledge, {o['area']} mm2 sticking out {o['span']} mm"
                if o["kind"] == "ledge"
                else f"{o['kind']}, {o['area']} mm2")
        if o["holes"]:
            what += (f", {o['holes']} hole(s) starting on it in mid-air "
                     "(Body.floating_hole)")
        out(status, f"{name}: overhang {o['face']}",
            f"{what} at z {o['z']} (centre {o['at']})")
    if not hard:
        rest = len(oh) - len(steps)
        out("PASS", f"{name}: overhangs",
            f"none steeper than {prof['max_overhang_deg']} deg from vertical"
            + (f"; {rest} bridge(s), ledge(s) or small hole(s)" if rest else "")
            + (f"; {len(steps)} hole-in-hole step(s)" if steps else ""))

    thin, line = walls(s, prof)
    # A sacrificial membrane (Body.floating_hole) is thin on purpose.
    m = prof.get("membrane_mm")
    membranes = [t for t in thin if m and t[3] and abs(t[0] - m) < 0.02]
    thin = [t for t in thin if t not in membranes]
    # A wall prints in lines across it: under one line it is not there. A
    # flat skin (measured up through it) prints in layers: one layer is
    # there, thin and weak, so it warns.
    lh = prof["layer_height"]

    def least(t):
        return lh if t[3] else line
    errors = [t for t in thin if t[0] < least(t) - 1e-6]
    by_face = {}
    for t in thin:
        by_face.setdefault(t[1], []).append(t)
    for face, ts in sorted(by_face.items(), key=lambda kv: min(kv[1])[0]):
        worst = min(ts)
        flat = worst[3]
        out("FAIL" if worst in errors else "WARN",
            f"{name}: {'skin' if flat else 'wall'} {face}",
            f"{worst[0]} mm thick at {worst[2]}, {len(ts)} thin sample(s) "
            + (f"(flat, {worst[0] / lh:.1f} layers of {lh:g}; min "
               f"{prof['min_wall_mm']})" if flat else
               f"(min {prof['min_wall_mm']}, one line {line:.2f})"))
    if not thin:
        out("PASS", f"{name}: walls",
            f"no sampled wall under {prof['min_wall_mm']} mm"
            + (f"; sacrificial membranes {m:g} mm thick: drill them out"
               if membranes else ""))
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
    prof.setdefault("max_ledge_mm", round(prof["nozzle"] * 1.125 * 2, 2))
    feats = {**FEATURES, **data.get("features", {})}
    if feats["sacrificial_layer"] and not feats["hole_in_hole"]:
        prof["membrane_mm"] = feats["sacrificial_layers"] * prof["layer_height"]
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
        want = getattr(b, "Solids", 1)     # fclib's m.body(name, solids=N)
        if len(shape.Solids) != want:
            up = ups.get(b.Label, ups.get(b.Name, ups.get(
                "*", parts_cfg.get(b.Label, {}).get("up", "+z"))))
            s = laid_out(shape, up)
            out("FAIL", f"{b.Label}: solids", f"{len(shape.Solids)} "
                f"separate solids, not {want}; with its {up} up, the bed at "
                f"z 0: {pieces(s)}. A piece that starts above the bed and "
                "touches nothing prints in the air")
            finish(f"NOT CHECKED: {b.Label} is {len(shape.Solids)} solids", 3)
        if a.candidates:
            rows = []
            for up in AXES:
                s = laid_out(shape, up)
                oh = overhangs(s, prof)
                rows.append((sum(o["area"] for o in oh if o["kind"] not in
                                 ("bridge", "small hole", "bridge step",
                                  "ledge")),
                             -bed_contact(s, prof), up, s.BoundBox.ZLength))
            for area, neg_contact, up, h in sorted(rows):
                print(f"{b.Label} up {up}: overhang {area:.0f} mm2, bed "
                      f"{-neg_contact:.0f} mm2, height {h:.1f} mm")
            continue
        up = ups.get(b.Label, ups.get(b.Name, ups.get(
            "*", parts_cfg.get(b.Label, {}).get("up", "+z"))))
        # [parts.NAME] supports = true: this part is printed on supports.
        part_prof = {**prof, "supports": parts_cfg.get(b.Label, {}).get(
            "supports", prof["supports"])}
        print(f"{b.Label}: printed with its {up} up"
              + (", on supports" if part_prof["supports"] else ""))
        reports.append(check_part(b.Label, laid_out(shape, up), part_prof,
                                  out))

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
