"""fclib: parametric FreeCAD models of fully constrained sketches, built headless.

Copy this file into the project's cad/ folder (the project then builds
without the skill installed) and import it from the build script, which
runs under freecadcmd:

    import fclib
    from fclib import D

    m = fclib.Model("bracket.FCStd", dims.ROWS)
    b = m.body("bracket")
    s = b.sketch("outline", "XY")
    s.rounded_rect(D.W, D.H, D.R, 0, 0, "outline")
    b.pad("plate", s, D.T)
    m.save()

Every dimension is a named sketch constraint, or a feature property, whose
value is an expression on the model's spreadsheet ("Dims" by default), so
the saved model stays parametric in FreeCAD's window: change a cell,
recompute, and everything that reads it follows. Profiles are drawn at
their current size so the solver starts close, then held by geometric
constraints and those dimensions. Model.save() refuses to write a model
in which any sketch is not fully constrained or any feature fails.

Frames, in a sketch's own (x, y), for Body.sketch's planes in FreeCAD 1.x:
    "XY"  x = X, y = Y, normal +Z; offset moves it to z = +offset
    "XZ"  x = X, y = Z, normal -Y; offset moves it to y = -offset
    "YZ"  x = Y, y = Z, normal +X; offset moves it to x = +offset
A pad grows along the sketch's normal, a pocket cuts against it;
reversed=True flips either.
"""

from __future__ import annotations

import math
import os
import tomllib

import FreeCAD as App
import Part
import Sketcher

V = App.Vector
VERSION = "0.4.0"


# --- Expressions ---------------------------------------------------------------

class E:
    """An expression on the spreadsheet, combined with arithmetic.

    D.WIDTH / 2 - D.WALL is E("((Dims.WIDTH / 2.0) - Dims.WALL)"). Plain
    numbers and strings mix in: a string is taken as expression text.
    """

    def __init__(self, text):
        self.text = text

    @staticmethod
    def of(v):
        if isinstance(v, E):
            return v
        if isinstance(v, str):
            return E(v)
        return E(repr(float(v)))

    def _op(self, op, other, swap=False):
        a, b = (E.of(other), self) if swap else (self, E.of(other))
        return E(f"({a.text} {op} {b.text})")

    def __add__(self, o): return self._op("+", o)
    def __radd__(self, o): return self._op("+", o, True)
    def __sub__(self, o): return self._op("-", o)
    def __rsub__(self, o): return self._op("-", o, True)
    def __mul__(self, o): return self._op("*", o)
    def __rmul__(self, o): return self._op("*", o, True)
    def __truediv__(self, o): return self._op("/", o)
    def __rtruediv__(self, o): return self._op("/", o, True)
    def __neg__(self): return E(f"(-{self.text})")

    def __repr__(self):
        return f"E({self.text!r})"


def text(v):
    """An expression's text, from an E, a number or a string."""
    return E.of(v).text


class Sheet:
    """D.WIDTH is E("Dims.WIDTH"): the alias WIDTH on the sheet Dims."""

    def __init__(self, name):
        self._name = name

    def __getattr__(self, alias):
        if alias.startswith("_"):
            raise AttributeError(alias)
        return E(f"{self._name}.{alias}")


D = Sheet("Dims")


# --- The project ---------------------------------------------------------------

# The printing features fclib's helpers add, each on unless the project's
# [features] table turns it off; off, the helper builds the plain shape.
FEATURES = {
    "hole_in_hole": True,       # Body.floating_hole: bridged in layer steps
    "sacrificial_layer": True,  # Body.floating_hole, hole_in_hole off: a membrane
    "teardrop": True,           # Sketch.teardrop: a pointed top on a horizontal hole
    "bridge_step_layers": 1,    # layers per hole-in-hole step
    "sacrificial_layers": 1,    # layers in a sacrificial membrane
}


def find_project(start):
    """The freecad-project.toml in start's folder or the nearest above it."""
    d = os.path.dirname(os.path.abspath(start))
    while True:
        p = os.path.join(d, "freecad-project.toml")
        if os.path.exists(p):
            return p
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def project_settings(start):
    """(the [print] table or None, the features) of the project file found
    from start upwards. Without a [print] table nothing is printed, and
    every printing feature is off."""
    path = find_project(start)
    data = {}
    if path:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    printing = data.get("print")
    features = {**FEATURES, **data.get("features", {})}
    unknown = set(features) - set(FEATURES)
    if unknown:
        raise ValueError(f"{path}: unknown [features] {sorted(unknown)}; "
                         f"known: {sorted(FEATURES)}")
    if printing is None:
        features.update({k: False for k, v in FEATURES.items()
                         if isinstance(v, bool)})
    return printing, features


# --- Heat-set inserts ----------------------------------------------------------

FIELDS = ("d1", "d2", "length", "wall", "hole")
_INSERTS = {}       # prefix -> what insert_rows chose, for insert_hole's line


def inserts(near):
    """The insert table (inserts.toml beside fclib) with the project's
    [inserts] table on top: an entry with every field adds an insert, a
    partial one overrides the table's values. `hole` is the maker's
    figure, which a printed hole adds hole_compensation_mm to;
    `printed_hole` is the hole to draw, found by a test print, as is."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "inserts.toml"), "rb") as f:
        table = {k: dict(v, source="inserts.toml")
                 for k, v in tomllib.load(f)["inserts"].items()}
    path = find_project(near)
    if path:
        with open(path, "rb") as f:
            own = tomllib.load(f).get("inserts", {})
        for k, v in own.items():
            if k in table:
                table[k] = {**table[k], **v, "own": sorted(v)}
            elif all(x in v for x in FIELDS):
                table[k] = {**v, "source": "freecad-project.toml",
                            "own": sorted(v)}
            else:
                raise ValueError(
                    f"{path}: [inserts.\"{k}\"] is not in the table, so it "
                    f"needs every field: {', '.join(FIELDS)}")
    return table


def find_insert(spec, table):
    """An insert by name, alias or thread (its default; the project's
    default first), any case."""
    want = spec.lower()
    for k, v in table.items():
        if k.lower() == want or want in (a.lower() for a in v.get("aliases", [])):
            return k
    for k, v in sorted(table.items(), key=lambda kv: "own" not in kv[1]):
        if v.get("thread", "").lower() == want and v.get("default"):
            return k
    raise ValueError(f"no insert {spec!r}; the table has {', '.join(table)}")


def insert_rows(spec, prefix="INSERT", near=None):
    """Dims rows for a heat-set insert, to add to dims.ROWS:
    PREFIX_HOLE, _DEPTH, _LEN, _OD, _WALL, _BOSS (a boss round it) and
    _CHAMFER (the lead-in). spec is the insert's name ("M3x5.7"), an alias
    or a thread ("M3": its default). near is a file in the project
    (dims.py's __file__), to find freecad-project.toml: with a [print]
    table the hole is the maker's plus hole_compensation_mm, as printed
    vertical holes shrink (or the project's printed_hole, from a test
    print), and the wall at least min_wall_mm. The notes
    say where each number came from; a figure no one has checked against
    the insert in hand is ASSUMED."""
    near = near or os.path.join(os.getcwd(), "dims.py")
    table = inserts(near)
    key = find_insert(spec, table)
    ins = table[key]
    printing, _ = project_settings(near)
    own = ins.get("own", [])
    tested = "the project's [inserts] table"
    src = tested if own else ins["source"]
    unchecked = (f"{src}, ASSUMED until the datasheet or a test print"
                 if "hole" not in own else src)
    if "printed_hole" in own:
        hole = ins["printed_hole"]
        why = f"{key}: printed_hole, from {tested} (a test print)"
    elif printing is not None:
        comp = float(printing.get("hole_compensation_mm", 0.15))
        hole = round(ins["hole"] + comp, 3)
        why = (f"{key}: maker's hole {ins['hole']:g} + hole_compensation_mm "
               f"{comp:g} ({unchecked})")
    else:
        hole, why = ins["hole"], f"{key}: maker's hole ({unchecked})"
    depth = ins.get("depth", round(ins["length"] + 1, 3))
    wall = ins["wall"]
    if printing is not None:
        nozzle = float(printing.get("nozzle", 0.4))
        wall = max(wall, float(printing.get("min_wall_mm", 2 * nozzle)))
    _INSERTS[prefix] = (key, hole, depth)
    return [
        (f"{prefix}_HOLE", hole, why),
        (f"{prefix}_DEPTH", depth,
         f"{key}: from {tested}" if "depth" in own else
         f"{key}: length {ins['length']:g} + 1 mm for the plastic it pushes"),
        (f"{prefix}_LEN", ins["length"], f"{key}: length ({src})"),
        (f"{prefix}_OD", ins["d1"], f"{key}: knurl diameter ({src})"),
        (f"{prefix}_WALL", wall, f"{key}: least wall round the hole ({src})"),
        (f"{prefix}_BOSS", f"={prefix}_HOLE + 2 * {prefix}_WALL",
         "a boss round the insert"),
        (f"{prefix}_CHAMFER", 0.5, "45 deg lead-in at the hole"),
    ]


# --- The model -----------------------------------------------------------------

class Model:
    """A new document with its spreadsheet, written by save().

    rows: (alias, value or "=formula", note) in millimetres; a formula
    names other aliases (`"=WIDTH / 2 - WALL"`). Column A is the alias,
    B the value, C the note.

    The project's freecad-project.toml, found from the model's folder
    upwards, gives the printing helpers their profile and [features].
    """

    def __init__(self, path, rows, sheet="Dims"):
        self.path = os.path.abspath(path)
        self.printing, self.features = project_settings(self.path)
        name = os.path.splitext(os.path.basename(path))[0]
        self.doc = App.newDocument(name)
        self.sheet = self.doc.addObject("Spreadsheet::Sheet", sheet)
        self.sheet.set("A1", "alias")
        self.sheet.set("B1", "value")
        self.sheet.set("C1", "note")
        seen = set()
        for i, row in enumerate(rows, 2):
            alias, value = row[0], row[1]
            note = row[2] if len(row) > 2 else ""
            if alias in seen:
                raise ValueError(f"alias {alias} appears twice in the rows")
            seen.add(alias)
            self.sheet.set(f"A{i}", alias)
            self.sheet.set(f"B{i}", value if isinstance(value, str)
                           else repr(float(value)))
            if note:
                self.sheet.set(f"C{i}", "'" + note)
            try:
                self.sheet.setAlias(f"B{i}", alias)
            except ValueError:
                raise ValueError(
                    f"{alias!r} is not a valid alias: it must not look like a "
                    "cell (A1) or a unit (W, H, T, mm, deg...); use names "
                    "like WIDTH, HOLE_D") from None
        self.doc.recompute()
        self.n = 0

    def ev(self, expr):
        """An expression's value now, as a float (millimetres or degrees)."""
        q = self.sheet.evalExpression(text(expr))
        return float(q.Value) if hasattr(q, "Value") else float(q)

    def body(self, name, solids=1):
        """A PartDesign body. It must be one solid: a feature that would
        leave a piece standing apart (a pad touching nothing) fails. A part
        meant to be several pieces says how many, `solids=2`."""
        return Body(self, name, solids)

    def group(self, name, objects):
        g = self.doc.addObject("App::DocumentObjectGroup", name)
        g.Label = name
        for o in objects:
            g.addObject(o.body if isinstance(o, Body) else o)
        return g

    def problems(self):
        """Every reason this model is not ready, as text lines."""
        self.doc.recompute()
        out = []
        for o in self.doc.Objects:
            if "Invalid" in o.State or "Error" in o.State:
                out.append(f"{o.Label}: failed to recompute ({', '.join(o.State)})")
                if "multiple solids" in o.getStatusString():
                    out.append(
                        f"{o.Label}: its result is a piece standing apart "
                        "from the rest of the part, touching nothing. Make "
                        "it stand on the part's material, as printed; if the "
                        "part is meant to be separate pieces, say how many: "
                        "m.body(name, solids=N)")
            if o.TypeId == "Sketcher::SketchObject":
                out += [f"{o.Label}: {p}" for p in sketch_problems(o)]
            if o.TypeId == "PartDesign::Body" and not o.Shape.isNull():
                want = getattr(o, "Solids", 1)
                got = len(o.Shape.Solids)
                if got != want:
                    out.append(f"{o.Label}: {got} solid(s), not {want}: "
                               + pieces(o.Shape))
        return out

    def save(self):
        """Recompute, refuse on any problem, then write the file."""
        bad = self.problems()
        if bad:
            import sys
            for line in bad:
                print("problem:", line)
            print(f"recompute failed: {len(bad)} problem(s); {self.path} "
                  "not written")
            # freecadcmd drops buffered output when the script exits.
            sys.stdout.flush()
            raise SystemExit(1)
        show_finished(self.doc)
        self.doc.saveAs(self.path)
        print("wrote", self.path)


def pieces(shape, which=None):
    """Solids of a shape (all, or those `which` keeps), largest first: each
    one's volume, its extent, and whether it touches another, to say where
    a stray piece is."""
    sols = shape.Solids
    out = []
    for sol in sorted(sols, key=lambda x: -x.Volume):
        if which and not which(sol):
            continue
        bb = sol.BoundBox
        alone = len(sols) > 1 and all(
            sol.distToShape(o)[0] > 1e-6 for o in sols if not o.isSame(sol))
        out.append(f"{sol.Volume:.0f} mm3 at x {bb.XMin:.1f}..{bb.XMax:.1f}"
                   f" y {bb.YMin:.1f}..{bb.YMax:.1f} z {bb.ZMin:.1f}.."
                   f"{bb.ZMax:.1f}" + (", touching nothing" if alone else ""))
    return "; ".join(out)


def finished(doc):
    """The objects a person looks at: every Body, and every shape no other
    shape is built from (an imported part, a Part primitive), outside the
    bodies. Sketches, datums and features inside a body are not."""
    out = []
    for o in doc.Objects:
        if o.TypeId == "PartDesign::Body":
            out.append(o)
            continue
        if not hasattr(o, "Shape") or o.TypeId.startswith(
                ("Sketcher::", "PartDesign::", "App::Origin", "App::Line",
                 "App::Plane", "Spreadsheet::")) or o.getParentGeoFeatureGroup():
            continue
        users = [u for u in o.InList if u.TypeId not in
                 ("App::DocumentObjectGroup", "App::Part")]
        if not users:
            out.append(o)
    return out


def show_finished(doc):
    """Show what a person looks at and hide the rest, as FreeCAD's window
    would. A model built headless otherwise saves everything hidden."""
    keep = {o.Name for o in finished(doc)}
    for o in doc.Objects:
        if o.TypeId == "PartDesign::Body" and o.Tip is not None:
            keep.add(o.Tip.Name)
    for o in doc.Objects:
        if "Visibility" in o.PropertiesList and o.TypeId not in (
                "App::DocumentObjectGroup", "App::Part"):
            o.Visibility = o.Name in keep


def sketch_problems(sk):
    """Why a sketch is not fully constrained and clean, if it is not."""
    out = []
    sk.solve()
    for kind in ("Conflicting", "Redundant", "PartiallyRedundant",
                 "Malformed"):
        ids = list(getattr(sk, f"{kind}Constraints", []) or [])
        if ids:
            out.append(f"{kind.lower()} constraints {ids}")
    if not sk.FullyConstrained:
        out.append(f"not fully constrained ({sk.DoF} degrees of freedom)")
    return out


# --- Bodies and features -------------------------------------------------------

class Body:
    def __init__(self, model, name, solids=1):
        self.m = model
        self.doc = model.doc
        self.body = self.doc.addObject("PartDesign::Body", name)
        self.body.Label = name
        # FreeCAD's default lets a feature add a second, separate solid
        # without complaint: a lip standing on nothing then exports as a
        # loose piece. One solid unless the part says otherwise.
        self.body.AllowCompound = solids != 1
        if solids != 1:
            self.body.addProperty("App::PropertyInteger", "Solids", "fclib",
                                  "How many separate pieces this part is")
            self.body.Solids = solids
        self.name = name
        self.n = 0

    def _plane(self, role):
        return next(f for f in self.body.Origin.OriginFeatures
                    if f.Role == f"{role}_Plane")

    def _name(self, label):
        self.n += 1
        return f"{self.name}_{self.n:02d}_{label}"

    def sketch(self, label, plane="XY", offset=None):
        """A sketch on a base plane, moved `offset` along its normal (an
        expression). See the module docstring for each plane's frame."""
        sk = self.body.newObject("Sketcher::SketchObject", self._name(label))
        sk.Label = label
        sk.AttachmentSupport = [(self._plane(plane), "")]
        sk.MapMode = "FlatFace"
        if offset is not None:
            sk.setExpression(".AttachmentOffset.Base.z", text(offset))
        sk.Visibility = False
        return Sketch(sk, self.m.ev, self.m)

    def sketch_on(self, label, feature, face_pick):
        """A sketch on a face of `feature`, the one face_pick(face) accepts,
        chosen now by geometry and stored by name. Prefer base planes with
        offsets: a face's name can change when an earlier feature does."""
        self.doc.recompute()
        faces = [f"Face{i + 1}" for i, f in enumerate(feature.Shape.Faces)
                 if face_pick(f)]
        if len(faces) != 1:
            raise ValueError(f"{label}: face_pick chose {len(faces)} faces")
        sk = self.body.newObject("Sketcher::SketchObject", self._name(label))
        sk.Label = label
        sk.AttachmentSupport = [(feature, faces[0])]
        sk.MapMode = "FlatFace"
        sk.Visibility = False
        return Sketch(sk, self.m.ev, self.m)

    def _feature(self, kind, label, s, length=None, reversed_=False,
                 taper=None, midplane=False, through_all=False):
        f = self.body.newObject(f"PartDesign::{kind}", self._name(label))
        f.Label = label
        f.Profile = s.sk
        if through_all:
            f.Type = "ThroughAll"
        elif length is not None:
            f.setExpression("Length", text(length))
        f.Reversed = reversed_
        if midplane:
            f.SideType = "Symmetric"
        if taper is not None:
            f.setExpression("TaperAngle", text(taper))
        return f

    def pad(self, label, s, length, reversed=False, taper=None,
            midplane=False):
        """Extrude along the sketch's normal (against it when reversed).
        A negative taper narrows the pad as it grows."""
        return self._feature("Pad", label, s, length, reversed, taper,
                             midplane)

    def pocket(self, label, s, length=None, reversed=False, taper=None,
               midplane=False, through_all=False):
        """Cut against the sketch's normal (along it when reversed). A
        negative taper narrows the cut as it goes in: taper=-45 gives a
        45 degree countersink or a printable 45 degree ceiling."""
        return self._feature("Pocket", label, s, length, reversed, taper,
                             midplane, through_all)

    def revolve(self, label, s, angle=360, axis="V_Axis", groove=False):
        """Turn the profile about the sketch's own axis (V_Axis: sketch y,
        H_Axis: sketch x). groove=True cuts instead of adding."""
        f = self.body.newObject(
            f"PartDesign::{'Groove' if groove else 'Revolution'}",
            self._name(label))
        f.Label = label
        f.Profile = s.sk
        f.ReferenceAxis = (s.sk, [axis])
        f.setExpression("Angle", text(angle))
        return f

    def _dress(self, kind, prop, label, size, pick):
        # A dress-up feature works on the body's last feature, its Tip: the
        # shape as it stands, with every pad and pocket so far.
        self.doc.recompute()
        tip = self.body.Tip
        edges = [f"Edge{i + 1}" for i, e in enumerate(tip.Shape.Edges)
                 if pick(e)]
        if not edges:
            raise ValueError(f"{label}: pick chose no edges")
        f = self.body.newObject(f"PartDesign::{kind}", self._name(label))
        f.Label = label
        f.Base = (tip, edges)
        f.setExpression(prop, text(size))
        return f

    def fillet(self, label, radius, pick):
        """Round the edges of the body as it stands that pick(edge)
        accepts, chosen now by geometry and stored by name."""
        return self._dress("Fillet", "Radius", label, radius, pick)

    def chamfer(self, label, size, pick):
        """Chamfer, at 45 degrees, the edges pick(edge) accepts."""
        return self._dress("Chamfer", "Size", label, size, pick)

    def mirror(self, label, features, plane="YZ"):
        """Mirror features across a base plane of the body."""
        f = self.body.newObject("PartDesign::Mirrored", self._name(label))
        f.Label = label
        f.Originals = list(features)
        f.MirrorPlane = (self._plane(plane), [""])
        return f

    def floating_hole(self, label, d, cavity, depth=None, plane="XY", at=0,
                      up=True, cx=0, cy=0, octagon=None):
        """A hole of diameter d that starts on the ceiling of a larger
        cavity as printed: a counterbore printed face-down, a nut pocket
        or a recess with a hole above it. The cavity is already cut; its
        ceiling lies at offset `at` on `plane`, and the hole runs `depth`
        on from there (None: through all), up as printed: along the
        plane's normal when up is True. cavity is the cavity's diameter,
        or (w, h) for a rectangle, centred on (cx, cy) like the hole.

        hole_in_hole on: the hole starts in layer steps, each
        bridge_step_layers x layer_height tall: a slot the hole's width
        across the cavity's shorter side, then a square, then (octagon,
        by default for holes from 8 mm) an octagon, each bridged from the
        last. Else sacrificial_layer on: a membrane sacrificial_layers
        thick closes the hole's start, to drill out after printing. Else
        the hole starts in mid-air. Returns the features."""
        f, p = self.m.features, self.m.printing or {}
        lh = float(p.get("layer_height", 0.2))
        sign = 1 if up else -1
        feats = []

        def cut(name, k, step_h, profile):
            s = self.sketch(name, plane, offset=E.of(at) + sign * k * step_h)
            profile(s)
            feats.append(self.pocket(name, s, step_h, reversed=up))

        start = 0.0
        if f["hole_in_hole"]:
            t = f["bridge_step_layers"] * lh
            octagon = self.m.ev(d) >= 8 if octagon is None else octagon
            if isinstance(cavity, tuple):
                w, h = cavity
                across = (w, d) if self.m.ev(w) <= self.m.ev(h) else (d, h)
            else:       # the chord the hole's width wide, corners on the circle
                across = (d, f"sqrt({text(cavity)} ^ 2 - {text(d)} ^ 2)")
            cut(f"{label}_slot", 0, t,
                lambda s: s.rect(*across, cx, cy, f"{label}_slot"))
            cut(f"{label}_square", 1, t,
                lambda s: s.rect(d, d, cx, cy, f"{label}_square"))
            if octagon:
                r, q = E.of(d) / 2, E.of(d) / 2 * "(sqrt(2) - 1)"
                pts = [(r, -q), (r, q), (q, r), (-q, r),
                       (-r, q), (-r, -q), (-q, -r), (q, -r)]
                cut(f"{label}_octagon", 2, t, lambda s: s.polygon(
                    [(E.of(cx) + x, E.of(cy) + y) for x, y in pts],
                    f"{label}_octagon"))
            how = (f"hole-in-hole, {2 + bool(octagon)} steps of "
                   f"{t:g} mm")
        elif f["sacrificial_layer"]:
            start = f["sacrificial_layers"] * lh
            how = f"a sacrificial layer {start:g} mm thick: drill it out"
        else:
            how = "plain: it starts in mid-air"
        s = self.sketch(label, plane, offset=E.of(at) + sign * start)
        s.circle(d, cx, cy, label)
        if depth is None:
            feats.append(self.pocket(label, s, through_all=True, reversed=up))
        else:
            feats.append(self.pocket(label, s, E.of(depth) - start,
                                     reversed=up))
        print(f"{self.name} {label}: {how}")
        return feats

    def insert_hole(self, label, prefix="INSERT", centres=((0, 0),),
                    plane="XY", at=0, reversed=False):
        """Holes for the heat-set insert insert_rows(spec, prefix) put on
        the sheet, one at each (x, y) in centres: PREFIX_HOLE across,
        PREFIX_DEPTH deep, with a 45 degree lead-in PREFIX_CHAMFER deep.
        Like pocket(), it cuts from a sketch at offset `at` on `plane`,
        against the plane's normal unless reversed."""
        P = Sheet(self.m.sheet.Name)
        hole, depth, cham = (getattr(P, f"{prefix}_{k}")
                             for k in ("HOLE", "DEPTH", "CHAMFER"))
        s = self.sketch(label, plane, offset=at)
        for i, (x, y) in enumerate(centres):
            s.circle(hole, x, y, f"{label}{i}")
        f = self.pocket(label, s, depth, reversed=reversed)
        s = self.sketch(f"{label}_lead", plane, offset=at)
        for i, (x, y) in enumerate(centres):
            s.circle(hole + 2 * cham, x, y, f"{label}_lead{i}")
        lead = self.pocket(f"{label}_lead", s, cham, reversed=reversed,
                           taper=-45)
        key = _INSERTS.get(prefix, ("insert",))[0]
        print(f"{self.name} {label}: {key} insert x {len(centres)}, hole "
              f"{self.m.ev(hole):g} mm, {self.m.ev(depth):g} deep")
        return [f, lead]

    @property
    def shape(self):
        self.doc.recompute()
        return self.body.Shape


# --- Running in FreeCAD's window -----------------------------------------------

def gui_run(fn):
    """Run fn() in FreeCAD's window, started by `run.sh --gui`, then close
    the window. What fn returns (a list of lines) and then "ok", or the
    traceback, goes to the log run.sh prints: the window's own output is
    lost."""
    import traceback
    import FreeCADGui as Gui
    log = os.environ.get("FCLIB_LOG")
    try:
        lines = fn() or []
        out = "".join(f"{line}\n" for line in lines) + "ok\n"
    except Exception:
        out = traceback.format_exc()
    if log:
        with open(log, "w") as f:
            f.write(out)
    else:
        print(out)
    # A document left open with changes makes closing the window ask to
    # save them, and the question waits for ever: close every one unsaved.
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    from PySide import QtCore
    QtCore.QTimer.singleShot(200, Gui.getMainWindow().close)


# --- Laying a part on the bed -----------------------------------------------

AXES = {"+z": V(0, 0, 1), "-z": V(0, 0, -1), "+x": V(1, 0, 0),
        "-x": V(-1, 0, 0), "+y": V(0, 1, 0), "-y": V(0, -1, 0)}


def laid_out(shape, up="+z"):
    """A copy of the shape turned so its own `up` axis points +Z, lowered
    onto z = 0 and centred on the origin: as it lies on a printer's bed."""
    s = shape.copy()
    rot = App.Rotation(AXES[up], V(0, 0, 1))
    s.Placement = App.Placement(V(), rot).multiply(s.Placement)
    b = s.BoundBox
    s.translate(V(-(b.XMin + b.XMax) / 2, -(b.YMin + b.YMax) / 2, -b.ZMin))
    return s


# --- Edge and face pickers -----------------------------------------------------

def edges_at(axis, value, tol=1e-6):
    """Edges lying wholly at axis ("x", "y", "z") = value."""
    def pick(e):
        return all(abs(getattr(v.Point, axis) - value) < tol
                   for v in e.Vertexes)
    return pick


def edges_along(axis, tol=1e-6):
    """Straight edges parallel to an axis ("x", "y", "z")."""
    def pick(e):
        if not isinstance(e.Curve, Part.Line):
            return False
        d = e.Vertexes[-1].Point - e.Vertexes[0].Point
        return all(abs(getattr(d, a)) < tol for a in "xyz" if a != axis)
    return pick


def face_at(axis, value, tol=1e-6):
    """A planar face lying at axis = value."""
    def pick(f):
        b = f.BoundBox
        lo, hi = getattr(b, f"{axis.upper()}Min"), getattr(b, f"{axis.upper()}Max")
        return abs(lo - value) < tol and abs(hi - value) < tol
    return pick


# --- Sketches ------------------------------------------------------------------

class Sketch:
    """Fully constrained profiles whose dimensions are spreadsheet
    expressions. Every dimension is a named constraint: `<label>_<what>`,
    numbered, which FreeCAD shows when the sketch is opened."""

    def __init__(self, sketch, evaluate, model=None):
        self.sk = sketch
        self.ev = evaluate
        self.m = model
        self.n = 0

    # Low level, for custom profiles: add geometry with self.sk.addGeometry,
    # geometric constraints with c(), dimensions with dim(); then full().

    def c(self, *args):
        """A geometric constraint: c("Coincident", g1, 2, g2, 1)."""
        return self.sk.addConstraint(Sketcher.Constraint(*args))

    def dim(self, kind, *refs, expr, label):
        """A named dimensional constraint driven by an expression. An
        Angle's expression is in degrees (the sheet's unit); the
        constraint is stored in radians."""
        value = self.ev(expr)
        if kind == "Angle":
            value = math.radians(value)
        i = self.sk.addConstraint(Sketcher.Constraint(kind, *refs, value))
        self.n += 1
        name = f"{label}_{self.n}"
        self.sk.renameConstraint(i, name)
        self.sk.setExpression(f".Constraints.{name}", text(expr))
        return i

    def _is_zero(self, expr):
        return text(expr).strip("() ") in ("0", "0.0")

    def place(self, geo, pos, x, y, label):
        """Fix a point at (x, y), given as expressions. A literal zero puts
        the point on the axis instead of a zero-length dimension."""
        self.place_one(geo, pos, "x", x, label)
        self.place_one(geo, pos, "y", y, label)

    def place_one(self, geo, pos, axis, expr, label):
        """Fix one coordinate ("x" or "y") of a point."""
        kind, line = {"x": ("DistanceX", -2), "y": ("DistanceY", -1)}[axis]
        if self._is_zero(expr):
            self.c("PointOnObject", geo, pos, line)
        else:
            self.dim(kind, -1, 1, geo, pos, expr=expr, label=label)

    def _centre(self, cx, cy, label):
        p = self.sk.addGeometry(
            Part.Point(V(self.ev(cx), self.ev(cy), 0)), True)
        self.place(p, 1, cx, cy, label)
        return p

    def full(self, label=""):
        """Raise unless the sketch so far is fully constrained and clean.
        Call it after a custom profile; the library's profiles are."""
        bad = sketch_problems(self.sk)
        if bad:
            raise ValueError(f"{self.sk.Label} {label}: " + "; ".join(bad))

    # Profiles. Sizes and centres are expressions (E, numbers or strings).

    def rect(self, w, h, cx, cy, label):
        """A w x h rectangle centred on (cx, cy)."""
        W, H, CX, CY = (self.ev(e) for e in (w, h, cx, cy))
        pts = [V(CX - W / 2, CY - H / 2, 0), V(CX + W / 2, CY - H / 2, 0),
               V(CX + W / 2, CY + H / 2, 0), V(CX - W / 2, CY + H / 2, 0)]
        lines = [self.sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % 4]))
                 for i in range(4)]
        for a, b in zip(lines, lines[1:] + lines[:1]):
            self.c("Coincident", a, 2, b, 1)
        self.c("Horizontal", lines[0])
        self.c("Horizontal", lines[2])
        self.c("Vertical", lines[1])
        self.c("Vertical", lines[3])
        self.dim("DistanceX", lines[0], 1, lines[0], 2, expr=w,
                 label=f"{label}_w")
        self.dim("DistanceY", lines[1], 1, lines[1], 2, expr=h,
                 label=f"{label}_h")
        p = self._centre(cx, cy, f"{label}_c")
        self.c("Symmetric", lines[0], 1, lines[1], 2, p, 1)
        return lines

    def rounded_rect(self, w, h, r, cx, cy, label):
        """A w x h rectangle with corners of radius r, centred on (cx, cy).
        r must be less than half the shorter side."""
        W, H, R, CX, CY = (self.ev(e) for e in (w, h, r, cx, cy))
        x0, x1, y0, y1 = CX - W / 2, CX + W / 2, CY - H / 2, CY + H / 2
        add = self.sk.addGeometry

        def arc(x, y, a0, a1):
            return add(Part.ArcOfCircle(Part.Circle(V(x, y, 0), V(0, 0, 1), R),
                                        a0, a1))

        L0 = add(Part.LineSegment(V(x0 + R, y0, 0), V(x1 - R, y0, 0)))
        A0 = arc(x1 - R, y0 + R, -math.pi / 2, 0)
        L1 = add(Part.LineSegment(V(x1, y0 + R, 0), V(x1, y1 - R, 0)))
        A1 = arc(x1 - R, y1 - R, 0, math.pi / 2)
        L2 = add(Part.LineSegment(V(x1 - R, y1, 0), V(x0 + R, y1, 0)))
        A2 = arc(x0 + R, y1 - R, math.pi / 2, math.pi)
        L3 = add(Part.LineSegment(V(x0, y1 - R, 0), V(x0, y0 + R, 0)))
        A3 = arc(x0 + R, y0 + R, math.pi, 3 * math.pi / 2)
        ring = [L0, A0, L1, A1, L2, A2, L3, A3]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            self.c("Tangent", a, 2, b, 1)
        self.c("Horizontal", L0)
        self.c("Horizontal", L2)
        self.c("Vertical", L1)
        self.c("Vertical", L3)
        for a in (A1, A2, A3):
            self.c("Equal", A0, a)
        self.dim("Radius", A0, expr=r, label=f"{label}_r")
        self.dim("DistanceX", L3, 1, L1, 1, expr=w, label=f"{label}_w")
        self.dim("DistanceY", L0, 1, L2, 1, expr=h, label=f"{label}_h")
        p = self._centre(cx, cy, f"{label}_c")
        self.c("Symmetric", A0, 3, A2, 3, p, 1)
        return ring

    def circle(self, d, cx, cy, label):
        """A circle of diameter d centred on (cx, cy)."""
        c = self.sk.addGeometry(Part.Circle(
            V(self.ev(cx), self.ev(cy), 0), V(0, 0, 1), self.ev(d) / 2))
        self.dim("Diameter", c, expr=d, label=f"{label}_d")
        self.place(c, 3, cx, cy, f"{label}_c")
        return c

    def teardrop(self, d, cx, cy, label, up="+y"):
        """A hole of diameter d centred on (cx, cy) for a horizontal hole,
        its top drawn to a point: two flanks at the profile's
        max_overhang_deg from vertical, tangent to the circle, meeting
        over its centre. `up` is the sketch direction ("+y", "-y", "+x",
        "-x") that faces up as printed. With teardrop off in [features],
        or no [print] table, a plain circle."""
        m = self.m
        if m is None or not m.features["teardrop"]:
            return self.circle(d, cx, cy, label)
        a = float(m.printing.get("max_overhang_deg", 45))
        theta = {"+x": 0, "+y": 90, "-x": 180, "-y": 270}[up]
        D_, CX, CY = (self.ev(e) for e in (d, cx, cy))
        r = D_ / 2
        rad = math.radians
        apex = V(CX, CY, 0) + V(math.cos(rad(theta)),
                                math.sin(rad(theta)), 0) * (r / math.sin(rad(a)))
        add = self.sk.addGeometry
        circle = Part.Circle(V(CX, CY, 0), V(0, 0, 1), r)
        # The arc runs from the left flank's tangent point round the
        # bottom to the right flank's; each flank runs to the apex.
        arc = add(Part.ArcOfCircle(circle, rad(theta - a + 90),
                                   rad(theta + a - 90 + 360)))
        t_left = circle.value(rad(theta - a + 90))
        t_right = circle.value(rad(theta + a - 90))
        right = add(Part.LineSegment(t_right, apex))
        left = add(Part.LineSegment(apex, t_left))
        self.c("Tangent", right, 1, arc, 2)
        self.c("Tangent", arc, 1, left, 2)
        self.c("Coincident", right, 2, left, 1)
        self.dim("Diameter", arc, expr=d, label=f"{label}_d")
        self.place(arc, 3, cx, cy, f"{label}_c")
        # The apex over the centre, and one flank's angle: the other
        # follows from the tangents.
        if theta in (90, 270):
            self.place_one(right, 2, "x", cx, f"{label}_apex")
        else:
            self.place_one(right, 2, "y", cy, f"{label}_apex")
        flank = (theta + a + 180) % 360 - 180      # the solver's range
        self.dim("Angle", right, expr=repr(float(flank)),
                 label=f"{label}_flank")
        return [arc, right, left]

    def slot(self, w, h, cx, cy, label):
        """A horizontal slot: w long overall, h wide, fully rounded ends."""
        W, H, CX, CY = (self.ev(e) for e in (w, h, cx, cy))
        R = H / 2
        add = self.sk.addGeometry
        L0 = add(Part.LineSegment(V(CX - W / 2 + R, CY - R, 0),
                                  V(CX + W / 2 - R, CY - R, 0)))
        A0 = add(Part.ArcOfCircle(Part.Circle(V(CX + W / 2 - R, CY, 0),
                                              V(0, 0, 1), R),
                                  -math.pi / 2, math.pi / 2))
        L1 = add(Part.LineSegment(V(CX + W / 2 - R, CY + R, 0),
                                  V(CX - W / 2 + R, CY + R, 0)))
        A1 = add(Part.ArcOfCircle(Part.Circle(V(CX - W / 2 + R, CY, 0),
                                              V(0, 0, 1), R),
                                  math.pi / 2, 3 * math.pi / 2))
        ring = [L0, A0, L1, A1]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            self.c("Tangent", a, 2, b, 1)
        self.c("Horizontal", L0)
        self.c("Equal", A0, A1)
        self.dim("Diameter", A0, expr=h, label=f"{label}_h")
        self.dim("DistanceX", A1, 3, A0, 3, expr=E.of(w) - E.of(h),
                 label=f"{label}_w")
        p = self._centre(cx, cy, f"{label}_c")
        self.c("Symmetric", A0, 3, A1, 3, p, 1)
        return ring

    def outline(self, points, label):
        """A closed outline through points [(x, y) or (x, y, r), ...], each
        an expression; r rounds that corner with an arc tangent to both
        edges. Every corner is dimensioned from the sketch origin on a
        construction polygon, and every radius is named, so the outline is
        fully constrained. A radius in the sketch survives every resize; a
        fillet feature picks edges by name and may not. Radii must leave
        some straight edge between neighbouring arcs."""
        pts = [(p[0], p[1], p[2] if len(p) > 2 else 0) for p in points]
        xy = [V(self.ev(x), self.ev(y), 0) for x, y, _ in pts]
        n = len(pts)
        area = sum(xy[i].x * xy[(i + 1) % n].y - xy[(i + 1) % n].x * xy[i].y
                   for i in range(n))
        if area < 0:            # work counter-clockwise; labels keep order
            order = list(reversed(range(n)))
        else:
            order = list(range(n))
        P = [xy[i] for i in order]
        R = [self.ev(pts[i][2]) if not self._is_zero(pts[i][2]) else 0.0
             for i in order]
        add = self.sk.addGeometry

        # The construction polygon, every corner placed from the origin.
        cons = [add(Part.LineSegment(P[i], P[(i + 1) % n]), True)
                for i in range(n)]
        for a, b in zip(cons, cons[1:] + cons[:1]):
            self.c("Coincident", a, 2, b, 1)
        for k, i in enumerate(order):
            self.place(cons[k], 1, pts[i][0], pts[i][1], f"{label}_p{i}")

        # Where each corner's edges end: at the corner, or at an arc's
        # tangent points.
        ends = []
        for k in range(n):
            p, prev, nxt = P[k], P[k - 1], P[(k + 1) % n]
            if R[k] <= 0:
                ends.append((p, p, None))
                continue
            u1 = (prev - p).normalize()
            u2 = (nxt - p).normalize()
            half = math.acos(max(-1.0, min(1.0, u1.dot(u2)))) / 2
            t = R[k] / math.tan(half)
            t1, t2 = p + u1 * t, p + u2 * t
            centre = p + (u1 + u2).normalize() * (R[k] / math.sin(half))
            convex = (p - prev).cross(nxt - p).z > 0
            a1 = math.atan2(t1.y - centre.y, t1.x - centre.x)
            a2 = math.atan2(t2.y - centre.y, t2.x - centre.x)
            start, end = (a1, a2) if convex else (a2, a1)
            while end <= start:
                end += 2 * math.pi
            arc = add(Part.ArcOfCircle(
                Part.Circle(centre, V(0, 0, 1), R[k]), start, end))
            ends.append((t1, t2, (arc, convex)))

        # The edges, each lying on its construction line.
        lines = []
        for k in range(n):
            a = ends[k][1]
            b = ends[(k + 1) % n][0]
            ln = add(Part.LineSegment(a, b))
            self.c("PointOnObject", ln, 1, cons[k])
            self.c("PointOnObject", ln, 2, cons[k])
            lines.append(ln)
        for k in range(n):
            incoming, outgoing = lines[k - 1], lines[k]
            arc = ends[k][2]
            if arc is None:
                self.c("Coincident", incoming, 2, outgoing, 1)
                continue
            arc, convex = arc
            first, last = (1, 2) if convex else (2, 1)
            self.c("Tangent", incoming, 2, arc, first)
            self.c("Tangent", arc, last, outgoing, 1)
            i = order[k]
            self.dim("Radius", arc, expr=pts[i][2], label=f"{label}_r{i}")
        return lines

    def polygon(self, points, label):
        """A closed outline through points [(x, y), ...], each an
        expression: every vertex is dimensioned from the sketch origin.
        Use it for outlines no other profile draws (an L, a gusset, a
        revolve's half-section); draw it so no edge has zero length."""
        pts = [V(self.ev(x), self.ev(y), 0) for x, y in points]
        n = len(pts)
        lines = [self.sk.addGeometry(Part.LineSegment(pts[i], pts[(i + 1) % n]))
                 for i in range(n)]
        for a, b in zip(lines, lines[1:] + lines[:1]):
            self.c("Coincident", a, 2, b, 1)
        for i, (x, y) in enumerate(points):
            self.place(lines[i], 1, x, y, f"{label}_p{i}")
        return lines


# --- Design-intent checks --------------------------------------------------------

class Checks:
    """PASS and FAIL lines, and a last line that is PASS alone only when
    every check passed (make.sh greps for exactly that):

        c = fclib.Checks()
        c("wall", t >= 2, f"{t:.2f} mm")
        c.done()            # prints PASS or "n FAIL", exits 0 or 1
    """

    def __init__(self):
        self.failures = []

    def __call__(self, name, ok, detail=""):
        print(("PASS" if ok else "FAIL"), name, "-", detail)
        if not ok:
            self.failures.append(name)
        return ok

    def done(self):
        import sys
        print("PASS" if not self.failures else f"{len(self.failures)} FAIL")
        # freecadcmd drops buffered output when the script calls sys.exit.
        sys.stdout.flush()
        sys.exit(1 if self.failures else 0)


def open_model(path):
    """Open and recompute a model; return it and value(alias) -> float.
    Raises if anything failed: a failed feature keeps its last good shape,
    so measuring it would measure the previous model."""
    doc = App.openDocument(os.path.abspath(path))
    doc.recompute()
    bad = [o.Label for o in doc.Objects
           if "Invalid" in o.State or "Error" in o.State]
    if bad:
        raise RuntimeError("did not recompute: " + ", ".join(bad))
    sheet = next(o for o in doc.Objects if o.TypeId == "Spreadsheet::Sheet")

    def value(alias):
        q = getattr(sheet, alias)
        return float(q.Value) if hasattr(q, "Value") else float(q)

    return doc, value


def set_cells(doc, **values):
    """Set spreadsheet aliases (WIDTH=60) and recompute, without saving:
    for a check that the model survives a resize."""
    sheet = next(o for o in doc.Objects if o.TypeId == "Spreadsheet::Sheet")
    for alias, value in values.items():
        sheet.set(sheet.getCellFromAlias(alias), repr(float(value)))
    doc.recompute()
    return [o.Label for o in doc.Objects
            if "Invalid" in o.State or "Error" in o.State]


def overlaps(shapes, min_volume=0.01):
    """[(label_a, label_b, volume)] for every pair of {label: shape} whose
    solids share more than min_volume mm3. Exact, on the solids."""
    from itertools import combinations
    out = []
    for (la, a), (lb, b) in combinations(shapes.items(), 2):
        if not a.BoundBox.intersect(b.BoundBox):
            continue
        vol = a.common(b).Volume
        if vol > min_volume:
            out.append((la, lb, vol))
    return out


def gap(a, b):
    """The smallest distance between two shapes; 0 when they touch or
    overlap."""
    return a.distToShape(b)[0]


def sweep(moving, fixed, direction, distance, step=0.5):
    """The worst overlap (mm3) of `moving` with `fixed` as it travels
    `distance` along `direction`, checked every `step` mm: whether a part
    can go in that way, or a mechanism moves clear."""
    d = V(direction).normalize()
    n = max(1, int(abs(distance) / step))
    return max(moving.translated(d * (distance * i / n)).common(fixed).Volume
               for i in range(n + 1))
