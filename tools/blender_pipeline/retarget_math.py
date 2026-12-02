"""Read the UAL GLBs and evaluate their joint TRS in Blender world axes.

The small math layer is shared by the Blender baker and its stdlib-only tests.
Quaternions here use glTF's (x, y, z, w) order.
"""

import argparse
from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
import json
import math
from pathlib import Path
import struct


FPS = 24
GLTF_TO_BLENDER = (math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5))
BLENDER_TO_GLTF = (-GLTF_TO_BLENDER[0], 0.0, 0.0, GLTF_TO_BLENDER[3])
CYBER_MUZZLE = (0.0, 0.0, -1.0)
CYBER_OPTIC = (0.0, -1.0, 0.0)
HAND_SIDES = (("Right", "r"), ("Left", "l"))
FINGER_CURL_ANGLES = {"Fingers1": 68, "Fingers2": 72, "Thumb1": 38, "Thumb2": 42}
BOSS_FINGER_CURL_ANGLES = {"Fingers1": 92, "Fingers2": 95, "Thumb1": 54, "Thumb2": 50}
FINGER_PARENTS = {
    side + bone: side + parent
    for side, _ in HAND_SIDES
    for bone, parent in (("Fingers1", "Hand"), ("Fingers2", "Fingers1"),
                         ("Thumb1", "Hand"), ("Thumb2", "Thumb1"))
}
MIXAMO_FINGER_COLLAPSE = {
    f"{side}Hand{digit}{joint}": f"{side}{'Thumb' if digit == 'Thumb' else 'Fingers'}{min(joint, 2)}"
    for side, _ in HAND_SIDES
    for digit in ("Thumb", "Index", "Middle", "Ring", "Pinky")
    for joint in range(1, 5)
}
EXTRA_BONE_PARENTS = {
    "HeadTop_End": "Head",
    "LeftEye": "Head",
    "RightEye": "Head",
    "Jaw": "Head",
    "LeftToe_End": "LeftToeBase",
    "RightToe_End": "RightToeBase",
}


def canonicalize_bone_name(raw_name):
    prefixes = ("mixamorig:", "mixamorig1:", "mixamorig_", "Armature_")
    while (prefix := next((p for p in prefixes if raw_name.startswith(p)), None)):
        raw_name = raw_name.removeprefix(prefix)
    return raw_name


def snap_facing_yaw_radians(forward_xy):
    x, y = forward_xy
    if not all(map(math.isfinite, (x, y))) or math.hypot(x, y) < 1e-8:
        raise ValueError("Foot landmarks have no horizontal forward direction")
    quarter_turn = math.pi / 2
    turns = round((-quarter_turn - math.atan2(y, x)) / quarter_turn)
    return (0.0, quarter_turn, math.pi, -quarter_turn)[turns % 4]


def should_strip_emission(rgb, strength, *, textured):
    return strength <= 0.0 or (not textured and max(rgb) - min(rgb) <= 0.02)


def should_strip_normal(*, linked, strength):
    return not linked or strength <= 0.0


def material_pbr_factor(*, linked, fallback):
    return 1.0 if linked else fallback


@dataclass(frozen=True)
class ActorSpec:
    actor: str
    slug: str
    rig_name: str
    height: float
    filename: str
    source: str
    boss: bool = False


ACTOR_SPECS = (
    ActorSpec("Player", "player", "Player", 1.76, "player_male_48h.glb", "tripo"),
    ActorSpec("Lu Jin", "lujin", "LuJin", 1.80, "lujin.glb", "tripo"),
    ActorSpec("Boss Inspector", "inspector", "BossInspector", 2.75, "boss_inspector.glb", "tokenhub", boss=True),
)


def resolve_build_plan(argv, source_roots, *, specs=ACTOR_SPECS, exists=Path.is_file, description=None):
    slugs = [spec.slug for spec in specs]
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--actor", action="append", choices=slugs, help="Build only selected actors (repeatable)")
    parser.add_argument("--source-override", action="append", default=[], metavar="SLUG=SOURCE")
    parser.add_argument("--weapons", action="store_true", help="Also rebuild weapons_pack.glb when filtering with --actor")
    options = parser.parse_args(argv)
    overrides = {}
    for value in options.source_override:
        slug, _, source = value.partition("=")
        if slug not in slugs or source not in source_roots:
            parser.error(f"invalid --source-override {value!r}; use SLUG=tokenhub or SLUG=tripo")
        overrides[slug] = source
    selected = [spec for spec in specs if not options.actor or spec.slug in options.actor]
    actors = []
    for spec in selected:
        source = overrides.get(spec.slug, spec.source)
        path = Path(source_roots[source]) / spec.slug / "rigged" / f"{spec.slug}_rigged.glb"
        if not exists(path):
            raise FileNotFoundError(f"{spec.actor}: required {source} rigged character missing: {path}")
        actors.append((spec, source, path))
    build_weapons = (not options.actor) or options.weapons
    return actors, build_weapons


def resolve_actor_inputs(argv, source_roots, *, specs=ACTOR_SPECS, exists=Path.is_file, description=None):
    return resolve_build_plan(argv, source_roots, specs=specs, exists=exists, description=description)[0]

BONE_MAP = {
    "root": "root",
    "Hips": "pelvis",
    "Spine": "spine_01",
    "Spine1": "spine_02",
    "Spine2": "spine_03",
    "Neck": "neck_01",
    "Head": "Head",
}
LIMBS = set()
for side, suffix in (("Left", "l"), ("Right", "r")):
    for bone, source, align in (
        ("Shoulder", "clavicle", False),
        ("Arm", "upperarm", True),
        ("ForeArm", "lowerarm", True),
        ("Hand", "hand", True),
        ("UpLeg", "thigh", True),
        ("Leg", "calf", True),
        ("Foot", "foot", False),
        ("ToeBase", "ball", False),
    ):
        BONE_MAP[side + bone] = f"{source}_{suffix}"
        if align:
            LIMBS.add(side + bone)


BOSS_CLIPS = {
    "idle": ("UAL2_Standard.glb", "Idle_Lantern_Loop"),
    "sneak_torch": ("UAL2_Standard.glb", "Zombie_Walk_Fwd_Loop"),
    "run": ("UAL1_Standard.glb", "Walk_Formal_Loop"),
    "slash_combo": ("UAL2_Standard.glb", "Sword_Heavy_Combo"),
    "occult_cast": ("UAL1_Standard.glb", "Spell_Simple_Enter"),
}
BOSS_MIRRORED_ACTIONS = {"slash_combo", "dash", "parry"}


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def unit(v):
    return scale(v, 1.0 / math.sqrt(dot(v, v)))


def scale(v, factor):
    return tuple(x * factor for x in v)


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def point_segment_distance(point, seg_a, seg_b):
    segment = sub(seg_b, seg_a)
    length_squared = dot(segment, segment)
    if length_squared == 0.0:
        return math.dist(point, seg_a)
    offset = sub(point, seg_a)
    fraction = min(1.0, max(0.0, dot(offset, segment) / length_squared))
    return math.dist(offset, scale(segment, fraction))


def filter_stray_arm_weights(point, weights, arm_segments, fallback_bone,
                             max_hand_dist=0.13, max_forearm_dist=0.13):
    """Return normalized weights. arm_segments maps each Hand or ForeArm to endpoint pairs."""
    kept = {}
    in_range = {}
    items = weights.items() if isinstance(weights, Mapping) else weights
    for name, weight in items:
        if weight <= 0.0:
            continue
        bone = MIXAMO_FINGER_COLLAPSE.get(name, name)
        region = bone
        if bone.startswith(("RightFingers", "RightThumb")):
            region = "RightHand"
        elif bone.startswith(("LeftFingers", "LeftThumb")):
            region = "LeftHand"
        if region in arm_segments:
            if region not in in_range:
                limit = max_forearm_dist if region.endswith("ForeArm") else max_hand_dist
                in_range[region] = any(point_segment_distance(point, start, end) <= limit
                                       for start, end in arm_segments[region])
            if not in_range[region]:
                continue
        kept[name] = kept.get(name, 0.0) + weight
    if not kept:
        return {fallback_bone: 1.0}
    total = sum(kept.values())
    return {name: weight / total for name, weight in kept.items()}


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return (y*w - z*v, z*u - x*w, x*v - y*u)


def qmul(a, b):
    x, y, z, w = a
    i, j, k, r = b
    return (w*i + x*r + y*k - z*j, w*j - x*k + y*r + z*i,
            w*k + x*j - y*i + z*r, w*r - x*i - y*j - z*k)


def conjugate(q):
    x, y, z, w = q
    return (-x, -y, -z, w)


def rotate(q, v):
    return qmul(qmul(q, (*v, 0.0)), conjugate(q))[:3]


def reflect_x(v):
    x, y, z = v
    return -x, y, z


def reflect_rotation_x(q):
    """Conjugate a world rotation by diag(-1, 1, 1)."""
    x, y, z, w = q
    # A quaternion's vector part is an axial vector and acquires det(S).
    return x, -y, -z, w


def axis_rotation(axis, angle):
    half = angle * 0.5
    return (*scale(axis, math.sin(half)), math.cos(half))


def shortest_arc(start, end):
    cosine = dot(start, end)
    if cosine < -1.0 + 1e-12:
        basis = (1, 0, 0) if abs(start[0]) < 0.9 else (0, 1, 0)
        return (*unit(cross(start, basis)), 0.0)
    return unit((*cross(start, end), 1.0 + cosine))


def reject(vector, axis):
    return sub(vector, scale(axis, dot(vector, axis)))


def source_hand_frame(rest, suffix):
    forward = unit(rotate(rest[f"hand_{suffix}"][1], (0, 1, 0)))
    thumb = unit(reject(thumb_side(rest, suffix), forward))
    across = cross(forward, thumb)
    palm = scale(across, -1 if suffix == "r" else 1)
    if palm[2] >= -0.80:
        raise ValueError(f"UAL hand_{suffix} rest palm must face down: {palm}")
    return forward, thumb, palm


def measured_target_hand_frame(hand_head, middle_head, index_head, pinky_head, suffix,
                               thumb_head=None):
    forward = sub(middle_head, hand_head)
    if suffix not in {"l", "r"} or dot(forward, forward) < 1e-16:
        raise ValueError("Invalid hand side or coincident wrist and middle knuckle")
    forward = unit(forward)
    thumb = reject(sub(index_head, pinky_head), forward)
    if dot(thumb, thumb) < 1e-16:
        raise ValueError("Index and pinky knuckles do not define a thumb direction")
    thumb = unit(thumb)
    if thumb_head is not None and dot(sub(thumb_head, pinky_head), thumb) <= 0:
        raise ValueError("Thumb landmark is on the pinky side of the hand")
    palm = scale(cross(forward, thumb), -1 if suffix == "r" else 1)
    return forward, thumb, palm


def target_hand_frame(direction, suffix):
    forward = unit(direction)
    palm = unit(reject((0.0, -1.0, 0.0), forward))
    thumb = cross(forward, palm) if suffix == "r" else cross(palm, forward)
    return forward, thumb, palm


def hand_alignment(target_frame, source_frame):
    """Map the bind frame to UAL using swing followed by signed axial roll."""
    target_f, target_t, _ = target_frame
    source_f, source_t, _ = source_frame
    swing = shortest_arc(target_f, source_f)
    swung_thumb = rotate(swing, target_t)
    roll = math.atan2(dot(source_f, cross(swung_thumb, source_t)), dot(swung_thumb, source_t))
    # Both frames use the same handed basis (forward × thumb, forward, thumb).
    return qmul(axis_rotation(source_f, roll), swing), roll


def forearm_alignment(target_direction, source_direction, hand_roll):
    swing = shortest_arc(target_direction, source_direction)
    return qmul(axis_rotation(source_direction, 0.45 * hand_roll), swing)


def retarget_rotation(animated, source_rest, alignment, target_rest):
    """Transfer source world rotation delta onto the aligned target rest."""
    return unit(qmul(qmul(animated, conjugate(source_rest)), qmul(alignment, target_rest)))


def socket_axes(hand_direction, thumb_side):
    """Socket +Z faces the thumb/index, and +Y faces back toward the wrist."""
    y = scale(unit(hand_direction), -1)
    z = unit(sub(thumb_side, scale(y, dot(thumb_side, y))))
    return cross(y, z), y, z


def hand_socket_head(wrist, frame, length, *, boss=False):
    forward, _, palm = frame
    palm_offset = 0.095 if boss else 0.135
    return add(wrist, add(scale(forward, 0.45 * length), scale(palm, palm_offset * length)))


def smoothstep(low, high, value):
    t = min(1.0, max(0.0, (value - low) / (high - low)))
    return t * t * (3.0 - 2.0 * t)


def finger_weights(u, w, *, boss=False):
    """Partition a unit hand weight by normalized forward and thumb coordinates."""
    thumb_low, thumb_high = (0.08, 0.14) if boss else (0.13, 0.18)
    thumb_lobe = (smoothstep(thumb_low, thumb_high, w) * smoothstep(0.18, 0.23, u)
                  * (1.0 - smoothstep(0.72, 0.77, u)))
    thumb = thumb_lobe * smoothstep(0.20, 0.30, u)
    # Finish the palm-to-finger blend before Thumb1 and Thumb2 crossfade.
    # That keeps the thumb seam at three hand influences for the glTF skin.
    fingers = (1.0 - thumb_lobe) * smoothstep(0.38, 0.455, u)
    thumb_tip = thumb * smoothstep(0.455, 0.505, u)
    finger_tip = fingers * smoothstep(0.655, 0.705, u)
    return 1.0 - (fingers + thumb), fingers - finger_tip, finger_tip, thumb - thumb_tip, thumb_tip


def grip_amount(pose, suffix, *, holding_handle, boss=False):
    if boss:
        return 1.0
    forward = rotate(pose[f"hand_{suffix}"][1], (0, 1, 0))
    fingertip = rotate(pose[f"middle_03_{suffix}"][1], (0, 1, 0))
    curl = 1.0 - smoothstep(0.2, 0.85, dot(forward, fingertip))
    return max(0.88, curl) if holding_handle else curl


def finger_curl_axis(direction, frame, segment):
    _, thumb, palm = frame
    toward = sub(palm, thumb) if segment.startswith("Thumb") else palm
    return unit(cross(direction, toward))


def thumb_side(rest, suffix):
    return sub(rest[f"index_01_{suffix}"][0], rest[f"pinky_01_{suffix}"][0])


def posed_socket_axes(rest, pose, side):
    name = f"hand_{side}"
    hand_rest = rest[name][1]
    forward, thumb, _ = source_hand_frame(rest, side)
    axes = socket_axes(forward, thumb)
    delta = qmul(pose[name][1], conjugate(hand_rest))
    return tuple(rotate(delta, axis) for axis in axes)


def prop_axes(forward, up):
    """Orient a prop authored with its nose along -Y and its top along +Z."""
    y = scale(unit(forward), -1)
    z = unit(sub(up, scale(y, dot(up, y))))
    return cross(y, z), y, z


def weapon_mesh_axes(name, calibrated_axes=None):
    if name == "weapon_cyber":
        # Y-up export maps mesh -Z to socket -Y (knuckles), and mesh -Y
        # to socket +Z (thumb side), which is where the optic belongs.
        return prop_axes(CYBER_MUZZLE, CYBER_OPTIC)
    return calibrated_axes


def weapon_mesh_offset(name):
    if name == "weapon_occult":
        # The left socket's -X axis points out through its palm.
        return rotate(GLTF_TO_BLENDER, (-0.20, 0.0, 0.0))
    return (0.0, 0.0, 0.0)


def _axes_in_socket(clip, time, side, forward, up):
    socket = posed_socket_axes(clip.library.rest, clip.pose(time), side)
    return tuple(tuple(dot(axis, direction) for axis in socket)
                 for direction in prop_axes(forward, up))


def occult_mesh_axes(clip):
    release = (clip.start + clip.end) * 0.5
    # The book sits ahead of the palm, with its open pages tipped toward
    # the casting direction. Convert joint-space axes back to mesh space.
    mounted = _axes_in_socket(clip, release, "l", (0, -0.87, -0.5), (0, -0.5, 0.87))
    return tuple(rotate(GLTF_TO_BLENDER, axis) for axis in mounted)


def occult_idle_socket_axes(idle, cast):
    """Keep the book facing forward when the idle fist turns toward the coat."""
    idle_socket = posed_socket_axes(idle.library.rest, idle.pose((idle.start + idle.end) * 0.5), "l")
    cast_socket = posed_socket_axes(cast.library.rest, cast.pose((cast.start + cast.end) * 0.5), "l")
    return tuple(tuple(dot(axis, direction) for axis in idle_socket) for direction in cast_socket)


def shears_mount_axes():
    cant = math.radians(11)
    return prop_axes((0, -math.sin(cant), math.cos(cant)), (0, -1, 0))


def boss_left_hand_rotation(rotation, bind_palm, clip_name):
    if clip_name in BOSS_MIRRORED_ACTIONS:
        return rotation
    # A negative turn about the left palm normal pitches the thumb toward the fingers.
    return unit(qmul(rotation, axis_rotation(bind_palm, math.radians(-45))))


def lantern_plumb_axes(socket_thumb, previous_x=None):
    """Keep the bail horizontal and carry the previous yaw through vertical poses."""
    x, y, _ = socket_thumb
    projection = math.hypot(x, y)
    fallback_x = previous_x if previous_x is not None else (1.0, 0.0, 0.0)
    if projection <= 0.015:
        bail_x = fallback_x
    elif projection < 0.05:
        turn = math.atan2(cross(fallback_x, socket_thumb)[2], dot(fallback_x, socket_thumb))
        yaw = math.atan2(fallback_x[1], fallback_x[0]) + turn * smoothstep(0.015, 0.05, projection)
        bail_x = (math.cos(yaw), math.sin(yaw), 0.0)
    else:
        bail_x = (x / projection, y / projection, 0.0)
    up = (0.0, 0.0, 1.0)
    return bail_x, cross(up, bail_x), up


def read_glb(path, *, binary=False):
    with path.open("rb") as glb:
        magic, version, _, length, chunk = struct.unpack("<4sIII4s", glb.read(20))
        if (magic, version, chunk) != (b"glTF", 2, b"JSON"):
            raise ValueError(f"Expected a GLB 2.0 JSON chunk in {path}")
        document = json.loads(glb.read(length))
        if not binary:
            return document
        length, chunk = struct.unpack("<I4s", glb.read(8))
        if chunk != b"BIN\0":
            raise ValueError(f"Expected a GLB binary chunk in {path}")
        data = glb.read(length)
        if len(data) != length:
            raise ValueError(f"Truncated GLB binary chunk in {path}")
        return document, data


def float_accessor(document, data, index):
    accessor = document["accessors"][index]
    view = document["bufferViews"][accessor["bufferView"]]
    if accessor["componentType"] != 5126 or "sparse" in accessor or view["buffer"] != 0:
        raise ValueError(f"Expected an embedded dense float accessor at index {index}")
    size = {"SCALAR": 1, "VEC3": 3, "VEC4": 4, "MAT4": 16}[accessor["type"]]
    unpacker = struct.Struct("<" + "f" * size)
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", unpacker.size)
    return tuple(unpacker.unpack_from(data, offset + i * stride)
                 for i in range(accessor["count"]))


def sample_channel(times, values, time, *, rotation):
    i = bisect_right(times, time)
    if i == 0:
        return values[0]
    if i == len(times):
        return values[-1]
    fraction = (time - times[i - 1]) / (times[i] - times[i - 1])
    a, b = values[i - 1], values[i]
    if not rotation:
        return add(scale(a, 1 - fraction), scale(b, fraction))

    cosine = dot(a, b)
    if cosine < 0:
        cosine, b = -cosine, scale(b, -1)
    if cosine > 0.9995:
        return unit(add(scale(a, 1 - fraction), scale(b, fraction)))
    angle = math.acos(cosine)
    return unit(add(scale(a, math.sin((1 - fraction) * angle)),
                    scale(b, math.sin(fraction * angle))))


class AnimationLibrary:
    def __init__(self, path, expected_joint_names):
        document, self.data = read_glb(path, binary=True)
        self.document = document
        self.path = path
        self.nodes = document["nodes"]
        self.joints = tuple(document["skins"][0]["joints"])
        if {self.nodes[i]["name"] for i in self.joints} != set(expected_joint_names):
            raise ValueError(f"Joint names in {path} differ from clip_catalog.json")
        self.parents = {child: parent for parent, node in enumerate(self.nodes)
                        for child in node.get("children", ())}
        self.rest = self.world_pose({})

    def world_pose(self, channels):
        @cache
        def visit(index):
            if index is None:
                return (0.0, 0.0, 0.0), GLTF_TO_BLENDER, (1.0, 1.0, 1.0)
            node = self.nodes[index]
            if "matrix" in node:
                raise ValueError(f"Expected joint TRS in {self.path}: {node.get('name')}")
            parent_t, parent_r, parent_s = visit(self.parents.get(index))
            local_t = channels.get((index, "translation"), node.get("translation", (0, 0, 0)))
            local_r = channels.get((index, "rotation"), node.get("rotation", (0, 0, 0, 1)))
            local_s = channels.get((index, "scale"), node.get("scale", (1, 1, 1)))
            # UAL contains rigid poses (float roundoff on nominally unit scale).
            # A nonuniform scaled rotation would need full affine composition.
            if max(local_s) - min(local_s) > 1e-5:
                raise ValueError(f"Unexpected nonuniform joint scale in {self.path}: {node.get('name')}")
            offset = tuple(a*b for a, b in zip(parent_s, local_t))
            return (add(parent_t, rotate(parent_r, offset)), unit(qmul(parent_r, local_r)),
                    tuple(a*b for a, b in zip(parent_s, local_s)))

        return {self.nodes[i]["name"]: visit(i)[:2] for i in self.joints}

    def clip(self, index, name, *, mirror_x=False):
        animation = self.document["animations"][index]
        if animation["name"] != name:
            raise ValueError(f"{self.path}: expected animation {name!r} at index {index}")
        decoded = {}
        channels = {}
        for channel in animation["channels"]:
            target = channel["target"]
            key = target["node"], target["path"]
            if key[1] not in {"translation", "rotation", "scale"}:
                continue
            sampler = animation["samplers"][channel["sampler"]]
            if sampler.get("interpolation", "LINEAR") != "LINEAR":
                raise ValueError(f"{name}: expected LINEAR glTF interpolation for {key}")
            for field in ("input", "output"):
                accessor = sampler[field]
                if accessor not in decoded:
                    decoded[accessor] = float_accessor(self.document, self.data, accessor)
            times = tuple(row[0] for row in decoded[sampler["input"]])
            channels[key] = times, decoded[sampler["output"]]
        return AnimationClip(self, name, channels, mirror_x=mirror_x)


class AnimationClip:
    def __init__(self, library, name, channels, *, mirror_x=False):
        self.library = library
        self.source_name = name
        self.channels = channels
        self.mirror_x = mirror_x
        self.start = min(times[0] for times, _ in channels.values())
        self.end = max(times[-1] for times, _ in channels.values())
        self.last_frame = max(1, math.ceil((self.end - self.start) * FPS - 1e-5))

    def pose(self, time):
        channels = {key: sample_channel(times, values, time, rotation=key[1] == "rotation")
                    for key, (times, values) in self.channels.items()}
        world = self.library.world_pose(channels)
        if not self.mirror_x:
            return world

        rest = self.library.rest
        mirrored = {}
        for name, (_, rest_rotation) in rest.items():
            opposite = name
            if name.endswith(("_l", "_r")):
                opposite = name[:-1] + ("r" if name.endswith("_l") else "l")
            position, rotation = world[opposite]
            delta = qmul(rotation, conjugate(rest[opposite][1]))
            mirrored[name] = reflect_x(position), unit(qmul(reflect_rotation_x(delta), rest_rotation))
        return mirrored

    def frames(self):
        # Sample at 24 Hz and keep the exact final source pose on the last
        # frame so a loop always retains its closing sample.
        for frame in range(self.last_frame + 1):
            time = self.end if frame == self.last_frame else self.start + frame / FPS
            yield frame, self.pose(time)


def select_clips(catalog, actor, libraries):
    entries = catalog["action_mappings"][actor]
    result = {}
    for canonical in catalog["canonical_actions"]:
        entry = entries[canonical]
        file = entry["file"]
        name = entry["clip_name"]
        index = entry["animation_index"]
        if actor == "Boss Inspector" and canonical in BOSS_CLIPS:
            file, name = BOSS_CLIPS[canonical]
            index = next(clip["animation_index"] for clip in catalog["libraries"][file]["clips"]
                         if clip["name"] == name)
        mirror_x = actor == "Boss Inspector" and canonical in BOSS_MIRRORED_ACTIONS
        result[canonical] = libraries[file].clip(index, name, mirror_x=mirror_x)
    return result
