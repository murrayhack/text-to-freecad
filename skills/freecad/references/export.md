# Export

```bash
sh fctools/run.sh fctools/export.py case.FCStd out --formats step,stl,3mf --laid-out
sh fctools/run.sh fctools/export.py case.FCStd out --part front_shell --formats stl --tolerance 0.01
sh fctools/run.sh fctools/export.py case.FCStd out --formats step --assembly case.step
```

```text
wrote out/STEP/front_shell.step
wrote out/STL/front_shell.stl
wrote out/3MF/front_shell.3mf
```

- One file per body (or per `--part`, by Name or Label), at
  `OUT/<FORMAT>/<label>.<ext>`. `--assembly NAME.step` also writes every
  finished object in one STEP, in place.
- **STEP** is exact geometry, in the model's frame: for other CAD, for a
  machine shop, for checking.
- **STL and 3MF** are meshes, for slicing. `--tolerance` is the mesh's
  largest distance from the true surface in mm: 0.02 by default, fine for
  FDM; a coarser one shows facets on curves and small holes print smaller.
- **Slice the 3MF or STL, not the STEP.** A slicer that opens a STEP meshes
  it with its own importer, and nothing here checks that mesh. OrcaSlicer
  2.4.2 meshed a clean STEP with a stray sheet of triangles across a
  chamfered insert hole, and sliced it as an overhang in mid air; the 3MF
  from this script sliced clean. Tell the person so at the hand-off.
  With a `[slicer]` table, `slice_check.py` also writes `out/SLICE/<part>.3mf`:
  the part in the person's own OrcaSlicer profile, sliced and checked
  ([3D printing](3d-printing.md#slice-it)).
- **`--laid-out`** turns each STL and 3MF so it lies on the bed as the
  project's `freecad-project.toml` says (`[parts.<label>] up = "-z"`), centred
  and on z = 0: the slicer opens it ready to print.
- The export refuses a model whose recompute failed: its shapes would be
  the last good build, not this one.
- Never export from a model that failed a check; `make.sh` stops first.

## Colours

The command line has no colours, so the files carry none. A coloured STEP
or a coloured model needs FreeCAD's window: a script run with `run.sh
--gui` that sets `obj.ViewObject.ShapeColor = (r, g, b)` (0-1 floats), saves,
and exports with `ImportGui.export([objects], path)`, wrapped in
`fclib.gui_run(fn)` so the window closes:

```python
import FreeCAD as App
import fclib

COLOURS = {"front_shell": (0.37, 0.77, 0.68), "cap": (0.95, 0.81, 0.25)}

def run():
    import ImportGui
    doc = App.openDocument("/work/cad/case.FCStd")
    for name, rgb in COLOURS.items():
        doc.getObject(name).ViewObject.ShapeColor = rgb
    ImportGui.export([doc.getObject(n) for n in COLOURS], "/work/cad/out/STEP/case.step")
    doc.save()
    App.closeDocument(doc.Name)
    return ["wrote /work/cad/out/STEP/case.step"]

fclib.gui_run(run)
```

Colours saved this way live in the `.FCStd`'s view data, which a headless
rebuild does not write: run the colour step after each build (in
`make.sh`) or the next build loses them.
