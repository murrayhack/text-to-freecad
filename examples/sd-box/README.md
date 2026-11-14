# SD-card box

`sd_box.FCStd`: a 3D-printed PLA box with a lid, 60 x 40 x 25 mm outside
with them together, 2 mm walls and 4 mm corner radii. The lid is 6 mm tall
(a 3 mm plate and a 3 mm lip). The lip goes down inside the box's opening
and holds by friction.

- **Two bodies, modelled assembled**: `box` and `lid`, with the lid
  seated on the box. Each prints its own way: the box floor-down
  (`up = "+z"`), the lid plate-down (`up = "-z"`).
- **The fit is a number**: `LIP_CLEAR`, 0.1 mm per side, ASSUMED for a
  friction fit. The lip is drawn from the opening less that clearance.
- `check.py` checks the outside size, wall and floor, no interference,
  the lip's depth and its clearance, the lid resting on the rim, and that
  the lid lifts straight off. It then repeats all of that at 70 x 50 x 30.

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
