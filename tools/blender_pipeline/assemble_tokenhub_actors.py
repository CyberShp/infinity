#!/usr/bin/env python3
"""Compile cloud-rigged actors and UAL clips for Godot and Heavy-Ink."""

from itertools import chain
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from retarget_math import (ACTOR_SPECS, ActorSpec, AnimationLibrary, BONE_MAP, BOSS_FINGER_CURL_ANGLES,
                           EXTRA_BONE_PARENTS, FINGER_CURL_ANGLES, FINGER_PARENTS, FPS, HAND_SIDES, LIMBS,
                           MIXAMO_FINGER_COLLAPSE, boss_left_hand_rotation, canonicalize_bone_name, finger_curl_axis,
                           filter_stray_arm_weights, finger_weights, forearm_alignment, grip_amount,
                           hand_alignment, hand_socket_head, lantern_plumb_axes, material_pbr_factor,
                           measured_target_hand_frame, occult_idle_socket_axes, occult_mesh_axes,
                           point_segment_distance, read_glb, resolve_build_plan,
                           retarget_rotation, rotate, select_clips, shears_mount_axes,
                           should_strip_emission, should_strip_normal, snap_facing_yaw_radians,
                           socket_axes, source_hand_frame, target_hand_frame, unit, weapon_mesh_axes)


ROOT = Path(__file__).resolve().parents[2]
TOKENHUB = ROOT / "assets_inbox" / "tokenhub"
TRIPO = ROOT / "assets_inbox" / "tripo"
TRIPO_WEAPONS = TRIPO / "weapons"
ANIMATIONS = ROOT / "assets_inbox" / "animations"
MODELS = ROOT / "sim" / "assets" / "models"
GODOT_MODELS = ROOT / "godot" / "assets" / "models"
ACTORS = tuple((spec.actor, spec.slug, spec.height, spec.filename) for spec in ACTOR_SPECS)
WEAPONS = ("weapon_sword", "weapon_cyber", "weapon_occult", "weapon_tactical")
# Grip coordinates and target lengths in Blender space after glTF import.
TRIPO_WEAPON_CALIBRATIONS = {
    "weapon_sword": ((0, -0.35, 0.055), 1.08),
    "weapon_tactical": ((0, -0.36, 0.095), 0.92),
    "weapon_cyber": ((0, -0.23, 0.14), 0.72),
}
LANTERN_PIVOT = "Lantern_Pivot"
BOSS_PROPS = {"inspector_lantern": LANTERN_PIVOT, "inspector_shears": "LeftHandSocket"}
SOLE_GROUPS = {"LeftFoot", "LeftToeBase", "RightFoot", "RightToeBase"}
MAX_TRIS = 4500
MIN_ACTOR_VERTS = 18_000
MIN_ACTOR_TRIS = 24_000
DIGITS = ("Index", "Middle", "Ring", "Pinky")
RUNTIME_PROFILES = {"godot": GODOT_MODELS, "web": MODELS}
FORBIDDEN_EXTENSIONS = {"KHR_draco_mesh_compression", "EXT_meshopt_compression",
                        "KHR_meshopt_compression", "KHR_materials_unlit"}


def blender_quaternion(xyzw):
    x, y, z, w = xyzw
    return Quaternion((w, x, y, z))


def gltf_quaternion(q):
    return q.x, q.y, q.z, q.w


def import_glb(path, **options):
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gltf(filepath=str(path), disable_bone_shape=True, **options)
    if "FINISHED" not in result:
        raise RuntimeError(f"GLB import failed: {path}")
    bpy.context.view_layer.update()
    return set(bpy.data.objects) - before


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def remap_vertex_weights(body, destinations, *, limit=None):
    """Merge source groups in one pass before removing their indices."""
    names = [group.name for group in body.vertex_groups]
    targets = [destinations.get(name, name) for name in names]
    if targets == names and limit is None:
        return
    groups_by_vertex = []
    for vertex in body.data.vertices:
        merged = {}
        for group in vertex.groups:
            target = targets[group.group]
            if target is not None and group.weight > 0.0:
                merged[target] = merged.get(target, 0.0) + group.weight
        weights = sorted(merged.items(), key=lambda item: (-item[1], item[0]))[:limit]
        if limit is not None and not weights:
            raise ValueError(f"{body.name}: vertex {vertex.index} has no skin weights")
        total = sum(weight for _, weight in weights) if limit is not None else 1.0
        groups_by_vertex.append([(name, weight / total) for name, weight in weights])
    body.vertex_groups.clear()
    groups = {name: body.vertex_groups.new(name=name) for name in dict.fromkeys(targets) if name is not None}
    for index, weights in enumerate(groups_by_vertex):
        for name, weight in weights:
            groups[name].add([index], weight, "REPLACE")


def canonicalize_skeleton(rig, body):
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bones = rig.data.bones
    names = {bone.name: canonicalize_bone_name(bone.name) for bone in bones}
    canonical = set(names.values())
    missing = BONE_MAP.keys() - canonical - {"root"}
    if missing or len(canonical) != len(names):
        raise ValueError(f"{rig.name}: missing humanoid bones {sorted(missing)} or duplicate canonical names")
    for original, name in names.items():
        if original != name:
            bones[original].name = name
    has_native_fingers = all(side + "Hand" + digit + "1" in bones
                             for side, _ in HAND_SIDES for digit in ("Index", "Middle", "Pinky"))
    keep = BONE_MAP.keys() | (MIXAMO_FINGER_COLLAPSE.keys() if has_native_fingers else set())
    drop = set(bones.keys()) - keep
    replacement = {}
    for name in drop:
        ancestor = bones[name].parent
        while ancestor is not None and ancestor.name not in keep:
            ancestor = ancestor.parent
        replacement[name] = EXTRA_BONE_PARENTS.get(name, ancestor.name if ancestor else None)
    destinations = {}
    for group in body.vertex_groups:
        name = canonicalize_bone_name(group.name)
        if name in keep:
            destinations[group.name] = name
        elif name in replacement:
            destinations[group.name] = replacement[name]
        else:
            raise ValueError(f"{rig.name}: vertex group {group.name} has no corresponding bone")
    remap_vertex_weights(body, destinations)

    bpy.ops.object.mode_set(mode="EDIT")
    try:
        edit_bones = rig.data.edit_bones
        for bone in edit_bones:
            parent = bone.parent
            if bone.name in keep and parent is not None and parent.name in drop:
                while parent is not None and parent.name in drop:
                    parent = parent.parent
                bone.use_connect = False
                bone.parent = parent
        for name in drop:
            edit_bones.remove(edit_bones[name])
        if "root" not in edit_bones:
            root = edit_bones.new("root")
            root.head = (0, 0, 0)
            root.tail = (0, 0.10, 0)
            root.roll = 0.0
            root.use_deform = True
        hips = edit_bones["Hips"]
        if hips.parent != edit_bones["root"]:
            hips.use_connect = False
            hips.parent = edit_bones["root"]
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    return has_native_fingers


def load_actor(path, height):
    objects = import_glb(path, guess_original_bind_pose=True, bone_heuristic="TEMPERANCE")
    rigs = [obj for obj in objects if obj.type == "ARMATURE"]
    if len(rigs) != 1:
        raise ValueError(f"{path}: expected one armature, got {len(rigs)}")
    rig = rigs[0]
    bodies = sorted((
        obj for obj in objects
        if obj.type == "MESH" and any(mod.type == "ARMATURE" and mod.object == rig
                                      for mod in obj.modifiers)
    ), key=lambda obj: obj.name)
    if not bodies:
        raise ValueError(f"{path}: expected a skinned character")

    # Keep the imported inverse bind pose. TokenHub also supplies T-pose node offsets.
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.matrix_basis = Matrix.Identity(4)
    rig_world = rig.matrix_world.copy()
    bones = {canonicalize_bone_name(bone.name): bone for bone in rig.data.bones}
    if missing := BONE_MAP.keys() - bones.keys() - {"root"}:
        raise ValueError(f"{path}: missing humanoid bones {sorted(missing)}")
    forward = sum((rig_world.to_3x3() @ (bones[side + "ToeBase"].head_local
                                         - bones[side + "Foot"].head_local)
                   for side in ("Left", "Right")), Vector((0, 0, 0)))
    facing = Matrix.Rotation(snap_facing_yaw_radians(forward.xy), 4, "Z")
    rig_world = facing @ rig_world
    center = rig_world @ ((bones["LeftFoot"].head_local + bones["RightFoot"].head_local) * 0.5)
    body_transforms = {body: facing @ body.matrix_world for body in bodies}
    elevations = [(matrix @ vertex.co).z for body, matrix in body_transforms.items()
                  for vertex in body.data.vertices]
    bottom, top = min(elevations), max(elevations)
    if top <= bottom:
        raise ValueError(f"{path}: character has no height")
    factor = height / (top - bottom)
    normalize = Matrix.Scale(factor, 4) @ Matrix.Translation((-center.x, -center.y, -bottom))

    # Put every skin in common world space before joining by UV and group name.
    rig.data.transform(normalize @ rig_world)
    rig.parent = None
    rig.matrix_parent_inverse = Matrix.Identity(4)
    rig.matrix_basis = Matrix.Identity(4)
    bpy.ops.object.select_all(action="DESELECT")
    for mesh, matrix in body_transforms.items():
        if mesh.data.users > 1:
            mesh.data = mesh.data.copy()
        if mesh.data.uv_layers:
            mesh.data.uv_layers[0].name = "UVMap"
        mesh.data.transform(normalize @ matrix, shape_keys=True)
        mesh.parent = None
        mesh.matrix_parent_inverse = Matrix.Identity(4)
        mesh.matrix_basis = Matrix.Identity(4)
        mesh.select_set(True)
    for obj in objects - {rig, *bodies}:
        bpy.data.objects.remove(obj, do_unlink=True)
    body = bodies[0]
    bpy.context.view_layer.objects.active = body
    if len(bodies) > 1:
        bpy.context.view_layer.update()
        if "FINISHED" not in bpy.ops.object.join():
            raise ValueError(f"{path}: could not join the skinned meshes")
    body.parent = rig
    body.name = "SkinnedMesh"
    body.data.calc_loop_triangles()
    if len(body.data.vertices) < MIN_ACTOR_VERTS or len(body.data.loop_triangles) < MIN_ACTOR_TRIS:
        raise ValueError(f"{path}: expected at least {MIN_ACTOR_VERTS:,} vertices and {MIN_ACTOR_TRIS:,} triangles")
    bpy.context.view_layer.update()

    has_native_fingers = canonicalize_skeleton(rig, body)
    bones = rig.data.bones
    left_arm = bones["LeftForeArm"].head_local - bones["LeftArm"].head_local
    right_arm = bones["RightForeArm"].head_local - bones["RightArm"].head_local
    if (left_arm.x <= 0.0 or right_arm.x >= 0.0 or not -0.98 <= left_arm.normalized().z <= 0.25
            or not bones["Head"].head_local.z > bones["Hips"].head_local.z > bones["LeftFoot"].head_local.z):
        raise ValueError(f"{path}: imported bind pose is not a forward-facing A-pose or T-pose")
    hand_landmarks = {}
    if has_native_fingers:
        for side, _ in HAND_SIDES:
            hand = side + "Hand"
            required = [hand] + [f"{hand}{digit}{joint}" for digit in (*DIGITS, "Thumb") for joint in (1, 2, 3)]
            missing = set(required).difference(bones.keys())
            if missing:
                raise ValueError(f"{path}: Mixamo hand lacks landmarks {sorted(missing)}")
            hand_landmarks.update({name: bones[name].head_local.copy() for name in required})
    return rig, body, has_native_fingers, hand_landmarks


def texture_nodes(socket, visited):
    for link in socket.links:
        node = link.from_node
        if node in visited:
            continue
        visited.add(node)
        if node.type == "TEX_IMAGE" and node.image:
            yield node
        else:
            for incoming in node.inputs:
                yield from texture_nodes(incoming, visited)


def scalar_socket_value(socket):
    if not socket.is_linked:
        return socket.default_value
    link = socket.links[0]
    # Exported glTF strength is scalar. The exporter uses factor 1 when the
    # graph has no constant factor.
    return link.from_socket.default_value if link.from_node.type == "VALUE" else 1.0


def clean_materials(mesh, scratch, *, character=False, weapon=False, profile="web"):
    base_limit, data_limit, emission_limit = {"godot": (2048, 2048, 1024),
                                             "web": (1024, 512, 512)}[profile]
    if weapon:
        base_limit, data_limit = {"godot": (1024, 1024), "web": (512, 256)}[profile]
    resized = {}
    for material in set(mesh.data.materials) - {None}:
        tree = material.node_tree
        shaders = [node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"] if tree else []
        if not shaders:
            raise ValueError(f"{mesh.name}: material {material.name!r} requires a Principled BSDF")
        for bsdf in shaders:
            color = bsdf.inputs["Emission Color"]
            strength = bsdf.inputs["Emission Strength"]
            rgb = tuple(color.default_value)[:3]
            emission = scalar_socket_value(strength)
            for link in list(strength.links):
                tree.links.remove(link)
            if should_strip_emission(rgb, emission, textured=any(texture_nodes(color, set()))):
                for link in list(color.links):
                    tree.links.remove(link)
                color.default_value = (0, 0, 0, 1)
                emission = 0.0
            strength.default_value = min(emission, 1.6)
            if character:
                for name, fallback in (("Roughness", 0.68), ("Metallic", 0.12)):
                    socket = bsdf.inputs[name]
                    socket.default_value = material_pbr_factor(linked=socket.is_linked, fallback=fallback)
            for link in list(bsdf.inputs["Normal"].links):
                node = link.from_node
                if node.type == "NORMAL_MAP":
                    amount = scalar_socket_value(node.inputs["Strength"])
                    if should_strip_normal(linked=node.inputs["Color"].is_linked, strength=amount):
                        tree.links.remove(link)

            alpha = bsdf.inputs["Alpha"]
            opaque = not alpha.is_linked and alpha.default_value >= 1.0
            texture_specs = {}
            for name, limit, colorspace in (
                ("Base Color", base_limit, "sRGB"), ("Alpha", base_limit, "sRGB"),
                ("Roughness", data_limit, "Non-Color"), ("Metallic", data_limit, "Non-Color"),
                ("Normal", data_limit, "Non-Color"), ("Emission Color", emission_limit, "sRGB"),
            ):
                for node in texture_nodes(bsdf.inputs[name], set()):
                    jpeg = name == "Base Color" and opaque and (
                        profile == "web" or node.image.file_format == "JPEG")
                    node_limit = limit
                    if node in texture_specs:
                        previous_limit, previous_jpeg, _ = texture_specs[node]
                        node_limit, jpeg = min(limit, previous_limit), jpeg and previous_jpeg
                    texture_specs[node] = node_limit, jpeg, colorspace
            for node, (limit, jpeg, colorspace) in texture_specs.items():
                image = node.image
                width, height = image.size
                if min(width, height) == 0:
                    raise ValueError(f"Image {image.name!r} has no decoded pixels")
                ratio = min(1.0, limit / max(width, height))
                size = tuple(max(1, round(n * ratio)) for n in (width, height))
                file_format = "JPEG" if jpeg else "PNG"
                if (size == (width, height) and image.file_format == file_format
                        and image.colorspace_settings.name == colorspace
                        and not (jpeg and profile == "web")):
                    continue
                key = image, size, file_format, colorspace
                if key not in resized:
                    # Image.scale alone leaves the original packed bytes intact.
                    with TemporaryDirectory(dir=scratch) as images:
                        path = Path(images) / ("texture.jpg" if jpeg else "texture.png")
                        copy = image.copy()
                        try:
                            copy.colorspace_settings.name = colorspace
                            if size != (width, height):
                                copy.scale(*size)
                            copy.filepath_raw = str(path)
                            copy.file_format = file_format
                            if jpeg:
                                copy.save(quality=88)
                            else:
                                copy.save()
                            packed = bpy.data.images.load(str(path), check_existing=False)
                            packed.name = f"{image.name}_{size[0]}x{size[1]}"
                            packed.colorspace_settings.name = colorspace
                            packed.alpha_mode = image.alpha_mode
                            packed.pack()
                            resized[key] = packed
                        finally:
                            bpy.data.images.remove(copy)
                node.image = resized[key]


def limb_alignments(rig, source_rest, hand_frames):
    result = {}
    for side, suffix in HAND_SIDES:
        hand = side + "Hand"
        alignment, roll = hand_alignment(hand_frames[side], source_hand_frame(source_rest, suffix))
        result[hand] = blender_quaternion(alignment)
        forearm = side + "ForeArm"
        bone = rig.data.bones[forearm]
        target = tuple((bone.tail_local - bone.head_local).normalized())
        source = unit(rotate(source_rest[BONE_MAP[forearm]][1], (0, 1, 0)))
        result[forearm] = blender_quaternion(forearm_alignment(target, source, roll))
    for name in LIMBS - result.keys():
        bone = rig.data.bones[name]
        target_direction = (bone.tail_local - bone.head_local).normalized()
        source_direction = Vector(rotate(source_rest[BONE_MAP[name]][1], (0, 1, 0)))
        result[name] = target_direction.rotation_difference(source_direction)
    return result


def add_hand_rig(rig, body, hand_frames, *, boss, has_native_fingers=False, hand_landmarks=None):
    hand_samples = {side: [] for side, _ in HAND_SIDES}
    hand_groups = {body.vertex_groups[side + "Hand"].index: side for side, _ in HAND_SIDES}
    if has_native_fingers:
        hand_groups.update({group.index: side for side, _ in HAND_SIDES for group in body.vertex_groups
                            if group.name in MIXAMO_FINGER_COLLAPSE and group.name.startswith(side)})
    for vertex in body.data.vertices:
        combined = {}
        for group in vertex.groups:
            if group.group in hand_groups and group.weight > 0.0:
                side = hand_groups[group.group]
                combined[side] = combined.get(side, 0.0) + group.weight
        for side, weight in combined.items():
            hand_samples[side].append((vertex.index, vertex.co.copy(), weight))

    hands = {}
    for side, _ in HAND_SIDES:
        wrist = rig.data.bones[side + "Hand"].head_local.copy()
        forward, thumb, _ = map(Vector, hand_frames[side])
        samples = [(index, (co - wrist).dot(forward), (co - wrist).dot(thumb), weight)
                   for index, co, weight in hand_samples[side]]
        length = max((u for _, u, _, weight in samples if weight > 0.25), default=0.0)
        if length <= 0.0:
            raise ValueError(f"{rig.name} {side}Hand has no weighted vertices past its wrist")
        hands[side] = length, samples

    native_bones = []
    if has_native_fingers:
        native_bones = [name for name in rig.data.bones.keys() if name in MIXAMO_FINGER_COLLAPSE]
        remap_vertex_weights(body, MIXAMO_FINGER_COLLAPSE, limit=4)

    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bones = rig.data.edit_bones
        for name in native_bones:
            bones.remove(bones[name])
        for side, _ in HAND_SIDES:
            name = side + "Hand"
            parent = bones[name]
            length, _ = hands[side]
            forward, thumb, _ = hand_frames[side]
            wrist = parent.head
            if has_native_fingers:
                finger_knuckle, finger_joint, fingertip = (
                    sum((hand_landmarks[f"{name}{digit}{joint}"] for digit in DIGITS),
                        Vector((0, 0, 0))) / len(DIGITS) for joint in (1, 2, 3)
                )
                thumb_base, thumb_joint, thumb_tip = (hand_landmarks[f"{name}Thumb{joint}"] for joint in (1, 2, 3))
            else:
                f, t = Vector(forward) * length, Vector(thumb) * length
                finger_knuckle, finger_joint, fingertip = (wrist + f * u for u in (0.44, 0.70, 0.98))
                thumb_base = wrist + f * 0.22 + t * 0.20
                thumb_joint = wrist + f * 0.46 + t * 0.36
                thumb_tip = wrist + f * 0.68 + t * 0.42
            for segment, head, tail, connected in (
                ("Fingers1", finger_knuckle, finger_joint, False),
                ("Fingers2", finger_joint, fingertip, True),
                ("Thumb1", thumb_base, thumb_joint, False),
                ("Thumb2", thumb_joint, thumb_tip, True),
            ):
                bone = bones.new(side + segment)
                bone.parent = bones[FINGER_PARENTS[bone.name]]
                bone.head, bone.tail = head, tail
                bone.use_connect = connected
                bone.use_deform = True

            _, y, z = socket_axes(forward, thumb)
            socket = bones.new(name + "Socket")
            socket.parent = parent
            socket.use_connect = False
            socket.use_deform = True
            socket.head = hand_socket_head(tuple(wrist), hand_frames[side], length, boss=boss)
            socket.tail = socket.head + Vector(y) * (length * 0.22)
            # Blender's Y-up exporter maps a joint-local +Z directly to glTF +Z.
            # A weapon's -Y geometry becomes glTF +Z and follows this roll axis.
            socket.align_roll(Vector(z))
        if boss:
            pivot = bones.new(LANTERN_PIVOT)
            pivot.parent = bones["RightHandSocket"]
            pivot.use_connect = False
            pivot.use_deform = True
            pivot.head = pivot.parent.head
            pivot.tail = pivot.head + Vector((0, 0, 0.10))
            pivot.align_roll(Vector((0, 1, 0)))
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")

    if not has_native_fingers:
        for side, _ in HAND_SIDES:
            length, samples = hands[side]
            hand_group = body.vertex_groups[side + "Hand"]
            groups = [body.vertex_groups.new(name=side + segment) for segment in FINGER_CURL_ANGLES]
            for index, u, w, weight in samples:
                palm, *digits = finger_weights(u / length, w / length, boss=boss)
                if palm == 1.0:
                    continue
                if palm > 0.0:
                    hand_group.add([index], weight * palm, "REPLACE")
                else:
                    hand_group.remove([index])
                for group, fraction in zip(groups, digits):
                    if fraction > 0.0:
                        group.add([index], weight * fraction, "REPLACE")
    for name in FINGER_PARENTS:
        rig.pose.bones[name].rotation_mode = "QUATERNION"
    if boss:
        rig.pose.bones[LANTERN_PIVOT].rotation_mode = "QUATERNION"
    else:
        rig.pose.bones["LeftHandSocket"].rotation_mode = "QUATERNION"


def prune_stray_arm_weights(rig, body):
    bones = rig.data.bones
    arm_segments = {}
    arm_groups = set()
    for side, _ in HAND_SIDES:
        hand, forearm = side + "Hand", side + "ForeArm"
        wrist = tuple(bones[hand].head_local)
        arm_segments[hand] = tuple((wrist, tuple(bones[side + digit].tail_local))
                                   for digit in ("Fingers2", "Thumb2"))
        arm_segments[forearm] = ((tuple(bones[forearm].head_local), wrist),)
        arm_groups.update((hand, forearm, *(side + digit for digit in FINGER_CURL_ANGLES)))
    fallback_segments = {
        name: (tuple(bones[name].head_local), tuple(bones[name].tail_local))
        for name in ("Hips", "Spine", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg")
    }
    groups = {group.name: group for group in body.vertex_groups}
    names = list(groups)
    for vertex in body.data.vertices:
        weights = {names[group.group]: group.weight for group in vertex.groups if group.weight > 0.0}
        if weights and arm_groups.isdisjoint(weights):
            continue
        # load_actor puts both mesh vertices and rest bones in normalized rig space.
        point = tuple(vertex.co)
        fallback = "Hips"
        if weights.keys() <= arm_groups:
            fallback = min(fallback_segments,
                           key=lambda name: point_segment_distance(point, *fallback_segments[name]))
        filtered = filter_stray_arm_weights(point, weights, arm_segments, fallback)
        if filtered.keys() == weights.keys():
            continue
        index = [vertex.index]
        for name in weights.keys() - filtered.keys():
            groups[name].remove(index)
        for name, weight in filtered.items():
            if name not in groups:
                groups[name] = body.vertex_groups.new(name=name)
                names.append(name)
            groups[name].add(index, weight, "REPLACE")


class SoleGeometry:
    """Foot and toe vertices, with all contributing weights prebound for Z queries."""

    def __init__(self, rig, body):
        groups = {group.index: group.name for group in body.vertex_groups
                  if group.name in BONE_MAP}
        contributions = {}
        self.count = 0
        for vertex in body.data.vertices:
            weights = [(groups[g.group], g.weight) for g in vertex.groups
                       if g.group in groups and g.weight > 0.0]
            total = sum(weight for _, weight in weights)
            if total <= 0 or sum(w for n, w in weights if n in SOLE_GROUPS) < total * 0.5:
                continue
            for name, weight in weights:
                contributions.setdefault(name, []).append((self.count, (*vertex.co, 1.0),
                                                            weight / total))
            self.count += 1
        if not self.count:
            raise ValueError("No skinned foot vertices to use for ground correction")
        self.contributions = {}
        for name, points in contributions.items():
            indices, coords, weights = zip(*points)
            inverse_bind = np.array(rig.data.bones[name].matrix_local.inverted())
            local = np.array(coords) @ inverse_bind.T
            self.contributions[name] = np.array(indices), local * np.array(weights)[:, None]

    def lowest_z(self, posed):
        z = np.zeros(self.count)
        for name, (indices, local) in self.contributions.items():
            z[indices] += local @ np.array(posed[name][2])
        return z.min()


def bake_clips(rig, body, clips, alignments, hand_frames, height_ratio):
    animation = rig.animation_data_create()
    bones = [bone for bone in rig.data.bones if bone.name in BONE_MAP]
    bones.sort(key=lambda bone: len(bone.parent_recursive))
    rest = {bone.name: bone.matrix_local.copy() for bone in bones}
    rest_rotation = {name: gltf_quaternion(matrix.to_quaternion()) for name, matrix in rest.items()}
    alignment = {name: gltf_quaternion(q) for name, q in alignments.items()}
    identity_rotation = (0.0, 0.0, 0.0, 1.0)
    identity_matrix = Matrix.Identity(4)
    soles = SoleGeometry(rig, body)
    lantern = rig.data.bones.get(LANTERN_PIVOT)
    boss = lantern is not None
    finger_angles = BOSS_FINGER_CURL_ANGLES if boss else FINGER_CURL_ANGLES
    if boss:
        right_socket = lantern.parent
        rest[right_socket.name] = right_socket.matrix_local.copy()
        rest[lantern.name] = lantern.matrix_local.copy()
        left_bind_palm = tuple(rest["LeftHand"].to_3x3().transposed() @ Vector(hand_frames["Left"][2]))
    else:
        idle_socket_axes = occult_idle_socket_axes(clips["idle"], clips["occult_cast"])
        idle_socket_rotation = Matrix(idle_socket_axes).transposed().to_quaternion()
    curl_axes = {}
    for side, _ in HAND_SIDES:
        for segment, angle in finger_angles.items():
            bone = rig.data.bones[side + segment]
            direction = tuple(bone.tail_local - bone.head_local)
            axis = Vector(finger_curl_axis(direction, hand_frames[side], segment))
            curl_axes[bone.name] = bone.matrix_local.to_quaternion().inverted() @ axis, math.radians(angle)
    for clip_name, clip in clips.items():
        source_rest = clip.library.rest
        rotations = {bone.name: [] for bone in bones if bone.name != "root"}
        rotations.update({name: [] for name in FINGER_PARENTS})
        if boss:
            rotations[LANTERN_PIVOT] = []
        else:
            socket_rotation = idle_socket_rotation if clip_name == "idle" else blender_quaternion(identity_rotation)
            rotations["LeftHandSocket"] = [socket_rotation] * (clip.last_frame + 1)
        hips_locations = []
        previous_bail_x = None
        for _, sample in clip.frames():
            posed = {"root": rest["root"]}
            for bone in bones:
                name = bone.name
                if name == "root":
                    continue
                parent = bone.parent.name
                transforms = {"parent_matrix": posed[parent], "parent_matrix_local": rest[parent]}
                # FK transports the rest head with the parent. Only Hips adds
                # world vertical displacement, so no limb is pulled off its joint.
                base = bone.convert_local_to_pose(identity_matrix, rest[name], **transforms)
                position = base.translation
                source_name = BONE_MAP[name]
                if name == "Hips":
                    position.z += (sample[source_name][0][2] - source_rest[source_name][0][2]) * height_ratio
                    hips_parent_basis = base.to_3x3().inverted()
                rotation = retarget_rotation(sample[source_name][1], source_rest[source_name][1],
                                             alignment.get(name, identity_rotation), rest_rotation[name])
                if boss and name == "LeftHand":
                    rotation = boss_left_hand_rotation(rotation, left_bind_palm, clip_name)
                matrix = blender_quaternion(rotation).to_matrix().to_4x4()
                matrix.translation = position
                posed[name] = matrix
                basis = bone.convert_local_to_pose(matrix, rest[name], invert=True, **transforms)
                append_rotation(rotations[name], basis.to_quaternion())
                if name == "Hips":
                    hips_locations.append(basis.translation)

            for side, suffix in HAND_SIDES:
                # The player can cast while a solid weapon is still equipped.
                # The left hand follows UAL. The Inspector has a prop in each hand.
                amount = grip_amount(sample, suffix, holding_handle=side == "Right", boss=boss)
                for segment in finger_angles:
                    name = side + segment
                    axis, angle = curl_axes[name]
                    append_rotation(rotations[name], Quaternion(axis, angle * amount))

            if boss:
                socket_name = right_socket.name
                posed[socket_name] = right_socket.convert_local_to_pose(
                    identity_matrix, rest[socket_name],
                    parent_matrix=posed["RightHand"], parent_matrix_local=rest["RightHand"],
                )
                socket_pose = posed[socket_name]
                axes = lantern_plumb_axes(tuple(socket_pose.col[2][:3]), previous_bail_x)
                previous_bail_x = axes[0]
                desired_lantern_world = Matrix(axes).transposed().to_4x4()
                desired_lantern_world.translation = socket_pose.translation
                lantern_basis = lantern.convert_local_to_pose(
                    desired_lantern_world, rest[LANTERN_PIVOT], invert=True,
                    parent_matrix=posed[socket_name], parent_matrix_local=rest[socket_name],
                )
                append_rotation(rotations[LANTERN_PIVOT], lantern_basis.to_quaternion())

            # Every foot is below Hips in the hierarchy. Lifting Hips raises
            # the actual weighted sole geometry by the same world displacement.
            lift = max(0.0, -0.002 - soles.lowest_z(posed))
            hips_locations[-1] += hips_parent_basis @ Vector((0.0, 0.0, lift))

        action = bpy.data.actions.new(clip_name)
        slot = action.slots.new(rig.id_type, rig.name)
        keyframe_strip = action.layers.new("Retargeted").strips.new(type="KEYFRAME")
        channelbag = keyframe_strip.channelbags.new(slot)
        for name, values in rotations.items():
            key_channel(channelbag, rig.pose.bones[name].path_from_id("rotation_quaternion"), values)
        key_channel(channelbag, rig.pose.bones["Hips"].path_from_id("location"), hips_locations)
        track = animation.nla_tracks.new()
        track.name = clip_name
        strip = track.strips.new(clip_name, 0, action)
        strip.name = clip_name
        strip.action_slot = slot
        strip.extrapolation = "NOTHING"
        track.mute = True
        print(f"{rig.name}: {clip_name} <- {clip.source_name} ({clip.library.path.name}), "
              f"{clip.last_frame + 1} frames")

    animation.action = None
    animation.use_nla = True
    bpy.context.scene.frame_start = 0
    bpy.context.scene.frame_end = max(clip.last_frame for clip in clips.values())
    bpy.context.scene.frame_set(0)


def append_rotation(values, rotation):
    if values:
        rotation.make_compatible(values[-1])
    values.append(rotation)


def key_channel(channelbag, path, values):
    for axis in range(len(values[0])):
        curve = channelbag.fcurves.new(data_path=path, index=axis)
        points = curve.keyframe_points
        points.add(len(values))
        coordinates = list(chain.from_iterable((frame, value[axis]) for frame, value in enumerate(values)))
        points.foreach_set("co", coordinates)
        for point in points:
            point.interpolation = "LINEAR"
        curve.update()


def limit_prop_triangles(prop):
    prop.data.calc_loop_triangles()
    triangle_count = len(prop.data.loop_triangles)
    if triangle_count > MAX_TRIS:
        modifier = prop.modifiers.new("Prop triangle budget", "DECIMATE")
        modifier.ratio = (MAX_TRIS - 1) / triangle_count
        modifier.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = prop
        with bpy.context.temp_override(object=prop, active_object=prop):
            if "FINISHED" not in bpy.ops.object.modifier_apply(modifier=modifier.name):
                raise RuntimeError(f"{prop.name}: failed to decimate prop")
        prop.data.calc_loop_triangles()
    if not 0 < len(prop.data.loop_triangles) <= MAX_TRIS:
        raise ValueError(f"{prop.name}: expected 1–{MAX_TRIS} triangles, got {len(prop.data.loop_triangles)}")


def build_prop(name, builder, material, *, calibrated_axes=None):
    # Procedural geometry keeps the handle and its clearances reproducible.
    prop = builder(name, material, calibrated_axes=calibrated_axes)
    limit_prop_triangles(prop)
    return prop


def build_tripo_weapon(name, path):
    # Weld glTF's split vertices where possible while retaining per-loop UVs.
    objects = import_glb(path, merge_vertices=True)
    meshes = [obj for obj in objects if obj.type == "MESH"]
    if len(meshes) != 1 or not meshes[0].data.uv_layers:
        raise ValueError(f"{path}: expected one textured weapon mesh with UVs")
    prop = meshes[0]
    prop.data.transform(prop.matrix_world.copy())
    prop.parent = None
    prop.matrix_parent_inverse = Matrix.Identity(4)
    prop.matrix_basis = Matrix.Identity(4)
    for obj in objects - {prop}:
        bpy.data.objects.remove(obj, do_unlink=True)
    prop.name = name
    limit_prop_triangles(prop)
    prop.data.validate(clean_customdata=False)
    prop.data.name = f"{name}_Mesh"
    if not prop.data.uv_layers:
        raise ValueError(f"{path}: decimation removed the weapon UVs")

    # Measure after decimation so the finished mesh has the calibrated length.
    grip, target_length = TRIPO_WEAPON_CALIBRATIONS[name]
    y_coordinates = [vertex.co.y for vertex in prop.data.vertices]
    length = max(y_coordinates) - min(y_coordinates)
    if length <= 0.0:
        raise ValueError(f"{path}: expected a weapon with length along Y")
    orientation = Matrix.Rotation(math.pi, 4, "Z")
    if name == "weapon_sword":
        orientation = orientation @ Matrix.Rotation(math.pi / 2, 4, "Y")
    transform = orientation @ Matrix.Scale(target_length / length, 4) @ Matrix.Translation(-Vector(grip))
    if name == "weapon_cyber":
        transform = Matrix(weapon_mesh_axes(name)).transposed().to_4x4() @ transform
    prop.data.transform(transform)
    return prop


def skin_prop(prop, rig, joint, mesh_to_joint):
    prop.data.transform(rig.data.bones[joint].matrix_local @ mesh_to_joint, shape_keys=True)
    prop.parent = rig
    prop.matrix_parent_inverse = Matrix.Identity(4)
    prop.matrix_basis = Matrix.Identity(4)
    prop.vertex_groups.clear()
    group = prop.vertex_groups.new(name=joint)
    group.add(list(range(len(prop.data.vertices))), 1.0, "REPLACE")
    armature_modifier = prop.modifiers.new("Rigid prop skin", "ARMATURE")
    armature_modifier.object = rig


def export_glb(path, *, animated, profile):
    options = {
        "filepath": str(path), "export_format": "GLB", "export_yup": True,
        "export_apply": False, "export_materials": "EXPORT", "export_skins": animated,
        "export_animations": animated, "export_tangents": profile == "godot",
        "export_all_influences": False, "export_armature_object_remove": False,
        "export_image_format": "AUTO", "export_image_quality": 88, "export_jpeg_quality": 88,
        "export_draco_mesh_compression_enable": False, "export_meshopt_compression_enable": False,
    }
    if animated:
        options.update(
            export_animation_mode="NLA_TRACKS",
            export_nla_strips=True,
            export_force_sampling=True,
            export_frame_step=1,
            export_frame_range=False,
            export_rest_position_armature=True,
            export_optimize_animation_size=True,
        )
    exporter = bpy.ops.export_scene.gltf
    supported = exporter.get_rna_type().properties.keys()
    result = exporter(**{name: value for name, value in options.items() if name in supported})
    if "FINISHED" not in result:
        raise RuntimeError(f"GLB export failed: {path}")
    return read_glb(path)


def validate_extensions(document):
    extensions = set(document.get("extensionsUsed", ())) | set(document.get("extensionsRequired", ()))
    if forbidden := FORBIDDEN_EXTENSIONS & extensions:
        raise ValueError(f"GLB uses unsupported runtime extensions: {sorted(forbidden)}")


def validate_actor(document, clips, height, *, boss, profile="web", require_pbr=False):
    validate_extensions(document)
    nodes = document["nodes"]
    indices = {node.get("name"): i for i, node in enumerate(nodes)}
    skins = document["skins"]
    prop_parents = {"LeftHandSocket": "LeftHand", "RightHandSocket": "RightHand"}
    if boss:
        prop_parents[LANTERN_PIVOT] = "RightHandSocket"
    prop_parents.update(FINGER_PARENTS)
    expected = BONE_MAP.keys() | prop_parents.keys()
    if (len(skins) != 1 or len(skins[0]["joints"]) != len(expected)
            or {nodes[i]["name"] for i in skins[0]["joints"]} != expected):
        raise ValueError(f"Exported actor skin differs from its {len(expected)}-joint contract")
    for name, parent in (prop_parents | {"Hips": "root"}).items():
        if indices[name] not in nodes[indices[parent]].get("children", ()):
            raise ValueError(f"{name} was exported under the wrong parent")
    if boss and max(map(abs, nodes[indices[LANTERN_PIVOT]].get("translation", (0, 0, 0)))) > 1e-5:
        raise ValueError("Lantern pivot is offset from the right-hand grip")
    expected_meshes = {"SkinnedMesh"} | (BOSS_PROPS.keys() if boss else set())
    if {node.get("name") for node in nodes if "mesh" in node} != expected_meshes:
        raise ValueError("Actor GLB contains an unexpected set of meshes")
    if any(nodes[indices[name]].get("skin") != 0 for name in expected_meshes):
        raise ValueError("An exported actor mesh is missing its skin")
    body = document["meshes"][nodes[indices["SkinnedMesh"]]["mesh"]]
    primitives = body["primitives"]
    bounds = [document["accessors"][p["attributes"]["POSITION"]] for p in primitives]
    vertex_count = sum(accessor["count"] for accessor in bounds)
    triangle_count = sum((document["accessors"][p["indices"]]["count"] if "indices" in p else a["count"]) // 3
                         for p, a in zip(primitives, bounds) if p.get("mode", 4) == 4)
    if vertex_count < MIN_ACTOR_VERTS or triangle_count < MIN_ACTOR_TRIS:
        raise ValueError(f"Exported body has only {vertex_count:,} vertices / {triangle_count:,} triangles")
    for primitive in primitives:
        if ("TANGENT" in primitive["attributes"]) != (profile == "godot"):
            raise ValueError(f"Exported body tangents differ from the {profile} profile")
        if require_pbr:
            material = document["materials"][primitive["material"]]
            pbr = material.get("pbrMetallicRoughness", {})
            if not {"baseColorTexture", "metallicRoughnessTexture"} <= pbr.keys() or "normalTexture" not in material:
                raise ValueError(f"Exported body material {material['name']!r} lost a PBR texture")
            if any(pbr.get(factor, 1.0) != 1.0 for factor in ("metallicFactor", "roughnessFactor")):
                raise ValueError(f"Exported body material {material['name']!r} attenuated the metallic/roughness map")
    ground, top = min(p["min"][1] for p in bounds), max(p["max"][1] for p in bounds)
    if abs(ground) > 0.001 or abs(top - height) > 0.001:
        raise ValueError(f"Exported body Y bounds [{ground}, {top}] differ from [0, {height}]")
    animations = document.get("animations", [])
    if len(animations) != len(clips) or {clip["name"] for clip in animations} != clips.keys():
        raise ValueError(f"Unexpected exported clips: {[clip['name'] for clip in animations]}")
    required_channels = [("Hips", "translation")]
    required_channels.extend((name, "rotation") for name in FINGER_PARENTS)
    if boss:
        required_channels.append((LANTERN_PIVOT, "rotation"))
    else:
        required_channels.append(("LeftHandSocket", "rotation"))
    for animation in animations:
        targets = {(c["target"].get("node"), c["target"]["path"]) for c in animation["channels"]}
        for name, path in required_channels:
            if (indices[name], path) not in targets:
                raise ValueError(f"Missing {name} {path} in {animation['name']}")


def main(fallback=None, material_factory=None):
    if fallback is None:
        from build_rigged_actors import build_fallback_prop, build_prop_material
        fallback, material_factory = build_fallback_prop, build_prop_material

    catalog_path = Path(__file__).resolve().parent / "ual_clip_catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    actors, build_weapons = resolve_build_plan(argv, {"tripo": TRIPO, "tokenhub": TOKENHUB},
                                               specs=ACTOR_SPECS, description=__doc__)

    joint_names = [node["name"] for node in catalog["shared_rig"]["nodes"]
                   if node["joint_index"] is not None]
    for file in catalog["libraries"]:
        if not (ANIMATIONS / file).is_file():
            raise FileNotFoundError(
                f"Required CC0 animation pack missing: {ANIMATIONS / file} "
                "(stage via `python3 tools/blender_pipeline/stage_ual_animations.py`)"
            )
    libraries = {file: AnimationLibrary(ANIMATIONS / file, joint_names)
                 for file in catalog["libraries"]}
    source_rest = libraries["UAL1_Standard.glb"].rest
    source_header = libraries["UAL1_Standard.glb"].document
    source_primitives = source_header["meshes"][0]["primitives"]
    source_positions = [source_header["accessors"][p["attributes"]["POSITION"]] for p in source_primitives]
    source_height = max(p["max"][1] for p in source_positions) - min(p["min"][1] for p in source_positions)

    player_clips = select_clips(catalog, "Player", libraries)
    occult_axes = occult_mesh_axes(player_clips["occult_cast"])

    for directory in RUNTIME_PROFILES.values():
        directory.mkdir(parents=True, exist_ok=True)
    with (TemporaryDirectory(prefix=".actors-", dir=GODOT_MODELS) as godot_workdir,
          TemporaryDirectory(prefix=".actors-", dir=MODELS) as web_workdir):
        scratch_dirs = {"godot": Path(godot_workdir), "web": Path(web_workdir)}
        outputs = []
        for spec, source, actor_path in actors:
            reset_scene()
            rig, body, native_fingers, landmarks = load_actor(actor_path, spec.height)
            rig.name = spec.rig_name
            hand_frames = {}
            for side, suffix in HAND_SIDES:
                hand = side + "Hand"
                if native_fingers:
                    hand_frames[side] = measured_target_hand_frame(
                        landmarks[hand], landmarks[hand + "Middle1"], landmarks[hand + "Index1"],
                        landmarks[hand + "Pinky1"], suffix, landmarks[hand + "Thumb1"],
                    )
                else:
                    bone = rig.data.bones[hand]
                    hand_frames[side] = target_hand_frame(tuple(bone.tail_local - bone.head_local), suffix)
            alignments = limb_alignments(rig, source_rest, hand_frames)
            add_hand_rig(rig, body, hand_frames, boss=spec.boss,
                         has_native_fingers=native_fingers, hand_landmarks=landmarks)
            prune_stray_arm_weights(rig, body)
            clips = player_clips if spec.actor == "Player" else select_clips(catalog, spec.actor, libraries)
            bake_clips(rig, body, clips, alignments, hand_frames, spec.height / source_height)
            prop = None
            if spec.boss:
                material = material_factory()
                for name, joint in BOSS_PROPS.items():
                    prop = build_prop(name, fallback, material)
                    mount = (Matrix(shears_mount_axes()).transposed().to_4x4()
                             if name == "inspector_shears" else Matrix.Identity(4))
                    skin_prop(prop, rig, joint, mount)
            for profile, scratch in scratch_dirs.items():
                clean_materials(body, scratch, character=True, profile=profile)
                if prop is not None:
                    clean_materials(prop, scratch, profile=profile)
                path = scratch / spec.filename
                document = export_glb(path, animated=True, profile=profile)
                validate_actor(document, clips, spec.height, boss=spec.boss, profile=profile,
                               require_pbr=source == "tripo")
                outputs.append((profile, path))

        if build_weapons:
            reset_scene()
            material = material_factory()
            tripo_weapons = []
            fallback_weapon = None
            for name in WEAPONS:
                source = TRIPO_WEAPONS / f"{name}.glb"
                if name in TRIPO_WEAPON_CALIBRATIONS and source.is_file():
                    tripo_weapons.append(build_tripo_weapon(name, source))
                else:
                    fallback_weapon = build_prop(name, fallback, material,
                                                 calibrated_axes=occult_axes if name == "weapon_occult" else None)
            for profile, scratch in scratch_dirs.items():
                for prop in tripo_weapons:
                    clean_materials(prop, scratch, weapon=True, profile=profile)
                if fallback_weapon is not None:
                    # All procedural weapons share this material.
                    clean_materials(fallback_weapon, scratch, weapon=True, profile=profile)
                path = scratch / "weapons_pack.glb"
                document = export_glb(path, animated=False, profile=profile)
                validate_extensions(document)
                roots = [document["nodes"][i] for i in document["scenes"][document.get("scene", 0)]["nodes"]]
                if len(roots) != len(WEAPONS) or {node["name"] for node in roots if "mesh" in node} != set(WEAPONS):
                    raise ValueError("Weapons pack does not contain the four named roots")
                outputs.append((profile, path))

        for profile, path in outputs:
            size = path.stat().st_size
            path.replace(RUNTIME_PROFILES[profile] / path.name)
            print(f"ACTORS_GLB_OK {profile} {path.name} bytes={size}")


if __name__ == "__main__":
    main()
