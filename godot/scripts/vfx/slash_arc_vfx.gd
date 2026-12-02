class_name SlashArcVfx
extends Node3D

const SHADER: Shader = preload("res://shaders/sword_slash.gdshader")
const SEGMENTS: int = 48
const LIFETIME: float = 0.24

var _material: ShaderMaterial
var _light: OmniLight3D
var _elapsed: float = 0.0
var _peak_energy: float
var _spark_material: ShaderMaterial
var _sparks: Array[MeshInstance3D] = []
var _spark_origins: Array[Vector3] = []
var _spark_tangents: Array[Vector3] = []


func build(step: Dictionary) -> void:
	var tint: Color = step["color"]
	var sweep: float = deg_to_rad(float(step["arc_sweep_deg"]))
	var tilt: float = deg_to_rad(float(step["arc_tilt_deg"]))
	var attack_range: float = float(step["range"])
	var heavy: bool = int(step["damage"]) >= 40
	_peak_energy = 1.8 if heavy else 1.0

	var pigment: Color = tint.lerp(Color(0.16, 0.74, 0.55), 0.50) if tint.b > tint.r else tint
	_material = ink_material(pigment)
	_material.set_shader_parameter(&"u_direction", float(step["arc_dir"]))
	var ribbon: MeshInstance3D = MeshInstance3D.new()
	ribbon.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ribbon.mesh = build_ribbon(attack_range * 0.92, sweep, tilt)
	ribbon.material_override = _material
	add_child(ribbon)

	_light = OmniLight3D.new()
	_light.light_color = tint
	_light.omni_range = 8.5 if heavy else 6.0
	_light.omni_attenuation = 1.5
	_light.position = Vector3(0.0, 0.0, attack_range * 0.56)
	add_child(_light)
	_spark_material = ink_material(tint, true)
	var direction: float = float(step["arc_dir"])
	for index: int in range(5):
		var angle: float = (float(index) - 2.0) * sweep * 0.105 * direction
		var origin: Vector3 = Vector3(sin(angle), 0.12, cos(angle)) * attack_range * 0.92
		var tangent: Vector3 = Vector3(cos(angle) * direction, 0.18 + index * 0.11, -sin(angle) * direction)
		var spark: MeshInstance3D = needle(0.11 + index * 0.027, 0.046 + index * 0.005, _spark_material)
		add_child(spark)
		_sparks.append(spark)
		_spark_origins.append(origin.rotated(Vector3.BACK, tilt))
		_spark_tangents.append(tangent.rotated(Vector3.BACK, tilt))
	_update_effect(0.0)


func hold_for_capture(progress: float) -> void:
	set_process(false)
	_update_effect(progress)


func _process(delta: float) -> void:
	_elapsed += delta
	if _elapsed >= LIFETIME:
		queue_free()
		return
	_update_effect(_elapsed / LIFETIME)


func _update_effect(progress: float) -> void:
	var fade: float = 1.0 - smoothstep(0.53, 1.0, progress)
	_material.set_shader_parameter(&"u_progress", progress)
	_material.set_shader_parameter(&"u_alpha", fade)
	_light.light_energy = _peak_energy * (1.0 - progress) * fade

	_spark_material.set_shader_parameter(&"u_alpha", fade)
	var camera: Camera3D = get_viewport().get_camera_3d() if is_inside_tree() else null
	for index: int in range(_sparks.size()):
		var spark: MeshInstance3D = _sparks[index]
		var travel: float = clampf((progress - 0.13 - index * 0.018) * 1.35, 0.0, 1.0)
		spark.visible = travel > 0.0
		spark.position = _spark_origins[index] + _spark_tangents[index] * travel * (0.43 + index * 0.12)
		if camera != null:
			spark.global_basis = camera.global_basis.rotated(camera.global_basis.z, 0.38 + index * 0.17)
		spark.scale = Vector3.ONE * lerpf(0.94, 0.32, travel)


static func ink_material(tint: Color, stroke: bool = false) -> ShaderMaterial:
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = SHADER
	material.set_shader_parameter(&"u_color_core", tint)
	material.set_shader_parameter(&"u_color_edge", tint.lerp(Color.WHITE, 0.82))
	material.set_shader_parameter(&"u_stroke", stroke)
	return material


static func needle(length: float, width: float, material: Material) -> MeshInstance3D:
	var surface: SurfaceTool = SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for index: int in range(3):
		var t: float = float(index) * 0.5
		var half_width: float = width * (0.5 if index == 1 else 0.002)
		var x: float = length * (0.36 if index == 1 else t) - length * 0.5
		for side: int in range(2):
			surface.set_uv(Vector2(t, float(side)))
			surface.add_vertex(Vector3(x, (2 * side - 1) * half_width, 0.0))
	var shard: MeshInstance3D = MeshInstance3D.new()
	shard.mesh = surface.commit()
	shard.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	shard.material_override = material
	return shard


static func curved_cut(
		radius: float, sweep: float, width_ratio: float, facing: Basis, roll: float, material: ShaderMaterial
) -> MeshInstance3D:
	var cut: MeshInstance3D = MeshInstance3D.new()
	cut.mesh = build_ribbon(radius, sweep, 0.0, width_ratio)
	cut.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	cut.material_override = material
	cut.basis = facing * Basis(Vector3.BACK, roll) * Basis(Vector3.RIGHT, -PI * 0.5)
	cut.position = cut.basis * Vector3(0.0, 0.0, -radius * 0.85)
	return cut


static func build_ribbon(
		radius: float, sweep: float, tilt: float, width_ratio: float = 0.22, flat: bool = false
) -> ArrayMesh:
	var vertices: PackedVector3Array = PackedVector3Array()
	var uvs: PackedVector2Array = PackedVector2Array()
	var indices: PackedInt32Array = PackedInt32Array()
	for index: int in range(SEGMENTS + 1):
		var progress: float = float(index) / float(SEGMENTS)
		var theta: float = (progress - 0.5) * sweep
		var pressure: float = pow(sin(progress * PI), 0.78) * (0.86 + 0.22 * progress)
		var width: float = radius * width_ratio * lerpf(0.018, 1.0, pressure)
		var outer: float = radius if flat else radius * (0.82 + 0.18 * sin(progress * PI) + 0.035 * sin(TAU * progress))
		for side: int in range(2):
			var distance: float = outer - width if side == 0 else outer
			var point: Vector3 = Vector3(
				sin(theta) * distance, 0.0 if flat else sin(progress * PI) * (0.19 - 0.11 * side),
				cos(theta) * distance
			)
			vertices.append(point.rotated(Vector3.BACK, tilt))
			uvs.append(Vector2(progress, float(side)))
		if index < SEGMENTS:
			var base: int = index * 2
			indices.append_array(PackedInt32Array([base, base + 2, base + 1, base + 1, base + 2, base + 3]))
	var surface: Array = []
	surface.resize(Mesh.ARRAY_MAX)
	surface[Mesh.ARRAY_VERTEX] = vertices
	surface[Mesh.ARRAY_TEX_UV] = uvs
	surface[Mesh.ARRAY_INDEX] = indices
	var mesh: ArrayMesh = ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, surface)
	return mesh
