"""Regression checks against the actual TokenHub bind pose and UAL animation."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import struct
from threading import Barrier, Lock
import unittest
from unittest.mock import Mock, patch

from build_rigged_actors import CYBER_PARTS, SHEARS_BLADE_HALF_SPACING, SHEARS_BLADE_PROFILE, box_corners
from retarget_math import (AnimationLibrary, BLENDER_TO_GLTF, BONE_MAP, BOSS_FINGER_CURL_ANGLES,
                           FINGER_CURL_ANGLES, FPS, HAND_SIDES, LIMBS, add, axis_rotation, boss_left_hand_rotation,
                           conjugate, cross, dot, finger_curl_axis, finger_weights, float_accessor,
                           forearm_alignment, grip_amount, hand_alignment, hand_socket_head, lantern_plumb_axes,
                           occult_idle_socket_axes, occult_mesh_axes, qmul, read_glb, reflect_x,
                           retarget_rotation, rotate, scale, select_clips, shears_mount_axes,
                           shortest_arc, socket_axes, source_hand_frame, sub, target_hand_frame,
                           thumb_side, unit, weapon_mesh_axes, weapon_mesh_offset)
import stage_ual_animations


ROOT = Path(__file__).resolve().parents[2]
ANIMATIONS = ROOT / "assets_inbox" / "animations"
TOKENHUB = ROOT / "assets_inbox" / "tokenhub"
WORLD_AXES = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def transform_axis(axes, vector):
    return tuple(dot(row, vector) for row in zip(*axes))


def point_segment_distance(point, start, end):
    segment = sub(end, start)
    offset = sub(point, start)
    t = min(1.0, max(0.0, dot(offset, segment) / dot(segment, segment)))
    orthogonal = sub(offset, scale(segment, t))
    return math.sqrt(dot(orthogonal, orthogonal))


def shears_blade_sections():
    mount = shears_mount_axes()
    for sign in (-1, 1):
        for first, second in zip(SHEARS_BLADE_PROFILE, SHEARS_BLADE_PROFILE[1:]):
            for step in range(13):
                y, spread, x, z = add(first, scale(sub(second, first), step / 12))
                center = (sign * SHEARS_BLADE_HALF_SPACING, y, sign * spread)
                yield transform_axis(mount, center), math.hypot(x, z)


class GripGeometryTest(unittest.TestCase):
    def test_cyber_geometry_clears_grip_and_extends_forward(self):
        mount = weapon_mesh_axes("weapon_cyber")
        vertices = [rotate(BLENDER_TO_GLTF, transform_axis(mount, add(center, corner)))
                    for size, center, _ in CYBER_PARTS for corner in box_corners(size, 1.0)]
        min_y, max_y = min(v[1] for v in vertices), max(v[1] for v in vertices)
        self.assertGreaterEqual(min(v[2] for v in vertices), -0.12)
        self.assertLess(min_y, -0.50)
        self.assertAlmostEqual(max_y - min_y, 0.72, places=6)

    def test_finger_weight_partition_preserves_hand_influence(self):
        for u in range(-5, 106):
            for w in range(-10, 31):
                weights = finger_weights(u / 100, w / 100)
                self.assertTrue(all(0 <= weight <= 1 for weight in weights), weights)
                self.assertAlmostEqual(sum(weights), 1.0, places=15)
        self.assertEqual(finger_weights(0.15, 0.24), (1, 0, 0, 0, 0))
        self.assertEqual(finger_weights(0.35, 0.24), (0, 0, 0, 1, 0))
        self.assertEqual(finger_weights(0.60, 0.24), (0, 0, 0, 0, 1))
        self.assertEqual(finger_weights(0.60, 0.00), (0, 1, 0, 0, 0))
        self.assertEqual(finger_weights(0.90, 0.24), (0, 0, 1, 0, 0))
        palm, inner, outer, thumb, thumb_tip = finger_weights(0.68, 0.155)
        self.assertEqual(palm, 0)
        self.assertEqual(thumb, 0)
        self.assertGreater(min(inner, outer, thumb_tip), 0)
        self.assertGreater(finger_weights(0.35, 0.11, boss=True)[3], 0)
        self.assertEqual(finger_weights(0.35, 0.11)[3], 0)

    def test_shears_mount_stays_within_eleven_degrees_of_the_fist_axis(self):
        across, back, up = shears_mount_axes()
        forward = scale(back, -1)
        self.assertEqual(across, (-1.0, 0.0, 0.0))
        self.assertAlmostEqual(forward[2], math.cos(math.radians(11)))
        self.assertAlmostEqual(forward[1], -math.sin(math.radians(11)))
        self.assertLess(up[1], -0.98)
        self.assertAlmostEqual(dot(forward, up), 0.0)

    def test_lantern_yaw_carries_through_vertical_and_recovers_gradually(self):
        self.assertEqual(lantern_plumb_axes((0, 0, 1)), WORLD_AXES)
        previous = lantern_plumb_axes((0, 0.6, 0.8))[0]
        self.assertEqual(previous, (0, 1, 0))
        self.assertEqual(lantern_plumb_axes((0.01, -0.01, 1), previous)[0], previous)
        for projection in (0.022, 0.030, 0.040, 0.05):
            axes = lantern_plumb_axes((projection, 0, 1), previous)
            self.assertGreater(dot(previous, axes[0]), math.cos(math.pi / 4))
            self.assertEqual(axes[2], (0, 0, 1))
            previous = axes[0]
        self.assertEqual(previous, (1, 0, 0))


class AnimationStagingTest(unittest.TestCase):
    def test_concurrent_downloads_publish_from_distinct_temporary_paths(self):
        data = b"verified animation pack"
        catalog = Mock(read_text=Mock(return_value=json.dumps({"source_manifest": [{
            "file": "motion.glb", "sha256": hashlib.sha256(data).hexdigest(), "source_url": "https://example.invalid/motion",
        }]})))
        out = Path("/animation-staging-test")
        destination = out / "motion.glb"
        both_written = Barrier(2, timeout=5)
        guard = Lock()
        files = {}
        writes = []

        def write_bytes(path, payload):
            with guard:
                self.assertNotIn(path, files)
                files[path] = payload
                writes.append(path)
            both_written.wait()
            return len(payload)

        def replace(path, target):
            with guard:
                files[target] = files.pop(path)

        def unlink(path, *, missing_ok):
            self.assertTrue(missing_ok)
            with guard:
                files.pop(path, None)

        with (patch.object(stage_ual_animations, "CATALOG_PATH", catalog),
              patch.object(stage_ual_animations.urllib.request, "urlopen", side_effect=lambda *a, **kw: BytesIO(data)) as download,
              patch.object(Path, "mkdir", return_value=None),
              patch.object(Path, "is_file", return_value=False),
              patch.object(Path, "write_bytes", write_bytes),
              patch.object(Path, "replace", replace),
              patch.object(Path, "unlink", unlink),
              patch("builtins.print"),
              ThreadPoolExecutor(max_workers=2) as workers):
            runs = [workers.submit(stage_ual_animations.stage_ual_animations, out) for _ in range(2)]
            self.assertEqual([run.result(timeout=6) for run in runs], [[destination], [destination]])
        self.assertEqual(download.call_count, 2)
        self.assertEqual(len(set(writes)), 2)
        for path in writes:
            self.assertEqual(path.parent, out)
            self.assertRegex(path.name, r"^\.motion\.glb\.\d+\.[0-9a-f]{32}\.part$")
        self.assertEqual(files, {destination: data})


class RetargetMathTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        catalog_path = Path(__file__).resolve().parent / "ual_clip_catalog.json"
        cls.catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        names = [node["name"] for node in cls.catalog["shared_rig"]["nodes"]
                 if node["joint_index"] is not None]
        for file in cls.catalog["libraries"]:
            if not (ANIMATIONS / file).is_file():
                raise unittest.SkipTest(f"Stage CC0 animations first via tools/blender_pipeline/stage_ual_animations.py ({file})")
        for actor in ("player", "inspector"):
            if not (TOKENHUB / actor / "rigged" / f"{actor}_rigged.glb").is_file():
                raise unittest.SkipTest(f"Stage TokenHub rigged actor first via tools/tokenhub_pipeline/run_tokenhub_actors.mjs ({actor})")
        cls.libraries = {file: AnimationLibrary(ANIMATIONS / file, names)
                         for file in cls.catalog["libraries"]}
        cls.library = cls.libraries["UAL1_Standard.glb"]
        cls.player_clips = select_clips(cls.catalog, "Player", cls.libraries)
        cls.boss_clips = select_clips(cls.catalog, "Boss Inspector", cls.libraries)
        cls.clip = cls.player_clips["idle"]
        cls.idle = cls.clip.pose(cls.clip.start)

        cls.bind = {}
        cls.bind_geometry = {}
        cls.bind_parents = {}
        cls.bind_scale = {}
        cls.bind_heads = {}
        for actor in ("player", "inspector"):
            document, data = read_glb(TOKENHUB / actor / "rigged" / f"{actor}_rigged.glb", binary=True)
            skin = document["skins"][0]
            # The inverse binds are in armature coordinates here. The cloud
            # Armature's -90° X and Blender's glTF import +90° X cancel.
            inverse_binds = float_accessor(document, data, skin["inverseBindMatrices"])
            cls.bind[actor] = {document["nodes"][index]["name"]: matrix
                               for index, matrix in zip(skin["joints"], inverse_binds)}
            attributes = document["meshes"][0]["primitives"][0]["attributes"]
            positions = float_accessor(document, data, attributes["POSITION"])
            weights = float_accessor(document, data, attributes["WEIGHTS_0"])
            joint_accessor = document["accessors"][attributes["JOINTS_0"]]
            joint_view = document["bufferViews"][joint_accessor["bufferView"]]
            unpack = struct.Struct({5121: "<4B", 5123: "<4H"}[joint_accessor["componentType"]])
            start = joint_view.get("byteOffset", 0) + joint_accessor.get("byteOffset", 0)
            stride = joint_view.get("byteStride", unpack.size)
            joints = [unpack.unpack_from(data, start + stride * i) for i in range(len(positions))]
            cls.bind_geometry[actor] = positions, joints, weights
            height = max(p[2] for p in positions) - min(p[2] for p in positions)
            cls.bind_scale[actor] = (1.76 if actor == "player" else 2.75) / height
            cls.bind_parents[actor] = {document["nodes"][child]["name"]: node["name"]
                                       for node in document["nodes"] if node.get("name") in BONE_MAP
                                       for child in node.get("children", ())
                                       if document["nodes"][child].get("name") in BONE_MAP}
            cls.bind_heads[actor] = {name: tuple(-dot(m[i:i + 3], m[12:15]) for i in (0, 4, 8))
                                     for name, m in cls.bind[actor].items()}

    def bind_direction(self, name, actor="player"):
        # Inversion transposes the rigid rotation. Row 1 of the inverse
        # matrix is the forward bind transform's column for bone-local +Y.
        matrix = self.bind[actor][name]
        return unit((matrix[1], matrix[5], matrix[9]))

    def retargeted_direction(self, target, sample):
        source = BONE_MAP[target]
        rest = self.library.rest[source][1]
        animated = sample[source][1]
        bind_direction = self.bind_direction(target)
        source_direction = rotate(rest, (0, 1, 0))
        align = shortest_arc(bind_direction, source_direction)
        # Use the real bind direction to construct an orientation whose +Y
        # follows the target. Roll does not affect this direction assertion.
        bind_rotation = shortest_arc((0, 1, 0), bind_direction)
        return rotate(retarget_rotation(animated, rest, align, bind_rotation), (0, 1, 0))

    def retargeted_heads(self, actor, library, pose):
        """Replay rigid FK with the target bind lengths. A shared root lift cancels in clearance checks."""
        rest = library.rest
        identity = (0, 0, 0, 1)
        alignments = {}
        for name in LIMBS:
            target = self.bind_direction(name, actor)
            source = unit(rotate(rest[BONE_MAP[name]][1], (0, 1, 0)))
            alignments[name] = shortest_arc(target, source)
        for side, suffix in HAND_SIDES:
            hand, arm = side + "Hand", side + "ForeArm"
            frame = target_hand_frame(self.bind_direction(hand, actor), suffix)
            alignments[hand], roll = hand_alignment(frame, source_hand_frame(rest, suffix))
            source_arm = unit(rotate(rest[BONE_MAP[arm]][1], (0, 1, 0)))
            alignments[arm] = forearm_alignment(self.bind_direction(arm, actor), source_arm, roll)
        rotations = {name: retarget_rotation(pose[source][1], rest[source][1],
                                             alignments.get(name, identity), identity)
                     for name, source in BONE_MAP.items()}
        rotations["root"] = identity
        bind = self.bind_heads[actor]
        heads = {"root": (0, 0, 0)}

        def visit(name):
            if name not in heads:
                parent = self.bind_parents[actor][name]
                offset = scale(sub(bind[name], bind[parent]), self.bind_scale[actor])
                heads[name] = add(visit(parent), rotate(rotations[parent], offset))
            return heads[name]

        return {name: visit(name) for name in bind}

    def test_neutral_idle_upper_arms_lower_outside_the_torso(self):
        clip = self.library.clip(9, "Idle_Loop")
        neutral = clip.pose(clip.start)
        self.assertLess(self.bind_direction("LeftArm")[2], -0.80)
        self.assertGreater(rotate(self.library.rest["upperarm_l"][1], (0, 1, 0))[0], 0.99)
        for side, sign in (("Left", 1), ("Right", -1)):
            with self.subTest(side=side):
                x, _, z = self.retargeted_direction(side + "Arm", neutral)
                self.assertLess(z, -0.75)
                self.assertGreater(sign * x, 0.12)

    def test_neutral_idle_thighs_point_down(self):
        clip = self.library.clip(9, "Idle_Loop")
        neutral = clip.pose(clip.start)
        for side in ("Left", "Right"):
            with self.subTest(side=side):
                self.assertLess(self.retargeted_direction(side + "UpLeg", neutral)[2], -0.90)

    def test_hand_roll_maps_both_bind_palms_and_thumbs_to_ual(self):
        within_five = math.cos(math.radians(5))
        for actor in self.bind:
            for side, suffix in HAND_SIDES:
                with self.subTest(actor=actor, side=side):
                    target = target_hand_frame(self.bind_direction(side + "Hand", actor), suffix)
                    source = source_hand_frame(self.library.rest, suffix)
                    self.assertLess(target[2][1], -0.95)
                    self.assertGreater(target[1][2], 0.60)
                    self.assertLess(source[1][1], -within_five)
                    self.assertLess(source[2][2], -within_five)
                    alignment, roll = hand_alignment(target, source)
                    self.assertGreater(abs(math.degrees(roll)), 75)
                    for bind_axis, ual_axis in zip(target, source):
                        self.assertGreater(dot(rotate(alignment, bind_axis), ual_axis), within_five)

                    name = side + "ForeArm"
                    bind_arm = self.bind_direction(name, actor)
                    ual_arm = unit(rotate(self.library.rest[BONE_MAP[name]][1], (0, 1, 0)))
                    arm_alignment = forearm_alignment(bind_arm, ual_arm, roll)
                    self.assertGreater(dot(rotate(arm_alignment, bind_arm), ual_arm), within_five)
                    twist = qmul(arm_alignment, conjugate(shortest_arc(bind_arm, ual_arm)))
                    applied = 2 * math.atan2(dot(twist[:3], ual_arm), twist[3])
                    self.assertAlmostEqual(applied, 0.45 * roll, places=6)

    def test_bind_socket_has_thumb_roll_and_positive_palmar_offset(self):
        for actor in self.bind:
            for side, suffix in HAND_SIDES:
                with self.subTest(actor=actor, side=side):
                    frame = target_hand_frame(self.bind_direction(side + "Hand", actor), suffix)
                    forward, thumb, palm = frame
                    x, y, z = socket_axes(forward, thumb)
                    self.assertGreater(dot(z, thumb), 0.999)
                    self.assertAlmostEqual(dot(z, palm), 0.0, places=6)
                    self.assertAlmostEqual(dot(y, forward), -1.0, places=6)
                    self.assertAlmostEqual(abs(dot(x, palm)), 1.0, places=6)
                    wrist = self.bind_heads[actor][side + "Hand"]
                    positions, joints, weights = self.bind_geometry[actor]
                    hand_index = tuple(self.bind[actor]).index(side + "Hand")
                    samples = []
                    for position, indices, influences in zip(positions, joints, weights):
                        weights_by_joint = {i: w for i, w in zip(indices, influences) if w > 0}
                        if hand_index in weights_by_joint:
                            relative = sub(position, wrist)
                            samples.append((dot(relative, forward), dot(relative, thumb),
                                            weights_by_joint[hand_index], len(weights_by_joint) - 1))
                    length = max(u for u, _, weight, _ in samples if weight > 0.25)
                    expected = 0.21 if actor == "player" else 0.43
                    self.assertAlmostEqual(length * self.bind_scale[actor], expected, delta=0.015)
                    boss = actor == "inspector"
                    offset = sub(hand_socket_head(wrist, frame, length, boss=boss), wrist)
                    self.assertAlmostEqual(dot(offset, palm), (0.095 if boss else 0.135) * length, places=6)
                    self.assertAlmostEqual(dot(offset, forward), 0.45 * length, places=6)
                    # The runtime reads the first four skin influences per vertex.
                    max_influences = max(other + sum(fraction > 0 for fraction in finger_weights(u / length, w / length, boss=boss))
                                         for u, w, _, other in samples)
                    self.assertLessEqual(max_influences, 4)

    def test_grip_closes_on_handles_and_follows_open_cast_pose(self):
        for actor, clips in (("player", self.player_clips), ("inspector", self.boss_clips)):
            for clip in clips.values():
                for _, pose in clip.frames():
                    for _, suffix in HAND_SIDES:
                        boss = actor == "inspector"
                        amount = grip_amount(pose, suffix, holding_handle=suffix == "r", boss=boss)
                        low = 1.0 if boss else 0.88 if suffix == "r" else 0.0
                        self.assertTrue(low <= amount <= 1.0)
        self.assertEqual(grip_amount(self.idle, "r", holding_handle=False), 1.0)
        cast = self.player_clips["occult_cast"]
        for _, pose in cast.frames():
            self.assertLess(grip_amount(pose, "r", holding_handle=False), 0.5)
            self.assertEqual(grip_amount(pose, "l", holding_handle=False), 0.0)

    def test_closed_fist_curls_toward_palm_and_thumb_tucks_inward(self):
        for actor in self.bind:
            angles = BOSS_FINGER_CURL_ANGLES if actor == "inspector" else FINGER_CURL_ANGLES
            for side, suffix in HAND_SIDES:
                with self.subTest(actor=actor, side=side):
                    frame = target_hand_frame(self.bind_direction(side + "Hand", actor), suffix)
                    forward, thumb, palm = frame
                    finger_axis = finger_curl_axis(forward, frame, "Fingers1")
                    knuckle = rotate(axis_rotation(finger_axis, math.radians(angles["Fingers1"])), forward)
                    finger_angle = math.radians(angles["Fingers1"] + angles["Fingers2"])
                    fingertip = rotate(axis_rotation(finger_axis, finger_angle), forward)
                    self.assertGreater(dot(knuckle, palm), 0.90)
                    self.assertLess(dot(fingertip, forward), -0.75)
                    for segment, f, t in (("Thumb1", 0.24, 0.16), ("Thumb2", 0.22, 0.06)):
                        direction = unit(add(scale(forward, f), scale(thumb, t)))
                        axis = finger_curl_axis(direction, frame, segment)
                        curled = rotate(axis_rotation(axis, math.radians(angles[segment])), direction)
                        self.assertGreater(dot(curled, palm), 0.4)
                        self.assertLess(dot(curled, thumb), dot(direction, thumb))

    def socket_axes_from_bind(self, actor, side, library, pose, clip_name=None):
        suffix = side[0].lower()
        source_bone = BONE_MAP[side + "Hand"]
        hand_rest = library.rest[source_bone][1]
        target_direction = self.bind_direction(side + "Hand", actor)
        target_frame = target_hand_frame(target_direction, suffix)
        align, _ = hand_alignment(target_frame, source_hand_frame(library.rest, suffix))
        axes = socket_axes(*target_frame[:2])
        delta = retarget_rotation(pose[source_bone][1], hand_rest, align, (0, 0, 0, 1))
        if actor == "inspector" and side == "Left" and clip_name is not None:
            delta = boss_left_hand_rotation(delta, target_frame[2], clip_name)
        return tuple(rotate(delta, axis) for axis in axes)

    def test_right_socket_blade_follows_thumb_side_in_idle(self):
        # Mesh export converts Blender -Y to glTF +Z. The joint's global
        # rotation, converted back to Blender, applies its +Z basis vector.
        axes = self.socket_axes_from_bind("player", "Right", self.library, self.idle)
        blade = transform_axis(axes, rotate(BLENDER_TO_GLTF, (0, -1, 0)))
        animated_hand = self.idle["hand_r"][1]
        thumb_to_index_side = thumb_side(self.idle, "r")
        hand = rotate(animated_hand, (0, 1, 0))
        expected = unit(sub(thumb_to_index_side, scale(hand, dot(thumb_to_index_side, hand))))
        self.assertGreater(dot(blade, expected), 0.999)
        self.assertTrue(math.isclose(dot(blade, hand), 0.0, abs_tol=1e-6))

    def test_cyber_muzzle_aims_forward_mid_shot_and_optic_faces_up(self):
        clip = self.player_clips["ranged_fire"]
        self.assertEqual(clip.source_name, "Pistol_Shoot")
        sample = clip.pose((clip.start + clip.end) * 0.5)
        socket = self.socket_axes_from_bind("player", "Right", clip.library, sample)
        mount = weapon_mesh_axes("weapon_cyber")
        muzzle_in_mesh = transform_axis(mount, (0, -1, 0))
        self.assertEqual(muzzle_in_mesh, (0, 0, -1))
        muzzle = transform_axis(socket, rotate(BLENDER_TO_GLTF, muzzle_in_mesh))
        optic_in_mesh = transform_axis(mount, (0, 0, 1))
        optic = transform_axis(socket, rotate(BLENDER_TO_GLTF, optic_in_mesh))
        self.assertLess(muzzle[1], -0.75)
        self.assertLess(abs(muzzle[2]), 0.4)
        self.assertGreater(optic[2], 0.85)

    def test_occult_pages_face_forward_and_up_from_left_socket(self):
        cast = self.player_clips["occult_cast"]
        self.assertEqual(cast.source_name, "Spell_Simple_Shoot")
        mount = weapon_mesh_axes("weapon_occult", occult_mesh_axes(cast))
        pages_in_socket = rotate(BLENDER_TO_GLTF, transform_axis(mount, (0, 0, 1)))
        offset_in_socket = rotate(BLENDER_TO_GLTF, weapon_mesh_offset("weapon_occult"))
        for clip in (cast, self.clip):
            correction = WORLD_AXES if clip is cast else occult_idle_socket_axes(self.clip, cast)
            for frame, sample in clip.frames():
                with self.subTest(clip=clip.source_name, frame=frame):
                    wrist_socket = self.socket_axes_from_bind("player", "Left", clip.library, sample)
                    mount_socket = tuple(transform_axis(wrist_socket, axis) for axis in correction)
                    offset = transform_axis(mount_socket, offset_in_socket)
                    if clip is cast:
                        self.assertAlmostEqual(dot(offset, wrist_socket[0]), -0.20)
                    self.assertLess(offset[1], -0.09)
                    page_normal = transform_axis(mount_socket, pages_in_socket)
                    self.assertLess(page_normal[1], -0.35)
                    self.assertGreater(page_normal[2], 0.65)

    def test_boss_mirror_swaps_sides_and_conjugates_proper_world_deltas(self):
        mirrored_actions = {"dash": "Sword_Dash", "parry": "Sword_Block", "slash_combo": "Sword_Heavy_Combo"}
        self.assertFalse(any(clip.mirror_x for clip in self.player_clips.values()))
        self.assertEqual({action for action, clip in self.boss_clips.items() if clip.mirror_x}, mirrored_actions.keys())
        joint_pairs = (("hand_l", "hand_r"), ("lowerarm_r", "lowerarm_l"),
                       ("middle_03_l", "middle_03_r"), ("thigh_l", "thigh_r"), ("pelvis", "pelvis"))
        for action, name in mirrored_actions.items():
            clip = self.boss_clips[action]
            self.assertEqual(clip.source_name, name)
            original = type(clip)(clip.library, name, clip.channels)
            rest = clip.library.rest
            for time in (clip.start, (clip.start + clip.end) * 0.5, clip.end):
                mirrored, raw = clip.pose(time), original.pose(time)
                for joint, opposite in joint_pairs:
                    with self.subTest(action=action, time=time, joint=joint):
                        self.assertEqual(mirrored[joint][0], reflect_x(raw[opposite][0]))
                        delta = qmul(raw[opposite][1], conjugate(rest[opposite][1]))
                        reflected = qmul(mirrored[joint][1], conjugate(rest[joint][1]))
                        axes = tuple(rotate(reflected, axis) for axis in WORLD_AXES)
                        for axis, mapped in zip(WORLD_AXES, axes):
                            expected = reflect_x(rotate(delta, reflect_x(axis)))
                            for value, component in zip(mapped, expected):
                                self.assertAlmostEqual(value, component, places=6)
                        self.assertAlmostEqual(dot(cross(axes[0], axes[1]), axes[2]), 1.0, places=6)

    def test_lantern_world_lock_accounts_for_nonidentity_socket_and_pivot_bind(self):
        direction = self.bind_direction("RightHand", "inspector")
        rest_socket = socket_axes(*target_hand_frame(direction, "r")[:2])
        pivot_y, pivot_z = (0, 0, 1), (0, 1, 0)
        pivot_rest = cross(pivot_y, pivot_z), pivot_y, pivot_z
        # The pivot tail points up and its roll points along world +Y. Its
        # parent-relative bind basis must participate in the local conversion.
        pivot_in_socket = tuple(tuple(dot(axis, col) for axis in rest_socket) for col in pivot_rest)
        for name, clip in self.boss_clips.items():
            previous_x = None
            for frame, sample in clip.frames():
                with self.subTest(action=name, frame=frame):
                    posed_socket = self.socket_axes_from_bind("inspector", "Right", clip.library, sample)
                    inherited = tuple(transform_axis(posed_socket, axis) for axis in pivot_in_socket)
                    desired = lantern_plumb_axes(posed_socket[2], previous_x)
                    previous_x = desired[0]
                    local = tuple(tuple(dot(axis, col) for axis in inherited) for col in desired)
                    for actual, expected in zip(local, desired):
                        self.assertAlmostEqual(dot(transform_axis(inherited, actual), expected), 1.0, places=6)
                    x, y, _ = posed_socket[2]
                    if math.hypot(x, y) >= 0.05:
                        self.assertAlmostEqual(dot(desired[0], unit((x, y, 0))), 1.0, places=6)

    def test_shears_angle_forward_and_down_in_idle(self):
        idle = self.boss_clips["idle"]
        self.assertEqual(idle.source_name, "Idle_Lantern_Loop")
        blade_in_socket = transform_axis(shears_mount_axes(), (0, -1, 0))
        blade_sections = tuple(shears_blade_sections())
        for frame, sample in idle.frames():
            with self.subTest(action="idle", frame=frame):
                axes = self.socket_axes_from_bind("inspector", "Left", idle.library, sample, "idle")
                _, y, z = transform_axis(axes, blade_in_socket)
                self.assertLess(y, -0.60)
                self.assertLess(z, -0.20)
                heads = self.retargeted_heads("inspector", idle.library, sample)
                origin = add(heads["LeftHand"], transform_axis(axes, (-0.095 * 0.43, -0.45 * 0.43, 0)))
                self.assert_shears_leg_clearance(heads, axes, origin, blade_sections, minimum=0.15)

    def assert_shears_leg_clearance(self, heads, socket, origin, blade_sections, *, minimum):
        for side, _ in HAND_SIDES:
            leg = [heads[side + joint] for joint in ("UpLeg", "Leg", "Foot")]
            for start, end in zip(leg, leg[1:]):
                clearance = min(point_segment_distance(add(origin, transform_axis(socket, center)), start, end)
                                - radius for center, radius in blade_sections)
                self.assertGreater(clearance, minimum, f"{side} leg centerline clearance")

    def test_mirrored_shears_swing_high_and_clear_both_legs(self):
        blade_sections = tuple(shears_blade_sections())
        for action in ("slash_combo", "dash", "parry"):
            clip = self.boss_clips[action]
            fronts, heights = [], []
            for frame, sample in clip.frames():
                heads = self.retargeted_heads("inspector", clip.library, sample)
                socket = self.socket_axes_from_bind("inspector", "Left", clip.library, sample, action)
                self.assertEqual(socket, self.socket_axes_from_bind("inspector", "Left", clip.library, sample))
                wrist = heads["LeftHand"]
                fronts.append(wrist[1] - heads["Hips"][1])
                heights.append(wrist[2] - heads["Head"][2])
                origin = add(wrist, transform_axis(socket, (-0.095 * 0.43, -0.45 * 0.43, 0)))
                with self.subTest(action=action, frame=frame):
                    forearm_clearance = min(
                        point_segment_distance(add(origin, transform_axis(socket, center)), heads["LeftForeArm"], wrist)
                        - radius for center, radius in blade_sections
                    )
                    self.assertGreater(forearm_clearance, 0.20)
                    self.assert_shears_leg_clearance(heads, socket, origin, blade_sections, minimum=0.20)
            if action == "slash_combo":
                self.assertLess(min(fronts), -0.70)
                self.assertGreater(max(heights), 0.20)

    def test_idle_includes_both_endpoints_at_24_fps(self):
        samples = dict(self.clip.frames())
        self.assertEqual(self.catalog["action_mappings"]["Player"]["idle"]["animation_index"], 40)
        self.assertEqual(self.clip.source_name, "Sword_Idle")
        self.assertEqual(FPS, 24)
        self.assertEqual(len(samples), 41)
        self.assertEqual(samples[0], self.idle)
        self.assertEqual(samples[1], self.clip.pose(self.clip.start + 1 / 24))
        self.assertEqual(samples[40], self.clip.pose(self.clip.end))

    def test_both_actor_clip_sets_have_readable_motion_and_distinct_boss_choices(self):
        player, boss = self.player_clips, self.boss_clips
        for name in ("idle", "sneak_torch", "run", "slash_combo", "occult_cast"):
            self.assertNotEqual(player[name].source_name, boss[name].source_name)
        for actor, clips in (("Player", player), ("Boss Inspector", boss)):
            self.assertEqual(list(clips), self.catalog["canonical_actions"])
            for canonical, clip in clips.items():
                with self.subTest(actor=actor, action=canonical):
                    count = 0
                    moved = False
                    for _, pose in clip.frames():
                        if count == 0:
                            first = pose
                        moved |= pose != first
                        count += 1
                    self.assertEqual(count, clip.last_frame + 1)
                    self.assertTrue(moved)


if __name__ == "__main__":
    unittest.main()
