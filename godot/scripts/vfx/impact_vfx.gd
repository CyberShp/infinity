class_name ImpactVfx
extends RefCounted

const SWORD_SEAL: GDScript = preload("res://scripts/vfx/sword_array_vfx.gd")
const GOLD: Color = Color(1.0, 0.79, 0.37)
const FLOATING_TEXT_STACKS: StringName = &"_floating_text_stacks"
const TEXT_STACK_WINDOW_MS: int = 180
const TEXT_STACK_RADIUS: float = 0.55
const TEXT_STACK_HEIGHT: float = 0.44


static func spawn_hit_sparks(
		parent: Node3D, pos: Vector3, hit_dir: Vector3, color: Color, heavy: bool
) -> Tween:
	var effect: Node3D = _effect_at(parent, pos)
	var duration: float = 0.29 if heavy else 0.20
	var tween: Tween = effect.create_tween().set_parallel()
	_sparks(effect, tween, hit_dir, color, 14 if heavy else 8, 1.3 if heavy else 0.86, duration)
	_star(effect, tween, color, 0.86 if heavy else 0.54)
	_burst_light(effect, tween, color, 1.6 if heavy else 0.9, duration)
	tween.chain().tween_callback(effect.queue_free)
	return tween


static func spawn_parry_burst(parent: Node3D, pos: Vector3) -> Tween:
	var effect: Node3D = _effect_at(parent, pos)
	var tween: Tween = effect.create_tween().set_parallel()
	_sparks(effect, tween, Vector3.UP * 0.5, GOLD, 16, 1.65, 0.32)
	_star(effect, tween, GOLD, 1.28)
	_burst_light(effect, tween, GOLD, 2.2, 0.22)
	tween.chain().tween_callback(effect.queue_free)
	return tween


static func spawn_dash_afterimage(parent: Node3D, pos: Vector3, yaw: float, color: Color) -> void:
	var effect: Node3D = _effect_at(parent, pos)
	effect.rotation.y = yaw
	var material: ShaderMaterial = SlashArcVfx.ink_material(color, true)
	material.set_shader_parameter(&"u_tapered_quad", true)
	var tween: Tween = effect.create_tween().set_parallel()
	var heights: Array[float] = [0.25, 0.68, 1.08]
	for index: int in range(heights.size()):
		var strip: QuadMesh = QuadMesh.new()
		strip.size = Vector2(1.55 - index * 0.21, 0.093 - index * 0.013)
		var streak: MeshInstance3D = _mesh(effect, strip, material)
		streak.position = Vector3((index - 1) * 0.17, heights[index], -0.49 - index * 0.12)
		streak.rotation.y = PI * 0.5
		streak.rotation.x = 0.28 + index * 0.20
		tween.tween_property(streak, "position:z", streak.position.z - 0.81, 0.20)
	tween.tween_method(func(alpha: float) -> void: material.set_shader_parameter(&"u_alpha", alpha), 0.94, 0.0, 0.20)
	tween.chain().tween_callback(effect.queue_free)


static func spawn_sword_seal_burst(
		parent: Node3D, caster_pos: Vector3, ally_pos: Vector3 = Vector3.INF,
		boss_pos: Vector3 = Vector3.INF, rescuing_ally: bool = false
) -> Tween:
	return SWORD_SEAL.spawn_sword_seal_burst(parent, caster_pos, ally_pos, boss_pos, rescuing_ally)


static func spawn_pillar_dust(parent: Node3D, pos: Vector3) -> void:
	var effect: Node3D = _effect_at(parent, pos)
	var tween: Tween = effect.create_tween().set_parallel()
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_color = Color(0.47, 0.43, 0.38, 0.47)
	material.roughness = 1.0
	var puff_mesh: ArrayMesh = SwordArrayVfx.splinter_mesh(0.54, 0.79)
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.randomize()
	for index: int in range(14):
		var puff: MeshInstance3D = _mesh(effect, puff_mesh, material)
		var theta: float = float(index) / 14.0 * TAU
		var drift: Vector3 = Vector3(cos(theta), rng.randf_range(0.25, 0.8), sin(theta))
		puff.rotation = Vector3(theta * 2.4, theta, -theta * 1.6)
		puff.scale = Vector3.ONE * rng.randf_range(0.18, 0.38)
		tween.tween_property(puff, "position", drift * rng.randf_range(0.5, 1.4), 0.56
		).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tween.tween_property(puff, "scale", puff.scale * 1.7, 0.56)
	tween.tween_property(material, "albedo_color:a", 0.0, 0.56)
	tween.chain().tween_callback(effect.queue_free)


static func spawn_floating_text(
		parent: Node3D, pos: Vector3, text: String, color: Color, scale_mult: float = 1.0
) -> void:
	pos.y += _floating_text_offset(parent, Vector2(pos.x, pos.z))
	var label: Label3D = Label3D.new()
	label.text = text
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.no_depth_test = true
	label.font_size = 54
	label.outline_size = 10
	label.modulate = color
	label.outline_modulate = Color(0.024, 0.033, 0.044, 0.96)
	label.pixel_size = 0.005 * scale_mult
	label.scale = Vector3.ONE * 0.60
	parent.add_child(label)
	label.global_position = pos
	var tween: Tween = label.create_tween().set_parallel()
	tween.tween_property(label, "scale", Vector3.ONE, 0.20).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.tween_property(label, "global_position", pos + Vector3.UP * 0.94, 0.76
	).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tween.tween_property(label, "modulate:a", 0.0, 0.39).set_delay(0.37)
	tween.tween_property(label, "outline_modulate:a", 0.0, 0.39).set_delay(0.37)
	tween.chain().tween_callback(label.queue_free)


static func _floating_text_offset(parent: Node3D, point: Vector2) -> float:
	var now: int = Time.get_ticks_msec()
	var stacks: Array[Dictionary] = []
	stacks.assign(parent.get_meta(FLOATING_TEXT_STACKS, []))
	var closest: Dictionary = {}
	var distance_limit: float = TEXT_STACK_RADIUS * TEXT_STACK_RADIUS
	for index: int in range(stacks.size() - 1, -1, -1):
		var stack: Dictionary = stacks[index]
		if now - int(stack["last_ms"]) > TEXT_STACK_WINDOW_MS:
			stacks.remove_at(index)
			continue
		var anchor: Vector2 = stack["point"]
		var distance: float = anchor.distance_squared_to(point)
		if distance <= distance_limit:
			closest = stack
			distance_limit = distance
	if closest.is_empty():
		closest = {"point": point, "stack_count": 0, "last_ms": now}
		stacks.append(closest)
	else:
		closest["stack_count"] = int(closest["stack_count"]) + 1
		closest["last_ms"] = now
	parent.set_meta(FLOATING_TEXT_STACKS, stacks)
	return TEXT_STACK_HEIGHT * int(closest["stack_count"])


static func _sparks(
		effect: Node3D, tween: Tween, direction: Vector3, tint: Color,
		count: int, distance: float, duration: float
) -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = hash(effect.global_position)
	var material: ShaderMaterial = SlashArcVfx.ink_material(tint, true)
	var camera: Camera3D = effect.get_viewport().get_camera_3d()
	for index: int in range(count):
		var spark: MeshInstance3D = SlashArcVfx.needle(
			rng.randf_range(0.10, 0.26), rng.randf_range(0.026, 0.067), material)
		effect.add_child(spark)
		var axis: Vector3 = (direction.normalized() * 0.62 + Vector3(
			rng.randf_range(-1.0, 1.0), rng.randf_range(-0.42, 0.95), rng.randf_range(-1.0, 1.0)
		)).normalized()
		spark.position = axis * (0.09 + float(index % 4) * 0.038)
		if camera != null:
			var axes: Basis = camera.global_basis
			spark.global_basis = axes.rotated(axes.z, atan2(axis.dot(axes.y), axis.dot(axes.x)))
		tween.tween_property(spark, "position", axis * distance * rng.randf_range(0.43, 1.45), duration
		).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tween.tween_property(spark, "scale", Vector3.ONE * 0.16, duration)
	tween.tween_method(func(alpha: float) -> void: material.set_shader_parameter(&"u_alpha", alpha),
		1.0, 0.0, duration * 0.77).set_delay(duration * 0.23)


static func _star(effect: Node3D, tween: Tween, tint: Color, size: float) -> void:
	var material: ShaderMaterial = SlashArcVfx.ink_material(tint, true)
	var camera: Camera3D = effect.get_viewport().get_camera_3d()
	for index: int in range(2):
		var ray: MeshInstance3D = SlashArcVfx.needle(size * (1.0 - index * 0.34), size * 0.115, material)
		effect.add_child(ray)
		var axes: Basis = camera.global_basis if camera != null else Basis.IDENTITY
		ray.global_basis = axes.rotated(axes.z, -0.68 + float(index) * 1.73)
		tween.tween_property(ray, "scale", Vector3.ONE * 0.55, 0.16)
	tween.tween_method(func(alpha: float) -> void: material.set_shader_parameter(&"u_alpha", alpha), 1.0, 0.0, 0.16)


static func _burst_light(effect: Node3D, tween: Tween, color: Color, energy: float, time: float) -> void:
	var light: OmniLight3D = OmniLight3D.new()
	light.light_color = color
	light.light_energy = energy
	light.omni_range = 7.0
	effect.add_child(light)
	tween.tween_property(light, "light_energy", 0.0, time).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


static func _mesh(parent: Node3D, geometry: Mesh, material: Material) -> MeshInstance3D:
	var visual: MeshInstance3D = MeshInstance3D.new()
	visual.mesh = geometry
	visual.material_override = material
	visual.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(visual)
	return visual


static func _effect_at(parent: Node3D, pos: Vector3) -> Node3D:
	var effect: Node3D = Node3D.new()
	parent.add_child(effect)
	effect.global_position = pos
	return effect
