#!/usr/bin/env python3
"""Build the 28-module Station Zero GLB and its two scene layouts.

Use --layouts-only with standard Python to regenerate the JSON layouts.
Blender geometry uses meters and Z-up. glTF exports (x, z, -y) in Three.js.
"""

import argparse
import json
import math
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_GLB = REPO_ROOT / "sim" / "assets" / "kits" / "z01b_metro_kit.glb"
OUT_LAYOUT = REPO_ROOT / "sim" / "assets" / "kits" / "z01b_layout.json"
OUT_STATION_LAYOUT = OUT_LAYOUT.with_name("station_zero_layout.json")


def build_metro_ink_atlases():
    """
    Synthesize 1024x1024 Albedo + Emissive Mignola Heavy-Ink Texture Atlases
    organized as a 4x2 grid of 256x512 regions:
      Cell (0,0) u[0.00..0.25], v[0.50..1.00]: Glazed dark-teal subway ceramic tiles + heavy black mortar
      Cell (1,0) u[0.25..0.50], v[0.50..1.00]: Brushed dark gunmetal steel + inked rivets & edge wear
      Cell (2,0) u[0.50..0.75], v[0.50..1.00]: Cast dark concrete + Mignola shadow blocks & cracks
      Cell (3,0) u[0.75..1.00], v[0.50..1.00]: Warm ochre tactile warning studs + black ink grooves
      Cell (0,1) u[0.00..0.25], v[0.00..0.50]: Illuminated cyan transit route map & signage graphic
      Cell (1,1) u[0.25..0.50], v[0.00..0.50]: Crimson/amber AFC LED & clock dial face + hazard chevrons
      Cell (2,1) u[0.50..0.75], v[0.00..0.50]: Dark tinted booth glass + diagonal graphic comic reflection
      Cell (3,1) u[0.75..1.00], v[0.00..0.50]: Weathered dark timber / leather + brass trim & warm lamp glow
    """
    import bpy
    import numpy as np

    S = 1024
    alb = np.zeros((S, S, 4), dtype=np.float32)
    emi = np.zeros((S, S, 4), dtype=np.float32)
    alb[..., 3] = 1.0
    emi[..., 3] = 1.0

    def fill_rect(arr, x0, y0, x1, y1, rgb):
        arr[y0:y1, x0:x1, 0] = rgb[0]
        arr[y0:y1, x0:x1, 1] = rgb[1]
        arr[y0:y1, x0:x1, 2] = rgb[2]

    # --- Top row: v[0.5..1.0] -> y[512..1024] ---
    # Cell (0,0): Glazed subway ceramic brick tiles
    fill_rect(alb, 0, 512, 256, 1024, (0.13, 0.19, 0.24))
    for row in range(16):
        y0 = 512 + row * 32
        fill_rect(alb, 0, y0, 256, y0 + 4, (0.02, 0.03, 0.05))  # Heavy ink horizontal grout
        shift = (row % 2) * 32
        for col in range(-1, 5):
            x0 = max(0, min(256, col * 64 + shift))
            x1 = max(0, min(256, x0 + 4))
            fill_rect(alb, x0, y0, x1, y0 + 32, (0.02, 0.03, 0.05))  # Vertical ink grout
            hx0 = max(0, min(256, col * 64 + shift + 6))
            hx1 = max(0, min(256, col * 64 + shift + 58))
            if hx1 > hx0:
                fill_rect(alb, hx0, y0 + 24, hx1, y0 + 28, (0.24, 0.34, 0.41))  # Ceramic glaze highlight
    # Mignola grime shadow block at base of tile panel
    fill_rect(alb, 0, 512, 256, 568, (0.04, 0.06, 0.09))

    # Cell (1,0): Brushed gunmetal steel + inked panel seams
    fill_rect(alb, 256, 512, 512, 1024, (0.20, 0.25, 0.31))
    fill_rect(alb, 256, 512, 512, 524, (0.02, 0.03, 0.05))
    fill_rect(alb, 256, 1012, 512, 1024, (0.02, 0.03, 0.05))
    fill_rect(alb, 256, 512, 266, 1024, (0.02, 0.03, 0.05))
    fill_rect(alb, 502, 512, 512, 1024, (0.02, 0.03, 0.05))
    fill_rect(alb, 270, 760, 498, 768, (0.03, 0.04, 0.07))
    fill_rect(alb, 270, 768, 498, 774, (0.36, 0.43, 0.52))  # Crisp bevel highlight
    for ry in (548, 740, 796, 988):
        for rx in (284, 480):
            fill_rect(alb, rx - 4, ry - 4, rx + 4, ry + 4, (0.02, 0.03, 0.05))

    # Cell (2,0): Dark cast concrete + heavy-ink graphic shadow cuts
    fill_rect(alb, 512, 512, 768, 1024, (0.14, 0.17, 0.22))
    fill_rect(alb, 512, 512, 768, 600, (0.05, 0.07, 0.10))
    for cy in range(530, 1010, 64):
        fill_rect(alb, 512, cy, 768, cy + 4, (0.02, 0.03, 0.05))
    fill_rect(alb, 636, 512, 642, 1024, (0.02, 0.03, 0.05))

    # Cell (3,0): Ochre-amber tactile warning studs + black borders
    fill_rect(alb, 768, 512, 1024, 1024, (0.64, 0.46, 0.15))
    fill_rect(alb, 768, 512, 780, 1024, (0.02, 0.03, 0.05))
    fill_rect(alb, 1012, 512, 1024, 1024, (0.02, 0.03, 0.05))
    for sy in range(532, 1012, 32):
        for sx in range(792, 1008, 32):
            fill_rect(alb, sx - 8, sy - 8, sx + 8, sy + 8, (0.03, 0.04, 0.06))
            fill_rect(alb, sx - 5, sy - 5, sx + 5, sy + 5, (0.84, 0.63, 0.22))

    # --- Bottom row: v[0.0..0.5] -> y[0..512] ---
    # Cell (0,1): Illuminated cyan transit route lightbox & vending display
    fill_rect(alb, 0, 0, 256, 512, (0.06, 0.11, 0.16))
    fill_rect(alb, 16, 24, 240, 488, (0.12, 0.28, 0.36))
    # Glowing cyan transit lines & station nodes
    fill_rect(alb, 36, 420, 220, 456, (0.34, 0.84, 0.94))
    fill_rect(emi, 36, 420, 220, 456, (0.28, 0.78, 0.90))
    fill_rect(alb, 54, 120, 64, 380, (0.38, 0.88, 0.96))
    fill_rect(emi, 54, 120, 64, 380, (0.32, 0.82, 0.92))
    fill_rect(alb, 54, 240, 202, 250, (0.92, 0.68, 0.24))
    fill_rect(emi, 54, 240, 202, 250, (0.85, 0.58, 0.16))
    for ny in (140, 245, 350):
        fill_rect(alb, 48, ny - 8, 70, ny + 8, (0.95, 0.98, 1.0))
        fill_rect(emi, 48, ny - 8, 70, ny + 8, (0.85, 0.95, 1.0))

    # Cell (1,1): Crimson AFC barrier / clock face / amber spark & hazard stripes
    fill_rect(alb, 256, 0, 512, 512, (0.05, 0.06, 0.09))
    # Upper sub-band y[256..512]: Glowing clock face & cyan-gold hands
    fill_rect(alb, 280, 280, 488, 488, (0.08, 0.13, 0.18))
    fill_rect(alb, 296, 296, 472, 472, (0.78, 0.92, 0.96))
    fill_rect(emi, 296, 296, 472, 472, (0.48, 0.76, 0.86))
    fill_rect(alb, 378, 376, 390, 458, (0.03, 0.04, 0.06))  # 00:00 frozen hands
    fill_rect(emi, 378, 376, 390, 458, (0.0, 0.0, 0.0))
    # Lower sub-band y[0..256]: Crimson gate wing & amber spark strip
    fill_rect(alb, 268, 120, 500, 240, (0.72, 0.12, 0.18))
    fill_rect(emi, 280, 140, 488, 220, (0.52, 0.06, 0.10))
    fill_rect(alb, 268, 16, 500, 104, (0.96, 0.68, 0.18))
    fill_rect(emi, 268, 16, 500, 104, (0.92, 0.58, 0.12))

    # Cell (2,1): Dark booth architectural glass + crisp comic diagonal reflection slash
    fill_rect(alb, 512, 0, 768, 512, (0.09, 0.16, 0.22))
    fill_rect(alb, 512, 0, 768, 14, (0.02, 0.03, 0.05))
    fill_rect(alb, 512, 498, 768, 512, (0.02, 0.03, 0.05))
    for i in range(0, 220, 4):
        x0 = 530 + i
        y0 = 80 + int(i * 1.4)
        if x0 + 18 < 760 and y0 + 28 < 490:
            fill_rect(alb, x0, y0, x0 + 16, y0 + 24, (0.32, 0.54, 0.66))
            fill_rect(emi, x0, y0, x0 + 16, y0 + 24, (0.06, 0.14, 0.18))

    # Cell (3,1): Aged dark walnut / battered leather + warm desk lamp & evidence paper
    fill_rect(alb, 768, 0, 1024, 512, (0.20, 0.13, 0.10))
    for wy in range(256, 512, 28):
        fill_rect(alb, 768, wy, 1024, wy + 4, (0.03, 0.02, 0.02))
    # Lower half y[0..240]: Warm amber booth lamp & pale evidence ticket paper
    fill_rect(alb, 780, 120, 1012, 236, (0.94, 0.78, 0.44))
    fill_rect(emi, 780, 120, 1012, 236, (0.82, 0.60, 0.24))
    fill_rect(alb, 780, 12, 1012, 108, (0.86, 0.80, 0.68))
    fill_rect(emi, 780, 12, 1012, 108, (0.18, 0.15, 0.10))

    # New swatches use the gutters between the original UV rectangles.
    def swatch(rect, color, emission=(0.0, 0.0, 0.0)):
        fill_rect(alb, *rect, color)
        fill_rect(emi, *rect, emission)

    swatch((780, 232, 1016, 264), (0.025, 0.031, 0.038))
    for row in range(232, 264):
        for x in range(744, 1016, 32):
            left = x + abs(row - 248)
            if left < 1016 and left + 16 > 780:
                fill_rect(alb, max(780, left), row, min(1016, left + 16), row + 1, (0.93, 0.65, 0.16))

    swatch((780, 105, 1016, 121), (0.41, 0.17, 0.075))
    for row in (107, 112, 117):
        fill_rect(alb, 780, row, 1016, row + 1, (0.79, 0.38, 0.13))

    swatch((12, 490, 156, 512), (0.23, 0.021, 0.045), (0.25, 0.01, 0.021))
    swatch((12, 496, 156, 508), (0.51, 0.045, 0.095), (0.65, 0.025, 0.07))
    for x in (42, 84, 126):
        for row in range(493, 511):
            fill_rect(alb, x - row + 493, row, x - row + 497, row + 1, (0.75, 0.19, 0.23))

    swatch((168, 490, 324, 512), (0.018, 0.07, 0.052), (0.0, 0.06, 0.032))
    for row in (495, 501, 507):
        fill_rect(alb, 168, row, 324, row + 1, (0.05, 0.15, 0.11))
    for x in range(170, 322):
        beat = x % 40
        row = 500 + round(7 * max(0, 1 - abs(beat - 18) / 4) - 4 * max(0, 1 - abs(beat - 25) / 4))
        swatch((x, row, x + 1, row + 2), (0.27, 0.93, 0.57), (0.16, 0.83, 0.42))

    swatch((336, 490, 504, 512), (0.075, 0.042, 0.018))
    digit = ("111", "101", "101", "101", "111")
    for start in (386, 426):
        for row, pixels in enumerate(reversed(digit)):
            for col, pixel in enumerate(pixels):
                if pixel == "1":
                    x, y = start + col * 9, 493 + row * 3
                    swatch((x, y, x + 9, y + 3), (1.0, 0.76, 0.29), (0.94, 0.62, 0.15))

    img_alb = bpy.data.images.new("MetroHeavyInkAlbedo", width=S, height=S, alpha=True)
    img_alb.pixels.foreach_set(alb.ravel())
    img_alb.pack()

    img_emi = bpy.data.images.new("MetroHeavyInkEmissive", width=S, height=S, alpha=True)
    img_emi.pixels.foreach_set(emi.ravel())
    img_emi.pack()

    mat = bpy.data.materials.new(name="Mat_MetroHeavyInk")
    nt = mat.node_tree
    nt.nodes.clear()

    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.66
    bsdf.inputs["Metallic"].default_value = 0.22
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 1.0

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = img_alb
    tex_alb.interpolation = "Closest"

    tex_emi = nt.nodes.new("ShaderNodeTexImage")
    tex_emi.image = img_emi
    tex_emi.interpolation = "Linear"

    nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(tex_emi.outputs["Color"], bsdf.inputs["Emission Color"])
    elif "Emission" in bsdf.inputs:
        nt.links.new(tex_emi.outputs["Color"], bsdf.inputs["Emission"])
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    return mat


# UV cell mapping constants: (u0, v0, u1, v1)
UV_CERAMIC  = (0.01, 0.52, 0.24, 0.98)
UV_STEEL    = (0.26, 0.52, 0.49, 0.98)
UV_CONCRETE = (0.51, 0.52, 0.74, 0.98)
UV_TACTILE  = (0.76, 0.52, 0.99, 0.98)
UV_SIGN_CYN = (0.02, 0.03, 0.23, 0.47)
UV_CLOCK    = (0.28, 0.55 * 0.5, 0.47, 0.95 * 0.5)
UV_CRIMSON  = (0.27, 0.24, 0.48, 0.46)
UV_AMBER    = (0.27, 0.04, 0.48, 0.19)
UV_GLASS    = (0.52, 0.03, 0.74, 0.48)
UV_WOOD     = (0.77, 0.26, 0.98, 0.48)
UV_LAMP     = (0.77, 0.12, 0.98, 0.22)
UV_PAPER    = (0.77, 0.02, 0.98, 0.10)

# Pixel coordinates leave filtering margins inside the added atlas swatches.
UV_HAZARD = tuple(p / 1024 for p in (784, 235, 1012, 261))
UV_COPPER = tuple(p / 1024 for p in (784, 107, 1012, 119))
UV_TRAIN_WINDOW = tuple(p / 1024 for p in (15, 492, 153, 510))
UV_CRT = tuple(p / 1024 for p in (171, 492, 321, 510))
UV_PLATFORM_00 = tuple(p / 1024 for p in (339, 492, 501, 510))
UV_INK = tuple(p / 1024 for p in (280, 514, 484, 520))
UV_AMBER_LED = tuple(p / 1024 for p in (276, 28, 492, 84))
UV_RED_LED = tuple(p / 1024 for p in (286, 149, 482, 213))


def add_beveled_box(bm, uv_layer, size_xyz, center_xyz, uv_rect, bevel_amt=0.025, rot_euler=(0.0, 0.0, 0.0)):
    import bmesh
    from mathutils import Euler

    sx, sy, sz = size_xyz
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=verts)

    if bevel_amt > 0.001:
        edges = list({e for v in verts for e in v.link_edges})
        bres = bmesh.ops.bevel(
            bm,
            geom=verts + edges,
            offset=min(bevel_amt, min(sx, sy, sz) * 0.22),
            offset_type="OFFSET",
            segments=1,
            affect="EDGES",
        )
        verts = bres["verts"]

    rot_m = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=rot_m, verts=verts)
    bmesh.ops.translate(bm, vec=center_xyz, verts=verts)

    u0, v0, u1, v1 = uv_rect
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        n = f.normal
        for loop in f.loops:
            co = loop.vert.co
            if abs(n.z) > 0.7:
                u_t = (co.x * 0.5 + 0.5) % 1.0
                v_t = (co.y * 0.5 + 0.5) % 1.0
            elif abs(n.x) >= abs(n.y):
                u_t = (co.y * 0.5 + 0.5) % 1.0
                v_t = (co.z * 0.35) % 1.0
            else:
                u_t = (co.x * 0.5 + 0.5) % 1.0
                v_t = (co.z * 0.35) % 1.0
            loop[uv_layer].uv = (u0 + u_t * (u1 - u0), v0 + v_t * (v1 - v0))


def add_cylinder_part(bm, uv_layer, radius, depth, segments, center_xyz, uv_rect, rot_euler=(0.0, 0.0, 0.0)):
    import bmesh
    from mathutils import Euler

    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    verts = ret["verts"]
    rot_m = Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=rot_m, verts=verts)
    bmesh.ops.translate(bm, vec=center_xyz, verts=verts)

    u0, v0, u1, v1 = uv_rect
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        for loop in f.loops:
            co = loop.vert.co
            ang = (math.atan2(co.y - center_xyz[1], co.x - center_xyz[0]) / (2 * math.pi)) + 0.5
            zt = clamp01((co.z - (center_xyz[2] - depth * 0.5)) / max(0.01, depth))
            loop[uv_layer].uv = (u0 + ang * (u1 - u0), v0 + zt * (v1 - v0))


def clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def finalize_module(name, bm, mat, offset_x=0.0):
    import bpy

    me = bpy.data.meshes.new(name + "_Mesh")
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = False
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    # Keep object at origin (0,0,0) inside GLB so cloned instances spawn at exact world coordinates!
    obj.location = (0.0, 0.0, 0.0)
    bpy.context.collection.objects.link(obj)
    return obj


def build_all_modules(mat):
    import bmesh
    import numpy as np

    modules = []

    # 1. mod_pier_ceramic_2x2 (Blender Z-up -> exported glTF Y-up automatically!)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_beveled_box(bm, uv, (1.88, 1.04, 0.28), (0.0, 0.0, 0.14), UV_STEEL, 0.03)
    add_beveled_box(bm, uv, (1.76, 0.92, 2.86), (0.0, 0.0, 1.71), UV_CERAMIC, 0.04)
    add_beveled_box(bm, uv, (1.92, 1.08, 0.24), (0.0, 0.0, 3.24), UV_CONCRETE, 0.03)
    # Steel collar bands
    add_beveled_box(bm, uv, (1.82, 0.98, 0.08), (0.0, 0.0, 1.12), UV_STEEL, 0.015)
    add_beveled_box(bm, uv, (1.82, 0.98, 0.08), (0.0, 0.0, 2.42), UV_STEEL, 0.015)
    # Front & Back illuminated subway route-map lightboxes
    for sy in (-0.49, 0.49):
        add_beveled_box(bm, uv, (1.16, 0.08, 1.08), (0.0, sy, 1.76), UV_STEEL, 0.015)
        add_beveled_box(bm, uv, (1.02, 0.09, 0.94), (0.0, sy * 1.02, 1.76), UV_SIGN_CYN, 0.005)
    modules.append(finalize_module("mod_pier_ceramic_2x2", bm, mat))

    # 2. mod_afc_turnstile (Intact subway ticket gate)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_beveled_box(bm, uv, (0.34, 1.42, 0.96), (0.0, 0.0, 0.48), UV_STEEL, 0.035)
    add_beveled_box(bm, uv, (0.36, 1.46, 0.10), (0.0, 0.0, 0.05), UV_CONCRETE, 0.015)
    # Angled card-reader nose & glowing pass indicator
    add_beveled_box(bm, uv, (0.28, 0.34, 0.14), (0.0, 0.52, 0.98), UV_STEEL, 0.02, rot_euler=(0.38, 0.0, 0.0))
    add_beveled_box(bm, uv, (0.20, 0.22, 0.04), (0.0, 0.54, 1.04), UV_SIGN_CYN, 0.005, rot_euler=(0.38, 0.0, 0.0))
    add_beveled_box(bm, uv, (0.18, 0.04, 0.12), (0.0, 0.72, 0.74), UV_SIGN_CYN, 0.005)
    # Retractable crimson barrier paddles (left & right)
    add_beveled_box(bm, uv, (0.36, 0.04, 0.62), (0.34, 0.06, 0.54), UV_CRIMSON, 0.008)
    add_beveled_box(bm, uv, (0.36, 0.04, 0.62), (-0.34, 0.06, 0.54), UV_CRIMSON, 0.008)
    modules.append(finalize_module("mod_afc_turnstile", bm, mat))

    # 3. mod_afc_turnstile_breached (Violently sheared gate at walkable breach)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_beveled_box(bm, uv, (0.34, 1.38, 0.72), (0.0, 0.0, 0.36), UV_STEEL, 0.03)
    add_beveled_box(bm, uv, (0.32, 0.58, 0.22), (0.03, -0.22, 0.80), UV_STEEL, 0.02, rot_euler=(0.24, -0.32, 0.15))
    add_beveled_box(bm, uv, (0.16, 0.24, 0.08), (0.05, 0.36, 0.75), UV_AMBER, 0.01)  # Short-circuiting amber spark core
    # Snapped paddle & steel arm lying on floor beside pedestal
    add_beveled_box(bm, uv, (0.44, 0.24, 0.03), (0.32, 0.25, 0.02), UV_CRIMSON, 0.005, rot_euler=(0.0, 0.0, 0.52))
    add_cylinder_part(bm, uv, 0.025, 0.78, 8, (0.28, -0.15, 0.03), UV_STEEL, rot_euler=(1.57, 0.0, 0.68))
    modules.append(finalize_module("mod_afc_turnstile_breached", bm, mat))

    # 4. mod_service_booth (Octagonal chamfered glass & steel customer service booth)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_beveled_box(bm, uv, (2.76, 1.56, 1.02), (0.0, 0.0, 0.51), UV_CERAMIC, 0.08)
    add_beveled_box(bm, uv, (2.92, 1.72, 0.10), (0.0, 0.0, 1.04), UV_STEEL, 0.03)  # Counter ledge
    add_beveled_box(bm, uv, (2.64, 1.46, 1.08), (0.0, 0.0, 1.62), UV_GLASS, 0.06)  # Tinted glass bay
    # Mullion steel corner pillars
    for px in (-1.28, -0.45, 0.45, 1.28):
        for py in (-0.72, 0.72):
            add_beveled_box(bm, uv, (0.07, 0.07, 1.12), (px, py, 1.62), UV_STEEL, 0.01)
    # Illuminated cyan canopy frieze + roof
    add_beveled_box(bm, uv, (2.88, 1.68, 0.28), (0.0, 0.0, 2.28), UV_STEEL, 0.04)
    add_beveled_box(bm, uv, (2.92, 1.71, 0.10), (0.0, 0.0, 2.28), UV_SIGN_CYN, 0.01)
    # Warm interior desk lamp silhouette visible inside booth
    add_cylinder_part(bm, uv, 0.16, 0.22, 10, (-0.55, 0.15, 1.32), UV_LAMP)
    modules.append(finalize_module("mod_service_booth", bm, mat))

    # 5. mod_security_xray (Baggage X-ray scanner + operator desk + walk-through detector arch)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # Conveyor roller bed
    add_beveled_box(bm, uv, (2.36, 0.86, 0.54), (-0.35, 0.0, 0.27), UV_STEEL, 0.025)
    add_beveled_box(bm, uv, (2.42, 0.72, 0.06), (-0.35, 0.0, 0.56), UV_CONCRETE, 0.01)
    # Lead-shielded X-ray inspection chamber
    add_beveled_box(bm, uv, (1.16, 0.96, 0.96), (-0.35, 0.0, 1.04), UV_STEEL, 0.035)
    add_beveled_box(bm, uv, (1.20, 0.99, 0.12), (-0.35, 0.0, 1.38), UV_AMBER, 0.01)
    # Operator monitor console
    add_beveled_box(bm, uv, (0.56, 0.52, 1.08), (-0.35, -0.68, 0.54), UV_STEEL, 0.02)
    add_beveled_box(bm, uv, (0.48, 0.08, 0.34), (-0.35, -0.62, 1.24), UV_SIGN_CYN, 0.01, rot_euler=(-0.22, 0.0, 0.0))
    # Walk-through metal detector arch beside conveyor
    add_beveled_box(bm, uv, (0.14, 0.68, 2.12), (1.02, 0.0, 1.06), UV_STEEL, 0.018)
    add_beveled_box(bm, uv, (0.14, 0.68, 2.12), (1.88, 0.0, 1.06), UV_STEEL, 0.018)
    add_beveled_box(bm, uv, (1.02, 0.72, 0.22), (1.45, 0.0, 2.16), UV_STEEL, 0.02)
    add_beveled_box(bm, uv, (0.76, 0.74, 0.08), (1.45, 0.0, 2.16), UV_SIGN_CYN, 0.005)
    modules.append(finalize_module("mod_security_xray", bm, mat))

    # 6. mod_clock_totem (Monumental 4-faced "00:00" B1 Concourse Clock Totem)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_beveled_box(bm, uv, (1.42, 1.42, 0.26), (0.0, 0.0, 0.13), UV_CONCRETE, 0.04)
    add_beveled_box(bm, uv, (1.08, 1.08, 0.32), (0.0, 0.0, 0.42), UV_STEEL, 0.03)
    add_beveled_box(bm, uv, (0.64, 0.64, 1.88), (0.0, 0.0, 1.52), UV_STEEL, 0.035)
    # 4-sided clock housing head
    add_beveled_box(bm, uv, (0.96, 0.96, 0.88), (0.0, 0.0, 2.86), UV_STEEL, 0.04)
    for dx, dy, rz in ((0, 0.49, 0), (0, -0.49, 0), (0.49, 0, 1.5708), (-0.49, 0, 1.5708)):
        add_beveled_box(bm, uv, (0.68, 0.05, 0.68), (dx, dy, 2.86), UV_CLOCK, 0.008, rot_euler=(0.0, 0.0, rz))
    add_beveled_box(bm, uv, (1.08, 1.08, 0.16), (0.0, 0.0, 3.38), UV_WOOD, 0.025)
    modules.append(finalize_module("mod_clock_totem", bm, mat))

    # 7. mod_bench_iron (Cast-iron & dark slat commuter bench)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    for lx in (-0.96, 0.0, 0.96):
        add_beveled_box(bm, uv, (0.09, 0.62, 0.44), (lx, 0.0, 0.22), UV_STEEL, 0.015)
        add_beveled_box(bm, uv, (0.08, 0.10, 0.44), (lx, -0.26, 0.62), UV_STEEL, 0.015, rot_euler=(-0.18, 0.0, 0.0))
    for sy in (-0.18, 0.0, 0.18):
        add_beveled_box(bm, uv, (2.28, 0.13, 0.05), (0.0, sy, 0.45), UV_WOOD, 0.01)
    for bz in (0.62, 0.78):
        add_beveled_box(bm, uv, (2.28, 0.05, 0.12), (0.0, -0.27, bz), UV_WOOD, 0.01, rot_euler=(-0.18, 0.0, 0.0))
    modules.append(finalize_module("mod_bench_iron", bm, mat))

    # 8. mod_vending_kiosk (Shuttered kiosk + glowing cyan transit supply machine)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    # Shuttered kiosk bay
    add_beveled_box(bm, uv, (1.68, 1.12, 2.24), (-0.48, 0.0, 1.12), UV_CERAMIC, 0.035)
    add_beveled_box(bm, uv, (1.44, 0.08, 1.18), (-0.48, 0.55, 1.28), UV_STEEL, 0.015)  # Half-lowered steel shutter
    add_beveled_box(bm, uv, (1.44, 0.12, 0.34), (-0.48, 0.50, 0.56), UV_LAMP, 0.01)   # Warm counter slit glow
    # Adjacent glowing cyan vending machine
    add_beveled_box(bm, uv, (0.92, 0.96, 2.08), (0.88, 0.04, 1.04), UV_STEEL, 0.03)
    add_beveled_box(bm, uv, (0.72, 0.06, 1.24), (0.88, 0.51, 1.26), UV_SIGN_CYN, 0.008)
    modules.append(finalize_module("mod_vending_kiosk", bm, mat))

    # 9. mod_overhead_sign (Ceiling-suspended illuminated transit gantry)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_beveled_box(bm, uv, (4.60, 0.24, 0.82), (0.0, 0.0, 2.86), UV_STEEL, 0.025)
    for sy in (-0.13, 0.13):
        add_beveled_box(bm, uv, (4.36, 0.03, 0.64), (0.0, sy, 2.86), UV_SIGN_CYN, 0.005)
    for rx in (-1.75, 1.75):
        add_cylinder_part(bm, uv, 0.035, 1.10, 8, (rx, 0.0, 3.78), UV_STEEL)
    modules.append(finalize_module("mod_overhead_sign", bm, mat))

    # 10. mod_tactile_strip_4m (Raised amber tactile warning strip)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_beveled_box(bm, uv, (3.96, 0.54, 0.022), (0.0, 0.0, 0.011), UV_TACTILE, 0.006)
    modules.append(finalize_module("mod_tactile_strip_4m", bm, mat))

    # 11. mod_drain_grate_2m (Recessed dark iron floor drainage grate)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_beveled_box(bm, uv, (1.76, 0.88, 0.020), (0.0, 0.0, 0.010), UV_STEEL, 0.005)
    for gx in np.linspace(-0.72, 0.72, 9):
        add_beveled_box(bm, uv, (0.06, 0.74, 0.026), (float(gx), 0.0, 0.013), UV_CONCRETE, 0.003)
    modules.append(finalize_module("mod_drain_grate_2m", bm, mat))

    # 12. mod_clue_briefcase (Forensic spilled leather briefcase + ticket stubs + tipped stanchion)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    add_beveled_box(bm, uv, (0.58, 0.40, 0.13), (-0.18, 0.08, 0.065), UV_WOOD, 0.018, rot_euler=(0.0, 0.0, 0.42))
    add_beveled_box(bm, uv, (0.56, 0.38, 0.05), (-0.28, -0.06, 0.21), UV_WOOD, 0.012, rot_euler=(-0.68, 0.12, 0.42))
    # Spilled ticket stubs
    for tx, ty, tr in ((0.22, 0.18, 0.3), (0.38, -0.08, -0.5), (0.12, -0.26, 0.8)):
        add_beveled_box(bm, uv, (0.18, 0.11, 0.012), (tx, ty, 0.008), UV_PAPER, 0.002, rot_euler=(0.0, 0.0, tr))
    # Tipped yellow-black security stanchion
    add_cylinder_part(bm, uv, 0.16, 0.05, 12, (-0.58, -0.34, 0.14), UV_STEEL, rot_euler=(1.32, 0.25, -0.45))
    add_cylinder_part(bm, uv, 0.042, 0.88, 10, (-0.24, -0.42, 0.09), UV_AMBER, rot_euler=(1.46, 0.25, -0.45))
    modules.append(finalize_module("mod_clue_briefcase", bm, mat))

    modules.extend(geometry.to_blender(name, mat) for name, geometry in build_new_module_meshes())
    return modules


class ModuleMesh:
    """Flat faces and per-part UVs. Geometry stays inspectable without Blender."""

    def __init__(self):
        self.vertices = []
        self.faces = []
        self.face_uvs = []

    def add_rings(self, rings, center, uv_rect, rotation):
        # Rings wind counterclockwise from below to above. The UVs are
        # projected in part space, so a tilted screen shows the whole graphic.
        vertices = [point for ring in rings for point in ring]
        sides = len(rings[0])
        last = len(vertices) - sides
        faces = [tuple(reversed(range(sides)))]
        for lower in range(0, last, sides):
            for i in range(sides):
                j = (i + 1) % sides
                faces.append((lower + i, lower + j, lower + j + sides, lower + i + sides))
        faces.append(tuple(range(last, len(vertices))))

        start = len(self.vertices)
        minima = tuple(map(min, zip(*vertices)))
        maxima = tuple(map(max, zip(*vertices)))
        for face in faces:
            self.faces.append(tuple(start + i for i in face))
            self.face_uvs.append(self.project_uvs(vertices, face, minima, maxima, uv_rect))

        (sx, sy, sz), (cx, cy, cz) = (tuple(f(a) for a in rotation) for f in (math.sin, math.cos))
        px, py, pz = center
        for x, y, z in vertices:
            y, z = y * cx - z * sx, y * sx + z * cx
            x, z = x * cy + z * sy, z * cy - x * sy
            self.vertices.append((px + x * cz - y * sz, py + x * sz + y * cz, pz + z))

    @staticmethod
    def project_uvs(vertices, face, minima, maxima, rect):
        a, b, c = (vertices[i] for i in face[:3])
        ax, ay, az = (v - u for u, v in zip(a, b))
        bx, by, bz = (v - u for u, v in zip(a, c))
        nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
        if abs(nz) >= max(abs(nx), abs(ny)):
            u_axis, v_axis, flip = 0, 1, nz < 0
        elif abs(nx) >= abs(ny):
            u_axis, v_axis, flip = 1, 2, nx < 0
        else:
            u_axis, v_axis, flip = 0, 2, ny > 0
        u0, v0, u1, v1 = rect
        coords = []
        for i in face:
            point = vertices[i]
            u = (point[u_axis] - minima[u_axis]) / (maxima[u_axis] - minima[u_axis])
            v = (point[v_axis] - minima[v_axis]) / (maxima[v_axis] - minima[v_axis])
            coords.append((u0 + (u1 - u0) * (1 - u if flip else u), v0 + (v1 - v0) * v))
        return coords

    def box(self, size, center, uv_rect, chamfer=0.025, rotation=(0, 0, 0), rim=0, top_offset=(0, 0)):
        """Clip the vertical corners, optionally beveling the top and bottom rims."""
        w, d, h = size
        hx, hy, hz = w / 2, d / 2, h / 2

        def ring(x, y, z, dx=0, dy=0):
            cut = min(chamfer, x * 0.6, y * 0.6)
            if cut:
                outline = (
                    (-x + cut, -y), (x - cut, -y), (x, -y + cut), (x, y - cut),
                    (x - cut, y), (-x + cut, y), (-x, y - cut), (-x, -y + cut),
                )
            else:
                outline = ((-x, -y), (x, -y), (x, y), (-x, y))
            return [(vx + dx, vy + dy, z) for vx, vy in outline]

        if rim:
            rings = [
                ring(hx - rim, hy - rim, -hz),
                ring(hx, hy, -hz + rim),
                ring(hx, hy, hz - rim),
                ring(hx - rim, hy - rim, hz),
            ]
        else:
            rings = [ring(hx, hy, -hz), ring(hx, hy, hz, *top_offset)]
        self.add_rings(rings, center, uv_rect, rotation)

    def round_part(self, profile, center, uv_rect, sides=8, rotation=(0, 0, 0)):
        """Build a faceted part from bottom-up (height, radius) pairs."""
        angles = [math.tau * i / sides for i in range(sides)]
        rings = [
            [(radius * math.cos(a), radius * math.sin(a), z) for a in angles]
            for z, radius in profile
        ]
        self.add_rings(rings, center, uv_rect, rotation)

    def cylinder(self, radius, depth, center, uv_rect, sides=8, rotation=(0, 0, 0)):
        self.round_part(((-depth / 2, radius), (depth / 2, radius)), center, uv_rect, sides, rotation)

    def to_blender(self, name, mat):
        import bpy

        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        uv = mesh.uv_layers.new(name="UVMap")
        for face, coords in zip(mesh.polygons, self.face_uvs):
            face.use_smooth = False
            for index, coord in zip(face.loop_indices, coords):
                uv.data[index].uv = coord
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj


def build_platform_pillar(mesh):
    mesh.box((1.92, 1.06, 0.24), (0, 0, 0.12), UV_CONCRETE, 0.09, rim=0.025)
    mesh.box((1.16, 0.80, 2.98), (0, 0, 1.70), UV_STEEL, 0.06)
    mesh.box((1.27, 0.91, 0.30), (0, 0, 0.52), UV_HAZARD, 0.045)
    for direction in (-1, 1):
        mesh.box((0.25, 0.68, 0.52), (direction * 0.49, 0, 2.96), UV_STEEL,
                 top_offset=(direction * 0.31, 0))
    mesh.box((1.92, 1.06, 0.18), (0, 0, 3.33), UV_STEEL, 0.055, rim=0.022)
    for side in (-1, 1):
        mesh.box((0.80, 0.11, 0.38), (0, side * 0.45, 2.42), UV_INK)
        mesh.box((0.68, 0.03, 0.27), (0, side * 0.515, 2.42), UV_PLATFORM_00, 0)
        for x in (-0.46, 0.46):
            for z in (0.84, 2.96):
                mesh.cylinder(0.043, 0.035, (x, side * 0.401, z), UV_COPPER, 6, (math.pi / 2, 0, 0))


def build_waiting_shelter(mesh):
    # The rear glazing is on the -X side. The bench faces the rails to +X.
    mesh.box((1.08, 2.94, 0.075), (0, 0, 0.0375), UV_CONCRETE, 0.06)
    mesh.box((0.09, 2.82, 1.94), (-0.465, 0, 1.18), UV_GLASS)
    for y in (-1.39, 0, 1.39):
        mesh.box((0.13, 0.075, 2.32), (-0.445, y, 1.17), UV_STEEL, 0.008)
    for y in (-1.38, 1.38):
        mesh.box((0.84, 0.10, 0.16), (0, y, 2.32), UV_STEEL)
        mesh.box((0.42, 0.065, 1.13), (-0.24, y, 1.50), UV_GLASS, 0.008)
        mesh.box((0.29, 0.14, 0.46), (-0.14, y * 0.73, 0.23), UV_STEEL)
    mesh.box((1.08, 2.94, 0.19), (0, 0, 2.425), UV_STEEL, 0.055, rim=0.022)
    mesh.box((0.036, 2.78, 0.036), (0.522, 0, 2.40), UV_AMBER_LED, 0)
    mesh.box((0.42, 2.18, 0.08), (-0.16, 0, 0.48), UV_WOOD)
    mesh.box((0.075, 2.18, 0.26), (-0.343, 0, 0.68), UV_WOOD)
    mesh.box((0.07, 0.68, 0.56), (-0.382, -0.55, 1.67), UV_INK)
    mesh.box((0.018, 0.59, 0.46), (-0.342, -0.55, 1.67), UV_SIGN_CYN, 0)


def build_boarding_barricade(mesh):
    mesh.box((1.88, 0.94, 0.16), (0, 0, 0.08), UV_STEEL, 0.09, rim=0.02)
    mesh.box((1.76, 0.76, 0.77), (0, 0, 0.50), UV_CONCRETE, 0.12, rim=0.05)
    mesh.box((1.8, 0.78, 0.19), (0, 0, 0.79), UV_HAZARD, 0.08)
    for x in (-0.70, 0.54):
        mesh.box((0.18, 0.26, 0.09), (x, 0, 0.92), UV_STEEL)
        mesh.cylinder(0.04, 0.16, (x, 0, 1.025), UV_STEEL, 6)
        for y in (-0.27, 0.27):
            mesh.cylinder(0.034, 0.024, (x, y, 0.169), UV_COPPER, 6)
    mesh.cylinder(0.058, 1.46, (-0.08, 0, 1.10), UV_STEEL, 8, (0, math.pi / 2, 0))
    mesh.cylinder(0.12, 0.085, (0.72, -0.22, 0.90), UV_INK)
    mesh.round_part(((0, 0.093), (0.21, 0.093), (0.28, 0.064)),
                    (0.72, -0.22, 0.94), UV_AMBER_LED)


def build_stationmaster_cabin(mesh):
    mesh.box((4.50, 4.50, 0.96), (0, 0, 0.48), UV_STEEL, 0.38, rim=0.04)
    mesh.box((4.44, 4.44, 0.13), (0, 0, 0.99), UV_STEEL, 0.37)
    mesh.box((4.38, 0.12, 1.43), (0, 2.11, 1.69), UV_GLASS, 0.04)
    for side in (-1, 1):
        mesh.box((0.16, 3.98, 1.42), (side * 2.10, 0, 1.69), UV_GLASS, 0.04)
        for y in (-2.05, 2.05):
            mesh.box((0.22, 0.23, 1.42), (side * 2.02, y, 1.69), UV_STEEL, 0)
        mesh.box((0.20, 2.52, 0.72), (side * 2.11, 0.13, 1.42), UV_INK)
        for z in (1.20, 1.36, 1.52, 1.68):
            mesh.box((0.095, 2.42, 0.062), (side * 2.216, 0.13, z), UV_STEEL, 0)
        mesh.box((1.35, 0.14, 1.38), (side * 1.36, -2.11, 1.69), UV_GLASS, 0.055)
        mesh.box((0.13, 0.19, 1.40), (side * 0.68, -2.14, 1.70), UV_STEEL)
    # Recess the CRT into the central observation bay, between the opaque panes.
    mesh.box((1.40, 0.20, 1.32), (0, -1.57, 1.65), UV_GLASS)
    mesh.box((0.50, 0.25, 0.40), (0.27, -1.78, 1.36), UV_INK)
    mesh.box((0.40, 0.018, 0.29), (0.27, -1.916, 1.37), UV_CRT, 0)
    mesh.box((4.50, 0.17, 0.25), (0, -2.16, 2.30), UV_STEEL, 0.085)
    mesh.box((4.03, 0.024, 0.145), (0, -2.258, 2.30), UV_AMBER_LED, 0)
    mesh.box((1.48, 0.025, 0.185), (0, -2.278, 2.30), UV_PLATFORM_00, 0)
    mesh.box((4.65, 4.65, 0.20), (0, 0, 2.49), UV_STEEL, 0.43, rim=0.035)
    for x in (-1.55, -0.78, 0, 0.78, 1.55):
        mesh.box((0.08, 3.98, 0.08), (x, 0, 2.62), UV_STEEL, 0)


def build_rail_track(mesh):
    mesh.box((3.60, 7.96, 0.085), (0, 0, 0.0425), UV_CONCRETE, 0.07)
    for i in range(12):
        y = (i - 5.5) * 0.65
        mesh.box((2.93, 0.25, 0.102), (0, y, 0.131), UV_WOOD if i % 3 else UV_CONCRETE)
        if i % 2 == 0:
            mesh.box((0.35, 0.25, 0.09), (1.25, y, 0.215), UV_CERAMIC)
    for x in (-0.77, 0.77):
        mesh.box((0.24, 7.96, 0.065), (x, 0, 0.215), UV_INK, 0.014)
        mesh.box((0.12, 7.96, 0.126), (x, 0, 0.257), UV_STEEL, 0.014)
    mesh.box((0.18, 7.96, 0.065), (1.25, 0, 0.283), UV_STEEL, 0.012)
    mesh.box((0.11, 7.96, 0.03), (1.25, 0, 0.305), UV_RED_LED, 0)


def build_signal_mast(mesh):
    mesh.box((1.28, 1.28, 0.15), (0, 0, 0.075), UV_CONCRETE, 0.12, rim=0.025)
    mesh.box((0.67, 0.63, 0.69), (-0.19, 0.13, 0.48), UV_STEEL, 0.06)
    mesh.box((0.48, 0.046, 0.48), (-0.19, -0.198, 0.50), UV_INK)
    for x in (-0.38, 0):
        mesh.cylinder(0.034, 0.035, (x, -0.225, 0.66), UV_COPPER, 6, (math.pi / 2, 0, 0))
    mesh.cylinder(0.114, 2.18, (-0.22, 0.13, 1.86), UV_STEEL)
    mesh.box((1.02, 0.20, 0.16), (0, 0.13, 2.81), UV_STEEL, 0.035)
    mesh.box((0.23, 0.21, 0.085), (-0.22, 0.13, 2.9175), UV_STEEL)
    for z in (0.94, 1.22, 1.50, 1.78, 2.06, 2.34):
        mesh.box((0.32, 0.067, 0.045), (-0.22, -0.055, z), UV_STEEL, 0)
    mesh.box((0.42, 0.34, 0.83), (0.41, 0.045, 2.40), UV_INK, 0.07, rim=0.025)
    facing = (math.pi / 2, 0, 0)
    for z, glass in ((2.61, UV_RED_LED), (2.22, UV_AMBER_LED)):
        mesh.cylinder(0.16, 0.10, (0.41, -0.146, z), UV_STEEL, 8, facing)
        mesh.cylinder(0.108, 0.03, (0.41, -0.205, z), glass, 8, facing)
        mesh.box((0.33, 0.28, 0.08), (0.41, -0.22, z + 0.14), UV_INK, 0.035)


def build_freight_pallet(mesh):
    for y in (-0.38, 0.38):
        mesh.box((1.92, 0.28, 0.13), (0, y, 0.065), UV_STEEL, 0.038)
    mesh.box((1.86, 1.06, 0.14), (0, 0, 0.183), UV_STEEL, 0.055, rim=0.016)
    for y in (-0.35, -0.12, 0.12, 0.35):
        mesh.box((1.77, 0.21, 0.27), (0, y, 0.386), UV_WOOD)
    for x in (-0.63, 0.63):
        mesh.box((0.085, 0.93, 0.04), (x, 0, 0.534), UV_COPPER, 0)
        for y in (-0.459, 0.459):
            mesh.box((0.085, 0.026, 0.30), (x, y, 0.387), UV_COPPER, 0)
    mesh.box((0.64, 0.58, 0.35), (-0.14, 0.12, 0.69), UV_STEEL, 0.045)
    mesh.box((0.44, 0.023, 0.08), (-0.14, -0.179, 0.71), UV_HAZARD, 0)
    mesh.cylinder(0.13, 0.047, (0.54, -0.08, 0.5465), UV_INK)
    mesh.cylinder(0.097, 0.40, (0.54, -0.08, 0.765), UV_AMBER_LED)
    mesh.cylinder(0.133, 0.101, (0.54, -0.08, 1.0095), UV_STEEL)


def build_ghost_train(mesh, lead=False):
    # The locomotive nose is on Blender -Y, which exports to Three.js +Z.
    # The positive-Y coupler points to the trailing cars at -i * 6.75 in Three.js.
    width = 2.46 if lead else 2.44
    length = 6.56 if lead else 6.24
    mesh.box((2.2, 5.72, 0.28), (0, 0, 0.52), UV_INK, 0)
    for y in (-1.88, 1.88):
        mesh.box((1.30, 1.18, 0.27), (0, y, 0.34), UV_STEEL, 0)
        for axle in (y - 0.37, y + 0.37):
            for x in (-0.77, 0.77):
                mesh.cylinder(0.28, 0.17, (x, axle, 0.28), UV_STEEL, 6, (0, math.pi / 2, 0))
    coupler_ends = (1,) if lead else (-1, 1)
    for end in coupler_ends:
        mesh.box((0.58, 0.45, 0.20), (0, end * (length / 2 - 0.225), 0.49), UV_STEEL, 0.055)

    mesh.box((width, 5.95 if lead else 5.92, 0.77), (0, 0, 0.95), UV_STEEL, 0.16)
    mesh.box((2.28, 5.48 if lead else 5.90, 1.15), (0, 0, 1.83), UV_INK, 0.14)
    mesh.box((width, 5.78 if lead else 5.98, 0.28), (0, 0, 2.47), UV_STEEL, 0.17, rim=0.045)
    for y in (-1.54, -0.76, 0.76, 1.54):
        mesh.box((1.98, 0.053, 0.045), (0, y, 2.6225), UV_STEEL, 0)
    pod_height = 0.37 if lead else 0.35
    pod_positions = (0.42,) if lead else (-1.11, 1.11)
    for y in pod_positions:
        mesh.box((1.27, 0.82, pod_height), (0, y, 2.61 + pod_height / 2), UV_STEEL, 0.095)

    window_ys = (-1.67, 0.87, 2.12) if lead else (-2.24, -0.79, 0.79, 2.24)
    for side in (-1, 1):
        # The steel belt lips and the doors sit proud of the red window band.
        for z in (1.40, 2.25):
            mesh.box((0.095, 5.68, 0.105), (side * 1.16, 0, z), UV_STEEL, 0)
        for y in window_ys:
            mesh.box((0.032, 0.83, 0.60), (side * 1.151, y, 1.84), UV_TRAIN_WINDOW, 0)
        for y in (-0.28, 0.28):
            mesh.box((0.10, 0.52, 0.96), (side * 1.167, y, 1.81), UV_STEEL, 0)
    if lead:
        mesh.box((2.46, 0.40, 0.45), (0, -3.08, 0.67), UV_STEEL, 0.13)
        mesh.box((2.07, 0.22, 0.55), (0, -2.985, 1.21), UV_STEEL, 0)
        rake = (-0.37, 0, 0)
        mesh.box((2.07, 0.20, 0.83), (0, -2.88, 1.92), UV_STEEL, 0.06, rotation=rake)
        mesh.box((1.81, 0.034, 0.60), (0, -2.982, 1.959), UV_GLASS, 0, rotation=rake)
        mesh.box((1.53, 0.063, 0.24), (0, -2.91, 2.39), UV_PLATFORM_00, 0)
        # Square armored bezels keep the budget available for the working bogies.
        for x in (-0.76, 0.76):
            mesh.box((0.30, 0.13, 0.26), (x, -3.126, 1.24), UV_INK, 0)
            mesh.box((0.22, 0.035, 0.17), (x, -3.202, 1.24), UV_RED_LED, 0)
    else:
        for end in (-1, 1):
            mesh.box((1.18, 0.12, 1.69), (0, end * 2.975, 1.48), UV_STEEL, 0.06)
            mesh.box((0.63, 0.025, 0.73), (0, end * 3.041, 1.73), UV_GLASS, 0)


def build_ticket_office(mesh):
    mesh.box((6.39, 2.55, 0.99), (0, 0, 0.495), UV_CERAMIC, 0.18, rim=0.045)
    mesh.box((6.49, 2.63, 0.13), (0, 0, 1.02), UV_STEEL, 0.09)
    mesh.box((6.33, 0.17, 1.28), (0, 1.14, 1.67), UV_INK, 0.08)
    for side in (-1, 1):
        mesh.box((0.25, 2.47, 1.39), (side * 3.045, 0, 1.67), UV_STEEL, 0.08)
        mesh.box((1.64, 0.12, 1.07), (side * 2.19, -1.04, 1.69), UV_GLASS, 0.08)
        mesh.box((0.68, 0.12, 1.07), (side * 0.44, -1.04, 1.69), UV_GLASS, 0.05)
        mesh.box((0.22, 0.20, 1.30), (side * 1.58, -1.17, 1.68), UV_STEEL)
        mesh.box((0.81, 0.27, 0.04), (side * 1.07, -1.22, 1.10), UV_STEEL, 0.02)
        mesh.box((0.58, 0.28, 0.39), (side * 1.07, -0.87, 1.39), UV_INK)
        mesh.box((0.49, 0.026, 0.30), (side * 1.07, -1.026, 1.39), UV_SIGN_CYN, 0)
    mesh.box((0.17, 0.23, 1.34), (0, -1.19, 1.68), UV_STEEL)
    mesh.box((6.65, 2.75, 0.39), (0, 0, 2.445), UV_STEEL, 0.16, rim=0.033)
    mesh.box((5.92, 0.038, 0.245), (0, -1.355, 2.44), UV_SIGN_CYN, 0)


def build_tvm_bank(mesh):
    mesh.box((2.16, 0.78, 0.14), (0, 0, 0.07), UV_CONCRETE, 0.075, rim=0.018)
    for x in (-0.53, 0.53):
        mesh.box((0.99, 0.68, 1.81), (x, 0.023, 1.005), UV_STEEL, 0.071, rim=0.035)
        mesh.box((0.77, 0.065, 0.68), (x, -0.311, 1.41), UV_INK, 0.04)
        mesh.box((0.66, 0.024, 0.51), (x, -0.352, 1.44), UV_SIGN_CYN, 0)
        for z in (0.96, 0.79):
            mesh.box((0.52, 0.034, 0.065), (x, -0.334, z), UV_INK)
        mesh.box((0.17, 0.02, 0.034), (x + 0.16, -0.354, 0.968), UV_AMBER_LED, 0)
    mesh.box((2.10, 0.76, 0.22), (0, 0, 1.97), UV_STEEL, 0.052, rim=0.029)
    mesh.box((1.87, 0.025, 0.12), (0, -0.365, 1.99), UV_SIGN_CYN, 0, rotation=(-0.20, 0, 0))


def build_luggage_cluster(mesh):
    mesh.box((0.42, 0.31, 0.64), (-0.31, 0.12, 0.39), UV_WOOD, 0.065, rim=0.022)
    for x in (-0.45, -0.17):
        mesh.cylinder(0.065, 0.065, (x, 0.19, 0.065), UV_INK, 6, (0, math.pi / 2, 0))
        mesh.box((0.033, 0.038, 0.12), (x, 0.12, 0.745), UV_STEEL, 0)
    mesh.box((0.31, 0.060, 0.033), (-0.31, 0.12, 0.8035), UV_STEEL, 0.012)
    mesh.box((0.55, 0.44, 0.44), (0.245, 0.16, 0.24), UV_STEEL, 0.06, rim=0.025)
    mesh.box((0.41, 0.36, 0.022), (0.245, 0.16, 0.465), UV_HAZARD, 0.04)
    for x in (0.066, 0.424):
        mesh.cylinder(0.045, 0.052, (x, 0.28, 0.045), UV_INK, 6, (0, math.pi / 2, 0))
    mesh.box((0.64, 0.34, 0.28), (0.12, -0.21, 0.15), UV_WOOD, 0.105, rim=0.045)
    for x in (-0.056, 0.285):
        mesh.box((0.055, 0.34, 0.25), (x, -0.21, 0.15), UV_INK, 0.018)
    for x, y, angle in ((-0.39, -0.18, 0.18), (0.31, -0.03, -0.27)):
        mesh.box((0.17, 0.10, 0.012), (x, y, 0.006), UV_PAPER, 0, rotation=(0, 0, angle))


def build_transit_arch(mesh):
    for side in (-1, 1):
        x = side * 0.65
        mesh.box((0.32, 0.64, 0.24), (x, 0, 0.12), UV_CONCRETE, 0.062, rim=0.02)
        mesh.box((0.26, 0.50, 2.20), (x, 0, 1.26), UV_STEEL, 0.06)
        mesh.box((0.16, 0.045, 1.79), (x, -0.267, 1.32), UV_SIGN_CYN, 0)
        mesh.box((0.23, 0.06, 0.38), (x, -0.28, 0.51), UV_CONCRETE, 0.019)
    mesh.box((1.62, 0.64, 0.46), (0, 0, 2.49), UV_STEEL, 0.12, rim=0.04)
    mesh.box((1.31, 0.036, 0.28), (0, -0.301, 2.49), UV_SIGN_CYN, 0)
    mesh.box((1.14, 0.32, 0.044), (0, 0, 2.25), UV_AMBER_LED, 0)


def build_server_console(mesh):
    mesh.box((3.38, 1.37, 0.14), (0, 0, 0.07), UV_INK, 0.07, rim=0.025)
    for x in (-1.16, 1.16):
        mesh.box((0.96, 1.33, 0.90), (x, 0.04, 0.53), UV_STEEL, 0.055)
        for z in (0.42, 0.56, 0.70):
            mesh.box((0.74, 0.035, 0.052), (x, -0.635, z), UV_INK, 0)
    mesh.box((3.55, 1.55, 0.20), (0, 0, 1.01), UV_STEEL, 0.14, rim=0.03)
    for x in (-1.09, 0, 1.09):
        mesh.box((0.77, 0.52, 0.20), (x, -0.38, 1.13), UV_STEEL, 0.045, rotation=(0.16, 0, 0))
        mesh.box((0.64, 0.38, 0.022), (x, -0.399, 1.24), UV_SIGN_CYN, 0, rotation=(0.16, 0, 0))
        mesh.box((0.93, 0.69, 0.58), (x, 0.25, 1.55), UV_INK, 0.09, rim=0.025)
        mesh.box((0.81, 0.06, 0.44), (x, -0.114, 1.55), UV_CRT, 0.019, rotation=(-0.19, 0, 0))


def build_hv_transformer(mesh):
    mesh.box((1.92, 1.92, 0.23), (0, 0, 0.115), UV_CONCRETE, 0.12, rim=0.036)
    mesh.box((1.55, 1.65, 1.83), (0, 0, 1.09), UV_STEEL, 0.09, rim=0.036)
    for side in (-1, 1):
        for y in (-0.61, -0.37, -0.12, 0.12, 0.37, 0.61):
            mesh.box((0.30, 0.09, 1.60), (side * 0.80, y, 1.12), UV_STEEL, 0)
    mesh.box((1.92, 1.92, 0.20), (0, 0, 2.09), UV_STEEL, 0.095, rim=0.032)
    mesh.box((0.99, 0.045, 0.24), (0, -0.842, 1.72), UV_HAZARD, 0)
    for x in (-0.48, 0.48):
        mesh.cylinder(0.237, 0.79, (x, 0, 2.51), UV_COPPER, 8)
        for z in (2.28, 2.44, 2.60, 2.76, 2.89):
            mesh.cylinder(0.33, 0.075, (x, 0, z), UV_CERAMIC, 6)
        mesh.cylinder(0.16, 0.22, (x, 0, 2.97), UV_COPPER, 8)
        mesh.round_part(((-0.18, 0.045), (-0.08, 0.17), (0.08, 0.17), (0.18, 0.045)),
                        (x, 0, 3.27), UV_SIGN_CYN, 6)


def build_industrial_barricade(mesh):
    mesh.box((2.42, 0.90, 0.16), (0, 0, 0.08), UV_CONCRETE, 0.12, rim=0.025)
    mesh.box((1.31, 0.66, 0.54), (-0.48, 0, 0.41), UV_STEEL, 0.075)
    mesh.box((1.21, 0.068, 0.17), (-0.48, -0.35, 0.54), UV_HAZARD, 0)
    across = (0, math.pi / 2, 0)
    mesh.cylinder(0.18, 1.33, (-0.45, 0, 0.78), UV_STEEL, 8, across)
    for x in (-0.92, -0.32, 0.13):
        mesh.cylinder(0.216, 0.065, (x, 0, 0.78), UV_COPPER, 8, across)
    mesh.cylinder(0.078, 0.23, (-0.32, 0, 0.96), UV_STEEL)
    mesh.cylinder(0.187, 0.075, (-0.32, 0, 1.1825), UV_COPPER)
    mesh.box((0.34, 0.038, 0.035), (-0.32, 0, 1.199), UV_INK, 0)
    mesh.box((0.038, 0.34, 0.035), (-0.32, 0, 1.199), UV_INK, 0)
    mesh.cylinder(0.30, 0.85, (0.78, 0, 0.58), UV_STEEL, 10)
    for z in (0.27, 0.89):
        mesh.cylinder(0.316, 0.091, (0.78, 0, z), UV_HAZARD, 10)
    mesh.cylinder(0.102, 0.058, (0.72, -0.07, 1.012), UV_COPPER)


NEW_MODULES = (
    ("mod_platform_pillar", build_platform_pillar, (1.92, 1.06, 3.42)),
    ("mod_waiting_shelter", build_waiting_shelter, (1.08, 2.94, 2.52)),
    ("mod_boarding_barricade", build_boarding_barricade, (1.88, 0.94, 1.22)),
    ("mod_stationmaster_cabin", build_stationmaster_cabin, (4.65, 4.65, 2.66)),
    ("mod_rail_track_8m", build_rail_track, (3.60, 7.96, 0.32)),
    ("mod_signal_mast", build_signal_mast, (1.28, 1.28, 2.96)),
    ("mod_freight_pallet", build_freight_pallet, (1.92, 1.06, 1.06)),
    ("mod_ghost_train_car", build_ghost_train, (2.44, 6.24, 2.96)),
    ("mod_ghost_train_head", lambda mesh: build_ghost_train(mesh, lead=True), (2.46, 6.56, 2.98)),
    ("mod_ticket_office", build_ticket_office, (6.65, 2.75, 2.64)),
    ("mod_tvm_bank", build_tvm_bank, (2.16, 0.78, 2.08)),
    ("mod_luggage_cluster", build_luggage_cluster, (1.04, 0.76, 0.82)),
    ("mod_transit_arch", build_transit_arch, (1.62, 0.64, 2.72)),
    ("mod_server_console", build_server_console, (3.55, 1.55, 1.84)),
    ("mod_hv_transformer", build_hv_transformer, (1.92, 1.92, 3.45)),
    ("mod_industrial_barricade", build_industrial_barricade, (2.42, 0.90, 1.22)),
)


def build_new_module_meshes():
    for name, build, (width, depth, height) in NEW_MODULES:
        mesh = ModuleMesh()
        build(mesh)
        axes = tuple(zip(*mesh.vertices))
        bounds = tuple((min(axis), max(axis)) for axis in axes)
        expected = ((-width / 2, width / 2), (-depth / 2, depth / 2), (0, height))
        if any(abs(a - b) > 1e-5 for pair, target in zip(bounds, expected) for a, b in zip(pair, target)):
            raise ValueError(f"{name} bounds {bounds} do not match {expected}")
        triangles = sum(len(face) - 2 for face in mesh.faces)
        if not 150 <= triangles <= 750:
            raise ValueError(f"{name} has {triangles} triangles, expected 150–750")
        yield name, mesh


def build_z01b_layout():
    """
    1:1 aligned modular layout for Z-01B Central Clock Atrium (x: 23..59, z: 21..70)
    matching StationMap pillars & covers while keeping spawn (41.5, 37.5) and all
    interactables / A* paths 100% clear.
    """
    placements = [
        # Four monumental 2x2 ceramic piers aligned to StationMap addPillar(26..27,25), (55..56,25), (26..27,51), (55..56,51)
        {"module": "mod_pier_ceramic_2x2", "x": 27.0, "y": 0.0, "z": 25.5, "rotY": 0.0, "collision": "pillar"},
        {"module": "mod_pier_ceramic_2x2", "x": 56.0, "y": 0.0, "z": 25.5, "rotY": 0.0, "collision": "pillar"},
        {"module": "mod_pier_ceramic_2x2", "x": 27.0, "y": 0.0, "z": 51.5, "rotY": 0.0, "collision": "pillar"},
        {"module": "mod_pier_ceramic_2x2", "x": 56.0, "y": 0.0, "z": 51.5, "rotY": 0.0, "collision": "pillar"},

        # Customer Service Booth & Security X-Ray aligned to StationMap waist-high cover islands
        # addCover(30..32, 31), addCover(50..52, 31), addCover(30..32, 45), addCover(50..52, 45)
        {"module": "mod_service_booth",    "x": 31.5, "y": 0.0, "z": 31.5, "rotY": 0.0, "collision": "cover"},
        {"module": "mod_security_xray",    "x": 31.5, "y": 0.0, "z": 45.5, "rotY": 0.0, "collision": "cover"},
        {"module": "mod_vending_kiosk",    "x": 51.5, "y": 0.0, "z": 45.5, "rotY": 3.1416, "collision": "cover"},

        # AFC Turnstile Bank at East Checkpoint Island (50..52, 31) + Sheared Breach Gate on inner edge
        {"module": "mod_afc_turnstile",          "x": 50.2, "y": 0.0, "z": 31.5, "rotY": 0.0, "collision": "cover"},
        {"module": "mod_afc_turnstile",          "x": 51.4, "y": 0.0, "z": 31.5, "rotY": 0.0, "collision": "cover"},
        {"module": "mod_afc_turnstile",          "x": 52.6, "y": 0.0, "z": 31.5, "rotY": 0.0, "collision": "cover"},
        {"module": "mod_afc_turnstile_breached", "x": 49.0, "y": 0.0, "z": 31.5, "rotY": 0.0, "collision": "walkable_edge"},

        # North Partition Checkpoint AFC Turnstile Wings along z=21.5
        {"module": "mod_afc_turnstile", "x": 33.8, "y": 0.0, "z": 21.5, "rotY": 0.0, "collision": "partition"},
        {"module": "mod_afc_turnstile", "x": 35.0, "y": 0.0, "z": 21.5, "rotY": 0.0, "collision": "partition"},
        {"module": "mod_afc_turnstile", "x": 47.6, "y": 0.0, "z": 21.5, "rotY": 0.0, "collision": "partition"},
        {"module": "mod_afc_turnstile", "x": 48.8, "y": 0.0, "z": 21.5, "rotY": 0.0, "collision": "partition"},

        # Central B1 Dead-Clock Totem flanking North Atrium Axis & South Commuter Benches (27..29,62 & 53..55,62)
        {"module": "mod_clock_totem",   "x": 41.5, "y": 0.0, "z": 28.5, "rotY": 0.0, "collision": "landmark"},
        {"module": "mod_bench_iron",    "x": 28.5, "y": 0.0, "z": 62.5, "rotY": 0.0, "collision": "cover"},
        {"module": "mod_bench_iron",    "x": 54.5, "y": 0.0, "z": 62.5, "rotY": 0.0, "collision": "cover"},

        # Overhead Illuminated Transit Gantry (suspended at y=2.86m, zero floor collision)
        {"module": "mod_overhead_sign", "x": 41.5, "y": 0.0, "z": 24.2, "rotY": 0.0, "castShadow": False},
        {"module": "mod_overhead_sign", "x": 41.5, "y": 0.0, "z": 52.0, "rotY": 0.0, "castShadow": False},

        # Walkable Raised Tactile Guidance Lanes & Floor Drainage Grates (zero obstacle collision)
        {"module": "mod_tactile_strip_4m", "x": 36.0, "y": 0.0, "z": 37.5, "rotY": 0.0, "castShadow": False, "outlineThickness": 0.0},
        {"module": "mod_tactile_strip_4m", "x": 47.0, "y": 0.0, "z": 37.5, "rotY": 0.0, "castShadow": False, "outlineThickness": 0.0},
        {"module": "mod_tactile_strip_4m", "x": 41.5, "y": 0.0, "z": 43.5, "rotY": 1.5708, "castShadow": False, "outlineThickness": 0.0},
        {"module": "mod_tactile_strip_4m", "x": 41.5, "y": 0.0, "z": 48.0, "rotY": 1.5708, "castShadow": False, "outlineThickness": 0.0},
        {"module": "mod_drain_grate_2m",   "x": 37.2, "y": 0.0, "z": 33.8, "rotY": 0.0, "castShadow": False, "outlineThickness": 0.0},
        {"module": "mod_drain_grate_2m",   "x": 46.2, "y": 0.0, "z": 42.2, "rotY": 1.5708, "castShadow": False, "outlineThickness": 0.0},

        # Forensic Struggle Evidence Set-Piece near breached gate & West Security Clue (18.5, 40.5)
        {"module": "mod_clue_briefcase",   "x": 47.2, "y": 0.0, "z": 33.6, "rotY": 0.35, "collision": "walkable_prop"},
        {"module": "mod_clue_briefcase",   "x": 18.5, "y": 0.0, "z": 40.5, "rotY": -0.45, "collision": "clue_anchor"},
    ]

    return {
        "sliceId": "z01b_concourse_atrium",
        "kitAsset": "z01b_metro_kit",
        "version": 1,
        "bounds": {"x0": 23, "z0": 21, "x1": 59, "z1": 70},
        "moduleNames": [
            "mod_pier_ceramic_2x2",
            "mod_afc_turnstile",
            "mod_afc_turnstile_breached",
            "mod_service_booth",
            "mod_security_xray",
            "mod_clock_totem",
            "mod_bench_iron",
            "mod_vending_kiosk",
            "mod_overhead_sign",
            "mod_tactile_strip_4m",
            "mod_drain_grate_2m",
            "mod_clue_briefcase",
        ],
        "placements": placements,
    }


def build_station_zero_layout():
    atrium = build_z01b_layout()
    placements = atrium["placements"]
    replaced = []
    side_on = math.pi / 2

    def place(module, x, z, *, y=0.0, rot=0.0, collision=None, **style):
        item = {"module": module, "x": x, "y": y, "z": z, "rotY": rot}
        if collision:
            item["collision"] = collision
        placements.append({**item, **style})

    def replace(kind, rect, module=None, *, at=None, **settings):
        x0, z0, x1, z1 = rect
        replaced.append({"kind": kind, "x0": x0, "z0": z0, "x1": x1, "z1": z1})
        if module:
            x, z = at if at is not None else ((x0 + x1 + 1) / 2, (z0 + z1 + 1) / 2)
            place(module, x, z, collision=kind, **settings)

    # Z-01B is the foundation. Set its north AFC row just inside the atrium
    # so it borders the retained glazed divider instead of intersecting it.
    for item in placements:
        if item.get("collision") == "partition" and item["z"] == 21.5:
            item["z"] = 22.85
        elif item.get("module") == "mod_clue_briefcase" and item.get("collision") == "walkable_prop":
            item["x"] = 48.5
            item["z"] = 32.7
    for x0 in (26, 55):
        for z in (25, 51):
            replace("pillar", (x0, z, x0 + 1, z))
    replace("pillar", (41, 28, 41, 28))
    for x0, z in ((30, 31), (50, 31), (30, 45), (50, 45), (27, 62), (53, 62)):
        replace("cover", (x0, z, x0 + 2, z))

    # Z-01A ticket lobby, Z-01C security bay, Z-01D shopping and waiting lounge.
    replace("partition", (38, 11, 44, 13), "mod_ticket_office")
    for x in (18, 63):
        replace("pillar", (x, 13, x + 1, 13), "mod_pier_ceramic_2x2")
    for x in (30.5, 52.5):
        place("mod_tvm_bank", x, 13.5, collision="partition")
    place("mod_overhead_sign", 41.5, 19.2, castShadow=False)
    for x in (16.8, 21.4, 61.7, 66.3):
        place("mod_afc_turnstile", x, 21.5, collision="partition")
    replace("cover", (10, 31, 13, 32), "mod_security_xray", at=(11.8, 32.0))
    replace("cover", (10, 48, 13, 49), "mod_security_xray", at=(12.2, 49.0), rot=math.pi)
    for z0 in (27, 40):
        replace("partition", (73, z0, 76, z0 + 5), "mod_vending_kiosk", rot=side_on)
    for z in (33, 48):
        replace("cover", (65, z, 67, z), "mod_bench_iron", rot=math.pi if z == 33 else 0)
    for x, z, angle in ((7.5, 30.0, 0.29), (17.4, 46.2, -0.34),
                        (70.2, 31.0, 0.62), (69.7, 49.1, -0.45)):
        place("mod_luggage_cluster", x, z, rot=angle, collision="cover")

    # Z-02 transfer galleries and approach halls.
    place("mod_transit_arch", 86.5, 74.5, rot=side_on, collision="landmark")
    for x in (94, 115, 138, 149):
        for z in (62, 86):
            replace("pillar", (x, z, x + 1, z), "mod_pier_ceramic_2x2")
    for x in (101, 141):
        for z in (69, 79):
            replace("cover", (x, z, x + 2, z), "mod_industrial_barricade")
    for x in (115, 128):
        for z in (56, 92):
            replace("cover", (x, z, x + 1, z), "mod_bench_iron", rot=math.pi if z == 56 else 0)
    for x in (89, 154):
        replace("cover", (x, 73, x + 1, 75), "mod_industrial_barricade", rot=side_on)
    for x in (107.5, 137.5):
        for z in (56.5, 94.5):
            place("mod_transit_arch", x, z, rot=side_on, collision="partition")

    # Z-03 vault racks, archive table, and dispatch deck.
    place("mod_signal_mast", 92.5, 34.5, collision="landmark")
    for x in (90, 98):
        replace("cover", (x, 12, x + 1, 18))
        for z in (13.65, 17.35):
            place("mod_server_console", x + 1.0, z, rot=side_on, collision="cover")
    for x in (112, 131):
        replace("pillar", (x, 20, x + 1, 20), "mod_pier_ceramic_2x2")
    for x in (114, 127):
        replace("cover", (x, 14, x + 3, 15), "mod_server_console")
    replace("cover", (147, 23, 151, 25), "mod_server_console")
    replace("cover", (121, 36, 123, 36), "mod_server_console", at=(122.5, 36.1))
    place("mod_overhead_sign", 122.5, 28.2, castShadow=False)

    # Z-04 transformer hall and Z-05 pressure gallery.
    place("mod_hv_transformer", 70.5, 84.5, collision="landmark")
    for x in (18, 40, 62):
        for z in (94, 124):
            replace("pillar", (x, z, x + 1, z + 1), "mod_hv_transformer")
    for x in (31, 49):
        for z in (102, 117, 134):
            replace("cover", (x, z, x + 2, z), "mod_industrial_barricade")

    place("mod_industrial_barricade", 92.5, 136.5, rot=side_on, collision="landmark")
    for x, z in ((102, 113), (121, 113), (140, 113), (113, 136), (129, 136)):
        replace("cover", (x, z, x + 2, z), "mod_industrial_barricade")

    # Z-06 platform furniture stays 4cm above the main floor. The train
    # templates are used by the moving train, so only track segments are placed here.
    for z in (20, 38, 56, 74, 92, 110, 128):
        replace("pillar", (178, z, 179, z), "mod_platform_pillar", y=0.04)
    for z in (29, 49, 65, 83, 101, 119, 135):
        replace("cover", (194, z, 195, z), "mod_boarding_barricade", y=0.04)
    replace("cover", (182, 103, 194, 103))
    for x in (183.625, 186.875, 190.125, 193.375):
        place("mod_boarding_barricade", x, 103.5, y=0.04, collision="cover")
    for z in (53, 91):
        replace("partition", (186, z, 186, z + 2), "mod_waiting_shelter", y=0.04)
    replace("partition", (171, 13, 175, 17), "mod_stationmaster_cabin", y=0.04)
    place("mod_signal_mast", 172.5, 136.5, y=0.04, collision="landmark")
    place("mod_signal_mast", 205.6, 11.5, y=0.04, rot=math.pi, collision="landmark")
    for x, z in ((173.5, 114.5), (174.5, 122.5), (182.5, 133.5)):
        place("mod_freight_pallet", x, z, y=0.04, collision="cover")
    for z in (23.5, 63.5, 108.5):
        place("mod_overhead_sign", 188.5, z, y=0.04, castShadow=False)
    for z in range(8, 141, 4):
        place("mod_tactile_strip_4m", 206.3, z, y=0.04, rot=side_on, castShadow=False, outlineThickness=0.0)
    for z in range(12, 133, 8):
        place("mod_rail_track_8m", 213.5, z, y=-0.58, castShadow=False, outlineThickness=0.0, creaseLines=False)

    return {
        "sliceId": "station_zero_full",
        "kitAsset": "station_zero_kit",
        "version": 1,
        "bounds": {"x0": 4, "z0": 4, "x1": 219, "z1": 144},
        "moduleNames": atrium["moduleNames"] + [name for name, _, _ in NEW_MODULES],
        "replacedObstacles": replaced,
        "placements": placements,
    }


def export_kit(module_names):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = build_metro_ink_atlases()
    modules = build_all_modules(mat)

    if [module.name for module in modules] != module_names:
        raise ValueError("GLB object names do not match the layout module order")
    total_tris = 0
    for module in modules:
        module.data.calc_loop_triangles()
        total_tris += len(module.data.loop_triangles)
    if total_tris >= 15_000:
        raise ValueError(f"Metro kit has {total_tris} triangles, budget is below 15000")

    OUT_GLB.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
    )

    print(f"METRO_KIT_OK modules={len(modules)} total_tris={total_tris} glb_bytes={OUT_GLB.stat().st_size}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layouts-only", action="store_true", help="write both JSON layouts without Blender")
    args = parser.parse_args(argv)
    atrium = build_z01b_layout()
    station = build_station_zero_layout()
    if not args.layouts_only:
        export_kit(station["moduleNames"])
    for path, layout in ((OUT_LAYOUT, atrium), (OUT_STATION_LAYOUT, station)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"METRO_LAYOUTS_OK atrium={len(atrium['placements'])} station={len(station['placements'])}")


if __name__ == "__main__":
    # Blender owns the arguments up to its optional "--" separator.
    if "--python" in sys.argv:
        main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    else:
        main()
