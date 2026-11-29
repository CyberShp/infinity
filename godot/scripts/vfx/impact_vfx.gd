class_name ImpactVfx
extends RefCounted

const SWORD_SEAL: GDScript = preload("res://scripts/vfx/sword_array_vfx.gd")
const GOLD: Color = Color(1.0, 0.79, 0.37)


static func spawn_hit_sparks(
		parent: Node3D, pos: Vector3, hit_dir: Vector3, color: Color, heavy: bool
) -> Tween:
	var effect: Node3D = _effect_at(parent, pos)
	var duration: float = 0.29 if heavy else 0.20
	var tween: Tween = effect.create_tween().set_parallel()
	_sparks(effect, tween, hit_dir, color, 23 if heavy else 13, 1.3 if heavy else 0.86, duration)
	_star(effect, tween, color, 0.86 if heavy else 0.54)
	_burst_light(effect, tween, color, 5.4 if heavy else 3.5, duration)
	tween.chain().tween_callback(effect.queue_free)
	return tween


static func spawn_parry_burst(parent: Node3D, pos: Vector3) -> Tween:
	var effect: Node3D = _effect_at(parent, pos)
	var tween: Tween = effect.create_tween().set_parallel()
	var torus: TorusMesh = TorusMesh.new()
	torus.inner_radius = 0.88
	torus.outer_radius = 0.92
	torus.rings = 48
	torus.ring_segments = 8
	for index: int in range(2):
		var material: StandardMaterial3D = _glow(GOLD.lerp(Color.WHITE, 0.28 * index), 2.2)
		var ring: MeshInstance3D = _mesh(effect, torus, material)
		ring.scale = Vector3(0.34, 0.64, 0.34)
		ring.rotation.x = 0.21 * index
		ring.position.y = -0.26 * index
		tween.tween_property(ring, "scale", Vector3(3.15 - index * 0.68, 0.52, 3.15 - index * 0.68), 0.43
		).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tween.tween_property(material, "albedo_color:a", 0.0, 0.43).set_delay(0.06 * index)
	_sparks(effect, tween, Vector3.UP * 0.5, GOLD, 36, 2.5, 0.37)
	_star(effect, tween, GOLD, 1.16)
	_burst_light(effect, tween, GOLD, 8.4, 0.39)
	tween.chain().tween_callback(effect.queue_free)
	return tween


static func spawn_dash_afterimage(parent: Node3D, pos: Vector3, yaw: float, color: Color) -> void:
	var effect: Node3D = _effect_at(parent, pos)
	effect.rotation.y = yaw
	var prism: PrismMesh = PrismMesh.new()
	prism.size = Vector3(0.58, 1.5, 0.52)
	var material: StandardMaterial3D = _glow(color, 0.6)
	material.albedo_color.a = 0.28
	var figure: MeshInstance3D = _mesh(effect, prism, material)
	figure.position.y = 0.77
	figure.rotation.z = -0.17
	var tween: Tween = effect.create_tween().set_parallel()
	tween.tween_property(material, "albedo_color:a", 0.0, 0.24)
	tween.tween_property(effect, "scale", Vector3(0.62, 1.17, 0.62), 0.24)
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
	var puff_mesh: SphereMesh = SphereMesh.new()
	puff_mesh.radial_segments = 8
	puff_mesh.rings = 4
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.randomize()
	for index: int in range(14):
		var puff: MeshInstance3D = _mesh(effect, puff_mesh, material)
		var theta: float = float(index) / 14.0 * TAU
		var drift: Vector3 = Vector3(cos(theta), rng.randf_range(0.25, 0.8), sin(theta))
		puff.scale = Vector3.ONE * rng.randf_range(0.18, 0.38)
		tween.tween_property(puff, "position", drift * rng.randf_range(0.5, 1.4), 0.56
		).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tween.tween_property(puff, "scale", puff.scale * 1.7, 0.56)
	tween.tween_property(material, "albedo_color:a", 0.0, 0.56)
	tween.chain().tween_callback(effect.queue_free)


static func spawn_floating_text(
		parent: Node3D, pos: Vector3, text: String, color: Color, scale_mult: float = 1.0
) -> void:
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


static func _sparks(
		effect: Node3D, tween: Tween, direction: Vector3, tint: Color,
		count: int, distance: float, duration: float
) -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = hash(effect.global_position)
	var shard: BoxMesh = BoxMesh.new()
	shard.size = Vector3(0.020, 0.020, 0.34)
	var material: StandardMaterial3D = _glow(tint, 2.9)
	for index: int in range(count):
		var spark: MeshInstance3D = _mesh(effect, shard, material)
		var axis: Vector3 = (direction.normalized() * 0.62 + Vector3(
			rng.randf_range(-1.0, 1.0), rng.randf_range(-0.42, 0.95), rng.randf_range(-1.0, 1.0)
		)).normalized()
		spark.position = axis * (0.04 + float(index % 4) * 0.032)
		spark.basis = Basis.looking_at(axis, Vector3.UP if absf(axis.y) < 0.99 else Vector3.RIGHT)
		spark.scale = Vector3.ONE * rng.randf_range(0.50, 1.45)
		tween.tween_property(spark, "position", axis * distance * rng.randf_range(0.43, 1.45), duration
		).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		tween.tween_property(spark, "scale", Vector3.ONE * 0.16, duration)
	tween.tween_property(material, "albedo_color:a", 0.0, duration * 0.77).set_delay(duration * 0.23)


static func _star(effect: Node3D, tween: Tween, tint: Color, size: float) -> void:
	var star_mesh: QuadMesh = QuadMesh.new()
	star_mesh.size = Vector2(size, size * 0.19)
	var gradient: Gradient = Gradient.new()
	gradient.offsets = PackedFloat32Array([0.0, 0.3, 1.0])
	gradient.colors = PackedColorArray([Color.WHITE, Color(1, 1, 1, 0.82), Color(1, 1, 1, 0)])
	var texture: GradientTexture2D = GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(0.5, 0.5)
	texture.fill_to = Vector2(1.0, 0.5)
	var material: StandardMaterial3D = _glow(tint.lerp(Color.WHITE, 0.72), 2.1)
	material.albedo_texture = texture
	for index: int in range(2):
		var pivot: Node3D = Node3D.new()
		effect.add_child(pivot)
		var camera: Camera3D = effect.get_viewport().get_camera_3d()
		if camera != null:
			pivot.look_at(camera.global_position)
		var ray: MeshInstance3D = _mesh(pivot, star_mesh, material)
		ray.rotation.z = -0.54 + float(index) * PI * 0.5
		tween.tween_property(ray, "scale", Vector3.ONE * 0.55, 0.16)
	tween.tween_property(material, "albedo_color:a", 0.0, 0.16)


static func _burst_light(effect: Node3D, tween: Tween, color: Color, energy: float, time: float) -> void:
	var light: OmniLight3D = OmniLight3D.new()
	light.light_color = color
	light.light_energy = energy
	light.omni_range = 7.0
	effect.add_child(light)
	tween.tween_property(light, "light_energy", 0.0, time).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


static func _glow(tint: Color, energy: float) -> StandardMaterial3D:
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	material.albedo_color = Color(tint.r * energy, tint.g * energy, tint.b * energy, tint.a)
	return material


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
