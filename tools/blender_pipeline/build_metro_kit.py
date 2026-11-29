#!/usr/bin/env python3
"""
Infinity Headless Blender 5.2 Modular Scene Kit Builder — Z-01B Metro Concourse
===============================================================================
Generates `sim/assets/kits/z01b_metro_kit.glb` and `sim/assets/kits/z01b_layout.json`
plus a high-resolution orthographic verification sheet.

12 Reusable Heavy-Ink 3D Modules (1.0 Blender unit = 1.0 Three.js meter, bottom pivot Z=0):
  - mod_pier_ceramic_2x2      : Chamfered glazed subway structural pier + illuminated route lightbox
  - mod_afc_turnstile         : Stainless AFC ticket gate with sloped reader + crimson barrier wings
  - mod_afc_turnstile_breached: Sheared sparking AFC gate with snapped barrier arm on floor
  - mod_service_booth         : Octagonal chamfered glass-and-steel customer service booth + desk lamp
  - mod_security_xray         : Baggage X-ray tunnel + dual-monitor console + metal detector arch
  - mod_clock_totem           : Monumental 4-faced "00:00 Dead-Time" transit clock totem
  - mod_bench_iron            : Cast-iron curved subway bench with bolted dark slats
  - mod_vending_kiosk         : Half-shuttered convenience kiosk + glowing cyan transit vending unit
  - mod_overhead_sign         : Ceiling-hung steel gantry + illuminated transit header board
  - mod_tactile_strip_4m      : Raised amber tactile warning stud strip (4.0m)
  - mod_drain_grate_2m        : Recessed iron subway floor drainage grate
  - mod_clue_briefcase        : Forensic cracked leather commuter briefcase + spilled stubs + stanchion
"""

import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector


REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_GLB = REPO_ROOT / "sim" / "assets" / "kits" / "z01b_metro_kit.glb"
OUT_LAYOUT = REPO_ROOT / "sim" / "assets" / "kits" / "z01b_layout.json"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_metro_ink_atlases():
    """
    Synthesize 1024x1024 Albedo + Emissive Mignola Heavy-Ink Texture Atlases
    organized as a 4x2 grid of 256x512 / 256x256 regions:
      Cell (0,0) u[0.00..0.25], v[0.50..1.00]: Glazed dark-teal subway ceramic tiles + heavy black mortar
      Cell (1,0) u[0.25..0.50], v[0.50..1.00]: Brushed dark gunmetal steel + inked rivets & edge wear
      Cell (2,0) u[0.50..0.75], v[0.50..1.00]: Cast dark concrete + Mignola shadow blocks & cracks
      Cell (3,0) u[0.75..1.00], v[0.50..1.00]: Warm ochre tactile warning studs + black ink grooves
      Cell (0,1) u[0.00..0.25], v[0.00..0.50]: Illuminated cyan transit route map & signage graphic
      Cell (1,1) u[0.25..0.50], v[0.00..0.50]: Crimson/amber AFC LED & clock dial face + hazard chevrons
      Cell (2,1) u[0.50..0.75], v[0.00..0.50]: Dark tinted booth glass + diagonal graphic comic reflection
      Cell (3,1) u[0.75..1.00], v[0.00..0.50]: Weathered dark timber / leather + brass trim & warm lamp glow
    """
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


def add_beveled_box(bm, uv_layer, size_xyz, center_xyz, uv_rect, bevel_amt=0.025, rot_euler=(0.0, 0.0, 0.0)):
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

    return modules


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


def main():
    clear_scene()
    mat = build_metro_ink_atlases()
    modules = build_all_modules(mat)

    OUT_GLB.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT_GLB),
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
    )

    layout = build_z01b_layout()
    OUT_LAYOUT.write_text(json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    total_tris = 0
    for m in modules:
        m.data.calc_loop_triangles()
        total_tris += len(m.data.loop_triangles)

    print(
        f"METRO_KIT_OK modules={len(modules)} total_tris={total_tris} "
        f"glb_bytes={OUT_GLB.stat().st_size} placements={len(layout['placements'])}"
    )


if __name__ == "__main__":
    main()
