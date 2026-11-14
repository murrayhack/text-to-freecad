# __NAME__

A parametric FreeCAD 1.1 model, `__NAME__.FCStd`: PartDesign bodies of
fully constrained sketches, every dimension an expression on the **Dims**
spreadsheet.

## Changing it in FreeCAD

Change a value on the **Dims** spreadsheet and recompute (Ctrl+R): every
sketch and feature that reads it follows. Derived values are formulas;
change the inputs, not the formulas. To keep a change, put it in `dims.py`
too: `sh make.sh` rebuilds the model from the scripts and overwrites edits
made only in the window.

## Rebuilding

```sh
sh make.sh
```

| File | What it does |
| --- | --- |
| `dims.py` | The spreadsheet's rows: every dimension, the one source of the numbers |
| `build.py` | Builds `__NAME__.FCStd` |
| `check.py` | The model's design intent, measured |
| `freecad-project.toml` | How the parts are made: the printer and its limits, each part's orientation, the slicer profile |
| `slicer/` | The OrcaSlicer project whose printer, process and filament the parts are sliced with |
| `fctools/` | The freecad skill's tools, copied at version `fctools/VERSION` |
| `out/` | STEP, STL and 3MF exports; `out/SLICE/` holds each part in the slicer profile, sliced (`.3mf` to open in OrcaSlicer, `.gcode`) |

Values marked ASSUMED in `dims.py` must be measured before making the part.

To print, slice `out/3MF/<part>.3mf` (or open `out/SLICE/<part>.3mf`), not
the STEP: a slicer meshes a STEP with its own importer, and nothing here
checks that mesh.
