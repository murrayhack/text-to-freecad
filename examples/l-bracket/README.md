# L-bracket

`l_bracket.FCStd`: a 3D-printed L-bracket, 40 x 40 mm legs, 20 mm wide and
4 mm thick, with one M4 clearance hole in each leg and a 45 degree gusset.
It is one PartDesign body.

- **The L is a single section** drawn with `Sketch.outline`. The inside
  bend (`INNER_R`) and the outside bend (`OUTER_R = INNER_R + THICK`) are
  radii in the sketch, so the wall stays `THICK` round the bend. An
  earlier version used a fillet feature, and it broke when the
  spreadsheet widened the bracket (DECISIONS.md D-7).
- **It prints on its side** (`up = "-y"`), so the layers run round the L
  and bending doesn't pull them apart. The gusset is flush with the side
  on the bed, because in the middle its far face would be a ceiling over
  air.
- `check.py` measures the size, both holes clear, the gusset's place and
  the rounded corner. It then resizes the bracket to 60 x 30 x 50 and
  measures everything again.
- The print check passes, with two warnings: the M4 holes are horizontal
  as printed, so they may sag slightly at the top.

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
