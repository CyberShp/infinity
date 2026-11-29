"""Build and export the B2 platform's suspended arrival board in Blender 5.2.1.

Run with Blender --background --python-exit-code 1 --python <this file>.
The local origin is the centre of the cabinet's lower edge; the screen faces -Y.
"""
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np


HERE = Path(__file__).resolve().parent
TEXTURES = HERE / 'textures' / 'C05_overhead_sign'
OUT_PATH = HERE.parents[1] / 'godot' / 'assets' / 'b2_props' / 'blender' / 'C05_overhead_sign.glb'

# Metres per repeat. Display, glass and lettering have individually registered UVs.
TILE = {'shell': 1.15, 'trim': 0.36, 'hardware': 0.36, 'gasket': 0.14, 'recess': 0.14}
LED_WIDTH, LED_BOTTOM, LED_HEIGHT = 2.88, 0.105, 0.640
DISPLAY_Y, PULSE_Y, GLASS_Y = -0.136, -0.138, -0.144
NODE_CENTER = (LED_WIDTH * (258 / 2048 - 0.5), PULSE_Y, LED_BOTTOM + LED_HEIGHT * (1 - 247 / 512))

# Batch static components by material so every tiny fastener doesn't cost a draw call.
batches = {}


def projected_uv(coordinates, scale):
    """Oriented planar UV on the dominant face axis, including bevel polygons."""
    points = np.asarray(coordinates, dtype=float)
    local = points - points[0]
    normal = np.cross(local[:-1], local[1:]).sum(axis=0)
    major = int(np.argmax(np.abs(normal)))
    if major == 0:
        uv = points[:, (1, 2)].copy()
        uv[:, 0] *= np.sign(normal[0])
    elif major == 1:
        uv = points[:, (0, 2)].copy()
        uv[:, 0] *= -np.sign(normal[1])
    else:
        uv = points[:, (0, 1)].copy()
        uv[:, 1] *= np.sign(normal[2])
    return uv / scale


def submit(name, vertices, faces, material, *, uvs=None, smooth=None):
    material = 'trim' if material == 'hardware' else material
    bucket = batches.setdefault(material, {'verts': [], 'faces': [], 'uvs': [], 'smooth': []})
    offset = len(bucket['verts'])
    coords = np.asarray(vertices, dtype=float)
    bucket['verts'].extend(coords.tolist())
    for i, face in enumerate(faces):
        uv = projected_uv(coords[list(face)], TILE.get(material, 1.0)) if uvs is None else np.asarray(uvs[i])
        # Work in face-relative coordinates; a translated microscopic face still has measurable UV area.
        p = uv - uv[0]
        twice_area = (p[:-1, 0] * p[1:, 1] - p[1:, 0] * p[:-1, 1]).sum()
        if len(uv) != len(face) or not np.isfinite(twice_area) or abs(twice_area) < 1e-15:
            raise ValueError(f'{name}, face {i}: collapsed UVs')
        bucket['faces'].append(tuple(offset + j for j in face))
        bucket['uvs'].extend(uv.tolist())
        bucket['smooth'].append(bool(smooth[i]) if smooth is not None else False)


def mesh_part(name, vertices, faces, material, bevel=0.0, segments=2):
    if bevel <= 0:
        submit(name, vertices, faces, material)
        return
    bm = bmesh.new()
    try:
        verts = [bm.verts.new(co) for co in vertices]
        for face in faces:
            bm.faces.new([verts[i] for i in face])
        bm.normal_update()
        edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle() > math.radians(10)]
        if edges:
            bevel_faces = bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segments,
                                          affect='EDGES', clamp_overlap=True, profile=0.5)['faces']
            for face in bevel_faces:
                face.smooth = segments > 1
        bm.verts.index_update()
        verts = [tuple(v.co) for v in bm.verts]
        valid_faces = [f for f in bm.faces if f.calc_area() > 1e-11]
        polygons = [tuple(v.index for v in f.verts) for f in valid_faces]
        submit(name, verts, polygons, material, smooth=[f.smooth for f in valid_faces])
    finally:
        bm.free()


def prism(name, polygon_xz, front_y, back_y, material, bevel=0.0, segments=2):
    # CCW in the front view has outward normal -Y. Allow callers to mirror an outline.
    poly = list(polygon_xz)
    if sum(a[0]*b[1] - b[0]*a[1] for a, b in zip(poly, poly[1:]+poly[:1])) < 0:
        poly.reverse()
    n = len(poly)
    vertices = [(x, y, z) for y in (front_y, back_y) for x, z in poly]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
    faces += [(i, n+i, n+(i+1)%n, (i+1)%n) for i in range(n)]
    mesh_part(name, vertices, faces, material, bevel, segments)


def box(name, center_xyz, size_xyz, material, bevel=0.0, segments=2):
    x, y, z = center_xyz
    w, d, h = (size/2 for size in size_xyz)
    prism(name, [(x-w, z-h), (x+w, z-h), (x+w, z+h), (x-w, z+h)],
          y-d, y+d, material, bevel, segments)


def unit(v):
    return v / np.linalg.norm(v)


def radial_basis(axis):
    reference = (0, 1, 0) if abs(axis[1]) < 0.85 else (0, 0, 1)
    u = unit(np.cross(reference, axis))
    return u, np.cross(axis, u)


def lathe(name, base, axis, profile, sides, material, rounded=True):
    """Revolve a radial profile (height, radius) including shoulders and socket bores."""
    axis = unit(np.asarray(axis, dtype=float))
    base = np.asarray(base)
    u, v = radial_basis(axis)
    angles = np.arange(sides) * (math.tau / sides)
    radial = np.cos(angles)[:, None]*u + np.sin(angles)[:, None]*v
    rings = [base + axis*h + radial*r for h, r in profile]
    size = TILE[material]
    faces, uvs, smooth = [], [], []
    for idx in (0, len(profile)-1):
        order = list(range(sides)) if idx else list(reversed(range(sides)))
        faces.append(tuple(idx*sides+j for j in order))
        uv = np.column_stack((np.cos(angles), np.sin(angles))) * profile[idx][1] / size
        uvs.append(uv[order])
        smooth.append(False)
    distance = 0.0
    for k, ((h0, r0), (h1, r1)) in enumerate(zip(profile, profile[1:])):
        length = math.hypot(h1-h0, r1-r0)
        circumference = math.tau * (r0+r1) / 2
        for j in range(sides):
            nxt = (j+1) % sides
            faces.append((k*sides+j, k*sides+nxt, (k+1)*sides+nxt, (k+1)*sides+j))
            left, right = circumference*j/sides, circumference*(j+1)/sides
            uvs.append(np.array(((left, distance), (right, distance),
                                 (right, distance+length), (left, distance+length))) / size)
            smooth.append(rounded and abs(h1-h0) > abs(r1-r0))
        distance += length
    submit(name, np.vstack(rings), faces, material, uvs=uvs, smooth=smooth)


def rod(name, start_xyz, end_xyz, radius, material, sides=16, bevel=0.0):
    vector = np.asarray(end_xyz, dtype=float) - start_xyz
    length = np.linalg.norm(vector)
    b = min(bevel, radius*0.35, length*0.24)
    profile = ([(0, radius-b), (b, radius), (length-b, radius), (length, radius-b)]
               if b > 0 else [(0, radius), (length, radius)])
    lathe(name, start_xyz, vector, profile, sides, material, rounded=sides > 8)


def bolt(name, center_xyz, normal_xyz, radius, material):
    """Separate captive washer and chamfered hex head with a recessed Allen socket."""
    axis = unit(np.array(normal_xyz, dtype=float))
    base = np.array(center_xyz)
    rod(name + ' washer', base, base + axis*radius*.13, radius, material, sides=12)
    contour = [(h*radius, r*radius) for h, r in
               ((.125,.78), (.41,.78), (.55,.66), (.55,.32), (.29,.29))]
    lathe(name + ' socket head', base, axis, contour, 6, material, rounded=False)


def tube(name, points_xyz, radius, material, sides=12):
    """Parallel-transport tube, including stable UVs across bends in ribbed conduit."""
    path = np.asarray(points_xyz, dtype=float)
    deltas = np.diff(path, axis=0)
    lengths = np.linalg.norm(deltas, axis=1)
    directions = deltas / lengths[:, None]
    tangents = [directions[0]] + [unit(a+b) for a,b in zip(directions, directions[1:])] + [directions[-1]]
    angles = np.arange(sides) * math.tau / sides
    u, _ = radial_basis(tangents[0])
    rings = []
    for pos, tangent in zip(path, tangents):
        u = unit(u - np.dot(u, tangent)*tangent)
        v = np.cross(tangent, u)
        rings.append(pos + radius*(np.cos(angles)[:,None]*u + np.sin(angles)[:,None]*v))
    distance = np.r_[0.0, np.cumsum(lengths)] / TILE[material]
    per_segment = math.tau*radius/sides/TILE[material]
    faces, uvs, smooth = [], [], []
    for k in range(len(path)-1):
        for j in range(sides):
            i = k*sides+j
            n = k*sides+(j+1)%sides
            faces.append((i,n,n+sides,i+sides))
            uvs.append(((j*per_segment,distance[k]),((j+1)*per_segment,distance[k]),
                        ((j+1)*per_segment,distance[k+1]),(j*per_segment,distance[k+1])))
            smooth.append(True)
    for k in (0, len(path)-1):
        order = list(range(sides)) if k else list(reversed(range(sides)))
        faces.append(tuple(k*sides+j for j in order))
        uvs.append(np.column_stack((np.cos(angles),np.sin(angles)))[order] * radius/TILE[material])
        smooth.append(False)
    submit(name, np.vstack(rings), faces, material, uvs=uvs, smooth=smooth)


def clipped_outline(half_width, bottom, top, clip, x=0.0):
    left, right = x-half_width, x+half_width
    return [(left+clip,bottom), (right-clip,bottom), (right,bottom+clip), (right,top-clip),
            (right-clip,top), (left+clip,top), (left,top-clip), (left,bottom+clip)]


def surround(name, sections, material):
    """Closed octagonal section swept around an open aperture, back/outer to front/inner."""
    loops = [[(x,y,z) for x,z in clipped_outline(w, bottom, top, clip)]
             for w,bottom,top,clip,y in sections]
    faces = []
    for k in range(len(loops)):
        following = (k+1) % len(loops)
        for j in range(8):
            n = (j+1) % 8
            faces.append((k*8+j,k*8+n,following*8+n,following*8+j))
    submit(name, [v for loop in loops for v in loop], faces, material)


def artwork(name, x, y, bottom, width, height, material, rect=(0,0,1,1), rear=False):
    # Walk from the viewer's left to right for both the platform and service sides.
    left, right = (x-width/2, x+width/2) if not rear else (x+width/2, x-width/2)
    points = [(left,y,bottom), (right,y,bottom), (right,y,bottom+height), (left,y,bottom+height)]
    u0,v0,u1,v1 = rect
    submit(name, points, [(0,1,2,3)], material, uvs=[[(u0,v0),(u1,v0),(u1,v1),(u0,v1)]])


def plate_uv(left, top, right, bottom):
    return left/2048, 1-bottom/1024, right/2048, 1-top/1024


def front_assembly():
    # A continuous return lip behind the frame sheds water over the perimeter gasket.
    surround('Double lip weather seal', [
        (1.529,.036,.812,.031,-.119), (1.532,.033,.815,.033,-.134),
        (1.528,.037,.811,.030,-.142), (1.439,.104,.746,.008,-.142),
        (1.439,.104,.746,.008,-.121)], 'gasket')
    surround('Pressed steel display retaining flange', [
        (1.523,.041,.806,.030,-.135), (1.526,.038,.809,.033,-.145),
        (1.522,.042,.805,.030,-.151), (1.516,.048,.799,.026,-.1543),
        (1.460,.090,.760,.019,-.1543), (1.455,.095,.755,.016,-.1515),
        (1.454,.096,.754,.015,-.144), (1.454,.096,.754,.015,-.135)], 'trim')
    surround('Sloping inner rubber glazing bead', [
        (1.457,.093,.757,.016,-.1355), (1.457,.093,.757,.016,-.150),
        (1.451,.099,.751,.010,-.1505), (1.438,.107,.743,.006,-.1455),
        (1.438,.107,.743,.006,-.1355)], 'gasket')
    artwork('Dot matrix and line schematic', 0, DISPLAY_Y, LED_BOTTOM, LED_WIDTH, LED_HEIGHT, 'display')
    artwork('Smudged protective lens', 0, GLASS_Y, LED_BOTTOM, LED_WIDTH, LED_HEIGHT, 'glass')
    for k, x in enumerate(np.linspace(-1.438, 1.438, 8)):
        for z in (.070, .777):
            bolt(f'Bezel screw long rail {k} {z}', (x,-.1543,z), (0,-1,0), .0102, 'hardware')
    for x in (-1.490, 1.490):
        for k, z in enumerate((.176,.337,.507,.667)):
            bolt(f'Bezel screw stile {x} {k}', (x,-.1543,z), (0,-1,0), .0102, 'hardware')

    # The softly luminous legend is inlaid into a separate screwed header panel.
    prism('Header folded outer strip', clipped_outline(1.525,.817,.943,.012),
          -.1345,-.118,'shell',.003,2)
    prism('Header seal', clipped_outline(1.206,.820,.941,.012),
          -.139,-.133,'gasket',.0014,2)
    prism('Recessed engraved header plate', clipped_outline(1.201,.822,.939,.009),
          -.143,-.137,'trim',.0018,2)
    artwork('B2 station name', 0,-.1436,.827,2.340,.10725,'plates',plate_uv(64,32,1984,120))
    for x in (-1.185,1.185):
        for z in (.844,.918):
            bolt('Header captive screw', (x,-.143,z), (0,-1,0), .0065, 'hardware')


def armor_and_latches():
    for sign in (-1,1):
        for high in (False,True):
            # Separate folded steel end caps with a stepped shoulder at the joint.
            raw = [(1.291,.945),(1.488,.945),(1.539,.901),(1.539,.824),
                   (1.491,.818),(1.321,.818),(1.291,.838)]
            points = [(sign*x, z if high else .95-z) for x,z in raw]
            front = -.136 if high else -.129
            prism('Corner armor return', points, front,.128, 'shell', .004,3)
            for x,z in ((1.313,.850),(1.497,.906)):
                cz = z if high else .95-z
                # The bottom caps sit behind the bezel over most of their height.
                if high or cz < .05:
                    rod('Armor peened rivet', (sign*x,front+.001,cz), (sign*x,front-.005,cz),
                        .008,'hardware',12,.0015)
    for x in (-1.15,0,1.15):
        box('Maintenance catch pad', (x,-.127,.021), (.131,.014,.038), 'gasket',.004)
        box('Recessed lever bed', (x,-.137,.022), (.118,.011,.034), 'trim',.004)
        rod('Lower catch axle', (x-.043,-.147,.027),(x+.043,-.147,.027),.006,'hardware',12)
        for side in (-1,1):
            box('Latch axle lug', (x+side*.040,-.143,.019), (.013,.014,.022), 'shell',.002)
        box('Folded release tab', (x,-.146,.018), (.058,.015,.017), 'hardware',.003)
    # A drip channel on the underside can be seen from the platform below the sign.
    for y in (-.103,.098):
        box('Folded underside skid', (0,y,.0055), (2.96,.024,.011), 'trim',.003,2)


def service_side():
    for side in (-1,1):
        x = side*.734
        prism('Service door sealing land', clipped_outline(.699,.095,.856,.027,x),
              .124,.136,'gasket',.002,2)
        prism('Pressed access hatch', clipped_outline(.690,.104,.847,.024,x),
              .134,.144,'shell',.003,3)
        # Each hatch is pressed with two shallow hat-section stiffening ribs.
        for z in (.246,.707):
            prism('Stamped door stiffener', clipped_outline(.556,z-.012,z+.012,.010,x),
                  .143,.151,'shell',.0025,2)
        for col in (-.640,0,.640):
            for z in (.140,.812):
                bolt('Rear hatch perimeter screw', (x+col,.144,z),(0,1,0),.010,'hardware')
        for col in (-.655,.655):
            bolt('Rear hatch side screw', (x+col,.144,.465),(0,1,0),.010,'hardware')
        # Flush oval service pull in a shadow recess, fixed by two bosses.
        handle_z = .598
        box('Handle pocket', (x,.145,handle_z), (.218,.008,.044),'recess',.006)
        for col in (-.081,.081):
            box('Handle foot', (x+col,.151,handle_z),(.015,.014,.033),'trim',.003)
        rod('Service pull', (x-.083,.154,handle_z),(x+.083,.154,handle_z),.006,'hardware',16)
    x = -.734
    box('Enamel warning plaque substrate',(x,.146,.416),(.503,.008,.219),'trim',.003)
    artwork('Isolate before service stencil', x,.151,.316,.480,.200,'plates',
            plate_uv(64,256,1024,656), rear=True)
    for offset in (-.243,.243):
        for z in (.325,.507):
            rod('Warning plate button rivet',(x+offset,.150,z),(x+offset,.1525,z),
                .0045,'hardware',12,.0007)
    # Three removable roof blanks leave real drainage seams between the folded edges.
    for x, width in ((-1.153,.744),(0,1.548),(1.153,.744)):
        box('Segmented roof blank', (x,0,.943), (width,.241,.014), 'shell',.004,3)
    box('Lower folded service pan', (0,0,.009), (3.025,.239,.013), 'shell',.003,2)


def build_housing():
    # All other front/back layers step OUT from this shell. The screen is never inside opaque steel.
    prism('Seamed gunmetal chassis', clipped_outline(1.54,.012,.939,.043),
          -.122,.126,'shell',.008,3)
    front_assembly()
    armor_and_latches()
    service_side()
    # The moving locator is visible on the first frame. Only this tiny emitter is animated.
    cx,cy,cz = NODE_CENTER
    radius = .0076
    points = [(cx+radius*math.cos(i*math.tau/20),cy,cz+radius*math.sin(i*math.tau/20))
              for i in range(20)]
    submit('Live station LED', points, [tuple(range(20))], 'pulse')


def _clevis_cheek(name, center_x, center_y):
    """Extrude the rounded triangular fork cheek perpendicular to its pivot."""
    pivot_z = 1.016
    profile = [(-0.062, 0.964), (0.062, 0.964), (0.055, 0.977)]
    for i in range(9):
        angle = math.pi * i / 8
        profile.append((0.030 * math.cos(angle), pivot_z + 0.030 * math.sin(angle)))
    profile.append((-0.055, 0.977))
    n = len(profile)
    vertices = [(x, center_y + y, z) for x in (center_x - 0.006, center_x + 0.006)
                for y, z in profile]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
    mesh_part(name, vertices, faces, 'trim', bevel=0.0015, segments=1)


def _conduit_center(cx, direction, t):
    # The vertical tangents seat the cable squarely in the two cable glands.
    blend = t * t * (3.0 - 2.0 * t)
    return (cx + direction * (0.170 - 0.103 * blend), 0.026, 0.978 + 0.248 * t)


def _wound_conduit(name, cx, direction):
    """A continuous helically ridged jacket following a bent centerline."""
    turns, sides = 22, 12
    sections = 5 * turns
    vertices, faces = [], []
    for row in range(sections + 1):
        t = row / sections
        x, y, z = _conduit_center(cx, direction, t)
        tangent_x = -direction * 0.103 * 6.0 * t * (1.0 - t)
        length = math.hypot(tangent_x, 0.248)
        # Cross-section basis (normal in XZ, unit Y) stays orthogonal to the path.
        nx, nz = 0.248 / length, -tangent_x / length
        for j in range(sides):
            theta = 2.0 * math.pi * j / sides
            ridge = 0.5 + 0.5 * math.cos(2.0 * math.pi * turns * t - theta)
            radius = 0.0082 + 0.0034 * ridge
            radial = radius * math.cos(theta)
            vertices.append((x + nx * radial, y + radius * math.sin(theta), z + nz * radial))
    for row in range(sections):
        for j in range(sides):
            a = row * sides + j
            b = row * sides + (j + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    faces.extend((tuple(reversed(range(sides))),
                  tuple(range(sections * sides, (sections + 1) * sides))))
    mesh_part(name, vertices, faces, 'gasket')


def _ceiling_hanger(prefix, cx, direction):
    def shaft(label, bottom, top, radius, material, sides=20):
        rod(prefix + label, (cx, 0, bottom), (cx, 0, top), radius, material, sides=sides)

    box(prefix + 'fork sole', (cx, 0, 0.957), (0.204, 0.158, 0.014), 'trim', bevel=0.004)
    for side in (-1, 1):
        cheek_x = cx + side * 0.040
        _clevis_cheek(prefix + f'pivot cheek {side}', cheek_x, 0)
        rod(prefix + f'cheek weld {side}', (cheek_x + side * 0.006, -0.054, 0.965),
            (cheek_x + side * 0.006, 0.054, 0.965), 0.0028, 'hardware', sides=8)
        rod(prefix + f'pivot thrust washer {side}', (cx + side * 0.046, 0, 1.016),
            (cx + side * 0.050, 0, 1.016), 0.019, 'hardware', sides=16)
        bolt(prefix + f'pivot retainer {side}', (cx + side * 0.050, 0, 1.016),
             (side, 0, 0), 0.014, 'hardware')

    rod(prefix + 'cross pin', (cx - 0.049, 0, 1.016), (cx + 0.049, 0, 1.016),
        0.010, 'hardware', sides=16)
    rod(prefix + 'pivot knuckle', (cx - 0.033, 0, 1.016), (cx + 0.033, 0, 1.016),
        0.027, 'trim', sides=20)
    shaft('socket weld neck', 1.018, 1.067, 0.030, 'trim')
    shaft('tube', 1.058, 1.236, 0.024, 'trim', 24)
    shaft('socket rolled lip', 1.059, 1.065, 0.032, 'hardware')
    for side in (-1, 1):
        for end in (-1, 1):
            bolt(prefix + f'roof anchor {side} {end}', (cx + side * 0.080, end * 0.060, 0.964),
                 (0, 0, 1), 0.009, 'hardware')

    shaft('lower union shoulder', 1.120, 1.127, 0.036, 'trim')
    shaft('lower union flange', 1.126, 1.137, 0.050, 'trim', 24)
    shaft('union seal', 1.137, 1.140, 0.046, 'gasket', 24)
    shaft('upper union flange', 1.140, 1.150, 0.050, 'hardware', 24)
    shaft('upper union shoulder', 1.149, 1.157, 0.035, 'trim')
    for k in range(4):
        angle = 0.25 * math.pi + k * 0.5 * math.pi
        x = cx + 0.039 * math.cos(angle)
        y = 0.039 * math.sin(angle)
        bolt(prefix + f'union bolt {k}', (x, y, 1.150), (0, 0, 1), 0.0068, 'hardware')
        rod(prefix + f'union nut {k}', (x, y, 1.121), (x, y, 1.128),
            0.0065, 'hardware', sides=6)

    box(prefix + 'ceiling plate', (cx, 0, 1.242), (0.200, 0.200, 0.016), 'trim', bevel=0.003)
    shaft('ceiling weld collar', 1.224, 1.235, 0.044, 'hardware')
    for side in (-1, 1):
        for end in (-1, 1):
            bolt(prefix + f'overhead anchor {side} {end}', (cx + side * 0.077, end * 0.077, 1.234),
                 (0, 0, -1), 0.010, 'hardware')

    roof_x, roof_y, _ = _conduit_center(cx, direction, 0)
    ceiling_x, ceiling_y, _ = _conduit_center(cx, direction, 1)
    for label, x, y, z0, z1, radius, count, material in (
            ('roof gland foot', roof_x, roof_y, 0.950, 0.958, 0.026, 18, 'trim'),
            ('roof gland hex', roof_x, roof_y, 0.957, 0.974, 0.019, 6, 'hardware'),
            ('roof boot', roof_x, roof_y, 0.972, 0.985, 0.013, 14, 'gasket'),
            ('upper gland hex', ceiling_x, ceiling_y, 1.219, 1.235, 0.017, 6, 'hardware'),
            ('upper boot', ceiling_x, ceiling_y, 1.214, 1.221, 0.013, 14, 'gasket')):
        rod(prefix + label, (x, y, z0), (x, y, z1), radius, material, sides=count)

    _wound_conduit(prefix + 'interlocked flexible conduit', cx, direction)
    clamp_x, clamp_y, clamp_z = _conduit_center(cx, direction, 0.64)
    tube(prefix + 'stand-off rod', [(cx + direction * 0.040, 0.023, clamp_z),
         (clamp_x - direction * 0.013, clamp_y, clamp_z)], 0.004, 'hardware', sides=8)
    # The clamp axis follows the local cable tangent.
    lower, upper = (_conduit_center(cx, direction, t) for t in (0.622, 0.658))
    rod(prefix + 'conduit clamp', lower, upper, 0.0133, 'trim', sides=14)


def _side_profile(name, sign, profile, y_min, y_max, material, bevel=0.0):
    # Positive XZ area gives the front face its outward normal toward -Y.
    points = [(sign * x, z) for x, z in profile]
    area = sum(x * points[(i + 1) % len(points)][1] - z * points[(i + 1) % len(points)][0]
               for i, (x, z) in enumerate(points))
    if area < 0:
        points.reverse()
    prism(name, points, y_min, y_max, material, bevel=bevel)


def _vent_cassette(prefix, sign):
    def end_box(label, x, y, z, size, material, bevel=0.0):
        box(prefix + label, (sign * x, y, z), size, material, bevel=bevel)

    end_box('end shell', 1.545, 0, 0.4785, (0.022, 0.267, 0.913), 'shell', 0.009)
    end_box('weather seal', 1.557, 0, 0.473, (0.008, 0.178, 0.846), 'gasket', 0.003)
    end_box('plenum shadow', 1.562, 0, 0.473, (0.013, 0.169, 0.835), 'recess', 0.005)
    for side in (-1, 1):
        end_box('vent stile ' + str(side), 1.576, side * 0.077, 0.473,
                (0.033, 0.014, 0.839), 'trim', 0.003)
    for label, z, height in (('head', 0.883, 0.022), ('sill', 0.064, 0.022),
                              ('inspection band', 0.392, 0.069)):
        end_box(label, 1.578, 0, z, (0.033, 0.143, height), 'trim', 0.002)
    for y in (-0.058, 0.058):
        for z in (0.064, 0.392, 0.883):
            bolt(prefix + f'filter screw {y} {z}', (sign * 1.5945, y, z),
                 (sign, 0, 0), 0.006, 'hardware')

    # A folded drip lip on each blade throws a separate shadow into the dark plenum.
    for bank, bottom, count, pitch in (('lower', 0.091, 9, 0.0305), ('upper', 0.447, 14, 0.031)):
        for i in range(count):
            z = bottom + i * pitch
            blade = [(1.567, z + 0.011), (1.591, z - 0.003), (1.593, z - 0.006),
                     (1.593, z - 0.010), (1.589, z - 0.008), (1.566, z + 0.006)]
            _side_profile(prefix + f'{bank} louver {i:02}', sign, blade,
                          -0.071, 0.071, 'trim')

    for z in (0.207, 0.723):
        # Three interleaved hinge knuckles sit on two distinct leaves.
        for label, y, offset in (('jamb', -0.119, -0.018), ('door', -0.092, 0.011)):
            end_box(f'{label} hinge leaf {z}', 1.562, y, z + offset,
                    (0.016, 0.028, 0.065), 'trim', 0.002)
        axis_x, axis_y = sign * 1.581, -0.108
        rod(prefix + f'hinge spindle {z}', (axis_x, axis_y, z - 0.055),
            (axis_x, axis_y, z + 0.055), 0.010, 'hardware', sides=12)
        for j, (lo, hi) in enumerate(((-0.048, -0.025), (-0.022, 0.022), (0.025, 0.048))):
            rod(prefix + f'barrel eye {z} {j}', (axis_x, axis_y, z + lo),
                (axis_x, axis_y, z + hi), 0.017, 'trim', sides=16)
            # Narrow tang reaches from the door or jamb to its corresponding eyelet.
            end_box(f'hinge tang {z} {j}', 1.574, -0.103 if j == 1 else -0.115,
                    z + (lo + hi) * 0.5, (0.018, 0.018, hi - lo), 'trim')
        rod(prefix + f'pin head {z}', (axis_x, axis_y, z + 0.049),
            (axis_x, axis_y, z + 0.0555), 0.019, 'hardware', sides=16)
        bolt(prefix + f'leaf screw {z}', (sign * 1.570, -0.123, z - 0.042),
             (sign, 0, 0), 0.004, 'hardware')

    for z in (0.235, 0.704):
        y = 0.110
        end_box(f'latch base {z}', 1.565, y, z, (0.018, 0.037, 0.080), 'trim', 0.003)
        end_box(f'keeper {z}', 1.569, y, z + 0.063, (0.025, 0.039, 0.020), 'trim', 0.003)
        lever = [(1.570, z - 0.034), (1.582, z - 0.043), (1.595, z - 0.038),
                 (1.595, z - 0.028), (1.581, z + 0.023), (1.571, z + 0.024)]
        _side_profile(prefix + f'draw lever {z}', sign, lever, y - 0.010, y + 0.010,
                      'hardware', bevel=0.001)
        rod(prefix + f'latch cross pin {z}', (sign * 1.577, y - 0.016, z + 0.010),
            (sign * 1.577, y + 0.016, z + 0.010), 0.0045, 'hardware', sides=10)
        bail = [(1.578, -0.014, 0.011), (1.588, -0.014, 0.052), (1.581, -0.011, 0.065),
                (1.581, 0.011, 0.065), (1.588, 0.014, 0.052), (1.578, 0.014, 0.011)]
        tube(prefix + f'draw bail {z}', [(sign * x, y + offset, z + dz) for x, offset, dz in bail],
             0.0027, 'hardware', sides=8)

    for y in (-0.111, 0.111):
        for z in (0.051, 0.903):
            bolt(prefix + f'end cap fixing {y} {z}', (sign * 1.556, y, z),
                 (sign, 0, 0), 0.008, 'hardware')


def build_fittings():
    ends = ((-1, 'Left '), (1, 'Right '))
    for side, prefix in ends:
        _vent_cassette(prefix + 'access / ', side)
    # Capture the complete box with both end caps before adding the overhead hardware.
    housing_bounds = points_bounds([p for batch in batches.values() for p in batch['verts']])
    for side, prefix in ends:
        _ceiling_hanger(prefix + 'suspension / ', side * 1.05, side)
    return housing_bounds


class Surface:
    def __init__(self, label):
        self.material = bpy.data.materials.new('C05 | ' + label)
        self.material.use_backface_culling = True
        self.tree = self.material.node_tree
        self.tree.nodes.clear()
        output = self.tree.nodes.new('ShaderNodeOutputMaterial')
        output.location = (470, 100)
        self.shader = self.tree.nodes.new('ShaderNodeBsdfPrincipled')
        self.tree.links.new(self.shader.outputs['BSDF'], output.inputs['Surface'])
        self.shader.location = (160, 100)

    def value(self, socket, value):
        self.shader.inputs[socket].default_value = value

    def texture(self, family, purpose, row):
        color = 'sRGB' if purpose in ('albedo','emission') else 'Non-Color'
        path = TEXTURES / f'{family}_{purpose}.png'
        img = bpy.data.images.load(str(path), check_existing=True)
        if not img.packed_file:
            img.colorspace_settings.name = color
            img.pack()
        node = self.tree.nodes.new('ShaderNodeTexImage')
        node.image = img
        node.label = purpose
        node.extension = 'REPEAT' if family in ('cabinet','steel','rubber') else 'EXTEND'
        node.location = (-650, 440-row*275)
        return node.outputs['Color']

    def load(self, family, maps, normal_strength=1.0):
        inputs = {'albedo':'Base Color', 'roughness':'Roughness', 'metallic':'Metallic',
                  'emission':'Emission Color', 'alpha':'Alpha'}
        for row, purpose in enumerate(maps):
            output = self.texture(family, purpose, row)
            if purpose == 'normal':
                normal = self.tree.nodes.new('ShaderNodeNormalMap')
                normal.location = (-160, 440-row*275)
                normal.space = 'TANGENT'
                normal.uv_map = 'UVMap'
                normal.inputs['Strength'].default_value = normal_strength
                self.tree.links.new(output, normal.inputs['Color'])
                self.tree.links.new(normal.outputs['Normal'], self.shader.inputs['Normal'])
            else:
                self.tree.links.new(output, self.shader.inputs[inputs[purpose]])


def build_materials():
    maps = ('albedo','metallic','roughness','normal')
    result = {}
    for key,family,label in (('shell','cabinet','Blued cabinet steel'),
                             ('trim','steel','Machined steel'),
                             ('gasket','rubber','Elastomer')):
        surface = Surface(label)
        surface.load(family,maps)
        result[key] = surface.material
    dark = Surface('Vent interior')
    dark.value('Base Color', (.008,.011,.012,1))
    dark.load('rubber', ('roughness','normal'), .6)
    result['recess'] = dark.material
    for family,label,strength in (('display','LED dot matrix',1.0),('plates','Engraved signs',.68)):
        surface = Surface(label)
        surface.load(family, (*maps,'emission'))
        surface.value('Emission Strength', strength)
        result[family] = surface.material
    glass = Surface('Protective glass')
    glass.load('glass', ('albedo','roughness','normal','alpha'))
    glass.value('Metallic', 0)
    glass.value('IOR', 1.5)
    glass.value('Specular IOR Level', .5)
    if hasattr(glass.material, 'surface_render_method'):
        glass.material.surface_render_method = 'BLENDED'
    result['glass'] = glass.material
    pulse = Surface('Live amber locator')
    pulse.value('Base Color', (.94,.62,.26,1))
    pulse.value('Emission Color', (1,.67,.29,1))
    pulse.value('Emission Strength', .95)
    result['pulse'] = pulse.material
    return result


def make_objects(materials):
    root = bpy.data.objects.new('C05_overhead_sign', None)
    bpy.context.collection.objects.link(root)
    objects = []
    for key, bucket in batches.items():
        material = materials[key]
        mesh = bpy.data.meshes.new(material.name)
        vertices = np.asarray(bucket['verts'])
        if key == 'pulse':
            vertices -= NODE_CENTER
        mesh.from_pydata(vertices.tolist(), [], bucket['faces'])
        if mesh.validate(verbose=True):
            raise ValueError(f'Blender repaired invalid geometry in {material.name}')
        uv = mesh.uv_layers.new(name='UVMap')
        uv.uv.foreach_set('vector', np.asarray(bucket['uvs'], dtype=np.float32).ravel())
        mesh.polygons.foreach_set('use_smooth', np.asarray(bucket['smooth'], dtype=np.bool_))
        mesh.update()
        mesh.materials.append(material)
        obj = bpy.data.objects.new(material.name, mesh)
        obj.parent = root
        bpy.context.collection.objects.link(obj)
        if key == 'pulse':
            obj.location = NODE_CENTER
            for frame, scale in ((1, .68), (16, 1.22), (39, .68)):
                obj.scale = (scale, 1, scale)
                obj.keyframe_insert(data_path='scale', frame=frame)
            obj.animation_data.action.name = 'ZeroStationPulse-loop'
        objects.append(obj)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 39
    scene.render.fps = 24
    scene.frame_set(1)
    bpy.context.view_layer.update()
    return objects


def points_bounds(points):
    points = np.asarray(points)
    return points.min(axis=0), points.max(axis=0)


def godot_bounds(low, high):
    return (np.array((low[0],low[2],-high[1])), np.array((high[0],high[2],-low[1])))


def report_bounds(label, low, high):
    for system, (lo, hi) in [('Blender XYZ',(low,high)), ('Godot XYZ',godot_bounds(low, high))]:
        def fmt(values):
            return '(' + ', '.join(f'{x:.5f}' for x in values) + ')'
        print(f'{label} {system}  min {fmt(lo)}  max {fmt(hi)}  size {fmt(hi-lo)} m')


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    batches.clear()
    build_housing()
    housing_low, housing_high = build_fittings()
    objects = make_objects(build_materials())

    corners, triangles = [], 0
    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        corners.extend([tuple(obj.matrix_world @ v.co) for v in mesh.vertices])
    low, high = points_bounds(corners)
    report_bounds('Housing', housing_low, housing_high)
    report_bounds('Full assembly', low, high)
    print(f'{triangles:,} triangles; hanger axes X = -1.050, +1.050 m')
    for lo, hi, height in [(housing_low,housing_high,.95), (low,high,1.25)]:
        assert abs(lo[2]) <= .005, f'Floor pivot mismatch: {lo}'
        assert np.allclose(hi-lo, (3.20,.32,height), rtol=0, atol=.03), f'Envelope mismatch: {hi-lo}'
    assert 12000 <= triangles <= 45000, f'Triangle count outside C05 budget: {triangles}'

    out_path = OUT_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(filepath=str(out_path), export_format='GLB', export_apply=True,
        export_yup=True, export_materials='EXPORT', export_image_format='AUTO')
    if 'FINISHED' not in result or not out_path.is_file():
        raise RuntimeError(f'GLB export failed: {result!r}')
    with out_path.open('rb') as stream:
        if stream.read(4) != b'glTF':
            raise RuntimeError(f'Invalid GLB output: {out_path}')
    print(f'Exported {out_path} ({out_path.stat().st_size:,} bytes)')


if __name__ == '__main__':
    build()
