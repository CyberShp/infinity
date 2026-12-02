class_name TacticalFieldVfx
extends RefCounted

const HUSK_MODEL: PackedScene = preload("res://assets/models/boss_inspector.glb")
const HUSK_RIM_SHADER: Shader = preload("res://shaders/actor_rim_flash.gdshader")
const PRESENTATION: GDScript = preload("res://scripts/actors/actor_presentation.gd")
const SIGIL_SHADER: Shader = preload("res://shaders/heavy_ink_sigil.gdshader")
const BRUSH_SEAL_RADIUS: float = 0.875
const HUSK_WINDUP_START: float = 1.54
const HUSK_STRIKE_START: float = 2.03
const HUSK_STRIKE_END: float = 2.45
const CYAN: Color = Color(0.31, 0.88, 0.95)
const GOLD: Color = Color(0.91, 0.66, 0.31)
const JADE: Color = Color(0.52, 0.82, 0.76)
const HUSK_INK: Color = Color(0.03, 0.05, 0.07, 0.76)

static var _talisman_mesh: ArrayMesh


static func spawn_sword_wave(
		parent: Node3D, origin: Vector3, direction: Vector3, max_range: float, color: Color
) -> Node3D:
	var heading: Vector3 = _heading(direction)
	var effect: Node3D = _effect_at(parent, "SwordWave", origin)
	var wave: Node3D = Node3D.new()
	effect.add_child(wave)
	wave.rotation.y = atan2(heading.x, heading.z)
	var ink: ShaderMaterial = SlashArcVfx.ink_material(color)
	ink.set_shader_parameter(&"u_progress", 0.46)
	for index: int in range(2):
		var arc: MeshInstance3D = _mesh(wave, SlashArcVfx.build_ribbon(1.22 - index * 0.26,
			deg_to_rad(153.0), deg_to_rad(-10.0 + index * 16.0)), ink)
		arc.position = Vector3(0.13 * index, 0.43 - index * 0.20, -0.35 * index)
	var trail: ShaderMaterial = SlashArcVfx.ink_material(color, true)
	var cut: MeshInstance3D = _polyline(effect, PackedVector3Array([Vector3.ZERO,
		Vector3(0.07, 0.0, 0.52), Vector3(-0.03, 0.0, 0.81), Vector3(0.02, 0.0, 1.0)]), 0.071, trail, Vector3.UP)
	cut.rotation.y = wave.rotation.y
	cut.position.y = 0.031
	var update: Callable = func(age: float) -> void:
		var travel: float = maxf(max_range, 0.0) * age / 0.28
		var alpha: float = 1.0 - smoothstep(0.16, 0.28, age)
		wave.position = heading * travel
		cut.scale.z = maxf(travel, 0.001)
		_set_ink(ink, alpha)
		_set_ink(trail, alpha * 0.76)
	_animate(effect, 0.28, update)
	return effect


static func spawn_orbiting_talismans(parent: Node3D, player: Node3D, duration: float) -> Node3D:
	var effect: Node3D = _effect_at(parent, "GoldenLockTalismans", player.global_position)
	if _talisman_mesh == null:
		_talisman_mesh = _build_talisman_mesh()
	var obsidian: StandardMaterial3D = _metal(Color.WHITE)
	obsidian.vertex_color_use_as_albedo = true
	obsidian.vertex_color_is_srgb = true
	obsidian.metallic = 0.56
	obsidian.roughness = 0.37
	obsidian.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
	var inlay: StandardMaterial3D = SwordArrayVfx.ink_color(Color.WHITE)
	inlay.vertex_color_use_as_albedo = true
	inlay.vertex_color_is_srgb = true
	var tablets: Array[MeshInstance3D] = []
	for index: int in range(3):
		var tablet: MeshInstance3D = _mesh(effect, _talisman_mesh, null)
		tablet.name = "ObsidianTalisman%d" % index
		tablet.set_surface_override_material(0, obsidian)
		tablet.set_surface_override_material(1, inlay)
		tablets.append(tablet)
	var lifetime: float = maxf(duration, 0.001)
	_animate(effect, lifetime, func(age: float) -> void:
		if not is_instance_valid(player):
			effect.queue_free()
			return
		effect.global_position = player.global_position
		for index: int in range(tablets.size()):
			var angle: float = age * 2.7 + TAU * index / 3.0 - 1.08
			var height: float = 0.90 + 0.19 * index + 0.09 * sin(angle * 2.0)
			var tablet: MeshInstance3D = tablets[index]
			tablet.position = Vector3(sin(angle) * 0.92, height, cos(angle) * 0.92)
			tablet.basis = Basis(Vector3.UP, angle) * Basis(Vector3.BACK, 0.08 * (index - 1))
		var alpha: float = _field_alpha(age, lifetime)
		obsidian.albedo_color.a = alpha
		inlay.albedo_color.a = alpha
	)
	return effect


static func _build_talisman_mesh() -> ArrayMesh:
	var outline: PackedVector2Array = PackedVector2Array([
		Vector2(-0.045, 0.22), Vector2(0.045, 0.22), Vector2(0.070, 0.165),
		Vector2(0.070, -0.145), Vector2(0.038, -0.196), Vector2(0.0, -0.22),
		Vector2(-0.038, -0.196), Vector2(-0.070, -0.145), Vector2(-0.070, 0.165),
	])
	var sculpt: SurfaceTool = SurfaceTool.new()
	sculpt.begin(Mesh.PRIMITIVE_TRIANGLES)
	var depth: float = 0.012
	for index: int in range(outline.size()):
		var p: Vector2 = outline[index]
		var q: Vector2 = outline[(index + 1) % outline.size()]
		var a: Vector3 = Vector3(p.x, p.y, depth)
		var b: Vector3 = Vector3(q.x, q.y, depth)
		_tablet_triangle(sculpt, Vector3.BACK * depth, a, b, Color(0.045, 0.071, 0.078))
		_tablet_triangle(sculpt, -Vector3.BACK * depth, b - Vector3.BACK * depth * 2.0,
			a - Vector3.BACK * depth * 2.0, Color(0.038, 0.067, 0.070))
		var back_a: Vector3 = a - Vector3.BACK * depth * 2.0
		var back_b: Vector3 = b - Vector3.BACK * depth * 2.0
		_tablet_triangle(sculpt, b, a, back_a, Color(0.11, 0.19, 0.19))
		_tablet_triangle(sculpt, b, back_a, back_b, Color(0.11, 0.19, 0.19))
	sculpt.generate_normals()
	var tablet: ArrayMesh = sculpt.commit()

	sculpt.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rim: Color = Color(0.90, 0.64, 0.33)
	for sign_z: float in [-1.0, 1.0]:
		var z: float = sign_z * (depth + 0.001)
		for index: int in range(outline.size()):
			var a: Vector2 = outline[index] * Vector2(0.95, 0.976)
			var b: Vector2 = outline[(index + 1) % outline.size()] * Vector2(0.95, 0.976)
			var c: Vector2 = a * Vector2(0.88, 0.962)
			var d: Vector2 = b * Vector2(0.88, 0.962)
			_tablet_triangle(sculpt, Vector3(a.x, a.y, z), Vector3(b.x, b.y, z), Vector3(c.x, c.y, z), rim)
			_tablet_triangle(sculpt, Vector3(b.x, b.y, z), Vector3(d.x, d.y, z), Vector3(c.x, c.y, z), rim)
		var jade: Color = Color(0.39, 0.76, 0.61)
		_tablet_triangle(sculpt, Vector3(0.0, 0.144, z), Vector3(0.014, 0.096, z),
			Vector3(-0.014, 0.096, z), jade)
		_tablet_triangle(sculpt, Vector3(-0.011, 0.096, z), Vector3(0.011, 0.096, z),
			Vector3(0.0, -0.099, z), jade)
		_tablet_triangle(sculpt, Vector3(-0.043, 0.040, z), Vector3(0.043, 0.053, z),
			Vector3(0.005, 0.025, z), rim)
		_tablet_triangle(sculpt, Vector3(-0.032, -0.119, z), Vector3(-0.017, -0.094, z),
			Vector3(-0.006, -0.146, z), jade)
		_tablet_triangle(sculpt, Vector3(0.031, -0.119, z), Vector3(0.017, -0.094, z),
			Vector3(0.006, -0.146, z), jade)
	sculpt.commit(tablet)
	return tablet


static func _tablet_triangle(surface: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, tint: Color) -> void:
	surface.set_smooth_group(-1)
	surface.set_color(tint)
	surface.add_vertex(a)
	surface.add_vertex(b)
	surface.add_vertex(c)


static func spawn_bagua_ward(parent: Node3D, center: Vector3, radius: float, duration: float) -> Node3D:
	var effect: Node3D = _effect_at(parent, "BaguaWard", center)
	var reach: float = maxf(radius, 0.01)
	var sigil: ShaderMaterial = _sigil_material(0, GOLD)
	_ground_plane(effect, sigil, reach * 0.90 / BRUSH_SEAL_RADIUS, Vector3.UP * 0.04)
	var stakes: Array[MeshInstance3D] = []
	for index: int in range(4):
		var angle: float = TAU * (float(index) + 0.5) / 4.0
		var sword: MeshInstance3D = SwordArrayVfx.spirit_sword(effect, GOLD)
		sword.position = Vector3(sin(angle), 0.0, cos(angle)) * reach * 0.90
		sword.position.y = -0.045
		sword.rotation.y = angle
		sword.scale = Vector3(0.55, 0.44, 0.55)
		stakes.append(sword)
	var lifetime: float = maxf(duration, 0.001)
	_animate(effect, lifetime, func(age: float) -> void:
		var alpha: float = _field_alpha(age, lifetime)
		_set_sigil(sigil, 1.0, alpha, age)
		for sword: MeshInstance3D in stakes:
			SwordArrayVfx.set_sword_alpha(sword, alpha)
	)
	return effect


static func spawn_blink_beacon(parent: Node3D, pos: Vector3, duration: float) -> Node3D:
	var effect: Node3D = _effect_at(parent, "BlinkBeacon", pos)
	var sword: MeshInstance3D = SwordArrayVfx.spirit_sword(effect, JADE)
	sword.scale = Vector3(0.65, 0.66, 0.65)
	sword.position.y = -0.064
	var lifetime: float = maxf(duration, 0.001)
	_animate(effect, lifetime, func(age: float) -> void:
		SwordArrayVfx.set_sword_alpha(sword, _field_alpha(age, lifetime))
	)
	return effect


static func spawn_blink_cut(parent: Node3D, start: Vector3, target: Vector3) -> void:
	if start.is_equal_approx(target):
		return
	var effect: Node3D = _effect_at(parent, "BlinkCut", start)
	var span: Vector3 = target - start
	var side: Vector3 = _heading(span).cross(Vector3.UP)
	var ink: ShaderMaterial = SlashArcVfx.ink_material(JADE, true)
	for index: int in range(2):
		var drift: Vector3 = side * (index * 0.19 - 0.10)
		var points: PackedVector3Array = PackedVector3Array()
		for section: int in range(7):
			var t: float = section / 6.0
			points.append(span * t + drift * sin(t * PI) + Vector3.UP * (0.14 + index * 0.23 + sin(t * PI) * 0.08))
		_polyline(effect, points, 0.11 - index * 0.044, ink)
	_animate(effect, 0.23, func(age: float) -> void: _set_ink(ink, 1.0 - smoothstep(0.02, 0.23, age)))


static func spawn_huangzhong_chime(parent: Node3D, center: Vector3, reach: float, tint: Color) -> void:
	spawn_ground_seal(parent, center, reach, 1, tint, 0.65)


static func spawn_pulse_ring(
		parent: Node3D, center: Vector3, max_radius: float, color: Color, duration: float = 0.42
) -> void:
	# Boss release waves share the same broken brush segments as the tuning seal.
	spawn_ground_seal(parent, center, max_radius, 1, color, duration)


static func spawn_dayan_pulse(
		parent: Node3D, center: Vector3, aim: Vector3, target: Node3D, duration: float
) -> void:
	var heading: Vector3 = _heading(target.global_position - center if is_instance_valid(target) else aim)
	var sweep: Node3D = _effect_at(parent, "DayanSweep", center + Vector3.UP * 0.035)
	var cut: ShaderMaterial = SlashArcVfx.ink_material(CYAN)
	var ribbon: MeshInstance3D = _mesh(sweep, SlashArcVfx.build_ribbon(2.6, 2.44, 0.0, 0.012), cut)
	ribbon.scale.y = 0.04
	sweep.rotation.y = atan2(heading.x, heading.z)
	_animate(sweep, 0.30, func(age: float) -> void:
		cut.set_shader_parameter(&"u_progress", minf(age * 4.7, 0.49))
		_set_ink(cut, 0.80 * (1.0 - smoothstep(0.10, 0.30, age)))
		ribbon.scale.x = lerpf(0.67, 1.06, age / 0.30)
		ribbon.scale.z = ribbon.scale.x
	)
	if not is_instance_valid(target):
		return
	var effect: Node3D = _effect_at(parent, "DayanLock", target.global_position)
	var sigil: ShaderMaterial = _sigil_material(2, CYAN)
	_ground_plane(effect, sigil, 0.80, Vector3.UP * 0.048)
	_animate(effect, duration, func(age: float) -> void:
		if not is_instance_valid(target):
			effect.queue_free()
			return
		effect.global_position = target.global_position
		_set_sigil(sigil, 1.0, _field_alpha(age, duration), age)
	)


static func spawn_ground_seal(
		parent: Node3D, center: Vector3, radius: float, style: int, tint: Color, duration: float
) -> Node3D:
	var effect: Node3D = _effect_at(parent, "InkSeal", center)
	var sigil: ShaderMaterial = _sigil_material(style, tint)
	_ground_plane(effect, sigil, radius, Vector3.UP * 0.042)
	_animate(effect, duration, func(age: float) -> void:
		var progress: float = ease(clampf(age / duration, 0.0, 1.0), 0.55)
		_set_sigil(sigil, progress, minf(age * 31.0, 1.0) * (1.0 - smoothstep(0.41, 1.0, age / duration)), age)
	)
	return effect


static func spawn_silk_tether(
		parent: Node3D, from_pos: Vector3, target: Node3D, duration: float = 1.35
) -> Node3D:
	var effect: Node3D = _effect_at(parent, "SilkTether", target.global_position)
	var ink: ShaderMaterial = SlashArcVfx.ink_material(Color(0.96, 0.68, 0.31), true)
	ink.set_shader_parameter(&"u_camera_ribbon", true)
	ink.set_shader_parameter(&"u_razor_strength", 0.0)
	var side: Vector3 = _heading(target.global_position - from_pos).cross(Vector3.UP)
	var pins: Array[MeshInstance3D] = []
	var anchors: PackedVector3Array = PackedVector3Array()
	for index: int in range(2):
		var anchor: Vector3 = side * (2 * index - 1) * 1.02
		var sword: MeshInstance3D = SwordArrayVfx.spirit_sword(effect, GOLD)
		sword.position = anchor - Vector3.UP * 0.04
		sword.scale = Vector3(0.62, 0.32, 0.62)
		sword.quaternion = Quaternion(Vector3.UP, (Vector3.UP + anchor * 0.20).normalized())
		pins.append(sword)
		anchors.append(sword.transform * Vector3(0.0, 1.59, 0.0))
	for index: int in range(2):
		var start: Vector3 = anchors[index]
		var finish: Vector3 = anchors[1 - index]
		var radial: Vector3 = _heading(start)
		var points: PackedVector3Array = PackedVector3Array()
		for sample: int in range(28):
			var t: float = float(sample) / 27.0
			var wrap: float = smoothstep(0.0, 0.24, minf(t, 1.0 - t))
			var radius: float = lerpf(Vector2(start.x, start.z).length(), 0.58 + 0.049 * index, wrap)
			var height: float = lerpf(lerpf(start.y, finish.y, t), 0.84 + 0.59 * t + 0.27 * index, wrap)
			points.append(radial.rotated(Vector3.UP, TAU * 1.5 * t) * radius + Vector3.UP * height)
		points[0] = start
		points[points.size() - 1] = finish
		var ribbon: MeshInstance3D = _mesh(effect, _build_camera_ribbon(points, 0.075), ink)
		ribbon.name = "SilkBrushRibbon%d" % index
		ribbon.custom_aabb = ribbon.mesh.get_aabb().grow(0.075 * 0.5)
	_animate(effect, duration, func(age: float) -> void:
		if not is_instance_valid(target):
			effect.queue_free()
			return
		effect.global_position = target.global_position
		var alpha: float = _field_alpha(age, duration)
		_set_ink(ink, alpha)
		for sword: MeshInstance3D in pins:
			SwordArrayVfx.set_sword_alpha(sword, alpha)
	)
	return effect


static func spawn_wuyan_veil(parent: Node3D, player: Node3D, duration: float) -> Node3D:
	var effect: Node3D = _effect_at(parent, "WuyanVeil", player.global_position)
	var ink: ShaderMaterial = SlashArcVfx.ink_material(JADE)
	ink.set_shader_parameter(&"u_progress", 0.45)
	var wisps: Array[MeshInstance3D] = []
	for index: int in range(4):
		var wisp: MeshInstance3D = _mesh(effect,
			SlashArcVfx.build_ribbon(0.61 + index * 0.12, 1.4 + 0.16 * index, 0.27 - 0.2 * index), ink)
		wisps.append(wisp)
	_animate(effect, duration, func(age: float) -> void:
		if not is_instance_valid(player):
			effect.queue_free()
			return
		effect.global_position = player.global_position
		for index: int in range(wisps.size()):
			wisps[index].rotation.y = index * 1.58 + age * (0.89 + 0.16 * index)
			wisps[index].position.y = 0.38 + index * 0.30 + 0.18 * sin(age * 1.9 + index)
		_set_ink(ink, 0.64 * _field_alpha(age, duration))
	)
	return effect


static func spawn_cyber_beam(parent: Node3D, from_pos: Vector3, to_pos: Vector3) -> Node3D:
	var effect: Node3D = _effect_at(parent, "CyberBeam", from_pos)
	var ink: ShaderMaterial = SlashArcVfx.ink_material(Color(0.19, 0.81, 0.96), true)
	ink.set_shader_parameter(&"u_camera_ribbon", true)
	var tip: Vector3 = to_pos - from_pos
	if not tip.is_zero_approx():
		var points: PackedVector3Array = _lightning_points(Vector3.ZERO, tip, 17, minf(0.23, tip.length() * 0.12))
		var bolt: MeshInstance3D = _mesh(effect, _build_camera_ribbon(points, 0.14), ink)
		bolt.name = "LightningBrushRibbon"
		bolt.custom_aabb = bolt.mesh.get_aabb().grow(0.14 * 0.5)
		for index: int in range(3):
			var bend: Vector3 = points[4 + 4 * index]
			var offset: Vector3 = Vector3.UP * (0.32 + 0.09 * index) * (1 - 2 * (index % 2))
			var end: Vector3 = bend + offset + tip.normalized() * (0.27 + index * 0.08)
			var branch: MeshInstance3D = _mesh(effect, _build_camera_ribbon(
				_lightning_points(bend, end, 5, 0.045), 0.052), ink)
			branch.custom_aabb = branch.mesh.get_aabb().grow(0.052 * 0.5)
	var glint_ink: ShaderMaterial = SlashArcVfx.ink_material(Color(0.37, 0.88, 0.95))
	glint_ink.set_shader_parameter(&"u_progress", 0.44)
	var camera: Camera3D = effect.get_viewport().get_camera_3d()
	var facing: Basis = camera.global_basis if camera != null else Basis.IDENTITY
	for endpoint: int in range(2):
		for cut: int in range(2):
			var radius: float = 0.31 + endpoint * 0.11 - cut * 0.06
			var glint: MeshInstance3D = SlashArcVfx.curved_cut(radius, 1.79, 0.22, facing,
				-0.54 + float(cut) * 1.62, glint_ink)
			effect.add_child(glint)
			glint.position += (tip if endpoint == 1 else Vector3.ZERO) + facing.z * 0.14
	var flash: OmniLight3D = _light(effect, tip, CYAN, 2.2)
	_animate(effect, 0.24, func(age: float) -> void:
		var fade: float = 1.0 - smoothstep(0.07, 0.24, age)
		_set_ink(ink, fade)
		_set_ink(glint_ink, 1.0 - smoothstep(0.042, 0.17, age))
		flash.light_energy = 1.65 * fade
	)
	return effect


static func spawn_arc_decoy(parent: Node3D, pos: Vector3, duration: float = 4.5) -> Node3D:
	var effect: Node3D = _effect_at(parent, "ArcDecoy", pos)
	var metal: StandardMaterial3D = _metal(Color(0.15, 0.20, 0.24))
	_cylinder(effect, 0.16, 0.08, metal, Vector3.UP * 0.041, 8)
	var brass: StandardMaterial3D = _metal(Color(0.65, 0.44, 0.23))
	var ink: ShaderMaterial = SlashArcVfx.ink_material(CYAN, true)
	for index: int in range(3):
		var theta: float = TAU * index / 3.0
		var radial: Vector3 = Vector3(cos(theta), 0.0, sin(theta))
		var pos_on_puck: Vector3 = radial * 0.103
		var prong: MeshInstance3D = _cylinder(effect, 0.015, 0.086, brass, pos_on_puck + Vector3.UP * 0.103, 4)
		prong.quaternion = Quaternion(Vector3.UP, (Vector3.UP + radial * 0.32).normalized())
		var tip: Vector3 = pos_on_puck + Vector3.UP * 0.146
		_polyline(effect, _lightning_points(tip, radial.rotated(Vector3.UP, 0.9) * 0.22 + Vector3.UP * 0.19,
			4, 0.037), 0.016, ink)
	_animate(effect, duration, func(age: float) -> void:
		var alpha: float = _field_alpha(age, duration)
		_set_ink(ink, alpha * (0.25 + 0.75 * float(cos(age * 24.0) > -0.05)))
		metal.albedo_color.a = alpha
		brass.albedo_color.a = alpha
	)
	return effect


static func spawn_paradox_candle(
		parent: Node3D, pos: Vector3, radius: float = 3.8, duration: float = 4.5
) -> Node3D:
	var effect: Node3D = _effect_at(parent, "ParadoxCandle", pos)
	var wax: StandardMaterial3D = _metal(Color(0.44, 0.037, 0.068))
	wax.metallic = 0.0
	wax.roughness = 0.68
	_cylinder(effect, 0.042, 0.38, wax, Vector3.UP * 0.191, 12, 0.034)
	var flame_tint: Color = Color(0.32, 0.95, 0.68)
	var flame_ink: ShaderMaterial = SlashArcVfx.ink_material(flame_tint, true)
	var flame: MeshInstance3D = _mesh(effect, _flame_mesh(), flame_ink, Vector3.UP * 0.446)
	var camera: Camera3D = effect.get_viewport().get_camera_3d()
	var axes: Basis = camera.global_basis if camera != null else Basis.IDENTITY
	var light: OmniLight3D = _light(effect, Vector3.UP * 0.48, flame_tint, 1.35)
	var sigil: ShaderMaterial = _sigil_material(0, Color(0.52, 0.29, 0.24))
	_ground_plane(effect, sigil, minf(radius, 0.63), Vector3.UP * 0.038)
	_animate(effect, duration, func(age: float) -> void:
		var alpha: float = _field_alpha(age, duration)
		var flicker: float = 0.85 + 0.10 * sin(age * 19.0) + 0.05 * cos(age * 31.0)
		flame.global_basis = axes.rotated(axes.z, PI * 0.5 + sin(age * 10.0) * 0.12)
		flame.scale.x = flicker
		_set_ink(flame_ink, alpha)
		light.light_energy = alpha * flicker * 1.10
		_set_sigil(sigil, 1.0, alpha * 0.76, age * 0.10)
		wax.albedo_color.a = alpha
	)
	return effect


static func spawn_time_loop_husk(
		parent: Node3D, spawn_pos: Vector3, target_pos: Vector3, windup_sec: float = 1.65,
		on_strike: Callable = Callable()
) -> Node3D:
	var effect: Node3D = _effect_at(parent, "TimeLoopHusk", spawn_pos)
	effect.add_to_group(&"inspector_husk")
	var strike_dir: Vector3 = _heading(target_pos - spawn_pos)
	effect.rotation.y = atan2(strike_dir.x, strike_dir.z)
	var clock: ShaderMaterial = _sigil_material(3, CYAN)
	_ground_plane(effect, clock, 1.32, Vector3.UP * 0.044)
	_set_sigil(clock, 1.0, 0.82, 0.0)

	var silhouette: Node3D = HUSK_MODEL.instantiate() as Node3D
	silhouette.name = "SpectralInspector"
	effect.add_child(silhouette)
	var animation: AnimationPlayer = silhouette.get_node("AnimationPlayer") as AnimationPlayer
	PRESENTATION.hold_pose(animation, &"slash_combo", HUSK_WINDUP_START)

	var ectoplasm: StandardMaterial3D = SwordArrayVfx.ink_color(HUSK_INK)
	ectoplasm.cull_mode = BaseMaterial3D.CULL_BACK
	var rim: ShaderMaterial = ShaderMaterial.new()
	rim.shader = HUSK_RIM_SHADER
	rim.set_shader_parameter(&"u_rim_color", Color(0.35, 0.86, 1.0))
	rim.set_shader_parameter(&"u_rim_power", 5.8)
	rim.set_shader_parameter(&"u_rim_strength", 0.45)
	ectoplasm.next_pass = rim
	for child: Node in silhouette.find_children("*", "MeshInstance3D", true, false):
		var mesh: MeshInstance3D = child as MeshInstance3D
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mesh.material_override = ectoplasm

	var edge: ShaderMaterial = SlashArcVfx.ink_material(CYAN)
	edge.set_shader_parameter(&"u_progress", 0.45)
	var sweep: MeshInstance3D = _mesh(effect, SlashArcVfx.build_ribbon(1.14, 2.8, -0.20),
		edge, Vector3(0.0, 1.1, 0.42))
	sweep.hide()
	var windup: float = maxf(windup_sec, 0.0)
	var tween: Tween = effect.create_tween()
	var animate_windup: Callable = func(age: float) -> void:
		_set_sigil(clock, 1.0, 0.82, -age * TAU / maxf(windup, 0.25))
		var pose: float = lerpf(HUSK_WINDUP_START, HUSK_STRIKE_START, age / maxf(windup, 0.001))
		var sample: float = maxf(HUSK_WINDUP_START, CombatMath.quantize_anim_time(pose, 8.0))
		if not is_equal_approx(animation.current_animation_position, sample):
			animation.seek(sample, true, true)
		var flicker: float = cos(floorf(age * 22.0) * 2.2)
		ectoplasm.albedo_color.a = HUSK_INK.a + 0.022 * flicker
		rim.set_shader_parameter(&"u_rim_strength", 0.45 + 0.07 * flicker)
		silhouette.rotation.y = -0.42 * smoothstep(0.0, maxf(windup, 0.001), age)
	tween.tween_method(animate_windup, 0.0, windup, windup)
	tween.tween_callback(func() -> void:
		if effect.is_inside_tree() and not effect.is_queued_for_deletion() and on_strike.is_valid():
			on_strike.call(spawn_pos, strike_dir)
	)
	var animate_strike: Callable = func(progress: float) -> void:
		var fade: float = 1.0 - smoothstep(0.27, 1.0, progress)
		animation.seek(lerpf(HUSK_STRIKE_START, HUSK_STRIKE_END, progress), true, true)
		sweep.visible = progress < 0.72
		sweep.rotation.y = lerpf(-1.0, 0.85, ease(progress, 0.44))
		sweep.scale = Vector3.ONE * lerpf(0.65, 1.32, progress)
		silhouette.rotation.y = lerpf(-0.42, 0.63, ease(progress, 0.44))
		silhouette.position.z = progress * 0.58
		_set_sigil(clock, 1.0, fade * 0.82, -TAU - progress * 1.6)
		ectoplasm.albedo_color.a = fade * HUSK_INK.a
		rim.set_shader_parameter(&"u_rim_strength", fade * 0.45)
		_set_ink(edge, fade)
	tween.tween_method(animate_strike, 0.0, 1.0, 0.38)
	tween.tween_callback(effect.queue_free)
	return effect


static func hold_time_loop_husk_for_capture(husk: Node3D) -> void:
	var animation: AnimationPlayer = husk.get_node("SpectralInspector/AnimationPlayer") as AnimationPlayer
	animation.seek(1.78, true, true)
	husk.process_mode = Node.PROCESS_MODE_DISABLED


static func _heading(direction: Vector3) -> Vector3:
	var flat: Vector3 = Vector3(direction.x, 0.0, direction.z)
	return Vector3.BACK if flat.is_zero_approx() else flat.normalized()


static func _field_alpha(age: float, lifetime: float) -> float:
	var fade: float = minf(0.24, lifetime * 0.35)
	return smoothstep(0.0, fade, age) * (1.0 - smoothstep(lifetime - fade, lifetime, age))


static func _effect_at(parent: Node3D, label: String, pos: Vector3) -> Node3D:
	var effect: Node3D = Node3D.new()
	effect.name = label
	effect.top_level = true
	parent.add_child(effect)
	effect.global_position = pos
	return effect


static func _mesh(parent: Node3D, geometry: Mesh, material: Material, pos: Vector3 = Vector3.ZERO) -> MeshInstance3D:
	var node: MeshInstance3D = MeshInstance3D.new()
	node.mesh = geometry
	node.material_override = material
	node.position = pos
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node)
	return node


static func _metal(color: Color) -> StandardMaterial3D:
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.albedo_color = color
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.metallic = 0.75
	material.roughness = 0.30
	return material


static func _sigil_material(style: int, tint: Color) -> ShaderMaterial:
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = SIGIL_SHADER
	material.set_shader_parameter(&"u_style", style)
	material.set_shader_parameter(&"u_tint", tint)
	return material


static func _set_sigil(material: ShaderMaterial, progress: float, alpha: float, age: float) -> void:
	material.set_shader_parameter(&"progress", progress)
	material.set_shader_parameter(&"alpha_scale", alpha)
	material.set_shader_parameter(&"time_offset", age)


static func _set_ink(material: ShaderMaterial, alpha: float) -> void:
	material.set_shader_parameter(&"u_alpha", alpha)


static func _ground_plane(parent: Node3D, material: ShaderMaterial, radius: float, pos: Vector3) -> MeshInstance3D:
	var plane: PlaneMesh = PlaneMesh.new()
	plane.size = Vector2.ONE * radius * 2.0
	return _mesh(parent, plane, material, pos)


static func hold_for_capture(effect: Node3D, age: float) -> void:
	var tween: Tween = effect.get_meta(&"timeline")
	tween.pause()
	tween.custom_step(age)


static func _animate(effect: Node3D, duration: float, update: Callable) -> void:
	update.call(0.0)
	var tween: Tween = effect.create_tween()
	effect.set_meta(&"timeline", tween)
	var lifetime: float = maxf(duration, 0.001)
	tween.tween_method(update, 0.0, lifetime, lifetime)
	tween.tween_callback(effect.queue_free)


static func _lightning_points(start: Vector3, end: Vector3, segments: int, jitter: float) -> PackedVector3Array:
	var side: Vector3 = _heading(end - start).cross(Vector3.UP)
	var points: PackedVector3Array = PackedVector3Array([start])
	for index: int in range(1, segments):
		var t: float = float(index) / float(segments)
		var offset: Vector3 = side * sin(index * 2.1) + Vector3.UP * cos(index * 2.89)
		points.append(start.lerp(end, t) + offset * jitter * sin(PI * t))
	points.append(end)
	return points


static func _build_camera_ribbon(points: PackedVector3Array, base_width: float) -> ArrayMesh:
	var ribbon: SurfaceTool = SurfaceTool.new()
	ribbon.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	var total_length: float = 0.0
	for index: int in range(1, points.size()):
		total_length += points[index].distance_to(points[index - 1])
	var end_width: float = minf(0.03, base_width * 0.32)
	var distance: float = 0.0
	for index: int in range(points.size()):
		var point: Vector3 = points[index]
		var enter: Vector3 = point - points[maxi(index - 1, 0)]
		var leave: Vector3 = points[mini(index + 1, points.size() - 1)] - point
		var direction: Vector3 = (enter.normalized() + leave.normalized()).normalized()
		distance += enter.length()
		var t: float = clampf(distance / total_length, 0.0, 1.0)
		var width: float = lerpf(end_width, base_width, pow(sin(t * PI), 0.69))
		for side: int in range(2):
			# The vertex shader opens each pair toward the active camera.
			ribbon.set_normal(direction)
			ribbon.set_uv(Vector2(t, float(side)))
			ribbon.set_uv2(Vector2(width, 0.0))
			ribbon.add_vertex(point)
	return ribbon.commit()


static func _polyline(
		parent: Node3D, points: PackedVector3Array, width: float, ink: Material, normal: Vector3 = Vector3.ZERO
) -> MeshInstance3D:
	var camera: Camera3D = parent.get_viewport().get_camera_3d()
	var facing: Vector3 = normal if not normal.is_zero_approx() else (
		camera.global_basis.z if camera != null else Vector3.BACK)
	var surface: SurfaceTool = SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for index: int in range(points.size()):
		var axis: Vector3 = (points[mini(index + 1, points.size() - 1)] - points[maxi(0, index - 1)]).normalized()
		var side: Vector3 = axis.cross(facing).normalized()
		if side.is_zero_approx():
			side = camera.global_basis.x if camera != null else Vector3.RIGHT
		var along: float = float(index) / float(points.size() - 1)
		for edge: int in range(2):
			surface.set_uv(Vector2(along, float(edge)))
			surface.add_vertex(points[index] + side * width * (float(edge) - 0.5))
	return _mesh(parent, surface.commit(), ink)


static func _cylinder(
		parent: Node3D, radius: float, height: float, material: Material, pos: Vector3,
		sides: int, top_radius: float = -1.0
) -> MeshInstance3D:
	var cylinder: CylinderMesh = CylinderMesh.new()
	cylinder.top_radius = radius if top_radius < 0.0 else top_radius
	cylinder.bottom_radius = radius
	cylinder.height = height
	cylinder.radial_segments = sides
	cylinder.rings = 0
	return _mesh(parent, cylinder, material, pos)


static func _light(parent: Node3D, pos: Vector3, color: Color, reach: float) -> OmniLight3D:
	var light: OmniLight3D = OmniLight3D.new()
	light.position = pos
	light.light_color = color
	light.omni_range = reach
	light.omni_attenuation = 1.6
	light.light_energy = 0.0
	light.shadow_enabled = false
	parent.add_child(light)
	return light


static func _flame_mesh() -> ArrayMesh:
	var brush: SurfaceTool = SurfaceTool.new()
	brush.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	var profile: Array[float] = [0.02, 0.65, 1.0, 0.87, 0.63, 0.35, 0.16, 0.02]
	for index: int in range(profile.size()):
		var t: float = float(index) / float(profile.size() - 1)
		for side: int in range(2):
			brush.set_uv(Vector2(t, float(side)))
			var curl: float = t * t * 0.021
			brush.add_vertex(Vector3((t - 0.46) * 0.155, curl + (2 * side - 1) * profile[index] * 0.031, 0.0))
	return brush.commit()
