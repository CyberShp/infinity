class_name WaterWaveComboVfx
extends Node3D
## 沧溟四式 · 奔浪剑舞

signal finished

const TOTAL_DURATION: float = 9.6
const BLADE_LENGTH: float = 9.5
const STARTS: Array[float] = [0.0, 1.25, 2.60, 4.50, 7.10, 8.35, TOTAL_DURATION]
const STAGES: Array[StringName] = [
	&"crescent_wave", &"body_surge", &"twin_pierce", &"crimson_pillars", &"frost_gather", &"hydro_blade",
]
const IMPACTS: Array[float] = [0.55, 1.60, 3.45, 5.20]
const RIBBON: Shader = preload("res://shaders/water_wave_ribbon.gdshader")
const SPLASH: Shader = preload("res://shaders/water_flipbook_splash.gdshader")
const MIST: Shader = preload("res://shaders/water_mist_puff.gdshader")
const PILLAR: Shader = preload("res://shaders/crimson_gold_pillar.gdshader")
const FLOOR_FX: Shader = preload("res://shaders/frost_water_floor.gdshader")
const GHOST: Shader = preload("res://shaders/hydro_dissolve_ghost.gdshader")
const FLOW_MAP: Texture2D = preload("res://assets/textures/vfx/water_flow_noise.png")
const RIBBON_MAP: Texture2D = preload("res://assets/textures/vfx/water_wave_ribbon_sheet.png")
const NORMAL_MAP: Texture2D = preload("res://assets/textures/vfx/water_wave_normal.png")
const SPLASH_MAP: Texture2D = preload("res://assets/textures/vfx/water_splash_flipbook_4x4.png")
const PLAYER_MODEL: PackedScene = preload("res://assets/models/player_male_48h.glb")
const WEAPONS_MODEL: PackedScene = preload("res://assets/models/weapons_pack.glb")
const CYAN: Color = Color(0.41, 0.85, 1.0)
const AMBER: Color = Color(1.0, 0.38, 0.20)

# All phases of this cast share their geometry until the effect is freed.
var _surfaces: Dictionary[StringName, ArrayMesh] = {}
var _needle: ArrayMesh

# Everything is authored along local +X; a single root transform aims the entire choreography.
var elapsed: float = 0.0
var blade_sweep_start: float = 0.0
var blade_sweep_end: float = 0.0
var _reach: float
var _impact: Callable
var _impact_point: Vector3
var _stage_enter: Callable
var _next_stage: int = 1
var _next_hit: int = 0
var _blade_connected: bool = false
var _phases: Array[Phase] = []
var _surge_batches: Array[SprayBatch] = []
var _standby: bool = false
var _active: bool = false
var _warmup_frames: int = 0
var _headless_warmup: bool = false
var _view_basis: Basis = Basis.IDENTITY
var _billboard_y: float = 0.0
var _actor: Node3D
var _actor_was_visible: bool
var _actor_meshes: Array[MeshInstance3D] = []
var _original_materials: Array[Material] = []
var _original_transparency: PackedFloat32Array = PackedFloat32Array()
var _dissolve_material: ShaderMaterial
var _replaced_materials: bool = false
var _split: float = 0.0


class Phase extends Node3D:
	var materials: Array[ShaderMaterial] = []
	# Each track is a pure sample from local seconds and the stage's opacity envelope.
	var tracks: Array[Callable] = []


static func spawn(
		parent: Node3D, origin: Vector3, target: Vector3, forward: Vector3,
		actor_mesh_source: Node3D = null, on_stage_impact: Callable = Callable(),
		on_stage_enter: Callable = Callable()
) -> WaterWaveComboVfx:
	var effect := create_standby(parent, actor_mesh_source)
	effect._standby = false
	effect.activate(origin, target, forward, on_stage_impact, on_stage_enter)
	return effect


static func create_standby(parent: Node3D, actor_mesh_source: Node3D = null) -> WaterWaveComboVfx:
	var effect: WaterWaveComboVfx = WaterWaveComboVfx.new()
	effect.name = "WaterWaveCombo"
	effect.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	effect.process_priority = -1 # Advance before the player's idle pose sample.
	effect._standby = true
	effect.hide()
	parent.add_child(effect)
	effect.set_process(false)
	effect._build(actor_mesh_source)
	effect._prepare_opening()
	return effect


func activate(
		origin: Vector3, target: Vector3, forward: Vector3,
		on_stage_impact: Callable = Callable(), on_stage_enter: Callable = Callable()
) -> void:
	var span: Vector3 = target - origin
	span.y = 0.0
	var direction: Vector3 = span.normalized()
	if direction.is_zero_approx():
		direction = Vector3(forward.x, 0.0, forward.z).normalized()
	if direction.is_zero_approx():
		direction = Vector3.RIGHT
	global_transform = Transform3D(Basis(direction, Vector3.UP, direction.cross(Vector3.UP)), origin)
	_reach = span.length()
	# The last four phases are authored about the target. Only the surge travels to it.
	for i: int in range(2, _phases.size()):
		_phases[i].position.x = _reach
	for batch: SprayBatch in _surge_batches:
		batch.set_surge_reach(_reach)
	_impact = on_stage_impact
	_stage_enter = on_stage_enter
	_impact_point = target
	_next_stage = 1
	_next_hit = 0
	_blade_connected = false
	blade_sweep_start = 0.0
	blade_sweep_end = 0.0
	elapsed = 0.0
	if is_instance_valid(_actor):
		_actor_was_visible = _actor.visible
		for i: int in range(_actor_meshes.size()):
			var piece := _actor_meshes[i]
			if is_instance_valid(piece):
				_original_materials[i] = piece.material_override
				_original_transparency[i] = piece.transparency
	_active = true
	show()
	set_process(true)
	if on_stage_enter.is_valid():
		on_stage_enter.call(STAGES[0])


static func warmup(parent: Node3D, actor_mesh_source: Node3D = null) -> Node3D:
	var effect := WaterWaveComboVfx.new()
	effect.name = "WaterWaveWarmup"
	effect.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	effect.process_priority = 100 # Follow even a camera which moves in idle processing.
	effect._warmup_frames = 3
	effect._headless_warmup = DisplayServer.get_name() == "headless"
	parent.add_child(effect)
	effect._build_warmup(actor_mesh_source)
	effect._follow_warmup_camera()
	if not effect._headless_warmup:
		RenderingServer.frame_post_draw.connect(effect._warmup_frame_drawn)
	return effect


func _build_warmup(source: Node3D) -> void:
	# Draw one of each live vertex format/material combination, including the skinned
	# ghost and both MultiMesh passes. Nothing here samples or overrides the player.
	_create_phases()
	var wave := _sheet(&"WarmCrest", func(u: float, v: float) -> Vector3:
		return _crescent_point(u, v, 0)
	)
	_ribbon(_phases[0], _phases[0], "Crest", wave, 0.0, 1.2)
	_splash(_phases[1], _phases[1], Vector3.ZERO, Vector2.ONE, 0.0, 1.0, 0.0)
	_needle = SprayBatch._droplet_mesh()
	_spray(_phases[1], 1, 1)
	_shadow(_phases[2], source, false)
	_mesh(_phases[3], "Pillar", _pillar_mesh(), _material(_phases[3], PILLAR))
	_floor(_phases[4], Vector3.ZERO, Vector2.ONE, 0.0, 0.0)
	_flare(_phases[4], Vector3.UP, 1.0, 0.0, 0.0, 0.5, 1.0)
	var spine := _mesh(_phases[5], "IceSpine", _blade_spine(), _ice_material())
	spine.scale.x = 0.05 # Keep the opaque finisher sample below a pixel.
	for phase: Phase in _phases:
		phase.show()
		_sample_phase(phase, 0.5, 0.01)


func _follow_warmup_camera() -> void:
	var camera: Camera3D = get_viewport().get_camera_3d() if is_inside_tree() else null
	visible = camera != null
	if camera != null:
		var axes := camera.global_basis.orthonormalized()
		global_transform = Transform3D(axes.scaled(Vector3.ONE * 0.0005),
				camera.global_position - axes.z * 2.5)


func _warmup_frame_drawn() -> void:
	if _warmup_frames <= 0 or not is_inside_tree():
		return
	_warmup_frames -= 1
	if _warmup_frames == 0:
		queue_free()


static func classify_stage(t: float) -> StringName:
	for index: int in range(STAGES.size()):
		if t < STARTS[index + 1]:
			return STAGES[index]
	return &"finished"


static func is_actor_dissolved(t: float) -> bool:
	return t >= 1.30 and t <= 2.25


# Eight outer impacts and a ninth at the epicenter.
static func pillar_foot(index: int, reach: float) -> Vector3:
	if index == 8:
		return Vector3.RIGHT * reach
	var theta: float = TAU * float(index) / 8.0 + 0.18
	var radius: float = 3.02 + 0.34 * sin(2.4 * index + 0.5)
	return Vector3(reach + cos(theta) * radius, 0.0, sin(theta) * radius)


static func pillar_delay(index: int) -> float:
	return 0.45 + float((index * 5) % 9) * 0.048


func _create_phases() -> void:
	for id: StringName in STAGES:
		var phase: Phase = Phase.new()
		phase.name = id
		add_child(phase)
		phase.hide()
		_phases.append(phase)


func _build(source: Node3D) -> void:
	_needle = SprayBatch._droplet_mesh()
	_create_phases()
	_build_crescent(_phases[0])
	_build_surge(_phases[1])
	_build_flank(_phases[2], source)
	_build_pillars(_phases[3])
	_build_gather(_phases[4])
	_build_blade(_phases[5])
	if is_instance_valid(source):
		_actor = source
		_actor_meshes = _meshes(source)
		_original_materials.resize(_actor_meshes.size())
		_original_transparency.resize(_actor_meshes.size())
		_dissolve_material = _shader(GHOST)


func _prepare_opening() -> void:
	# Seed and upload the first spray buffers while parked, outside the cast frame.
	for phase: Phase in _phases:
		phase.visible = phase == _phases[0]
	_sample_phase(_phases[0], 0.0, 0.07)


func apply_time(t: float) -> void:
	elapsed = clampf(t, 0.0, TOTAL_DURATION)
	_sample_actor(elapsed)
	var camera: Camera3D = get_viewport().get_camera_3d() if is_inside_tree() else null
	_view_basis = global_basis.inverse() * camera.global_basis if camera != null else Basis.IDENTITY
	_billboard_y = atan2(_view_basis.z.x, _view_basis.z.z)
	for index: int in range(_phases.size()):
		var phase: Phase = _phases[index]
		phase.visible = elapsed >= STARTS[index] and elapsed < STARTS[index + 1]
		if not phase.visible:
			continue
		var age: float = elapsed - STARTS[index]
		var duration: float = STARTS[index + 1] - STARTS[index]
		var alpha: float = (1.0 - smoothstep(duration - 0.20, duration, age))
		alpha *= lerpf(0.07, 1.0, smoothstep(0.0, 0.16, age))
		_sample_phase(phase, age, alpha)


func _sample_phase(phase: Phase, age: float, alpha: float) -> void:
	for material: ShaderMaterial in phase.materials:
		material.set_shader_parameter(&"effect_time", age)
		material.set_shader_parameter(&"opacity", alpha)
	for track: Callable in phase.tracks:
		track.call(age, alpha)


static func hydro_blade_reach_at(t: float) -> float:
	var age: float = t - STARTS[5]
	if age <= 0.14:
		return 0.0
	return BLADE_LENGTH * smoothstep(0.14, 0.40, age)


static func hydro_blade_tail_at(t: float) -> float:
	var age: float = t - STARTS[5]
	if age <= 0.64:
		return 0.0
	return BLADE_LENGTH * smoothstep(0.64, 1.24, age)


func mark_blade_connected() -> void:
	_blade_connected = true


func seek_for_capture(t: float) -> void:
	set_process(false)
	apply_time(t)


func _process(delta: float) -> void:
	if _warmup_frames > 0:
		_follow_warmup_camera()
		if _headless_warmup:
			_warmup_frame_drawn()
		return
	advance(delta)


func advance(delta: float) -> void:
	if not _active or is_queued_for_deletion():
		return
	var prev_elapsed: float = elapsed
	apply_time(elapsed + delta)
	# A long frame can cross both a stage start and a hit. Dispatch them in time order.
	while true:
		var stage_time: float = STARTS[_next_stage] if _next_stage < STAGES.size() else INF
		var hit_time: float = IMPACTS[_next_hit] if _next_hit < IMPACTS.size() else INF
		if minf(stage_time, hit_time) > elapsed:
			break
		if stage_time <= hit_time:
			var stage_id: StringName = STAGES[_next_stage]
			_next_stage += 1
			if _stage_enter.is_valid():
				_stage_enter.call(stage_id)
		else:
			_next_hit += 1
			if _impact.is_valid():
				_impact.call(classify_stage(hit_time), _impact_point)
		if not _active or is_queued_for_deletion() or not is_inside_tree():
			return
	if not _blade_connected and elapsed >= STARTS[5] + 0.14 and prev_elapsed < TOTAL_DURATION:
		blade_sweep_start = hydro_blade_tail_at(prev_elapsed)
		blade_sweep_end = hydro_blade_reach_at(elapsed)
		if blade_sweep_end > blade_sweep_start + 0.001 and _impact.is_valid():
			_impact.call(&"hydro_blade", _impact_point)
			if not _active or is_queued_for_deletion() or not is_inside_tree():
				return
	if elapsed >= TOTAL_DURATION:
		set_process(false)
		hide()
		restore_actor()
		if _standby:
			_prepare_opening()
		finished.emit()
		if not _standby:
			queue_free()


func _sample_actor(t: float) -> void:
	if not _active or not is_instance_valid(_actor):
		return
	var changing: bool = t > 1.07 and t < 2.48
	if changing != _replaced_materials:
		if changing:
			for index: int in range(_actor_meshes.size()):
				if is_instance_valid(_actor_meshes[index]):
					_actor_meshes[index].material_override = _dissolve_material
			_replaced_materials = true
		else:
			_restore_actor_meshes()
	_actor.visible = _actor_was_visible and not is_actor_dissolved(t)
	if changing:
		var dissolve: float = smoothstep(1.07, 1.30, t) * (1.0 - smoothstep(2.25, 2.48, t))
		_dissolve_material.set_shader_parameter(&"effect_time", t)
		_dissolve_material.set_shader_parameter(&"dissolve", dissolve)
	# Hand the silhouette to the two posed spirits and back, so the flank reads as two swordsmen.
	var split: float = smoothstep(2.65, 2.97, t) * (1.0 - smoothstep(3.89, 4.40, t))
	if split != _split:
		_split = split
		for index: int in range(_actor_meshes.size()):
			if is_instance_valid(_actor_meshes[index]):
				_actor_meshes[index].transparency = lerpf(_original_transparency[index], 1.0, split)


func _restore_actor_meshes() -> void:
	for index: int in range(_actor_meshes.size()):
		if not is_instance_valid(_actor_meshes[index]):
			continue
		var mesh: MeshInstance3D = _actor_meshes[index]
		if _replaced_materials and mesh.material_override == _dissolve_material:
			# An empty original override selects the actor's existing per-surface materials.
			mesh.material_override = _original_materials[index]
		if _split != 0.0:
			mesh.transparency = _original_transparency[index]
	_replaced_materials = false
	_split = 0.0


func restore_actor() -> void:
	if not _active:
		return
	_active = false
	_restore_actor_meshes()
	if is_instance_valid(_actor):
		_actor.visible = _actor_was_visible
	_original_materials.fill(null)
	_impact = Callable()
	_stage_enter = Callable()


func _exit_tree() -> void:
	restore_actor()


static func _meshes(source: Node3D) -> Array[MeshInstance3D]:
	var result: Array[MeshInstance3D] = []
	if source is MeshInstance3D:
		result.append(source as MeshInstance3D)
	for child: Node in source.find_children("*", "MeshInstance3D", true, false):
		result.append(child as MeshInstance3D)
	return result


static func _shader(resource: Shader) -> ShaderMaterial:
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = resource
	material.set_shader_parameter(&"flow_noise", FLOW_MAP)
	if resource == RIBBON:
		material.set_shader_parameter(&"ribbon_sheet", RIBBON_MAP)
		material.set_shader_parameter(&"wave_normal", NORMAL_MAP)
	elif resource == SPLASH:
		material.set_shader_parameter(&"splash_atlas", SPLASH_MAP)
	return material


static func _material(phase: Phase, resource: Shader) -> ShaderMaterial:
	var material: ShaderMaterial = _shader(resource)
	phase.materials.append(material)
	return material


static func _mesh(parent: Node3D, title: String, geometry: Mesh, material: Material) -> MeshInstance3D:
	var piece: MeshInstance3D = MeshInstance3D.new()
	piece.name = title
	piece.material_override = material
	piece.mesh = geometry
	piece.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(piece)
	return piece


# A folded strip is sampled in both dimensions. Its surface normals follow the roll of the crest.
func _sheet(key: StringName, mapping: Callable) -> ArrayMesh:
	if _surfaces.has(key):
		return _surfaces[key]
	const SEGMENTS: int = 48
	const FOLDS: int = 4
	var positions: PackedVector3Array = PackedVector3Array()
	var normals: PackedVector3Array = PackedVector3Array()
	var tangents := PackedFloat32Array()
	var uvs: PackedVector2Array = PackedVector2Array()
	var indices: PackedInt32Array = PackedInt32Array()
	var stride: int = FOLDS + 1
	for col: int in range(SEGMENTS + 1):
		for row: int in range(stride):
			var u: float = float(col) / SEGMENTS
			var v: float = float(row) / FOLDS
			var vertex: Vector3 = mapping.call(u, v)
			positions.append(vertex)
			uvs.append(Vector2(u, v))
	for col: int in range(SEGMENTS + 1):
		for row: int in range(stride):
			var here: int = col * stride + row
			var across: Vector3 = positions[col * stride + mini(row + 1, FOLDS)] - positions[col * stride + maxi(row - 1, 0)]
			var along: Vector3 = positions[mini(SEGMENTS, col + 1) * stride + row] - positions[maxi(col - 1, 0) * stride + row]
			var normal := across.cross(along).normalized()
			var tangent := along.normalized()
			normals.append(normal)
			tangents.append(tangent.x)
			tangents.append(tangent.y)
			tangents.append(tangent.z)
			tangents.append(-1.0) # cross(normal, tangent) points toward decreasing V.
			if col < SEGMENTS and row < FOLDS:
				indices.append(here)
				indices.append(here + stride)
				indices.append(here + 1)
				indices.append(here + 1)
				indices.append(here + stride)
				indices.append(here + stride + 1)
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = positions
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TANGENT] = tangents
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = indices
	var surface: ArrayMesh = ArrayMesh.new()
	surface.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	_surfaces[key] = surface
	return surface


func _ribbon(
		phase: Phase, parent: Node3D, title: String, shape: ArrayMesh, seed_offset: float,
		tiles: float, emission_boost: float = 1.0
) -> MeshInstance3D:
	var material: ShaderMaterial = _material(phase, RIBBON)
	material.set_shader_parameter(&"flow_offset", seed_offset)
	material.set_shader_parameter(&"u_tiles", tiles)
	material.set_shader_parameter(&"emission_boost", emission_boost)
	return _mesh(parent, title, shape, material)


func _splash(
		phase: Phase, parent: Node3D, anchor: Vector3, size: Vector2,
		start: float, duration: float, yaw: float, warmth: float = 0.0, peak_opacity: float = 1.0
) -> void:
	var quad: QuadMesh = QuadMesh.new()
	quad.size = size
	var material: ShaderMaterial = _material(phase, SPLASH)
	material.set_shader_parameter(&"warmth", warmth)
	var card: MeshInstance3D = _mesh(parent, "FLIPCrown", quad, material)
	phase.tracks.append(func(age: float, alpha: float) -> void:
		var p: float = clampf((age - start) / duration, 0.0, 1.0)
		card.visible = age >= start and p < 1.0
		if card.visible:
			var grow: float = lerpf(0.73, 1.16, smoothstep(0.0, 0.72, p))
			card.scale = Vector3(grow, grow, 1.0)
			card.rotation.y = _billboard_y + yaw
			# The FLIP render's ground contact is at ~73% down each RGBA cell.
			card.position = anchor + Vector3.UP * size.y * (0.23 * grow + 0.08 * p)
			material.set_shader_parameter(&"frame", 15.0 * p)
			material.set_shader_parameter(&"opacity", peak_opacity * alpha * (1.0 - smoothstep(0.80, 1.0, p)))
	)


func _floor(phase: Phase, anchor: Vector3, size: Vector2, warm: float, gather: float) -> MeshInstance3D:
	var plane: PlaneMesh = PlaneMesh.new()
	plane.size = size
	var material: ShaderMaterial = _material(phase, FLOOR_FX)
	material.set_shader_parameter(&"warmth", warm)
	material.set_shader_parameter(&"gather", gather)
	var decal: MeshInstance3D = _mesh(phase, "CausticReflection", plane, material)
	decal.position = anchor + Vector3.UP * 0.045
	return decal


func _flare(
		phase: Phase, center: Vector3, width: float, warmth: float,
		start: float, peak: float, end: float, max_height: float = INF
) -> void:
	var quad: QuadMesh = QuadMesh.new()
	quad.size = Vector2(width, minf(width * 0.71, max_height))
	var material: ShaderMaterial = _material(phase, FLOOR_FX)
	material.set_shader_parameter(&"star_flare", true)
	material.set_shader_parameter(&"warmth", warmth)
	material.render_priority = 3
	var star: MeshInstance3D = _mesh(phase, "DiffractionStar", quad, material)
	star.position = center
	phase.tracks.append(func(age: float, alpha: float) -> void:
		var pulse: float = smoothstep(start, peak, age) * (1.0 - smoothstep(peak, end, age))
		star.visible = pulse > 0.001
		star.basis = _view_basis.scaled(Vector3.ONE * lerpf(0.48, 1.0, pulse))
		material.set_shader_parameter(&"opacity", alpha * pulse)
	)


func _light(phase: Phase, center: Vector3, tint: Color, radius: float, energy: float, peak: float) -> OmniLight3D:
	var light: OmniLight3D = OmniLight3D.new()
	phase.add_child(light)
	light.position = center
	light.light_color = tint
	light.omni_range = radius
	light.light_volumetric_fog_energy = 0.24
	light.shadow_enabled = false
	phase.tracks.append(func(age: float, alpha: float) -> void:
		light.light_energy = energy * alpha * (0.34 + 0.66 * exp(-3.7 * absf(age - peak)))
	)
	return light


func _spray(phase: Phase, count: int, mist_count: int) -> void:
	for is_mist: bool in [false, true]:
		var batch: SprayBatch = SprayBatch.new()
		batch.name = "Mist" if is_mist else "Spray"
		batch.configure(phase.name, mist_count if is_mist else count, is_mist, _needle)
		phase.add_child(batch)
		phase.tracks.append(batch.sample)
		if phase.name == &"body_surge":
			_surge_batches.append(batch)


static func _crescent_point(u: float, v: float, layer: int) -> Vector3:
	var theta: float = deg_to_rad(lerpf(-103.0, 107.0, u) + layer * 4.7)
	var taper: float = 0.12 + 0.88 * pow(maxf(0.0, sin(PI * u)), 0.60)
	var radius: float = 2.97 + 0.14 * layer + taper * (v - 0.45) * (0.90 - 0.13 * layer)
	radius += 0.07 * sin(theta * 5.0 + v * 2.3 + layer) * taper
	var cup: float = (sin(v * PI) * 0.34 + v * v * 0.16 + layer * 0.16) * taper
	var tilt: float = 0.53 + 0.045 * layer
	return Vector3(radius * cos(theta), radius * tilt * sin(theta) + cup,
			-radius * sqrt(1.0 - tilt * tilt) * sin(theta) + cup * 0.7)


static func _crescent_yaw(age: float) -> float:
	return lerpf(-0.88, 0.0, smoothstep(0.04, 0.68, age)) + 0.34 * smoothstep(0.73, 1.25, age)


static func _crescent_scale(age: float) -> float:
	return lerpf(0.22, 1.02, smoothstep(0.04, 0.68, age))


func _build_crescent(phase: Phase) -> void:
	var sweep: Node3D = Node3D.new()
	sweep.name = "BowWave"
	phase.add_child(sweep)
	sweep.position = Vector3(0.10, 1.92, 0.0)
	for index: int in range(3):
		var layer: int = index
		var sheet: ArrayMesh = _sheet("Crescent%d" % layer, func(u: float, v: float) -> Vector3:
			return _crescent_point(u, v, layer)
		)
		_ribbon(phase, sweep, "SurgingCrescent%d" % layer, sheet, layer * 0.29, 1.2 + layer * 0.18)
	for index: int in range(5):
		var u: float = 0.15 + index * 0.167
		_splash(phase, sweep, _crescent_point(u, 0.95, index % 3), Vector2(1.06, 0.95),
				0.10 + index * 0.075, 0.83, (index - 2) * 0.14)
	phase.tracks.append(func(age: float, _alpha: float) -> void:
		sweep.rotation.y = _crescent_yaw(age)
		sweep.scale = Vector3.ONE * _crescent_scale(age)
	)
	_light(phase, Vector3(1.6, 1.5, 0.0), CYAN, 4.4, 2.2, 0.56)
	_spray(phase, 96, 18)


# An open spiral of cupped liquid. The nose is narrow and the wake falls into separated strands.
func _helix_shape(
		key: StringName, length: float, radius: float, turns: float, width: float,
		phase_offset: float, angular_width: float = 0.66
) -> ArrayMesh:
	return _sheet(key, func(u: float, v: float) -> Vector3:
		var bell: float = sin(PI * u)
		var r: float = radius * (0.11 + 0.90 * bell) * (1.0 + 0.14 * sin(2.0 * TAU * u + phase_offset))
		r += width * (v - 0.5) * (0.13 + 0.87 * bell)
		var theta: float = TAU * turns * u + phase_offset + (v - 0.5) * angular_width
		var x: float = length * (u - 0.5) + width * sin(v * PI) * bell * 0.65
		return Vector3(x, r * cos(theta), r * sin(theta))
	)


# The nose reaches the marked target on the 1.60 s hit, even when cast from across the duel.
static func _surge_x(reach: float, age: float) -> float:
	var contact: float = maxf(0.0, reach - 1.45)
	return contact * smoothstep(0.0, 0.35, age) + (reach - contact) * smoothstep(0.35, 0.76, age)


func _build_surge(phase: Phase) -> void:
	var torrent: Node3D = Node3D.new()
	torrent.name = "TravellingTorrent"
	phase.add_child(torrent)
	for index: int in range(6):
		var phi: float = index * TAU / 6.0
		var radius: float = (0.97 + 0.12 * sin(phi)) * 1.22
		var shape: ArrayMesh = _helix_shape("Coil%d" % index, 3.25 - index * 0.10,
				radius, 0.81, 0.68 * 0.80, phi, 0.66 * 0.80 / 1.22)
		var ribbon: MeshInstance3D = _ribbon(phase, torrent, "LiquidCoil%d" % index, shape, phi, 1.52, 0.46)
		var film: ShaderMaterial = ribbon.material_override as ShaderMaterial
		phase.tracks.append(func(age: float, alpha: float) -> void:
			ribbon.rotation.x = age * 3.6 + 0.18 * sin(age * 7.0 + phi)
			film.set_shader_parameter(&"opacity", alpha * 0.68)
		)
		_splash(phase, torrent, Vector3(cos(phi) * 1.05, -0.50 + 0.39 * sin(phi), 0.65 * sin(phi)),
				Vector2(1.55, 1.75), -0.11 + index * 0.045, 1.22, cos(phi) * 0.70)
	# Two thin, staggered FLIP crowns peel off opposite sides of the trailing wake.
	_splash(phase, torrent, Vector3(-1.14, -0.53, -1.12), Vector2(2.05, 1.71), 0.06, 1.18, -0.38, 0.0, 0.42)
	_splash(phase, torrent, Vector3(-0.88, -0.31, 1.23), Vector2(1.76, 2.01), 0.21, 1.12, 0.55, 0.0, 0.36)
	var wake_light: OmniLight3D = _light(phase, Vector3.ZERO, Color(0.60, 0.84, 1.0), 5.1, 3.1, 0.42)
	phase.tracks.append(func(age: float, _alpha: float) -> void:
		torrent.position = Vector3(_surge_x(_reach, age), 1.15, 0.0)
		torrent.position.y += 0.75 * smoothstep(0.71, 1.34, age)
		var burst: float = smoothstep(0.67, 1.30, age)
		torrent.scale = Vector3(1.0 - burst * 0.53, 1.0 + burst * 0.42, 1.0 + burst * 0.57)
		wake_light.position = torrent.position
	)
	_spray(phase, 140, 38)


func _shadow(phase: Phase, source: Node3D, gold: bool) -> void:
	var ghost: Node3D = source.duplicate(0) as Node3D if source != null else PLAYER_MODEL.instantiate() as Node3D
	var facing: Node3D = Node3D.new()
	facing.name = "GoldSwordsman" if gold else "CyanSwordsman"
	phase.add_child(facing)
	ghost.show()
	for node: Node in ghost.find_children("*", "Light3D", true, false):
		node.free()
	if source == null and ghost.find_child("weapon_sword", true, false) == null:
		var skeleton: Skeleton3D = ghost.find_child("Skeleton3D", true, false) as Skeleton3D
		if skeleton != null and skeleton.find_bone("RightHandSocket") >= 0:
			var socket: BoneAttachment3D = BoneAttachment3D.new()
			socket.bone_name = &"RightHandSocket"
			skeleton.add_child(socket)
			var pack: Node3D = WEAPONS_MODEL.instantiate() as Node3D
			var weapon: MeshInstance3D = pack.get_node("weapon_sword") as MeshInstance3D
			weapon.owner = null
			weapon.reparent(socket, false)
			weapon.transform = Transform3D.IDENTITY
			pack.free()
	var water_skin: ShaderMaterial = _material(phase, GHOST)
	water_skin.set_shader_parameter(&"warmth", 1.0 if gold else 0.0)
	for mesh: MeshInstance3D in _meshes(ghost):
		mesh.material_override = water_skin
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if String(mesh.name).begins_with("weapon_"):
			mesh.visible = mesh.name == &"weapon_sword"
	facing.add_child(ghost)
	var animation: AnimationPlayer = ghost.find_child("AnimationPlayer", true, false) as AnimationPlayer
	var clip: StringName = &"dash" if gold else &"slash_combo"
	var pose_time: float = 0.38 if gold else 0.30
	if animation != null and animation.has_animation(clip):
		animation.play(clip)
		animation.seek(pose_time, true, true)
		animation.pause()
	var side: float = -1.0 if gold else 1.0
	facing.rotation.y = -side * PI * 0.5
	phase.tracks.append(func(age: float, _alpha: float) -> void:
		var dash: float = smoothstep(0.30, 0.80, age)
		var drift: float = smoothstep(1.03, 1.76, age)
		facing.position = Vector3(side * lerpf(0.43, 2.10, dash) + side * drift * 0.34,
				0.015, -side * 0.29)
		var edge: float = 1.0 - smoothstep(0.04, 0.37, age) + smoothstep(1.23, 1.85, age)
		water_skin.set_shader_parameter(&"dissolve", clampf(edge, 0.0, 1.0))
		if animation != null and animation.has_animation(clip):
			animation.seek(pose_time - 0.15 + dash * 0.15 + drift * 0.10, true, true)
	)


func _build_flank(phase: Phase, source: Node3D) -> void:
	_shadow(phase, source, true)
	_shadow(phase, source, false)
	for index: int in range(2):
		var side: float = 1.0 if index == 0 else -1.0
		var cut_mesh: ArrayMesh = _sheet("Cut%d" % index, func(u: float, v: float) -> Vector3:
			var span: float = u * 2.0 - 1.0
			var width: float = (v - 0.5) * (0.055 + 0.29 * sin(PI * u))
			return Vector3(span * 3.47, 0.98 + side * span * 0.62 + width,
					span * side * 0.57 + sin(PI * u) * 0.24 + width * 0.55)
		)
		var cut: MeshInstance3D = _ribbon(phase, phase, "PiercingCut%d" % index, cut_mesh, 0.40 * index, 2.40)
		phase.tracks.append(func(age: float, alpha: float) -> void:
			var extend: float = smoothstep(0.52, 0.86, age)
			cut.scale.x = lerpf(0.02, 1.0, extend)
			var mat: ShaderMaterial = cut.material_override as ShaderMaterial
			mat.set_shader_parameter(&"opacity", alpha * extend * (1.0 - smoothstep(1.01, 1.48, age)))
		)
	for index: int in range(8):
		var x: float = (index - 3.50) * 0.79
		var weight: float = 1.0 - absf(x) * 0.12
		_splash(phase, phase, Vector3(x, 0.035, 0.24 * sin(index * 2.51)),
				Vector2(2.52, 2.18) * weight, 0.35 + absf(x) * 0.095, 1.21, sin(index * 1.7) * 0.63)
	var wet: MeshInstance3D = _floor(phase, Vector3.ZERO, Vector2(7.4, 1.65), 0.0, 0.12)
	phase.tracks.append(func(age: float, _alpha: float) -> void:
		wet.scale.x = lerpf(0.09, 1.0, smoothstep(0.38, 0.86, age))
	)
	_flare(phase, Vector3(0.0, 1.06, 0.03), 2.45, 0.16, 0.66, 0.85, 1.08)
	_light(phase, Vector3(0.0, 0.81, 0.0), CYAN, 4.9, 2.15, 0.89)
	_spray(phase, 150, 30)


static func _pillar_mesh() -> CylinderMesh:
	var column_mesh: CylinderMesh = CylinderMesh.new()
	column_mesh.height = 1.0
	column_mesh.bottom_radius = 0.33
	column_mesh.top_radius = 0.105
	column_mesh.radial_segments = 24
	column_mesh.rings = 0
	column_mesh.cap_top = false
	column_mesh.cap_bottom = false
	return column_mesh


func _build_pillars(phase: Phase) -> void:
	var column_mesh := _pillar_mesh()
	_flare(phase, Vector3(0.0, 2.80, 0.0), 4.10, 1.0, -0.04, 0.25, 0.48)
	for index: int in range(9):
		var foot: Vector3 = pillar_foot(index, 0.0)
		var start: float = pillar_delay(index)
		var height: float = 8.8 if index == 8 else 5.8 + 2.58 * (0.5 + 0.5 * sin(index * 2.42))
		var material: ShaderMaterial = _material(phase, PILLAR)
		var pillar: MeshInstance3D = _mesh(phase, "SwordLight%d" % index, column_mesh, material)
		var puddle: MeshInstance3D = _floor(phase, foot, Vector2(2.52, 2.23) * 0.82, 0.91, 0.28)
		var reflection: ShaderMaterial = puddle.material_override as ShaderMaterial
		var card_size: Vector2 = Vector2(2.55 * 1.55, 3.42 * 1.75) * (0.90 + 0.12 * sin(index))
		_splash(phase, phase, foot, card_size, start - 0.028, 1.38, -0.64, 0.84)
		_splash(phase, phase, foot, card_size * Vector2(0.93, 1.06), start + 0.035, 1.62, 0.89, 0.64)
		phase.tracks.append(func(age: float, alpha: float) -> void:
			var hit: float = age - start
			pillar.visible = hit >= 0.0
			puddle.visible = hit >= -0.08
			if puddle.visible:
				var spread: float = smoothstep(-0.08, 0.34, hit)
				puddle.scale = Vector3.ONE * lerpf(0.13, 1.12, spread)
				reflection.set_shader_parameter(&"opacity", 0.72 * alpha * spread * (1.0 - smoothstep(0.76, 1.88, hit)))
			if pillar.visible:
				var thrust: float = smoothstep(0.0, 0.19, hit)
				var dying: float = smoothstep(0.80, 1.86, hit)
				var y: float = height * lerpf(0.02, 1.0, thrust) * (1.0 - dying * 0.93)
				var width: float = (1.0 + 0.28 * exp(-5.0 * hit)) * (1.0 - dying * 0.74)
				if index < 8:
					width *= 0.78
				pillar.scale = Vector3(width, y, width)
				pillar.position = foot + Vector3.UP * y * 0.5
				material.set_shader_parameter(&"opacity", alpha * (1.0 - dying * 0.84))
				material.set_shader_parameter(&"effect_time", hit)
		)
	_light(phase, Vector3(0.0, 1.4, 0.0), AMBER, 7.1, 3.7, 0.79)
	_spray(phase, 180, 54)


func _build_gather(phase: Phase) -> void:
	var center := Vector3.LEFT * 2.80
	var ice: MeshInstance3D = _floor(phase, center, Vector2(4.45, 4.45), 0.0, 1.0)
	var material: ShaderMaterial = ice.material_override as ShaderMaterial
	phase.tracks.append(func(age: float, _alpha: float) -> void:
		var compression: float = smoothstep(0.16, 1.23, age)
		ice.scale = Vector3.ONE * lerpf(1.13, 0.69, compression)
		material.set_shader_parameter(&"gather", lerpf(0.52, 1.0, compression))
	)
	_flare(phase, center + Vector3.UP * 0.36, 2.95, 0.0, 0.0, 0.75, 1.37)
	_light(phase, center + Vector3.UP * 0.63, Color(0.30, 0.86, 0.96), 5.4, 3.9, 0.83)
	_spray(phase, 100, 30)


# Longitudinal rings define the tip and belly. Across each ring a stepped fuller
# splits the broad bright faces from the narrow mirror-dark groove of the ice.
func _blade_spine() -> ArrayMesh:
	if _surfaces.has(&"BladeSpine"):
		return _surfaces[&"BladeSpine"]
	const SECTIONS: Array[Vector3] = [
		Vector3(0.0, 0.015, 0.007), Vector3(0.52, 0.24, 0.14), Vector3(1.26, 0.29, 0.16),
		Vector3(4.9, 0.21, 0.12), Vector3(7.45, 0.25, 0.14), Vector3(8.48, 0.19, 0.084),
		Vector3(9.50, 0.004, 0.002),
	]
	const PROFILE: Array[Vector2] = [
		Vector2(-1.0, 0.0), Vector2(-0.70, 0.60), Vector2(-0.28, 0.82), Vector2(-0.14, 0.52),
		Vector2(0.0, 1.0), Vector2(0.25, 0.72), Vector2(0.72, 0.48), Vector2(1.0, 0.0),
		Vector2(0.64, -0.50), Vector2(0.0, -0.93), Vector2(-0.69, -0.54),
	]
	const FACETS: Array[Color] = [
		Color(0.81, 1.0, 1.0), Color(0.14, 0.36, 0.43), Color(0.025, 0.075, 0.11),
		Color(0.48, 0.81, 0.88), Color(0.76, 0.96, 0.99), Color(0.18, 0.40, 0.46),
		Color(0.92, 1.0, 1.0), Color(0.54, 0.75, 0.81), Color(0.09, 0.22, 0.28),
		Color(0.24, 0.52, 0.62), Color(0.76, 0.94, 0.98),
	]
	var surface: SurfaceTool = SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for section: int in range(SECTIONS.size() - 1):
		for face: int in range(PROFILE.size()):
			var next: int = (face + 1) % PROFILE.size()
			var a: Vector3 = _blade_vertex(SECTIONS[section], PROFILE[face])
			var b: Vector3 = _blade_vertex(SECTIONS[section], PROFILE[next])
			var c: Vector3 = _blade_vertex(SECTIONS[section + 1], PROFILE[face])
			var d: Vector3 = _blade_vertex(SECTIONS[section + 1], PROFILE[next])
			var normal: Vector3 = (c - a).cross(b - a).normalized()
			for vertex: Vector3 in [a, b, c, c, b, d]:
				surface.set_normal(normal)
				surface.set_color(FACETS[face])
				surface.add_vertex(vertex)
	var mesh: ArrayMesh = surface.commit()
	_surfaces[&"BladeSpine"] = mesh
	return mesh


static func _blade_vertex(section: Vector3, profile: Vector2) -> Vector3:
	var curvature: float = 0.16 * pow(section.x / 9.5, 2.0)
	return Vector3(section.x, curvature + profile.x * section.y, profile.y * section.z)


static func _ice_material() -> StandardMaterial3D:
	var ice: StandardMaterial3D = StandardMaterial3D.new()
	ice.vertex_color_use_as_albedo = true
	ice.metallic = 0.64
	ice.roughness = 0.18
	ice.emission_enabled = true
	ice.emission = Color(0.04, 0.13, 0.17)
	return ice


func _build_blade(phase: Phase) -> void:
	var draw := Vector3(-2.8, 0.90, 0.0)
	var thrust: Node3D = Node3D.new()
	thrust.name = "HydroBlade"
	thrust.rotation.z = 0.033
	phase.add_child(thrust)
	_mesh(thrust, "BeveledIceSpine", _blade_spine(), _ice_material())
	for layer: int in range(3):
		var phi: float = TAU * (float(layer) / 3.0) + 0.32
		var shape: ArrayMesh = _helix_shape("Wake%d" % layer, 9.5 - 0.23 * layer, 0.38 + 0.12 * layer,
				0.62 + 0.12 * layer, 0.46 + 0.055 * layer, phi)
		var sheath: MeshInstance3D = _ribbon(phase, thrust, "ShearingWake%d" % layer, shape, phi, 2.7, 0.82)
		sheath.position.x = 4.75 - 0.09 * layer
		phase.tracks.append(func(age: float, _alpha: float) -> void:
			sheath.rotation.x = -age * (1.42 + float(layer) * 0.13)
		)
	phase.tracks.append(func(age: float, _alpha: float) -> void:
		var tip: float = smoothstep(0.14, 0.40, age)
		var tail: float = smoothstep(0.64, 1.24, age)
		var girth: float = (0.37 + 0.63 * tip) * (1.0 - 0.96 * tail)
		thrust.visible = tip - tail > 0.002
		thrust.position = draw + Vector3(9.5, 0.31, 0.0) * tail
		thrust.scale = Vector3(maxf(tip - tail, 0.001), girth, girth)
	)

	# Two independent pressure fronts keep their world positions as the wake passes.
	for index: int in range(2):
		var shape: ArrayMesh = _sheet("Pressure%d" % index, func(u: float, v: float) -> Vector3:
			var theta: float = TAU * u * 0.97 + float(index) * 2.18
			var radius: float = 0.93 + 0.11 * v + 0.052 * sin(7.0 * theta + 2.6 * v)
			return Vector3(-0.32 * (1.0 - v), radius * cos(theta), radius * sin(theta))
		)
		var ring: MeshInstance3D = _ribbon(phase, phase, "PressureRing%d" % index, shape, index * 0.37, 1.6)
		var skin: ShaderMaterial = ring.material_override as ShaderMaterial
		var feet: Vector3 = draw + Vector3(2.55 + index * 3.05, 0.04 + index * 0.14, 0.0)
		var onset: float = 0.22 + index * 0.072
		phase.tracks.append(func(age: float, alpha: float) -> void:
			var p: float = clampf((age - onset) / 0.64, 0.0, 1.0)
			var radius: float = lerpf(0.32, 1.62, sqrt(p))
			ring.visible = age > onset and p < 1.0
			ring.position = feet + Vector3.RIGHT * p * 0.74
			ring.scale = Vector3(1.0, radius * 0.83, radius)
			skin.set_shader_parameter(&"opacity", alpha * (1.0 - p))
		)
	for index: int in range(5):
		var distance: float = 0.45 + index * 1.46
		var side: float = -1.0 if index % 2 == 0 else 1.0
		_splash(phase, phase, Vector3(draw.x + distance, 0.03, side * 0.43),
				Vector2(1.65, 1.46), 0.12 + index * 0.049, 0.78, side * 0.30)
	# At peak the camera-facing quad keeps at least 0.25 m of floor clearance.
	_flare(phase, Vector3(draw.x, 1.25, draw.z), 7.1 * 0.68, 0.0, 0.09, 0.34, 0.75, 2.0)
	_flare(phase, Vector3(0.0, 1.13, 0.0), 2.8, 0.0, 0.21, 0.35, 0.55)
	_light(phase, draw, Color(0.59, 0.93, 1.0), 7.1, 5.7, 0.31)
	_light(phase, Vector3(1.6, 1.64, 0.4), Color(0.50, 0.83, 1.0), 5.9, 3.0, 0.39)
	_spray(phase, 160, 26)


## A batch owns one draw mesh. Seed data is fixed at construction; seeking only
## changes its transforms. Positive local X points from the caster to the target.
class SprayBatch extends MultiMeshInstance3D:
	const STRIDE: int = 16 # Three rows of the affine transform, then RGBA.
	var instance_data: PackedFloat32Array = PackedFloat32Array()
	var _stage: StringName
	var _reach: float
	var _mist: bool
	var _seeds: PackedVector4Array = PackedVector4Array()
	var _launch_times := PackedFloat32Array()
	var _lifetimes := PackedFloat32Array()
	var _last_age: float = -INF
	var _feet: PackedVector3Array = PackedVector3Array()
	var _delays: PackedFloat32Array = PackedFloat32Array()
	var _mist_skin: ShaderMaterial
	var _drop_skin: StandardMaterial3D
	# One particle's axes and position, reused while filling the GPU buffer.
	var _axis_x: Vector3
	var _axis_y: Vector3
	var _axis_z: Vector3
	var _point: Vector3

	func configure(stage: StringName, count: int, mist: bool = false, needle: ArrayMesh = null) -> void:
		_stage = stage
		_mist = mist
		cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		# The bounding box also includes the long outbound shatter fan.
		custom_aabb = AABB(Vector3(-5.0, -1.0, -6.0), Vector3(17.0, 13.0, 12.0))
		var batch: MultiMesh = MultiMesh.new()
		batch.transform_format = MultiMesh.TRANSFORM_3D
		batch.custom_aabb = custom_aabb
		batch.use_colors = true
		if mist:
			_mist_skin = WaterWaveComboVfx._shader(WaterWaveComboVfx.MIST)
			_mist_skin.render_priority = 2
			material_override = _mist_skin
			var quad: QuadMesh = QuadMesh.new()
			quad.size = Vector2.ONE
			batch.mesh = quad
		else:
			_drop_skin = StandardMaterial3D.new()
			_drop_skin.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			_drop_skin.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			_drop_skin.vertex_color_use_as_albedo = true
			_drop_skin.cull_mode = BaseMaterial3D.CULL_DISABLED
			_drop_skin.render_priority = 3
			material_override = _drop_skin
			batch.mesh = needle if needle != null else _droplet_mesh()
		batch.instance_count = count
		multimesh = batch
		var generator := RandomNumberGenerator.new()
		generator.seed = int(String(stage).hash()) + (19211 if mist else 77)
		_seeds.resize(count)
		_launch_times.resize(count)
		_lifetimes.resize(count)
		instance_data.resize(count * STRIDE)
		if stage == &"crimson_pillars":
			_feet.resize(9)
			_delays.resize(9)
			for foot_index: int in range(9):
				_feet[foot_index] = WaterWaveComboVfx.pillar_foot(foot_index, 0.0)
				_delays[foot_index] = WaterWaveComboVfx.pillar_delay(foot_index)
		for i: int in range(count):
			var seed_data := Vector4(generator.randf(), generator.randf(), generator.randf(), generator.randf())
			_seeds[i] = seed_data
			var life := 0.54 + 0.34 * seed_data.w
			_lifetimes[i] = life
			match stage:
				&"crescent_wave":
					_launch_times[i] = 0.02 + seed_data.x * 0.30 - seed_data.y * 0.24
				&"crimson_pillars":
					_launch_times[i] = _delays[i % 9] + seed_data.y * 0.04
				&"twin_pierce":
					_launch_times[i] = 0.54 + seed_data.y * 0.22 - seed_data.x * 0.16
				&"hydro_blade":
					_launch_times[i] = 0.14 - seed_data.y * life
				_:
					_launch_times[i] = -seed_data.y * life
			var tint := Color(0.53, 0.76, 0.88).lerp(Color(0.97, 0.99, 1.0), seed_data.z)
			if stage == &"crimson_pillars" and (mist or i % 4 != 0):
				if mist:
					tint = Color(0.69, 0.45, 0.46).lerp(Color(0.80, 0.84, 0.90), seed_data.y)
				else:
					tint = Color(1.0, 0.24, 0.12).lerp(Color(1.0, 0.91, 0.62), seed_data.y)
			var offset: int = i * STRIDE + 12
			instance_data[offset] = tint.r
			instance_data[offset + 1] = tint.g
			instance_data[offset + 2] = tint.b
			instance_data[offset + 3] = tint.a

	func set_surge_reach(reach: float) -> void:
		_reach = reach
		_last_age = -INF
		var bounds := AABB(Vector3(-5.0, -1.0, -6.0), Vector3(reach + 17.0, 13.0, 12.0))
		custom_aabb = bounds
		multimesh.custom_aabb = bounds

	static func _droplet_mesh() -> ArrayMesh:
		# A short faceted head and a long drawn-out tail follow the launch velocity.
		var mesh_builder := SurfaceTool.new()
		mesh_builder.begin(Mesh.PRIMITIVE_TRIANGLES)
		var ring := PackedVector3Array([Vector3(0.50, 0.24, 0.0), Vector3(0.0, 0.24, 0.37),
			Vector3(-0.5, 0.24, 0.0), Vector3(0.0, 0.24, -0.37)])
		for i: int in range(4):
			var value: float = 0.62 + float(i) * 0.12
			mesh_builder.set_color(Color(value, value, value))
			var next: int = (i + 1) % 4
			mesh_builder.add_vertex(Vector3(0, 0.48, 0))
			mesh_builder.add_vertex(ring[i])
			mesh_builder.add_vertex(ring[next])
			mesh_builder.set_color(Color(value * 0.81, value * 0.86, value * 0.88))
			mesh_builder.add_vertex(ring[next])
			mesh_builder.add_vertex(ring[i])
			mesh_builder.add_vertex(Vector3(0, -0.76, 0))
		return mesh_builder.commit()

	func sample(age: float, opacity: float) -> void:
		visible = opacity > 0.001 and age >= 0.0
		if not visible:
			return
		var alpha: float = clampf(opacity, 0.0, 1.0)
		if _mist:
			var density := 0.57 * 0.45 if _stage == &"crescent_wave" else 0.57
			_mist_skin.set_shader_parameter(&"opacity", alpha * density)
			_mist_skin.set_shader_parameter(&"effect_time", age)
		else:
			_drop_skin.albedo_color = Color(1.55, 1.55, 1.55, alpha * 0.86)
		if age == _last_age:
			return
		_last_age = age
		var row := 0
		for i: int in range(_seeds.size()):
			_sample_particle(age, i, _seeds[i])
			instance_data[row] = _axis_x.x
			instance_data[row + 1] = _axis_y.x
			instance_data[row + 2] = _axis_z.x
			instance_data[row + 3] = _point.x
			instance_data[row + 4] = _axis_x.y
			instance_data[row + 5] = _axis_y.y
			instance_data[row + 6] = _axis_z.y
			instance_data[row + 7] = _point.y
			instance_data[row + 8] = _axis_x.z
			instance_data[row + 9] = _axis_y.z
			instance_data[row + 10] = _axis_z.z
			instance_data[row + 11] = _point.z
			row += STRIDE
		multimesh.buffer = instance_data

	func _trajectory(age: float, i: int, s: Vector4) -> Transform3D:
		_sample_particle(age, i, s)
		return Transform3D(Basis(_axis_x, _axis_y, _axis_z), _point)

	func _sample_particle(age: float, i: int, s: Vector4) -> void:
		var lifetime: float = _lifetimes[i]
		var start: float = _launch_times[i]
		if age < start:
			_axis_x = Vector3.RIGHT * 0.0001
			_axis_y = Vector3.UP * 0.0001
			_axis_z = Vector3.BACK * 0.0001
			_point = Vector3.DOWN * 2.0
			return
		var flight: float = fposmod(age - start, lifetime)
		var u: float = flight / lifetime
		var angle: float = TAU * s.x
		var point := Vector3.ZERO
		var velocity := Vector3.UP
		var width: float = 0.012 + 0.032 * s.w
		var span: float = 0.095 + 0.23 * s.z
		match _stage:
			&"crescent_wave":
				var birth: float = age - flight
				var yaw: float = WaterWaveComboVfx._crescent_yaw(birth)
				var theta: float = lerpf(-1.798, 1.868, s.x)
				var radial := Vector3(cos(theta), 0.56 * sin(theta), -0.82 * sin(theta))
				var tangent := Vector3(-sin(theta), 0.56 * cos(theta), -0.82 * cos(theta))
				var launch: Vector3 = tangent * (1.45 + 2.6 * s.z) + radial * (0.33 + s.w) + Vector3.UP * (0.61 + s.y)
				launch = launch.rotated(Vector3.UP, yaw)
				var rim: Vector3 = radial.rotated(Vector3.UP, yaw) * (2.96 + 0.44 * s.z)
				point = Vector3(0.10, 1.92, 0) + rim * WaterWaveComboVfx._crescent_scale(birth)
				point += launch * flight + Vector3.DOWN * (1.84 * flight * flight)
				velocity = launch + Vector3.DOWN * (3.68 * flight)
			&"body_surge":
				var advance: float = smoothstep(0.0, 0.78, age)
				var burst: float = smoothstep(0.55, 1.19, age)
				var theta: float = angle + age * (6.7 + 2.4 * s.z) + 2.5 * s.y
				var radius: float = 0.41 + 0.69 * s.w + burst * u * 1.47
				point = Vector3(WaterWaveComboVfx._surge_x(_reach, age) + (s.y - 0.5) * 2.8 + flight * (0.95 + burst),
					1.15 + radius * sin(theta) + burst * (1.8 * flight - 0.89 * flight * flight), radius * cos(theta))
				velocity = Vector3(2.15 + (1.0 - advance) * _reach * 1.6, radius * cos(theta) * 6.6 + burst, -radius * sin(theta) * 6.6)
			&"twin_pierce":
				var side: float = -1.0 if i % 2 == 0 else 1.0
				point = Vector3(side * lerpf(-2.75, 3.05, u),
					0.18 + 1.18 * s.z + sin(PI * u) * (0.12 + 0.42 * s.w),
					side * (u - 0.5) * 0.82 + (s.x - 0.5) * (0.52 + 1.98 * u))
				velocity = Vector3(side * 5.8, PI * cos(PI * u) * (0.12 + 0.42 * s.w), side * 0.82 + 1.98 * (s.x - 0.5))
				span *= 1.75
			&"crimson_pillars":
				var stone: Vector3 = _feet[i % 9]
				var speed: float = 0.38 + 1.65 * s.y
				var launch: float = 1.95 + 6.62 * s.w
				if _mist:
					launch = 0.47 + s.w
				var spread: float = 0.13 + s.z * 0.35 + speed * flight
				point = stone + Vector3(cos(angle) * spread, maxf(0.05, launch * flight - 2.78 * flight * flight), sin(angle) * spread)
				velocity = Vector3(cos(angle) * speed, launch - 5.56 * flight, sin(angle) * speed)
				width *= 0.84
				span *= 0.76 if i % 4 != 0 else 1.19
			&"frost_gather":
				var theta: float = angle + 4.3 * u + s.z
				var radius: float = 0.035 + (1.0 - u) * (1.13 + 1.36 * s.y)
				point = Vector3(-2.8 + radius * cos(theta), 0.09 + (1.0 - u) * (0.14 + 0.67 * s.w), radius * sin(theta))
				var inward: float = -(1.13 + 1.36 * s.y)
				velocity = Vector3(inward * cos(theta) - radius * sin(theta) * 4.3,
					-0.14 - 0.67 * s.w, inward * sin(theta) + radius * cos(theta) * 4.3)
				span *= 0.74
			&"hydro_blade":
				var thrust: float = smoothstep(0.14, 0.40, age)
				var radius: float = 0.13 + u * u * (0.44 + 1.12 * s.z)
				point = Vector3(-2.8 + thrust * (0.07 + 9.45 * u),
					1.17 + sin(angle) * radius + flight * (0.81 * s.z - 0.62 * flight), cos(angle) * radius)
				velocity = Vector3(9.45 * thrust + 0.1, sin(angle) * 2.0 * u + 0.81 * s.z - 1.24 * flight, cos(angle) * 2.0 * u)
				width *= 1.42
				span *= 2.0
		point.y = maxf(point.y, 0.038)
		_point = point
		var fade: float = smoothstep(0.0, 0.09, u) * (1.0 - smoothstep(0.74, 1.0, u))
		if _stage == &"crimson_pillars":
			fade *= 1.0 - smoothstep(1.04, 2.02, age - start) * (0.60 if _mist else 0.91)
		var size: float = maxf(fade, 0.001)
		if _mist:
			var diameter: float = (0.23 + 0.81 * u + 0.37 * s.z) * size
			if _stage == &"crescent_wave":
				diameter *= 0.45
			_axis_x = Vector3.RIGHT * (diameter * 1.22)
			_axis_y = Vector3.UP * (diameter * 0.74)
			_axis_z = Vector3.BACK * diameter
			return
		var axis: Vector3 = velocity.normalized()
		var reference: Vector3 = Vector3.RIGHT if absf(axis.y) > 0.91 else Vector3.UP
		var side_axis: Vector3 = axis.cross(reference).normalized()
		var thickness: float = width * 0.56 * size
		_axis_x = side_axis * thickness
		_axis_y = axis * span * size
		_axis_z = side_axis.cross(axis) * thickness
