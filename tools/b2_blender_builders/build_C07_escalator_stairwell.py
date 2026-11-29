"""Build the stopped westbound escalator for B2 Zero Station in Blender 5.2.1.

Run gen_textures_C07_escalator_stairwell.py with system Python first. From the
coordinator, run Blender --background --python-exit-code 1 --python <this file>.
Blender +Y is the low entry, -Y the high landing. All geometry is in metres.
"""

from dataclasses import dataclass, field
from itertools import product
import math
from pathlib import Path

import numpy as np


ASSET = 'C07_escalator_stairwell'
HERE = Path(__file__).resolve().parent
TEXTURES = HERE / 'textures' / ASSET
OUT_PATH = HERE.parents[1] / 'godot' / 'assets' / 'b2_props' / 'active' / (ASSET + '.glb')
# Metres per tile. Glass and enamel artwork supply registered UV coordinates.
REPEAT = {'tile': 1.2, 'concrete': .94, 'steel': .63, 'skirt': .82, 'tread': .52,
          'rubber': .25, 'iron': .46}
MIN_FACE_AREA = 1e-11


@dataclass
class MeshBatch:
    vertices: list = field(default_factory=list)
    triangles: list = field(default_factory=list)
    uvs: list = field(default_factory=list)
    smooth: list = field(default_factory=list)


def unit(vector):
    length = np.linalg.norm(vector)
    if length < 1e-12:
        raise ValueError('Zero-length direction')
    return vector / length


def oriented_box_face(indices, vertices, outward):
    a, b, c = (np.asarray(vertices[i]) for i in indices[:3])
    if np.dot(np.cross(b - a, c - a), outward) < 0:
        return tuple(reversed(indices))
    return tuple(indices)


def cross2(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def cap_triangles(outline):
    """Ear-clip a CCW, simple YZ section, including concave stringer profiles."""
    ring = list(range(len(outline)))
    result = []
    while len(ring) > 3:
        for j, center in enumerate(ring):
            left, right = ring[j - 1], ring[(j + 1) % len(ring)]
            a, b, c = (outline[i] for i in (left, center, right))
            if cross2(a, b, c) <= 1e-12:
                continue
            if any(min(cross2(a, b, outline[k]), cross2(b, c, outline[k]),
                       cross2(c, a, outline[k])) >= -1e-12 for k in ring
                   if k not in (left, center, right)):
                continue
            result.append((left, center, right))
            del ring[j]
            break
        else:
            raise ValueError('Prism outline intersects itself or contains a duplicate corner')
    return result + [tuple(ring)]


class Geometry:
    """Indexed triangles batched by assembly and finish. No Blender context needed."""

    def __init__(self):
        self.section = 'Enclosure'
        self.batches = {}

    def _mesh(self, label, mat, vertices, faces, uvs=None, smooth=None):
        batch = self.batches.setdefault((self.section, mat), MeshBatch())
        offset = len(batch.vertices)
        vertices = np.asarray(vertices, dtype=float)
        if not np.isfinite(vertices).all():
            raise ValueError(f'{label}: non-finite coordinate')
        # Prisms submit pre-triangulated caps; other faces are convex and use a fan.
        triangles, corners, face_ids = [], [], []
        for i, face in enumerate(faces):
            for k in range(1, len(face) - 1):
                corners.append((0, k, k + 1))
                triangles.append((face[0], face[k], face[k + 1]))
                face_ids.append(i)
        coords = vertices[triangles]
        normals = np.cross(coords[:, 1] - coords[:, 0], coords[:, 2] - coords[:, 0])
        # Apply the area filter before unwrapping even the smallest chamfer.
        valid = np.linalg.norm(normals, axis=1) > 2 * MIN_FACE_AREA
        if not valid.any():
            return
        batch.vertices.extend(vertices.tolist())
        triangles = np.array(triangles, dtype=int)[valid]
        coords, normals = coords[valid], normals[valid]
        face_ids = np.array(face_ids, dtype=int)[valid]
        if uvs is None:
            major = np.argmax(abs(normals), axis=1)
            tex = np.empty((len(coords), 3, 2))
            for axis, columns in enumerate(((1, 2), (0, 2), (0, 1))):
                mask = major == axis
                uv = coords[mask][:, :, columns].copy()
                sign = np.sign(normals[mask, axis])[:, None]
                if axis == 2:
                    uv[:, :, 1] *= sign
                else:
                    uv[:, :, 0] *= sign if axis == 0 else -sign
                tex[mask] = uv / REPEAT.get(mat, 1.0)
        else:
            corners = np.array(corners, dtype=int)[valid]
            tex = np.array([[uvs[i][c] for c in tri] for i, tri in zip(face_ids, corners)])
        ab, ac = tex[:, 1] - tex[:, 0], tex[:, 2] - tex[:, 0]
        uv_area = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
        if not np.isfinite(tex).all() or (abs(uv_area) < 1e-15).any():
            raise ValueError(f'{label}: invalid triangle UVs')
        batch.triangles.extend((triangles + offset).tolist())
        batch.uvs.extend(tex.tolist())
        batch.smooth.extend([False] * len(tex) if smooth is None else [smooth[i] for i in face_ids])

    def face(self, label, mat, points, uvs=None):
        self._mesh(label, mat, points, [tuple(range(len(points)))],
                   uvs=None if uvs is None else [uvs])

    def box(self, label, mat, center, size, bevel=0.0):
        half = np.asarray(size) * .5
        if min(half) <= 0:
            raise ValueError(f'{label}: box dimensions must be positive')
        bevel = min(bevel, min(half) * .9)
        verts, faces, corner_ids = [], [], {}
        signs = list(product((-1, 1), repeat=3))
        # Each corner has three vertices, one on each adjacent principal face.
        # Joining them makes true clipped edges and a triangular corner facet.
        for corner in signs:
            for axis in range(3 if bevel else 1):
                radii = half.copy() - bevel
                radii[axis] = half[axis]
                corner_ids[corner, axis] = len(verts)
                verts.append(tuple(np.asarray(center) + np.asarray(corner) * radii))

        def corner_index(corner, axis):
            return corner_ids[tuple(corner), axis if bevel else 0]

        for axis in range(3):
            b, c = (axis + 1) % 3, (axis + 2) % 3
            for side in (-1, 1):
                indices = []
                for vb, vc in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    corner = [side] * 3
                    corner[b], corner[c] = vb, vc
                    indices.append(corner_index(corner, axis))
                faces.append(tuple(indices if side > 0 else reversed(indices)))
            if bevel:
                for sb, sc in product((-1, 1), repeat=2):
                    lo, hi = [-1] * 3, [1] * 3
                    lo[b] = hi[b] = sb
                    lo[c] = hi[c] = sc
                    outward = np.array(lo) + hi
                    band = [corner_index(lo, b), corner_index(hi, b),
                            corner_index(hi, c), corner_index(lo, c)]
                    faces.append(oriented_box_face(band, verts, outward))
        if bevel:
            for corner in signs:
                ids = [corner_index(corner, axis) for axis in range(3)]
                faces.append(oriented_box_face(ids, verts, corner))
        self._mesh(label, mat, verts, faces)

    def prism(self, label, mat, x0, x1, yz_outline):
        outline = list(map(tuple, yz_outline))
        if outline[0] == outline[-1]:
            outline.pop()
        area = sum(y * outline[(i + 1) % len(outline)][1] - z * outline[(i + 1) % len(outline)][0]
                   for i, (y, z) in enumerate(outline))
        if area < 0:
            outline.reverse()
        n = len(outline)
        caps = cap_triangles(outline)
        vertices = [(x, y, z) for x in sorted((x0, x1)) for y, z in outline]
        faces = [tuple(reversed(tri)) for tri in caps]
        faces += [tuple(i + n for i in tri) for tri in caps]
        faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        self._mesh(label, mat, vertices, faces)

    def tube(self, label, mat, points, radius, sides=8, closed=False):
        centers = np.asarray(points, dtype=float)
        if closed and np.allclose(centers[0], centers[-1], atol=1e-10, rtol=0):
            centers = centers[:-1]
        count = len(centers)
        segments = np.roll(centers, -1, axis=0) - centers
        if not closed:
            segments = segments[:-1]
        lengths = np.linalg.norm(segments, axis=1)
        if (lengths < 1e-10).any():
            raise ValueError(f'{label}: duplicate tube centers')
        directions = segments / lengths[:, None]
        tangents = []
        for i in range(count):
            if not closed and i in (0, count - 1):
                tangents.append(directions[0 if i == 0 else -1])
            else:
                tangents.append(unit(directions[i - 1] + directions[i]))
        # A fixed plane normal gives closed chain links a twist-free seam.
        normal = np.cross(directions[0], directions[len(directions) // 4])
        if closed and np.linalg.norm(normal) > 1e-6:
            radial = unit(normal)
        else:
            radial = np.eye(3)[np.argmin(abs(tangents[0]))]
        angles = 2 * math.pi * np.arange(sides) / sides
        rings = []
        for pos, tangent in zip(centers, tangents):
            radial = unit(radial - np.dot(radial, tangent) * tangent)
            side = np.cross(tangent, radial)
            rings.append(pos + radius * (np.outer(np.cos(angles), radial) + np.outer(np.sin(angles), side)))
        faces, uvs = [], []
        distances = np.r_[0, np.cumsum(lengths)] / REPEAT.get(mat, 1.0)
        perimeter = 2 * math.pi * radius / REPEAT.get(mat, 1.0)
        for i in range(len(segments)):
            j = (i + 1) % count
            for k in range(sides):
                a, b = k, (k + 1) % sides
                faces.append((i*sides + a, i*sides + b, j*sides + b, j*sides + a))
                v0, v1 = perimeter * k/sides, perimeter * (k+1)/sides
                uvs.append(((distances[i], v0), (distances[i], v1),
                            (distances[i+1], v1), (distances[i+1], v0)))
        smooth = [sides >= 8] * len(faces)
        if not closed:
            circle = list(zip(np.cos(angles) * radius, np.sin(angles) * radius))
            faces.extend((tuple(reversed(range(sides))), tuple(range((count-1)*sides, count*sides))))
            uvs.extend((circle[::-1], circle))
            smooth.extend((False, False))
        self._mesh(label, mat, np.concatenate(rings), faces, uvs, smooth)


def build_mechanism(g):
    """Cast step band, removable combs and the two steel-backed moving belts."""
    from math import cos, hypot, pi, sin

    entrance, summit = 1.85, -2.03
    low, high = 0.126, 2.22
    count, flutes = 23, 64
    half_width = 0.946
    pitch = 2 * half_width / flutes
    run = (entrance - summit) / count
    rise = (high - low) / (count - 1)
    rib_height = 0.006
    g.section = "Step band"

    def screw_face(label, material, center, r, sides, facing=0):
        # Flush hardware needs only its visible head. 'facing' is signed X
        # for a vertical door; zero denotes an upward-facing deck.
        x, y, z = center
        circle = [(cos(2 * pi * i / sides) * r, sin(2 * pi * i / sides) * r)
                  for i in range(sides)]
        points = ([(x, y + facing * u, z + v) for u, v in circle] if facing else
                  [(x + u, y + v, z) for u, v in circle])
        g.face(label, material, points)

    # A continuous folded surface wraps over each nose and down the visible
    # riser. Each valley lines up with the teeth in both stationary combs.
    for number in range(count):
        front = entrance - run * number
        back = front - run + 0.0015
        level = low + rise * number - rib_height
        previous = level - rise - 0.006 if number else low - 0.035
        crest = []
        nose = []
        foot = []
        for sample in range(2 * flutes + 1):
            raised = sample % 2
            x = -half_width + sample * pitch / 2
            z = level + raised * rib_height
            y = front + raised * 0.004
            crest.append((x, back, z))
            nose.append((x, y, z))
            foot.append((x, y, previous))
        for i in range(2 * flutes):
            # Station-space UVs keep the brushed and grooved maps continuous
            # across small facets instead of restarting the grain on each rib.
            j = i + 1
            material = "amber" if i in (2, 3, 2 * flutes - 4, 2 * flutes - 3) else "tread"
            roof = [nose[i], crest[i], crest[j], nose[j]]
            g.face("Fluted aluminium step", material, roof,
                   [(x / 0.58, -y / 0.58) for x, y, z in roof])
            riser = [foot[i], nose[i], nose[j], foot[j]]
            g.face("Cast ribbed riser", material, riser,
                   [(x / 0.58, z / 0.58) for x, y, z in riser])

    # The incline starts below the *back* of the first tread. This keeps
    # the upper chord below every flute valley over the full step depth.
    g.prism("Black step truss", "dark", -half_width, half_width,
            [(2.46, 0.045), (-2.43, 0.045), (-2.43, high - 0.045),
             (summit, high - 0.045), (entrance - run, low - 0.045), (2.46, low - 0.045)])

    g.section = "Inspection decks and combs"
    for sign, edge, level, tail in ((1, entrance, low, 2.46), (-1, summit, high, -2.43)):
        # Local positive distance points away from the moving stairs on each deck.
        def deck_y(distance):
            return edge + sign * distance

        depth = abs(tail - edge)
        g.box("Recessed landing bed", "dark", (0, deck_y(depth / 2), level - 0.024),
              (2 * half_width + 0.035, depth, 0.041), 0.004)
        lid_depth = depth - 0.13
        for bay in range(3):
            width = 2 * half_width / 3
            mid = -half_width + (bay + 0.5) * width
            g.box("Removable access lid", "steel", (mid, deck_y(0.126 + lid_depth / 2), level - 0.012),
                  (width - 0.0045, lid_depth, 0.024), 0.002)
            for corner in (-1, 1):
                for inset in (0.148, depth - 0.026):
                    x = mid + corner * (width / 2 - 0.025)
                    y = deck_y(inset)
                    screw_face("Captive cover screw", "skirt", (x, y, level + 0.0008), 0.009, 8)
                    g.face("Drive recess", "dark", [(x + dx, y + dy, level + 0.0010)
                           for dx, dy in ((-0.005, -0.0011), (0.005, -0.0011),
                                          (0.005, 0.0011), (-0.005, 0.0011))])
            # Cast anti-slip grooves stop short of the cover fasteners.
            for k in range(1, 17):
                x = mid + (k / 17 - 0.5) * (width - 0.06)
                g.box("Deck grip rib", "tread", (x, deck_y(0.126 + lid_depth / 2), level + 0.0008),
                      (0.004, lid_depth - 0.054, 0.0016))
        for bay in range(4):
            width = 2 * half_width / 4
            mid = -half_width + (bay + 0.5) * width
            g.box("Replaceable steel comb segment", "steel", (mid, deck_y(0.071), level - 0.003),
                  (width - 0.002, 0.105, 0.019), 0.003)
            g.box("Comb safety inlay", "amber", (mid, deck_y(0.098), level + 0.007),
                  (width - 0.012, 0.009, 0.0015))
            for h in (-1, 1):
                x = mid + h * width * 0.37
                y = deck_y(0.069)
                screw_face("Comb socket bolt", "skirt", (x, y, level + 0.007), 0.007, 6)
        for k in range(1, flutes):
            x = -half_width + k * pitch
            # A wedge narrows to enter the valley between moving step flutes.
            root_y, end_y = deck_y(0.024), deck_y(-0.032)
            root_z, end_z = level + 0.0064, level - 0.002
            top = [(x - 0.006, root_y, root_z), (x - 0.0025, end_y, end_z),
                   (x + 0.0025, end_y, end_z), (x + 0.006, root_y, root_z)]
            bottom = [(vx, vy, vz - 0.004) for vx, vy, vz in top]
            if sign < 0:
                top.reverse()
                bottom.reverse()
            g.face("Comb finger crown", "steel", top)
            for i in (0, 1, 2):
                j = (i + 1) % 4
                g.face("Comb finger flank", "skirt", (bottom[i], bottom[j], top[j], top[i]))

    g.section = "Skirts and handrail returns"
    front_y, back_y = 1.78, -2.15
    radius = 0.232

    def crown(y):
        # Integrating a linear slope ramp rounds off both transitions from the
        # incline to the horizontal landing; the end wheels meet it tangentially.
        start, length, ease = 1.68, 3.72, 0.38
        s = min(max(start - y, 0), length)
        if s < ease:
            distance = s * s / (2 * ease)
        elif s > length - ease:
            distance = length - ease - (length - s) ** 2 / (2 * ease)
        else:
            distance = s - ease / 2
        return 0.831 + 2.092 * distance / (length - ease)

    stations = [front_y, 1.68, 1.585, 1.49, 1.395, 1.30,
                0.56, -0.18, -0.92, -1.66, -1.755, -1.85, -1.945, -2.04, back_y]

    def newel_contour(inset=0):
        r = radius - inset
        outline = [(y, crown(y) - inset) for y in stations]
        for i in range(1, 19):
            t = pi * i / 18
            outline.append((back_y - r * sin(t), crown(back_y) - radius + r * cos(t)))
        outline.extend((y, crown(y) - 2 * radius + inset) for y in reversed(stations[:-1]))
        for i in range(1, 18):
            t = pi * i / 18
            outline.append((front_y + r * sin(t), crown(front_y) - radius - r * cos(t)))
        return outline

    path = newel_contour()
    # The belt is swept as a broad D-section. The polished steel guide below
    # it is wider and reads as a separate bright rim around both return wheels.
    section = [(-0.050, -0.006), (-0.058, 0.007), (-0.052, 0.021), (-0.039, 0.027),
               (0.039, 0.027), (0.052, 0.021), (0.058, 0.007), (0.050, -0.006)]
    for side in (-1, 1):
        xc = side * 1.023

        def span(a, b):
            return sorted((xc + side * a, xc + side * b))

        g.prism("Satin guide beading and return wheel housing", "steel",
                *span(-0.069, 0.069), path)
        belt_rings = []
        path_distance = [0.0]
        for i, (y, z) in enumerate(path):
            prev_y, prev_z = path[i - 1]
            next_y, next_z = path[(i + 1) % len(path)]
            incoming = hypot(y - prev_y, z - prev_z)
            outgoing = hypot(next_y - y, next_z - z)
            ty = (y - prev_y) / incoming + (next_y - y) / outgoing
            tz = (z - prev_z) / incoming + (next_z - z) / outgoing
            norm = hypot(ty, tz)
            belt_rings.append([(xc + x, y + shift * tz / norm, z - shift * ty / norm)
                               for x, shift in section])
            path_distance.append(path_distance[-1] + outgoing)
        for i, ring in enumerate(belt_rings):
            other = belt_rings[(i + 1) % len(path)]
            # Both lower lips embed in the metal guide.
            for k in range(len(section) - 1):
                j = k + 1
                v0, v1 = path_distance[i:i + 2]
                g.face("Extruded rubber handrail", "rubber", (ring[k], other[k], other[j], ring[j]),
                       [(k * 0.12, v0), (k * 0.12, v1),
                        ((k + 1) * 0.12, v1), ((k + 1) * 0.12, v0)])
        # Low kick panels protect the rider's feet. Thin joints interrupt the
        # highlights on the individual stainless upper and lower access doors.
        breaks = [2.15, 1.68, 1.30, 0.56, -0.18, -0.92, -1.66, -2.04, -2.415]
        for first, last in zip(breaks, breaks[1:]):
            a, b = first - 0.002, last + 0.002
            outline = [(a, crown(a) - 0.756), (b, crown(b) - 0.756),
                       (b, crown(b) - 0.392), (a, crown(a) - 0.392)]
            g.prism("Panelled inner skirt", "skirt", *span(-0.077, 0.077), outline)
            rail_pts = [(xc - side * 0.077, y, crown(y) - 0.415) for y in (a, b)]
            g.tube("Stainless skirt reveal", "steel", rail_pts, 0.006, sides=6)
        panel_breaks = [front_y, 1.31, 0.56, -0.18, -0.92, -1.66, back_y]
        for first, last in zip(panel_breaks, panel_breaks[1:]):
            ya, yb = first - 0.003, last + 0.003
            local_y = [ya] + [y for y in stations if yb < y < ya] + [yb]
            panel = [(y, crown(y) - 0.040) for y in local_y]
            panel += [(y, crown(y) - 2 * radius + 0.040) for y in reversed(local_y)]
            for face_side in (-1, 1):
                g.prism("Brushed balustrade access door", "skirt",
                        *span(face_side * 0.068, face_side * 0.073), panel)
            for y in (first - 0.055, last + 0.055):
                for offset in (0.064, 2 * radius - 0.064):
                    z = crown(y) - offset
                    screw_face("Countersunk skirt fastener", "steel",
                               (xc - side * 0.0734, y, z), 0.008, 8, -side)
                    screw_face("Hex drive", "dark", (xc - side * 0.0737, y, z), 0.0034, 6, -side)
        # Bolt-on half-round return end caps share the exact wheel centers.
        for y, direction in ((front_y, 1), (back_y, -1)):
            r = radius - 0.040
            cap = [(y + direction * r * sin(pi * i / 18),
                    crown(y) - radius + r * cos(pi * i / 18)) for i in range(19)]
            for face_side in (-1, 1):
                g.prism("Newel cover cheek", "skirt", *span(face_side * 0.068, face_side * 0.073), cap)
            axle_y = y + direction * 0.062
            axle_z = crown(y) - radius
            g.tube("Wheel inspection boss", "steel",
                   [(xc - side * 0.072, axle_y, axle_z), (xc - side * 0.077, axle_y, axle_z)],
                   0.035, sides=20)
            g.tube("Inset axle socket", "dark",
                   [(xc - side * 0.0765, axle_y, axle_z), (xc - side * 0.0775, axle_y, axle_z)],
                   0.011, sides=6)
        # Recessed caution lights face the step well; a red telltale faces the entrance.
        for y, signal in ((1.86, "fault"), (1.13, "dark"), (-0.37, "dark"), (-1.865, "dark")):
            z = crown(y) - 0.543
            g.box("Safety light bezel", "steel", (xc - side * 0.077, y, z),
                  (0.010, 0.136, 0.034), 0.004)
            g.box("Recessed safety slot", "dark", (xc - side * 0.083, y, z),
                  (0.004, 0.116, 0.020), 0.0015)
            g.box("Safety lens", signal, (xc - side * 0.0855, y, z),
                  (0.0015, 0.098, 0.009))
        for y, extent, material, r in ((2.150, 0.006, "iron", 0.038),
                                       (2.156, 0.0025, "dark", 0.030),
                                       (2.1585, 0.003, "fault", 0.023)):
            g.tube("Entrance fault telltale", material, [(xc, y, 0.289), (xc, y + extent, 0.289)],
                   r, sides=16)


def build_enclosure(g):
    """Tiled retaining structure, laminated glass guards, and suspended wayfinding."""
    # Positions at the two breaks in slope are also expansion joints and glass posts.
    stations = (2.36, 1.70, 0.81, -0.11, -1.01, -1.94, -2.426)
    front_coping, rear_coping = 0.535, 2.505
    rail_height = 0.662
    unit_uv = ((0, 0), (1, 0), (1, 1), (0, 1))

    def elevation(y):
        run = min(1.0, max(0.0, (1.70 - y) / 3.64))
        return front_coping + (rear_coping - front_coping) * run

    def cheek_band(label, mat, x, width, bottom, top):
        """Solid course with a continuous folded profile along the entire wall."""
        breaks = (-2.50, -1.94, 1.70, 2.50)
        yz = [(y, bottom(y)) for y in breaks]
        yz += [(y, top(y)) for y in reversed(breaks)]
        # Remove vertices inside a straight edge, e.g. along the level foundation.
        clean = [p for i, p in enumerate(yz)
                 if abs((p[0] - yz[i - 1][0]) * (yz[(i + 1) % len(yz)][1] - p[1])
                        - (p[1] - yz[i - 1][1]) * (yz[(i + 1) % len(yz)][0] - p[0])) > 1e-9]
        g.prism(label, mat, x - width / 2, x + width / 2, clean)

    def coping(x, ya, yb):
        # A six-sided cap casting. The two top chamfers catch light along the incline.
        section = ((-0.137, -0.100), (0.137, -0.100), (0.137, -0.017),
                   (0.120, 0), (-0.120, 0), (-0.137, -0.017))
        a, b = [[(x + dx, y, elevation(y) + dz) for dx, dz in section] for y in (ya, yb)]
        g.face("Coping end A", "concrete", a)
        g.face("Coping end B", "concrete", b[::-1])
        for i in range(len(section)):
            j = (i + 1) % len(section)
            g.face("Cast concrete coping", "concrete", (a[i], b[i], b[j], a[j]))

    def front_screw(label, coord, axis, sign, radius=0.009):
        """Shallow hex head projecting from a vertical plate."""
        tip = list(coord)
        tip[axis] += sign * 0.005
        g.tube(label, "steel", (coord, tuple(tip)), radius, 6)

    def pane(label, start, end, low_a, low_b, panel_id, normal_order, broken=False):
        """Clip out a real top-edge chip and keep the fracture map continuous across it."""
        atlas = panel_id % 4
        atlas_x, atlas_y = (atlas % 2) * 0.5, (atlas // 2) * 0.5
        inset = 0.0006
        usable = 0.5 - 2 * inset
        # One heavy strike shed a triangular flake from the top edge of this pane.
        profile = ((0, 1), (0.34, 1), (0.405, 0.80), (0.45, 0.88), (0.52, 1),
                   (1, 1)) if broken else ((0, 1), (1, 1))
        height = rail_height - 0.142

        def vertex(t, v):
            xy = tuple(a + t * (b - a) for a, b in zip(start, end))
            return (*xy, low_a + t * (low_b - low_a) + v * height)

        def uv(t, v):
            u = 1 - t if (panel_id // 2) % 2 else t
            return (atlas_x + inset + u * usable, atlas_y + inset + v * usable)

        for (a, ha), (b, hb) in zip(profile, profile[1:]):
            uv_points = ((a, 0), (b, 0), (b, hb), (a, ha))
            if not normal_order:
                uv_points = uv_points[::-1]
            g.face(label, "glass", [vertex(t, v) for t, v in uv_points],
                   [uv(t, v) for t, v in uv_points])

    def base_stud(x, y, z):
        g.tube("Anchor nut", "steel", ((x, y, z), (x, y, z + 0.010)), 0.011, 6)

    g.section = "Foundation"
    g.box("Cast floor raft", "concrete", (0, 0, 0.046), (2.80, 5.00, 0.092), bevel=0.009)

    for sign, side in ((-1, "South"), (1, "North")):
        g.section = side + " containment"
        x = sign * 1.251
        # The outer corner iron and stone toe course dress the edge of the raft.
        g.box("Toe course", "concrete", (x, 0, 0.155), (0.265, 5.0, 0.145), bevel=0.008)
        g.box("Toe shadow reveal", "iron", (sign * 1.379, 0, 0.210),
              (0.018, 4.97, 0.022), bevel=0.002)
        cheek_band("Glazed tile masonry", "tile", x, 0.226, lambda y: 0.219,
                   lambda y: elevation(y) - 0.111)
        cheek_band("Angle iron under coping", "iron", x, 0.243,
                   lambda y: elevation(y) - 0.145, lambda y: elevation(y) - 0.084)
        # Open joints reveal a narrow dark mortar bed between individual cap castings.
        joints = (-2.50, -1.94, -1.01, -0.11, 0.81, 1.70, 2.50)
        for i, (ya, yb) in enumerate(zip(joints, joints[1:])):
            coping(x, ya + (0.0035 if i else 0), yb - (0.0035 if yb < 2.50 else 0))
        for y in (-2.457, 2.457):
            h = elevation(y) - 0.109
            g.box("Corner iron outer leaf", "iron", (sign * 1.368, y, (h + 0.215) / 2),
                  (0.013, 0.081, h - 0.215), bevel=0.002)
            edge_y = (-2.493 if y < 0 else 2.493)
            g.box("Corner iron return leaf", "iron", (sign * 1.334, edge_y, (h + 0.215) / 2),
                  (0.077, 0.013, h - 0.215), bevel=0.002)
            for z in (0.267, h - 0.035):
                front_screw("Countersunk angle fixing", (sign * 1.375, y, z), 0, sign)

        # The two bevelled jambs terminate the parapet and give the rear its full height.
        g.box("Rear concrete mullion", "concrete", (sign * 1.338, -2.433, 2.809),
              (0.101, 0.121, 0.782), bevel=0.009)
        g.box("Mullion backplate", "iron", (sign * 1.338, -2.496, 2.825),
              (0.077, 0.008, 0.703), bevel=0.003)

        rail_x = sign * 1.239
        pane_x = rail_x + sign * 0.030
        # Gasketed shoes keep the sloping sheets separated from the concrete deck.
        for i, (ya, yb) in enumerate(zip(stations, stations[1:])):
            a, b = ya - 0.026, yb + 0.026
            za, zb = elevation(a), elevation(b)
            pane("Laminated glass %s %d" % (side, i + 1), (pane_x, a), (pane_x, b),
                 za + 0.090, zb + 0.090, i + (3 if sign < 0 else 0), sign < 0,
                 broken=(i == (2 if sign < 0 else 4)))
            # A dark extrusion beneath the glass, with a bright folded lip.
            g.prism("Glazing shoe", "iron", pane_x - 0.013, pane_x + 0.013,
                    ((a, za + 0.061), (b, zb + 0.061), (b, zb + 0.095), (a, za + 0.095)))
            g.tube("Glazing shoe bead", "steel",
                   ((pane_x + sign * 0.012, a, za + 0.092),
                    (pane_x + sign * 0.012, b, zb + 0.092)), 0.0035, 6)
        g.tube("Guard top handrail", "steel", [(rail_x, y, elevation(y) + rail_height)
                                                for y in stations], 0.030, 14)
        for y in stations:
            z = elevation(y)
            # Cast each anchor block to the slab incline; keep its upper seat level.
            lead, heel = y + 0.070, y - 0.070
            g.prism("Stanchion shoe", "iron", rail_x - 0.074, rail_x + 0.074,
                    ((lead, elevation(lead) - 0.004), (heel, elevation(heel) - 0.004),
                     (heel, z + 0.064), (lead, z + 0.064)))
            g.box("Square guard post", "steel", (rail_x, y, z + 0.349),
                  (0.046, 0.052, 0.617), bevel=0.003)
            g.box("Top saddle", "iron", (rail_x, y, z + rail_height - 0.026),
                  (0.066, 0.073, 0.034))
            for dy in (-0.050, 0.050):
                base_stud(rail_x - sign * 0.050, y + dy, z + 0.064)
            for dz in (0.170, 0.529):
                # Rubber packers, outer clamp and fasteners bridge the two panes.
                g.box("EPDM isolation pad", "rubber", (pane_x, y, z + dz), (0.010, 0.115, 0.043))
                outer = pane_x + sign * 0.009
                g.box("Glass clamp", "steel", (outer, y, z + dz), (0.013, 0.121, 0.039),
                      bevel=0.003)
                for dy in (-0.041, 0.041):
                    front_screw("Clamp fastener", (outer + sign * 0.0065, y + dy, z + dz),
                                0, sign, 0.007)
        for y, z in ((2.36, front_coping + rail_height), (-2.445, rear_coping + rail_height)):
            g.tube("Rail end ferrule", "skirt",
                   ((rail_x, y - 0.022, z), (rail_x, y + 0.022, z)), 0.033, 12)

        # Enamel plates face the viewer on both sides, aft of the platform fire cabinet.
        y, z = -1.025, 1.315
        g.box("Enamel plate mounting gasket", "rubber", (sign * 1.368, y, z),
              (0.012, 1.105, 0.296), bevel=0.005)
        g.box("Enamel plate folded rim", "steel", (sign * 1.377, y, z),
              (0.015, 1.098, 0.287), bevel=0.004)
        left, right = y - sign * 0.540, y + sign * 0.540
        face_x = sign * 1.385
        g.face("B1 Transfer " + side, "transfer",
               ((face_x, left, z - 0.135), (face_x, right, z - 0.135),
                (face_x, right, z + 0.135), (face_x, left, z + 0.135)), unit_uv)
        # Cast-iron inset vent at the heel of the subway enclosure.
        vy, vz = -1.865, 0.561
        g.box("Vent escutcheon", "iron", (sign * 1.367, vy, vz), (0.020, 0.413, 0.249),
              bevel=0.004)
        g.box("Vent dark throat", "dark", (sign * 1.379, vy, vz), (0.006, 0.383, 0.212))
        for j in range(6):
            g.box("Vent rain blade", "skirt", (sign * 1.385, vy, vz - 0.084 + j * 0.0335),
                  (0.013, 0.367, 0.012))
        for dy in (-0.185, 0.185):
            for dz in (-0.102, 0.102):
                front_screw("Vent screw", (sign * 1.379, vy + dy, vz + dz), 0, sign, 0.0065)

    g.section = "Upper parapet"
    g.box("Rear retaining wall", "tile", (0, -2.472, 1.235), (2.435, 0.056, 2.34))
    g.box("Rear parapet reveal", "iron", (0, -2.468, 2.417), (2.45, 0.062, 0.050))
    g.box("Rear parapet concrete cap", "concrete", (0, -2.467, 2.464), (2.456, 0.066, 0.082),
          bevel=0.007)
    back_y = -2.461
    rear_stations = (-1.237, -0.416, 0.416, 1.237)
    z = rear_coping
    for i, (xa, xb) in enumerate(zip(rear_stations, rear_stations[1:])):
        a, b = xa + 0.027, xb - 0.027
        pane("Rear laminated glass %d" % (i + 1), (a, back_y), (b, back_y),
             z + 0.090, z + 0.090, i + 3, True)
        g.box("Rear glazing shoe", "iron", ((a + b) / 2, back_y, z + 0.079),
              (b - a, 0.023, 0.036), bevel=0.003)
    g.tube("Rear tubular guard", "steel",
           ((-1.239, -2.445, z + rail_height), (1.239, -2.445, z + rail_height)), 0.030, 14)
    for x in rear_stations[1:-1]:
        g.box("Bolted post shoe", "iron", (x, -2.463, z + 0.019), (0.118, 0.066, 0.038),
              bevel=0.003)
        g.box("Rear square post", "steel", (x, -2.437, z + 0.345), (0.049, 0.044, 0.626),
              bevel=0.003)
        for dx in (-0.043, 0.043):
            base_stud(x + dx, -2.474, z + 0.038)
        for dz in (0.170, 0.529):
            g.box("Rear clamp liner", "rubber", (x, -2.464, z + dz), (0.113, 0.008, 0.044))
            g.box("Rear sash clip", "steel", (x, -2.474, z + dz), (0.122, 0.013, 0.040),
                  bevel=0.003)
            for dx in (-0.040, 0.040):
                front_screw("Rear clamp fastener", (x + dx, -2.481, z + dz), 1, -1, 0.007)

    g.section = "Entrance portal"
    py = 1.980
    for sign in (-1, 1):
        px = sign * 1.182
        g.box("Portal foot casting", "iron", (px, py, 0.578), (0.127, 0.180, 0.080),
              bevel=0.006)
        g.box("Portal hollow section", "skirt", (px, py, 1.724), (0.097, 0.097, 2.254),
              bevel=0.006)
        g.box("Portal connection plate", "steel", (px, py + 0.052, 2.731),
              (0.117, 0.012, 0.268), bevel=0.003)
        for dz in (-0.097, 0.097):
            for dx in (-0.035, 0.035):
                front_screw("Portal connection nut", (px + dx, py + 0.058, 2.731 + dz), 1, 1)
        for dy in (-0.062, 0.062):
            base_stud(px, py + dy, 0.618)
    g.box("Transom lower flange", "iron", (0, py, 2.718), (2.464, 0.142, 0.030),
          bevel=0.003)
    g.box("Transom web", "skirt", (0, py, 2.782), (2.420, 0.047, 0.103))
    g.box("Transom top flange", "steel", (0, py, 2.848), (2.464, 0.142, 0.031),
          bevel=0.004)
    for x in (-0.75, 0.75):
        g.box("Sign hanger", "iron", (x, py + 0.091, 2.704), (0.055, 0.056, 0.173),
              bevel=0.003)
        front_screw("Hanger nut", (x, py + 0.119, 2.754), 1, 1)
    g.box("Suspended lightbox body", "skirt", (0, py + 0.111, 2.488), (1.765, 0.112, 0.472),
          bevel=0.012)
    g.box("Lightbox steel bezel", "steel", (0, py + 0.166, 2.488), (1.744, 0.024, 0.451),
          bevel=0.006)
    fy = py + 0.1785
    g.face("B2 entry lightbox face", "overhead",
           ((0.86, fy, 2.273), (-0.86, fy, 2.273), (-0.86, fy, 2.703), (0.86, fy, 2.703)),
           unit_uv)


def chain_link(g, label, center, along, across, straight_half, end_radius, wire):
    points = []
    for direction, base_angle in ((1, -math.pi / 2), (-1, math.pi / 2)):
        for i in range(7):
            a = base_angle + math.pi * i / 6
            points.append(center + (direction * straight_half + end_radius * math.cos(a)) * along
                          + end_radius * math.sin(a) * across)
    g.tube(label, 'iron', points, wire, sides=8, closed=True)


def build_barrier(g):
    """Anchored steel stanchions, alternating oval links, and a two-point hung enamel tag."""
    g.section = 'Entry lockout'
    y = 2.30
    post_x, span = .81, .775
    eye_z, droop = .96, .212
    for sign in (-1, 1):
        x = sign * post_x
        g.box('Cast anchor shoe', 'iron', (x, y, .147), (.16, .172, .042), .008)
        g.tube('Steel upright', 'steel', [(x, y, .157), (x, y, 1.011)], .035, 20)
        for z, radius, height in ((.17, .055, .048), (.222, .041, .021),
                                  (.919, .043, .022), (1.005, .041, .024)):
            g.tube('Machined ferrule', 'steel', [(x, y, z), (x, y, z + height)], radius, 20)
        for dx, dy in product((-.052, .052), (-.057, .057)):
            g.tube('Shoe anchor head', 'steel', [(x+dx, y+dy, .167), (x+dx, y+dy, .181)], .0125, 6)
        g.tube('Lockout eye pin', 'steel', [(x, y, eye_z), (sign*(span+.008), y, eye_z)], .012, 12)
        chain_link(g, 'Welded post eye', np.array([sign*span, y, eye_z]),
                   np.array([1., 0., 0.]), np.array([0., 0., 1.]), .005, .015, .005)

    # Space links by arc length, so neighboring eyes still interlock on the steeper ends.
    sample_x = np.linspace(-span + .028, span - .028, 501)
    sample_z = eye_z - droop * (1 - (sample_x / span) ** 2)
    lengths = np.r_[0, np.cumsum(np.hypot(np.diff(sample_x), np.diff(sample_z)))]
    link_x = np.interp(np.linspace(0, lengths[-1], 31), lengths, sample_x)
    for i, x in enumerate(link_x):
        z = eye_z - droop * (1 - (x / span) ** 2)
        along = unit(np.array([1., 0., 2*droop*x/span**2]))
        forward = np.array([0., 1., 0.])
        up = np.cross(along, forward)
        roll = math.radians((73 if i % 2 == 0 else -17) + 3*math.sin(2.6*i))
        across = math.cos(roll)*up + math.sin(roll)*forward
        chain_link(g, 'Interlocking oval link', np.array([x, y, z]), along, across, .018, .014, .0045)

    # The folded steel backing is visible when approached from the high landing.
    plaque_top = .669
    face_y = y + .022
    g.box('Folded lockout sign casing', 'iron', (0, face_y - .013, plaque_top - .102),
          (.615, .025, .212), .006)
    g.face('Out of service / front', 'warning',
           [(.30, face_y, plaque_top-.20), (-.30, face_y, plaque_top-.20),
            (-.30, face_y, plaque_top), (.30, face_y, plaque_top)],
           [(0, 0), (1, 0), (1, 1), (0, 1)])
    for sign in (-1, 1):
        attach = link_x[11 if sign < 0 else 19]
        chain_z = eye_z - droop * (1 - (attach / span) ** 2)
        g.tube('Suspension staple', 'steel',
               [(attach, y+.01, plaque_top-.012), (attach, y+.01, chain_z+.008),
                (attach, y-.007, chain_z+.016), (attach, y-.014, chain_z-.003)],
               .004, 8)
        for z in (plaque_top-.016, plaque_top-.184):
            x = sign*.286
            g.tube('Plaque rivet', 'steel', [(x, face_y, z), (x, face_y+.0025, z)], .005, 10)


def geometry():
    g = Geometry()
    build_mechanism(g)
    build_enclosure(g)
    build_barrier(g)
    return g


def check_bounds(points, triangles):
    points = np.asarray(points)
    lo, hi = points.min(axis=0), points.max(axis=0)
    godot_lo = (lo[0], lo[2], -hi[1])
    godot_hi = (hi[0], hi[2], -lo[1])
    for system, low, high in [('Blender', lo, hi), ('Godot', godot_lo, godot_hi)]:
        low_str = ', '.join(f'{v:.5f}' for v in low)
        high_str = ', '.join(f'{v:.5f}' for v in high)
        print(f'{system} local XYZ bounds: ({low_str}) to ({high_str}) m')
    print(f'{triangles:,} triangles')
    assert abs(lo[2]) <= .005, f'Incorrect floor pivot: {lo}'
    assert np.allclose(hi-lo, (2.80, 5.00, 3.20), atol=.03, rtol=0), f'Incorrect envelope: {hi-lo}'
    assert np.allclose(lo, (-1.40, -2.50, 0), atol=.03, rtol=0), f'Incorrect origin: {lo}'
    assert 15000 <= triangles <= 42000, f'Triangle budget exceeded: {triangles}'


def build_materials(bpy):
    families = {
        'tile': 'Oxidized teal glazed tile', 'concrete': 'Chipped precast coping',
        'steel': 'Brushed stainless steel', 'skirt': 'Gunmetal skirt panels',
        'tread': 'Machined step aluminium', 'rubber': 'Black handrail rubber',
        'iron': 'Weathered ironwork', 'glass': 'Fractured safety glass',
        'overhead': 'Entrance lightbox', 'transfer': 'Transfer enamel', 'warning': 'Lockout enamel',
    }
    solid_colors = {
        # Linear RGB, metallic and roughness. Small fittings supplement the textured surfaces.
        'dark': ((.014, .018, .019), .36, .65),
        'amber': ((.42, .24, .063), .72, .38),
        'fault': ((.36, .009, .007), .12, .28),
    }
    materials = {}
    sockets = {'albedo': 'Base Color', 'roughness': 'Roughness', 'metallic': 'Metallic',
               'alpha': 'Alpha', 'emission': 'Emission Color'}
    for key in (*families, *solid_colors):
        mat = bpy.data.materials.new('C07 | ' + families.get(key, key))
        mat.use_backface_culling = key != 'glass'
        tree = mat.node_tree
        tree.nodes.clear()
        shader = tree.nodes.new('ShaderNodeBsdfPrincipled')
        output = tree.nodes.new('ShaderNodeOutputMaterial')
        output.location = (330, 260)
        shader.location = (0, 260)
        tree.links.new(shader.outputs['BSDF'], output.inputs['Surface'])
        materials[key] = mat
        if key in solid_colors:
            rgb, metallic, roughness = solid_colors[key]
            shader.inputs['Base Color'].default_value = (*rgb, 1)
            shader.inputs['Metallic'].default_value = metallic
            shader.inputs['Roughness'].default_value = roughness
            if key == 'fault':
                shader.inputs['Emission Color'].default_value = (.65, .009, .005, 1)
                shader.inputs['Emission Strength'].default_value = .48
            continue

        roles = ['albedo', 'roughness', 'metallic', 'normal']
        if key == 'glass':
            if hasattr(mat, 'surface_render_method'):
                mat.surface_render_method = 'BLENDED'
            shader.inputs['IOR'].default_value = 1.5
            roles.append('alpha')
        if key == 'overhead':
            roles.append('emission')
            shader.inputs['Emission Strength'].default_value = .42
        if key in ('tile', 'transfer', 'warning'):
            shader.inputs['Coat Weight'].default_value = .20
        for row, role in enumerate(roles):
            path = TEXTURES / f'{key}_{role}.png'
            img = bpy.data.images.load(str(path), check_existing=True)
            img.colorspace_settings.name = 'sRGB' if role in ('albedo', 'emission') else 'Non-Color'
            img.pack()
            node = tree.nodes.new('ShaderNodeTexImage')
            node.image = img
            node.label = role
            node.location = (-720, 360 - row*255)
            node.extension = 'REPEAT' if key in REPEAT else 'EXTEND'
            if role == 'normal':
                normal = tree.nodes.new('ShaderNodeNormalMap')
                normal.space = 'TANGENT'
                normal.uv_map = 'UVMap'
                normal.location = (-295, node.location.y)
                tree.links.new(node.outputs['Color'], normal.inputs['Color'])
                tree.links.new(normal.outputs['Normal'], shader.inputs['Normal'])
            else:
                tree.links.new(node.outputs['Color'], shader.inputs[sockets[role]])
    return materials


def export():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    g = geometry()
    materials = build_materials(bpy)
    root = bpy.data.objects.new(ASSET, None)
    bpy.context.collection.objects.link(root)
    assembly_nodes = {}
    triangles = 0
    points = []
    for (section, finish), batch in g.batches.items():
        if section not in assembly_nodes:
            assembly = bpy.data.objects.new(section, None)
            assembly.parent = root
            bpy.context.collection.objects.link(assembly)
            assembly_nodes[section] = assembly
        name = f'{section} - {finish}'
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(batch.vertices, [], batch.triangles)
        if mesh.validate(verbose=True):
            raise ValueError(f'{name}: Blender had to repair the generated geometry')
        uv = mesh.uv_layers.new(name='UVMap')
        uv.uv.foreach_set('vector', np.asarray(batch.uvs, dtype=np.float32).ravel())
        mesh.polygons.foreach_set('use_smooth', np.asarray(batch.smooth, dtype=np.bool_))
        mesh.materials.append(materials[finish])
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        obj.parent = assembly_nodes[section]
        bpy.context.collection.objects.link(obj)
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        points.extend(tuple(v.co) for v in mesh.vertices)
    check_bounds(points, triangles)
    out_path = OUT_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(filepath=str(out_path), export_format='GLB', export_apply=True,
                                       export_yup=True, export_materials='EXPORT', export_image_format='AUTO')
    if 'FINISHED' not in result or not out_path.is_file():
        raise RuntimeError(f'GLB export failed: {result}')
    print(f'Exported {out_path} ({out_path.stat().st_size:,} bytes)')


if __name__ == '__main__':
    export()
