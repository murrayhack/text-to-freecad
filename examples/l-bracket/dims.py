"""The rows of l_bracket.FCStd's "Dims" spreadsheet: the one source of the
model's numbers. Values marked ASSUMED are not from a drawing or a
measurement.

Each row is (alias, value or "=formula", note). Millimetres and degrees.
Frame: X along the base, Y across the bracket, Z up; the inside corner of
the L on the Y axis.
"""

ROWS = [
    # The L
    ("BASE_L", 40.0, "base, from the back of the upright to its end"),
    ("UPRIGHT_H", 40.0, "upright, from the underside of the base"),
    ("BRACKET_W", 20.0, "across the bracket"),
    ("THICK", 4.0, "both legs; 10 lines of 0.4 mm"),
    ("INNER_R", 4.0, "inside corner, where it bends"),
    ("OUTER_R", "=INNER_R + THICK", "outside corner: the bend's wall stays THICK"),
    ("GUSSET", 12.0, "45 degree gusset's legs, from the inside corner"),
    ("GUSSET_T", 4.0, "gusset thickness, in the middle of the bracket"),
    ("EDGE_CHAMFER", 0.5, "outside edges; on the bed it hides the first layer"),
    # Holes: M4 screws
    ("HOLE_D", 4.5, "M4 clearance 4.3, plus hole compensation"),
    ("BASE_HOLE_X", "=THICK + (BASE_L - THICK) / 2 + GUSSET / 4",
     "past the gusset"),
    ("UP_HOLE_Z", "=THICK + (UPRIGHT_H - THICK) / 2 + GUSSET / 4", ""),
]
