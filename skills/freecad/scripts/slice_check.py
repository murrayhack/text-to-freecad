"""Slices exported parts in OrcaSlicer with the person's own printer,
process and filament, and reports what the slicer makes of them.

    sh run.sh slice_check.py OUT_DIR [--part NAME ...]
        [--profile freecad-project.toml]
    sh run.sh slice_check.py --show PROJECT.3mf

The settings come from an OrcaSlicer project (.3mf) the person saved with
their printer, process and filament selected: the [slicer] table of
freecad-project.toml names it. Its model is ignored. --show prints what a
project holds, to confirm it with the person before using it.

Each part's 3MF in OUT_DIR/3MF (else its STL in OUT_DIR/STL), exported
laid out (export.py --laid-out), is put into a copy of that project in
place of its model, at the centre of the bed, and sliced. The copy and its
G-code are kept in OUT_DIR/SLICE: the person can open the copy in
OrcaSlicer and print it as checked.

  profile     the project agrees with the [print] table: nozzle, layer
              height, build volume, material, supports. A mismatch fails:
              the checks would judge one printer and the slicer another
  sliced      the slicer ran; print time and filament
  mid-air     a region whose first layer has nothing under any of it in the
              layer before: a piece standing on nothing (a failure)
  overhang    walls the slicer prints as overhangs, by height and place
              (warnings: some are fine, like a steep chamfer)
  bridges     bridges over air, by place (their spans are print_check.py's
              to judge: a bridge's lines run on into the walls each side)
  support     support the slicer added; with supports = false, a failure

Places are in the part's frame as it lies on the bed: z up from the bed,
x and y from the centre of its box, the frame print_check.py reports in.

The last line leads with the state: OK (exit 0; warnings may remain),
FAILED (exit 1), NOT CHECKED (exit 3: no [slicer] table, no OrcaSlicer, no
exported part). It checks one OrcaSlicer, the one found here: another
version on the person's machine can slice differently.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile

ORCA_PATHS = [
    "/Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer",
    "orca-slicer", "OrcaSlicer", "orcaslicer",
]
SUPPORT = ("Support", "Support interface", "Support transition")
# Files of a project that belong to its model, not its settings: dropped
# when the model is swapped for a part.
KEEP = ("[Content_Types].xml", "Metadata/project_settings.config",
        "Metadata/slice_info.config", "Metadata/filament_sequence.json")

results = []


def out(status, what, detail=""):
    results.append(status)
    print(f"{status} {what}" + (f" - {detail}" if detail else ""))


def finish(state=None):
    if state is None:
        if "FAIL" in results:
            state = "FAILED"
        else:
            n = results.count("WARN")
            print(f"OK: {n} warning(s)" if n else "OK")
            sys.stdout.flush()
            sys.exit(0)
    print(state)
    sys.stdout.flush()
    sys.exit({"FAILED": 1}.get(state.split(":")[0], 3))


def find_toml(start, explicit):
    if explicit:
        return os.path.abspath(explicit)
    d = os.path.abspath(start)
    while True:
        p = os.path.join(d, "freecad-project.toml")
        if os.path.exists(p):
            return p
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def find_orca(cfg):
    for c in [cfg.get("path"), os.environ.get("ORCASLICER")] + ORCA_PATHS:
        if not c:
            continue
        if os.path.isabs(c):
            if os.access(c, os.X_OK):
                return c
        elif shutil.which(c):
            return shutil.which(c)
    return None


def orca_version(orca):
    try:
        r = subprocess.run([orca, "--help"], capture_output=True, text=True,
                           timeout=120)
        m = re.search(r"OrcaSlicer-([\w.\-]+)", r.stdout + r.stderr)
        return m.group(1) if m else "unknown"
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"


def read_project(path):
    """The project's settings, and the OrcaSlicer version that saved it."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "Metadata/project_settings.config" not in names:
            raise ValueError(f"{path} is not an OrcaSlicer project: it has no "
                             "settings (save it with File > Save project)")
        s = json.loads(z.read("Metadata/project_settings.config"))
        info = z.read("Metadata/slice_info.config").decode() \
            if "Metadata/slice_info.config" in names else ""
    m = re.search(r'OrcaSlicer-Version" value="([^"]+)"', info)
    return s, (m.group(1) if m else "unknown")


def first(v):
    return v[0] if isinstance(v, list) else v


def summary(s):
    """The settings that matter here, in plain numbers."""
    pts = [tuple(float(c) for c in p.split("x")) for p in s["printable_area"]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return {
        "printer": s.get("printer_settings_id") or "unnamed printer",
        "process": s.get("print_settings_id") or "unnamed process",
        # A project of unsaved presets has types and no names.
        "filaments": list(zip(s.get("filament_settings_id") or [
            f"unnamed {t}" for t in s.get("filament_type", [])],
            s.get("filament_type", []))),
        "nozzle": float(first(s["nozzle_diameter"])),
        "layer_height": float(s["layer_height"]),
        "bed": [max(xs) - min(xs), max(ys) - min(ys),
                float(s.get("printable_height", 0))],
        "bed_centre": [(max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2],
        "supports": str(s.get("enable_support", "0")) in ("1", "true"),
        "walls": s.get("wall_loops"),
        "wall_generator": s.get("wall_generator"),
    }


def show(path):
    s, saved_by = read_project(path)
    p = summary(s)
    print(f"{os.path.basename(path)}, saved by OrcaSlicer {saved_by}")
    print(f"  printer   {p['printer']}: nozzle {p['nozzle']} mm, bed "
          f"{p['bed'][0]:g} x {p['bed'][1]:g} x {p['bed'][2]:g} mm")
    print(f"  process   {p['process']}: layer {p['layer_height']} mm, "
          f"{p['walls']} walls ({p['wall_generator']}), supports "
          f"{'on' if p['supports'] else 'off'}")
    for i, (name, kind) in enumerate(p["filaments"], 1):
        print(f"  filament {i} {name} ({kind})")
    kind = p["filaments"][0][1] if p["filaments"] else "PLA"
    print("\nfreecad-project.toml, to agree with it:\n")
    print(f'[print]\nprinter = "{p["printer"]}"\nnozzle = {p["nozzle"]:g}\n'
          f'layer_height = {p["layer_height"]:g}\nmaterial = "{kind}"\n'
          f'build_volume = [{p["bed"][0]:g}, {p["bed"][1]:g}, '
          f'{p["bed"][2]:g}]\nsupports = {str(p["supports"]).lower()}\n')
    print(f'[slicer]\nproject = "slicer/{os.path.basename(path)}"\n'
          f'filament = 1   # which of the filaments above the parts print in')


def pick_filament(p, cfg, material):
    """The 1-based filament the parts print in: the [slicer] table's, else
    the first of the [print] table's material."""
    if "filament" in cfg:
        return int(cfg["filament"])
    for i, (_, kind) in enumerate(p["filaments"], 1):
        if kind.upper() == str(material).upper():
            return i
    return 1


def agree(p, prof, filament):
    """The project against the [print] table, as check lines."""
    bad = []
    if "nozzle" in prof and abs(p["nozzle"] - prof["nozzle"]) > 1e-6:
        bad.append(f"nozzle {p['nozzle']:g} mm, [print] says {prof['nozzle']:g}")
    if "layer_height" in prof and \
            abs(p["layer_height"] - prof["layer_height"]) > 1e-6:
        bad.append(f"layer {p['layer_height']:g} mm, [print] says "
                   f"{prof['layer_height']:g}")
    if "build_volume" in prof:
        vol = prof["build_volume"]
        if any(v > b + 0.5 for v, b in zip(vol, p["bed"])):
            bad.append(f"bed {p['bed'][0]:g} x {p['bed'][1]:g} x "
                       f"{p['bed'][2]:g} mm, smaller than [print]'s "
                       f"build_volume {vol}")
    if not 1 <= filament <= len(p["filaments"]):
        bad.append(f"filament {filament}: the project has "
                   f"{len(p['filaments'])}")
    elif "material" in prof:
        name, kind = p["filaments"][filament - 1]
        if kind.upper() != str(prof["material"]).upper():
            bad.append(f"filament {filament} is {name} ({kind}), [print] "
                       f"says {prof['material']}")
    if p["supports"] and not prof.get("supports", False):
        bad.append("supports on in the process, [print] says supports = "
                   "false: the slicer would hide what needs them")
    return bad


def read_mesh(path):
    import Mesh     # FreeCAD's; the rest of this file runs without it
    m = Mesh.Mesh(path)
    pts, facets = m.Topology
    bb = m.BoundBox
    return pts, facets, bb


def job(project, mesh, label, bed_centre, extruder, dest, supports=False):
    """A copy of the project with the part in place of its model; with
    supports, support on for this part alone, as a person sets it on one
    object in OrcaSlicer."""
    pts, facets, bb = read_mesh(mesh)
    c = ((bb.XMin + bb.XMax) / 2, (bb.YMin + bb.YMax) / 2,
         (bb.ZMin + bb.ZMax) / 2)
    verts = "\n".join(f'     <vertex x="{p.x - c[0]:.6f}" y="{p.y - c[1]:.6f}" '
                      f'z="{p.z - c[2]:.6f}"/>' for p in pts)
    tris = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{d}"/>'
                     for a, b, d in facets)
    ns = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
          'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
          'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/'
          '2015/06" requiredextensions="p"')
    obj = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" '
           f'xml:lang="en-US" {ns}>\n <metadata name="BambuStudio:3mfVersion">'
           f'1</metadata>\n <resources>\n  <object id="1" type="model">\n'
           f'   <mesh>\n    <vertices>\n{verts}\n    </vertices>\n'
           f'    <triangles>\n{tris}\n    </triangles>\n   </mesh>\n'
           f'  </object>\n </resources>\n <build/>\n</model>\n')
    move = (f"1 0 0 0 1 0 0 0 1 {bed_centre[0]:g} {bed_centre[1]:g} "
            f"{c[2] - bb.ZMin:g}")
    part = f"3D/Objects/{label}.model"
    with zipfile.ZipFile(project) as zi:
        head = zi.read("3D/3dmodel.model").decode()
        head = head[:head.index("<resources")]
        # The part goes on one plate: the project's first, whatever
        # number of plates it was saved with.
        conf = zi.read("Metadata/model_settings.config").decode() \
            if "Metadata/model_settings.config" in zi.namelist() else ""
        first = re.search(r"<plate>.*?</plate>", conf, flags=re.S)
        plate = re.findall(r'<metadata key="(?:plater_name|locked|'
                           r'filament_map_mode|filament_maps)"[^>]*/>',
                           first.group(0) if first else "")
        plate.insert(0, '<metadata key="plater_id" value="1"/>')
        kept = {n: zi.read(n) for n in KEEP if n in zi.namelist()}
    if "Metadata/filament_sequence.json" in kept:
        seq = json.loads(kept["Metadata/filament_sequence.json"])
        kept["Metadata/filament_sequence.json"] = json.dumps(
            {"plate_1": seq.get("plate_1", {})}).encode()
    # A sliced project's slice info also holds its plates' results, for a
    # model no longer there: keep the header (the version) alone.
    if "Metadata/slice_info.config" in kept:
        kept["Metadata/slice_info.config"] = re.sub(
            r"\s*<plate>.*</plate>", "",
            kept["Metadata/slice_info.config"].decode(), flags=re.S).encode()
    model = (f'{head}<resources>\n  <object id="2" type="model">\n'
             f'   <components>\n    <component p:path="/{part}" objectid="1" '
             f'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n   </components>\n'
             f'  </object>\n </resources>\n <build>\n  <item objectid="2" '
             f'transform="{move}" printable="1"/>\n </build>\n</model>\n')
    settings = (f'<?xml version="1.0" encoding="UTF-8"?>\n<config>\n'
                f'  <object id="2">\n    <metadata key="name" value="{label}"/>\n'
                f'    <metadata key="extruder" value="{extruder}"/>\n'
                + ('    <metadata key="enable_support" value="1"/>\n'
                   if supports else '') +
                f'    <part id="1" subtype="normal_part">\n'
                f'      <metadata key="name" value="{label}"/>\n'
                f'      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 '
                f'0 0 1"/>\n    </part>\n  </object>\n  <plate>\n'
                + "".join(f"    {m}\n" for m in plate) +
                f'    <model_instance>\n      <metadata key="object_id" '
                f'value="2"/>\n      <metadata key="instance_id" value="0"/>\n'
                f'    </model_instance>\n  </plate>\n</config>\n')
    rel = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns='
           '"http://schemas.openxmlformats.org/package/2006/relationships">\n'
           ' <Relationship Target="{}" Id="rel-1" Type="http://schemas.'
           'microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
           '</Relationships>\n')
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zo:
        for n, data in kept.items():
            zo.writestr(n, data)
        zo.writestr("_rels/.rels", rel.format("/3D/3dmodel.model"))
        zo.writestr("3D/_rels/3dmodel.model.rels", rel.format(f"/{part}"))
        zo.writestr("3D/3dmodel.model", model)
        zo.writestr(part, obj)
        zo.writestr("Metadata/model_settings.config", settings)


def moves(gcode, layers=None):
    """Extruding moves of the features that matter, as
    (type, z, x0, y0, x1, y1), the G-code's totals, and its layers' heights
    in order. With `layers`, a set of heights: every extruding move in
    those layers instead, whatever its type."""
    z, kind, x, y, rel_e, e_last = 0.0, "", None, None, True, 0.0
    segs, totals, zs = [], {}, []
    word = re.compile(r"([XYE])(-?[\d.]+)")
    with open(gcode, errors="replace") as f:
        for line in f:
            if line.startswith(";Z:"):
                z = float(line[3:])
                if not zs or zs[-1] != z:
                    zs.append(z)
            elif line.startswith(";TYPE:"):
                kind = line[6:].strip()
            elif line.startswith(("G1 ", "G0 ", "G2 ", "G3 ")):
                w = dict(word.findall(line.split(";")[0]))
                nx = float(w["X"]) if "X" in w else x
                ny = float(w["Y"]) if "Y" in w else y
                extruding = False
                if "E" in w:
                    e = float(w["E"])
                    extruding = e > 0 if rel_e else e > e_last
                    e_last = e
                if extruding and x is not None and (nx, ny) != (x, y) and (
                        z in layers if layers is not None else
                        kind in ("Overhang wall", "Bridge") or kind in SUPPORT):
                    segs.append((kind, z, x, y, nx, ny))
                x, y = nx, ny
            elif line.startswith("M82"):
                rel_e = False
            elif line.startswith("M83"):
                rel_e = True
            elif line.startswith("; estimated printing time (normal mode)"):
                totals["time"] = line.split("=", 1)[1].strip()
            elif line.startswith("; total filament used [g]"):
                totals["grams"] = line.split("=", 1)[1].strip()
    return segs, totals, zs


def floating(gcode, over, zs, nozzle):
    """The overhang regions that start in mid-air: in their first layer,
    the island of extrusion they belong to has nothing printed under any of
    it in the layer before. Only the layers concerned are read again, and
    only near each region, so it costs about one more read of the file."""
    below = {z: zs[i - 1] for i, z in enumerate(zs) if i > 0}
    starts = [g for g in over if g[0] in below and zs.index(g[0]) > 0]
    if not starts:
        return []
    want = {g[0] for g in starts} | {below[g[0]] for g in starts}
    by_layer = {}
    for _, z, x0, y0, x1, y1 in moves(gcode, want)[0]:
        by_layer.setdefault(z, []).append((x0, y0, x1, y1))
    tol = nozzle * 0.75          # a line under this one, overlapping it
    link = nozzle * 1.25         # lines this close are one island
    margin = 2.0

    def points(segs, box):
        x0, y0, x1, y1 = box
        out = []
        for a, b, c, d in segs:
            n = max(1, int(math.hypot(c - a, d - b) / 0.2))
            for k in range(n + 1):
                px, py = a + (c - a) * k / n, b + (d - b) * k / n
                if x0 <= px <= x1 and y0 <= py <= y1:
                    out.append((px, py))
        return out

    def cells(pts, size):
        g = {}
        for i, (px, py) in enumerate(pts):
            g.setdefault((int(px // size), int(py // size)), []).append(i)
        return g

    def near(g, pts, p, size, d):
        cx, cy = int(p[0] // size), int(p[1] // size)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in g.get((cx + dx, cy + dy), ()):
                    q = pts[j]
                    if (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 <= d * d:
                        yield j

    found = []
    for g in starts:
        z, box = g[0], (g[2] - margin, g[3] - margin, g[4] + margin,
                        g[5] + margin)
        here = points(by_layer.get(z, []), box)
        under = points(by_layer.get(below[z], []), box)
        gu = cells(under, tol)
        gh = cells(here, link)
        parent = list(range(len(here)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i, p in enumerate(here):
            for j in near(gh, here, p, link, link):
                parent[root(j)] = root(i)
        held = set()
        for i, p in enumerate(here):
            # held: something under it, or the island runs on past the
            # margin, beyond what was read
            edge = not (box[0] + link < p[0] < box[2] - link and
                        box[1] + link < p[1] < box[3] - link)
            if edge or next(near(gu, under, p, tol, tol), None) is not None:
                held.add(root(i))
        # the islands this region's own lines are part of
        mine = {root(i) for i, p in enumerate(here)
                if g[2] - 1e-6 <= p[0] <= g[4] + 1e-6
                and g[3] - 1e-6 <= p[1] <= g[5] + 1e-6}
        if mine and not mine & held:
            found.append(g)
    return found


def regions(segs, layer, gap=1.0):
    """Segments joined where they touch (within gap mm, in the same or the
    next layer) into regions: [(z0, z1, xmin, ymin, xmax, ymax)]."""
    parent = list(range(len(segs)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    cell = {}
    for i, (_, z, x0, y0, x1, y1) in enumerate(segs):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / gap))
        keys = set()
        for k in range(n + 1):
            px, py = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
            keys.add((round(z / layer), int(px // gap), int(py // gap)))
        for lz, cx, cy in keys:
            for dz in (-1, 0):
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for j in cell.get((lz + dz, cx + dx, cy + dy), ()):
                            parent[root(j)] = root(i)
            cell.setdefault((lz, cx, cy), []).append(i)
    groups = {}
    for i, (_, z, x0, y0, x1, y1) in enumerate(segs):
        g = groups.setdefault(root(i), [z, z, min(x0, x1), min(y0, y1),
                                        max(x0, x1), max(y0, y1)])
        g[0], g[1] = min(g[0], z), max(g[1], z)
        g[2], g[3] = min(g[2], x0, x1), min(g[3], y0, y1)
        g[4], g[5] = max(g[4], x0, x1), max(g[5], y0, y1)
    return sorted(groups.values())


def shown(path):
    path = os.path.normpath(path)
    rel = os.path.relpath(path)
    return path if rel.startswith("..") else rel


def check_part(label, mesh, project, p, prof, extruder, orca, folder):
    dest = os.path.join(folder, f"{label}.3mf")
    # [parts.NAME] supports = true: this part is sliced with support on.
    own = prof["supports"] and not p["supports"]
    job(project, mesh, label, p["bed_centre"], extruder, dest, supports=own)
    work = os.path.abspath(os.path.join(folder, f".{label}"))
    os.makedirs(work, exist_ok=True)
    # OrcaSlicer leaves a log where it runs: in the work folder, removed.
    r = subprocess.run([orca, "--allow-newer-file", "--slice", "0",
                        "--outputdir", work, os.path.abspath(dest)],
                       capture_output=True, text=True, timeout=1800, cwd=work)
    gcodes = glob.glob(os.path.join(work, "*.gcode"))
    if r.returncode != 0 or not gcodes:
        log = (r.stdout + r.stderr).strip().splitlines()[-3:]
        out("FAIL", f"{label}: sliced", f"OrcaSlicer exit {r.returncode}: "
            + " / ".join(log) + f" (its log: {shown(work)})")
        return
    gcode = os.path.join(folder, f"{label}.gcode")
    shutil.move(gcodes[0], gcode)
    shutil.rmtree(work, ignore_errors=True)
    segs, totals, zs = moves(gcode)
    out("PASS", f"{label}: sliced", f"{totals.get('time', '?')}, "
        f"{totals.get('grams', '?')} g; {shown(dest)}")

    def place(g):
        """Bed position to the part's frame: the part's box is centred on
        the bed, so x, y from the bed's centre; z from the bed."""
        z0, z1, x0, y0, x1, y1 = g
        cx = (x0 + x1) / 2 - p["bed_centre"][0]
        cy = (y0 + y1) / 2 - p["bed_centre"][1]
        zs = f"z {z0:g}" if z0 == z1 else f"z {z0:g}..{z1:g}"
        return f"{zs}, centre ({cx:.1f}, {cy:.1f}), {x1 - x0:.1f} x {y1 - y0:.1f} mm"

    lh = p["layer_height"]
    over = regions([s for s in segs if s[0] == "Overhang wall"], lh)
    air = floating(gcode, over, zs, p["nozzle"])
    for g in air:
        out("FAIL", f"{label}: starts in mid-air", place(g) + ": nothing is "
            "printed under it in the layer before; it prints as loose strings")
    for g in over:
        if g not in air:
            out("WARN", f"{label}: overhang wall", place(g))
    if not over:
        out("PASS", f"{label}: overhang walls", "none")

    # A bridge's lines run on into the walls each side, so a region is wider
    # than the gap it spans: the gap is print_check.py's to judge.
    bridges = regions([s for s in segs if s[0] == "Bridge"], lh)
    if bridges:
        big = max(bridges, key=lambda g: (g[4] - g[2]) * (g[5] - g[3]))
        out("PASS", f"{label}: bridges", f"{len(bridges)}; the largest, with "
            f"its anchors, {place(big)}")
    else:
        out("PASS", f"{label}: bridges", "none")

    sup = regions([s for s in segs if s[0] in SUPPORT], lh, gap=3.0)
    sev = "WARN" if prof.get("supports", False) else "FAIL"
    if sup and own:
        # Asked for on this part alone: counted, not warned one by one.
        big = max(sup, key=lambda g: (g[4] - g[2]) * (g[5] - g[3]))
        out("PASS", f"{label}: support", f"{len(sup)} region(s), as "
            f"[parts] supports = true asks; the largest {place(big)}")
    else:
        for g in sup:
            out(sev, f"{label}: support", place(g))
    if not sup:
        out("PASS", f"{label}: support", "none" if p["supports"] or own else
            "none (support is off in the process)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir", nargs="?")
    ap.add_argument("--part", nargs="*", default=[])
    ap.add_argument("--profile")
    ap.add_argument("--show")
    a = ap.parse_args()

    if a.show:
        show(a.show)
        return
    if not a.out_dir:
        sys.exit("usage: slice_check.py OUT_DIR | --show PROJECT.3mf")

    toml_path = find_toml(a.out_dir, a.profile)
    if not toml_path:
        finish("NOT CHECKED: no freecad-project.toml")
    with open(toml_path, "rb") as f:
        cfg = tomllib.load(f)
    prof, sl = cfg.get("print", {}), cfg.get("slicer")
    if not sl or "project" not in sl:
        finish("NOT CHECKED: freecad-project.toml has no [slicer] table "
               "naming an OrcaSlicer project")
    project = os.path.join(os.path.dirname(toml_path), sl["project"])
    if not os.path.exists(project):
        finish(f"NOT CHECKED: {project} not found")
    orca = find_orca(sl)
    if not orca:
        finish("NOT CHECKED: OrcaSlicer not found (set path in [slicer] or "
               "ORCASLICER)")

    s, saved_by = read_project(project)
    p = summary(s)
    filament = pick_filament(p, sl, prof.get("material", ""))
    bad = agree(p, prof, filament)
    name = p["filaments"][filament - 1][0] if \
        1 <= filament <= len(p["filaments"]) else "?"
    what = f"{p['printer']}, {p['process']}, {name}"
    if bad:
        for b in bad:
            out("FAIL", "profile", f"{what}: {b}")
        finish()
    out("PASS", "profile", f"{what}; agrees with [print]")
    version = orca_version(orca)
    if saved_by not in ("unknown", version):
        out("WARN", "profile", f"saved by OrcaSlicer {saved_by}, sliced with "
            f"{version}: the person's slicer can differ")

    meshes = {}
    for fmt in ("STL", "3MF"):     # a 3MF wins over an STL of the same part
        for f in glob.glob(os.path.join(a.out_dir, fmt, f"*.{fmt.lower()}")):
            meshes[os.path.splitext(os.path.basename(f))[0]] = f
    if a.part:
        meshes = {k: v for k, v in meshes.items() if k in a.part}
    if not meshes:
        finish(f"NOT CHECKED: no exported 3MF or STL in {a.out_dir}")
    folder = os.path.join(a.out_dir, "SLICE")
    os.makedirs(folder, exist_ok=True)
    parts = cfg.get("parts", {})
    for label in sorted(meshes):
        part_prof = {**prof, "supports": parts.get(label, {}).get(
            "supports", prof.get("supports", False))}
        check_part(label, meshes[label], project, p, part_prof, filament,
                   orca, folder)
    finish()


if __name__ == "__main__":
    main()
