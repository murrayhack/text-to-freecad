# Flanged bushing

`flanged_bushing.FCStd`: a 3D-printed PETG bushing for an 8 mm steel shaft
that turns freely in it. The body is 12 mm across and 15 mm long; the
flange is 20 mm across and 2.5 mm thick, with a 0.5 mm chamfer on its
edge on the bed.

- **One revolved half-section** (`Sketch.outline` on the XZ plane,
  revolved about Z), with the chamfer drawn in the section.
- **The bore** is the shaft, plus 0.25 mm of running clearance per side,
  plus 0.15 mm of hole compensation, because a vertical printed hole comes
  out small. Both are ASSUMED until a test print confirms them.
- **It prints flange down** (`up = "+z"`), so the bore is vertical and
  round.
- `check.py` checks the sizes, that the shaft passes, the radial
  clearance, the wall, and a resize of the shaft that the bore follows.

Built by a fresh agent given only the skill, as a blind test.

## Rebuilding

```sh
sh make.sh
```

This builds the model from `dims.py` and `build.py`, checks it
(`fctools/check_model.py`, then `check.py`, then `fctools/print_check.py`),
and writes `out/STEP` and `out/STL`. Change a value on the **Dims**
spreadsheet in FreeCAD and recompute to try it. To keep the change, put it
in `dims.py` too: the next build overwrites edits made only in the window.

Values marked ASSUMED in `dims.py` have not been measured or test-printed.
