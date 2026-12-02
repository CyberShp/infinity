class_name NineSwordsUltVfx
extends RefCounted

const FIELD: GDScript = preload("res://scripts/vfx/tactical_field_vfx.gd")
const CRACK_SHADER: Shader = preload("res://shaders/sword_crack_decal.gdshader")
const IMPACT_TIME: float = 0.34
const SANCTUARY_DURATION: float = 3.80
const SANCTUARY_RADIUS: float = 3.65
const DROP_START: float = 0.21
const SANCTUARY_END: float = IMPACT_TIME + SANCTUARY_DURATION
const END_TIME: float = SANCTUARY_END + 0.28
const BLADE_SCALE: Vector3 = Vector3(0.66, 1.16, 0.66)
const HILT_HEIGHT: float = 0.62
const GUARDIAN_TILT_DEGREES: float = 10.0


static func spawn_nine_swords_sanctuary(
		parent: Node3D, caster_pos: Vector3, boss_pos: Vector3,
		sanctuary_center: Vector3, forward: Vector3 = Vector3.BACK
) -> Dictionary:
	var effect: Node3D = FIELD._effect_at(parent, "NineSwordsSanctuary", sanctuary_center)
	var tween: Tween = effect.create_tween().set_parallel()
	var caster: Vector3 = caster_pos - sanctuary_center
	var boss: Vector3 = boss_pos - sanctuary_center
	var heading: Vector3 = FIELD._heading(forward)
	var guard_radius: float = SANCTUARY_RADIUS * 0.87
	_spawn_sanctuary(effect, tween, guard_radius)
	_spawn_blades(effect, tween, caster, boss, heading, guard_radius)
	_spawn_impact(effect, tween, boss)
	tween.chain().tween_callback(effect.queue_free)
	return {
		"node": effect, "tween": tween, "sanctuary_center": sanctuary_center, "sanctuary_radius": SANCTUARY_RADIUS,
	}


static func _spawn_sanctuary(effect: Node3D, tween: Tween, radius: float) -> void:
	var ground_radius: float = radius - HILT_HEIGHT * tan(deg_to_rad(GUARDIAN_TILT_DEGREES))
	var formation: ShaderMaterial = FIELD._sigil_material(0, FIELD.GOLD)
	FIELD._ground_plane(effect, formation, ground_radius / FIELD.BRUSH_SEAL_RADIUS, Vector3.UP * 0.047)
	FIELD._set_sigil(formation, 1.0, 0.0, 0.0)
	var arc_ink: ShaderMaterial = SlashArcVfx.ink_material(Color(0.30, 0.60, 0.48))
	arc_ink.set_shader_parameter(&"u_razor_strength", 0.0)
	var wisp_ink: ShaderMaterial = SlashArcVfx.ink_material(FIELD.JADE)
	wisp_ink.set_shader_parameter(&"u_razor_strength", 0.0)
	wisp_ink.set_shader_parameter(&"u_progress", 0.42)
	var camera: Camera3D = effect.get_viewport().get_camera_3d()
	var facing: Basis = camera.global_basis if camera != null else Basis.IDENTITY
	var wisps: Array[MeshInstance3D] = []
	var wisp_origins: Array[Vector3] = []
	for index: int in range(6):
		var theta: float = TAU * index / 6.0
		var sweep: float = deg_to_rad(67.0 + 7.0 * sin(float(index) * 3.12 + 0.85))
		var arc: MeshInstance3D = FIELD._mesh(effect, SlashArcVfx.build_ribbon(
			ground_radius + 0.13, sweep, 0.0, 0.095, true), arc_ink)
		arc.name = "PerimeterBrush%d" % index
		arc.position.y = 0.18
		arc.rotation.y = PI * 0.5 - theta - TAU / 12.0
		var wisp: MeshInstance3D = SlashArcVfx.curved_cut(0.37, 1.45, 0.22, facing,
			PI * 0.44 + 0.20 * cos(theta), wisp_ink)
		effect.add_child(wisp)
		wisp.position += Vector3(cos(theta), 0.0, sin(theta)) * ground_radius + Vector3.UP * 0.23
		wisps.append(wisp)
		wisp_origins.append(wisp.position)
	FIELD._set_ink(arc_ink, 0.0)
	FIELD._set_ink(wisp_ink, 0.0)
	_sample(tween, func(age: float) -> void:
		var alpha: float = _sanctuary_alpha(age)
		FIELD._set_sigil(formation, 1.0, alpha, age)
		arc_ink.set_shader_parameter(&"u_progress", lerpf(0.28, 0.48, alpha))
		FIELD._set_ink(arc_ink, alpha * 0.69)
		FIELD._set_ink(wisp_ink, alpha * 0.41)
		for index: int in range(wisps.size()):
			wisps[index].position.y = wisp_origins[index].y + 0.09 * sin(age * 3.8 + index)
	)


static func _spawn_blades(
		effect: Node3D, tween: Tween, caster: Vector3, boss: Vector3, forward: Vector3, radius: float
) -> void:
	var side: Vector3 = forward.cross(Vector3.UP)
	var guardian_index: int = 0
	for index: int in range(9):
		var striking: bool = index % 3 == 1
		var angle: float = lerpf(-1.31, 1.18, float(index) / 8.0)
		var hover: Vector3 = caster + side * sin(angle) * 2.20 - forward * (0.58 + 0.53 * absf(angle))
		hover.y += 2.53 + cos(angle) * 1.06 + sin(angle) * 0.42
		var guard: Vector3 = _hilt(radius, guardian_index)
		var radial: Vector3 = FIELD._heading(guard)
		var axis: Vector3 = (Vector3.UP + radial * tan(deg_to_rad(GUARDIAN_TILT_DEGREES))).normalized()
		var tip: Vector3 = guard - axis * (1.59 * BLADE_SCALE.y)
		var exit: Vector3 = tip
		var strike_from: Vector3 = hover
		if striking:
			var lane: float = float(index - 4) / 3.0
			var cut: Vector3 = (side * (0.77 if lane != 0.0 else -0.33) - forward * (0.45 + lane * 0.16)).normalized()
			var lane_offset: Vector3 = forward * lane * 0.34
			strike_from = boss + lane_offset - cut * 1.33 + Vector3.UP * (2.2 + lane * 0.27)
			tip = boss + lane_offset + cut * 0.20 + Vector3.UP * (0.61 + lane * 0.13)
			exit = boss + lane_offset + cut * 0.73 + Vector3.UP * 0.09
			axis = (strike_from - exit).normalized()
			_spawn_crack(effect, tween, Vector3(exit.x, boss.y, exit.z) - cut * 0.51, float(index))
		else:
			guardian_index += 1
		var toward_boss: Vector3 = (hover - (boss + Vector3.UP * 0.94)).normalized()
		var sword: MeshInstance3D = SwordArrayVfx.spirit_sword(effect, FIELD.CYAN)
		sword.name = "StrikeBlade%d" % index if striking else "GuardianBlade%d" % index
		sword.hide()
		var initial: Quaternion = Quaternion(Vector3.UP, (Vector3.UP + side * sin(angle) * 0.56).normalized())
		var aiming: Quaternion = Quaternion(Vector3.UP, toward_boss)
		var planted: Quaternion = Quaternion(Vector3.UP, axis)
		var tail_ink: ShaderMaterial = SlashArcVfx.ink_material(FIELD.JADE, true)
		var tail: MeshInstance3D = SlashArcVfx.needle(0.64, 0.09, tail_ink)
		sword.add_child(tail)
		tail.position = Vector3(0.022, 1.94, -0.034)
		tail.rotation.z = 1.28
		var reveal: float = 0.012 + float(index) * 0.006
		var drop: float = DROP_START + float(index % 3) * 0.009
		_sample(tween, func(age: float) -> void:
			var ready: float = smoothstep(reveal, reveal + 0.075, age)
			var turn: float = smoothstep(0.055, DROP_START, age)
			var travel: float = clampf((age - drop) / (IMPACT_TIME - drop), 0.0, 1.0)
			var fade: float = 1.0 - smoothstep(0.47, 0.72, age) if striking else _sanctuary_fade(age)
			if striking:
				var entry: float = smoothstep(drop, drop + 0.04, age)
				sword.position = hover.lerp(strike_from, entry).lerp(tip, pow(travel, 3.5))
				sword.position = sword.position.lerp(exit, smoothstep(IMPACT_TIME, IMPACT_TIME + 0.105, age))
			else:
				sword.position = hover.lerp(tip, travel * travel)
			sword.quaternion = initial.slerp(aiming, turn).slerp(planted, travel * travel)
			sword.scale = BLADE_SCALE * lerpf(0.67, 1.0, ready)
			sword.visible = ready * fade > 0.0
			SwordArrayVfx.set_sword_alpha(sword, ready * fade)
			tail.visible = age < IMPACT_TIME
			FIELD._set_ink(tail_ink, ready * (1.0 - smoothstep(0.21, IMPACT_TIME, age)) * 0.86)
		)


static func _hilt(radius: float, index: int) -> Vector3:
	var angle: float = TAU * index / 6.0
	return Vector3(cos(angle) * radius, HILT_HEIGHT, sin(angle) * radius)


static func _spawn_crosscuts(effect: Node3D, tween: Tween, boss: Vector3) -> void:
	var camera: Camera3D = effect.get_viewport().get_camera_3d()
	var facing: Basis = camera.global_basis if camera != null else Basis.IDENTITY
	var tints: Array[Color] = [Color(0.36, 0.82, 0.70), Color(0.28, 0.62, 0.55)]
	var rolls: Array[float] = [-0.67, 0.79]
	for index: int in range(2):
		var ink: ShaderMaterial = SlashArcVfx.ink_material(tints[index])
		ink.set_shader_parameter(&"u_direction", 1.0 if index == 0 else -1.0)
		ink.set_shader_parameter(&"u_razor_strength", 0.80 if index == 0 else 0.49)
		var cut: MeshInstance3D = SlashArcVfx.curved_cut(
			1.42 - index * 0.21, 2.03 + index * 0.14, 0.22, facing, rolls[index], ink)
		effect.add_child(cut)
		cut.name = "BossBrushCleave%d" % index
		cut.position += boss + Vector3.UP * (1.16 - index * 0.36) + facing.z * (0.78 + index * 0.09)
		cut.hide()
		_sample(tween, func(age: float) -> void:
			var hit: float = age - IMPACT_TIME - 0.011 * index
			var alpha: float = (1.0 - smoothstep(0.10, 0.22, hit)) * smoothstep(-0.012, 0.018, hit)
			cut.visible = hit > -0.012 and alpha > 0.0
			ink.set_shader_parameter(&"u_progress", lerpf(0.13, 0.49, smoothstep(0.0, 0.092, hit)))
			FIELD._set_ink(ink, alpha)
		)


static func _spawn_crack(effect: Node3D, tween: Tween, tip: Vector3, pattern_seed: float) -> void:
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = CRACK_SHADER
	material.set_shader_parameter(&"crack_seed", pattern_seed)
	var decal: MeshInstance3D = FIELD._ground_plane(effect, material, SwordArrayVfx.FRACTURE_RADIUS, tip + Vector3.UP * 0.032)
	decal.name = "SwordCrack"
	_sample(tween, func(age: float) -> void:
		var contact: float = _impact_contact(age)
		material.set_shader_parameter(&"crack_intensity", contact * lerpf(1.0, 0.50, smoothstep(0.42, 0.73, age)))
		material.set_shader_parameter(&"alpha_scale", 1.0 - smoothstep(0.65, 1.12, age))
	)


static func _spawn_impact(effect: Node3D, tween: Tween, boss: Vector3) -> void:
	_spawn_crosscuts(effect, tween, boss)
	var flash: OmniLight3D = FIELD._light(effect, boss + Vector3.UP * 0.41, FIELD.CYAN, 4.8)
	var ink: StandardMaterial3D = SwordArrayVfx.ink_color(Color(0.46, 0.048, 0.085, 0.0))
	var geometry: ArrayMesh = SwordArrayVfx.splinter_mesh(0.10, 0.25)
	_sample(tween, func(age: float) -> void:
		var hit: float = maxf(0.0, age - IMPACT_TIME)
		var contact: float = _impact_contact(age)
		flash.light_energy = contact * 2.3 * (1.0 - smoothstep(0.018, 0.18, hit))
		ink.albedo_color.a = contact * 0.93 * (1.0 - smoothstep(0.11, 0.36, hit))
	)
	for index: int in range(13):
		var shard: MeshInstance3D = FIELD._mesh(effect, geometry, ink)
		shard.hide()
		var angle: float = float(index) * 2.399963
		var radial: Vector3 = Vector3(cos(angle), 0.0, sin(angle))
		var launch: Vector3 = radial * (2.8 + float(index % 5) * 0.70) + Vector3.UP * (1.1 + float(index % 4) * 0.72)
		var origin: Vector3 = boss + radial * 0.27 + Vector3.UP * (0.14 + float(index % 3) * 0.10)
		_sample(tween, func(age: float) -> void:
			var hit: float = maxf(0.0, age - IMPACT_TIME)
			shard.visible = age >= IMPACT_TIME and hit < 0.36
			shard.position = origin + launch * hit - Vector3.UP * 5.0 * hit * hit
			shard.rotation = Vector3(hit * 9.0 + angle, angle - hit * 7.2, hit * 14.0)
		)


static func _sanctuary_fade(age: float) -> float:
	return 1.0 - smoothstep(SANCTUARY_END, END_TIME, age)


static func _sanctuary_alpha(age: float) -> float:
	return smoothstep(IMPACT_TIME - 0.008, IMPACT_TIME + 0.061, age) * _sanctuary_fade(age)


static func _impact_contact(age: float) -> float:
	return lerpf(0.58, 1.0, smoothstep(IMPACT_TIME, IMPACT_TIME + 0.012, age)) if age >= IMPACT_TIME else 0.0


static func _sample(tween: Tween, update: Callable) -> void:
	tween.tween_method(update, 0.0, END_TIME, END_TIME)
