class_name SwordArrayVfx
extends RefCounted

const CRACK_SHADER: Shader = preload("res://shaders/sword_crack_decal.gdshader")
const DROP_TIME: float = 0.10
const FIRST_LANDING: float = 0.16
const LANDING_STAGGER: float = 0.025
const IMPACT_TIME: float = 0.18
const FADE_TIME: float = 0.82
const DURATION: float = 1.15
const BLADE_SCALE: float = 1.32
const FRACTURE_RADIUS: float = 0.58
const CYAN: Color = Color(0.28, 0.94, 1.0)

static var _spirit_sword_mesh: ArrayMesh
static var _spine_ramp: GradientTexture1D


static func spawn_sword_seal_burst(
		parent: Node3D, caster_pos: Vector3, ally_pos: Vector3 = Vector3.INF,
		boss_pos: Vector3 = Vector3.INF, rescuing_ally: bool = false,
		cast_forward: Vector3 = Vector3.FORWARD
) -> Tween:
	var has_boss: bool = boss_pos.is_finite()
	var has_ally: bool = ally_pos.is_finite()
	var rescue: bool = rescuing_ally and has_ally
	var forward: Vector3 = _heading(Vector3.ZERO, cast_forward, Vector3.FORWARD)
	var center: Vector3 = caster_pos + forward * 3.0
	if has_boss:
		center = boss_pos
		forward = _heading(ally_pos if has_ally else caster_pos, boss_pos, forward)
	if rescue:
		center = boss_pos.lerp(ally_pos, 0.70) if has_boss else ally_pos
		if not has_boss:
			forward = _heading(caster_pos, ally_pos, forward)

	var effect: Node3D = Node3D.new()
	effect.name = "SwordArray"
	effect.top_level = true
	parent.add_child(effect)
	effect.global_position = caster_pos

	var tween: Tween = effect.create_tween().set_parallel()
	var local_center: Vector3 = center - caster_pos
	_spawn_cast_glint(effect, tween)
	_spawn_swords(effect, tween, local_center, forward)
	_spawn_impact_flash(effect, tween, local_center)
	if rescue or has_boss:
		_spawn_execution_shards(effect, tween, local_center, forward)
	tween.chain().tween_callback(effect.queue_free)
	return tween


static func _spawn_cast_glint(effect: Node3D, tween: Tween) -> void:
	var material: ShaderMaterial = SlashArcVfx.ink_material(CYAN, true)
	var flare: Node3D = Node3D.new()
	flare.name = "CastGlint"
	flare.position = Vector3.UP * 1.25
	effect.add_child(flare)
	var camera: Camera3D = effect.get_viewport().get_camera_3d()
	if camera != null:
		flare.global_basis = camera.global_basis
	for index: int in range(2):
		var ray: MeshInstance3D = SlashArcVfx.needle(0.82 - index * 0.31, 0.09, material)
		flare.add_child(ray)
		ray.rotation.z = -0.52 + index * 1.58
	flare.hide()
	_animate(tween, func(time: float) -> void:
		var flash: float = smoothstep(0.0, 0.024, time) * (1.0 - smoothstep(0.035, DROP_TIME, time))
		flare.visible = flash > 0.0
		material.set_shader_parameter(&"u_alpha", flash)
	)


static func _spawn_swords(effect: Node3D, tween: Tween, center: Vector3, forward: Vector3) -> void:
	var side: Vector3 = forward.cross(Vector3.UP)
	var yaw: Quaternion = Quaternion(Vector3.UP, atan2(-forward.x, -forward.z))
	var offsets: Array[float] = [0.0, -0.75, 0.75]
	var camera: Camera3D = effect.get_viewport().get_camera_3d()
	var facing: Basis = camera.global_basis if camera != null else Basis.IDENTITY
	for index: int in range(offsets.size()):
		var offset: float = offsets[index]
		var tip: Vector3 = center + side * offset
		var hover_pos: Vector3 = center + side * (offset * 0.75) + Vector3.UP * 2.2
		var drop: float = DROP_TIME + float(index) * LANDING_STAGGER
		var landing: float = FIRST_LANDING + float(index) * LANDING_STAGGER
		var sword: MeshInstance3D = spirit_sword(effect, CYAN)
		set_sword_alpha(sword, 0.0)
		sword.name = "SpiritSword%d" % index
		sword.position = hover_pos
		sword.quaternion = yaw * Quaternion(Vector3.BACK, deg_to_rad(-offset * 16.0))
		sword.scale = Vector3.ONE * BLADE_SCALE
		sword.hide()

		var wind_ink: ShaderMaterial = SlashArcVfx.ink_material(Color(0.28, 0.70, 0.62))
		wind_ink.set_shader_parameter(&"u_razor_strength", 0.04)
		wind_ink.set_shader_parameter(&"u_progress", 0.44)
		var wind: MeshInstance3D = SlashArcVfx.curved_cut(1.10, 1.42, 0.16, facing,
			PI * 0.5 + offset * 0.23, wind_ink)
		wind.name = "FallRibbon%d" % index
		var curl_offset: Vector3 = wind.position
		effect.add_child(wind)
		wind.hide()

		var embedded_tip: Vector3 = tip - Vector3.UP * 0.025
		_animate(tween, func(time: float) -> void:
			var materialize: float = smoothstep(0.012, 0.09, time)
			var travel: float = clampf((time - drop) / (landing - drop), 0.0, 1.0)
			var dissolve: float = _dissolve_progress(time)
			var alpha: float = materialize * (1.0 - dissolve)
			sword.position = hover_pos.lerp(embedded_tip, travel * travel) + Vector3.UP * (0.72 * dissolve)
			sword.scale.y = BLADE_SCALE * lerpf(1.0, 0.65, dissolve)
			sword.visible = alpha > 0.0
			set_sword_alpha(sword, alpha)
			var pull: float = smoothstep(drop, drop + 0.028, time)
			var drift: float = smoothstep(landing, landing + 0.21, time)
			var wind_alpha: float = 0.84 * pull * (1.0 - drift)
			wind.visible = wind_alpha > 0.0
			wind.position = sword.position + curl_offset + Vector3.UP * (1.16 + 0.24 * drift)
			wind.position += facing.x * (0.13 + offset * 0.17) - facing.z * 0.16
			wind.scale = Vector3(0.85, 0.92 + 0.12 * drift, 1.0)
			wind_ink.set_shader_parameter(&"u_alpha", wind_alpha)
		)
		_spawn_sword_impact(effect, tween, tip, landing, float(index))
		_spawn_dissolve_sparks(effect, tween, tip, sword.quaternion, float(index))


static func _spawn_sword_impact(
		effect: Node3D, tween: Tween, tip: Vector3, landing: float, pattern_seed: float
) -> void:
	var crack: ShaderMaterial = ShaderMaterial.new()
	crack.shader = CRACK_SHADER
	crack.set_shader_parameter(&"crack_seed", pattern_seed)
	var decal: MeshInstance3D = _ground_plane(effect, "SwordCrack", tip + Vector3.UP * 0.027, FRACTURE_RADIUS, crack)
	decal.hide()
	_animate(tween, func(time: float) -> void:
		var fade: float = 1.0 - _dissolve_progress(time)
		var contact: float = smoothstep(landing, landing + 0.008, time)
		var heat: float = lerpf(1.0, 0.31, smoothstep(landing + 0.024, landing + 0.26, time))
		decal.visible = contact * fade > 0.0
		crack.set_shader_parameter(&"crack_intensity", contact * heat)
		crack.set_shader_parameter(&"alpha_scale", contact * fade)
	)


static func _spawn_impact_flash(effect: Node3D, tween: Tween, center: Vector3) -> void:
	var light: OmniLight3D = _light(effect, center + Vector3.UP * 0.38, CYAN, 2.6)
	light.name = "ImpactFlash"
	_animate(tween, func(time: float) -> void:
		var flash: float = smoothstep(IMPACT_TIME, IMPACT_TIME + 0.012, time)
		var energy: float = lerpf(2.2, 0.45, smoothstep(0.22, 0.34, time))
		light.light_energy = flash * energy * (1.0 - _dissolve_progress(time))
	)


static func _spawn_execution_shards(effect: Node3D, tween: Tween, center: Vector3, facing: Vector3) -> void:
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = hash(effect.global_position)
	var geometry: ArrayMesh = splinter_mesh(0.09, 0.24)
	var crimson: StandardMaterial3D = ink_color(Color(0.42, 0.055, 0.075, 0.0))
	var ember: StandardMaterial3D = ink_color(Color(0.68, 0.12, 0.09, 0.0))
	_animate(tween, func(time: float) -> void:
		var alpha: float = smoothstep(IMPACT_TIME, 0.21, time) * (1.0 - smoothstep(0.265, 0.41, time))
		crimson.albedo_color.a = alpha * 0.92
		ember.albedo_color.a = alpha * 0.82
	)
	for index: int in range(18):
		var shard: MeshInstance3D = _mesh(effect, geometry, crimson if index % 3 != 0 else ember)
		shard.name = "ExecutionShard%d" % index
		shard.hide()
		var radial: Vector3 = facing.rotated(Vector3.UP, rng.randf_range(-1.12, 1.12))
		var origin: Vector3 = center + radial * rng.randf_range(0.12, 0.56) + Vector3.UP * rng.randf_range(0.16, 0.56)
		var velocity: Vector3 = radial * rng.randf_range(4.2, 7.8) + Vector3.UP * rng.randf_range(1.4, 4.8)
		var amount: float = rng.randf_range(0.63, 1.24)
		var release: float = IMPACT_TIME + rng.randf_range(0.0, 0.022)
		var spin: Vector3 = Vector3(rng.randf_range(-14.0, 14.0), rng.randf_range(-17.0, 17.0), 7.0)
		_animate(tween, func(time: float) -> void:
			var age: float = maxf(time - release, 0.0)
			shard.visible = time >= release and time < 0.41
			shard.position = origin + velocity * age - Vector3.UP * (4.8 * age * age)
			shard.rotation = spin * (age + float(index) * 0.11)
			shard.scale = Vector3.ONE * amount * lerpf(1.0, 0.30, smoothstep(0.07, 0.22, age))
		)


static func _spawn_dissolve_sparks(
		effect: Node3D, tween: Tween, tip: Vector3, orientation: Quaternion, seed: float
) -> void:
	var material: ShaderMaterial = SlashArcVfx.ink_material(CYAN, true)
	for index: int in range(4):
		var spark: MeshInstance3D = SlashArcVfx.needle(0.16, 0.043, material)
		effect.add_child(spark)
		spark.rotation.z = 1.1 + index * 0.22
		spark.name = "DissolveSpark"
		spark.hide()
		var angle: float = float(index) * 2.4 + seed
		var drift: Vector3 = Vector3(cos(angle), 0.0, sin(angle)) * 0.24
		var origin: Vector3 = orientation * (Vector3.UP * (0.24 + float(index) * 0.43) * BLADE_SCALE)
		_animate(tween, func(time: float) -> void:
			var rise: float = _dissolve_progress(time)
			spark.visible = time > FADE_TIME and time < DURATION
			spark.position = tip + origin + (Vector3.UP * 0.66 + drift) * rise
			spark.scale = Vector3.ONE * lerpf(1.0, 0.14, rise)
		)
	_animate(tween, func(time: float) -> void:
		material.set_shader_parameter(&"u_alpha",
			0.78 * smoothstep(FADE_TIME, FADE_TIME + 0.045, time) * (1.0 - _dissolve_progress(time)))
	)


static func spirit_sword(parent: Node3D, spine_tint: Color) -> MeshInstance3D:
	if _spirit_sword_mesh == null:
		_spirit_sword_mesh = _build_spirit_sword_mesh()
		var gradient: Gradient = Gradient.new()
		gradient.offsets = PackedFloat32Array([0.0, 0.23, 0.42, 0.50, 0.58, 0.77, 1.0])
		gradient.colors = PackedColorArray([
			Color.BLACK, Color(0.012, 0.012, 0.012), Color(0.19, 0.19, 0.19), Color(0.40, 0.40, 0.40),
			Color(0.19, 0.19, 0.19), Color(0.012, 0.012, 0.012), Color.BLACK,
		])
		_spine_ramp = GradientTexture1D.new()
		_spine_ramp.gradient = gradient
	var sword: MeshInstance3D = _mesh(parent, _spirit_sword_mesh)
	var blade: StandardMaterial3D = _spirit_material(Color(0.07, 0.15, 0.19), 0.82, 0.24)
	blade.emission_enabled = true
	blade.emission = spine_tint.lerp(CYAN, 0.65)
	blade.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
	blade.emission_energy_multiplier = 0.65
	blade.emission_texture = _spine_ramp
	var bronze: StandardMaterial3D = _spirit_material(Color(0.34, 0.24, 0.12), 0.86, 0.32)
	sword.set_surface_override_material(0, blade)
	sword.set_surface_override_material(1, bronze)
	return sword


static func set_sword_alpha(sword: MeshInstance3D, alpha: float) -> void:
	for index: int in range(sword.mesh.get_surface_count()):
		var material: StandardMaterial3D = sword.get_surface_override_material(index) as StandardMaterial3D
		material.albedo_color.a = alpha


static func splinter_mesh(width: float, height: float) -> ArrayMesh:
	var surface: SurfaceTool = SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	surface.add_vertex(Vector3(-width * 0.47, -height * 0.45, 0.0))
	surface.add_vertex(Vector3(-width * 0.26, height * 0.30, 0.0))
	surface.add_vertex(Vector3(width * 0.52, -height * 0.11, width * 0.20))
	surface.add_vertex(Vector3(width * 0.21, height * 0.54, 0.0))
	return surface.commit()


static func _build_spirit_sword_mesh() -> ArrayMesh:
	var blade_profile: PackedVector3Array = PackedVector3Array([
		Vector3(0.0, 0.0, 0.0), Vector3(0.035, 0.34, 0.012), Vector3(0.045, 1.36, 0.017),
		Vector3(0.052, 1.53, 0.018), Vector3(0.034, 1.58, 0.015), Vector3(0.0, 1.60, 0.0),
	])
	var surface: SurfaceTool = SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	_add_profile(surface, blade_profile, 4)
	surface.generate_normals()
	var sword: ArrayMesh = surface.commit()

	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	# A tapered, collared grip and a faceted lotus pommel along the blade axis.
	_add_profile(surface, PackedVector3Array([
		Vector3(0.0, 1.59, 0.0), Vector3(0.030, 1.62, 0.025), Vector3(0.020, 1.65, 0.017),
		Vector3(0.022, 1.75, 0.018), Vector3(0.030, 1.78, 0.025), Vector3(0.0, 1.80, 0.0),
	]), 10)
	_add_profile(surface, PackedVector3Array([
		Vector3(0.0, 1.77, 0.0), Vector3(0.027, 1.788, 0.024), Vector3(0.044, 1.809, 0.032),
		Vector3(0.027, 1.83, 0.020), Vector3(0.0, 1.85, 0.0),
	]), 8)

	# Cross sections perpendicular to the length of the flared cloud guard.
	var guard_profile: PackedVector3Array = PackedVector3Array([
		Vector3(0.0, -0.17, 0.0), Vector3(0.020, -0.14, 0.018), Vector3(0.021, -0.103, 0.022),
		Vector3(0.013, -0.066, 0.022), Vector3(0.025, 0.0, 0.034), Vector3(0.013, 0.066, 0.022),
		Vector3(0.021, 0.103, 0.022), Vector3(0.020, 0.14, 0.018), Vector3(0.0, 0.17, 0.0),
	])
	var sections: Array[PackedVector3Array] = []
	var guard_basis: Basis = Basis(Vector3.BACK, -PI * 0.5)
	for section: Vector3 in guard_profile:
		var outer: float = absf(section.y) / 0.17
		var curl: float = -sin(outer * PI) * 0.036 + outer * outer * 0.025
		var center: Vector3 = Vector3(section.y, 1.59 + curl, 0.0)
		sections.append(_profile_ring(center, Vector2(section.x, section.z), 8, guard_basis))
	_add_loft(surface, sections)
	surface.generate_normals()
	surface.commit(sword)

	return sword


static func _add_profile(surface: SurfaceTool, profile: PackedVector3Array, sides: int) -> void:
	var sections: Array[PackedVector3Array] = []
	for section: Vector3 in profile:
		sections.append(_profile_ring(Vector3.UP * section.y, Vector2(section.x, section.z), sides, Basis.IDENTITY))
	_add_loft(surface, sections)


static func _profile_ring(center: Vector3, radii: Vector2, sides: int, basis: Basis) -> PackedVector3Array:
	if radii.is_zero_approx():
		return PackedVector3Array([center])
	var ring: PackedVector3Array = PackedVector3Array()
	for side: int in range(sides):
		var angle: float = TAU * float(side) / float(sides)
		ring.append(center + basis * Vector3(cos(angle) * radii.x, 0.0, sin(angle) * radii.y))
	return ring


static func _add_loft(surface: SurfaceTool, sections: Array[PackedVector3Array]) -> void:
	for index: int in range(sections.size() - 1):
		var lower: PackedVector3Array = sections[index]
		var upper: PackedVector3Array = sections[index + 1]
		var sides: int = maxi(lower.size(), upper.size())
		for side: int in range(sides):
			var next: int = (side + 1) % sides
			if upper.size() > 1:
				_triangle(surface, lower[side % lower.size()], upper[next], upper[side])
			if lower.size() > 1:
				_triangle(surface, lower[side], lower[next], upper[next % upper.size()])


static func _triangle(surface: SurfaceTool, a: Vector3, b: Vector3, c: Vector3) -> void:
	surface.set_smooth_group(-1)
	for point: Vector3 in [a, b, c]:
		surface.set_uv(Vector2(clampf(0.5 + point.x / 0.104, 0.0, 1.0), point.y / 1.6))
		surface.add_vertex(point)


static func _ground_plane(
		parent: Node3D, label: String, pos: Vector3, radius: float, material: ShaderMaterial
) -> MeshInstance3D:
	var plane: PlaneMesh = PlaneMesh.new()
	plane.size = Vector2.ONE * radius * 2.0
	var instance: MeshInstance3D = _mesh(parent, plane, material)
	instance.name = label
	instance.position = pos
	return instance


static func _mesh(parent: Node3D, geometry: Mesh, material: Material = null) -> MeshInstance3D:
	var instance: MeshInstance3D = MeshInstance3D.new()
	instance.mesh = geometry
	instance.material_override = material
	instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(instance)
	return instance


static func _light(parent: Node3D, pos: Vector3, tint: Color, reach: float) -> OmniLight3D:
	var light: OmniLight3D = OmniLight3D.new()
	light.position = pos
	light.light_color = tint
	light.light_energy = 0.0
	light.omni_range = reach
	light.omni_attenuation = 1.7
	parent.add_child(light)
	return light


static func _spirit_material(tint: Color, metalness: float, roughness: float) -> StandardMaterial3D:
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
	material.albedo_color = tint
	material.metallic = metalness
	material.roughness = roughness
	return material


static func ink_color(tint: Color) -> StandardMaterial3D:
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	material.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	material.albedo_color = tint
	return material


static func _heading(origin: Vector3, target: Vector3, fallback: Vector3) -> Vector3:
	var direction: Vector3 = target - origin
	direction.y = 0.0
	return fallback if direction.is_zero_approx() else direction.normalized()


static func _dissolve_progress(time: float) -> float:
	return smoothstep(FADE_TIME, DURATION, time)


static func _animate(tween: Tween, update: Callable) -> void:
	# Sample every track at the same age, including the first manual custom_step().
	tween.tween_method(update, 0.0, DURATION, DURATION)
