#!/usr/bin/env python3
"""Assemble TokenHub characters, retarget UAL motions, and export the runtime GLBs."""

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

from retarget_math import (AnimationLibrary, BONE_MAP, BOSS_FINGER_CURL_ANGLES,
                           FINGER_CURL_ANGLES, FINGER_PARENTS,
                           FPS, HAND_SIDES, LIMBS, boss_left_hand_rotation, finger_curl_axis, finger_weights,
                           forearm_alignment, grip_amount, hand_alignment,
                           hand_socket_head, lantern_plumb_axes, occult_idle_socket_axes, occult_mesh_axes, read_glb,
                           retarget_rotation, rotate, select_clips, shears_mount_axes, socket_axes,
                           source_hand_frame, target_hand_frame, unit)


ROOT = Path(__file__).resolve().parents[2]
TOKENHUB = ROOT / "assets_inbox" / "tokenhub"
ANIMATIONS = ROOT / "assets_inbox" / "animations"
MODELS = ROOT / "sim" / "assets" / "models"

ACTORS = (
    ("Player", "player", 1.76, "player_male_48h.glb"),
    ("Boss Inspector", "inspector", 2.75, "boss_inspector.glb"),
)
WEAPONS = ("weapon_sword", "weapon_cyber", "weapon_occult", "weapon_tactical")
LANTERN_PIVOT = "Lantern_Pivot"
BOSS_PROPS = {"inspector_lantern": LANTERN_PIVOT, "inspector_shears": "LeftHandSocket"}
SOLE_GROUPS = {"LeftFoot", "LeftToeBase", "RightFoot", "RightToeBase"}
MAX_TRIS = 4500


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


def load_actor(path, height):
    objects = import_glb(path, guess_original_bind_pose=True, bone_heuristic="TEMPERANCE")
    rigs = [obj for obj in objects if obj.type == "ARMATURE"]
    if len(rigs) != 1:
        raise ValueError(f"{path}: expected one armature, got {len(rigs)}")
    rig = rigs[0]
    bodies = [
        obj for obj in objects
        if obj.type == "MESH" and any(mod.type == "ARMATURE" and mod.object == rig
                                      for mod in obj.modifiers)
    ]
    if len(bodies) != 1 or len(bodies[0].data.vertices) < 20_000:
        raise ValueError(f"{path}: expected one full-resolution skinned character")
    body = bodies[0]
    if set(rig.data.bones.keys()) != BONE_MAP.keys():
        raise ValueError(f"{path}: unexpected humanoid skeleton: {list(rig.data.bones.keys())}")

    # The cloud GLBs store T-pose node TRS but A-pose inverse binds. Keep the
    # imported bind geometry and clear the importer's T-pose offsets.
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.matrix_basis = Matrix.Identity(4)
    rig_world, body_world = rig.matrix_world.copy(), body.matrix_world.copy()
    bones = rig.data.bones
    forward = sum((rig_world.to_3x3() @ (bones[side + "ToeBase"].head_local
                                         - bones[side + "Foot"].head_local)
                   for side in ("Left", "Right")), Vector((0, 0, 0)))
    facing = Matrix.Rotation(np.pi, 4, "Z") if forward.y > 0.0 else Matrix.Identity(4)
    body_world = facing @ body_world
    elevations = [(body_world @ vertex.co).z for vertex in body.data.vertices]
    bottom, top = min(elevations), max(elevations)
    if top <= bottom:
        raise ValueError(f"{path}: character has no height")
    factor = height / (top - bottom)
    normalize = Matrix.Translation((0, 0, -bottom * factor)) @ Matrix.Scale(factor, 4)

    # Bake matching world transforms into both datablocks to preserve skin
    # binding while making the armature and mesh object transforms identities.
    rig.data.transform(normalize @ facing @ rig_world)
    body.data.transform(normalize @ body_world, shape_keys=True)
    rig.parent = None
    rig.matrix_parent_inverse = Matrix.Identity(4)
    rig.matrix_basis = Matrix.Identity(4)
    body.parent = rig
    body.matrix_parent_inverse = Matrix.Identity(4)
    body.matrix_basis = Matrix.Identity(4)
    for obj in objects - {rig, body}:
        bpy.data.objects.remove(obj, do_unlink=True)
    body.name = "SkinnedMesh"
    bpy.context.view_layer.update()

    left_arm = bones["LeftArm"].tail_local - bones["LeftArm"].head_local
    if left_arm.x <= 0.0 or left_arm.normalized().z > -0.5:
        raise ValueError(f"{path}: imported bind pose is not a forward-facing A-pose")
    return rig, body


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


def clean_materials(mesh, scratch, *, character=False):
    resized = {}
    for material in set(mesh.data.materials) - {None}:
        if material.node_tree is None:
            continue
        tree = material.node_tree
        for bsdf in [node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"]:
            color = bsdf.inputs["Emission Color"]
            strength = bsdf.inputs["Emission Strength"]
            rgb = tuple(color.default_value)[:3]
            accent = (strength.is_linked or strength.default_value > 0) and (
                color.is_linked or max(rgb) - min(rgb) > 0.02)
            if character or not accent:
                for socket, default in ((color, (0, 0, 0, 1)), (strength, 0.0)):
                    for link in list(socket.links):
                        tree.links.remove(link)
                    socket.default_value = default
            if character:
                bsdf.inputs["Roughness"].default_value = 0.68
                bsdf.inputs["Metallic"].default_value = 0.12
            for link in list(bsdf.inputs["Normal"].links):
                node = link.from_node
                if (node.type == "NORMAL_MAP" and not node.inputs["Strength"].is_linked
                        and node.inputs["Strength"].default_value == 0.0):
                    tree.links.remove(link)

            for socket in bsdf.inputs:
                for node in texture_nodes(socket, set()):
                    image = node.image
                    width, height = image.size
                    if min(width, height) == 0:
                        raise ValueError(f"Image {image.name!r} has no decoded pixels")
                    if character and socket.name == "Base Color":
                        size = (1024, 1024)
                    else:
                        limit = 1024 if character else 512
                        ratio = min(1.0, limit / max(width, height))
                        size = (max(1, round(width * ratio)), max(1, round(height * ratio)))
                    if size == (width, height):
                        continue
                    key = image, size
                    if key not in resized:
                        # Scaling alone can leave the old packed PNG bytes intact.
                        # Save resized pixels and pack a fresh image from that file.
                        with TemporaryDirectory(dir=scratch) as images:
                            path = Path(images) / "texture.png"
                            copy = image.copy()
                            try:
                                copy.scale(*size)
                                copy.filepath_raw = str(path)
                                copy.file_format = "PNG"
                                copy.save()
                                packed = bpy.data.images.load(str(path), check_existing=False)
                                packed.name = f"{image.name}_{size[0]}x{size[1]}"
                                packed.colorspace_settings.name = image.colorspace_settings.name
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


def add_hand_rig(rig, body, hand_frames, *, boss):
    hand_samples = {side: [] for side, _ in HAND_SIDES}
    hand_groups = {body.vertex_groups[side + "Hand"].index: side for side, _ in HAND_SIDES}
    for vertex in body.data.vertices:
        for group in vertex.groups:
            if group.group in hand_groups and group.weight > 0.0:
                hand_samples[hand_groups[group.group]].append((vertex.index, vertex.co.copy(), group.weight))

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

    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bones = rig.data.edit_bones
        for side, _ in HAND_SIDES:
            name = side + "Hand"
            parent = bones[name]
            length, _ = hands[side]
            forward, thumb, _ = hand_frames[side]
            f, t = Vector(forward) * length, Vector(thumb) * length
            wrist = parent.head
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


def build_prop(name, builder, material, *, calibrated_axes=None):
    # Procedural geometry keeps the handle and its clearances reproducible.
    prop = builder(name, material, calibrated_axes=calibrated_axes)
    prop.data.calc_loop_triangles()
    triangle_count = len(prop.data.loop_triangles)
    if triangle_count > MAX_TRIS:
        modifier = prop.modifiers.new("Prop triangle budget", "DECIMATE")
        modifier.ratio = (MAX_TRIS - 1) / triangle_count
        modifier.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = prop
        with bpy.context.temp_override(object=prop, active_object=prop):
            if "FINISHED" not in bpy.ops.object.modifier_apply(modifier=modifier.name):
                raise RuntimeError(f"{name}: failed to decimate prop")
        prop.data.calc_loop_triangles()
    if not 0 < len(prop.data.loop_triangles) <= MAX_TRIS:
        raise ValueError(f"{name}: expected 1–{MAX_TRIS} triangles, got {len(prop.data.loop_triangles)}")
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


def export_glb(path, *, animated):
    options = {}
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
    result = bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", export_yup=True, export_apply=False,
        export_materials="EXPORT", export_skins=animated, export_animations=animated, **options,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"GLB export failed: {path}")
    return read_glb(path)


def validate_actor(document, clips, height, *, boss):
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
    for name, parent in prop_parents.items():
        if indices[name] not in nodes[indices[parent]]["children"]:
            raise ValueError(f"{name} was exported under the wrong parent")
    if boss and max(map(abs, nodes[indices[LANTERN_PIVOT]].get("translation", (0, 0, 0)))) > 1e-5:
        raise ValueError("Lantern pivot is offset from the right-hand grip")
    expected_meshes = {"SkinnedMesh"} | (BOSS_PROPS.keys() if boss else set())
    if {node.get("name") for node in nodes if "mesh" in node} != expected_meshes:
        raise ValueError("Actor GLB contains an unexpected set of meshes")
    if any(nodes[indices[name]].get("skin") != 0 for name in expected_meshes):
        raise ValueError("An exported actor mesh is missing its skin")
    body = document["meshes"][nodes[indices["SkinnedMesh"]]["mesh"]]
    bounds = [document["accessors"][p["attributes"]["POSITION"]] for p in body["primitives"]]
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
    actor_paths = {slug: TOKENHUB / slug / "rigged" / f"{slug}_rigged.glb"
                   for _, slug, _, _ in ACTORS}
    for path in actor_paths.values():
        if not path.is_file():
            raise FileNotFoundError(
                f"Required TokenHub rigged character missing: {path} "
                "(generate via `node tools/tokenhub_pipeline/run_tokenhub_actors.mjs` — see assets_inbox/README.md)"
            )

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

    MODELS.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".tokenhub-", dir=MODELS) as workdir:
        scratch = Path(workdir)
        outputs = []
        for actor, slug, height, filename in ACTORS:
            boss = slug == "inspector"
            reset_scene()
            rig, body = load_actor(actor_paths[slug], height)
            rig.name = actor.replace(" ", "")
            clean_materials(body, scratch, character=True)
            hand_frames = {}
            for side, suffix in HAND_SIDES:
                bone = rig.data.bones[side + "Hand"]
                hand_frames[side] = target_hand_frame(tuple(bone.tail_local - bone.head_local), suffix)
            alignments = limb_alignments(rig, source_rest, hand_frames)
            add_hand_rig(rig, body, hand_frames, boss=boss)
            clips = select_clips(catalog, actor, libraries)
            bake_clips(rig, body, clips, alignments, hand_frames, height / source_height)
            if boss:
                material = material_factory()
                for name, joint in BOSS_PROPS.items():
                    prop = build_prop(name, fallback, material)
                    mount = (Matrix(shears_mount_axes()).transposed().to_4x4()
                             if name == "inspector_shears" else Matrix.Identity(4))
                    skin_prop(prop, rig, joint, mount)
            else:
                # The runtime equips this mesh on LeftHandSocket.
                occult_axes = occult_mesh_axes(clips["occult_cast"])
            path = scratch / filename
            validate_actor(export_glb(path, animated=True), clips, height, boss=boss)
            outputs.append(path)

        reset_scene()
        material = material_factory()
        for name in WEAPONS:
            build_prop(name, fallback, material,
                       calibrated_axes=occult_axes if name == "weapon_occult" else None)
        path = scratch / "weapons_pack.glb"
        document = export_glb(path, animated=False)
        root_nodes = document["scenes"][document.get("scene", 0)]["nodes"]
        if {document["nodes"][i]["name"] for i in root_nodes} != set(WEAPONS):
            raise ValueError("Weapons pack does not contain the four named roots")
        outputs.append(path)

        for path in outputs:
            size = path.stat().st_size
            path.replace(MODELS / path.name)
            print(f"ACTORS_GLB_OK {path.name} bytes={size}")


if __name__ == "__main__":
    main()
