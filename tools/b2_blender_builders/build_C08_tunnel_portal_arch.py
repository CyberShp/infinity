"""C08 shield tunnel portal. Units are metres, the platform faces Blender -Y.

Run gen_textures_C08_tunnel_portal_arch.py with system Python first. Build with
Blender 5.2.1 in background mode. For a disk-free mesh and clearance check, run
this file with system Python and --check. Both entry points use the same mesh.
"""
import math
from pathlib import Path
import sys

import numpy as np


ASSET = "C08_tunnel_portal_arch"
HERE = Path(__file__).resolve().parent
TEXTURES = HERE / "textures" / ASSET
OUTPUT = HERE.parents[1] / "godot" / "assets" / "b2_props" / "active" / f"{ASSET}.glb"

# Material key, finish name and scale of one texture repeat in metres.
FINISH = {
    "concrete": ("Precast shield concrete", 1.1),
    "tile": ("Bottle-teal glazed faience", .28),
    "iron": ("Oxidised cast iron", .36),
    "zinc": ("Galvanized steel", .24),
    "cable": ("Braided cable jacket", .14),
    "sign": ("Fired speed-limit enamel", .392),
    "lens": ("Warm opal glass", .12),
    "mortar": ("Recessed bedding mortar", .30),
    "gasket": ("Joint gasket", .12),
}


class Assembly:
    """Indexed triangles with face-corner UVs, retaining seams and shading splits."""

    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.lookup = {}
        self.triangles = []
        self.uvs = []
        self.materials = []
        self.smooth = []

    def index(self, point):
        # Snap below one micron to weld the endpoints of neighbouring patches.
        key = tuple(round(float(c), 7) for c in point)
        if key not in self.lookup:
            self.lookup[key] = len(self.vertices)
            self.vertices.append(key)
        return self.lookup[key]


assemblies = {}
active = None


def group(name):
    global active
    if name not in assemblies:
        assemblies[name] = Assembly(name)
    active = assemblies[name]


def face(material, points, uvs=None, smooth=False):
    """Triangulate a convex patch; remove microscopic bevels before checking UVs."""
    pts = np.round(np.asarray(points, dtype=np.float64), 7)
    a, b = pts[1:-1] - pts[0], pts[2:] - pts[0]
    normals = np.cross(a, b)
    valid = np.linalg.norm(normals, axis=1) * .5 > 1e-11
    if not np.isfinite(pts).all():
        raise ValueError(f"Non-finite position in {active.name}/{material}")
    if not valid.any():
        return
    if uvs is None:
        normal = normals.sum(axis=0)
        axis = int(np.argmax(np.abs(normal)))
        u, v = ((1, 2), (0, 2), (0, 1))[axis]
        sign = (1 if normal[axis] >= 0 else -1) * (-1 if axis == 1 else 1)
        uv = pts[:, (u, v)] * (sign, 1) / FINISH[material][1]
    else:
        uv = np.asarray(uvs, dtype=np.float64)
        if uv.shape != (len(pts), 2):
            raise ValueError(f"Missing UV corner in {active.name}/{material}")
    # Check the float32 UVs that Blender and glTF actually store.
    uv = uv.astype(np.float32).astype(np.float64)
    if not np.isfinite(uv).all():
        raise ValueError(f"Non-finite UV in {active.name}/{material}")
    edge_a, edge_b = uv[1:-1] - uv[0], uv[2:] - uv[0]
    uv_cross = edge_a[:, 0]*edge_b[:, 1] - edge_a[:, 1]*edge_b[:, 0]
    if np.any(np.abs(uv_cross[valid]) < 1e-13):
        raise ValueError(f"Collapsed UV in {active.name}/{material}: {pts.tolist()}")
    indices = [active.index(p) for p in pts]
    for i in np.flatnonzero(valid) + 1:
        active.triangles.append((indices[0], indices[i], indices[i+1]))
        active.uvs.extend((uv[0], uv[i], uv[i+1]))
        active.materials.append(material)
        active.smooth.append(smooth)


def box(material, center, size, bevel=0.0):
    """Six flat panels, twelve chamfers and eight three-way corner mitres."""
    center = np.asarray(center)
    half = np.asarray(size) * .5
    cut = min(bevel, min(half) * .95)

    def corner(signs, axis):
        extent = half - cut
        extent[axis] = half[axis]
        return center + signs * extent

    def outward(patch):
        if np.dot(np.cross(patch[1]-patch[0], patch[2]-patch[0]), patch[0]-center) < 0:
            patch.reverse()
        face(material, patch)

    for axis in range(3):
        u, v = (axis+1) % 3, (axis+2) % 3
        for side in (-1, 1):
            panel = []
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                signs = [side]*3
                signs[u], signs[v] = i, j
                panel.append(corner(signs, axis))
            outward(panel)
        if cut:
            for i in (-1, 1):
                for j in (-1, 1):
                    strip = []
                    for end, surface in ((-1, u), (1, u), (1, v), (-1, v)):
                        signs = [end]*3
                        signs[u], signs[v] = i, j
                        strip.append(corner(signs, surface))
                    outward(strip)
    if cut:
        for i in (-1, 1):
            for j in (-1, 1):
                for k in (-1, 1):
                    outward([corner((i, j, k), axis) for axis in range(3)])


def unit(vector):
    length = np.linalg.norm(vector)
    if length < 1e-12:
        raise ValueError("Zero length sweep axis")
    return vector / length


def tube(material, points, radius, sides=12, smooth=True):
    """Unwrap a swept pipe with a transported frame and circular end caps."""
    path = np.asarray(points, dtype=float)
    step = np.diff(path, axis=0)
    lengths = np.linalg.norm(step, axis=1)
    directions = [unit(delta) for delta in step]
    distances = np.r_[0., np.cumsum(lengths)] / FINISH[material][1]
    angles = np.arange(sides)[:, None] * math.tau / sides
    rings = []
    spoke = np.eye(3)[np.argmin(np.abs(directions[0]))]
    for i, point in enumerate(path):
        if i == 0:
            tangent = directions[0]
        elif i == len(path)-1:
            tangent = directions[-1]
        else:
            tangent = unit(directions[i-1] + directions[i])
        spoke = unit(spoke - tangent * np.dot(spoke, tangent))
        across = np.cross(tangent, spoke)
        rings.append(point + radius*(np.cos(angles)*spoke + np.sin(angles)*across))
    face(material, rings[0][::-1])
    face(material, rings[-1])
    circumference = 1.0 if material == "cable" else math.tau * radius / FINISH[material][1]
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for j in range(sides):
            k = (j+1) % sides
            u0, u1 = j/sides*circumference, (j+1)/sides*circumference
            v0, v1 = distances[i:i+2]
            face(material, (a[j], a[k], b[k], b[j]), ((u0,v0), (u1,v0), (u1,v1), (u0,v1)), smooth)


def rod(material, start, end, radius, sides=12, smooth=True):
    tube(material, (start, end), radius, sides, smooth)


# A single developed coordinate runs up the right leg, around the vault and
# down the left leg. It keeps the springlines tangent without a mesh mirror.
SPRING = 2.50
VAULT_LENGTH = 2.08 * math.pi
LEFT_SPRING = SPRING + VAULT_LENGTH
PROFILE_END = LEFT_SPRING + SPRING
WALL = .245


def lining_point(s, y, inset):
    # inset is the distance outwards from the finished intrados.
    if s < SPRING:
        return (2.055 + inset, y, s)
    if s > LEFT_SPRING:
        return (-2.055 - inset, y, PROFILE_END - s)
    angle = (s - SPRING) * math.pi / VAULT_LENGTH
    return ((2.055 + inset) * math.cos(angle), y,
            SPRING + (2.110 + inset * (.240 / WALL)) * math.sin(angle))


def shell_point(s, y, r):
    # A cast rebate beds the .065 m ceramic trim. The feathered end of the
    # rebate returns to the standard bore behind the tiles.
    rebate = .065 * max(0., min(1., (-.906 - y) / .044))
    return lining_point(s, y, r + rebate * (1. - r / WALL))


def portal_face_y(s):
    # Set back the two left mounting blocks and their trim. The bracket feet
    # seat here and the sign rim stays behind the overall front datum.
    if LEFT_SPRING - VAULT_LENGTH / 9 < s < LEFT_SPRING + .80:
        return -1.075
    return -1.20


def ring_joints(course):
    # Offset alternate rings so through-joints cannot run along the barrel.
    base = [.14, .91, 1.70, SPRING]
    if course % 2:
        base = [.14, .60, 1.37, 2.09, SPRING]
    count = 9
    crown = [SPRING + VAULT_LENGTH * (j + .5 * (course % 2)) / count
             for j in range(1 - course % 2, count)]
    return base + crown + [PROFILE_END - s for s in reversed(base)]


def anchor_pocket(patch, face_uv=None, front=False):
    """Cast a flared handhole into a surface and seat its fastener below the lip."""
    p = np.asarray(patch)
    outward = unit(np.cross(p[1] - p[0], p[3] - p[0]))

    def at(u, v, depth):
        return (1-v) * ((1-u)*p[0] + u*p[1]) + v*((1-u)*p[3] + u*p[2]) - depth*outward

    # Keep physical dimensions on the shallow front voussoirs as well as
    # the full-width barrel casting. The broad lip narrows towards its heel.
    v_mid = .5 if front else .47
    half_v = min(.36, (.047 if front else .065) / np.linalg.norm(p[3] - p[0]))

    def profile(shrink):
        return [(.5 + dx*shrink, v_mid + v*half_v*shrink)
                for dx, v in [(-.275, -1), (.275, -1), (.38, 1), (-.38, 1)]]

    opening = profile(1.0)
    bevel = [at(u,v,.005) for u,v in profile(.92)]
    floor = [at(u,v,.034) for u,v in profile(.70)]
    lip = [at(u,v,0) for u,v in opening]
    if face_uv is not None:
        uv = np.asarray(face_uv)
        hole_uv = [(1-v) * ((1-u)*uv[0] + u*uv[1]) + v*((1-u)*uv[3] + u*uv[2])
                   for u,v in opening]
    for i in range(4):
        j = (i+1) % 4
        mapped = [face_uv[i], face_uv[j], hole_uv[j], hole_uv[i]] if face_uv is not None else None
        face("concrete", [p[i], p[j], lip[j], lip[i]], mapped)
        face("concrete", [lip[i], lip[j], bevel[j], bevel[i]])
        face("mortar", [bevel[i], bevel[j], floor[j], floor[i]])
    face("mortar", floor)
    # An embedded washer and a raised hex nut. The back of the washer is
    # cast into the floor, so only its seating face catches a highlight.
    tangent = unit(p[1] - p[0])
    across = np.cross(outward, tangent)

    def bolt_ring(depth, radius, sides):
        return [at(.5, v_mid, depth) + radius*(math.cos(t)*tangent + math.sin(t)*across)
                for t in (i*math.tau/sides for i in range(sides))]

    face("iron", bolt_ring(.032, .021, 12))
    bottom = bolt_ring(.0321, .0135, 6)
    top = bolt_ring(.015, .0135, 6)
    for i in range(6):
        j = (i+1) % 6
        face("zinc", (bottom[i], bottom[j], top[j], top[i]))
    face("zinc", top)


def octagon_section(front, back, inside, outside, bevel):
    return [(front+bevel, inside), (back-bevel, inside),
            (back, inside+bevel), (back, outside-bevel),
            (back-bevel, outside), (front+bevel, outside),
            (front, outside-bevel), (front, inside+bevel)]


def close_section(material, border, start):
    # All arrises are visible from this centre in the radial / axial cap plane.
    center = tuple(sum(p[axis] for p in border)/len(border) for axis in range(3))
    for i, a in enumerate(border):
        b = border[(i+1) % len(border)]
        face(material, (center, a, b) if start else (center, b, a))


def casting(s0, s1, front, back, course):
    mid = (s0+s1)*.5
    pocket_half = min(.105, (s1-s0)*.22)
    left, right = mid-pocket_half, mid+pocket_half
    edge = .008
    # Place whole pocket mouths on one facet. Subdivide the rest of the
    # curved shell independently to follow the inner clearance ellipse.
    stations = [s0, s0+edge]
    for a, b in [(s0+edge, left), (left, right), (right, s1-edge)]:
        n = max(1, math.ceil((b-a)/.18)) if SPRING < mid < LEFT_SPRING and a != left else 1
        stations.extend(a+(b-a)*i/n for i in range(1,n+1))
    stations.append(s1)
    borders = []
    for s in stations:
        cut = edge if s in (s0, s1) else 0.
        section = octagon_section(front+cut, back-cut, cut, WALL-cut, .006)
        if course == 0:
            # Explicit rebate breakpoints prevent a sloped chord across the
            # back of the trim instead of the cast bedding it sits against.
            section[1:1] = [(-.950, cut), (-.906, cut)]
        borders.append([shell_point(s,y,r) for y,r in section])

    close_section("concrete", borders[0], True)
    close_section("concrete", borders[-1], False)
    for i, (a,b) in enumerate(zip(borders, borders[1:])):
        sa, sb = stations[i:i+2]
        bore_spans = 3 if course == 0 else 1
        extrados = bore_spans + 3
        front_end = bore_spans + 5
        for j in range(len(a)):
            k = (j+1) % len(a)
            patch = (a[j], b[j], b[k], a[k])
            uv = None
            if j < bore_spans or j == extrados:
                # Continuous gravity-oriented mapping on both haunches;
                # runoff travels down or away from the crown on both sides.
                sign = 1 if mid < SPRING + VAULT_LENGTH*.5 else -1
                uv = [(v[1]/1.1, s*sign/1.1) for s,v in zip((sa,sb,sb,sa), patch)]
            in_bolt_bay = abs(sa - left) < 1e-8
            front_pocket = course == 0 and j == front_end
            if in_bolt_bay and (j in (bore_spans-1, extrados) or front_pocket):
                anchor_pocket(patch, uv, front=front_pocket)
            else:
                face("concrete", patch, uv)


def gasket_strip(sa, sb, front, back):
    # Dark EPDM sits just below the exposed concrete arrises; both the bore
    # and the extrados have a physical recess at each transverse joint.
    section = [(front,.016), (back,.016), (back,WALL-.016), (front,WALL-.016)]
    steps = max(1, math.ceil((sb-sa)/.16)) if sa < LEFT_SPRING and sb > SPRING else 1
    rings = [[shell_point(sa+(sb-sa)*i/steps,y,r) for y,r in section] for i in range(steps+1)]
    for a,b in zip(rings,rings[1:]):
        for j in range(4):
            k=(j+1)%4
            face("gasket", (a[j], b[j], b[k], a[k]))


def glazed_tile(sa, sb, front):
    # Individual bullnose ceramics turn continuously from a narrow facing
    # on the front reveal into the polished quarter-metre throat.
    back = -.950
    # Form the same bullnose on the recessed left equipment blocks.
    section = [(front+.043,.001), (back-.006,.001), (back,.007),
               (back,.064), (front+.004,.064), (front,.060),
               (front,.033), (front+.008,.024), (front+.034,.005)]
    edges = [sa+.0022, sb-.0022]
    rings = [[lining_point(s,y,r) for y,r in section] for s in edges]
    # The flared glazing facets change in slope towards the front. Its cap
    # polygon is convex and triangulates independently of the ceramic UVs.
    close_section("tile", rings[0], True)
    close_section("tile", rings[-1], False)
    for j in range(len(section)):
        k=(j+1)%len(section)
        face("tile", (rings[0][j], rings[1][j], rings[1][k], rings[0][k]))


def tile_band():
    group("C08_Glazed_bullnose_and_bedding")
    seams = ring_joints(0)
    for start, end in zip(seams, seams[1:]):
        front = portal_face_y((start+end)*.5)
        count = max(1, round((end-start)/.148))
        for i in range(count):
            a = start+(end-start)*i/count
            b = start+(end-start)*(i+1)/count
            glazed_tile(a,b,front)
            # The recessed mortar is visible down the joints. Stop the bed
            # short of the facing so each glazed nose keeps its silhouette.
            s = a+.0022
            if i:
                seal_a = a-.0022
            else:
                # Also fill the joint across a casting boundary. Clip to
                # the deeper adjacent face at the mounting recess.
                seal_a = max(.14, a-.0022)
            bed_front = max(front, portal_face_y(s-.0045)) + .009
            strip = [(bed_front, .037), (bed_front+.034,.008),
                     (-.954,.008), (-.954,.061), (bed_front,.061)]
            rows = [[lining_point(t,y,r) for y,r in strip] for t in (seal_a,s)]
            for j in range(len(strip)):
                k=(j+1)%len(strip)
                face("mortar", (rows[0][j], rows[1][j], rows[1][k], rows[0][k]))


def invert_apron():
    # C03's 3.60 m track module fits in the central rebate. Its running
    # surface is 200 mm above this invert, leaving the side drains exposed.
    group("C08_Trackbed_invert_and_side_plinths")
    box("concrete", (0,0,.002), (3.602,2.40,.004), .0008)
    for side in (-1,1):
        # Four replaceable base units per side, with a 138 mm drainage
        # trench between inner curb and shield foot.
        for i in range(4):
            y = -.9+i*.6
            box("concrete", (side*2.163,y,.070), (.274,.599,.140), .005)
            box("concrete", (side*1.845,y,.070), (.090,.599,.140), .004)
        box("iron", (side*1.958,0,.068), (.148,2.393,.030), .004)
        for x in (1.899,2.017):
            box("iron", (side*x,0,.12), (.019,2.393,.023), .002)
        # Open slots are cast between these bars; the trench bed lies 49 mm
        # below the grille and remains visible at a raking angle.
        for panel in range(6):
            y0 = -1.20+panel*.40
            for bar in range(8):
                y = y0+.025+bar*.050
                # Slight draft on the cast opening makes the bar edge catch light.
                x = side*1.958
                profile = ((y-.0085,.131), (y+.0085,.131),
                           (y+.006,.111), (y-.006,.111))
                left = [(x-.0525, v, z) for v,z in profile]
                right = [(x+.0525, v, z) for v,z in profile]
                # The ends are fully embedded in the side rails.
                for i in range(4):
                    j = (i+1) % 4
                    face("iron", [left[i], right[i], right[j], left[j]])
            for offset in (.008,.392):
                box("zinc", (side*1.958,y0+offset,.122), (.135,.010,.017))


def build_masonry():
    for course in range(4):
        front = -1.20 + course*.60
        back = front + .60
        seams = ring_joints(course)
        group(f"C08_Shield_course_{course+1:02d}")
        for start,end in zip(seams,seams[1:]):
            mid=(start+end)*.5
            y0 = portal_face_y(mid) if course==0 else front+.004
            y1 = back if course==3 else back-.004
            casting(start+.004, end-.004, y0, y1, course)
        group(f"C08_Compression_seals_{course+1:02d}")
        for s in seams[1:-1]:
            # Radial seals meet the 10 mm circumferential seals. A setback
            # at the two exposed ends leaves a visible groove in the masonry.
            y0 = (max(portal_face_y(s-.005), portal_face_y(s+.005)) + .012
                  if course == 0 else front + .005)
            y1 = back - (.004 if course == 3 else .005)
            gasket_strip(s-.006, s+.006, y0, y1)
        if course < 3:
            for a,b in zip(seams,seams[1:]):
                gasket_strip(a,b,back-.005,back+.005)
    tile_band()
    invert_apron()


def fixture_rings(material, cx, cz, profile, sides=40, smooth=True):
    """Turn an elliptical profile about Y. Trace the visible side from front to back."""
    rings = []
    for y, rx, rz in profile:
        rings.append([(cx + rx * math.cos(math.tau * i / sides), y,
                       cz + rz * math.sin(math.tau * i / sides)) for i in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            patch = [a[i], b[i], b[j], a[j]]
            uv = [((x-cx)/.12,(z-cz)/.12) for x,_,z in patch] if material == "lens" else None
            face(material, patch, uv, smooth)
    return rings


def speed_sign():
    cx, cz = -2.08, 2.65
    group("C08_15_kmh_enamel_and_bolted_carrier")
    # A cast wall shoe, two spacers and a turned-over steel pan support the fired panel.
    box("iron", (cx - .033, -1.081, cz), (.124, .045, .296), .008)
    for dz in (-.112, .112):
        rod("zinc", (cx-.061, -1.103, cz+dz), (cx-.061, -1.113, cz+dz), .019, 12)
        rod("iron", (cx-.061, -1.112, cz+dz), (cx-.061, -1.122, cz+dz), .013, 6, False)
        rod("zinc", (cx-.012, -1.095, cz+dz*.68), (cx-.012, -1.163, cz+dz*.68), .013, 12)
    plate = fixture_rings("iron", cx, cz, [(-1.194,.192,.192), (-1.198,.194,.194),
                                           (-1.196,.196,.196), (-1.180,.196,.196),
                                           (-1.176,.193,.193), (-1.159,.153,.153)], 64)
    face("iron", plate[-1][::-1])
    # Use a single disk UV chart read from the platform: X goes right, Z goes up.
    rim = plate[0]
    for i, a in enumerate(rim):
        b = rim[(i+1) % len(rim)]
        face("sign", [(cx,-1.194,cz), a, b],
             [(.5,.5), (.5+(a[0]-cx)/.384,.5+(a[2]-cz)/.384),
              (.5+(b[0]-cx)/.384,.5+(b[2]-cz)/.384)])
    for dx in (-.166, .166):
        rod("iron", (cx+dx,-1.193,cz), (cx+dx,-1.1975,cz), .004, 10)


def bulkhead_lamp():
    cx, cz = -2.08, 2.05
    group("C08_Ex_bulkhead_housing_and_armour")
    box("iron", (cx,-1.081,cz), (.177,.035,.293), .012)
    for dx in (-.068, .068):
        for dz in (-.120, .120):
            rod("zinc", (cx+dx,-1.095,cz+dz), (cx+dx,-1.105,cz+dz), .007, 6, False)
    lip = fixture_rings("iron", cx, cz, [
        (-1.144,.062,.107), (-1.149,.070,.116), (-1.148,.077,.123),
        (-1.141,.081,.127), (-1.132,.081,.127), (-1.129,.076,.122),
        (-1.102,.072,.117), (-1.097,.080,.125)], 32)
    face("iron", lip[-1][::-1])
    fixture_rings("gasket", cx, cz, [(-1.146,.061,.105), (-1.148,.068,.112),
                                     (-1.144,.071,.115)], 32)
    # Opal lens and protecting wires are independent, so emission is visible between the bars.
    group("C08_Opal_lens")
    glass = []
    for i in range(1, 9):
        phi = math.pi * i / 16
        glass.append((-1.145 - .038*math.cos(phi), .066*math.sin(phi), .111*math.sin(phi)))
    rings = fixture_rings("lens", cx, cz, glass, 32)
    for i, a in enumerate(rings[0]):
        patch = [(cx,-1.183,cz), a, rings[0][(i+1)%32]]
        face("lens", patch, [((x-cx)/.12,(z-cz)/.12) for x,_,z in patch], True)
    group("C08_Ex_bulkhead_housing_and_armour")
    cage_y = -1.141
    for angle in (34, 68, 112, 146):
        az = math.radians(angle)
        arc = []
        for i in range(12):
            el = math.radians(-86 + 172*i/11)
            arc.append((cx+.078*math.cos(az)*math.cos(el),
                        cage_y-.052*math.sin(az)*math.cos(el), cz+.127*math.sin(el)))
        tube("iron", arc, .0032, 6)
    for dz in (-.052, .052):
        t = math.sqrt(1-(dz/.127)**2)
        hoop = [(cx + .079*t*math.cos(math.pi*i/14), cage_y - .054*t*math.sin(math.pi*i/14),
                 cz+dz) for i in range(15)]
        tube("zinc", hoop, .0036, 8)
    # Compression-gland flats and lock rings on the protected feed.
    for z, height, radius, sides in ((cz+.128,.029,.024,16), (cz+.152,.018,.022,6),
                                     (cz+.168,.012,.018,12), (cz-.147,.021,.017,6)):
        rod("iron", (cx,-1.112,z), (cx,-1.112,z+height), radius, sides, sides != 6)
    rod("iron", (cx,-1.112,cz+.173), (cx,-1.112,2.52), .008, 12)


def tray_lip(z):
    """Punch a through slot in each section of the inner ladder-tray flange."""
    lo, hi = -1.174, 1.174
    count = 12
    half = (hi-lo)/(2*count)
    # Local coordinates are longitudinal Y, vertical Z. Rings run CCW when seen from +X.
    perimeter = ((1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1))
    slot = ((1,0),(.85,1),(0,1),(-.85,1),(-1,0),(-.85,-1),(0,-1),(.85,-1))
    near, far = 1.855, 1.863
    for n in range(count):
        y = lo + half*(2*n+1)
        outer = [(y+a*half, z+b*.020) for a,b in perimeter]
        inner = [(y+a*.065, z+b*.008) for a,b in slot]
        for i in range(8):
            j = (i+1)%8
            a,b,c,d = outer[i],outer[j],inner[j],inner[i]
            face("zinc", [(near,*d),(near,*c),(near,*b),(near,*a)])
            face("zinc", [(far,*a),(far,*b),(far,*c),(far,*d)])
            face("iron", [(near,*d),(far,*d),(far,*c),(near,*c)])
            if a[0] != b[0] or abs(a[0]-lo) < 1e-7 or abs(a[0]-hi) < 1e-7:
                face("zinc", [(near,*a),(near,*b),(far,*b),(far,*a)])


def tray_bracket(y, z):
    """Galvanized bent flat bar with a rolled 90 degree root, bolted to a spine."""
    r = .038
    cx, cz = 1.995, z+r
    path = [(cx+r,z+.139,1,0)]
    for i in range(7):
        angle = -math.pi * i / 12
        dx, dz = math.cos(angle), math.sin(angle)
        path.append((cx+r*dx,cz+r*dz,dx,dz))
    path.append((1.854,z,0,-1))
    ys = (y-.025, y+.025)
    rings = [[(x+.004*a*nx, ys[b], h+.004*a*nz) for a,b in ((1,0),(1,1),(-1,1),(-1,0))]
             for x,h,nx,nz in path]
    face("zinc", rings[0])
    face("zinc", rings[-1][::-1])
    for a,b in zip(rings,rings[1:]):
        for i in range(4):
            j = (i+1)%4
            face("zinc", [a[i],b[i],b[j],a[j]])


def cable_racks():
    group("C08_Punched_ladder_trays_and_rolled_brackets")
    mounts = (-.90, -.30, .30, .90)
    tiers = (1.729, 1.956, 2.176)
    for y in mounts:
        box("iron", (2.043,y,1.749), (.037,.078,1.190), .006)
        for z in (1.19,1.62,2.30):
            rod("zinc", (2.026,y,z), (2.020,y,z), .022, 12)
            rod("iron", (2.020,y,z), (2.008,y,z), .014, 6, False)
        for z in tiers:
            tray_bracket(y,z)
    for z in tiers:
        tray_lip(z+.020)
        box("zinc",(2.000,0,z+.010),(.008,2.348,.032),.002)

    group("C08_Six_braided_feeders")
    endpoints = (-1.2,*mounts,1.2)
    for tier,z in enumerate(tiers):
        for lane,x in enumerate((1.903,1.966)):
            radius = (.020,.022,.021)[tier] - .001*lane
            # Flatten the ends to keep each modular seam exactly in the Y cut plane.
            path = [(x,-1.2,z+radius+.004), (x,-1.177,z+radius+.004)]
            for a,b in zip(endpoints,endpoints[1:]):
                for i in range(1,5):
                    if b==1.2 and i==4:
                        continue
                    t = i/4
                    sag = math.sin(math.pi*t)**2 * (b-a) * (.019+.001*(tier+lane))
                    path.append((x+.22*sag*(-1 if lane else 1),a+(b-a)*t,z+radius+.004-sag))
            path.extend([(x,1.177,z+radius+.004), (x,1.2,z+radius+.004)])
            tube("cable",path,radius,10)
            # Each compression collar sits over a support where the cable is straight and high.
            for y in mounts[::2]:
                rod("iron",(x,y-.010,z+radius+.004),(x,y+.010,z+radius+.004),radius+.0025,12)


def conduit_run(cx, cz, radius, phase):
    """Swept service pipe with a stepped socket joint, dark bore and open mouth at each cut."""
    ys = [-1.2,-1.17] + [-1+i*.125 for i in range(17)] + [1.17,1.2]
    def centre(y):
        t = max(0.,min(1.,(y+1.10)/2.2))
        ease = math.sin(math.pi*t)**2
        return (cx+.010*ease*math.sin(2*math.pi*t+phase),
                cz+.014*ease*math.sin(2*math.pi*t+phase))
    sides = 14
    def cross_section(y, offset, r):
        x,z = centre(y)
        return [(x+r*math.cos(math.tau*i/sides),y+offset,z+r*math.sin(math.tau*i/sides))
                for i in range(sides)]
    shells = [cross_section(y,0,radius) for y in ys]
    for a,b in zip(shells,shells[1:]):
        for i in range(sides):
            j = (i+1)%sides
            face("zinc", [a[i],b[i],b[j],a[j]], smooth=True)
    for y,outer,sign in ((-1.2,shells[0],1),(1.2,shells[-1],-1)):
        inner = cross_section(y,0,radius-.005)
        inset = cross_section(y,.038*sign,radius-.005)
        for i in range(sides):
            j = (i+1)%sides
            rims = [inner[i],outer[i],outer[j],inner[j]]
            bore = [inner[i],inner[j],inset[j],inset[i]]
            face("zinc", rims if sign>0 else rims[::-1])
            face("gasket", bore if sign>0 else bore[::-1])
        face("gasket", inset if sign>0 else inset[::-1])
    for y in (-.64,.61):
        x,z = centre(y)
        fixture_rings("iron",x,z,[(y-.039,radius-.001,radius-.001),
                                  (y-.035,radius+.006,radius+.006),
                                  (y-.028,radius+.009,radius+.009),
                                  (y+.028,radius+.009,radius+.009),
                                  (y+.035,radius+.006,radius+.006),
                                  (y+.039,radius-.001,radius-.001)],12)
    for y in (-.90,-.30,.30,.90):
        x,z = centre(y)
        # Separate split-ring pipe clamps from the flanged supports above.
        box("iron", ((x+2.032)/2,y,z), (2.032-x,.036,.020),.003)
        fixture_rings("iron",x,z,[(y-.015,radius-.001,radius-.001),
                                  (y-.013,radius+.004,radius+.004),
                                  (y+.013,radius+.004,radius+.004),
                                  (y+.015,radius-.001,radius-.001)],12)


def build_fixtures():
    speed_sign()
    bulkhead_lamp()
    cable_racks()
    group("C08_Galvanized_through_conduits")
    conduit_run(1.933,1.31,.033,0)
    conduit_run(1.954,1.51,.027,1.7)


def check_train_sweep(tris):
    """Test every triangle against the train's full-depth rectangular swept volume.

    The blueprint puts wheel contact 0.20 m above C08's trackbed origin. Project
    onto XZ: intersection with the rectangle anywhere along Y is a collision.
    """
    center = np.array((0., .20 + 3.30/2))
    half = np.array((2.90/2, 3.30/2))
    points = tris[:, :, (0, 2)] - center
    nearby = ((points.min(axis=1) <= half) & (points.max(axis=1) >= -half)).all(axis=1)
    points = points[nearby]
    # Separating axes of a convex triangle and an axis-aligned rectangle.
    # X and Z were tested above. The remaining axes are the three edge normals.
    for i in range(3):
        delta = points[:, (i+1) % 3] - points[:, i]
        axis = np.column_stack((-delta[:, 1], delta[:, 0]))
        projected = (points * axis[:, None, :]).sum(axis=2)
        radius = np.abs(axis) @ half
        points = points[(projected.min(axis=1) <= radius) & (projected.max(axis=1) >= -radius)]
    if len(points):
        raise ValueError(f"{len(points)} triangles intersect the train sweep")


def axis_hits(tris, origin, axis):
    """Intersect the infinite measurement line with faces by barycentric coordinates."""
    across = [i for i in range(3) if i != axis]
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    ab, ac = (b-a)[:, across], (c-a)[:, across]
    offset = (np.asarray(origin)-a)[:, across]
    cross2 = lambda p, q: p[:, 0]*q[:, 1] - p[:, 1]*q[:, 0]
    determinant = cross2(ab, ac)
    usable = np.abs(determinant) > 1e-12
    s = np.divide(cross2(offset, ac), determinant, where=usable, out=np.zeros(len(tris)))
    t = np.divide(cross2(ab, offset), determinant, where=usable, out=np.zeros(len(tris)))
    inside = usable & (s >= -1e-7) & (t >= -1e-7) & (s+t <= 1.+1e-7)
    result = a[:,axis] + s*(b-a)[:,axis] + t*(c-a)[:,axis]
    return result[inside]


def verify_geometry(tris):
    points = tris.reshape(-1, 3)
    low, high = points.min(axis=0), points.max(axis=0)
    godot_min = (low[0], low[2], -high[1])
    godot_max = (high[0], high[2], -low[1])
    print(f"{ASSET} | {len(tris):,} triangles")
    print("  Blender XYZ (m)  min", low.round(5), "max", high.round(5))
    print("  Godot XYZ (m)    min", np.round(godot_min, 5), "max", np.round(godot_max, 5))
    if abs(low[2]) > .005 or not np.allclose(high-low, (4.60, 2.40, 4.85), rtol=0, atol=.03):
        raise ValueError("Portal does not meet the specified envelope or trackbed datum")
    if not np.allclose((low[0],low[1],high[0],high[1]), (-2.30,-1.20,2.30,1.20), rtol=0, atol=.015):
        raise ValueError("Portal is not centred on the track origin")
    if not 15000 <= len(tris) <= 42000:
        raise ValueError("Portal exceeds the authored triangle budget or is under-detailed")
    check_train_sweep(tris)
    widths, heights = [], []
    # Survey the structural bore through the tile lip, liners and joints.
    for y in np.linspace(-1.19, 1.19, 99):
        wall = axis_hits(tris, (0., y, .72), 0)
        left, right = wall[wall < 0].max(), wall[wall > 0].min()
        vertical = axis_hits(tris, (0., y, 0.), 2)
        crown, sill = vertical[vertical > 2.5].min(), vertical[vertical < .2].max()
        if right < 2.05-1e-5 or left > -2.05+1e-5 or crown-sill < 4.60-1e-5:
            raise ValueError(f"Small clear opening at y={y}: walls {left, right}, sill/crown {sill, crown}")
        widths.append(right-left)
        heights.append(crown-sill)
    print(f"  Minimum measured opening {min(widths):.4f} m wide x {min(heights):.4f} m high")
    print("  Clear train sweep: 2.90 x 3.30 m at railhead +0.20 m")


def make_material(bpy, key):
    material = bpy.data.materials.new("C08 | " + FINISH[key][0])
    material.use_nodes = True
    material.use_backface_culling = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (180, 160)
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (520, 160)
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    if key in ("mortar", "gasket"):
        shader.inputs["Base Color"].default_value = (
            (.054, .050, .043, 1.) if key == "mortar" else (.019, .023, .021, 1.))
        shader.inputs["Roughness"].default_value = .91 if key == "mortar" else .78
        return material

    def sample(kind, row):
        image = bpy.data.images.load(str(TEXTURES / f"{key}_{kind}.png"), check_existing=True)
        image.colorspace_settings.name = "sRGB" if kind in ("albedo", "emission") else "Non-Color"
        image.pack()
        node = nodes.new("ShaderNodeTexImage")
        node.image = image
        node.extension = "EXTEND" if key == "sign" else "REPEAT"
        node.label = kind.upper()
        node.location = (-650, 450 - 300*row)
        return node.outputs["Color"]

    links.new(sample("albedo", 0), shader.inputs["Base Color"])
    channels = nodes.new("ShaderNodeSeparateColor")
    channels.mode = "RGB"
    channels.location = (-280, 170)
    links.new(sample("orm", 1), channels.inputs["Color"])
    links.new(channels.outputs["Green"], shader.inputs["Roughness"])
    links.new(channels.outputs["Blue"], shader.inputs["Metallic"])
    normal = nodes.new("ShaderNodeNormalMap")
    normal.space = "TANGENT"
    normal.uv_map = "UVMap"
    normal.location = (-280, -100)
    links.new(sample("normal", 2), normal.inputs["Color"])
    links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    if key == "tile":
        shader.inputs["Coat Weight"].default_value = .28
        shader.inputs["Coat Roughness"].default_value = .19
    if key == "lens":
        links.new(sample("emission", 3), shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = 1.6
    return material


def make_geometry():
    assemblies.clear()
    build_masonry()
    build_fixtures()
    return list(assemblies.values())


def build_and_export():
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts = make_geometry()
    library = {key: make_material(bpy, key) for key in FINISH}
    mesh_triangles = []
    for part in parts:
        mesh = bpy.data.meshes.new(part.name)
        mesh.from_pydata(part.vertices, [], part.triangles)
        mesh.update()
        if mesh.validate(verbose=True):
            raise ValueError(f"Blender repaired authored topology in {part.name}")
        slots = list(dict.fromkeys(part.materials))
        for key in slots:
            mesh.materials.append(library[key])
        mesh.polygons.foreach_set("material_index", [slots.index(key) for key in part.materials])
        mesh.polygons.foreach_set("use_smooth", part.smooth)
        layer = mesh.uv_layers.new(name="UVMap")
        layer.uv.foreach_set("vector", np.asarray(part.uvs, dtype=np.float32).ravel())
        mesh.update()
        mesh.calc_tangents(uvmap="UVMap")
        mesh.calc_loop_triangles()
        verts = np.array([v.co[:] for v in mesh.vertices])
        mesh_triangles.append(verts[[tri.vertices[:] for tri in mesh.loop_triangles]])
        obj = bpy.data.objects.new(part.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
    verify_geometry(np.concatenate(mesh_triangles))
    out_path = OUTPUT
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(out_path), export_format='GLB', export_apply=True, export_yup=True,
        export_materials='EXPORT', export_image_format='AUTO', export_tangents=True,
    )
    if result != {"FINISHED"}:
        raise RuntimeError(f"glTF export returned {result}")
    print(f"Exported {out_path} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    if "--check" in sys.argv:
        parts = make_geometry()
        verify_geometry(np.concatenate([np.asarray(p.vertices)[p.triangles] for p in parts]))
    else:
        build_and_export()
