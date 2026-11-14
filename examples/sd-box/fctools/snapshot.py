"""Pictures of a FreeCAD model, from FreeCAD's own 3D view. Needs the
window, which opens and closes by itself:

    sh run.sh --gui snapshot.py model.FCStd out.png [--view iso] [--size 1200x900]
        [--show NAME ...] [--hide NAME ...] [--style shaded|wireframe|lines]

Views: iso, front, back, top, bottom, left, right, or several separated by
commas, which writes out_<view>.png for each. --show draws only those
objects (Name or Label: bodies, parts, groups); --hide leaves those out.
"lines" is shaded with visible edges, the default. A picture shows
arrangement and appearance, never dimensions: measure in a check.
"""

from __future__ import annotations

import argparse
import os

import FreeCAD as App
import FreeCADGui as Gui

import fclib

VIEWS = {"iso": "viewIsometric", "front": "viewFront", "back": "viewRear",
         "top": "viewTop", "bottom": "viewBottom", "left": "viewLeft",
         "right": "viewRight"}
STYLES = {"shaded": "Shaded", "wireframe": "Wireframe",
          "lines": "Flat Lines"}


def matches(o, names):
    return o.Name in names or o.Label in names


def blank(path):
    """True when every sampled pixel is the same colour."""
    from PySide import QtGui
    img = QtGui.QImage(path)
    first = img.pixel(0, 0)
    step_x, step_y = max(1, img.width() // 60), max(1, img.height() // 60)
    return all(img.pixel(x, y) == first
               for x in range(0, img.width(), step_x)
               for y in range(0, img.height(), step_y))


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("out")
    ap.add_argument("--view", default="iso")
    ap.add_argument("--size", default="1200x900")
    ap.add_argument("--show", nargs="*", default=[])
    ap.add_argument("--hide", nargs="*", default=[])
    ap.add_argument("--style", default="lines", choices=STYLES)
    a = ap.parse_args()
    w, h = (int(x) for x in a.size.split("x"))

    doc = App.openDocument(os.path.abspath(a.model))
    doc.recompute()
    gdoc = Gui.getDocument(doc.Name)
    fclib.show_finished(doc)
    unknown = [n for n in a.show + a.hide
               if not any(matches(o, [n]) for o in doc.Objects)]
    if unknown:
        raise RuntimeError(f"no object named {', '.join(unknown)}; bodies: "
                           + ", ".join(o.Label for o in fclib.finished(doc)))
    if a.show:
        keep = set()
        for o in doc.Objects:
            if matches(o, a.show):
                keep.add(o.Name)
                keep.update(x.Name for x in o.OutListRecursive)
                keep.update(x.Name for x in o.InListRecursive
                            if x.TypeId in ("App::DocumentObjectGroup",
                                            "App::Part"))
        for o in doc.Objects:
            vo = o.ViewObject
            if vo is None:
                continue
            if o.Name not in keep:
                vo.Visibility = False
            elif matches(o, a.show):
                vo.Visibility = True
    for o in doc.Objects:
        if o.ViewObject is not None and matches(o, a.hide):
            o.ViewObject.Visibility = False

    view = gdoc.activeView()
    # FreeCAD animates a change of view: a picture saved straight after
    # would catch the camera before it turns. This view only, not the
    # person's preference.
    if hasattr(view, "setAnimationEnabled"):
        view.setAnimationEnabled(False)
    for o in doc.Objects:
        vo = o.ViewObject
        if vo is not None and hasattr(vo, "DisplayMode") and \
                STYLES[a.style] in vo.listDisplayModes():
            vo.DisplayMode = STYLES[a.style]
    Gui.updateGui()

    names = [v.strip() for v in a.view.split(",")]
    base, ext = os.path.splitext(os.path.abspath(a.out))
    written = []
    for name in names:
        getattr(view, VIEWS[name])()
        Gui.updateGui()
        view.fitAll()
        view.redraw()
        Gui.updateGui()
        path = f"{base}_{name}{ext or '.png'}" if len(names) > 1 \
            else base + (ext or ".png")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        view.saveImage(path, w, h, "White")
        if blank(path):
            raise RuntimeError(f"{path} is blank: nothing visible in the "
                               f"{name} view (check --show and --hide names)")
        written.append(f"wrote {path}")
    App.closeDocument(doc.Name)
    return written


fclib.gui_run(run)
