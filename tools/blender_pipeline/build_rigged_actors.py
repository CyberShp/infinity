#!/usr/bin/env python3
"""Build the production rigs and grip-calibrated hard-surface props.

Run with Blender --background --python-exit-code 1 --python tools/blender_pipeline/build_rigged_actors.py.
"""

from math import atan2, cos, hypot, pi, sin, tau
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from retarget_math import weapon_mesh_axes, weapon_mesh_offset


def build_prop_material(mat_name="Mat_FallbackProp"):
    """
    8-band horizontal palette + Mignola ink seam/fold lines:
      Band 0 v[0.00..0.125]: Obsidian hair / cap / void black (#090d14)
      Band 1 v[0.125..0.25]: Charcoal trenchcoat wool + dark ink lapel seams (#18212d)
      Band 2 v[0.25..0.375]: Inner slate tunic / trousers + fold creases (#232e3d)
      Band 3 v[0.375..0.50]: Pale noir skin tone + crisp jawline ink shadow (#dfc2ac)
      Band 4 v[0.50..0.625]: Brushed gunmetal steel / shear blade / brass trim (#627084)
      Band 5 v[0.625..0.75]: Glowing Cyan-Jade energy blade / watch / rail coil (#4cf2ff) [EMISSIVE]
      Band 6 v[0.75..0.875]: Glowing Antique Gold / Amber talisman & coil (#f6bd44) [EMISSIVE]
      Band 7 v[0.875..1.00]: Glowing Threat Crimson lantern & Inspector eyes (#ff2038) [EMISSIVE]
    """
    import bpy
    import numpy as np

    S = 512
    alb = np.zeros((S, S, 4), dtype=np.float32)
    emi = np.zeros((S, S, 4), dtype=np.float32)
    alb[..., 3] = 1.0
    emi[..., 3] = 1.0

    bands = [
        ((0.04, 0.05, 0.08), (0.0, 0.0, 0.0)),   # 0: Hair / Void / Boots
        ((0.11, 0.15, 0.21), (0.0, 0.0, 0.0)),   # 1: Trenchcoat charcoal
        ((0.16, 0.21, 0.28), (0.0, 0.0, 0.0)),   # 2: Tunic / Trousers / Leather
        ((0.84, 0.72, 0.63), (0.0, 0.0, 0.0)),   # 3: Stylized pale skin
        ((0.42, 0.49, 0.58), (0.0, 0.0, 0.0)),   # 4: Gunmetal / Steel / Brass
        ((0.35, 0.94, 0.99), (0.32, 0.90, 0.98)),# 5: Cyan energy core
        ((0.96, 0.74, 0.26), (0.88, 0.62, 0.14)),# 6: Gold / Amber sigil
        ((0.98, 0.14, 0.24), (0.95, 0.10, 0.20)),# 7: Crimson threat glow
    ]

    bh = S // 8
    for idx, (c_alb, c_emi) in enumerate(bands):
        y0, y1 = idx * bh, (idx + 1) * bh
        alb[y0:y1, :, 0] = c_alb[0]
        alb[y0:y1, :, 1] = c_alb[1]
        alb[y0:y1, :, 2] = c_alb[2]
        emi[y0:y1, :, 0] = c_emi[0]
        emi[y0:y1, :, 1] = c_emi[1]
        emi[y0:y1, :, 2] = c_emi[2]

        # Add crisp Mignola ink seam lines on cloth & steel bands (bands 1, 2, 4)
        if idx in (1, 2, 4):
            alb[y0:y0 + 5, :, :3] = 0.02
            alb[y1 - 5:y1, :, :3] = 0.02
            for vx in range(0, S, 64):
                alb[y0:y1, vx:vx + 4, :3] = 0.025
                if vx + 10 < S:
                    alb[y0 + 10:y1 - 10, vx + 6:vx + 9, :3] = np.minimum(1.0, np.array(c_alb) * 1.32)
        # Add incandescent white core stripe in center of emissive bands (5, 6, 7)
        if idx in (5, 6, 7):
            cy = (y0 + y1) // 2
            alb[cy - 8:cy + 8, :, :3] = np.minimum(1.0, np.array(c_alb) * 0.4 + 0.6)
            emi[cy - 8:cy + 8, :, :3] = np.minimum(1.0, np.array(c_emi) * 0.4 + 0.6)

    img_alb = bpy.data.images.new(mat_name + "_Alb", width=S, height=S, alpha=True)
    img_alb.pixels.foreach_set(alb.ravel())
    img_alb.pack()

    img_emi = bpy.data.images.new(mat_name + "_Emi", width=S, height=S, alpha=True)
    img_emi.pixels.foreach_set(emi.ravel())
    img_emi.pack()

    mat = bpy.data.materials.new(name=mat_name)
    nt = mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.62
    bsdf.inputs["Metallic"].default_value = 0.16
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 1.0

    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = img_alb
    t_alb.interpolation = "Linear"

    t_emi = nt.nodes.new("ShaderNodeTexImage")
    t_emi.image = img_emi
    t_emi.interpolation = "Linear"

    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(t_emi.outputs["Color"], bsdf.inputs["Emission Color"])
    elif "Emission" in bsdf.inputs:
        nt.links.new(t_emi.outputs["Color"], bsdf.inputs["Emission"])
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    return mat


def band_uv(band_idx: int):
    v0 = (band_idx + 0.14) / 8.0
    v1 = (band_idx + 0.86) / 8.0
    return (0.04, v0, 0.96, v1)


B_DARK = 0
B_COAT = 1
B_STEEL = 4
B_CYAN = 5
B_GOLD = 6
B_CRIMSON = 7


# Authored along -Y (aim) and +Z (up), with the pistol grip at the origin.
CYBER_PARTS = (
    ((0.045, 0.041, 0.166), (0.0, 0.0, 0.0), B_DARK),
    ((0.070, 0.351, 0.090), (0.0, -0.1045, 0.111), B_STEEL),
    ((0.061, 0.085, 0.083), (0.0, 0.1125, 0.112), B_DARK),
    ((0.068, 0.320, 0.062), (0.0, -0.395, 0.112), B_DARK),
    ((0.081, 0.043, 0.082), (0.0, -0.5435, 0.112), B_STEEL),
    ((0.014, 0.306, 0.018), (-0.031, -0.383, 0.150), B_CYAN),
    ((0.014, 0.306, 0.018), (0.031, -0.383, 0.150), B_CYAN),
    ((0.038, 0.066, 0.031), (0.0, -0.124, 0.164), B_GOLD),
)

# Blade sections are (Y, half-spread, X half-width, Z half-width).
SHEARS_BLADE_PROFILE = (
    (-0.185, 0.012, 0.016, 0.037), (-0.28, 0.032, 0.017, 0.049),
    (-0.735, 0.081, 0.013, 0.036), (-1.105, 0.127, 0.008, 0.019),
    (-1.28, 0.151, 0.002, 0.003),
)
SHEARS_BLADE_HALF_SPACING = 0.017


def box_corners(size, taper_y):
    x, y, z = (length * 0.5 for length in size)
    tx, tz = x * taper_y, z * taper_y
    return ((-x, y, -z), (x, y, -z), (x, y, z), (-x, y, z),
            (-tx, -y, -tz), (tx, -y, -tz), (tx, -y, tz), (-tx, -y, tz))


def build_fallback_prop(name, material, *, calibrated_axes=None):
    """Build one static prop at its grip origin in Blender weapon coordinates."""
    import bmesh
    import bpy
    from mathutils import Euler, Matrix, Vector

    def add_wbox(bm, uv, size_xyz, center_xyz, band_idx, rot_e=(0.0, 0.0, 0.0), taper_y=1.0):
        u0, v0, u1, v1 = band_uv(band_idx)
        rot_m = Euler(rot_e, "XYZ").to_matrix()
        c = Vector(center_xyz)
        vs = [bm.verts.new(c + rot_m @ Vector(point)) for point in box_corners(size_xyz, taper_y)]
        for a, b, d, e in ((0,1,2,3), (4,7,6,5), (0,4,5,1), (2,6,7,3), (1,5,6,2), (3,7,4,0)):
            f = bm.faces.new((vs[a], vs[b], vs[d], vs[e]))
            for k, loop in enumerate(f.loops):
                loop[uv].uv = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))[k]

    def build_sword(bm, uv):
        add_hilt(bm, uv, guard_width=0.18, trim=B_GOLD)
        add_wbox(bm, uv, (0.022, 0.93, 0.068), (0.0, -0.565, 0.0), B_STEEL, taper_y=0.22)
        add_wbox(bm, uv, (0.028, 0.88, 0.032), (0.0, -0.545, 0.0), B_CYAN, taper_y=0.15)

    def build_cyber(bm, uv):
        for size, center, band in CYBER_PARTS:
            add_wbox(bm, uv, size, center, band)

    def build_occult(bm, uv):
        add_wbox(bm, uv, (0.028, 0.17, 0.025), (0, 0, -0.010), B_DARK)
        for side in (-1, 1):
            fold = (0, side * 0.23, 0)
            add_wbox(bm, uv, (0.120, 0.174, 0.018), (side * 0.061, 0, -0.010), B_DARK, rot_e=fold)
            add_wbox(bm, uv, (0.108, 0.158, 0.018), (side * 0.059, 0, 0.003), B_GOLD, rot_e=fold)
        add_wbox(bm, uv, (0.036, 0.075, 0.005), (0.02, -0.055, 0.069), B_GOLD, rot_e=(0.35, 0.2, 0.4))
        add_wbox(bm, uv, (0.028, 0.062, 0.005), (0.056, -0.025, 0.088), B_CYAN, rot_e=(-0.25, -0.3, -0.2))

    def build_tactical(bm, uv):
        add_hilt(bm, uv, guard_width=0.085, trim=B_STEEL)
        add_wbox(bm, uv, (0.046, 0.54, 0.052), (0.0, -0.375, 0.0), B_STEEL, taper_y=0.55)
        add_wbox(bm, uv, (0.052, 0.48, 0.022), (0.0, -0.390, 0.024), B_GOLD, taper_y=0.55)
        # The buckler starts past the guard, clear of the gripping hand.
        add_wbox(bm, uv, (0.13, 0.10, 0.046), (-0.055, -0.180, 0.0), B_STEEL)
        add_wbox(bm, uv, (0.045, 0.33, 0.28), (-0.110, -0.305, 0.04), B_COAT, rot_e=(0, 0.18, 0))
        add_wbox(bm, uv, (0.052, 0.22, 0.06), (-0.128, -0.305, 0.08), B_CYAN, rot_e=(0, 0.18, 0))

    def add_face(bm, uv, vertices, band):
        u0, v0, u1, v1 = band_uv(band)
        face = bm.faces.new(vertices)
        if len(vertices) == 4:
            coords = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
        else:
            coords = tuple(((u0 + u1 + (u1 - u0) * cos(tau * i / len(vertices))) * 0.5,
                            (v0 + v1 + (v1 - v0) * sin(tau * i / len(vertices))) * 0.5)
                           for i in range(len(vertices)))
        for loop, coord in zip(face.loops, coords):
            loop[uv].uv = coord

    def join_rings(bm, uv, first, second, band, crimson_edge=None):
        for i in range(len(first)):
            j = (i + 1) % len(first)
            add_face(bm, uv, (first[i], first[j], second[j], second[i]),
                     B_CRIMSON if i == crimson_edge else band)

    def add_octagonal_body(bm, uv, profile, bands, center=(0, 0, 0), rot_e=(0, 0, 0)):
        """Lathe a capped profile of (Z, radius) stations with flat facets."""
        origin = Vector(center)
        rotation = Euler(rot_e, "XYZ").to_matrix()
        rings = [
            [bm.verts.new(origin + rotation @ Vector((radius * cos(i * pi / 4),
                                                       radius * sin(i * pi / 4), z)))
             for i in range(8)]
            for z, radius in profile
        ]
        for first, second, band in zip(rings, rings[1:], bands):
            join_rings(bm, uv, first, second, band)
        add_face(bm, uv, tuple(reversed(rings[0])), bands[0])
        add_face(bm, uv, rings[-1], bands[-1])

    def add_iron_loop(bm, uv, center, radii, width, depth, sides, *,
                      rot_z=0, flat_bottom=None, flat_top=None):
        """Build a hollow iron ring in the XZ plane with optional flat rails."""
        origin = Vector(center)
        rotation = Euler((0, 0, rot_z), "XYZ").to_matrix()
        rings = []
        for offset, inset in ((-depth / 2, 0), (depth / 2, 0),
                              (depth / 2, width), (-depth / 2, width)):
            ring = []
            for i in range(sides):
                theta = tau * i / sides
                z = (radii[1] - inset) * sin(theta)
                if flat_bottom is not None:
                    z = max(z, flat_bottom + inset)
                if flat_top is not None:
                    z = min(z, flat_top - inset)
                point = ((radii[0] - inset) * cos(theta), offset, z)
                ring.append(bm.verts.new(origin + rotation @ Vector(point)))
            rings.append(ring)
        for i, first in enumerate(rings):
            join_rings(bm, uv, first, rings[(i + 1) % 4], B_STEEL if i in (1, 3) else B_DARK)

    def add_hilt(bm, uv, *, guard_width, trim):
        add_octagonal_body(bm, uv, ((-0.08, 0.017), (0.08, 0.017)), (B_DARK,),
                           rot_e=(pi / 2, 0, 0))
        add_wbox(bm, uv, (guard_width, 0.030, 0.056), (0, -0.095, 0), trim)
        add_wbox(bm, uv, (0.044, 0.050, 0.044), (0, 0.105, 0), trim)

    def build_shears(bm, uv):
        add_octagonal_body(bm, uv, ((-0.11, 0.022), (0.19, 0.022)), (B_DARK,),
                           rot_e=(pi / 2, 0, 0))
        add_iron_loop(bm, uv, (0, -0.005, 0.015), (0.105, 0.100), 0.017, 0.030, 16,
                      rot_z=pi / 2, flat_bottom=-0.026)
        add_iron_loop(bm, uv, (0, 0.055, -0.036), (0.045, 0.034), 0.010, 0.020, 12,
                      rot_z=pi / 2)
        add_octagonal_body(bm, uv, ((-0.035, 0.041), (-0.025, 0.049), (0.025, 0.049), (0.035, 0.041)),
                           (B_GOLD, B_GOLD, B_GOLD), center=(0, -0.21, 0), rot_e=(0, pi / 2, 0))
        for side in (-1, 1):
            rise = side * 0.034
            add_wbox(bm, uv, (0.029, hypot(0.115, rise), 0.028),
                     (side * SHEARS_BLADE_HALF_SPACING, -0.1525, rise / 2),
                     B_STEEL, rot_e=(atan2(rise, 0.115), 0, 0))

            # A bevel around each section gives the steel faces a distinct
            # cutting edge. The two tips splay apart from the brass pivot.
            rings = []
            for y, spread, x, z in SHEARS_BLADE_PROFILE:
                bevel = min(x, z) * 0.48
                section = ((-x + bevel, -z), (x - bevel, -z), (x, -z + bevel), (x, z - bevel),
                           (x - bevel, z), (-x + bevel, z), (-x, z - bevel), (-x, -z + bevel))
                rings.append([bm.verts.new((side * SHEARS_BLADE_HALF_SPACING + dx, y, side * spread + dz))
                              for dx, dz in section])
            cutting_edge = 0 if side == 1 else 4
            for i, (first, second) in enumerate(zip(rings, rings[1:])):
                join_rings(bm, uv, first, second, B_STEEL, cutting_edge if i > 0 else None)
            add_face(bm, uv, tuple(reversed(rings[0])), B_STEEL)
            add_face(bm, uv, rings[-1], B_STEEL)

    def build_lantern(bm, uv):
        add_iron_loop(bm, uv, (0, 0, -0.057), (0.096, 0.068), 0.012, 0.016, 16,
                      flat_top=0.063)
        add_octagonal_body(bm, uv, ((-0.085, 0.018), (0.085, 0.018)), (B_DARK,),
                           rot_e=(0, pi / 2, 0))
        body = (0, 0, -0.015)
        add_octagonal_body(bm, uv,
                           ((-0.245, 0.107), (-0.230, 0.120), (-0.211, 0.120),
                            (-0.191, 0.090), (-0.135, 0.040), (-0.110, 0.039)),
                           (B_STEEL, B_DARK, B_STEEL, B_DARK, B_STEEL), center=body)
        add_octagonal_body(bm, uv, ((-0.497, 0.086), (-0.370, 0.093), (-0.238, 0.086)),
                           (B_CRIMSON, B_CRIMSON), center=body)
        for i in (1, 3, 5, 7):
            theta = i * pi / 4
            add_wbox(bm, uv, (0.016, 0.018, 0.266), (0.101 * cos(theta), 0.101 * sin(theta), -0.382),
                     B_STEEL, rot_e=(0, 0, theta))
        add_octagonal_body(bm, uv,
                           ((-0.560, 0.092), (-0.547, 0.111), (-0.505, 0.118), (-0.491, 0.105)),
                           (B_DARK, B_DARK, B_STEEL), center=body)

    builder = {
        "weapon_sword": build_sword,
        "weapon_cyber": build_cyber,
        "weapon_occult": build_occult,
        "weapon_tactical": build_tactical,
        "inspector_shears": build_shears,
        "inspector_lantern": build_lantern,
    }[name]
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    try:
        builder(bm, bm.loops.layers.uv.new("UVMap"))
        axes = weapon_mesh_axes(name, calibrated_axes)
        if axes is not None:
            bm.transform(Matrix(axes).transposed().to_4x4())
        if name == "weapon_occult":
            # Measure the hover offset to the nearest edge of the tilted book.
            offset = Vector(weapon_mesh_offset(name))
            palm = offset.normalized()
            near_edge = min(vertex.co.dot(palm) for vertex in bm.verts)
            bm.transform(Matrix.Translation(offset - palm * near_edge))
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
    finally:
        bm.free()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


if __name__ == "__main__":
    from assemble_tokenhub_actors import main

    main(build_fallback_prop, build_prop_material)
