"""Bake 2K high-resolution real-time water VFX texture atlases for Godot 4.6 using Blender 5.2.

Outputs under godot/assets/textures/vfx/:
  1. water_splash_flipbook_4x4.png (2048x2048 RGBA, 4x4=16 frames @ 512x512/cell):
     High-resolution Blender Mantaflow FLIP liquid crown splash (res=104) with
     studio rim lighting, translucent dark-aqua glass depth, white foam crests,
     and ultra-fine micro-droplet spray.
  2. water_wave_ribbon_sheet.png (2048x2048 RGBA):
     High-frequency silky fluid-advected surging wave ribbon map with crisp
     anisotropic liquid filaments and sharp micro-beads:
       R = liquid body thickness, G = sharp silky foam filaments & micro-droplets,
       B = caustic / wet specular ridges, A = crisp fluid silhouette alpha.
  3. water_wave_normal.png (1024x1024 RGB tangent-space normal map):
     Seamless wave-ribbon height gradient normal map for real-time screen-space
     refraction and wet specular glints in Godot Forward+.
  4. water_flow_noise.png (512x512 seamlessly tileable RGBA):
       RG = divergence-free curl flow field, B = crisp caustic web, A = light mist.
"""

from __future__ import annotations

import math
import os
import shutil
import tempfile
import bpy
import numpy as np
from mathutils import Vector


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "godot", "assets", "textures", "vfx")


def _clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _configure_render(scene: bpy.types.Scene, res: int) -> None:
    engines = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    if "CYCLES" in engines:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 16
        scene.cycles.use_denoising = False
        scene.cycles.max_bounces = 4
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.cycles.transparent_max_bounces = 4
    else:
        scene.render.engine = "BLENDER_EEVEE"
        if hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 24
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.2


def _build_liquid_material() -> bpy.types.Material:
    """High-contrast glossy liquid + razor-sharp foam rim shader for 512px flipbook frames."""
    mat = bpy.data.materials.new("WaterSplashFlipbookMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.08
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.95
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.85
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = 0.04

    lw = nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.30

    tex_coord = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 14.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.68
    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    foam_mix = nodes.new("ShaderNodeMath")
    foam_mix.operation = "MULTIPLY_ADD"
    foam_mix.inputs[1].default_value = 0.50
    foam_mix.use_clamp = True
    links.new(noise.outputs["Fac"], foam_mix.inputs[0])
    links.new(lw.outputs["Fresnel"], foam_mix.inputs[2])

    ramp = nodes.new("ShaderNodeValToRGB")
    elems = ramp.color_ramp.elements
    elems[0].position = 0.16
    elems[0].color = (0.04, 0.14, 0.22, 1.0)  # Deep glassy dark-slate aqua core
    elems[1].position = 0.74
    elems[1].color = (0.98, 1.0, 1.0, 1.0)  # Razor-crisp white foam & Fresnel rim
    mid = ramp.color_ramp.elements.new(0.45)
    mid.color = (0.30, 0.58, 0.74, 1.0)
    links.new(foam_mix.outputs["Value"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    emit_ramp = nodes.new("ShaderNodeMapRange")
    emit_ramp.inputs["From Min"].default_value = 0.64
    emit_ramp.inputs["From Max"].default_value = 0.90
    emit_ramp.inputs["To Min"].default_value = 0.0
    emit_ramp.inputs["To Max"].default_value = 0.52
    emit_ramp.clamp = True
    links.new(foam_mix.outputs["Value"], emit_ramp.inputs["Value"])
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.90, 0.97, 1.0, 1.0)
    if "Emission Strength" in bsdf.inputs:
        links.new(emit_ramp.outputs["Result"], bsdf.inputs["Emission Strength"])

    alpha_ramp = nodes.new("ShaderNodeMapRange")
    alpha_ramp.inputs["From Min"].default_value = 0.14
    alpha_ramp.inputs["From Max"].default_value = 0.72
    alpha_ramp.inputs["To Min"].default_value = 0.30
    alpha_ramp.inputs["To Max"].default_value = 0.96
    alpha_ramp.clamp = True
    links.new(foam_mix.outputs["Value"], alpha_ramp.inputs["Value"])
    links.new(alpha_ramp.outputs["Result"], bsdf.inputs["Alpha"])

    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def _build_spray_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("WaterSprayMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.76, 0.92, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.10
    bsdf.inputs["Alpha"].default_value = 0.86
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.86, 0.96, 1.0, 1.0)
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.42
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def _setup_studio_lights(scene: bpy.types.Scene) -> None:
    world = bpy.data.worlds.new("SplashWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.03, 0.06, 0.11, 1.0)
        bg.inputs["Strength"].default_value = 0.30
    scene.world = world

    light_specs = [
        ("KeyLight", "AREA", (2.6, -2.4, 3.8), (math.radians(48), math.radians(24), math.radians(34)), 260.0, (0.96, 0.99, 1.0), 1.6),
        ("RimLight", "AREA", (-2.2, 2.8, 3.2), (math.radians(122), math.radians(-18), math.radians(-30)), 420.0, (0.80, 0.95, 1.0), 2.0),
        ("FillLight", "AREA", (-2.8, -2.0, 1.4), (math.radians(74), 0.0, math.radians(-52)), 42.0, (0.30, 0.52, 0.72), 2.8),
    ]
    for name, ltype, loc, rot, energy, color, size in light_specs:
        ldata = bpy.data.lights.new(name, type=ltype)
        ldata.energy = energy
        ldata.color = color
        ldata.size = size
        lobj = bpy.data.objects.new(name, ldata)
        scene.collection.objects.link(lobj)
        lobj.location = loc
        lobj.rotation_euler = rot


def bake_mantaflow_splash_flipbook(out_path: str) -> None:
    """Simulate a high-res FLIP crown splash (res=104) and pack 16x 512px frames into a 2048x2048 atlas."""
    _clear_scene()
    scene = bpy.context.scene
    cell_res = 512
    _configure_render(scene, cell_res)
    _setup_studio_lights(scene)

    cache_dir = tempfile.mkdtemp(prefix="infinity_manta2k_")
    frame_dir = tempfile.mkdtemp(prefix="infinity_splash2k_")
    try:
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0.0, 0.0, 1.55))
        domain = bpy.context.active_object
        domain.name = "SplashDomain"
        domain.scale = (1.8, 1.8, 1.6)
        bpy.ops.object.transform_apply(scale=True)

        mod = domain.modifiers.new(name="Fluid", type="FLUID")
        mod.fluid_type = "DOMAIN"
        ds = mod.domain_settings
        ds.domain_type = "LIQUID"
        ds.resolution_max = 104
        ds.time_scale = 1.25
        ds.use_collision_border_bottom = False
        ds.use_collision_border_front = False
        ds.use_collision_border_back = False
        ds.use_collision_border_left = False
        ds.use_collision_border_right = False
        ds.use_collision_border_top = False
        ds.use_mesh = True
        ds.mesh_scale = 2
        ds.mesh_particle_radius = 1.35
        ds.mesh_smoothen_pos = 1
        ds.mesh_smoothen_neg = 1
        ds.use_spray_particles = True
        ds.use_foam_particles = False
        ds.sndparticle_sampling_trappedair = 10
        ds.sndparticle_sampling_wavecrest = 15
        ds.sndparticle_potential_min_wavecrest = 1.0
        ds.sndparticle_potential_max_wavecrest = 4.0
        ds.sndparticle_life_min = 0.45
        ds.sndparticle_life_max = 1.65
        ds.cache_directory = cache_dir
        ds.cache_type = "ALL"
        ds.cache_frame_start = 1
        ds.cache_frame_end = 28

        liquid_mat = _build_liquid_material()
        domain.data.materials.append(liquid_mat)

        inflow_specs = [
            ((0.0, 0.0, 0.18), 0.16, (0.0, 0.0, 9.0), 3),
        ]
        num_jets = 10
        for i in range(num_jets):
            ang = i * (2.0 * math.pi / num_jets) + (0.19 if i % 2 else -0.14)
            r = 0.27 + 0.08 * (i % 3)
            vx = math.cos(ang) * (4.3 + 0.9 * (i % 2))
            vy = math.sin(ang) * (4.3 + 0.9 * (i % 2))
            vz = 6.4 + 1.9 * ((i * 3) % 3) / 2.0
            inflow_specs.append(((math.cos(ang) * r, math.sin(ang) * r, 0.16), 0.095, (vx, vy, vz), 3))

        for idx, (loc, rad, vel, end_f) in enumerate(inflow_specs):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=rad, location=loc)
            em = bpy.context.active_object
            em.name = f"JetInflow_{idx}"
            em.hide_render = True
            fmod = em.modifiers.new(name="Fluid", type="FLUID")
            fmod.fluid_type = "FLOW"
            fs = fmod.flow_settings
            fs.flow_type = "LIQUID"
            fs.flow_behavior = "INFLOW"
            fs.use_initial_velocity = True
            fs.velocity_coord = vel
            fs.use_inflow = True
            fs.keyframe_insert(data_path="use_inflow", frame=1)
            fs.keyframe_insert(data_path="use_inflow", frame=end_f)
            fs.use_inflow = False
            fs.keyframe_insert(data_path="use_inflow", frame=end_f + 1)

        bpy.ops.object.effector_add(type="TURBULENCE", location=(0.0, 0.0, 1.25))
        turb = bpy.context.active_object
        turb.field.strength = 10.5
        turb.field.size = 0.50
        turb.field.flow = 0.48

        scene.frame_start = 1
        scene.frame_end = 28
        bpy.context.view_layer.objects.active = domain
        domain.select_set(True)
        print("[bake_water] Baking 2K Mantaflow FLIP crown splash (res=104, 28 frames)...")
        bpy.ops.fluid.bake_all()

        # Ultra-fine sparkling micro-droplets around the liquid crown
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.0075, location=(10.0, 10.0, 10.0))
        droplet_proto = bpy.context.active_object
        droplet_proto.name = "DropletProto"
        droplet_proto.data.materials.append(_build_spray_material())
        for ps in domain.particle_systems:
            ps.settings.render_type = "OBJECT"
            ps.settings.instance_object = droplet_proto
            ps.settings.particle_size = 0.68
            ps.settings.size_random = 0.72

        cam_data = bpy.data.cameras.new("OrthoCam")
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = 3.85
        cam = bpy.data.objects.new("OrthoCam", cam_data)
        scene.collection.objects.link(cam)
        cam.location = (0.0, -5.0, 1.55)
        cam.rotation_euler = (math.radians(82.0), 0.0, 0.0)
        scene.camera = cam

        sample_frames = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 21, 24]
        atlas = np.zeros((cell_res * 4, cell_res * 4, 4), dtype=np.float32)

        for idx, frame_no in enumerate(sample_frames):
            scene.frame_set(frame_no)
            bpy.context.view_layer.update()
            fp = os.path.join(frame_dir, f"f_{idx:02d}.png")
            scene.render.filepath = fp
            bpy.ops.render.render(write_still=True)

            img = bpy.data.images.load(fp, check_existing=False)
            w, h = img.size
            arr = np.array(img.pixels[:], dtype=np.float32).reshape((h, w, 4))
            arr = np.flipud(arr)
            bpy.data.images.remove(img)

            late_fade = 1.0 - max(0.0, (idx - 10) / 6.5) * 0.65
            arr[:, :, 3] *= late_fade

            r, c = divmod(idx, 4)
            atlas[r * cell_res:(r + 1) * cell_res, c * cell_res:(c + 1) * cell_res, :] = arr

        non_empty = float((atlas[:, :, 3] > 0.05).mean())
        print(f"[bake_water] 2K Flipbook non-transparent coverage: {non_empty * 100.0:.2f}%")
        if non_empty < 0.015:
            raise RuntimeError("Mantaflow splash flipbook rendered nearly empty; aborting bake.")

        atlas_out = np.flipud(np.clip(atlas, 0.0, 1.0))
        out_img = bpy.data.images.new("WaterSplashAtlas2K", width=cell_res * 4, height=cell_res * 4, alpha=True)
        out_img.pixels.foreach_set(atlas_out.ravel())
        out_img.filepath_raw = out_path
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[bake_water] Wrote 2K {out_path}")
    finally:
        shutil.rmtree(cache_dir, ignore_errors=True)
        shutil.rmtree(frame_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Periodic multi-octave fluid filament & micro-droplet synthesis (2K)
# ---------------------------------------------------------------------------

def _periodic_value_noise(h: int, w: int, freq_y: int, freq_x: int, rng: np.random.Generator) -> np.ndarray:
    grid = rng.random((freq_y, freq_x), dtype=np.float32)
    y = np.linspace(0.0, freq_y, h, endpoint=False, dtype=np.float32)
    x = np.linspace(0.0, freq_x, w, endpoint=False, dtype=np.float32)
    yi = np.floor(y).astype(np.int32)
    xi = np.floor(x).astype(np.int32)
    yf = y - yi
    xf = x - xi
    uy = (yf * yf * yf * (yf * (yf * 6.0 - 15.0) + 10.0))[:, None]
    ux = (xf * xf * xf * (xf * (xf * 6.0 - 15.0) + 10.0))[None, :]

    y0 = yi % freq_y
    y1 = (yi + 1) % freq_y
    x0 = xi % freq_x
    x1 = (xi + 1) % freq_x

    v00 = grid[np.ix_(y0, x0)]
    v10 = grid[np.ix_(y0, x1)]
    v01 = grid[np.ix_(y1, x0)]
    v11 = grid[np.ix_(y1, x1)]
    top = v00 * (1.0 - ux) + v10 * ux
    bot = v01 * (1.0 - ux) + v11 * ux
    return top * (1.0 - uy) + bot * uy


def _periodic_fbm(h: int, w: int, base_fy: int, base_fx: int, octaves: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    for o in range(octaves):
        fy = base_fy * (1 << o)
        fx = base_fx * (1 << o)
        acc += amp * _periodic_value_noise(h, w, fy, fx, rng)
        norm += amp
        amp *= 0.50
    return acc / max(norm, 1e-6)


def _scatter_micro_droplets(h: int, w: int, count: int, seed: int) -> np.ndarray:
    """Stamp crisp elliptical high-speed liquid micro-beads across the trailing wake."""
    rng = np.random.default_rng(seed)
    canvas = np.zeros((h, w), dtype=np.float32)
    for _ in range(count):
        # Concentrate droplets near trailing edge & mid-wake (v in 0.08..0.84 -> y in 0.16..0.92)
        cx = int(rng.integers(0, w))
        # Bias density toward upper-middle spray band with scattered stragglers
        v_pos = float(np.clip(rng.beta(2.2, 1.7) * 0.84 + 0.06, 0.05, 0.92))
        cy = int((1.0 - v_pos) * (h - 1))
        rx = float(rng.uniform(2.0, 9.5))   # stretched along flow direction U
        ry = float(rng.uniform(1.0, 3.2))   # razor-thin across V
        bright = float(rng.uniform(0.55, 1.0))
        ix = int(math.ceil(rx * 2.2))
        iy = int(math.ceil(ry * 2.2))
        y0 = max(0, cy - iy)
        y1 = min(h, cy + iy + 1)
        dy = (np.arange(y0, y1, dtype=np.float32) - cy) / ry
        dx_offsets = np.arange(-ix, ix + 1, dtype=np.int32)
        xs = (cx + dx_offsets) % w
        dx = dx_offsets.astype(np.float32) / rx
        dist2 = dy[:, None] ** 2 + dx[None, :] ** 2
        blob = np.exp(-2.4 * dist2) * bright
        canvas[y0:y1, xs] = np.maximum(canvas[y0:y1, xs], blob)
    return np.clip(canvas, 0.0, 1.0)


def _save_rgba_png(arr_top_down: np.ndarray, out_path: str) -> None:
    h, w, _ = arr_top_down.shape
    arr_bl = np.flipud(np.clip(arr_top_down, 0.0, 1.0)).astype(np.float32)
    img = bpy.data.images.new("BakeOut", width=w, height=h, alpha=True)
    img.pixels.foreach_set(arr_bl.ravel())
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print(f"[bake_water] Wrote {out_path} ({w}x{h})")


def bake_wave_ribbon_and_normal(ribbon_path: str, normal_path: str, size: int = 2048) -> None:
    """Generate 2K silky filament water ribbon sheet + 1K tangent-space normal map."""
    h = w = size
    # Multi-scale hair-thin anisotropic liquid strands (very high V freq vs flowing U freq)
    stream_macro = _periodic_fbm(h, w, base_fy=14, base_fx=4, octaves=5, seed=101)
    stream_silk = _periodic_fbm(h, w, base_fy=44, base_fx=8, octaves=4, seed=202)
    stream_micro = _periodic_fbm(h, w, base_fy=112, base_fx=16, octaves=3, seed=253)
    warp_u = _periodic_fbm(h, w, base_fy=10, base_fx=4, octaves=4, seed=303) - 0.5
    warp_v = _periodic_fbm(h, w, base_fy=14, base_fx=4, octaves=4, seed=404) - 0.5

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / w
    v = 1.0 - (yy / h)  # top = V=1.0 (foaming leading bow-wave), bottom = V=0.0 (shredded spray)

    su = ((u + warp_u * 0.13) % 1.0) * (w - 1)
    sv = np.clip(v + warp_v * 0.095, 0.0, 1.0) * (h - 1)
    iu = np.floor(su).astype(np.int32)
    iv = np.floor((1.0 - sv / (h - 1)) * (h - 1)).astype(np.int32)

    adv_macro = stream_macro[iv, iu]
    adv_silk = stream_silk[iv, iu]
    adv_micro = stream_micro[iv, iu]

    # Sharp silky filament ridges (higher exponent = hair-thin bright liquid strands)
    ridge_macro = np.power(1.0 - np.abs(adv_macro * 2.0 - 1.0), 2.6)
    ridge_silk = np.power(1.0 - np.abs(adv_silk * 2.0 - 1.0), 3.8)
    ridge_micro = np.power(1.0 - np.abs(adv_micro * 2.0 - 1.0), 4.6)

    # Crisp stamped micro-droplets (zero blocky noise squares!)
    droplets = _scatter_micro_droplets(h, w, count=2600, seed=555)

    # Leading bow-wave envelope with torn trailing filaments
    lead_cut = np.clip((0.985 - v + (adv_macro - 0.5) * 0.045) / 0.036, 0.0, 1.0)
    trail_thresh = 0.16 + 0.56 * (1.0 - adv_macro) * (1.0 - 0.50 * ridge_macro)
    trail_body = np.clip((v - trail_thresh) / 0.18, 0.0, 1.0)

    # R: dense liquid glass thickness
    body = lead_cut * np.clip(
        trail_body * 0.80
        + ridge_macro * np.clip((v - 0.16) / 0.42, 0.0, 1.0) * 0.42
        + ridge_silk * np.clip((v - 0.12) / 0.38, 0.0, 1.0) * 0.25,
        0.0, 1.0,
    )

    # G: sharp silky white foam crests + hairline filaments + sparkling micro-beads
    bow_crest = np.exp(-np.power((v - 0.915) / 0.068, 2.0)) * (0.68 + 0.52 * ridge_silk)
    filaments = (ridge_silk * 0.65 + ridge_micro * 0.72) * (0.35 + 0.65 * ridge_macro) * np.clip((v - 0.12) * 2.1, 0.0, 1.0)
    foam = np.clip(bow_crest * 1.15 + filaments * 1.10 + droplets * 1.05, 0.0, 1.0)

    # B: crisp specular caustic ridge web
    caustic = np.clip(np.power(ridge_micro, 1.35) * 0.95 * body + np.power(ridge_silk, 1.6) * 0.85 * body + bow_crest * 0.70, 0.0, 1.0)

    # A: crisp fluid silhouette alpha (solid bow, fine silky tendrils & sharp droplets behind)
    alpha = np.clip(np.maximum(body * 0.92 + foam * 0.42, droplets * 0.95), 0.0, 1.0) * lead_cut
    alpha *= np.clip(v / 0.045, 0.0, 1.0)

    rgba = np.stack([body, foam, caustic, alpha], axis=-1)
    _save_rgba_png(rgba, ribbon_path)

    # Bake 1024x1024 tangent-space normal map from combined liquid heightfield (2x downsample for anti-aliased slopes)
    height_2k = np.clip(body * 0.55 + ridge_macro * 0.25 + ridge_silk * 0.15 + ridge_micro * 0.10 + droplets * 0.18, 0.0, 1.0)
    height_1k = height_2k.reshape(size // 2, 2, size // 2, 2).mean(axis=(1, 3))
    # Periodic in X (U), clamped in Y (V)
    dh_dx = (np.roll(height_1k, -1, axis=1) - np.roll(height_1k, 1, axis=1)) * 0.5
    dh_dy = np.zeros_like(height_1k)
    dh_dy[1:-1, :] = (height_1k[2:, :] - height_1k[:-2, :]) * 0.5
    strength = 4.2
    nx = -dh_dx * strength
    ny = dh_dy * strength  # Godot OpenGL/Metal tangent Y+ points down-to-up matching V
    nz = np.ones_like(height_1k)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    normal_rgba = np.stack([
        nx * inv_len * 0.5 + 0.5,
        ny * inv_len * 0.5 + 0.5,
        nz * inv_len * 0.5 + 0.5,
        np.ones_like(height_1k),
    ], axis=-1)
    _save_rgba_png(normal_rgba, normal_path)


def bake_flow_noise(out_path: str, size: int = 512) -> None:
    """Generate seamlessly tileable curl flowmap (RG) + caustic web (B) + mist density (A)."""
    h = w = size
    pot = _periodic_fbm(h, w, base_fy=6, base_fx=6, octaves=5, seed=707)
    dp_dy = (np.roll(pot, -1, axis=0) - np.roll(pot, 1, axis=0)) * 0.5
    dp_dx = (np.roll(pot, -1, axis=1) - np.roll(pot, 1, axis=1)) * 0.5
    scale = max(float(np.percentile(np.abs(dp_dy), 99.5)), float(np.percentile(np.abs(dp_dx), 99.5)), 1e-5)
    flow_x = np.clip(0.5 + 0.5 * (dp_dy / scale), 0.0, 1.0)
    flow_y = np.clip(0.5 - 0.5 * (dp_dx / scale), 0.0, 1.0)

    c1 = _periodic_fbm(h, w, base_fy=10, base_fx=10, octaves=3, seed=808)
    c2 = _periodic_fbm(h, w, base_fy=18, base_fx=18, octaves=3, seed=909)
    caustic = np.clip(
        np.power(1.0 - np.abs(c1 * 2.0 - 1.0), 3.4) * 0.75
        + np.power(1.0 - np.abs(c2 * 2.0 - 1.0), 3.8) * 0.65,
        0.0, 1.0,
    )

    mist = _periodic_fbm(h, w, base_fy=5, base_fx=5, octaves=4, seed=1010)
    mist = np.clip((mist - 0.28) / 0.64, 0.0, 1.0)

    rgba = np.stack([flow_x, flow_y, caustic, mist], axis=-1)
    _save_rgba_png(rgba, out_path)


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    bake_mantaflow_splash_flipbook(os.path.join(OUT_DIR, "water_splash_flipbook_4x4.png"))
    bake_wave_ribbon_and_normal(
        os.path.join(OUT_DIR, "water_wave_ribbon_sheet.png"),
        os.path.join(OUT_DIR, "water_wave_normal.png"),
        size=2048,
    )
    bake_flow_noise(os.path.join(OUT_DIR, "water_flow_noise.png"))
    print("[bake_water] All 4 high-res water VFX atlases baked successfully.")


if __name__ == "__main__":
    main()
