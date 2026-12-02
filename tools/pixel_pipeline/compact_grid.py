"""Native orthographic ruler for the 720 × 450 inspection platform."""

TILE_SIZE = (64, 32)
ORIGIN = (0, 352)
NORTH_LIP_Y0 = ORIGIN[1]
SOUTH_LIP_Y0 = NORTH_LIP_Y0 + 9 * TILE_SIZE[1]
# In linche_sheet.png the first idle cel has its crown at y=29 and sole at y=102.
HEIGHT_PX_PER_M = (102 - 29) / 1.76
WORLD_SIZE = (720, 450)


def project_local(u, v, z=0):
    """Snap each ground axis to one full two-pixel tread, then lift vertically."""
    du, dv = round(16 * u), round(16 * v)
    return 2 * (du - dv), du + dv - round(HEIGHT_PX_PER_M * z)


def project(u, v, z=0):
    x, y = project_local(u, v, z)
    return ORIGIN[0] + x, ORIGIN[1] + y


# (U,V) identifies the nearest ground corner. Surface-mounted pieces sort
# against the front of their common support even when their corner lies behind it.
PLACEMENTS = (
    ("pillar_left", (2, -6), None),
    ("pillar_right", (2, -12), None),
    ("bench", (2.25, -8), None),
    ("luggage", (2.125, -10.125), None),
    ("fire_extinguisher", (2.1875, -6.75), "pillar_left"),
    ("gantry_sign", (2.1875, -6.5), "pillar_left"),
)
