"""Build the B2 platform column in Blender 5.2.1, from packed, authored PBR maps."""
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
import numpy as np


HERE = Path(__file__).resolve().parent
TEXTURES = HERE / "textures" / "C02_platform_column"
OUTPUT = HERE.parents[1] / "godot" / "assets" / "b2_props" / "blender" / "C02_platform_column.glb"
MAP_SETS = ("steel", "tile", "concrete", "galvanized", "enamel", "intercom")
MATERIALS = {}
SECTIONS = {}
active = None


def make_material(key):
    mat = bpy.data.materials.new("C02 · " + key)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    shader.location = (60, 80)
    tree.nodes.get("Material Output").location = (420, 80)

    def connect_map(source, channel, socket, y, strength=1.0):
        path = TEXTURES / f"{source}_{channel}.png"
        if not path.is_file():
            raise FileNotFoundError(path)
        img = bpy.data.images.load(str(path), check_existing=True)
        img.colorspace_settings.name = "sRGB" if channel == "albedo" else "Non-Color"
        if not img.packed_file:
            img.pack()
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.location = (-630, y)
        tex.image = img
        tex.extension = "EXTEND" if source in ("enamel", "intercom") else "REPEAT"
        output = tex.outputs["Color"]
        if channel == "normal":
            normal = tree.nodes.new("ShaderNodeNormalMap")
            normal.space = "TANGENT"
            normal.uv_map = "UVMap"
            normal.location = (-250, y)
            normal.inputs["Strength"].default_value = strength
            tree.links.new(output, normal.inputs["Color"])
            output = normal.outputs["Normal"]
        tree.links.new(output, shader.inputs[socket])

    if key in MAP_SETS:
        for i, (channel, socket) in enumerate((
                ("albedo", "Base Color"), ("roughness", "Roughness"),
                ("metallic", "Metallic"), ("normal", "Normal"))):
            connect_map(key, channel, socket, 570 - 300 * i)
        if key in ("tile", "enamel"):
            shader.inputs["Coat Weight"].default_value = .19 if key == "tile" else .24
            shader.inputs["Coat Roughness"].default_value = .22
    else:
        # These linear RGB values are for small fittings and mortar joints.
        color, metallic, roughness = {
            "dark": ((.036, .030, .025), .62, .65),
            "bronze": ((.30, .19, .091), .84, .37),
            "rubber": ((.021, .024, .022), .0, .78),
            "grout": ((.093, .083, .067), .0, .88),
            "indicator": ((.37, .095, .019), .0, .14),
        }[key]
        shader.inputs["Base Color"].default_value = (*color, 1.0)
        shader.inputs["Metallic"].default_value = metallic
        shader.inputs["Roughness"].default_value = roughness
        if key == "indicator":
            shader.inputs["Coat Weight"].default_value = .4
            shader.inputs["Emission Color"].default_value = (.72, .15, .019, 1)
            shader.inputs["Emission Strength"].default_value = .85
        else:
            source = "concrete" if key in ("grout", "rubber") else "steel"
            connect_map(source, "normal", "Normal", -170, .45)
    return mat


class Assembly:
    """Keep each serviceable assembly together, sharing draw surfaces by material."""

    def __init__(self, name):
        self.name = name
        self.points = []
        self.faces = []
        self.uvs = []
        self.slots = []
        self.material_indices = []
        self.smooth = []

    def add(self, name, points, faces, material, uv_function, smooth):
        if material not in self.slots:
            self.slots.append(material)
        slot = self.slots.index(material)
        offset = len(self.points)
        self.points.extend(points)
        for face in faces:
            coords = [points[i] for i in face]
            # Newell's area vector also handles concave outlines and leading
            # collinear points on the pierced metalwork.
            normal = Vector((0, 0, 0))
            for a, b in zip(coords, coords[1:] + coords[:1]):
                normal += (a - coords[0]).cross(b - coords[0])
            if normal.length_squared < 1e-24:
                raise ValueError(f"{name}: zero-area face {face}")
            axis = max(range(3), key=lambda k: abs(normal[k]))
            sign = 1 if normal[axis] >= 0 else -1
            self.uvs.extend(uv_function(point, axis, sign) for point in coords)
            self.faces.append(tuple(offset + i for i in face))
            self.material_indices.append(slot)
            self.smooth.append(smooth)

    def finish(self):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.points, [], self.faces)
        mesh.update()
        for key in self.slots:
            mesh.materials.append(MATERIALS[key])
        mesh.polygons.foreach_set("material_index", self.material_indices)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        uv = mesh.uv_layers.new(name="UVMap")
        uv.uv.foreach_set("vector", np.asarray(self.uvs, dtype=np.float32).ravel())
        # Keep cylinders smooth, nut facets crisp and broad steel/concrete
        # panels flat right up to their highlight-catching edge chamfers.
        mesh.set_sharp_from_angle(angle=math.radians(36))
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        weighted = obj.modifiers.new("Face-weighted corner normals", "WEIGHTED_NORMAL")
        weighted.keep_sharp = True
        triangulate = obj.modifiers.new("Export triangles", "TRIANGULATE")
        triangulate.keep_custom_normals = True
        return obj


def section(name):
    global active
    active = Assembly("C02 · " + name)
    SECTIONS[name] = active


def project(point, axis, sign):
    x, y, z = point
    if axis == 2:
        return x, sign * y
    if axis == 1:
        return -sign * x, z
    return sign * y, z


def world_uv(material):
    period = {"steel": .83, "concrete": 1.71, "galvanized": .49}.get(material, .75)

    def uv(point, axis, sign):
        u, v = project(point, axis, sign)
        # Distinct neighboring faces do not mirror each other's stains.
        return u / period + .373 * axis + .181 * sign, v / period + .137 * axis
    return uv


def shell(name, points, faces, material, bevel=0.0, segments=1, uv=None,
          smooth=True, bevel_axis=None):
    """Orient closed shells, then bevel in metres before projecting the new faces."""
    bm = bmesh.new()
    try:
        verts = [bm.verts.new(co) for co in points]
        for indices in faces:
            bm.faces.new(tuple(verts[i] for i in indices))
        if all(edge.is_manifold for edge in bm.edges):
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.normal_update()
        if bevel:
            # For circular fittings only round their lips; the bore's vertical
            # edges already represent the curvature of the machined surface.
            edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle() > .02
                     and (bevel_axis is None or any(
                         abs(face.normal.dot(bevel_axis)) > .999 for face in e.link_faces))]
            if edges:
                bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segments,
                                affect="EDGES", clamp_overlap=True)
        bm.verts.index_update()
        coords = [v.co.copy() for v in bm.verts]
        polygons = [tuple(v.index for v in face.verts) for face in bm.faces]
        active.add(name, coords, polygons, material, uv or world_uv(material), smooth)
    finally:
        bm.free()


def prism(name, points, faces, material, bevel=0.0, segments=1):
    shell(name, points, faces, material, bevel, segments)


BOX_FACES = ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


def box_points(center, size):
    x, y, z = center
    w, d, h = (s / 2 for s in size)
    return [(x + a * w, y + b * d, z + c * h) for c in (-1, 1)
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def box(name, center, size, material, bevel=0.0, segments=1):
    shell(name, box_points(center, size), BOX_FACES, material, bevel, segments)


def tile_block(name, center, size, variant, side, mirror):
    # Wrap narrow strips of the same glaze sample over the sides at face texel density.
    origin = Vector(center)
    col, row = variant % 4, variant // 4
    depth_axis = 1 if side in ("front", "back") else 0
    width_axis = 1 - depth_axis
    outward = 1 if side in ("right", "back") else -1
    rightward = 1 if side in ("front", "right") else -1

    def atlas(point, axis, sign):
        local = point - origin
        depth = size[depth_axis] / 2 - outward * local[depth_axis]
        width, height = size[width_axis], size[2]
        u = rightward * local[width_axis] / width
        v = local.z / height
        if axis == width_axis:
            u = rightward * sign * (.5 - depth / width)
        elif axis == 2:
            v = sign * (.5 - depth / height)
        if mirror:
            u = -u
        # Inset by half a texel to isolate adjacent cells under bilinear sampling.
        return (col + .5 + u * 255 / 256) / 4, (row + .5 + v * 255 / 256) / 4

    shell(name, box_points(center, size), BOX_FACES, "tile", .0021, 1, atlas)


def cylinder(name, start, end, radius, material, sides=12, bevel=0.0):
    first, last = Vector(start), Vector(end)
    axis = (last - first).normalized()
    across = Vector((1, 0, 0)) if abs(axis.x) < .8 else Vector((0, 1, 0))
    u = (across - axis.dot(across) * axis).normalized()
    v = axis.cross(u)
    ring = [radius * (math.cos(i * math.tau / sides) * u +
                      math.sin(i * math.tau / sides) * v) for i in range(sides)]
    points = [p + direction for p in (first, last) for direction in ring]
    faces = [tuple(reversed(range(sides))), tuple(range(sides, 2 * sides))]
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((i, j, j + sides, i + sides))
    shell(name, points, faces, material, bevel, smooth=sides > 8, bevel_axis=axis)


def panel_faces(name, points_xz, faces, y, material, uv_bounds):
    xmin, xmax, zmin, zmax = uv_bounds

    def panel_uv(point, axis, sign):
        return (point.x - xmin) / (xmax - xmin), (point.z - zmin) / (zmax - zmin)

    active.add(name, [Vector((x, y, z)) for x, z in points_xz],
               faces, material, panel_uv, False)


def panel(name, outline, y, material, uv_bounds=None):
    if uv_bounds is None:
        xs, zs = zip(*outline)
        uv_bounds = min(xs), max(xs), min(zs), max(zs)
    panel_faces(name, outline, [tuple(range(len(outline)))], y, material, uv_bounds)



def build_structure():
    side_names = ("front", "right", "back", "left")

    def facing(side, u, depth, z):
        # Along each face, increasing u runs counterclockwise around the plan.
        return ((u, -depth, z), (depth, u, z),
                (-u, depth, z), (-depth, -u, z))[side]

    def parallel_loops(name, loops, material, bevel=0.0):
        n = len(loops[0])
        faces = [tuple(reversed(range(n)))]
        for level in range(len(loops) - 1):
            for i in range(n):
                j = (i + 1) % n
                a = n * level
                faces.append((a + i, a + j, a + n + j, a + n + i))
        a = n * (len(loops) - 1)
        faces.append(tuple(a + i for i in range(n)))
        return prism(name, [point for loop in loops for point in loop],
                     faces, material, bevel=bevel)

    def casting(name, sections, material):
        # The last ring can turn inward and descend to form a recessed top.
        loops = []
        for z, half, corner in sections:
            along = half - corner
            loops.append([facing(side, u, half, z) for side in range(4)
                          for u in (-along, along)])
        return parallel_loops(name, loops, material)

    def cheek(name, side, u, width, profile, material, bevel=0.0):
        return parallel_loops(name, [
            [facing(side, u + edge, d, z) for d, z in profile]
            for edge in (-width / 2, width / 2)], material, bevel)

    section("Base")
    casting("Clipped anchor footplate", (
        (0.000, .693, .105), (.006, .700, .108),
        (.045, .700, .108), (.054, .691, .104)), "steel")
    casting("Tapered casting and rolled skirt lip", (
        (.052, .606, .088), (.061, .607, .088),
        (.075, .592, .082), (.360, .552, .074),
        (.372, .552, .074), (.382, .564, .078),
        (.398, .568, .080), (.414, .566, .079),
        (.420, .558, .077)), "steel")

    for s, side in enumerate(side_names):
        for i, u in enumerate((-.451, 0.0, .451)):
            name = f"{side} gusset {i + 1}"
            cheek(name, s, u, .024,
                  ((.585, .058), (.671, .058), (.671, .086),
                   (.566, .366), (.549, .366)), "steel", .002)
            # Rolled weld toes extend either side of the upright at floor level.
            cheek(name + " base weld", s, u, .037,
                  ((.584, .053), (.674, .053), (.671, .061),
                   (.584, .068)), "steel", .0012)

        for i, u in enumerate((-.549, -.215, .215, .549)):
            prefix = f"{side} anchor {i + 1}"
            def anchor_level(z):
                return facing(s, u, .639, z)
            x, y, _ = anchor_level(0)
            rings = [[(x + r * math.cos(k * math.tau / 16),
                       y + r * math.sin(k * math.tau / 16), z) for k in range(16)]
                     for r, z in ((.033, .053), (.035, .0545),
                                  (.035, .0615), (.033, .063))]
            parallel_loops(prefix + " rolled bearing washer", rings, "steel")
            cylinder(prefix + " hexagonal nut", anchor_level(.063),
                     anchor_level(.087), .024, "steel", 6, .0018)
            cylinder(prefix + " stud end", anchor_level(.0868),
                     anchor_level(.094), .012, "galvanized", 12)

        for u in (-.363, .363):
            for z in (.120, .321):
                depth = .592 - (z - .075) * (.040 / .285)
                cylinder(f"{side} skirt retainer", facing(s, u, depth - .001, z),
                         facing(s, u, depth + .006, z), .014, "steel", 8, .0015)

    section("Tile shaft")
    casting("Grout and bedding behind ceramic facing", (
        (.412, .532, .075), (2.561, .532, .075)), "grout")
    # The original glazed pilaster uses narrow upright tiles in a stack bond.
    columns, courses = 8, 10
    width, bottom, top = .918, .421, 2.543
    pitch, rise = width / columns, (top - bottom) / courses
    tile_rng = np.random.default_rng(0xC02)
    for s, side in enumerate(side_names):
        for row in range(courses):
            for col, sample in enumerate(tile_rng.permutation(columns)):
                u = -width / 2 + (col + .5) * pitch
                z = bottom + (row + .5) * rise
                variant = 4 * (row * 4 // courses) + sample % 4
                size = (pitch - .0040, .015, rise - .0047)
                if s % 2:
                    size = (size[1], size[0], size[2])
                tile_block(f"{side} tile {row + 1:02d}.{col + 1:02d}",
                           facing(s, u, .5325, z), size, variant, side, mirror=sample >= 4)

    # One bent, solid corner angle per arris, with a returned flange on each face.
    angle = ((.434, .547), (.469, .547), (.547, .469), (.547, .434),
             (.529, .434), (.529, .459), (.459, .529), (.434, .529))
    for sx, sy in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        loops = [[(sx * x, sy * y, z) for x, y in angle] for z in (.413, 2.555)]
        parallel_loops(f"Folded corner angle {sx} {sy}", loops, "steel", .0017)
    for s, side in enumerate(side_names):
        for u in (-.449, .449):
            for z in (.516, .969, 1.424, 1.878, 2.369):
                rings = [[facing(s, u + r * math.cos(k * math.tau / 10),
                                 d, z + r * math.sin(k * math.tau / 10))
                          for k in range(10)] for r, d in (
                              (.0088, .546), (.0092, .549),
                              (.0068, .5525), (.0023, .554))]
                parallel_loops(f"{side} domed angle rivet", rings, "steel")
    casting("Rolled separator strap", (
        (2.542, .550, .075), (2.547, .559, .078),
        (2.589, .559, .078), (2.595, .552, .077)), "steel")
    for s, side in enumerate(side_names):
        for u in (-.420, .420):
            cylinder(f"{side} clamp stud", facing(s, u, .558, 2.568),
                     facing(s, u, .565, 2.568), .010, "steel", 8, .0015)

    section("Capital and concrete")
    # Cast the counterbores into the shaft surface. Each plank-sized face cell
    # has a sixteen-sided border around a funnel, a bore wall and a blind back.
    half, span = .532, .454
    z_edges = (2.548, 2.98, 3.46, 3.903)
    verts, faces, vertices_by_position, tie_centers = [], [], {}, []

    def index(point):
        key = tuple(round(c, 7) for c in point)
        if key not in vertices_by_position:
            vertices_by_position[key] = len(verts)
            verts.append(point)
        return vertices_by_position[key]

    def bridge(a, b):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            faces.append((a[i], a[j], b[j], b[i]))

    # Clockwise/counterclockwise positions agree across adjoining cell boundaries.
    border = ((1, 0), (1, .5), (1, 1), (.5, 1),
              (0, 1), (-.5, 1), (-1, 1), (-1, .5),
              (-1, 0), (-1, -.5), (-1, -1), (-.5, -1),
              (0, -1), (.5, -1), (1, -1), (1, -.5))
    for s in range(4):
        for row, (lo, hi) in enumerate(zip(z_edges, z_edges[1:])):
            for col, (left, right) in enumerate(((-span, 0), (0, span))):
                mid_u, mid_z = (left + right) / 2, (lo + hi) / 2
                rim = [index(facing(s, mid_u + x * (right - left) / 2,
                                    half, mid_z + y * (hi - lo) / 2))
                       for x, y in border]
                # The shuttering panels set out two plumb lines of form ties.
                u = mid_u + (.029 if col == 0 else .003) + .006 * math.sin(s + row)
                z = mid_z + (.040 if row == 1 else -.016) + .006 * math.sin(col + s)
                radius = .014 + .0017 * math.sin(s + 2 * row + col)
                for scale, inset in ((1.0, 0), (.76, .004), (.66, .020)):
                    inner = [index(facing(s, u + radius * scale * math.cos(i * math.tau / 16),
                                          half - inset, z + radius * scale * math.sin(i * math.tau / 16)))
                             for i in range(16)]
                    bridge(rim, inner)
                    rim = inner
                faces.append(tuple(rim))
                tie_centers.append((s, u, z, radius))
            for quarter in range(4):
                a = lo + (hi - lo) * quarter / 4
                b = lo + (hi - lo) * (quarter + 1) / 4
                other = (s + 1) % 4
                faces.append(tuple(index(p) for p in (
                    facing(s, span, half, a), facing(other, -span, half, a),
                    facing(other, -span, half, b), facing(s, span, half, b))))

    for z in (z_edges[0], z_edges[-1]):
        center = index((0, 0, z))
        outline = [index(facing(s, -span + span * i / 4, half, z))
                   for s in range(4) for i in range(9)]
        for i, v in enumerate(outline):
            faces.append((center, v, outline[(i + 1) % len(outline)]))
    prism("Board-formed shaft with recessed form-tie pockets", verts, faces, "concrete")
    for s, u, z, radius in tie_centers:
        cylinder("Form-tie sleeve inside bore", facing(s, u, half - .021, z),
                 facing(s, u, half - .0185, z), radius * .61, "dark", 12)

    for s, side in enumerate(side_names):
        for i, u in enumerate((-.323, .323)):
            cheek(f"{side} cast corbel {i + 1}", s, u, .157,
                  ((.514, 3.538), (.546, 3.538), (.644, 3.755),
                   (.659, 3.780), (.659, 3.858), (.514, 3.863)),
                  "concrete", .009)
    casting("Capital with drip reveal and sunken beam seat", (
        (3.849, .568, .079), (3.862, .644, .100), (3.881, .665, .104),
        (3.898, .666, .103), (3.900, .651, .099), (3.913, .651, .099),
        (3.916, .683, .108), (3.936, .700, .113), (4.169, .700, .113),
        (4.200, .678, .103), (4.200, .468, .031), (4.191, .459, .028),
        (4.111, .459, .028), (4.104, .452, .025)), "concrete")


def build_fixtures():
    # Profiles are measured in metres. A front profile travels from the wall toward -Y.
    def rounded(x, z, width, height, radius):
        corners = (
            (x + width / 2 - radius, z - height / 2 + radius, -90),
            (x + width / 2 - radius, z + height / 2 - radius, 0),
            (x - width / 2 + radius, z + height / 2 - radius, 90),
            (x - width / 2 + radius, z - height / 2 + radius, 180),
        )
        outline = []
        for cx, cz, start in corners:
            for step in range(5):
                angle = math.radians(start + 22.5 * step)
                outline.append((cx + radius * math.cos(angle), cz + radius * math.sin(angle)))
        return outline

    def loft(name, rings, material, annular=False, fan_terminal=False):
        count = len(rings[0])
        verts = [point for ring in rings for point in ring]
        faces = []
        bands = len(rings) if annular else len(rings) - 1
        for i in range(bands):
            a = i * count
            b = ((i + 1) % len(rings)) * count
            for j in range(count):
                k = (j + 1) % count
                faces.append((a + j, a + k, b + k, b + j))
        if not annular:
            faces.append(tuple(reversed(range(count))))
            end = len(verts) - count
            if fan_terminal:
                # The broached hex has a midpoint on each flat. Tessellating its
                # cap as an ngon can yield zero-area triangles on those flats.
                center_index = len(verts)
                verts.append(tuple(sum(axis) / count for axis in zip(*rings[-1])))
                faces.extend((end + j, end + (j + 1) % count, center_index)
                             for j in range(count))
            else:
                faces.append(tuple(range(end, end + count)))
        prism(name, verts, faces, material)

    def pressing(name, x, z, layers, material, annular=False):
        rings = [[(px, y, pz) for px, pz in rounded(x, z, w, h, r)]
                 for y, w, h, r in layers]
        loft(name, rings, material, annular)

    def spun(name, x, z, layers, material, sides=32, annular=False):
        ring = [(math.cos(math.tau * j / sides), math.sin(math.tau * j / sides))
                for j in range(sides)]
        rings = [[(x + r * dx, y, z + r * dz) for dx, dz in ring] for r, y in layers]
        loft(name, rings, material, annular)

    def security_screw(x, z, y, radius, material):
        # Captive, shallow-domed heads with a punched hex socket and recessed floor.
        rings = []
        for scale, offset, hexagonal in ((1, 0, False), (.93, .17, False),
                                         (.70, .29, False), (.36, .29, True),
                                         (.36, .05, True)):
            ring = []
            for i in range(12):
                angle = math.tau * i / 12
                length = radius * scale
                if hexagonal and i % 2:
                    length *= math.cos(math.pi / 6)
                ring.append((x + length * math.cos(angle), y - radius * offset,
                             z + length * math.sin(angle)))
            rings.append(ring)
        loft("Recessed drive / tamper screw", rings, material, fan_terminal=True)
        cylinder("Black socket floor", (x, y - .0001, z),
                 (x, y - radius * .055, z), radius * .349, "dark", 6)

    section("Station plaque")
    zc = 2.335
    pressing("Enamel plate / isolation gasket", 0, zc,
             [(-.536, .826, .343, .027), (-.548, .854, .361, .030),
              (-.556, .854, .361, .030)], "rubber")
    pressing("Rolled steel / returned bezel", 0, zc,
             [(-.554, .845, .355, .028), (-.558, .859, .366, .030),
              (-.571, .860, .370, .030), (-.578, .857, .368, .029),
              (-.582, .851, .364, .027), (-.583, .843, .358, .025),
              (-.582, .839, .355, .024), (-.579, .817, .342, .018),
              (-.577, .8112, .338, .016), (-.554, .8112, .338, .016)],
             "steel", annular=True)
    # Thin, visible brass reveal is formed from a folded strip around the enamel.
    pressing("Enamel plate / brass reveal", 0, zc,
             [(-.5784, .8190, .3440, .020), (-.5794, .8190, .3440, .020),
              (-.5794, .8140, .3400, .017), (-.5784, .8140, .3400, .017)],
             "bronze", annular=True)
    plaque_w, plaque_h = .8112, .338
    panel("Fired station enamel", rounded(0, zc, plaque_w + .0004, plaque_h + .0004, .016),
          -.5773, "enamel", (-plaque_w / 2, plaque_w / 2, zc - plaque_h / 2,
                              zc + plaque_h / 2))
    for u in (.045, .955):
        for v in (.105, .895):
            x, z = (u - .5) * plaque_w, zc + (v - .5) * plaque_h
            cylinder("Plaque / fiber washer", (x, -.576, z), (x, -.5795, z),
                     .0117, "dark", 18)
            security_screw(x, z, -.5795, .0086, "bronze")

    section("Emergency intercom")
    cx, cz = .220, 1.465
    w, h, y_face = .258, .400, -.611
    pressing("Flush intercom / cast housing", cx, cz,
             [(-.530, .262, .407, .020), (-.553, .282, .421, .024),
              (-.590, .282, .423, .024), (-.599, .276, .416, .020)], "steel")
    pressing("Intercom / grommet", cx, cz,
             [(-.598, .277, .417, .020), (-.603, .277, .417, .020)], "rubber")
    pressing("Intercom / rolled face and drip lip", cx, cz,
             [(-.602, .277, .422, .020), (-.606, .279, .430, .021),
              (-.614, .274, .424, .019), (-.616, .268, .417, .017),
              (-.615, .263, .409, .016), (y_face, w, h, .014),
              (-.602, w, h, .014)], "galvanized", annular=True)
    xmin, xmax = cx - w / 2, cx + w / 2
    zmin, zmax = cz - h / 2, cz + h / 2
    chart = (xmin, xmax, zmin, zmax)
    outline = rounded(cx, cz, w, h, .014)
    # The grille is punched through the face sheet. Its islands and webs share the
    # same UV rectangle as the lettering, including across the perimeter of the patch.
    pitch, rows, cols = .010, 9, 9
    gz = zmin + .40 * h
    gx0, gx1 = cx - pitch * cols / 2, cx + pitch * cols / 2
    gz0, gz1 = gz - pitch * rows / 2, gz + pitch * rows / 2
    bottom = [(x, z) for x, z in outline if z < gz0]
    top = [(x, z) for x, z in outline if z > gz1]
    # Follow the source outline in its CCW order; split each rounded end at side tangents.
    bottom_right = [p for p in bottom if p[0] >= cx]
    bottom_left = [p for p in bottom if p[0] < cx]
    panel("Brushed face / lower legend", bottom_right + [(xmax, gz0), (xmin, gz0)] + bottom_left,
          y_face, "intercom", chart)
    panel("Brushed face / controls", [(xmax, gz1)] + top + [(xmin, gz1)],
          y_face, "intercom", chart)
    for a, b in ((xmin, gx0), (gx1, xmax)):
        panel("Brushed face / cheek", [(a, gz0), (b, gz0), (b, gz1), (a, gz1)],
              y_face, "intercom", chart)
    sheet_points, sheet_faces = [], []
    bore_points, bore_faces = [], []
    # Corner rays keep the outer loop square while the eight-sided bore stays circular
    # at game distance (each opening is only 6.3 mm wide).
    ray = [(math.cos(math.tau * j / 8), math.sin(math.tau * j / 8)) for j in range(8)]
    for row in range(rows):
        for col in range(cols):
            x = gx0 + pitch * (col + .5)
            z = gz0 + pitch * (row + .5)
            if (x - cx) ** 2 + (z - gz) ** 2 > .041 ** 2:
                i = len(sheet_points)
                sheet_points.extend((x + sx * pitch / 2, z + sz * pitch / 2)
                                    for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
                sheet_faces.append((i, i + 1, i + 2, i + 3))
                continue
            inner = [(x + dx * .00315, z + dz * .00315) for dx, dz in ray]
            outer = [(x + dx * pitch / (2 * max(abs(dx), abs(dz))),
                      z + dz * pitch / (2 * max(abs(dx), abs(dz)))) for dx, dz in ray]
            n = len(ray)
            i, b = len(sheet_points), len(bore_points)
            sheet_points.extend(outer + inner)
            bore_points.extend((px, py, pz) for py in (y_face, y_face + .0023)
                               for px, pz in inner)
            for j in range(n):
                k = (j + 1) % n
                sheet_faces.append((i + j, i + k, i + n + k, i + n + j))
                bore_faces.append((b + j, b + k, b + n + k, b + n + j))
    panel_faces("Brushed steel / perforated speaker face", sheet_points, sheet_faces,
                y_face, "intercom", chart)
    prism("Punched hole walls", bore_points, bore_faces, "dark")
    box("Acoustic cloth behind holes", (cx, y_face + .007, gz),
        (.103, .002, .103), "rubber", .0006)
    lens_z = zmin + .80 * h
    spun("Lamp / black sealing ring", cx, lens_z, [(.026, y_face + .001), (.026, -.614),
         (.024, -.618), (.020, -.618), (.020, y_face + .001)], "rubber", annular=True)
    spun("Lamp / spun brass ferrule", cx, lens_z, [(.0245, -.613), (.0244, -.616),
         (.022, -.6185), (.019, -.6185), (.018, -.616), (.018, -.613)], "bronze",
         annular=True)
    spun("Lamp / convex amber pilot", cx, lens_z, [(.0195, -.615), (.019, -.6178),
         (.016, -.6205), (.010, -.6227), (.004, -.6235)], "indicator")
    call_z = zmin + .60 * h
    spun("Emergency call / stainless finger guard", cx, call_z,
         [(.030, y_face + .001), (.0295, -.6165), (.027, -.6200), (.0235, -.621),
          (.0205, -.6195), (.0188, -.615), (.0188, y_face + .001)],
         "galvanized", sides=36, annular=True)
    spun("Emergency call / depressed switch skirt", cx, call_z,
         [(.0188, y_face + .001), (.0188, -.614), (.016, -.6145), (.016, y_face + .001)],
         "rubber", annular=True)
    spun("Emergency call / inset plunger", cx, call_z,
         [(.0163, y_face + .001), (.0163, -.614), (.015, -.616), (.012, -.6168)], "steel")
    for u in (.070, .930):
        for v in (.047, .953):
            security_screw(xmin + u * w, zmin + v * h, y_face - .0001, .0064, "galvanized")

    section("Conduit")
    # Local (t, d) axes follow the tangent and outward normal of the 45 degree arris.
    unit = 1 / math.sqrt(2)
    def corner_point(t, d, z):
        return (.505 + (t + d) * unit, -.505 + (t - d) * unit, z)

    def pipe_path(path, radius):
        rings = []
        for i, (d, z) in enumerate(path):
            a = path[max(0, i - 1)]
            b = path[min(len(path) - 1, i + 1)]
            dd, dz = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dd, dz)
            ring = []
            for j in range(16):
                angle = math.tau * j / 16
                offset = -radius * math.sin(angle) / length
                ring.append(corner_point(radius * math.cos(angle), d + dz * offset,
                                         z - dd * offset))
            rings.append(ring)
        loft("Rigid conduit / bent galvanized tube", rings, "galvanized")

    axis, bend = .053, .058
    low, high = .423, 3.459
    path = [(-.045, low)]
    for step in range(11):
        angle = math.pi / 2 * (1 - step / 10)
        path.append((axis - bend + bend * math.cos(angle), low + bend - bend * math.sin(angle)))
    for step in range(11):
        angle = math.pi / 2 * step / 10
        path.append((axis - bend + bend * math.cos(angle), high + bend * math.sin(angle)))
    path.append((-.045, high + bend))
    pipe_path(path, .0215)
    cylinder("Upper elbow / wall escutcheon", corner_point(0, -.019, high + bend),
             corner_point(0, -.012, high + bend), .033, "steel", 24)

    def union(z, radius, height, mat, sides=16):
        cylinder("Conduit / compression fitting", corner_point(0, axis, z - height / 2),
                 corner_point(0, axis, z + height / 2), radius, mat, sides)
    for z in (.492, .811, .997, 1.902, 2.665, 3.432):
        union(z, .0268, .034, "steel")
        union(z + .006, .0305, .015, "galvanized", 8)
        union(z - .014, .0281, .005, "bronze")

    def saddle(z, wall_d):
        # Bent sheet with two anchored ears and a semicircular pipe strap.
        rad = .024
        curve = [(-.050, wall_d), (-rad - .004, wall_d), (-rad, wall_d + .004)]
        for i in range(13):
            angle = math.pi * (1 - i / 12)
            curve.append((rad * math.cos(angle), axis + rad * math.sin(angle)))
        curve += [(rad, wall_d + .004), (rad + .004, wall_d), (.050, wall_d)]
        rings = []
        for i, (t, d) in enumerate(curve):
            a, b = curve[max(0, i - 1)], curve[min(len(curve) - 1, i + 1)]
            dt, dd = b[0] - a[0], b[1] - a[1]
            mag = math.hypot(dt, dd)
            nt, nd = -dd / mag * .0016, dt / mag * .0016
            rings.append([corner_point(t + s * nt, d + s * nd, z + v * .010)
                          for s, v in ((-1, -1), (-1, 1), (1, 1), (1, -1))])
        loft("Conduit / two-ear saddle", rings, "steel")
        for t in (-.040, .040):
            cylinder("Saddle / washer", corner_point(t, wall_d, z),
                     corner_point(t, wall_d + .0037, z), .0080, "galvanized", 12)
            cylinder("Saddle / hex fastener", corner_point(t, wall_d + .0037, z),
                     corner_point(t, wall_d + .0080, z), .0061, "steel", 6)
    for z in (.599, 1.150, 1.743, 2.372, 2.845, 3.347):
        saddle(z, .006 if z < 2.55 else -.0154)

    def cast_cover(name, layers, mat):
        rings = [[corner_point(t, d, z) for t, z in rounded(0, .904, w, h, r)]
                 for d, w, h, r in layers]
        loft(name, rings, mat)
    cast_cover("Conduit / cast inspection body",
               [(.004, .072, .144, .019), (.021, .091, .166, .025),
                (.077, .094, .166, .026), (.081, .091, .161, .025)], "steel")
    cast_cover("Inspection body / rubber seal", [(.080, .091, .156, .024),
               (.084, .091, .156, .024)], "rubber")
    cast_cover("Inspection body / removable lid", [(.083, .092, .159, .025),
               (.088, .092, .159, .025), (.094, .082, .151, .021)], "galvanized")
    for t in (-.026, .026):
        for z in (.851, .957):
            cylinder("Inspection cover / cap screw", corner_point(t, .093, z),
                     corner_point(t, .097, z), .0068, "steel", 8)


def validate_geometry(objects):
    """Measure evaluated geometry, including the triangulation used for export."""
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    lower = np.full(3, np.inf)
    upper = np.full(3, -np.inf)
    total = 0
    for obj in objects:
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
        try:
            mesh.calc_loop_triangles()
            tri_count = len(mesh.loop_triangles)
            xyz = np.empty(3 * len(mesh.vertices), dtype=np.float32)
            mesh.vertices.foreach_get("co", xyz)
            matrix = np.asarray(evaluated.matrix_world, dtype=float)
            xyz = xyz.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]
            lower = np.minimum(lower, xyz.min(axis=0))
            upper = np.maximum(upper, xyz.max(axis=0))

            # Verify each exported triangle retained actual texture coverage.
            layer = mesh.uv_layers["UVMap"]
            uv = np.empty(2 * len(mesh.loops), dtype=np.float32)
            layer.uv.foreach_get("vector", uv)
            indices = np.empty(3 * tri_count, dtype=np.int32)
            mesh.loop_triangles.foreach_get("loops", indices)
            coords = uv.reshape(-1, 2)[indices.reshape(-1, 3)].astype(float)
            a, b = coords[:, 1] - coords[:, 0], coords[:, 2] - coords[:, 0]
            signed_area2 = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
            if not np.isfinite(coords).all() or np.any(np.abs(signed_area2) < 1e-14):
                raise ValueError(f"{obj.name}: non-finite or collapsed triangle UVs")
            total += tri_count
            print(f"  {obj.name}: {tri_count:,} triangles")
        finally:
            evaluated.to_mesh_clear()

    godot_low = np.array([lower[0], lower[2], -upper[1]])
    godot_high = np.array([upper[0], upper[2], -lower[1]])
    print(f"Blender XYZ [m]: {lower.round(5)} .. {upper.round(5)}; "
          f"dimensions {(upper - lower).round(5)}")
    print(f"Godot XYZ [m]: {godot_low.round(5)} .. {godot_high.round(5)}; "
          f"dimensions {(godot_high - godot_low).round(5)}; {total:,} triangles")
    assert abs(lower[2]) <= .005, "Footplate must sit on the platform"
    assert np.allclose(upper - lower, (1.4, 1.4, 4.2), atol=.03, rtol=0), "Column envelope"
    assert 12000 <= total <= 45000, f"C02 budget exceeded or under-detailed: {total}"


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for key in (*MAP_SETS, "dark", "bronze", "rubber", "grout", "indicator"):
        MATERIALS[key] = make_material(key)
    build_structure()
    build_fixtures()
    root = bpy.data.objects.new("C02_platform_column", None)
    bpy.context.collection.objects.link(root)
    objects = [assembly.finish() for assembly in SECTIONS.values()]
    for obj in objects:
        obj.parent = root
    validate_geometry(objects)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT), export_format="GLB", export_apply=True,
        export_yup=True, export_materials="EXPORT", export_image_format="AUTO",
        export_tangents=True)
    if "FINISHED" not in result or not OUTPUT.is_file():
        raise RuntimeError(f"Export failed: {OUTPUT} ({result})")
    print(f"Wrote {OUTPUT} ({OUTPUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
