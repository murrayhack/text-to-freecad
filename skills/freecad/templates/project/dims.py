"""The rows of __NAME__.FCStd's "Dims" spreadsheet: the one source of the
model's numbers. Derived values are formulas, so a change in FreeCAD moves
everything that depends on it. Values marked ASSUMED are not from a drawing
or a measurement: measure them before making the part.

Each row is (alias, value or "=formula", note). Millimetres and degrees.
Aliases must not look like a cell (A1) or a unit (W, H, T, mm): WIDTH,
HOLE_D. Frame: X right, Y back, Z up.
"""

ROWS = [
    ("WIDTH", 60.0, ""),
    ("DEPTH", 40.0, ""),
    ("THICK", 4.0, ""),
    ("CORNER_R", 4.0, ""),
    ("HOLE_D", 3.4, "M3 clearance"),
    ("HOLE_INSET", 6.0, "hole centre from each edge"),
    ("HOLE_DX", "=WIDTH / 2 - HOLE_INSET", ""),
    ("HOLE_DY", "=DEPTH / 2 - HOLE_INSET", ""),
]
