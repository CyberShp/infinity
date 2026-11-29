"""Build the six-metre C03 island-platform track module in Blender 5.2.1.

Generate the PNGs with gen_textures_C03_subway_track.py first. The origin is the
centre of the slab bottom. All geometry is authored in metres, with Y down-track.
"""
import math
from pathlib import Path

import numpy as np


ASSET = "C03_subway_track"
HERE = Path(__file__).resolve().parent
TEXTURES = HERE / "textures" / ASSET
OUTPUT = HERE.parents[1] / "godot" / "assets" / "b2_props" / "blender" / (ASSET + ".glb")
MATERIALS = {
    "concrete": "Cast concrete",
    "ballast": "Oiled ballast bed",
    "basalt": "Fractured basalt",
    "drain": "Glazed drain tile",
    "rail_oxide": "Oxidized rail steel",
    "rail_crown": "Polished running band",
    "shroud": "Yellow fiberglass guard",
    "hardware": "Forged fasteners",
    "insulator": "Insulator",
}
# Dimensions of one texture repeat in metres for pieces without a custom unwrap.
SWATCH_METRES = {
    "concrete": (1., 1.), "ballast": (2.76, 3.), "basalt": (.18, .18),
    "drain": (.20, 1.20), "rail_oxide": (.25, .90), "rail_crown": (.070, 1.),
    "shroud": (.155, 3.), "hardware": (.32, .16), "insulator": (.28, .28),
}


def projected_uv(points, material):
    """Choose the least foreshortened plane, including for vertical end caps."""
    area = polygon_normal(points)
    axis = max(range(3), key=lambda i: abs(area[i]))
    u_axis, v_axis = ((1, 2), (0, 2), (0, 1))[axis]
    sign = 1.0 if area[axis] > 0 else -1.0
    if axis == 1:
        sign = -sign
    width, length = SWATCH_METRES[material]
    return [(p[u_axis] * sign / width, p[v_axis] / length) for p in points]


def polygon_normal(points):
    # Newell's vector also works for concave profiles and collinear leading edges.
    nx = ny = nz = 0.0
    prev = points[-1]
    for curr in points:
        x, y, z = prev
        xx, yy, zz = curr
        nx += (y - yy) * (z + zz)
        ny += (z - zz) * (x + xx)
        nz += (x - xx) * (y + yy)
        prev = curr
    return nx, ny, nz


def unit(v):
    length = np.linalg.norm(v)
    if length < 1e-10:
        raise ValueError("Coincident path stations or reversing tangent")
    return v / length


class TrackGeometry:
    """Shared vertices, per-corner UVs and per-face materials for one Godot mesh."""

    def __init__(self):
        self.vertices = []
        self.indices = {}
        self.faces = []
        self.uvs = []
        self.materials = []
        self.smooth = []

    def face(self, points, material, uvs=None, smooth=False):
        points = [tuple(float(value) for value in p) for p in points]
        if material not in MATERIALS or len(points) < 3:
            raise ValueError(f"Invalid face in {material}")
        if uvs is None:
            uvs = projected_uv(points, material)
        uvs = [tuple(uv) for uv in uvs]
        if len(uvs) != len(points):
            raise ValueError(f"Corner/UV count differs in {material}")
        indices = []
        for p in points:
            key = tuple(round(val, 9) for val in p)
            if key not in self.indices:
                self.indices[key] = len(self.vertices)
                self.vertices.append(p)
            indices.append(self.indices[key])
        self.faces.append(indices)
        self.uvs.extend(uvs)
        self.materials.append(material)
        self.smooth.append(smooth)

    def box(self, center, size, material, bevel=0.0, top_uv=None):
        """A measured, single-segment chamfer, including the eight corner mitres."""
        half = np.asarray(size) * 0.5
        center = np.asarray(center)
        cut = min(bevel, min(half) * 0.95)

        def corner(signs, face_axis):
            radii = half.copy()
            if cut:
                radii -= cut
                radii[face_axis] = half[face_axis]
            return center + np.asarray(signs) * radii

        def outer(points, uv=None):
            direction = np.mean(points, axis=0) - center
            if np.dot(direction, polygon_normal(points)) < 0:
                points.reverse()
            self.face(points, material, [uv(p) for p in points] if uv else None)

        for axis in range(3):
            across, up = (axis + 1) % 3, (axis + 2) % 3
            for side in (-1, 1):
                face = []
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    signs = [side] * 3
                    signs[across], signs[up] = a, b
                    face.append(corner(signs, axis))
                outer(face, top_uv if axis == 2 and side == 1 else None)
            if cut:
                for a in (-1, 1):
                    for b in (-1, 1):
                        face = []
                        for end, face_axis in ((-1, across), (1, across), (1, up), (-1, up)):
                            signs = [end] * 3
                            signs[across], signs[up] = a, b
                            face.append(corner(signs, face_axis))
                        outer(face)
        if cut:
            for x in (-1, 1):
                for y in (-1, 1):
                    for z in (-1, 1):
                        outer([corner((x, y, z), axis) for axis in range(3)])

    def prism_y(self, profile_xz, y0, y1, material, edge_materials=None, uv=None,
                smooth_edges=()):
        """Extrude a simple XZ outline. Preserve the caller's edge/UV numbering."""
        n = len(profile_xz)
        front = [(x, y0, z) for x, z in profile_xz]
        back = [(x, y1, z) for x, z in profile_xz]
        front_points_out = polygon_normal(front)[1] < 0.0

        def add(points, index, face_material):
            if not front_points_out:
                points.reverse()
            self.face(points, face_material, [uv(p, index) for p in points] if uv else None,
                      smooth=index in smooth_edges)

        add(front.copy(), -1, material)
        add(back[::-1], -1, material)
        for i in range(n):
            j = (i + 1) % n
            side = edge_materials[i] if edge_materials is not None else material
            add([front[i], back[i], back[j], front[j]], i, side)

    def cylinder(self, start, end, radius, material, sides=8):
        self.tube([start, end], radius, material, sides, smooth=(sides > 6))

    def tube(self, points, radius, material, sides=6, smooth=True):
        """Sweep a round rod with a transported frame and a continuous UV strip."""
        path = np.array(points, dtype=float)
        steps = np.diff(path, axis=0)
        lengths = np.linalg.norm(steps, axis=1)
        directions = [unit(v) for v in steps]
        along = np.r_[0.0, np.cumsum(lengths)]
        rings = []
        spoke = None
        for i, center in enumerate(path):
            if i == 0:
                tangent = directions[0]
            elif i == len(path) - 1:
                tangent = directions[-1]
            else:
                tangent = unit(directions[i - 1] + directions[i])
            if spoke is None:
                spoke = np.eye(3)[np.argmin(np.abs(tangent))]
            spoke = unit(spoke - tangent * np.dot(tangent, spoke))
            other = np.cross(tangent, spoke)
            ring = []
            for j in range(sides):
                angle = math.tau * j / sides
                ring.append(center + radius * (math.cos(angle) * spoke + math.sin(angle) * other))
            rings.append(ring)
        self.face(rings[0][::-1], material)
        self.face(rings[-1], material)
        width, length = SWATCH_METRES[material]
        arc = math.tau * radius / (sides * width)
        along /= length
        for i, (a, b) in enumerate(zip(rings, rings[1:])):
            for j in range(sides):
                k = (j + 1) % sides
                coords = [(j * arc, along[i]), ((j + 1) * arc, along[i]),
                          ((j + 1) * arc, along[i + 1]), (j * arc, along[i + 1])]
                self.face([a[j], a[k], b[k], b[j]], material, coords, smooth=smooth)


def build_drain_channels(g):
    # A single cast section keeps the inverts and the slab continuous under the joints.
    # Follow the right curb down into the radiused gutter and back up its mortar bed.
    half = [(1.793, .000), (1.800, .007), (1.800, .186), (1.793, .195),
            (1.718, .195), (1.707, .187), (1.702, .103), (1.695, .085),
            (1.684, .076), (1.657, .069), (1.570, .065), (1.531, .068),
            (1.515, .075), (1.503, .090), (1.498, .105), (1.494, .179),
            (1.488, .188), (1.487, .237), (1.485, .240), (1.389, .240),
            (1.385, .235), (1.383, .185), (1.379, .140)]
    profile = half + [(-x, z) for x, z in reversed(half)]
    stations = [(-3., 1.), (-2.996, .65), (-2.991, 0.)]
    for y in (-1., 1.):
        stations.extend([(y-.009, 0.), (y-.004, .65), (y, 1.),
                         (y+.004, .65), (y+.009, 0.)])
    stations.extend([(2.991, 0.), (2.996, .65), (3., 1.)])
    rings = []
    for y, joint in stations:
        ring = []
        for x, z in profile:
            inset = max(abs(x) - 1.790, 0.) * .28
            ring.append((x - math.copysign(inset * joint, x), y,
                         z - joint * .008 * min(1., z / .14)))
        rings.append(ring)
    g.face(rings[0], "concrete")
    g.face(rings[-1][::-1], "concrete")
    for front, back in zip(rings, rings[1:]):
        for i in range(len(profile)):
            j = (i + 1) % len(profile)
            g.face([front[i], back[i], back[j], front[j]], "concrete")

    # Glazed bullnose coping: a long return hangs over the wet side of the channel.
    # Each .30 m piece has a 2.8 mm physical joint, centred on its texture's grout.
    coping = [(1.379, .193), (1.388, .193), (1.388, .239), (1.486, .239),
              (1.487, .166), (1.495, .166), (1.497, .239), (1.493, .245),
              (1.486, .249), (1.389, .249), (1.382, .245), (1.379, .239)]
    for sign in (-1., 1.):
        section = [(sign*x, z) for x, z in coping]
        arclength = [0.]
        for a, b in zip(section, section[1:] + section[:1]):
            arclength.append(arclength[-1] + math.dist(a, b))

        def tile_uv(p, edge):
            x, y, z = p
            if edge < 0:
                return x / .20, z / .20
            a = section[edge]
            return (.10 + (arclength[edge] + math.dist((x, z), a)) / .20,
                    (y + 3.) / 1.20)

        for i in range(20):
            g.prism_y(section, -3. + i*.30 + .0014, -3. + (i+1)*.30 - .0014,
                      "drain", uv=tile_uv)


def ballast_elevation(x, y):
    # All longitudinal periods divide 6 m, including the tamped hollows between ties.
    angle = math.tau * (y + 3.) / 6.
    shoulder = min(1., max(0., (abs(x) - 1.23) / .15))
    return (.243 - .017 * shoulder * shoulder
            + .0038 * math.sin(12.7*x + 3.*angle)
            + .0025 * math.cos(7.3*x - 7.*angle)
            + .0021 * math.sin(24.*x + 10.*angle)
            + .0015 * math.cos(37.*x - 18.*angle))


def build_ballast_surface(g):
    nx, ny = 24, 44
    rows = []
    for j in range(ny + 1):
        y = -3. + 6.*j/ny
        # Evaluate both seam rows at exactly the same phase.
        rows.append([(x, y, ballast_elevation(x, -3. if j == ny else y))
                     for x in np.linspace(-1.38, 1.38, nx + 1)])
    for j in range(ny):
        for i in range(nx):
            a, b = rows[j][i:i+2]
            d, c = rows[j+1][i:i+2]
            triangles = ((a, b, c), (a, c, d)) if (i+j) % 2 else ((a, b, d), (b, c, d))
            for tri in triangles:
                g.face(tri, "ballast", [((x + 1.38) / 2.76, (y + 3.) / 3.)
                                        for x, y, z in tri], smooth=True)
    # The detailed front cut remains visible when inspecting a single loose module.
    border = rows[0] + [row[-1] for row in rows[1:]]
    border += list(reversed(rows[-1][:-1])) + [r[0] for r in reversed(rows[1:-1])]
    for a, b in zip(border, border[1:] + border[:1]):
        lower_a, lower_b = (a[0], a[1], .140), (b[0], b[1], .140)
        wall = [lower_a, lower_b, b, a]
        # Preserve the oil band's lateral position in the exposed longitudinal cuts.
        if a[1] == b[1]:
            wall_uvs = [((x + 1.38) / 2.76, (z - .140) / 3.) for x, y, z in wall]
        else:
            wall_uvs = [((z - .140) / 2.76, (y + 3.) / 3.) for x, y, z in wall]
        g.face(wall, "ballast", wall_uvs)
        g.face([lower_b, lower_a, (0., 0., .140)], "ballast")


def emit_basalt_stone(g, rings):
    # Lower ring is buried. The two fracture bands and planar crown catch grazing light.
    faces = [rings[0][::-1], rings[-1]]
    n = len(rings[0])
    for low, high in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.extend([[low[i], low[j], high[j]], [low[i], high[j], high[i]]])
    ymin = min(p[1] for ring in rings for p in ring)
    ymax = max(p[1] for ring in rings for p in ring)
    if ymin >= -3. and ymax <= 3.:
        for f in faces:
            g.face(f, "basalt")
        return

    # A fracture crossing a module end is split and wrapped to the opposite end.
    # Use the unwrapped polygon's projection on both halves so its PBR grain lines up.
    seam = -3. if ymin < -3. else 3.
    cross_section = {}
    for f in faces:
        for sign in (1., -1.):
            clipped = []
            for a, b in zip(f, f[1:] + f[:1]):
                a_in = sign * (a[1] - seam) >= 0
                b_in = sign * (b[1] - seam) >= 0
                if a_in:
                    clipped.append(a)
                if a_in != b_in:
                    t = (seam - a[1]) / (b[1] - a[1])
                    p = (a[0] + t*(b[0]-a[0]), seam, a[2] + t*(b[2]-a[2]))
                    clipped.append(p)
                    cross_section[(round(p[0], 12), round(p[2], 12))] = p
            if len(clipped) >= 3:
                offset = -2.*seam if sign*seam > 0. else 0.
                g.face([(x, y+offset, z) for x, y, z in clipped], "basalt",
                       projected_uv(clipped, "basalt"))
    cap = list(cross_section.values())
    cx = sum(p[0] for p in cap) / len(cap)
    cz = sum(p[2] for p in cap) / len(cap)
    cap.sort(key=lambda p: math.atan2(p[2]-cz, p[0]-cx))
    g.face([(x, -3., z) for x, y, z in cap], "basalt")
    g.face([(x, 3., z) for x, y, z in reversed(cap)], "basalt")


def scatter_ballast(g):
    rng = np.random.default_rng(30983)
    centres = []
    # Ten full inter-sleeper bays are distributed on the six-metre loop.
    for bay in range(10):
        mid = -3. + bay*.6
        for row in (-1, 0, 1):
            for col in range(13):
                x = -1.23 + (col + rng.uniform(.10, .90)) * (2.46/13.)
                y = mid + row*.093 + rng.uniform(-.027, .027)
                centres.append((x, y))
    # The strip beyond each end of the ties carries a second scatter at every Y.
    for side in (-1, 1):
        for i in range(46):
            x = side * rng.uniform(1.278, 1.328)
            y = -3. + (i + rng.uniform(.12, .88)) * (6./46.)
            if side == -1 and any(abs(y - (-2.70 + j*1.20)) < .145 for j in range(5)):
                continue
            centres.append((x, y))

    for x, y in centres:
        y = (y + 3.) % 6. - 3.
        n = int(rng.choice([4, 5, 5, 6]))
        twist = rng.uniform(0., math.tau)
        a, b = rng.uniform(.026, .047), rng.uniform(.019, .034)
        tilt_x, tilt_y = rng.uniform(-.12, .12, 2)
        surface = ballast_elevation(x, y)
        summit = min(.265, surface + rng.uniform(.011, .024))
        rings = [[], [], []]
        for i in range(n):
            angle = math.tau*i/n + rng.uniform(-.13, .13)
            radius = rng.uniform(.82, 1.10)
            dx, dy = a*radius*math.cos(angle), b*radius*math.sin(angle)
            dx, dy = dx*math.cos(twist)-dy*math.sin(twist), dx*math.sin(twist)+dy*math.cos(twist)
            top = rng.uniform(.49, .73)
            rings[0].append((x+.72*dx, y+.72*dy, surface-.010))
            rings[1].append((x+dx, y+dy, summit-rng.uniform(.005, .010)))
            rings[2].append((x+top*dx, y+top*dy, summit+top*(dx*tilt_x + dy*tilt_y)))
        emit_basalt_stone(g, rings)


def build_trackbed(g):
    build_drain_channels(g)
    build_ballast_surface(g)
    scatter_ballast(g)


def sleeper(g, y):
    """Loft the precast mould across the track. Each rail seat has a level land."""
    # Half-length stations: x, base half-width, top half-width, top elevation.
    mould = [
        (0.000, .129, .094, .277), (.310, .129, .094, .277),
        (.430, .134, .100, .279), (.570, .150, .118, .290),
        (.940, .150, .118, .290), (1.050, .144, .111, .285),
        (1.197, .142, .110, .285), (1.225, .131, .100, .279),
    ]
    stations = [(-x, a, b, z) for x, a, b, z in mould[:0:-1]] + mould
    rings = []
    for x, base, top, height in stations:
        yz = [
            (-base + .007, .229), (base - .007, .229), (base, .236),
            (top + .006, height - .009), (top - .003, height),
            (-top + .003, height), (-top - .006, height - .009), (-base, .236),
        ]
        rings.append([(x, y + dy, z) for dy, z in yz])
    g.face(rings[0][::-1], "concrete")
    for left, right in zip(rings, rings[1:]):
        for i in range(8):
            j = (i + 1) % 8
            g.face([left[i], left[j], right[j], right[i]], "concrete")
    g.face(rings[-1], "concrete")


def section_uv(profile, cycle_width, v_period, top_edges=(), top_limits=None, wrap_origin=None):
    """Unwrap each longitudinal section edge by its length, including verticals."""
    perimeter = [0.]
    for i, (x, z) in enumerate(profile):
        x1, z1 = profile[(i + 1) % len(profile)]
        perimeter.append(perimeter[-1] + math.hypot(x1 - x, z1 - z))

    def uv(point, edge):
        x, y, z = point
        if edge < 0:
            return (x - profile[0][0]) / cycle_width, (z - profile[0][1]) / cycle_width
        if edge in top_edges:
            u = (x - top_limits[0]) / (top_limits[1] - top_limits[0])
        else:
            sx, sz = profile[edge]
            distance = perimeter[edge] + math.hypot(x - sx, z - sz)
            if wrap_origin is None:
                u = distance / cycle_width
            else:
                # Continue the painted pattern around both outside bends; its
                # only wrap seam falls on the shadowed lower inside return.
                u = (perimeter[wrap_origin] - distance) / cycle_width
        return u, (y + 3.) / v_period

    return uv


def running_rail(g, center):
    # One rolled Vignoles section. The web fillets flare out into the foot and head.
    right = [
        (.071, .311), (.075, .313), (.075, .318), (.072, .321),
        (.029, .328), (.016, .333), (.010, .340), (.008, .350),
        (.008, .396), (.010, .404), (.015, .410), (.028, .414),
        (.033, .417), (.035, .421), (.035, .438), (.034, .442),
        (.031, .4455), (.025, .4480), (.015, .4494),
    ]
    profile = [(center + x, z) for x, z in right + [(0., .450)]]
    profile.extend((center - x, z) for x, z in reversed(right))
    crown = {i for i, (_, z) in enumerate(profile)
             if min(z, profile[(i + 1) % len(profile)][1]) >= .438}
    materials = ["rail_crown" if i in crown else "rail_oxide" for i in range(len(profile))]
    uv = section_uv(profile, .25, 1., crown, (center - .035, center + .035))
    g.prism_y(profile, -3., 3., "rail_oxide", edge_materials=materials, uv=uv, smooth_edges=crown)


def turned_part(g, x, y, zr, sides, material, smooth=False):
    """Stack coaxial rings. Polygon flats stay visible on forged nuts."""
    rings = []
    for z, radius in zr:
        ring = []
        for i in range(sides):
            angle = 2. * math.pi * (i + .5) / sides
            ring.append((x + radius * math.cos(angle), y + radius * math.sin(angle), z))
        rings.append(ring)
    g.face(rings[0][::-1], material)
    for lower, upper in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            g.face([lower[i], lower[j], upper[j], upper[i]], material, smooth=smooth)
    g.face(rings[-1], material)


def coach_head(g, x, y, z, radius):
    """Washer and forged hex head with a top chamfer. z is its mounting surface."""
    washer_top = z + radius * .20
    g.cylinder((x, y, z - .0005), (x, y, washer_top), radius * 1.33, "rail_oxide", sides=10)
    turned_part(g, x, y, [
        (washer_top, radius * .90), (washer_top + radius * .10, radius),
        (washer_top + radius * .63, radius), (washer_top + radius * .80, radius * .80),
    ], 6, "hardware")


def spring_clip(g, x, y, side):
    # The straight pin is driven lengthwise into the cast shoulder. The outer
    # loop stores spring tension and the returned toe bears on the rail foot.
    path = [
        (.104, -.024, .325), (.104, .026, .325), (.105, .044, .326),
        (.115, .054, .329), (.127, .051, .334), (.135, .037, .338),
        (.136, .014, .339), (.132, -.002, .336), (.120, -.011, .329),
        (.103, -.012, .324), (.088, -.009, .326), (.076, -.001, .333),
        (.064, .012, .334), (.056, .019, .330), (.052, .020, .326),
    ]
    g.tube([(x + side * dx, y + side * dy, z) for dx, dy, z in path],
           .0072, "hardware", sides=7)


def rail_seat(g, center, y):
    # Register the oily witness rings in the hardware swatch to the two anchor bolts.
    bolt_dx, bolt_dy = .139, -.057
    bolt_radius_sq = bolt_dx**2 + bolt_dy**2

    def plate_uv(point):
        dx, dy = point[0] - center, point[1] - y
        return (.5 + .30 * (dx * bolt_dx + dy * bolt_dy) / bolt_radius_sq,
                .5 + .60 * (dy * bolt_dx - dx * bolt_dy) / bolt_radius_sq)

    g.box((center, y, .298), (.338, .209, .016), "hardware", bevel=.003, top_uv=plate_uv)
    # Rail pad is distinct from the cast tie plate and sits flush to the foot.
    g.box((center, y, .3085), (.158, .188, .005), "insulator", bevel=.0015)
    for side in (-1, 1):
        # Shoulders stand over the inserted clip tails. The side prongs leave a
        # longitudinal opening beneath their arched crown.
        shoulder = [
            (.083, .305), (.096, .305), (.096, .322), (.100, .332),
            (.107, .332), (.112, .322), (.112, .305), (.124, .305),
            (.124, .325), (.118, .337), (.112, .341), (.096, .341),
            (.089, .336), (.083, .325),
        ]
        g.prism_y([(center + side * dx, z) for dx, z in shoulder],
                  y - .017, y + .017, "rail_oxide")
        spring_clip(g, center, y, side)
        coach_head(g, center + side * bolt_dx, y + side * bolt_dy, .306, .017)


def power_rail(g):
    center = -1.24
    contact = [
        (-.046, .363), (.046, .363), (.050, .367), (.050, .373),
        (.030, .375), (.026, .381), (.026, .399), (.044, .403),
        (.044, .408), (-.044, .408), (-.044, .403), (-.026, .399),
        (-.026, .381), (-.030, .375), (-.050, .373), (-.050, .367),
    ]
    contact = [(center + dx, z) for dx, z in contact]
    g.prism_y(contact, -3., 3., "hardware", uv=section_uv(contact, .30, 1.5))

    # An inverted channel with an open underside. Thickness can be read at the
    # exposed ends and along the rolled lower edges under the yellow cover.
    hood = [
        (-.070, .377), (-.063, .377), (-.063, .414), (-.058, .420),
        (.058, .420), (.063, .414), (.063, .378), (.070, .378),
        (.070, .416), (.066, .423), (.060, .427), (-.060, .427),
        (-.066, .423), (-.070, .416),
    ]
    hood = [(center + dx, z) for dx, z in hood]
    uv = section_uv(hood, .120, 3., wrap_origin=11)
    g.prism_y(hood, -3., 3., "shroud", uv=uv)


def power_support(g, y):
    center = -1.24
    # The plate overhangs the sleeper end; the two anchor rows both bite into
    # concrete. The upper shoe is electrically isolated from the lower casting.
    g.box((center + .053, y, .291), (.238, .194, .018), "rail_oxide", bevel=.004)
    for dx in (.046, .139):
        for dy in (-.063, .063):
            coach_head(g, center + dx, y + dy, .300, .012)
    cheek = [
        (-.049, .300), (.097, .300), (.097, .306), (.063, .309),
        (.035, .321), (.022, .329), (-.032, .329), (-.049, .312),
    ]
    for dy in (-.032, .032):
        g.prism_y([(center + dx, z) for dx, z in cheek],
                  y + dy - .009, y + dy + .009, "rail_oxide")
    turned_part(g, center, y, [
        (.327, .046), (.332, .049), (.334, .033), (.339, .031),
        (.342, .052), (.345, .052), (.348, .032), (.352, .031),
        (.355, .049), (.358, .048), (.360, .034), (.366, .035),
    ], 12, "insulator", smooth=True)
    g.box((center, y, .366), (.128, .117, .007), "hardware", bevel=.002)
    # A folded clamp wraps the hood on both sides and leaves the yellow visible
    # through the centre. A lateral pin and a captive top screw secure the clamp.
    strap = [
        (-.077, .367), (-.067, .367), (-.067, .418), (-.060, .428),
        (.060, .428), (.067, .418), (.067, .367), (.077, .367),
        (.077, .420), (.071, .432), (.063, .437), (-.063, .437),
        (-.071, .432), (-.077, .420),
    ]
    g.prism_y([(center + dx, z) for dx, z in strap], y - .045, y + .045, "hardware")
    coach_head(g, center, y, .437, .009)
    for side in (-1, 1):
        g.cylinder((center + side * .076, y, .392),
                   (center + side * .082, y, .392), .019, "rail_oxide", sides=12)
        g.cylinder((center + side * .081, y, .392),
                   (center + side * .089, y, .392), .013, "hardware", sides=6)


def build_railwork(g):
    rail_centers = (-.7525, .7525)
    for center in rail_centers:
        running_rail(g, center)
    power_rail(g)
    for i in range(10):
        y = -2.7 + i * .6
        sleeper(g, y)
        for center in rail_centers:
            rail_seat(g, center, y)
        if i % 2 == 0:
            power_support(g, y)


def make_geometry():
    geometry = TrackGeometry()
    build_trackbed(geometry)
    build_railwork(geometry)
    return geometry


def verify_geometry(vertices, triangles):
    points = np.asarray(vertices, dtype=float)
    godot = points[:, (0, 2, 1)].copy()
    godot[:, 2] *= -1
    low, high = points.min(axis=0), points.max(axis=0)
    print(f"{ASSET} | {triangles:,} triangles (one module)")
    for label, coords in (("Blender XYZ", points), ("Godot XYZ", godot)):
        lower, upper = coords.min(axis=0), coords.max(axis=0)
        print(f"  {label} (m): min {lower}  max {upper}  size {upper-lower}")
    assert abs(low[2]) <= 0.005, "Slab bottom is off datum"
    assert np.allclose(high - low, (3.60, 6.00, 0.45), rtol=0, atol=0.03), "Wrong envelope"
    assert np.allclose([low[1], high[1]], [-3, 3], rtol=0, atol=1e-6), "Invalid tiling pitch"
    assert 12000 <= triangles <= 45000, "Triangle budget exceeded or under-detailed"


def make_material(key):
    import bpy

    material = bpy.data.materials.new("C03 | " + MATERIALS[key])
    material.use_backface_culling = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (240, 120)
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (565, 120)
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    sockets = (("albedo", "Base Color"), ("roughness", "Roughness"),
               ("metallic", "Metallic"), ("normal", "Normal"))
    for row, (kind, socket) in enumerate(sockets):
        path = TEXTURES / f"{key}_{kind}.png"
        img = bpy.data.images.load(str(path), check_existing=True)
        img.colorspace_settings.name = "sRGB" if kind == "albedo" else "Non-Color"
        img.pack()
        node = nodes.new("ShaderNodeTexImage")
        node.image = img
        node.extension = "REPEAT"
        node.label = kind.capitalize()
        node.location = (-450, 360 - 300 * row)
        color = node.outputs["Color"]
        if kind == "normal":
            normal = nodes.new("ShaderNodeNormalMap")
            normal.space = "TANGENT"
            normal.uv_map = "UVMap"
            normal.location = (-70, node.location.y)
            links.new(color, normal.inputs["Color"])
            color = normal.outputs["Normal"]
        links.new(color, shader.inputs[socket])
    return material


def build_and_export():
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    geometry = make_geometry()
    mesh = bpy.data.meshes.new(ASSET)
    mesh.from_pydata(geometry.vertices, [], geometry.faces)
    mesh.update()
    if mesh.validate(verbose=True):
        raise ValueError("Mesh validation changed authored topology")
    keys = list(MATERIALS)
    for key in keys:
        mesh.materials.append(make_material(key))
    indices = np.asarray([keys.index(k) for k in geometry.materials], dtype=np.int32)
    mesh.polygons.foreach_set("material_index", indices)
    mesh.polygons.foreach_set("use_smooth", np.asarray(geometry.smooth, dtype=np.bool_))
    uv_layer = mesh.uv_layers.new(name="UVMap")
    uv_layer.uv.foreach_set("vector", np.asarray(geometry.uvs, dtype=np.float32).ravel())
    mesh.update()

    obj = bpy.data.objects.new(ASSET, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    # Blender's glTF exporter calculates tangent space on triangles and quads.
    # Tessellate the concave end caps before it requests MikkTSpace tangents.
    caps = obj.modifiers.new("Tessellate profile caps", "TRIANGULATE")
    caps.min_vertices = 5
    bpy.ops.object.modifier_apply(modifier=caps.name)
    # The profiles carry real chamfers. Area-weighted normals preserve the broad
    # machined faces beside narrow radii, especially under the platform strip light.
    weighted = obj.modifiers.new("Machined face normals", "WEIGHTED_NORMAL")
    weighted.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=weighted.name)
    mesh = obj.data
    mesh.calc_tangents(uvmap="UVMap")
    mesh.calc_loop_triangles()
    verify_geometry([v.co[:] for v in mesh.vertices], len(mesh.loop_triangles))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT), export_format="GLB", export_apply=True, export_yup=True,
        export_materials="EXPORT", export_image_format="AUTO", export_tangents=True,
    )
    if result != {"FINISHED"}:
        raise RuntimeError(f"C03 GLB export returned {result}")
    print(f"Exported {OUTPUT} ({OUTPUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_and_export()
