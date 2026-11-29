class_name SlashArcVfx
extends Node3D

const SHADER: Shader = preload("res://shaders/sword_slash.gdshader")
const SEGMENTS: int = 32
const LIFETIME: float = 0.24

var _material: ShaderMaterial
var _light: OmniLight3D
var _elapsed: float = 0.0
var _peak_energy: float


func build(step: Dictionary) -> void:
	var tint: Color = step["color"]
	var sweep: float = deg_to_rad(float(step["arc_sweep_deg"]))
	var tilt: float = deg_to_rad(float(step["arc_tilt_deg"]))
	var attack_range: float = float(step["range"])
	var heavy: bool = int(step["damage"]) >= 40
	_peak_energy = 4.5 if heavy else 2.7

	_material = ShaderMaterial.new()
	_material.shader = SHADER
	_material.set_shader_parameter(&"u_color_core", tint)
	_material.set_shader_parameter(&"u_color_edge", tint.lerp(Color.WHITE, 0.82))
	_material.set_shader_parameter(&"u_direction", float(step["arc_dir"]))
	var ribbon: MeshInstance3D = MeshInstance3D.new()
	ribbon.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ribbon.mesh = _build_ribbon(attack_range * 0.92, sweep, tilt)
	ribbon.material_override = _material
	add_child(ribbon)

	_light = OmniLight3D.new()
	_light.light_color = tint
	_light.omni_range = 8.5 if heavy else 6.0
	_light.omni_attenuation = 1.5
	_light.position = Vector3(0.0, 0.0, attack_range * 0.56)
	add_child(_light)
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


func _build_ribbon(radius: float, sweep: float, tilt: float) -> ArrayMesh:
	var vertices: PackedVector3Array = PackedVector3Array()
	var uvs: PackedVector2Array = PackedVector2Array()
	var indices: PackedInt32Array = PackedInt32Array()
	for index: int in range(SEGMENTS + 1):
		var progress: float = float(index) / float(SEGMENTS)
		var theta: float = (progress - 0.5) * sweep
		var width: float = lerpf(0.025, radius * 0.29, pow(sin(progress * PI), 0.63))
		var outer: float = radius * (0.81 + 0.19 * sin(progress * PI))
		for side: int in range(2):
			var distance: float = outer - width if side == 0 else outer
			var point: Vector3 = Vector3(
				sin(theta) * distance, 0.19 * sin(progress * PI) - 0.11 * side,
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
