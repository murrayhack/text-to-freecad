"""Rows of flanged_bushing.FCStd's Dims spreadsheet. Millimetres, degrees.
Frame: Z is the bushing axis; the flange lies on the bed (z = 0), body above.
"""

ROWS = [
    # --- from the request
    ("SHAFT_D", 8.0, "steel shaft, from the person"),
    ("BODY_D", 12.0, "body outer diameter, from the person"),
    ("BODY_L", 15.0, "body length below the flange, from the person"),
    ("FLANGE_D", 20.0, "flange across, from the person"),
    ("FLANGE_T", 2.5, "flange thickness, from the person"),
    # --- decisions
    ("FLANGE_CHAMFER", 0.5, "ASSUMED: 'small chamfer' on the flange's bed-side outer edge; 0.4-0.6 per 3d-printing.md"),
    ("SHAFT_CLEAR", 0.25, "ASSUMED: radial clearance for a freely rotating shaft, 0.25-0.3 per 3d-printing.md (that figure is for printed pin/hole; steel shaft not measured)"),
    ("HOLE_COMP", 0.15, "freecad-project.toml hole_compensation_mm"),
    ("BORE_D", "=SHAFT_D + 2 * SHAFT_CLEAR + HOLE_COMP", "drawn bore diameter, printed vertical hole comes out HOLE_COMP smaller"),
    ("TOTAL_H", "=FLANGE_T + BODY_L", "overall height"),
]
