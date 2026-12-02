class_name CombatMath
extends RefCounted

const COMBO_STEPS: Array[Dictionary] = [
	{
		"windup": 0.09, "active": 0.11, "recovery": 0.24, "cancel_at": 0.14,
		"damage": 22, "posture": 15, "range": 3.25, "half_angle_deg": 62.0,
		"lunge": 5.2, "knockback": 4.0, "hitstop": 0.038,
		"anim_start": 0.12, "anim_speed": 1.85,
		"arc_tilt_deg": -16.0, "arc_sweep_deg": 128.0, "arc_dir": 1.0,
		"color": Color(0.45, 0.94, 1.0),
	},
	{
		"windup": 0.08, "active": 0.11, "recovery": 0.24, "cancel_at": 0.14,
		"damage": 26, "posture": 19, "range": 3.45, "half_angle_deg": 68.0,
		"lunge": 5.8, "knockback": 4.8, "hitstop": 0.044,
		"anim_start": 0.85, "anim_speed": 1.95,
		"arc_tilt_deg": 18.0, "arc_sweep_deg": 138.0, "arc_dir": -1.0,
		"color": Color(0.32, 0.84, 1.0),
	},
	{
		"windup": 0.14, "active": 0.14, "recovery": 0.34, "cancel_at": 0.22,
		"damage": 44, "posture": 34, "range": 4.05, "half_angle_deg": 86.0,
		"lunge": 7.2, "knockback": 8.2, "hitstop": 0.065,
		"anim_start": 1.72, "anim_speed": 1.65,
		"arc_tilt_deg": -6.0, "arc_sweep_deg": 168.0, "arc_dir": 1.0,
		"color": Color(0.98, 0.84, 0.42),
	},
]


static func is_in_arc(
		origin: Vector3, forward: Vector3, target: Vector3,
		max_range: float, half_angle_deg: float, target_radius: float = 0.0
) -> bool:
	var radius: float = maxf(target_radius, 0.0)
	var range_limit: float = maxf(max_range, 0.0)
	var offset: Vector2 = Vector2(target.x - origin.x, target.z - origin.z)
	var distance: float = offset.length()
	if distance > range_limit + radius + 0.000001:
		return false
	if distance <= maxf(radius, 0.000001):
		return true
	var axis: Vector2 = Vector2(forward.x, forward.z).normalized()
	if axis.is_zero_approx():
		return false
	var half_rad: float = clampf(deg_to_rad(half_angle_deg), 0.0, PI)
	var along: float = offset.dot(axis)
	var side: float = absf(axis.cross(offset))
	var theta: float = atan2(side, along)
	if theta <= half_rad + 0.000001:
		return true
	var local: Vector2 = Vector2(along, side)
	var edge_dir: Vector2 = Vector2(cos(half_rad), sin(half_rad))
	var projected: float = clampf(local.dot(edge_dir), 0.0, range_limit)
	var closest: Vector2 = edge_dir * projected
	var margin: float = radius + 0.000001
	return local.distance_squared_to(closest) <= margin * margin


static func is_in_corridor(
		origin: Vector3, forward: Vector3, target: Vector3,
		length: float, half_width: float, target_radius: float = 0.0
) -> bool:
	var axis: Vector2 = Vector2(forward.x, forward.z).normalized()
	if axis.is_zero_approx():
		return false
	var offset: Vector2 = Vector2(target.x - origin.x, target.z - origin.z)
	var along: float = offset.dot(axis)
	var side: float = absf(axis.cross(offset))
	var outside: Vector2 = Vector2(
		maxf(-along, along - length), side - half_width
	).max(Vector2.ZERO)
	return outside.length() <= maxf(target_radius, 0.0) + 0.000001


static func classify_parry(
		parry_elapsed: float, perfect_window: float = 0.24, guard_window: float = 0.42
) -> String:
	if parry_elapsed < 0.0 or parry_elapsed > guard_window:
		return "miss"
	if parry_elapsed <= perfect_window:
		return "perfect"
	return "guard"


static func should_flash_lunge_parry(
		remaining_telegraph: float, distance_to_target: float, lunge_speed: float,
		lunge_reach: float, target_radius: float, perfect_window: float,
		physics_dt: float = 1.0 / 60.0
) -> bool:
	if physics_dt <= 0.0 or lunge_speed <= 0.0:
		return false
	var gap: float = maxf(0.0, distance_to_target - lunge_reach - target_radius)
	var windup_steps: float = ceilf(maxf(0.0, remaining_telegraph) / physics_dt)
	var travel_steps: float = ceilf(gap / (lunge_speed * physics_dt))
	return (windup_steps + 1.0 + travel_steps) * physics_dt <= perfect_window - 0.005


static func is_in_radius(origin: Vector3, target: Vector3, radius: float) -> bool:
	var offset: Vector2 = Vector2(target.x - origin.x, target.z - origin.z)
	return offset.length_squared() <= radius * radius


static func compute_damage(
		base_damage: float, is_posture_broken: bool, is_parry_counter: bool
) -> int:
	return roundi(maxf(base_damage, 0.0) * _damage_multiplier(is_posture_broken, is_parry_counter))


static func _damage_multiplier(is_posture_broken: bool, is_parry_counter: bool) -> float:
	var multiplier: float = 2.0 if is_posture_broken else 1.0
	if is_parry_counter:
		multiplier *= 1.45
	return minf(multiplier, 2.2)


static func step_knockback(vel: Vector3, decay: float, delta: float) -> Vector3:
	return vel.move_toward(Vector3.ZERO, maxf(decay, 0.0) * maxf(delta, 0.0))


static func angle_lerp_rad(from_rad: float, to_rad: float, weight: float) -> float:
	return lerp_angle(from_rad, to_rad, clampf(weight, 0.0, 1.0))


static func quantize_anim_time(time_sec: float, fps: float = 8.0) -> float:
	var clamped_time: float = maxf(time_sec, 0.0)
	if fps <= 0.0:
		return clamped_time
	return floorf(clamped_time * fps + 0.00001) / fps


static func is_yellow_line_violation(pos: Vector3, safe_half_depth: float = 6.05, body_radius: float = 0.0) -> bool:
	return absf(pos.z) + maxf(body_radius, 0.0) > safe_half_depth


static func compute_rail_suction_velocity(
		pos: Vector3, target_z: float = 6.35, max_pull: float = 3.2, resist_factor: float = 0.0
) -> Vector3:
	if pos.z >= target_z or max_pull <= 0.0:
		return Vector3.ZERO
	var resistance_scale: float = clampf(1.0 - resist_factor, 0.0, 1.0)
	var ramp: float = clampf((target_z - pos.z) / 4.0, 0.25, 1.0)
	return Vector3.BACK * max_pull * resistance_scale * ramp


static func compute_action_noise(
		base_noise: float, noise_mult: float = 1.0, silenced_buff: bool = false
) -> float:
	if silenced_buff:
		return 0.0
	return clampf(maxf(base_noise, 0.0) * maxf(noise_mult, 0.0), 0.0, 100.0)


static func is_in_silence_blindspot(
		noise_level: float, horizontal_speed: float, is_crouching: bool, yellow_violation: bool
) -> bool:
	return not yellow_violation and noise_level <= 12.0 and (is_crouching or horizontal_speed <= 0.65)


static func is_exposed_by_noise(noise: float, speed: float, crouching: bool, yellow_violation: bool) -> bool:
	return yellow_violation or (
		noise >= 32.0 and not is_in_silence_blindspot(noise, speed, crouching, yellow_violation))


static func compute_rule_damage(
		base_damage: float, is_posture_broken: bool, is_parry_counter: bool,
		rule_shell_active: bool, paradox_exposed: bool
) -> int:
	if base_damage <= 0.0:
		return 0
	var multiplier: float = _damage_multiplier(is_posture_broken, is_parry_counter)
	if paradox_exposed:
		multiplier *= 1.35
	elif rule_shell_active and not is_posture_broken:
		multiplier *= 0.32
	return maxi(1, roundi(base_damage * multiplier))


static func resolve_module_slot_index(page: int, local_index: int) -> int:
	return clampi(page, 0, 1) * 5 + clampi(local_index, 0, 4)
