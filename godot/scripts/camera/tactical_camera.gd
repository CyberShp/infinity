class_name TacticalCamera
extends Node3D

const BASE_FOV: float = 38.0
const MIN_LIVE_FOV: float = 34.5
const MODULE_DOCK_NDC: Vector2 = Vector2(-0.58, -0.52)
const OFFSET: Vector3 = Vector3(2.8, 10.6, 13.0)
const OPENING_EYE: Vector3 = Vector3(10.40, 13.90, 24.86)
const OPENING_TARGET: Vector3 = Vector3(-1.80, 0.20, 0.0)
const OPENING_HOLD: float = 0.65
const OPENING_EASE: float = 0.55
const MOVEMENT_ACTIONS: Array[StringName] = [&"move_left", &"move_right", &"move_up", &"move_down", &"dodge"]

var player: Node3D
var boss: Node3D
var ally: AllyLuJinAI
var arena: TrainingHallBuilder
var telegraph: MeshInstance3D
var _camera: Camera3D
var _spring_velocity: Vector3 = Vector3.ZERO
var _opening_left: float = 0.0
var _ease_left: float = 0.0
var _shake_strength: float = 0.0
var _shake_left: float = 0.0
var _shake_duration: float = 1.0
var _shake_dir: Vector3 = Vector3.ZERO
var _shake_phase: float = 0.0
var _fov_offset: float = 0.0
var _fov_left: float = 0.0
var _fov_duration: float = 1.0


func _ready() -> void:
	_camera = Camera3D.new()
	_camera.fov = BASE_FOV
	_camera.near = 0.2
	_camera.far = 90.0
	_camera.current = true
	add_child(_camera)
	_pose(Vector3.ZERO, OFFSET)


func begin_opening() -> void:
	global_position = _focus(false)
	_spring_velocity = Vector3.ZERO
	_shake_left = 0.0
	_fov_left = 0.0
	_opening_left = OPENING_HOLD
	_ease_left = OPENING_EASE
	for action: StringName in MOVEMENT_ACTIONS:
		if Input.is_action_pressed(action):
			_opening_left = 0.0
			break
	_camera.fov = BASE_FOV
	_pose(OPENING_TARGET, OPENING_EYE - OPENING_TARGET)
	arena.update_cutaways(_camera, _protected_bounds())


func _input(event: InputEvent) -> void:
	if _opening_left <= 0.0:
		return
	for action: StringName in MOVEMENT_ACTIONS:
		if event.is_action_pressed(action):
			_opening_left = 0.0
			return


func frame_capture(center: Vector3, offset: Vector3, fov: float = BASE_FOV) -> void:
	set_process(false)
	global_position = center
	_camera.fov = fov
	_pose(center, offset)
	arena.update_cutaways(_camera, _protected_bounds())


func frame_combat_capture(center: Vector3, rescue: bool = false) -> void:
	set_process(false)
	global_position = center
	_camera.fov = BASE_FOV
	var subjects: Array[AABB] = _protected_bounds()
	if rescue:
		subjects.append(_platform_bounds(AABB(player.global_position + Vector3(-4.6, 0.0, -4.6),
			Vector3(9.2, 2.7, 9.2))))
	_frame_live(center, subjects)
	arena.update_cutaways(_camera, subjects)


func add_shake(strength: float, duration: float, dir: Vector3 = Vector3.ZERO) -> void:
	_shake_strength = clampf(strength, 0.0, 0.75)
	_shake_duration = maxf(duration, 0.001)
	_shake_left = _shake_duration
	_shake_dir = dir.normalized()


func pulse_fov(delta_fov: float, duration: float) -> void:
	_fov_offset = delta_fov
	_fov_duration = maxf(duration, 0.001)
	_fov_left = _fov_duration


func screen_to_ground(screen_pos: Vector2, ground_y: float = 0.0) -> Dictionary:
	var ray_origin: Vector3 = _camera.project_ray_origin(screen_pos)
	var ray_dir: Vector3 = _camera.project_ray_normal(screen_pos)
	if absf(ray_dir.y) <= 0.0001:
		return {"valid": false, "point": Vector3.ZERO}
	var distance: float = (ground_y - ray_origin.y) / ray_dir.y
	if distance <= 0.0:
		return {"valid": false, "point": Vector3.ZERO}
	return {"valid": true, "point": ray_origin + ray_dir * distance}


func get_camera_basis_xz() -> Dictionary:
	var axes: Basis = _camera.global_basis
	var forward: Vector3 = Vector3(-axes.z.x, 0.0, -axes.z.z).normalized()
	var right: Vector3 = Vector3(axes.x.x, 0.0, axes.x.z).normalized()
	return {"forward": forward, "right": right}


func _process(delta: float) -> void:
	if not is_instance_valid(player) or not is_instance_valid(boss):
		return
	var subjects: Array[AABB] = _protected_bounds()
	if _opening_left > 0.0:
		_opening_left = maxf(0.0, _opening_left - delta)
		arena.update_cutaways(_camera, subjects)
		return

	var dt: float = minf(delta, 0.05)
	var destination: Vector3 = _focus(true)
	# Exact critically damped spring. A frame hitch cannot overshoot the target.
	const SPRING: float = 8.0
	var offset: Vector3 = global_position - destination
	var change: Vector3 = _spring_velocity + offset * SPRING
	var damping: float = exp(-SPRING * dt)
	global_position = destination + (offset + change * dt) * damping
	_spring_velocity = (_spring_velocity - change * (SPRING * dt)) * damping

	_shake_phase += dt * 68.0
	_shake_left = maxf(0.0, _shake_left - dt)
	var strength: float = _shake_strength * pow(_shake_left / _shake_duration, 2.0)
	var shake: Vector3 = (Vector3(sin(_shake_phase), sin(_shake_phase * 1.39) * 0.63, 0.0)
		+ _shake_dir * cos(_shake_phase * 0.66)) * strength
	_fov_left = maxf(0.0, _fov_left - dt)
	var live_fov: float = maxf(MIN_LIVE_FOV,
		BASE_FOV + _fov_offset * smoothstep(0.0, 1.0, _fov_left / _fov_duration))
	var mix_live: float = 1.0
	if _ease_left > 0.0:
		_ease_left = maxf(0.0, _ease_left - dt)
		mix_live = smoothstep(0.0, OPENING_EASE, OPENING_EASE - _ease_left)
	_camera.fov = lerpf(BASE_FOV, live_fov, mix_live)
	_frame_live(global_position + shake, subjects, mix_live)
	arena.update_cutaways(_camera, subjects)


func _focus(use_aim: bool) -> Vector3:
	var center: Vector3 = player.global_position
	var boss_lead: Vector3 = (boss.global_position - center).limit_length(9.0)
	var aim_lead: Vector3 = Vector3.ZERO
	if use_aim:
		var aim: Dictionary = screen_to_ground(get_viewport().get_mouse_position())
		if bool(aim["valid"]):
			var point: Vector3 = aim["point"]
			aim_lead = (point - center).limit_length(6.0)
	var focus: Vector3 = center + boss_lead * 0.20 + aim_lead * 0.06
	if is_instance_valid(ally) and ally.is_critical():
		focus += (ally.global_position - focus).limit_length(9.0) * 0.19
	focus.y = 0.80
	return _clamp_focus(focus)


func _clamp_focus(center: Vector3) -> Vector3:
	return Vector3(clampf(center.x, -17.75, 17.75), center.y, clampf(center.z, -6.40, 6.40))


func _protected_bounds() -> Array[AABB]:
	var subjects: Array[AABB] = []
	if not is_instance_valid(player) or not player.is_visible_in_tree():
		return subjects
	subjects.append(_actor_bounds(player, 1.08, 2.28))
	subjects.append(_actor_bounds(boss, 1.25, 3.04))
	var clash_x: float = (player.global_position.x + boss.global_position.x) * 0.5
	if is_instance_valid(ally) and ally.is_visible_in_tree():
		subjects.append(_actor_bounds(ally, 1.45 if ally.is_critical() else 1.08, 2.28))
		if ally.is_critical():
			clash_x = lerpf(clash_x, ally.global_position.x, 0.35)
	if is_instance_valid(telegraph) and telegraph.is_visible_in_tree():
		var footprint: AABB = _platform_bounds(telegraph.global_transform * telegraph.get_aabb().grow(0.015))
		if footprint.has_volume():
			subjects.append(footprint)

	# Protect a contiguous six-meter stretch of lip and both running rails.
	var rail_x: float = clampf(clash_x, -6.0, 10.8) - 3.0
	subjects.append(AABB(Vector3(rail_x, -0.30, 6.275), Vector3(6.0, 0.31, 0.725)))
	for rail_z: float in [7.7975, 9.3025]:
		subjects.append(AABB(Vector3(rail_x, -0.995, rail_z - 0.035), Vector3(6.0, 0.05, 0.07)))
	return subjects


func _actor_bounds(actor: Node3D, radius: float, height: float) -> AABB:
	return AABB(actor.global_position - Vector3(radius, 0.015, radius), Vector3(radius * 2.0, height, radius * 2.0))


func _platform_bounds(bounds: AABB) -> AABB:
	var deck: AABB = AABB(Vector3(-18.0, -0.05, -7.0), Vector3(36.0, 4.25, 14.0))
	return bounds.intersection(deck)


func _frame_live(center: Vector3, subjects: Array[AABB], mix_live: float = 1.0) -> void:
	var view_axes: Basis = Basis.looking_at(-OFFSET)
	var to_view: Basis = view_axes.transposed()
	var view_size: Vector2 = get_viewport().get_visible_rect().size
	var base_distance: float = OFFSET.length()
	var half_height: float = tan(deg_to_rad(MIN_LIVE_FOV * 0.5))
	var half_width: float = half_height * maxf(view_size.x, 1.0) / maxf(view_size.y, 1.0)
	# Reserve the top HUD header and preserve the foreground below the rails.
	var top: float = maxf(0.20, 1.0 - 2.0 * maxf(0.05, 122.0 / maxf(view_size.y, 1.0)))
	var bottom: float = maxf(0.20, 1.0 - 2.0 * maxf(0.05, 94.0 / maxf(view_size.y, 1.0)))
	var minimum: Vector2 = Vector2(INF, INF)
	var maximum: Vector2 = Vector2(-INF, -INF)
	for bounds: AABB in subjects:
		for index: int in range(8):
			var point: Vector3 = to_view * (bounds.get_endpoint(index) - center)
			var depth: float = maxf(base_distance - point.z, 0.5)
			var projected: Vector2 = Vector2(point.x / (depth * half_width), point.y / (depth * half_height))
			minimum = minimum.min(projected)
			maximum = maximum.max(projected)

	var shift_x: float = _screen_shift(minimum.x, maximum.x, -0.90, 0.90) * half_width * base_distance
	var shift_y: float = _screen_shift(minimum.y, maximum.y, -bottom, top) * half_height * base_distance
	var planar_up: Vector3 = Vector3(view_axes.y.x, 0.0, view_axes.y.z).normalized()
	center = _clamp_focus(center + view_axes.x * shift_x + planar_up * (shift_y / planar_up.dot(view_axes.y)))

	# For each corner solve the near edge of the frustum at the chosen aim.
	var distance: float = base_distance
	for bounds: AABB in subjects:
		var dock_distance_x: float = -INF
		var dock_distance_y: float = -INF
		for index: int in range(8):
			var point: Vector3 = to_view * (bounds.get_endpoint(index) - center)
			var vertical_limit: float = top if point.y >= 0.0 else bottom
			var horizontal_depth: float = absf(point.x) / (half_width * 0.90)
			var vertical_depth: float = absf(point.y) / (half_height * vertical_limit)
			distance = maxf(distance, point.z + maxf(horizontal_depth, vertical_depth))
			dock_distance_x = maxf(dock_distance_x, point.z + point.x / (half_width * MODULE_DOCK_NDC.x))
			dock_distance_y = maxf(dock_distance_y, point.z + point.y / (half_height * MODULE_DOCK_NDC.y))
		# Clearing either edge for the whole bound also protects rail spans between corners.
		distance = maxf(distance, minf(dock_distance_x, dock_distance_y))
	var target: Vector3 = OPENING_TARGET.lerp(center, mix_live)
	var offset: Vector3 = (OPENING_EYE - OPENING_TARGET).lerp(view_axes.z * distance, mix_live)
	_pose(target, offset)


func _screen_shift(minimum: float, maximum: float, low: float, high: float) -> float:
	var min_shift: float = maximum - high
	var max_shift: float = minimum - low
	return clampf(0.0, min_shift, max_shift) if min_shift <= max_shift else (min_shift + max_shift) * 0.5


func _pose(center: Vector3, offset: Vector3) -> void:
	_camera.global_position = center + offset
	_camera.look_at(center)
