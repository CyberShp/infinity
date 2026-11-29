"""Build C11, the B2 platform duty booth. Units are metres; the service face is -Y.

Generate the sibling PNGs first. From Blender 5.2.1 use
    blender --background --python-exit-code 1 --python build_C11_station_kiosk.py
For a read-only geometry check in system Python use
    python3 build_C11_station_kiosk.py --check-geometry
"""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import math
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
TEXTURES = HERE / "textures" / "C11_station_kiosk"
TARGET = HERE.parents[1] / "godot/assets/b2_props/active/C11_station_kiosk.glb"
TEXTURED = ("paint", "steel", "concrete", "glass", "plaque", "dial")
TILE = {"paint": .91, "steel": .42, "concrete": .75}
# Linear RGB, roughness and metalness for small hardware finishes.
FINISHES = {
    "dark": ((.044, .054, .059), .52, .71),
    "rubber": ((.018, .021, .021), .81, .0),
    "brass": ((.29, .202, .091), .42, .82),
    "enamel": ((.43, .46, .398), .45, .10),
    "screen": ((.011, .028, .025), .17, .03),
    "red": ((.36, .045, .023), .32, .04),
    "amber": ((.55, .279, .036), .30, .04),
    "green": ((.048, .25, .147), .32, .04),
}
FACE_AREA_MIN = 1e-11


@dataclass
class Part:
    name: str
    material: str
    vertices: np.ndarray
    faces: list
    uvs: list
    smooth: list


parts = []


def mesh(name, verts, faces, mat, uvs=None, smooth=None):
    """Reject degenerate faces before projecting or validating their loop UVs."""
    if mat not in TEXTURED and mat not in FINISHES:
        raise ValueError(f"{name}: unknown material {mat}")
    xyz = np.asarray(verts, dtype=np.float32)
    if xyz.ndim != 2 or xyz.shape[1] != 3 or not np.isfinite(xyz).all():
        raise ValueError(f"{name}: invalid vertices")
    faces = [tuple(face) for face in faces]
    face_uv = [None] * len(faces)
    if smooth is None:
        smooth = [False] * len(faces)
    if len(smooth) != len(faces) or (uvs is not None and len(uvs) != len(faces)):
        raise ValueError(f"{name}: face attributes do not match topology")
    # Group by corner count to test cross products on the exact float32 mesh
    # Blender receives. Subtract the origin in double precision for tiny bevels.
    by_size = {}
    for i, face in enumerate(faces):
        by_size.setdefault(len(face), []).append(i)
    for size, ids in by_size.items():
        if size < 3:
            raise ValueError(f"{name}: polygon with fewer than three corners")
        indices = np.asarray([faces[i] for i in ids], dtype=np.int32)
        if indices.min() < 0 or indices.max() >= len(xyz):
            raise ValueError(f"{name}: invalid face index")
        coords = xyz[indices].astype(float)
        rel = coords - coords[:, :1]
        normal = np.cross(rel[:, 1:-1], rel[:, 2:]).sum(axis=1)
        keep = np.linalg.norm(normal, axis=1) > 2 * FACE_AREA_MIN
        if not keep.any():
            continue
        ids = np.asarray(ids)[keep]
        if uvs is None:
            # Each dominant-axis projection preserves area and faces the viewer.
            coords, normal = coords[keep], normal[keep]
            major = np.argmax(np.abs(normal), axis=1)
            uv = np.empty((len(ids), size, 2))
            for axis, u, v, orientation in ((0, 1, 2, 1), (1, 0, 2, -1), (2, 0, 1, 1)):
                rows = major == axis
                uv[rows, :, 0] = coords[rows, :, u] * (orientation * np.sign(normal[rows, axis, None]))
                uv[rows, :, 1] = coords[rows, :, v]
            uv /= TILE.get(mat, 1.0)
        else:
            uv = np.asarray([uvs[i] for i in ids])
        if uv.shape != (len(ids), size, 2):
            raise ValueError(f"{name}: incomplete UVs")
        uv = uv.astype(np.float32)
        rel = uv.astype(float) - uv[:, :1]
        uv_area = (rel[:, 1:-1, 0] * rel[:, 2:, 1] - rel[:, 1:-1, 1] * rel[:, 2:, 0]).sum(axis=1)
        if not np.isfinite(uv).all() or (np.abs(uv_area) < 1e-15).any():
            raise ValueError(f"{name}: collapsed or non-finite UVs")
        for i, row in zip(ids, uv):
            face_uv[i] = row
    kept = [i for i, row in enumerate(face_uv) if row is not None]
    if not kept:
        raise ValueError(f"{name}: no measurable polygon")
    parts.append(Part(name, mat, xyz, [faces[i] for i in kept],
                      [face_uv[i] for i in kept], [smooth[i] for i in kept]))


def quad(name, corners, mat, uvs=None):
    if uvs is None:
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    mesh(name, corners, [(0, 1, 2, 3)], mat, [uvs])


def unit(vector):
    vector = np.asarray(vector, dtype=float)
    norm = np.linalg.norm(vector)
    if norm < 1e-12:
        raise ValueError("Cannot normalize a zero-length direction")
    return vector / norm


@lru_cache(maxsize=256)
def box_geometry(size, radius, segments):
    """Exact extents, with tangent flats, quarter-cylinder edges and octant corners."""
    half = np.asarray(size) / 2
    if min(half) <= 0 or segments < 1:
        raise ValueError(f"Invalid box dimensions {size} or bevel segments {segments}")
    radius = min(radius, .99 * min(half))
    core = half - radius
    verts, faces, rounded, lookup = [], [], [], {}

    def vertex(sign, direction):
        divisor = math.gcd(*direction)
        key = (*sign, *(d // divisor for d in direction)) if radius else tuple(sign)
        if key not in lookup:
            lookup[key] = len(verts)
            verts.append(np.asarray(sign) * (core + radius * unit(direction)))
        return lookup[key]

    def polygon(indices, curved=False):
        a, b, c = (verts[i] for i in indices[:3])
        if np.dot(np.cross(b-a, c-a), a) < 0:
            indices = indices[::-1]
        faces.append(indices)
        rounded.append(curved and segments > 1)

    axes = np.identity(3, dtype=int)
    for axis in range(3):
        b, c = (axis+1) % 3, (axis+2) % 3
        for side in (-1, 1):
            sign = [side] * 3
            panel = []
            for sign[b], sign[c] in ((-1,-1), (1,-1), (1,1), (-1,1)):
                panel.append(vertex(sign, axes[axis]))
            polygon(panel)
        if not radius:
            continue
        for sb, sc in product((-1, 1), repeat=2):
            sign = [1, 1, 1]
            sign[b], sign[c] = sb, sc
            pairs = []
            for j in range(segments+1):
                direction = axes[b]*(segments-j) + axes[c]*j
                pair = []
                for sign[axis] in (-1, 1):
                    pair.append(vertex(sign, direction))
                pairs.append(pair)
            for lo, hi in zip(pairs, pairs[1:]):
                polygon([lo[0], lo[1], hi[1], hi[0]], True)
    if radius:
        for sign in product((-1, 1), repeat=3):
            def corner(i, j):
                return vertex(sign, (i, j, segments-i-j))
            for i in range(segments):
                for j in range(segments-i):
                    polygon([corner(i,j), corner(i+1,j), corner(i,j+1)], True)
                    if i+j+1 < segments:
                        polygon([corner(i+1,j), corner(i+1,j+1), corner(i,j+1)], True)
    return np.asarray(verts), faces, rounded


def box(name, center, size, mat, bevel=0.0, segments=2, rotation=None):
    xyz, faces, smooth = box_geometry(tuple(size), bevel, segments)
    if rotation is not None:
        sx, sy, sz = np.sin(rotation)
        cx, cy, cz = np.cos(rotation)
        rotate = ((cy*cz, sx*sy*cz-cx*sz, cx*sy*cz+sx*sz),
                  (cy*sz, sx*sy*sz+cx*cz, cx*sy*sz-sx*cz), (-sy, sx*cy, cx*cy))
        xyz = xyz @ np.transpose(rotate)
    mesh(name, xyz + center, faces, mat, smooth=smooth)


def radial_basis(axis):
    reference = (0, 0, 1) if abs(axis[2]) < .85 else (0, 1, 0)
    u = unit(np.cross(reference, axis))
    return u, np.cross(axis, u)


def swept_surface(name, rings, distances, radii, sides, mat, smooth, closed=False):
    """Join sampled rings with cylindrical UVs; poles are single shared vertices."""
    verts, indices, faces, uvs, shading = [], [], [], [], []
    for row in rings:
        indices.append(list(range(len(verts), len(verts)+len(row))))
        verts.extend(row)
    scale = TILE.get(mat, 1.0)
    for k in range(len(distances)-1):
        following = (k+1) % len(rings)
        lo, hi = indices[k], indices[following]
        v0, v1 = distances[k]/scale, distances[k+1]/scale
        # Each shared ring has the same UVs on both adjoining strips, including
        # the rapidly flaring mouth of each PA horn. Keep the unwrap seam at j=0.
        lo_step = math.tau * radii[k] / (sides*scale)
        hi_step = math.tau * radii[following] / (sides*scale)
        for j in range(sides):
            n = (j+1) % sides
            bottom = ((j*lo_step, v0), ((j+1)*lo_step, v0))
            top = (((j+1)*hi_step, v1), (j*hi_step, v1))
            if len(lo) == 1:
                face, uv = (lo[0], hi[n], hi[j]), (((j+.5)*hi_step, v0), *top)
            elif len(hi) == 1:
                face, uv = (lo[j], lo[n], hi[0]), (*bottom, ((j+.5)*lo_step, v1))
            else:
                face = (lo[j], lo[n], hi[n], hi[j])
                uv = (*bottom, *top)
            faces.append(face)
            uvs.append(uv)
            shading.append(smooth[k])
    if not closed:
        angle = np.arange(sides) * math.tau / sides
        circle = np.column_stack((np.cos(angle), np.sin(angle)))
        for k, order in ((0, list(reversed(range(sides)))), (-1, list(range(sides)))):
            if len(indices[k]) > 1:
                faces.append([indices[k][i] for i in order])
                uvs.append(circle[order] * radii[k]/scale)
                shading.append(False)
    mesh(name, verts, faces, mat, uvs, shading)


def lathe(name, origin, axis, profile, mat, sides=24):
    axis = unit(axis)
    u, v = radial_basis(axis)
    angles = np.arange(sides) * math.tau / sides
    radial = np.cos(angles)[:, None]*u + np.sin(angles)[:, None]*v
    profile = np.asarray(profile, dtype=float)
    steps = np.diff(profile, axis=0)
    distances = np.r_[0., np.cumsum(np.linalg.norm(steps, axis=1))]
    closed = np.array_equal(profile[0], profile[-1])
    rows = profile[:-1] if closed else profile
    rings = []
    for height, radius in rows:
        center = origin + height * axis
        rings.append(center + radius * radial if radius else [center])
    # The shoulder between radial and axial cuts stays sharp on turned fittings.
    smooth = (np.abs(steps[:, 0]) > 1e-9) & (sides >= 10)
    swept_surface(name, rings, distances, rows[:, 1], sides, mat, smooth, closed)


def rod(name, a, b, radius, mat, sides=12):
    delta = np.subtract(b, a)
    lathe(name, a, delta, [(0, radius), (np.linalg.norm(delta), radius)], mat, sides)


def tube(name, points, radius, mat, sides=12):
    """Bent pipe, with a transported section and mitered corners."""
    path = np.asarray(points, dtype=float)
    steps = np.diff(path, axis=0)
    lengths = np.linalg.norm(steps, axis=1)
    if np.any(lengths < 1e-10):
        raise ValueError(f"{name}: duplicate points in pipe path")
    directions = steps / lengths[:, None]
    closed = np.allclose(path[0], path[-1], rtol=0, atol=1e-9)
    centers = path[:-1] if closed else path
    angles = np.arange(sides) * math.tau / sides
    rings = []
    for i, center in enumerate(centers):
        before = directions[i-1] if i or closed else directions[0]
        after = directions[i % len(directions)] if i < len(directions) or closed else directions[-1]
        tangent = unit(before+after)
        u = unit(u - np.dot(u, tangent)*tangent) if i else radial_basis(tangent)[0]
        v = np.cross(tangent, u)
        radial = np.cos(angles)[:, None]*u + np.sin(angles)[:, None]*v
        bend = after-before
        if np.linalg.norm(bend) > 1e-8:
            bend = unit(bend)
            stretch = 1/np.dot(tangent, before)-1
            radial += stretch * (radial @ bend)[:, None] * bend
        rings.append(center + radius*radial)
    distances = np.r_[0., np.cumsum(lengths)]
    swept_surface(name, rings, distances, [radius]*len(rings), sides, mat,
                  [True]*len(lengths), closed)


def material_library(bpy):
    """Principled material graphs with local PNGs packed into the Blender images."""
    materials = {}
    for key in (*TEXTURED, *FINISHES):
        mat = bpy.data.materials.new("C11 " + key)
        materials[key] = mat
        if mat.node_tree is None:
            mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        nodes.clear()
        output = nodes.new("ShaderNodeOutputMaterial")
        shader = nodes.new("ShaderNodeBsdfPrincipled")
        output.location = (330, 120)
        shader.location = (0, 120)
        links.new(shader.outputs["BSDF"], output.inputs["Surface"])
        mat.use_backface_culling = key != "glass"
        if key in FINISHES:
            rgb, rough, metallic = FINISHES[key]
            mat.diffuse_color = (*rgb, 1)
            shader.inputs["Base Color"].default_value = (*rgb, 1)
            shader.inputs["Roughness"].default_value = rough
            shader.inputs["Metallic"].default_value = metallic
            continue
        coordinates = nodes.new("ShaderNodeUVMap")
        coordinates.uv_map = "UVMap"
        coordinates.location = (-930, 180)
        channels = {"albedo": "Base Color", "roughness": "Roughness", "metallic": "Metallic", "normal": "Normal"}
        if key == "glass":
            channels["alpha"] = "Alpha"
            shader.inputs["IOR"].default_value = 1.51
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = "BLENDED"
        for idx, (channel, target) in enumerate(channels.items()):
            img = bpy.data.images.load(str(TEXTURES / f"{key}_{channel}.png"), check_existing=True)
            img.colorspace_settings.name = "sRGB" if channel == "albedo" else "Non-Color"
            img.pack()
            tex = nodes.new("ShaderNodeTexImage")
            tex.image = img
            tex.label = channel
            tex.location = (-680, 480-275*idx)
            tex.extension = "EXTEND" if key in ("glass", "plaque", "dial") else "REPEAT"
            links.new(coordinates.outputs["UV"], tex.inputs["Vector"])
            socket = tex.outputs["Color"]
            if channel == "normal":
                normal = nodes.new("ShaderNodeNormalMap")
                normal.uv_map = "UVMap"
                normal.space = "TANGENT"
                normal.location = (-300, -265)
                links.new(socket, normal.inputs["Color"])
                socket = normal.outputs["Normal"]
            links.new(socket, shader.inputs[target])
    return materials


def assemblies():
    """Keep transparent panes independently sortable in Godot."""
    groups = {}
    for name, construct in (("Cabin", build_cabin), ("Roof and equipment", build_equipment)):
        parts.clear()
        construct()
        opaque = []
        for index, part in enumerate(parts):
            if part.material == "glass":
                groups[f"Glass {index:03} {part.name}"] = [part]
            else:
                opaque.append(part)
        groups[name] = opaque
    parts.clear()
    return groups


def bake_assembly(bpy, name, components, materials):
    xyz = np.vstack([part.vertices for part in components])
    # A pane's origin is its centre, used by Godot to sort transparent draws.
    center = (xyz.min(axis=0) + xyz.max(axis=0)) * .5 if components[0].material == "glass" else np.zeros(3)
    faces, offsets, smooth, uvs = [], [], [], []
    slots = {}
    count = 0
    for part in components:
        slot = slots.setdefault(part.material, len(slots))
        faces.extend([tuple(count+i for i in face) for face in part.faces])
        count += len(part.vertices)
        offsets.extend([slot]*len(part.faces))
        smooth.extend(part.smooth)
        uvs.extend(part.uvs)
    data = bpy.data.meshes.new(name)
    data.from_pydata((xyz-center).tolist(), [], faces)
    data.update()
    if data.validate(clean_customdata=False):
        raise ValueError(f"{name}: Blender repaired the supplied topology")
    for key in slots:
        data.materials.append(materials[key])
    data.polygons.foreach_set("material_index", np.asarray(offsets, dtype=np.int32))
    data.polygons.foreach_set("use_smooth", np.asarray(smooth, dtype=np.bool_))
    uv_map = data.uv_layers.new(name="UVMap")
    loop_uv = np.vstack(uvs).astype(np.float32)
    uv_map.uv.foreach_set("vector", loop_uv.ravel())
    data.update()
    data.calc_loop_triangles()
    obj = bpy.data.objects.new("C11 " + name, data)
    obj.location = tuple(center)
    bpy.context.collection.objects.link(obj)
    return obj


def verify_envelope(xyz, triangles):
    lo, hi = xyz.min(axis=0), xyz.max(axis=0)
    godot_lo = np.array([lo[0], lo[2], -hi[1]])
    godot_hi = np.array([hi[0], hi[2], -lo[1]])
    for label, low, high in (("Blender", lo, hi), ("Godot", godot_lo, godot_hi)):
        print(f"C11 {label} XYZ metres   min {low.round(5)}   max {high.round(5)}   size {(high-low).round(5)}")
    print(f"C11 triangle count {triangles:,}")
    if np.any(np.abs(hi-lo-(1.50, 1.25, 2.55)) > .03) or abs(lo[2]) > .005:
        raise ValueError("C11 dimension or ground contact exceeds tolerance")
    if not 15_000 <= triangles <= 42_000:
        raise ValueError("C11 triangle count outside 15,000–42,000")


def check_geometry():
    groups = assemblies()
    components = [p for group in groups.values() for p in group]
    triangles = sum(len(face)-2 for part in components for face in part.faces)
    verify_envelope(np.vstack([part.vertices for part in components]), triangles)
    print(f"C11 {len(components)} authored components, {len(groups)} export meshes")


def main():
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    materials = material_library(bpy)
    objects = [bake_assembly(bpy, name, group, materials) for name, group in assemblies().items()]
    bpy.context.view_layer.update()
    xyz = np.asarray([tuple(obj.matrix_world @ v.co) for obj in objects for v in obj.data.vertices])
    triangles = sum(len(obj.data.loop_triangles) for obj in objects)
    verify_envelope(xyz, triangles)
    out_path = TARGET
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result = bpy.ops.export_scene.gltf(filepath=str(out_path), export_format='GLB', export_apply=True,
                                       export_yup=True, export_materials='EXPORT', export_image_format='AUTO')
    if result != {"FINISHED"}:
        raise RuntimeError(f"C11 GLB export failed: {result}")
    print(f"C11 exported {out_path} ({out_path.stat().st_size:,} bytes)")


# Facade coordinates are horizontal distance as seen from outside, height,
# and depth outward from the face of the sheet respectively.
CABIN_WALLS = {
    "Front": ((0, -.535), (1, 0), (0, -1)),
    "Right": ((.665, 0), (0, 1), (1, 0)),
    "Rear":  ((0, .535), (-1, 0), (0, 1)),
    "Left":  ((-.665, 0), (0, -1), (-1, 0)),
}


def cabin_point(wall, u, z, depth):
    (x, y), along, out = CABIN_WALLS[wall]
    return (x + u * along[0] + depth * out[0],
            y + u * along[1] + depth * out[1], z)


def cabin_plate(wall, name, u, z, depth, width, height, thickness, material, bevel=0):
    size = (width, thickness, height) if wall in ("Front", "Rear") else (thickness, width, height)
    box(wall + " " + name, cabin_point(wall, u, z, depth), size, material, bevel, segments=1)


def cabin_rivet(wall, name, u, z, depth, radius=.0078):
    # A snap head has a shallow rolled shoulder and a broad, low crown.
    axis = (*CABIN_WALLS[wall][2], 0)
    lathe(wall + " " + name, cabin_point(wall, u, z, depth), axis,
          [(0, radius * .88), (.001, radius), (radius * .40, radius * .83),
           (radius * .67, radius * .36)], "steel", sides=8)


def cabin_outline(u1, u2, z1, z2, radius, steps=4):
    """Counterclockwise rounded rectangle in the facade's own coordinates."""
    corners = ((u2-radius, z2-radius, 0), (u1+radius, z2-radius, 90),
               (u1+radius, z1+radius, 180), (u2-radius, z1+radius, 270))
    return [(cx + radius * math.cos(math.radians(start + i * 90 / steps)),
             cz + radius * math.sin(math.radians(start + i * 90 / steps)))
            for cx, cz, start in corners for i in range(steps + 1)]


def cabin_ring(wall, name, sections, material):
    """Connect closed, potentially off-centre trim sections; keep its bore open."""
    rings = [[cabin_point(wall, u, z, depth) for u, z in rect]
             for rect, depth in sections]
    n = len(rings[0])
    faces = []
    for row in range(len(rings)):
        following = (row + 1) % len(rings)
        for i in range(n):
            j = (i + 1) % n
            faces.append((row*n+i, row*n+j, following*n+j, following*n+i))
    mesh(wall + " " + name, [v for ring in rings for v in ring], faces, material)


def cabin_light(wall, name, bounds, mirrored=False):
    """Fixed light, recessed rubber glazing bead and a single optical surface."""
    left, right, base, top = bounds
    inset = .017
    outer = cabin_outline(left, right, base, top, .041, 5)
    arris = cabin_outline(left+.003, right-.003, base+.003, top-.003, .038, 5)
    bore = cabin_outline(left+inset, right-inset, base+inset, top-inset, .024, 5)
    cabin_ring(wall, name+" glazing frame",
               [(outer, -.024), (outer, .004), (arris, .008), (bore, .008),
                (bore, -.024)], "paint")
    clear = cabin_outline(left+.024, right-.024, base+.024, top-.024, .017, 5)
    cabin_ring(wall, name+" glazing rubber",
               [(bore, -.016), (bore, .0065), (clear, -.001), (clear, -.016)], "rubber")
    # Map the entire glass only once; the corner grime stays registered with its bead.
    uv = [((u-left-.024)/(right-left-.048), (z-base-.024)/(top-base-.048)) for u, z in clear]
    if mirrored:
        uv = [(1-u, v) for u, v in uv]
    mesh(wall+" "+name+" glass", [cabin_point(wall, u, z, -.009) for u, z in clear],
         [tuple(range(len(clear)))], "glass", uvs=[uv])


def cabin_vent(wall, panel, panel_bounds, hole_bounds):
    """A pressed skin with an actual cutout, folded blades and a shadowed back pan."""
    left, right, base, top = panel_bounds
    x1, x2, z1, z2 = hole_bounds
    outer = cabin_outline(left, right, base, top, .008, 2)
    lip = cabin_outline(left+.002, right-.002, base+.002, top-.002, .006, 2)
    hole = cabin_outline(x1, x2, z1, z2, .004, 2)
    cabin_ring(wall, panel+" punched skin",
               [(outer, -.010), (outer, -.002), (lip, .001), (hole, .001), (hole, -.010)], "paint")
    bezel = cabin_outline(x1-.012, x2+.012, z1-.012, z2+.012, .010, 2)
    land = cabin_outline(x1-.010, x2+.010, z1-.010, z2+.010, .008, 2)
    cabin_ring(wall, panel+" louver bezel",
               [(bezel, .0012), (bezel, .003), (land, .006), (hole, .006), (hole, -.022)],
               "steel")
    width, height = x2-x1, z2-z1
    cabin_plate(wall, panel+" vent box", (x1+x2)/2, (z1+z2)/2, -.030,
                width+.013, height+.013, .009, "dark", .001)
    # Folded Z-profile: bright hem rolls down at the weather edge, trailing
    # flange folds up inside. Each slat is set entirely below the bezel's face.
    for idx in range(7):
        z = z1 + (idx+.54) * height/7
        profile = [(-.020, .009), (-.018, .009), (-.018, .005), (.001, -.004),
                   (.001, -.009), (-.001, -.009), (-.001, -.006), (-.020, .003)]
        vertices = [cabin_point(wall, u, z+dz, depth) for u in (x1+.001, x2-.001)
                    for depth, dz in profile]
        n = len(profile)
        # The section is counterclockwise when viewed from the right end.
        faces = [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]
        faces.extend([tuple(reversed(range(n))), tuple(range(n, 2*n))])
        mesh(f"{wall} {panel} folded blade {idx+1}", vertices, faces, "steel")
    for u in (x1-.006, x2+.006):
        for z in (z1-.006, z2+.006):
            cabin_rivet(wall, panel+" bezel pin", u, z, .006, .0032)


def cabin_panels():
    # The openings are dimensioned independently of the wall plate. Their
    # exterior frames sit on the pressing and their plenums recess into the booth.
    for wall in CABIN_WALLS:
        front = wall == "Front"
        side = wall in ("Right", "Left")
        if front:
            bays = [(-.614, -.277), (.277, .614)]
        elif side:
            bays = [(-.483, -.004), (.004, .483)]
        else:
            bays = [(-.614, -.004), (.004, .614)]
        for i, (left, right) in enumerate(bays):
            name = f"wall bay {i+1}"
            mid = .5 * (left+right)
            if side or (front and i == 0) or (wall == "Rear" and i == 1):
                span = (right-left) * (.76 if front else .77)
                cabin_vent(wall, name, (left, right, .196, 1.134),
                           (mid-span/2, mid+span/2, .260, .429))
            else:
                cabin_plate(wall, name+" skin", mid, .665, -.005,
                            right-left, .938, .012, "paint", .003)
            for u in (left+.023, right-.023):
                for z in (.223, .72, 1.108):
                    cabin_rivet(wall, name+" panel pin", u, z, .001)
            if not front:
                cabin_plate(wall, name+" inner liner", mid, .662, -.039,
                            right-left, .92, .008, "paint", .001)
        # Door is operable; split the rub rail, belt line and sill at its jambs.
        fixed_spans = bays if front else [(bays[0][0]-.025, bays[-1][1]+.025)]
        for left, right in fixed_spans:
            mid = .5 * (left+right)
            for title, z, height, depth, material in (
                    ("base channel", .160, .076, .005, "dark"),
                    ("sill apron", 1.145, .036, .009, "steel")):
                cabin_plate(wall, title, mid, z, depth, right-left, height, .024, material, .003)
                pin_us = (left+.037, right-.037) if front else (left+.052, mid, right-.052)
                for u in pin_us:
                    cabin_rivet(wall, title+" fixing", u, z, depth+.012, .0063)


def cabin_windows_and_door():
    # Glazed corner posts and the moulded jamb of the door rise continuously to
    # the eaves. A second raised lip on either edge catches grazing highlights.
    for x in (-.637, .637):
        for y in (-.507, .507):
            box("Corner stanchion", (x, y, 1.172), (.076, .076, 2.104),
                "paint", .014, segments=3)
    for wall in CABIN_WALLS:
        side = wall in ("Right", "Left")
        reach = .499 if side else .630
        for sign in (-1, 1):
            cabin_plate(wall, "post edge welting", sign*reach, 1.179, .007,
                        .012, 2.07, .015, "steel", .003)
            for z in (.254, .796, 1.292, 1.736, 2.138):
                cabin_rivet(wall, "stanchion fixing", sign*(reach+.009), z, .010, .0066)
        if side:
            cabin_light(wall, "observation light", (-.490, .490, 1.157, 2.207), wall == "Left")
        elif wall == "Rear":
            cabin_plate(wall, "centre mullion", 0, 1.685, -.006,
                        .043, 1.06, .043, "paint", .004)
            for idx, (left, right) in enumerate(((-.620, -.009), (.009, .620))):
                cabin_light(wall, f"rear light {idx+1}", (left, right, 1.157, 2.207), bool(idx))
        else:
            for i, (left, right) in enumerate(((-.622, -.263), (.263, .622))):
                cabin_light(wall, f"fixed sidelight {i+1}", (left, right, 1.157, 2.207), bool(i))
        cabin_plate(wall, "eave header", 0, 2.203, -.006, 2*reach, .043, .045, "dark", .005)
    for u in (-.264, .264):
        cabin_plate("Front", "entry jamb", u, 1.174, .002, .031, 2.096, .042, "dark", .003)
        cabin_plate("Front", "door weather seal", u*.929, 1.175, -.009,
                    .009, 2.090, .028, "rubber", .001)
    cabin_plate("Front", "recessed entry skin", 0, .648, -.014, .481, .965, .035, "paint", .005)
    cabin_plate("Front", "door kick plate", 0, .209, .004, .459, .069, .005, "steel", .002)
    cabin_plate("Front", "threshold", 0, .143, .001, .508, .022, .064, "steel", .003)
    for u in (-.223, .223):
        for z in (.211, .510, 1.094):
            cabin_rivet("Front", "door skin fixing", u, z, .007 if z == .211 else .0035, .006)
    # A working transaction slot: two jambs, a counter sill below and a
    # raised steel sash above. Nothing spans the slot between z=1.186 and 1.342.
    for u in (-.227, .227):
        cabin_plate("Front", "sash guide", u, 1.247, -.008, .031, .189, .041, "paint", .003)
    cabin_plate("Front", "counter sill", 0, 1.153, -.021, .477, .062, .116, "steel", .007)
    cabin_plate("Front", "transaction lip", 0, 1.178, .047, .474, .016, .031, "steel", .004)
    cabin_light("Front", "lift sash", (-.241, .241, 1.342, 1.953))
    cabin_plate("Front", "lift sash bottom shoe", 0, 1.352, .002, .479, .022, .043, "steel", .003)
    cabin_plate("Front", "transom rail", 0, 1.963, -.002, .486, .035, .049, "paint", .004)
    cabin_light("Front", "door transom", (-.241, .241, 1.972, 2.207), True)
    # An offset pull, its pair of feet, and a separate brass cylinder escutcheon.
    handle_x = .191
    for z in (.758, 1.029):
        cabin_plate("Front", "pull foot", handle_x, z, .010, .044, .045, .013, "dark", .004)
    foot, face, bend = .010, .069, .025
    pull_section = [(foot, .758)]
    for i in range(7):
        a = -math.pi/2 + i*math.pi/12
        pull_section.append((face-bend+bend*math.cos(a), .758+bend+bend*math.sin(a)))
    for i in range(7):
        a = i*math.pi/12
        pull_section.append((face-bend+bend*math.cos(a), 1.029-bend+bend*math.sin(a)))
    pull_section.append((foot, 1.029))
    tube("Front bent door pull", [cabin_point("Front", handle_x, z, d) for d, z in pull_section],
         .0095, "steel", sides=12)
    cabin_plate("Front", "lock escutcheon", .131, .959, .009, .048, .075, .012, "dark", .005)
    axis = (0, -1, 0)
    lathe("Front deadbolt bezel", cabin_point("Front", .131, .963, .014), axis,
          [(0, .019), (.003, .020), (.007, .0165)], "steel", sides=20)
    lathe("Front deadbolt plug", cabin_point("Front", .131, .963, .021), axis,
          [(0, .011), (.0018, .011)], "brass", sides=16)
    cabin_plate("Front", "keyway", .131, .963, .023, .0026, .0098, .0008, "dark")
    for level in (.357, 1.72):
        cabin_plate("Front", "strap hinge", -.238, level, .011, .071, .062, .010, "steel", .002)
        for dz in (-.024, 0, .024):
            rod("Front hinge knuckle", cabin_point("Front", -.260, level+dz-.010, .022),
                cabin_point("Front", -.260, level+dz+.010, .022), .010, "dark", sides=12)
        cabin_rivet("Front", "hinge screw", -.215, level, .017, .0046)
    # The vitreous enamel face is a single correctly oriented UV island.
    plaque_w, plaque_h, mid_z = .424, .106, .651
    cabin_plate("Front", "plaque substrate", 0, mid_z, .011, plaque_w+.009,
                plaque_h+.009, .013, "brass", .003)
    outline = ((-plaque_w/2, mid_z-plaque_h/2), (plaque_w/2, mid_z-plaque_h/2),
               (plaque_w/2, mid_z+plaque_h/2), (-plaque_w/2, mid_z+plaque_h/2))
    quad("Front service inscription", [cabin_point("Front", u, z, .018) for u, z in outline],
         "plaque")
    for u in (-.201, .201):
        for z in (mid_z-.044, mid_z+.044):
            cabin_rivet("Front", "plaque mounting eyelet", u, z, .018, .003)


def cabin_bumper():
    # One bent tube turns four corners and terminates either side of the door.
    hx, hy, bend = .710, .588, .058
    path = [(-.322, -hy, 1.05)]
    for cx, cy, start in ((-hx+bend, -hy+bend, -90), (-hx+bend, hy-bend, 180),
                          (hx-bend, hy-bend, 90), (hx-bend, -hy+bend, 0)):
        for i in range(9):
            a = math.radians(start - i*90/8)
            path.append((cx+bend*math.cos(a), cy+bend*math.sin(a), 1.05))
    path.append((.322, -hy, 1.05))
    tube("Continuous four-corner guard rail", path, .0175, "steel", sides=14)
    for side in (-1, 1):
        lathe("Front bumper terminal", (.322*side, -hy, 1.05), (-side, 0, 0),
              [(0, .019), (.004, .019), (.008, .016), (.011, .009)], "dark", sides=16)
    for wall, anchors in (("Front", (-.534, -.350, .350, .534)),
                          ("Left", (-.356, .356)), ("Right", (-.356, .356)),
                          ("Rear", (-.5, 0, .5))):
        depth = .045 if wall in ("Left", "Right") else .053
        for u in anchors:
            cabin_plate(wall, "rail bracket pad", u, 1.006, .005, .036, .079, .012, "dark", .003)
            rod(wall+" rail saddle stay", cabin_point(wall, u, .983, .012),
                cabin_point(wall, u, 1.050, depth), .009, "steel", sides=8)
            rod(wall+" guard rail collar", cabin_point(wall, u-.009, 1.05, depth),
                cabin_point(wall, u+.009, 1.05, depth), .0205, "dark", sides=14)
            cabin_rivet(wall, "bracket screw", u, .977, .011, .0042)


def build_cabin():
    box("Single cast concrete curb", (0, 0, .060), (1.50, 1.25, .120),
        "concrete", .018, segments=3)
    box("Galvanized interior floor tray", (0, 0, .142), (1.296, 1.037, .044),
        "steel", .008, segments=2)
    # Broad feet lie on the curb; nuts rise out of pressed washers in the
    # exposed margin on each flank.
    for wall in ("Left", "Right"):
        cabin_plate(wall, "foundation flange", 0, .125, .009, .964, .010, .090, "dark", .002)
        for u in (-.426, -.195, .195, .426):
            base = cabin_point(wall, u, .1295, .038)
            lathe(wall+" curb anchor washer", base, (0, 0, 1),
                  [(0, .013), (.0022, .013)], "steel", sides=12)
            lathe(wall+" curb hex nut", (base[0], base[1], .1316), (0, 0, 1),
                  [(0, .0098), (.0055, .0098), (.007, .008)], "steel", sides=6)
    cabin_panels()
    cabin_windows_and_door()
    cabin_bumper()

def equipment_round_rect(width, depth, radius, corner_steps=5):
    """Counterclockwise tangent arcs for the roof pressing and its rain channel."""
    rim = []
    for cx, cy, start in (
        (width / 2 - radius, -depth / 2 + radius, -90),
        (width / 2 - radius, depth / 2 - radius, 0),
        (-width / 2 + radius, depth / 2 - radius, 90),
        (-width / 2 + radius, -depth / 2 + radius, 180),
    ):
        for step in range(corner_steps + 1):
            angle = math.radians(start + 90 * step / corner_steps)
            rim.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return rim


def equipment_roof_pressing(name, sections, material, hollow=False):
    # Each section is (width, depth, corner radius, height). A hollow profile
    # returns to its first section and leaves the centre open to the roof skin.
    rings = [[(x, y, z) for x, y in equipment_round_rect(w, d, r)] for w, d, r, z in sections]
    n = len(rings[0])
    faces = []
    for i in range(len(rings) if hollow else len(rings) - 1):
        j = (i + 1) % len(rings)
        for a in range(n):
            b = (a + 1) % n
            faces.append((i * n + a, i * n + b, j * n + b, j * n + a))
    if not hollow:
        faces.extend([tuple(reversed(range(n))), tuple(range(n * (len(rings) - 1), n * len(rings)))])
    mesh(name, [point for ring in rings for point in ring], faces, material)


def equipment_horn(name, cx, cy, direction):
    """One flared spun bell with a returned lip, recessed throat and central phase plug."""
    ax, ay = direction
    bx, by = -ay, ax
    z = 2.474

    def at(along, across=0, up=0):
        return (cx + ax * along + bx * across, cy + ay * along + by * across, z + up)

    axis = (ax, ay, 0)
    across_axis = (bx, by, 0)
    yaw = math.atan2(ay, ax)
    box(name + ' bolted foot', at(-.022, up=-.090), (.126, .105, .018),
        'paint', .005, rotation=(0, 0, yaw))
    for sign in (-1, 1):
        box(name + ' yoke cheek', at(-.019, .042 * sign, -.046),
            (.063, .010, .083), 'steel', .004, rotation=(0, 0, yaw))
        lathe(name + ' trunnion pivot', at(-.015, .043 * sign, -.017),
              tuple(n * sign for n in across_axis), [(0, .016), (.006, .016), (.008, .012)],
              'steel', sides=8)
        for s in (-.065, .019):
            lathe(name + ' foot nut', at(s, .034 * sign, -.081), (0, 0, 1),
                  [(0, .0075), (.0035, .0075), (.005, .006)], 'steel', sides=6)

    lathe(name + ' die cast driver', at(0), axis,
          [(-.081, .021), (-.074, .032), (-.066, .037), (-.047, .0385),
           (-.044, .035), (-.009, .035), (-.005, .039), (.003, .039),
           (.007, .030), (.019, .026)], 'paint', sides=20)
    for s in (-.058, -.034, -.021):
        lathe(name + ' driver cooling rib', at(s), axis,
              [(0, .035), (.0015, .039), (.0045, .039), (.006, .035)], 'steel', sides=12)
    lathe(name + ' spun bell and rolled mouth', at(0), axis,
          [(.010, .027), (.023, .029), (.045, .030), (.075, .034),
           (.106, .042), (.135, .055), (.160, .071), (.163, .075), (.167, .076),
           (.170, .074), (.169, .070), (.161, .068), (.135, .052), (.105, .0395),
           (.074, .031), (.045, .027), (.030, .0245)], 'steel', sides=28)
    lathe(name + ' phenolic throat', at(0), axis,
          [(.0305, .0243), (.034, .0243), (.042, .017), (.046, .013)],
          'dark', sides=16)
    lathe(name + ' central phase plug', at(0), axis,
          [(.043, .012), (.060, .013), (.092, .011), (.103, .007), (.109, .002)],
          'steel', sides=16)
    tube(name + ' armoured signal lead',
         [at(-.076, up=-.008), at(-.090, up=-.017), at(-.103, up=-.040),
          at(-.115, up=-.057), at(-.138, up=-.058)], .0065, 'rubber', sides=10)
    junction = at(-.137, up=-.074)
    box(name + ' cable entry', junction, (.036, .039, .044),
        'paint', .003, 1, rotation=(0, 0, yaw))
    cable_side = 1 if cy > 0 else -1
    cable_x = junction[0]
    tube(name + ' conduit spur', [junction,
         (cable_x, junction[1] + cable_side * .037, 2.404),
         (cable_x, junction[1] + cable_side * .057, 2.413),
         (cable_x, cable_side * .409, 2.413)], .0075, 'steel', sides=10)


def equipment_roof():
    equipment_roof_pressing('Folded eave fascia', [
        (1.352, 1.090, .048, 2.220), (1.382, 1.120, .059, 2.229),
        (1.393, 1.130, .065, 2.279), (1.416, 1.154, .066, 2.294)], 'paint')
    equipment_roof_pressing('Gutter bed and raised rolled outer edge', [
        (1.364, 1.114, .055, 2.281), (1.451, 1.202, .076, 2.275),
        (1.488, 1.238, .081, 2.302), (1.500, 1.250, .086, 2.309),
        (1.498, 1.248, .085, 2.316), (1.487, 1.237, .080, 2.318),
        (1.476, 1.226, .076, 2.308), (1.445, 1.195, .072, 2.287),
        (1.364, 1.114, .055, 2.293)], 'steel', hollow=True)
    equipment_roof_pressing('Stepped crown roof pressing', [
        (1.403, 1.153, .065, 2.280), (1.422, 1.172, .071, 2.298),
        (1.420, 1.170, .070, 2.320), (1.409, 1.159, .066, 2.326),
        (1.399, 1.149, .060, 2.361), (1.380, 1.130, .057, 2.374),
        (1.353, 1.103, .054, 2.378)], 'paint')

    # Folded transverse sheet seams and captive roof screws read in overhead views.
    for x in (-.235, .235):
        box('Standing roof skin seam', (x, 0, 2.381), (.011, 1.081, .009), 'steel', .002)
    for y in (-.519, .519):
        for x in (-.595, -.39, -.19, 0, .19, .39, .595):
            lathe('Crown panhead screw', (x, y, 2.378), (0, 0, 1),
                  [(0, .0065), (.002, .0085), (.004, .006), (.005, .003)], 'steel', sides=8)
    for sign in (-1, 1):
        for x in (-.535, -.260, .0, .260, .535):
            lathe('Eave band rivet', (x, sign * .557, 2.250), (0, sign, 0),
                  [(0, .0075), (.007, .0075), (.009, .004)], 'steel', sides=8)
        # Two opposing scuppers carry the rolled gutter down to the outside post.
        x, y = sign * .627, -sign * .567
        lathe('Gutter downpipe hopper', (x, y, 2.234), (0, 0, 1),
              [(0, .015), (.008, .021), (.038, .030), (.050, .033)], 'steel', sides=18)
        tube('Gutter swan-neck outlet',
             [(x, y, 2.238), (x, y, 2.179), (x, y + sign * .004, 2.167),
              (x, y + sign * .021, 2.147), (x, y + sign * .025, 2.135),
              (x, y + sign * .025, 2.100)], .010, 'steel', sides=12)
        rod('Downpipe wall band', (x, y + sign * .025, 2.109), (x, y + sign * .025, 2.121),
            .013, 'paint', sides=12)

    # A compression union closes the perimeter loop at the front.
    hw, hd, h = .548, .409, 2.413
    line = [(0, -hd, h)]
    line.extend((x, y, h) for x, y in equipment_round_rect(hw * 2, hd * 2, .069, 5))
    line.append((-.017, -hd, h))
    tube('Roof perimeter electrical conduit', line, .012, 'steel', sides=10)
    rod('Conduit compression union', (-.023, -hd, h), (.008, -hd, h), .0175, 'steel', sides=8)
    for x, y, along_x in [(x, y, True) for x in (-.30, .30) for y in (-hd, hd)] + [
        (x, y, False) for x in (-hw, hw) for y in (-.18, .18)
    ]:
        box('Pipe saddle mounting pad', (x, y, 2.39), (.039, .045, .026), 'paint', .003, 1)
        dx, dy = (.009, 0) if along_x else (0, .009)
        rod('Pipe saddle retaining strap', (x - dx, y - dy, h), (x + dx, y + dy, h),
            .015, 'steel', sides=12)
    for sign in (-1, 1):
        direction = (sign * .8, sign * .6)
        equipment_horn('East PA' if sign > 0 else 'West PA',
                       sign * .485, sign * .330, direction)


def equipment_console():
    # The deep, left-mounted pedestal leaves the central entry clear. A return
    # at the top of the folded cabinet supports the sloping public-address desk.
    box('Dispatch desk kick foot', (-.450, .076, .206), (.303, .348, .084), 'dark', .010)
    box('Dispatch desk pedestal', (-.450, .076, .743), (.290, .307, 1.046), 'paint', .016)
    box('Pedestal service door', (-.450, -.083, .742), (.258, .015, .820), 'paint', .007)
    for z in (.418, 1.078):
        box('Pedestal lift-off hinge', (-.559, -.095, z), (.017, .011, .045),
            'steel', .003, 1)
    # Countertop profile sweeps left-to-right, with the working surface tilted
    # back by 12 degrees. All controls share its local coordinate frame.
    slope = math.radians(12)
    cs, sn = math.cos(slope), math.sin(slope)
    normal = (0, -sn, cs)

    def deck(x, along, height):
        return (x, -.182 + along * cs - height * sn, 1.263 + along * sn + height * cs)

    yz = [(-.182, 1.172), (.185, 1.172), (.185, 1.341), (-.182, 1.263)]
    vertices = [(x, y, z) for x in (-.606, -.115) for y, z in yz]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    mesh('Folded slope-front desk chassis', vertices, faces, 'paint')
    box('Desk plate rubber isolation gasket', deck(-.3605, .184, .004),
        (.480, .364, .009), 'rubber', .003, rotation=(slope, 0, 0))
    box('Enamelled instrument deck', deck(-.3605, .184, .011),
        (.476, .361, .010), 'enamel', .003, rotation=(slope, 0, 0))
    for x in (-.579, -.144):
        for d in (.024, .337):
            lathe('Deck corner screw', deck(x, d, .016), normal,
                  [(0, .0045), (.0025, .0045), (.003, .0035)], 'steel', sides=8)

    # One amber call lamp, one green line lamp and a guarded red call key.
    for x, mat in ((-.552, 'green'), (-.505, 'amber'), (-.434, 'red')):
        lathe('Switch bezel', deck(x, .065, .016), normal,
              [(0, .013), (.003, .014), (.006, .012), (.007, .010)],
              'steel', sides=16)
        lathe('Coloured key ' + mat, deck(x, .065, .023), normal,
              [(0, .0097), (.005, .010), (.0075, .008)], mat, sides=16)
    for x in (-.455, -.413):
        box('Call key guard fin', deck(x, .064, .029), (.004, .041, .026),
            'steel', .001, rotation=(slope, 0, 0))
    for x in (-.365, -.313, -.261):
        box('Toggle switch escutcheon', deck(x, .072, .018), (.031, .055, .007),
            'dark', .002, rotation=(slope, 0, 0))
        rod('Toggle barrel', deck(x, .068, .023), deck(x, .068, .032), .008, 'steel', sides=10)
        rod('Angled toggle lever', deck(x, .068, .029), deck(x, .078, .050), .0032, 'steel', sides=10)
        rod('Toggle insulated grip', deck(x, .075, .044), deck(x, .080, .054), .0044, 'rubber', sides=10)

    # A deep CRT block, shaped rubber bezel and slightly convex dead faceplate.
    mx, my, mz = -.451, .043, 1.450
    box('CRT tilt shoe', deck(mx, .281, .020), (.165, .095, .011),
        'steel', .003, 1, rotation=(slope, 0, 0))
    for x in (mx - .050, mx + .050):
        box('CRT yoke pedestal', (x, .095, 1.346), (.017, .047, .041),
            'paint', .003, 1)
    rod('CRT tilt pivot', (mx - .064, .095, 1.359), (mx + .064, .095, 1.359),
        .0105, 'steel', sides=12)
    box('CRT die-cast monitor cabinet', (mx, my + .051, mz), (.244, .162, .187),
        'paint', .012, segments=3)
    box('CRT black rubber surround', (mx, my - .032, mz + .004),
        (.226, .031, .168), 'rubber', .013, segments=3)
    # Rounded rings are generated in display space and projected onto the
    # shallow convex face of the glass. The last ring closes the faceplate.
    bezel_rings = [(.205, .141, .020, -.048), (.198, .136, .020, -.050),
                   (.166, .109, .020, -.0535), (.100, .073, .019, -.0555)]
    rings = [[(mx + x, my + y, mz + .004 + t) for x, t in equipment_round_rect(w, h, r, 6)]
             for w, h, r, y in bezel_rings]
    count = len(rings[0])
    faces = []
    for layer in range(len(rings) - 1):
        for i in range(count):
            j = (i + 1) % count
            faces.append((layer * count + i, layer * count + j, (layer + 1) * count + j,
                          (layer + 1) * count + i))
    faces.append(tuple(range((len(rings) - 1) * count, len(rings) * count)))
    mesh('Curved dark monitor faceplate', [v for ring in rings for v in ring], faces, 'screen')
    for x in (mx - .084, mx + .084):
        lathe('CRT service screw', (x, my - .046, mz - .070), (0, -1, 0),
              [(0, .003), (.002, .003)], 'steel', sides=8)

    # The meter bridge is inclined steeply enough to read through the glass.
    angle = math.radians(68)
    sa, ca = math.sin(angle), math.cos(angle)
    axis = (0, -sa, ca)

    def bridge(x, up, height):
        return (x, -.015 + up * ca - height * sa, 1.356 + up * sa + height * ca)

    # The two bottom points sit below the sloping deck. The top follows the
    # rear of the meter housing, filling the triangular space behind the dials.
    meter_profile = [(0, 1.309), (.093, 1.330), (.093, 1.461),
                     (.064, 1.461), (.017, 1.345), (0, 1.345)]
    count = len(meter_profile)
    vertices = [(x, y, z) for x in (-.300, -.146) for y, z in meter_profile]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces += [(i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count)]
    mesh('Meter bridge folded support and back', vertices, faces, 'paint')
    box('Raked dual meter bridge', bridge(-.223, .067, -.015), (.179, .145, .040),
        'paint', .005, rotation=(angle, 0, 0))
    for x in (-.265, -.185):
        cy, cz = bridge(x, .079, .007)[1:]
        lathe('Meter brass lock ring', (x, cy, cz), axis,
              [(0, .0335), (.002, .0365), (.008, .0365), (.010, .0318)], 'brass', sides=24)
        center = bridge(x, .079, .0175)
        coords, uv = [], []
        for i in range(32):
            theta = i * math.tau / 32
            c, s = math.cos(theta), math.sin(theta)
            coords.append((center[0] + .0315 * c, center[1] + .0315 * s * ca,
                           center[2] + .0315 * s * sa))
            uv.append((.5 + .5 * c, .5 + .5 * s))
        mesh('Calibrated line meter', coords, [tuple(range(len(coords)))], 'dial', uvs=[uv])
    for x in (-.248, -.198):
        box('Meter trim switch', bridge(x, .020, .010), (.018, .012, .010),
            'dark', .002, rotation=(angle, 0, 0))

    # A bent microphone neck with a spun collar, ribbed capsule and flying lead.
    x, y, z = -.563, .218, 1.246
    box('Microphone outrigger plate', (x, y - .010, z - .007), (.083, .070, .025),
        'paint', .004)
    lathe('Intercom microphone base', (x, y, z), (0, 0, 1),
          [(0, .034), (.007, .035), (.012, .027), (.026, .018), (.031, .011)], 'rubber', sides=20)
    # The shaft passes to the left of the CRT and finishes above its edge.
    neck = [(x, y, z + .026), (-.570, .219, 1.337), (-.584, .214, 1.423),
            (-.595, .193, 1.501), (-.593, .159, 1.568), (-.581, .118, 1.615),
            (-.564, .076, 1.648), (-.550, .044, 1.666)]
    tube('Gooseneck spring microphone', neck, .005, 'steel', sides=12)
    head_axis = (.40, -.79, .46)
    lathe('Microphone head and perforated grille', neck[-1], head_axis,
          [(-.003, .006), (0, .009), (.014, .013), (.025, .0138), (.032, .0118),
           (.036, .007)], 'dark', sides=20)
    for t, radius in ((.012, .0131), (.017, .0136), (.022, .0141), (.027, .0134)):
        lathe('Microphone grille ring', neck[-1], head_axis,
              [(t, radius), (t + .0014, radius)], 'steel', sides=16)


def equipment_breaker():
    # One backplate spans the two fastening straps that return to the rear stile.
    for z in (1.585, 1.808):
        box('Breaker backbar to rear post', (-.542, .468, z), (.169, .065, .022),
            'steel', .003)
    box('Breaker box wall bracket', (-.479, .437, 1.695), (.174, .034, .276),
        'steel', .005)
    box('Wall breaker enclosure', (-.477, .390, 1.695), (.166, .083, .268),
        'paint', .007)
    box('Breaker enamelled access cover', (-.477, .345, 1.695), (.153, .013, .246),
        'enamel', .004)
    for z in (1.61, 1.78):
        rod('Breaker cover hinge pin', (-.554, .338, z - .018), (-.554, .338, z + .018),
            .0052, 'steel', sides=10)
    box('Breaker knife switch escutcheon', (-.478, .334, 1.684), (.062, .012, .078),
        'dark', .002)
    box('Breaker cutoff handle', (-.478, .321, 1.691), (.043, .024, .013),
        'rubber', .002, rotation=(.25, 0, 0))
    for x in (-.523, -.431):
        lathe('Breaker cable compression gland', (x, .389, 1.564), (0, 0, -1),
              [(0, .009), (.006, .010), (.011, .007)], 'steel', sides=8)
        tube('Breaker rubber supply cable',
             [(x, .389, 1.556), (x, .389, 1.506), (x - .013, .396, 1.475),
              (x - .052, .433, 1.445), (x - .065, .447, 1.422),
              (x - .065, .449, 1.164)], .0055, 'rubber', sides=10)


def build_equipment():
    equipment_roof()
    equipment_console()
    equipment_breaker()
    box('Cabin ceiling luminaire reflector', (-.27, .16, 2.210), (.54, .085, .035),
        'enamel', .006)
    rod('Cabin ceiling frosted tube', (-.498, .16, 2.187), (-.042, .16, 2.187),
        .012, 'enamel', sides=16)
    for x in (-.506, -.034):
        box('Lampholder', (x, .16, 2.193), (.023, .042, .039), 'rubber', .003)


if __name__ == "__main__":
    if "--check-geometry" in sys.argv:
        check_geometry()
    else:
        main()
