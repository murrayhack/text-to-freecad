# Parameters

## The spreadsheet

`dims.py` holds `ROWS`, the model's numbers; `fclib.Model` writes them to a
spreadsheet named **Dims**: column A the alias, B the value or formula, C
the note.

```python
ROWS = [
    ("WIDTH", 78.0, "set by the display module (70.5) and walls"),
    ("WALL", 2.2, ""),
    ("IN_X", "=WIDTH / 2 - WALL", "inner half-width"),
    ("LCD_GLASS_T", 3.6, "ASSUMED"),
]
```

- **Inputs and formulas.** A derived value is a formula (`"=WIDTH / 2 -
  WALL"`), so changing an input in FreeCAD moves everything that depends on
  it. Never write a derived value as a number: it stops following.
- **Notes say where a number came from**: a drawing, a datasheet, a
  measurement, the person, a decision. `ASSUMED` marks one that is none of
  those: it is listed at the hand-off and measured before making the part.
- **Aliases** must not look like a cell (`A1`, `AB12`) or a unit: `W`, `H`,
  `T`, `R` (watt, hour, tesla) and `mm`, `deg` are refused. Use words:
  `WIDTH`, `HOLE_D`, `CORNER_R`. `fclib` raises with that hint.
- **Symmetric pairs are one alias**, the model mirrors them
  (`HOLE_DX` and `-D.HOLE_DX`): one number cannot disagree with itself.
- **Order matters only for reading**: group rows by the part they belong
  to, with a comment heading each group.
- Units: plain numbers are millimetres for lengths and degrees for angles,
  as FreeCAD reads them. A cell may carry units (`"=2.5 mm"`); be
  consistent within a project.

## Expressions in the build script

`fclib.D.NAME` is `E("Dims.NAME")`, an expression object; arithmetic on it
builds expression text:

```python
D.WIDTH / 2 - D.WALL      # E("((Dims.WIDTH / 2.0) - Dims.WALL)")
2 * D.HOLE_D + 1          # numbers mix in
fclib.E("Dims.R1 * cos(30 deg)")   # any FreeCAD expression, as text
```

`m.ev(expr)` evaluates one now, as a float, for decisions the build makes
(which edges to pick, how many holes fit). A value read with `m.ev` and
then used as a dimension is a frozen number: pass the expression instead.

Counts and switches (`LEGS`, a number of holes) are read once with `m.ev`
when the script runs, not on recompute: changing one in FreeCAD needs a
rebuild. Say so in its note.

## Script and window

The build script is the source; the `.FCStd` is rebuilt from it each time.
Edits in FreeCAD's window survive only until the next build, unless they
go into `dims.py` or `build.py`:

- A changed cell: copy the value into `dims.py`.
- A changed feature or sketch: rewrite it in `build.py`. If the person
  edits in the window by habit, ask them to say what they changed, or
  compare the two files' spreadsheets and feature lists before rebuilding.

Never rebuild over a model the person has edited without checking: open
the existing `.FCStd`, read its spreadsheet, and compare with `dims.py`.

## A model made in the window

An `.FCStd` not built by a script can still be checked:
`check_model.py model.FCStd` reports its sketches' freedoms, failed
features and plain-number dimensions. To edit it, either change it in
place with a script (open it, change the cells or constraints, recompute,
save as a new file, check), or offer to rebuild it as a script, which
makes it reproducible. Ask which: rebuilding takes work and changes the
file's structure.

Reading one: every sketch's constraints, with names, values and
expressions:

```python
for c in sk.Constraints:
    print(c.Name, c.Type, c.Value)
for path, expr in sk.ExpressionEngine:
    print(path, expr)
```
