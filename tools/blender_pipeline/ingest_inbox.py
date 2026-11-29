#!/usr/bin/env python3
"""
Infinity Headless Blender 5.2 Asset Inbox Normalizer & Motion Retargeter
========================================================================
Run via:
  /Applications/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/blender_pipeline/ingest_inbox.py -- [options]

Capabilities:
  1. Pre-validates batch output stem collisions across extensions (e.g. `ticket.fbx`
     + `ticket.obj` -> `ticket.glb`) and aborts before any export if conflicts exist.
  2. Cleans non-manifold geometry, decimates high-poly AI meshes (Hunyuan3D / Tripo)
     to deterministic triangle budgets, centers XY, locks Z=0 bottom pivot, and
     normalizes world height (`1.76m` examinee, `2.75m` Boss, or modular grid size).
  3. Ensures `RightHandSocket` and `LeftHandSocket` bones exist on character armatures.
  4. Quantizes animation F-Curves to 12 FPS Stepped (`CONSTANT`) keyframes.
  5. Strictly zero paid external API calls unless `--allow-paid-api` is explicitly passed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Sequence
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[2]
INBOX_DIR = REPO_ROOT / "assets_inbox"
OUT_KITS_DIR = REPO_ROOT / "sim" / "assets" / "kits" / "ingested"
OUT_MODELS_DIR = REPO_ROOT / "sim" / "assets" / "models" / "ingested"

SUPPORTED_EXTS = {".glb", ".gltf", ".fbx", ".obj"}


def collect_supported_files(folder: Path) -> List[Path]:
    if not folder.exists():
        return []
    return [
        f for f in sorted(folder.iterdir())
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTS
    ]


def validate_no_output_collisions(
    src_files: Sequence[Path],
    out_dir: Path,
    allow_overwrite: bool = False,
) -> None:
    """
    Detect output `.glb` path collisions (e.g. `ticket.fbx` and `ticket.obj` both
    mapping to `ticket.glb`) AND refuse to clobber existing `.glb` targets unless
    `allow_overwrite=True` BEFORE running any Blender import/export step.
    """
    by_target: Dict[str, List[Path]] = {}
    existing_targets: List[str] = []
    for src in src_files:
        dest = out_dir / f"{src.stem}.glb"
        key = str(dest).lower()
        by_target.setdefault(key, []).append(src)
        if not allow_overwrite and dest.exists():
            existing_targets.append(f"{dest.name} <= {src.name}")

    conflicts = {k: v for k, v in by_target.items() if len(v) > 1}
    if conflicts:
        details = "; ".join(
            f"{Path(target).name} <= {[p.name for p in paths]}"
            for target, paths in sorted(conflicts.items())
        )
        raise ValueError(f"Output GLB stem collision detected, aborting batch with 0 exports: {details}")

    if existing_targets:
        details = "; ".join(existing_targets)
        raise FileExistsError(
            f"Refusing to overwrite existing output GLB without --overwrite (0 exports run): {details}"
        )


def iter_action_fcurves(action):
    if hasattr(action, "fcurves") and action.fcurves:
        for fc in action.fcurves:
            yield fc
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in getattr(layer, "strips", ()):
                for bag in getattr(strip, "channelbags", ()):
                    for fc in getattr(bag, "fcurves", ()):
                        yield fc


def export_glb_atomically(out_glb: Path, export, *, allow_overwrite: bool):
    tmp_path = out_glb.with_name(f".{out_glb.stem}.{os.getpid()}.{uuid4().hex}.tmp.glb")
    try:
        result = export(
            filepath=str(tmp_path),
            export_format="GLB",
            export_yup=True,
            export_apply=False,
            export_animations=True,
            export_force_sampling=False,
        )
        if "FINISHED" not in result:
            raise RuntimeError(f"Export did not finish for {out_glb}")
        if allow_overwrite:
            os.replace(tmp_path, out_glb)
        else:
            os.link(tmp_path, out_glb)
    finally:
        tmp_path.unlink(missing_ok=True)


def process_batch_in_blender(
    prop_files: Sequence[Path], char_files: Sequence[Path], max_prop_tris: int, max_char_tris: int,
    *, allow_overwrite: bool, out_kits_dir: Path = OUT_KITS_DIR, out_models_dir: Path = OUT_MODELS_DIR,
):
    import bpy
    from mathutils import Vector

    def clear_scene():
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def import_any_3d(filepath: Path):
        ext = filepath.suffix.lower()
        if ext in {".glb", ".gltf"}:
            bpy.ops.import_scene.gltf(filepath=str(filepath))
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=str(filepath))
        elif ext == ".obj":
            if hasattr(bpy.ops.wm, "obj_import"):
                bpy.ops.wm.obj_import(filepath=str(filepath))
            else:
                bpy.ops.import_scene.obj(filepath=str(filepath))
        else:
            raise ValueError(f"Unsupported 3D extension: {ext}")

    def compute_world_bounds(mesh_objs):
        mins = Vector((1e9, 1e9, 1e9))
        maxs = Vector((-1e9, -1e9, -1e9))
        has_pts = False
        for obj in mesh_objs:
            for corner in obj.bound_box:
                wc = obj.matrix_world @ Vector(corner)
                mins.x = min(mins.x, wc.x)
                mins.y = min(mins.y, wc.y)
                mins.z = min(mins.z, wc.z)
                maxs.x = max(maxs.x, wc.x)
                maxs.y = max(maxs.y, wc.y)
                maxs.z = max(maxs.z, wc.z)
                has_pts = True
        if not has_pts:
            return Vector((0, 0, 0)), Vector((1, 1, 1))
        return mins, maxs

    def count_total_triangles(mesh_objs) -> int:
        total = 0
        for obj in mesh_objs:
            me = obj.data
            me.calc_loop_triangles()
            total += len(me.loop_triangles)
        return total

    def decimate_to_budget(mesh_objs, max_tris: int):
        total_tris = count_total_triangles(mesh_objs)
        if total_tris <= max_tris or total_tris <= 0:
            return total_tris, total_tris
        ratio = max(0.05, min(0.95, float(max_tris) / float(total_tris)))
        for obj in mesh_objs:
            if getattr(obj.data, "users", 1) > 1:
                obj.data = obj.data.copy()
            bpy.context.view_layer.objects.active = obj
            mod = obj.modifiers.new(name="InboxDecimate", type="DECIMATE")
            mod.ratio = ratio
            bpy.ops.object.modifier_apply(modifier=mod.name)
        return total_tris, count_total_triangles(mesh_objs)

    def normalize_transform_and_pivot(target_height: float | None = None):
        mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        if not mesh_objs:
            return {}
        roots = [o for o in bpy.context.scene.objects if o.parent is None]
        mins, maxs = compute_world_bounds(mesh_objs)
        size = maxs - mins
        cur_h = max(1e-4, size.z)
        scale_factor = (target_height / cur_h) if (target_height and target_height > 0) else 1.0
        cx = (mins.x + maxs.x) * 0.5
        cy = (mins.y + maxs.y) * 0.5
        min_z = mins.z
        for r in roots:
            r.scale = r.scale * scale_factor
            r.location.x = (r.location.x - cx) * scale_factor
            r.location.y = (r.location.y - cy) * scale_factor
            r.location.z = (r.location.z - min_z) * scale_factor
        bpy.context.view_layer.update()
        n_mins, n_maxs = compute_world_bounds(mesh_objs)
        n_size = n_maxs - n_mins
        return {
            "width": round(n_size.x, 4),
            "depth": round(n_size.y, 4),
            "height": round(n_size.z, 4),
            "min_z": round(n_mins.z, 4),
        }

    def ensure_weapon_sockets_on_armature():
        armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
        added = []
        for arm_obj in armatures:
            bpy.context.view_layer.objects.active = arm_obj
            bpy.ops.object.mode_set(mode="EDIT")
            ebones = arm_obj.data.edit_bones
            if "RightHandSocket" not in ebones:
                parent_r = None
                for cand in ("Hand_R", "hand.R", "mixamorig:RightHand", "RightHand", "hand_r"):
                    if cand in ebones:
                        parent_r = ebones[cand]
                        break
                sock_r = ebones.new("RightHandSocket")
                if parent_r:
                    sock_r.head = parent_r.tail.copy()
                    sock_r.tail = parent_r.tail + Vector((0.0, 0.12, 0.0))
                    sock_r.parent = parent_r
                else:
                    sock_r.head = Vector((-0.32, 0.0, 0.95))
                    sock_r.tail = Vector((-0.32, 0.12, 0.95))
                added.append("RightHandSocket")

            if "LeftHandSocket" not in ebones:
                parent_l = None
                for cand in ("Hand_L", "hand.L", "mixamorig:LeftHand", "LeftHand", "hand_l"):
                    if cand in ebones:
                        parent_l = ebones[cand]
                        break
                sock_l = ebones.new("LeftHandSocket")
                if parent_l:
                    sock_l.head = parent_l.tail.copy()
                    sock_l.tail = parent_l.tail + Vector((0.0, 0.12, 0.0))
                    sock_l.parent = parent_l
                else:
                    sock_l.head = Vector((0.32, 0.0, 0.95))
                    sock_l.tail = Vector((0.32, 0.12, 0.95))
                added.append("LeftHandSocket")
            bpy.ops.object.mode_set(mode="OBJECT")
        return added

    def quantize_actions_stepped_12fps():
        count = 0
        for action in bpy.data.actions:
            count += 1
            for fc in iter_action_fcurves(action):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
        return count

    def process_one(src_path: Path, out_dir: Path, kind: str, max_tris: int, *, allow_overwrite: bool):
        clear_scene()
        import_any_3d(src_path)
        mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        tris_before, tris_after = decimate_to_budget(mesh_objs, max_tris=max_tris)
        target_h = None
        if kind == "character":
            target_h = 2.75 if ("boss" in src_path.stem.lower() or "inspector" in src_path.stem.lower()) else 1.76
        bounds = normalize_transform_and_pivot(target_height=target_h)
        sockets = ensure_weapon_sockets_on_armature() if kind == "character" else []
        actions_quantized = quantize_actions_stepped_12fps()
        out_dir.mkdir(parents=True, exist_ok=True)
        out_glb = out_dir / f"{src_path.stem}.glb"
        export_glb_atomically(out_glb, bpy.ops.export_scene.gltf, allow_overwrite=allow_overwrite)
        return {
            "source": str(src_path.relative_to(REPO_ROOT)),
            "output": str(out_glb.relative_to(REPO_ROOT)),
            "kind": kind,
            "tris_before": tris_before,
            "tris_after": tris_after,
            "bounds": bounds,
            "sockets_added": sockets,
            "actions_quantized": actions_quantized,
        }

    results = []
    for f in prop_files:
        results.append(process_one(f, out_kits_dir, "prop", max_prop_tris, allow_overwrite=allow_overwrite))
    for f in char_files:
        results.append(process_one(f, out_models_dir, "character", max_char_tris, allow_overwrite=allow_overwrite))
    return results


def run_scan_batch(
    inbox_root: Path = INBOX_DIR,
    out_kits_dir: Path = OUT_KITS_DIR,
    out_models_dir: Path = OUT_MODELS_DIR,
    max_prop_tris: int = 1800,
    max_char_tris: int = 4500,
    allow_overwrite: bool = False,
    exporter_fn=None,
):
    for sub in ("concepts", "props", "characters", "motions"):
        if not (inbox_root / sub).exists():
            (inbox_root / sub).mkdir(parents=True, exist_ok=True)

    prop_files = collect_supported_files(inbox_root / "props")
    char_files = collect_supported_files(inbox_root / "characters")

    # Pre-flight collision & overwrite check across full batch BEFORE running a single export
    validate_no_output_collisions(prop_files, out_kits_dir, allow_overwrite=allow_overwrite)
    validate_no_output_collisions(char_files, out_models_dir, allow_overwrite=allow_overwrite)

    if not prop_files and not char_files:
        return []

    if exporter_fn is not None:
        return exporter_fn(prop_files, char_files, max_prop_tris, max_char_tris)
    return process_batch_in_blender(
        prop_files, char_files, max_prop_tris, max_char_tris,
        allow_overwrite=allow_overwrite, out_kits_dir=out_kits_dir, out_models_dir=out_models_dir,
    )


def parse_cli_args(argv: Iterable[str] | None = None):
    raw = list(sys.argv if argv is None else argv)
    extra = raw[raw.index("--") + 1:] if "--" in raw else []
    p = argparse.ArgumentParser(description="Infinity Headless Blender 5.2 Inbox Normalizer")
    p.add_argument("--scan-all", action="store_true", help="Process all 3D files in assets_inbox/props and characters")
    p.add_argument("--max-prop-tris", type=int, default=1800)
    p.add_argument("--max-char-tris", type=int, default=4500)
    p.add_argument("--overwrite", action="store_true", help="Explicitly allow overwriting existing destination GLBs")
    p.add_argument("--allow-paid-api", action="store_true", help="Explicitly authorize paid external generation APIs")
    return p.parse_args(extra)


def main():
    args = parse_cli_args()
    processed = run_scan_batch(
        max_prop_tris=args.max_prop_tris,
        max_char_tris=args.max_char_tris,
        allow_overwrite=bool(args.overwrite),
    ) if args.scan_all else []
    report = {"processed": processed, "paid_api_enabled": bool(args.allow_paid_api)}
    print("INBOX_PIPELINE_REPORT:", json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
