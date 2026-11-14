"""Rows of sd_box.FCStd's "Dims" spreadsheet: an SD-card box and its lid,
assembled (lid on the box). Millimetres. Frame: X right (length), Y back
(width), Z up.
"""

ROWS = [
    # The request
    ("LENGTH", 60.0, "outside X, box and lid; the person"),
    ("WIDTH", 40.0, "outside Y; the person"),
    ("TOTAL_H", 25.0, "outside Z, box and lid together; the person"),
    ("WALL", 2.0, "box wall; the person"),
    ("OUT_R", 4.0, "outside radius of the vertical corners; the person"),
    ("LID_H", 6.0, "lid, plate plus lip; the person"),
    ("LIP_H", 3.0, "lip depth inside the box opening; the person"),
    # Decisions
    ("FLOOR_T", 2.0, "ASSUMED: box floor, same as the walls"),
    ("LIP_CLEAR", 0.1, "ASSUMED: lip to box wall, per side; friction fit, "
                       "between the profile's snug 0.15 and press 0.05; test print"),
    ("LIP_WALL", 1.2, "ASSUMED: lip ring thickness, 3 lines of 0.4 mm"),
    ("EDGE_CH", 0.5, "bed-edge chamfer (3d-printing.md: 0.4-0.6)"),
    # Derived
    ("PLATE_T", "=LID_H - LIP_H", "lid plate thickness over the rim"),
    ("BOX_H", "=TOTAL_H - PLATE_T", "box height: the lid plate sits on its rim"),
    ("IN_L", "=LENGTH - 2 * WALL", "box opening, X"),
    ("IN_W", "=WIDTH - 2 * WALL", "box opening, Y"),
    ("IN_R", "=OUT_R - WALL", "box opening corner radius"),
    ("LIP_L", "=IN_L - 2 * LIP_CLEAR", "lip outside, X"),
    ("LIP_W", "=IN_W - 2 * LIP_CLEAR", "lip outside, Y"),
    ("LIP_R", "=IN_R - LIP_CLEAR", "lip outside corner radius"),
    ("LIP_IN_L", "=LIP_L - 2 * LIP_WALL", "lip inside, X"),
    ("LIP_IN_W", "=LIP_W - 2 * LIP_WALL", "lip inside, Y"),
    ("LIP_IN_R", "=LIP_R - LIP_WALL", "lip inside corner radius"),
]
