"""Build the B2 waiting bench in Blender 5.2.1. Run the adjacent PNG generator first."""

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector


HERE = Path(__file__).resolve().parent
TEXTURES = HERE / "textures" / "C04_iron_bench"
OUTPUT = HERE.parents[1] / "godot" / "assets" / "b2_props" / "blender" / "C04_iron_bench.glb"
MAT = {}
TILE_METRES = {"iron": .40, "steel": .20}
PARTS = []


def make_material(key, name):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    link = material.node_tree.links.new
    bsdf = nodes.get("Principled BSDF")
    bsdf.location = (360, 140)
    nodes.get("Material Output").location = (680, 140)

    def sample(channel, y):
        path = TEXTURES / f"{key}_{channel}.png"
        image = bpy.data.images.load(str(path), check_existing=True)
        image.colorspace_settings.name = "sRGB" if channel == "albedo" else "Non-Color"
        image.pack()
        node = nodes.new("ShaderNodeTexImage")
        node.image = image
        node.label = channel
        node.location = (-550, y)
        node.extension = "EXTEND" if key == "seat" else "REPEAT"
        return node

    color = sample("albedo", 420)
    link(color.outputs["Color"], bsdf.inputs["Base Color"])
    for channel, y in (("metallic", -80), ("roughness", -370)):
        link(sample(channel, y).outputs["Color"], bsdf.inputs[channel.title()])
    normal = nodes.new("ShaderNodeNormalMap")
    normal.space = "TANGENT"
    normal.uv_map = "UVMap"
    normal.location = (10, -620)
    link(sample("normal", -680).outputs["Color"], normal.inputs["Color"])
    link(normal.outputs["Normal"], bsdf.inputs["Normal"])
    if key == "seat":
        # The exporter recognizes ROUND as alphaMode MASK with a 0.5 cutoff.
        # RGBA already contains the source mask. Link A directly through ROUND so
        # the exporter can reuse its original PNG without RGB re-encoding.
        mask = nodes.new("ShaderNodeMath")
        mask.operation = "ROUND"
        mask.location = (10, 130)
        link(color.outputs["Alpha"], mask.inputs[0])
        link(mask.outputs[0], bsdf.inputs["Alpha"])
        material.use_backface_culling = False
        sample("alpha", -990).label = "Source punch mask (also packed in albedo A)"
    return material


def mesh_object(name, vertices, faces, material, uvs=None, smooth=False, bevel=0.0, segments=2):
    """Emit one part. Mapped skins use loop UVs, cast parts use metric box projection."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    if bevel:
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bm.normal_update()
            # Chamfer the outline/hard folds. Tiny turning angles on a smooth
            # curved silhouette should not seed extra bevels across the casting.
            creases = [e for e in bm.edges if e.is_manifold and e.calc_face_angle() > .48]
            if creases:
                bmesh.ops.bevel(bm, geom=creases, offset=bevel, segments=segments,
                                affect="EDGES", clamp_overlap=True, profile=.5)
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.update()

    layer = mesh.uv_layers.new(name="UVMap")
    coords = np.empty((len(mesh.loops), 2), dtype=np.float32)
    if uvs is None:
        scale = TILE_METRES["steel" if material == MAT["steel"] else "iron"]
        vertices_xyz = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", vertices_xyz)
        vertices_xyz = vertices_xyz.reshape((-1, 3))
        for face in mesh.polygons:
            # The two projected axes form a right-handed basis with the normal.
            nx, ny, nz = face.normal
            axis = max(range(3), key=lambda i: abs((nx, ny, nz)[i]))
            a, b = ((1, 2), (2, 0), (0, 1))[axis]
            sign = 1 if (nx, ny, nz)[axis] >= 0 else -1
            xyz = vertices_xyz[list(face.vertices)]
            indices = list(face.loop_indices)
            coords[indices, 0] = xyz[:, a] * (sign / scale)
            coords[indices, 1] = xyz[:, b] / scale
    else:
        if bevel:
            raise ValueError(f"Explicit UVs cannot precede a topology change on {name}")
        coords[:] = np.concatenate(uvs)
    layer.uv.foreach_set("vector", coords.ravel())
    if isinstance(smooth, bool):
        smooth = np.full(len(mesh.polygons), smooth, dtype=np.bool_)
    mesh.polygons.foreach_set("use_smooth", np.asarray(smooth, dtype=np.bool_))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    PARTS.append(obj)
    return obj


BOX_FACES = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
             (2, 3, 7, 6), (3, 0, 4, 7)]


def box(name, center, dimensions, material, bevel=0.0, segments=2):
    corners = np.array([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
                        (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)])
    return mesh_object(name, np.array(center) + .5 * np.array(dimensions) * corners,
                       BOX_FACES, material, bevel=bevel, segments=segments)


def unit(vector):
    vector = np.asarray(vector, dtype=float)
    return vector / np.linalg.norm(vector)


def ring_faces(rows, sides):
    """Quads for CCW sections looking from the far end; flat caps last."""
    faces = []
    for i in range(rows - 1):
        for j in range(sides):
            a = i * sides + j
            b = i * sides + (j + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    faces.extend((tuple(reversed(range(sides))), tuple(range((rows - 1) * sides, rows * sides))))
    return faces


def turned(name, center, axis, profile, sides, material, rounded=True):
    """Turn a sequence of (radius, axial distance) rings from the mounting surface."""
    axis = unit(axis)
    hint = (1, 0, 0) if abs(axis[0]) < .8 else (0, 1, 0)
    a = unit(np.cross(hint, axis))
    b = np.cross(axis, a)
    angles = np.arange(sides) * (2 * math.pi / sides) + math.pi / sides
    radial = np.outer(np.cos(angles), a) + np.outer(np.sin(angles), b)
    rings = [np.asarray(center) + height * axis + radius * radial for radius, height in profile]
    faces = ring_faces(len(rings), sides)
    return mesh_object(name, np.vstack(rings), faces, material,
                       smooth=[rounded] * (len(faces) - 2) + [False, False])


def bolt(name, center, axis, radius, material=None):
    """A struck hex head on a separately rolled washer. Center lies on the mounting face."""
    steel = MAT["steel"] if material is None else material
    washer = [(1.25, -.03), (1.36, .04), (1.36, .16), (1.25, .21)]
    head = [(.91, .19), (1, .27), (1, .70), (.82, .82)]
    for label, profile, sides, rounded in (("washer", washer, 18, True), ("head", head, 6, False)):
        turned(f"{name} {label}", center, axis, [(r * radius, h * radius) for r, h in profile],
               sides, steel, rounded)


def bezier(points, intervals):
    a, b, c, d = np.asarray(points, dtype=float)
    t = np.linspace(0, 1, intervals + 1)[:, None]
    return (1-t)**3 * a + 3*(1-t)**2 * t * b + 3*(1-t) * t**2 * c + t**3 * d


def shell_profile():
    # Y/Z of the passenger-side skin. The lip turns forward before the shallow
    # seat pan rises into the lumbar fillet and the rolled back edge.
    spans = [
        ((-.336, .440), (-.353, .440), (-.354, .471), (-.335, .476), 9),
        ((-.335, .476), (-.316, .481), (-.030, .451), (.093, .442), 15),
        ((.093, .442), (.169, .436), (.198, .443), (.218, .517), 12),
        ((.218, .517), (.243, .610), (.291, .803), (.324, .879), 16),
        ((.324, .879), (.328, .888), (.328, .896), (.335, .899), 5),
    ]
    rows = [bezier(s[:4], s[4]) for s in spans]
    return np.vstack([rows[0]] + [row[1:] for row in rows[1:]])


def arc_lengths(path):
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]


def profile_normals(profile):
    directions = np.gradient(profile, axis=0)
    return np.array([unit((-dz, dy)) for dy, dz in directions])


def tube(name, path, radius, sides=32):
    """Continuous sweep; length runs along texture U, circumference along V."""
    path = np.asarray(path, dtype=float)
    length = arc_lengths(path)
    tangents = np.array([unit(d) for d in np.gradient(path, axis=0)])
    # All bent pipes on this bench lie in YZ. A straight longitudinal pipe uses Z.
    ref = (1, 0, 0) if abs(tangents[0, 0]) < .8 else (0, 0, 1)
    angles = 2 * math.pi * np.arange(sides) / sides
    rings = []
    for p, tangent in zip(path, tangents):
        a = unit(ref - np.dot(ref, tangent) * tangent)
        b = np.cross(tangent, a)
        rings.append(p + radius * (np.outer(np.cos(angles), a) + np.outer(np.sin(angles), b)))
    faces = ring_faces(len(path), sides)
    scale = TILE_METRES["steel"]
    # V decreases around the pipe to keep tangents right-handed.
    wrap = -2 * math.pi * radius / scale
    uvs = []
    for u0, u1 in zip(length[:-1] / scale, length[1:] / scale):
        for j in range(sides):
            v0, v1 = j * wrap / sides, (j + 1) * wrap / sides
            uvs.append(((u0, v0), (u0, v1), (u1, v1), (u1, v0)))
    disk = radius * np.stack((np.cos(angles), np.sin(angles)), axis=1) / scale
    uvs.extend(((disk * (-1, 1))[::-1], disk))
    mesh_object(name, np.vstack(rings), faces, MAT["steel"], uvs,
                [True] * (len(faces) - 2) + [False, False])


def perforated_bay(name, bounds, path, mirror_u=False):
    # One double-sided, continuous sheet. All cutouts remain open when viewed
    # from below. The ends tuck into the rolls and the edges under the cast ribs.
    x = np.linspace(*bounds, 25)
    # Preserve the 762 mm punch tooling pitch even on the narrower outboard
    # bays. Their 16 mm edge trims fall inside the blank mounting lands.
    u = .5 + (x - .5 * (bounds[0] + bounds[1])) / .762
    if mirror_u:
        u = 1 - u
    s = arc_lengths(path)
    v = s / s[-1]
    dish_across = np.sin(np.linspace(0, math.pi, len(x)))**2
    vertices = []
    faces, uvs = [], []
    for row, ((y, z), (ny, nz)) in enumerate(zip(path, profile_normals(path))):
        depth = .008 * math.sin(math.pi * v[row])**2 * dish_across
        vertices.extend(zip(x, y - depth * ny, z - depth * nz))
        if row + 1 == len(path):
            break
        for col in range(len(x) - 1):
            i = row * len(x) + col
            faces.append((i, i + 1, i + len(x) + 1, i + len(x)))
            uvs.append(((u[col], v[row]), (u[col+1], v[row]),
                        (u[col+1], v[row+1]), (u[col], v[row+1])))
    mesh_object(name, vertices, faces, MAT["seat"], uvs, smooth=True)


def divider_rib(x, path):
    # The rolled shoulder overlaps the unpunched selvedge on each bay.
    section = [(-.028, -.009), (-.028, -.001), (-.025, .002), (-.021, .003),
               (.021, .003), (.025, .002), (.028, -.001), (.028, -.009),
               (.019, -.019), (-.019, -.019)]
    rings = [[(x+dx, y+ny*h, z+nz*h) for dx, h in section]
             for (y, z), (ny, nz) in zip(path, profile_normals(path))]
    mesh_object("Die-formed divider spine", np.vstack(rings),
                ring_faces(len(path), len(section)), MAT["iron"])


def arm_mount(x, path, row, label):
    p = np.array((x, *path[row]))
    n = np.array((0, *profile_normals(path)[row]))
    along = np.array((0, n[2], -n[1]))
    across = np.array((1, 0, 0))
    vertices = [p + dx*across + ds*along + h*n for h in (.0005, .009)
                for dx, ds in ((-.039, -.037), (.039, -.037), (.039, .037), (-.039, .037))]
    mesh_object(label + " mounting flange", vertices, BOX_FACES, MAT["iron"], bevel=.0025)
    for dx in (-.027, .027):
        for ds in (-.024, .024):
            bolt(label + " mounting bolt", p + dx*across + ds*along + .009*n, n, .0054)
    face = p + .009*n
    turned(label + " socket fillet", face, n,
           [(.024, -.0005), (.025, .0012), (.024, .0025), (.021, .004), (.019, .006)],
           28, MAT["steel"])
    return face + .002*n, n


def armrest(x, path):
    front_row = np.argmin(np.linalg.norm(path - (-.241, .473), axis=1))
    back_row = np.argmin(np.linalg.norm(path - (.250, .640), axis=1))
    front, n1 = arm_mount(x, path, front_row, "Front")
    back, n2 = arm_mount(x, path, back_row, "Rear")
    spring = front + n1 * .107
    crown = spring + (0, .051, .050)
    bend = bezier((spring, spring + .030*n1, crown-(0, .028, 0), crown), 14)
    grip = bezier((crown, crown+(0, .125, .001), back + .092*n2, back), 18)
    tube("Cold-bent armrest", np.vstack(([front], bend, grip[1:])), .0185, 32)


def cheek_outline():
    # The cast cheek follows the top of the pan, then drops to a deep heel
    # under the backrest. The narrow rolled nose picks up the waterfall rail.
    start = (-.335, .478)
    spans = [
        ((-.232, .479), (.032, .445), (.111, .447), 12),
        ((.183, .448), (.199, .466), (.215, .529), 8),
        ((.245, .636), (.290, .831), (.312, .897), 10),
        ((.322, .932), (.358, .923), (.359, .899), 8),
        ((.359, .854), (.302, .483), (.302, .385), 10),
        ((.302, .355), (.311, .344), (.293, .330), 5),
        ((.272, .314), (.254, .300), (.239, .290), 5),
        ((.213, .272), (.182, .314), (.126, .328), 8),
        ((.008, .359), (-.252, .402), (-.333, .419), 10),
        ((-.369, .423), (-.367, .477), start, 10),
    ]
    rows = []
    for b, c, d, count in spans:
        rows.extend(bezier((start, b, c, d), count)[:-1])
        start = d
    return np.array(rows[::-1])  # CCW in YZ


def inset_outline(points, inset):
    edges = np.roll(points, -1, axis=0) - points
    edges /= np.linalg.norm(edges, axis=1)[:, None]
    normals = np.stack((-edges[:, 1], edges[:, 0]), axis=1)
    bisector = normals + np.roll(normals, 1, axis=0)
    return points + inset * bisector / np.sum(bisector * normals, axis=1)[:, None]


def end_cheek(side):
    outline = cheek_outline()
    # Cross-section of a single casting: soft outside radius, proud border,
    # then a real 4 mm recessed side panel. The boss heads seat on that panel.
    section = [(1.138, .0035), (1.139, .0014), (1.142, 0),
               (1.186, 0), (1.189, .0007), (1.191, .002), (1.192, .004),
               (1.192, .009), (1.191, .0105), (1.188, .012), (1.188, .013)]
    rings = [np.column_stack((np.full(len(outline), side*x), inset_outline(outline, inset)))
             for x, inset in section]
    faces = ring_faces(len(section), len(outline))
    if side < 0:
        faces = [tuple(reversed(face)) for face in faces]
    mesh_object("Recessed cast end cheek", np.vstack(rings), faces, MAT["iron"],
                smooth=[True] * (len(faces) - 2) + [False, False])

    # Hot-set rivets on the outer cheek, including the upper and front roll pivots.
    for y, z, r in ((.335, .896, .014), (.303, .729, .0095), (.266, .579, .0095),
                    (.274, .365, .012), (.224, .315, .013), (.106, .413, .0095),
                    (.094, .361, .0095), (-.333, .449, .015)):
        p = (1.18785 * side, y, z)
        axis = (side, 0, 0)
        turned("Cheek rivet seat", p, axis, [(1.16*r, 0), (1.16*r, .0011), (r, .0021)],
               20, MAT["iron"])
        dome = [(.98, .10), (1, .20), (.96, .35), (.82, .55), (.60, .72), (.30, .81)]
        turned("Peened cheek rivet", p, axis, [(s*r, h*r) for s, h in dome],
               20, MAT["steel"])


def outer_rolls():
    for name, y, z, r in (("Front waterfall roll", -.338, .454, .022),
                          ("Backrest top roll", .335, .897, .023)):
        tube(name, [(-1.175, y, z), (1.175, y, z)], r, 48)
        # Short swaged collars at each end enter the cheeks.
        for side in (-1, 1):
            turned(name + " ferrule", (side*1.125, y, z), (side, 0, 0),
                   [(r, 0), (r+.0012, .0015), (r+.0014, .011), (r, .0145)],
                   40, MAT["steel"])
    for x in (-.40, .40):
        turned("Front roll plug weld", (x, -.359, .454), (0, -1, 0),
               [(.007, 0), (.007, .0008), (.0058, .0015)], 18, MAT["iron"])


def under_prism(name, left, right, profile, material, bevel):
    """Extrude a counterclockwise YZ outline between two X planes."""
    count = len(profile)
    verts = [(x, y, z) for x in (left, right) for y, z in profile]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    for i in range(count):
        j = (i + 1) % count
        faces.append((i, j, count + j, count + i))
    mesh_object(name, verts, faces, material, bevel=bevel, segments=2)


def under_cast_section(x, front, rear, wing, web, lip):
    # Each flange curves around into the web like a sand-cast I-section.
    # Both sides of the pedestal have a deep pocket behind the flange lips.
    corners = [
        (-wing, front), (wing, front), (wing, front + lip),
        (web, front + lip), (web, rear - lip), (wing, rear - lip),
        (wing, rear), (-wing, rear), (-wing, rear - lip),
        (-web, rear - lip), (-web, front + lip), (-wing, front + lip),
    ]
    points = []
    for i, (px, py) in enumerate(corners):
        ax, ay = corners[i - 1]
        bx, by = corners[(i + 1) % len(corners)]
        incoming = math.hypot(ax - px, ay - py)
        outgoing = math.hypot(bx - px, by - py)
        concave = i in (3, 4, 9, 10)
        radius = min(.024 if concave else .007, .37 * min(incoming, outgoing))
        ax, ay = px + radius * (ax - px) / incoming, py + radius * (ay - py) / incoming
        bx, by = px + radius * (bx - px) / outgoing, py + radius * (by - py) / outgoing
        for step in range(4):
            t = step / 3
            s = 1 - t
            points.append((x + s*s*ax + 2*s*t*px + t*t*bx,
                           s*s*ay + 2*s*t*py + t*t*by))
    return points


def under_pedestal(name, x):
    # z, front Y, rear Y, flange half-width, web half-width, flange depth.
    # The wing expands in both axes from the foot, through a pinched waist,
    # up into two curved haunches under the runners. The crown follows the pan.
    stations = [
        (.024, -.172, .075, .067, .021, .032),
        (.029, -.170, .074, .065, .020, .030),
        (.039, -.161, .067, .057, .017, .025),
        (.059, -.149, .058, .052, .016, .023),
        (.089, -.140, .051, .049, .015, .022),
        (.128, -.137, .050, .048, .014, .021),
        (.167, -.140, .054, .049, .014, .021),
        (.204, -.149, .063, .054, .015, .022),
        (.240, -.163, .076, .068, .016, .024),
        (.270, -.180, .091, .088, .017, .028),
        (.295, -.199, .105, .115, .018, .033),
        (.314, -.220, .119, .148, .020, .040),
        (.327, -.239, .130, .185, .021, .047),
        (.337, -.253, .137, .226, .023, .053),
    ]
    verts = []
    for z, front, rear, wing, web, lip in stations:
        slope = -.092 * (z - stations[0][0]) / (stations[-1][0] - stations[0][0])
        section = under_cast_section(x, front, rear, wing, web, lip)
        verts.extend((px, y, z + slope * (y + .060)) for px, y in section)
    stride = len(section)
    faces = [tuple(reversed(range(stride)))]
    for level in range(len(stations) - 1):
        low = level * stride
        for i in range(stride):
            j = (i + 1) % stride
            faces.append((low + i, low + j, low + stride + j, low + stride + i))
    faces.append(tuple(range(len(verts) - stride, len(verts))))
    mesh_object(name, verts, faces, MAT["iron"], smooth=True)


def build_underframe():
    for number, x in enumerate((-.88, 0.0, .88), 1):
        name = f"Foot {number:02d}"
        box(name + " | anchor plate", (x, -.050, .0125), (.208, .346, .025),
            MAT["iron"], bevel=.005, segments=3)
        under_pedestal(name + " | flared casting", x)
        for i, dx in enumerate((-.076, .076)):
            for j, y in enumerate((-.192, .092)):
                bolt(name + f" | floor anchor {2*i+j+1}", (x + dx, y, .025),
                     (0, 0, 1), .014, MAT["steel"])

    # Hot-rolled I profiles, with a full-height web and distinct cap flanges.
    rail_profile = [
        (-.033, -.075), (.033, -.075), (.033, -.067), (.0055, -.067),
        (.0055, -.008), (.033, -.008), (.033, 0), (-.033, 0),
        (-.033, -.008), (-.0055, -.008), (-.0055, -.067), (-.033, -.067),
    ]
    for label, y, rail_top, pan_height, direction in (
        ("Front", -.220, .424, .464, -1), ("Rear", .100, .395, .430, 1),
    ):
        under_prism(label + " | rolled longitudinal I beam", -1.175, 1.175,
                    [(y+dy, rail_top+dz) for dy, dz in rail_profile], MAT["iron"], .0014)
        # Cast saddles straddle the upper flange. The gently sloped top lands
        # on the solid stamping margins at the two dividers and the end cheeks.
        rise = pan_height - rail_top
        shoe = [
            (-.043, -.021), (-.033, -.021), (-.033, -.001), (.033, -.001),
            (.033, -.021), (.043, -.021), (.043, .012),
            (.051, rise-.0048), (-.051, rise+.0048), (-.043, .012),
        ]
        for number, x in enumerate((-1.15, -.40, .40, 1.15), 1):
            name = label + f" saddle {number:02d}"
            under_prism(name + " | clamp shoe", x-.023, x+.023,
                        [(y+dy, rail_top+dz) for dy, dz in shoe], MAT["iron"], .0015)
            bolt(name + " | retaining bolt", (x, y+direction*.043, rail_top-.009),
                 (0, direction, 0), .008, MAT["steel"])


def join_parts(name):
    """Retain separately editable assemblies while batching small fasteners for Godot."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in PARTS:
        obj.select_set(True)
    active = PARTS[0]
    bpy.context.view_layer.objects.active = active
    if len(PARTS) > 1:
        bpy.ops.object.join()
    active.name = active.data.name = name
    PARTS.clear()


def verify_geometry():
    bpy.context.view_layer.update()
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    bounds = np.array([tuple(obj.matrix_world @ Vector(corner))
                       for obj in meshes for corner in obj.bound_box])
    low, high = bounds.min(axis=0), bounds.max(axis=0)
    godot_low = np.array([low[0], low[2], -high[1]])
    godot_high = np.array([high[0], high[2], -low[1]])
    triangles = 0
    for obj in meshes:
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        uv_layer = mesh.uv_layers.get("UVMap")
        if uv_layer is None:
            raise ValueError(f"Missing UVMap on {obj.name}")
        uv = np.empty(2 * len(mesh.loops), dtype=np.float32)
        uv_layer.uv.foreach_get("vector", uv)
        loops = np.empty(3 * len(mesh.loop_triangles), dtype=np.int32)
        mesh.loop_triangles.foreach_get("loops", loops)
        tri_uv = uv.reshape(-1, 2)[loops.reshape(-1, 3)]
        a = tri_uv[:, 1] - tri_uv[:, 0]
        b = tri_uv[:, 2] - tri_uv[:, 0]
        areas = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
        if not np.isfinite(areas).all() or np.any(np.abs(areas) < 1e-12):
            raise ValueError(f"Collapsed UV triangle on {obj.name}")
    print(f"C04 Blender XYZ: min={low}, max={high}, dimensions={high - low} m")
    print(f"C04 Godot XYZ: min={godot_low}, max={godot_high}, dimensions={godot_high-godot_low} m")
    print(f"C04: {len(meshes)} mesh assemblies, {triangles:,} triangles")
    assert abs(low[2]) <= .005, "Feet must rest on Z=0"
    assert np.allclose(high-low, (2.40, .72, .92), atol=.03, rtol=0), "Envelope outside tolerance"
    assert 12_000 <= triangles <= 45_000, "Triangle count outside art budget"


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for key, name in (("seat", "C04 | punched gunmetal"), ("iron", "C04 | blackened cast iron"),
                      ("steel", "C04 | rubbed steel")):
        MAT[key] = make_material(key, name)
    path = shell_profile()
    for i, bounds in enumerate(((-1.149, -.419), (-.381, .381), (.419, 1.149)), 1):
        perforated_bay(f"Pressed seat {i}", bounds, path, mirror_u=(i == 3))
    join_parts("C04 | three formed seat bays")
    outer_rolls()
    join_parts("C04 | rolled perimeter")
    for side, label in ((-1, "left"), (1, "right")):
        end_cheek(side)
        join_parts("C04 | " + label + " cast end")
        divider_rib(side*.40, path)
        armrest(side*.40, path)
        join_parts("C04 | " + label + " divider")
    build_underframe()
    join_parts("C04 | pedestal frame")
    verify_geometry()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(filepath=str(OUTPUT), export_format="GLB", export_apply=True,
                                       export_yup=True, export_materials="EXPORT", export_image_format="AUTO")
    if "FINISHED" not in result:
        raise RuntimeError(f"glTF export failed: {result}")


if __name__ == "__main__":
    main()
