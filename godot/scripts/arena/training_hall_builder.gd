class_name TrainingHallBuilder
extends Node3D

enum WallFinish { GLAZED_TILE, TRACK_TUNNEL, FORMED_CONCRETE, RUSTED_STEEL, HAZARD_STEEL }

const WIDTH: float = 36.0
const DEPTH: float = 14.0
const TRACK_Z: float = 8.55
const TRACKBED_Y: float = -1.15
const TRACK_BASE_Y: float = -1.40
const COLUMN_Z: float = -3.75
const PORTAL_WIDTH: float = 4.10
const PORTAL_HEIGHT: float = 4.60
const PORTAL_DEPTH: float = 2.40
const ASSET_DIR: String = "res://assets/b2_props/active/"
const FLOOR_SHADER: Shader = preload("res://shaders/station_floor_pbr.gdshader")
const WALL_SHADER: Shader = preload("res://shaders/station_wall_pbr.gdshader")

var _concrete: StandardMaterial3D
var _steel: StandardMaterial3D
var _inset: StandardMaterial3D
var _formed_concrete: ShaderMaterial
var _cutaways: Dictionary[Node3D, AABB] = {}
var _occluded: Dictionary[Node3D, bool] = {}
var _signs: Dictionary[Node3D, AABB] = {}
var _hud_hidden: Dictionary[Node3D, bool] = {}
var _raw_assets: Dictionary[String, Node3D] = {}
var _ad_light: OmniLight3D
var _ballast_light: SpotLight3D
var _ballast_tube: StandardMaterial3D
var _clock: float = 0.0
var _environment: Environment
var _blackout_scale: float = 1.0
var _overhead_lights: Dictionary[Light3D, float] = {}
var _overhead_tubes: Array[StandardMaterial3D] = []


func _ready() -> void:
	_concrete = _material(Color(0.29, 0.31, 0.32), 0.91)
	_steel = _material(Color(0.26, 0.29, 0.30), 0.46, 0.72)
	_inset = _material(Color(0.059, 0.071, 0.081), 0.91)
	_formed_concrete = _wall_material(WallFinish.FORMED_CONCRETE)
	_build_environment()
	_build_deck()
	_build_tracks()
	_build_tunnels()
	_build_platform_props()
	_build_west_passage()
	_build_north_canopy()
	_build_set_dressing()
	_build_lighting()
	_build_dust()
	for asset: Node3D in _raw_assets.values():
		asset.free()
	_raw_assets.clear()


func _process(delta: float) -> void:
	_clock += delta
	_ad_light.light_energy = 0.29 + 0.035 * sin(_clock * 11.0) + 0.024 * sin(_clock * 37.0)
	_update_ballast()


func _update_ballast() -> void:
	# A short dropout every few seconds rides on the smaller ballast ripple.
	var ripple: float = sin(_clock * 37.0) * 0.025 + sin(_clock * 16.0) * 0.022
	var dropout: float = smoothstep(0.93, 1.0, sin(_clock * 1.7)) * (0.55 + 0.45 * sin(_clock * 49.0))
	var output: float = (1.0 + ripple - 0.28 * dropout) * _blackout_scale
	_ballast_tube.emission_energy_multiplier = 3.2 * output
	_ballast_light.light_energy = 6.1 * output


func set_blackout_factor(dim_factor: float) -> void:
	_blackout_scale = 1.0 - clampf(dim_factor, 0.0, 1.0)
	_environment.ambient_light_energy = 0.28 * _blackout_scale
	for light: Light3D in _overhead_lights:
		light.light_energy = _overhead_lights[light] * _blackout_scale
	for tube: StandardMaterial3D in _overhead_tubes:
		tube.emission_energy_multiplier = 3.2 * _blackout_scale
	_update_ballast()


func keep_signs_clear_of_hud_rects(camera: Camera3D, rects: Array[Rect2]) -> void:
	for sign_node: Node3D in _signs:
		var projected: Rect2 = _project_bounds(camera, _signs[sign_node])
		var hidden: bool = false
		for rect: Rect2 in rects:
			if projected.has_area() and rect.intersects(projected):
				hidden = true
				break
		_hud_hidden[sign_node] = hidden
		sign_node.visible = not (_occluded.get(sign_node, false) or hidden)


func update_cutaways(camera: Camera3D, protected_bounds: Array[AABB]) -> void:
	var subjects: Array[Rect2] = []
	var subject_depths: PackedFloat32Array = PackedFloat32Array()
	var view_axis: Vector3 = camera.global_basis.z
	var flat_axis: Vector3 = Vector3(view_axis.x, 0.0, view_axis.z)
	flat_axis = flat_axis.normalized() if flat_axis.length_squared() > 0.0001 else Vector3.BACK
	for bounds: AABB in protected_bounds:
		var projected: Rect2 = _project_bounds(camera, bounds)
		if projected.has_area():
			subjects.append(projected)
			subject_depths.append(_depth(camera, flat_axis, bounds))

	for visual: Node3D in _cutaways:
		var bounds: AABB = _cutaways[visual]
		var prop_depth: float = _depth(camera, flat_axis, bounds) - flat_axis.abs().dot(bounds.size * 0.20)
		var projected: Rect2 = _project_bounds(camera, bounds)
		var hidden: bool = false
		if projected.has_area():
			# Padding on reappearance prevents flicker as a moving outline grazes an edge.
			projected = projected.grow(10.0 if _occluded.get(visual, false) else 2.0)
			for index: int in range(subjects.size()):
				if prop_depth < subject_depths[index] and projected.intersects(subjects[index]):
					hidden = true
					break
		_occluded[visual] = hidden
		visual.visible = not (hidden or _hud_hidden.get(visual, false))


func _depth(camera: Camera3D, view_axis: Vector3, bounds: AABB) -> float:
	return view_axis.dot(camera.global_position - bounds.get_center())


func _project_bounds(camera: Camera3D, bounds: AABB) -> Rect2:
	var projected: Rect2 = Rect2()
	var count: int = 0
	var view_axis: Vector3 = camera.global_basis.z
	for index: int in range(8):
		var corner: Vector3 = bounds.get_endpoint(index)
		if view_axis.dot(camera.global_position - corner) < camera.near:
			continue
		var point: Vector2 = camera.unproject_position(corner)
		projected = projected.expand(point) if count > 0 else Rect2(point, Vector2.ZERO)
		count += 1
	if count > 0 and count < 8:
		return camera.get_viewport().get_visible_rect()
	return projected


func _register_cutaway(node: Node3D, local_bounds: AABB) -> void:
	_cutaways[node] = node.global_transform * local_bounds


func _build_environment() -> void:
	var world: WorldEnvironment = WorldEnvironment.new()
	var environment: Environment = Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = Color(0.008, 0.012, 0.020)
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.32, 0.44, 0.56)
	environment.ambient_light_energy = 0.28
	environment.tonemap_mode = Environment.TONE_MAPPER_ACES
	environment.tonemap_exposure = 1.06
	environment.glow_enabled = true
	environment.glow_hdr_threshold = 1.15
	environment.glow_intensity = 0.38
	environment.glow_bloom = 0.08
	environment.ssao_enabled = true
	environment.ssao_radius = 1.35
	environment.ssao_intensity = 2.6
	environment.ssao_power = 1.5
	environment.ssao_light_affect = 0.14
	environment.ssr_enabled = true
	environment.ssr_max_steps = 64
	environment.volumetric_fog_enabled = true
	environment.volumetric_fog_density = 0.010
	environment.volumetric_fog_albedo = Color(0.56, 0.72, 0.84)
	environment.volumetric_fog_anisotropy = 0.64
	environment.volumetric_fog_length = 42.0
	environment.adjustment_enabled = true
	environment.adjustment_contrast = 1.14
	environment.adjustment_saturation = 0.92
	_environment = environment
	world.environment = environment
	add_child(world)


func _build_deck() -> void:
	_solid_box("IslandPlatform", Vector3(0.0, -0.15, 0.0), Vector3(WIDTH, 0.30, DEPTH))
	var foundation: Material = _material(Color(0.082, 0.092, 0.103), 0.96)
	_box(self, Vector3(0.0, -0.85, 0.0), Vector3(WIDTH, 1.10, 13.40), foundation)
	var coping: Material = _material(Color(0.37, 0.36, 0.33), 0.83)
	for side: float in [-1.0, 1.0]:
		_box(self, Vector3(0.0, -0.157, side * 6.999), Vector3(WIDTH, 0.285, 0.002), _concrete)
		_box(self, Vector3(0.0, -0.035, side * 7.0), Vector3(WIDTH, 0.065, 0.004), coping)
		_box(self, Vector3(0.0, -0.239, side * 7.0), Vector3(WIDTH, 0.015, 0.006), _inset)
		_solid_box("TrackGuard", Vector3(0.0, 1.5, side * 6.45), Vector3(WIDTH, 3.0, 0.10))
		_solid_box("EndGuard", Vector3(side * 17.80, 1.5, 0.0), Vector3(0.10, 3.0, DEPTH))

	var deck: MeshInstance3D = _terrazzo(self, Vector3.ZERO, Vector2(WIDTH, DEPTH), true)
	deck.name = "TerrazzoDeck"


func _build_tracks() -> void:
	var ballast: Material = _material(Color(0.18, 0.19, 0.193), 0.99)
	for side: float in [-1.0, 1.0]:
		_box(self, Vector3(0.0, TRACK_BASE_Y - 0.10, side * 8.725), Vector3(52.0, 0.20, 4.05), _concrete)
		_box(self, Vector3(0.0, TRACKBED_Y - 0.125, side * 10.55), Vector3(48.0, 0.25, 0.40), ballast)
		for end: float in [-1.0, 1.0]:
			_box(self, Vector3(end * 25.0, TRACKBED_Y - 0.125, side * TRACK_Z), Vector3(2.0, 0.25, PORTAL_WIDTH), ballast)
		for x: float in [-21.0, -15.0, -9.0, -3.0, 3.0, 9.0, 15.0, 21.0]:
			_place_prop("C03_subway_track.glb", Vector3(x, TRACK_BASE_Y, side * TRACK_Z), side * 90.0)
	_box(self, Vector3(0.0, -1.275, 10.92), Vector3(48.0, 0.25, 0.34), _concrete)

	var wall: MeshInstance3D = _box(self, Vector3(0.0, 2.175, -10.93),
		Vector3(48.0, 7.15, 0.36), _wall_material(WallFinish.TRACK_TUNNEL))
	wall.name = "NorthTunnelWall"
	for height: float in [2.42, 2.59, 2.76]:
		_cylinder(self, Vector3(-24.0, height, -10.64), Vector3(24.0, height, -10.64), 0.029, _steel)
		for x: float in [-20.0, -16.0, -12.0, -8.0, -4.0, 0.0, 4.0, 8.0, 12.0, 16.0, 20.0]:
			_cylinder(self, Vector3(x - 0.035, height, -10.64),
				Vector3(x + 0.035, height, -10.64), 0.043, _inset)
	for x: float in [-16.0, -8.0, 0.0, 8.0, 16.0]:
		_box(self, Vector3(x, 2.59, -10.71), Vector3(0.10, 0.53, 0.09), _steel)
		_wall_text(self, "B2 / %03d m" % roundi(x + 24.0), Vector3(x, 3.06, -10.746),
			0.0, Color(0.45, 0.43, 0.36), 30, 0.006)


func _build_tunnels() -> void:
	var darkness: StandardMaterial3D = _material(Color(0.003, 0.005, 0.008), 1.0)
	darkness.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	for end: float in [-1.0, 1.0]:
		if end < 0.0:
			# Leave the full opening between the piers clear below the lintel.
			_bulkhead_segment(-18.25, -6.50, -5.30, -1.40, 5.75)
			_bulkhead_segment(-18.25, -2.30, 6.50, -1.40, 5.75)
			_bulkhead_segment(-18.25, -5.30, -2.30, 5.10, 5.75)
		else:
			_bulkhead_segment(18.25, -6.50, 6.50, -1.40, 5.75)
		for side: float in [-1.0, 1.0]:
			var z: float = side * TRACK_Z
			var lintel: MeshInstance3D = _box(self, Vector3(end * 18.25, 4.025, z), Vector3(0.50, 1.15, PORTAL_WIDTH), _concrete)
			_register_cutaway(lintel, lintel.get_aabb())
			var jamb: MeshInstance3D = _box(self, Vector3(end * 18.25, 1.60, side * 10.80), Vector3(0.50, 6.0, 0.40), _concrete)
			_register_cutaway(jamb, jamb.get_aabb())
			var inner_wall: MeshInstance3D = _box(self, Vector3(end * 22.0, 1.275, side * 6.375), Vector3(8.0, 4.85, 0.25), _inset)
			_register_cutaway(inner_wall, inner_wall.get_aabb())
			var outer_wall: MeshInstance3D = _box(self, Vector3(end * 22.0, 1.275, side * 10.725), Vector3(8.0, 4.85, 0.25), _inset)
			if side > 0.0:
				_register_cutaway(outer_wall, outer_wall.get_aabb())
			var barrel_roof: MeshInstance3D = _box(self, Vector3(end * 22.0, 3.625, z), Vector3(8.0, 0.35, PORTAL_WIDTH), _inset)
			_register_cutaway(barrel_roof, barrel_roof.get_aabb())
			_box(self, Vector3(end * 26.0, 1.275, z), Vector3(0.05, 4.85, 4.60), darkness)

			for distance: float in [19.20, 21.60]:
				var size: Vector3 = Vector3(4.60, 4.85, PORTAL_DEPTH)
				var ring: Node3D = _place_prop("C08_tunnel_portal_arch.glb",
					Vector3(end * distance, TRACKBED_Y, z), -end * 90.0)
				if ring.has_meta(&"missing_asset"):
					_build_arch_placeholder(ring)
				_register_cutaway(ring, AABB(Vector3(-size.x * 0.5, 0.0, -size.z * 0.5), size))


func _bulkhead_segment(x: float, z_min: float, z_max: float, y_min: float, y_max: float) -> void:
	var segment: MeshInstance3D = _box(self, Vector3(x, (y_min + y_max) * 0.5, (z_min + z_max) * 0.5),
		Vector3(0.50, y_max - y_min, z_max - z_min), _formed_concrete)
	segment.name = "EndBulkhead"
	_register_cutaway(segment, segment.get_aabb())


func _build_west_passage() -> void:
	var passage: Node3D = Node3D.new()
	passage.name = "WestB1Passage"
	add_child(passage)
	var tile: ShaderMaterial = _wall_material(WallFinish.GLAZED_TILE, 3.20)
	var rust: ShaderMaterial = _wall_material(WallFinish.RUSTED_STEEL)
	var trim: StandardMaterial3D = _material(Color(0.15, 0.18, 0.18), 0.64, 0.68)

	_box(passage, Vector3(-21.625, 3.055, -3.80), Vector3(7.75, 0.29, 3.10), _formed_concrete)
	_terrazzo(passage, Vector3(-21.625, 3.201, -3.80), Vector2(7.75, 3.10), false)
	_box(passage, Vector3(-17.73, 3.19, -3.80), Vector3(0.15, 0.02, 1.94), _steel)
	_box(passage, Vector3(-21.75, 5.49, -3.80), Vector3(7.50, 0.32, 3.40), _formed_concrete)
	for side: float in [-1.0, 1.0]:
		var z: float = -3.80 + side * 1.65
		_box(passage, Vector3(-21.75, 4.20, z), Vector3(7.50, 2.40, 0.20), tile)
		for x: float in [-18.35, -20.70, -23.0, -25.36]:
			_box(passage, Vector3(x, 4.20, z - side * 0.065), Vector3(0.11, 2.04, 0.13), trim)
		_box(passage, Vector3(-18.12, 4.725, z - side * 0.15), Vector3(0.13, 0.75, 0.065), trim)
	for x: float in [-18.55, -20.90, -23.25, -25.32]:
		_box(passage, Vector3(x, 5.425, -3.80), Vector3(0.25, 0.45, 3.30), _formed_concrete)
	_box(passage, Vector3(-25.48, 4.25, -3.80), Vector3(0.14, 2.12, 3.10), _formed_concrete)
	_box(passage, Vector3(-25.395, 4.19, -3.80), Vector3(0.05, 1.98, 1.32), _steel)
	_box(passage, Vector3(-25.36, 4.16, -3.38), Vector3(0.035, 0.038, 0.19), trim)

	for slat: int in range(10):
		var y: float = 4.425 + float(slat) * 0.071
		_box(passage, Vector3(-18.12, y, -3.80), Vector3(0.045, 0.069, 3.00), rust)
		_box(passage, Vector3(-18.087, y - 0.024, -3.80), Vector3(0.023, 0.017, 3.00), rust)
	_box(passage, Vector3(-18.105, 4.38, -3.80), Vector3(0.09, 0.06, 3.00), trim)

	var sign_mount: Node3D = Node3D.new()
	sign_mount.name = "WestB1ExitSign"
	sign_mount.position = Vector3(-17.64, 4.54, -3.78)
	passage.add_child(sign_mount)
	_box(sign_mount, Vector3.ZERO, Vector3(0.15, 0.27, 1.34), trim)
	var emerald: StandardMaterial3D = _emissive(Color(0.035, 0.40, 0.18), 1.18)
	_box(sign_mount, Vector3(0.079, 0.0, 0.0), Vector3(0.015, 0.228, 1.285), emerald)
	var exit_text: Label3D = _wall_text(sign_mount, "安全出口 B1", Vector3(0.101, 0.0, 0.0),
		90.0, Color(0.86, 1.0, 0.91), 32, 0.0046)
	exit_text.shaded = false
	exit_text.alpha_cut = Label3D.ALPHA_CUT_DISCARD
	for z: float in [-0.46, 0.46]:
		_box(sign_mount, Vector3(-0.045, 0.355, z), Vector3(0.055, 0.42, 0.032), trim)
		_box(sign_mount, Vector3(-0.075, 0.56, z), Vector3(0.26, 0.025, 0.085), trim)
	var sign_bounds: AABB = _visual_bounds(sign_mount)
	_register_cutaway(sign_mount, sign_bounds)
	_signs[sign_mount] = sign_mount.global_transform * sign_bounds

	_fluorescent_fixture(Vector3(-20.20, 5.11, -3.80), true, Color(1.0, 0.84, 0.66), 5.33)
	var spill: SpotLight3D = _spot(Vector3(-20.20, 5.05, -3.80), Vector3(-16.50, 2.20, -3.80),
		3600.0, Color(1.0, 0.84, 0.67), 4.2, 10.0, 41.0, true)
	spill.light_volumetric_fog_energy = 0.85
	_omni(Vector3(-22.15, 4.70, -3.80), Color(0.66, 0.82, 0.83), 0.82, 4.7)


func _build_north_canopy() -> void:
	var ceiling: MeshInstance3D = _box(self, Vector3(0.0, 5.925, -7.20),
		Vector3(48.0, 0.35, 7.30), _formed_concrete)
	ceiling.name = "NorthCanopySlab"
	for x: float in [-17.82, -13.0, -9.0, -5.0, -1.0, 3.0, 7.0, 11.0, 15.0, 17.5]:
		_vault_rib(x)

	var galvanized: StandardMaterial3D = _material(Color(0.25, 0.28, 0.27), 0.68, 0.72)
	_box(self, Vector3(0.0, 5.05, -5.75), Vector3(36.0, 0.43, 0.75), galvanized)
	for joint: int in range(-6, 7):
		var x: float = 3.0 * float(joint)
		_box(self, Vector3(x, 5.05, -5.75), Vector3(0.052, 0.49, 0.82), _steel)
		if joint % 2 == 0:
			for z: float in [-6.153, -5.347]:
				_box(self, Vector3(x, 5.307, z), Vector3(0.066, 0.895, 0.024), _steel)
			_box(self, Vector3(x, 4.818, -5.75), Vector3(0.08, 0.04, 0.83), _steel)

	for z: float in [-4.66, -4.44]:
		_box(self, Vector3(0.0, 4.82, z), Vector3(36.0, 0.064, 0.025), _steel)
	for z: float in [-4.62, -4.57]:
		_cylinder(self, Vector3(-18.0, 4.82, z), Vector3(18.0, 4.82, z), 0.018, _inset)
	var sprinkler: StandardMaterial3D = _material(Color(0.26, 0.13, 0.10), 0.73, 0.44)
	_cylinder(self, Vector3(-18.0, 4.83, -4.25), Vector3(18.0, 4.83, -4.25), 0.038, sprinkler)
	for rung: int in range(-18, 19):
		var x: float = float(rung)
		_box(self, Vector3(x, 4.788, -4.55), Vector3(0.035, 0.022, 0.23), _steel)
		if rung % 4 == 0:
			_box(self, Vector3(x, 4.745, -4.45), Vector3(0.092, 0.037, 0.50), _steel)
			_cylinder(self, Vector3(x, 4.745, -4.66), Vector3(x, 5.76, -4.66), 0.012, _steel)
			_cylinder(self, Vector3(x, 4.76, -4.25), Vector3(x, 4.59, -4.25), 0.020, sprinkler)
			_cylinder(self, Vector3(x, 4.61, -4.25), Vector3(x, 4.58, -4.25), 0.036, _steel)


func _vault_rib(x: float) -> void:
	# Profile runs north to south, with the soffit rising between the two haunches.
	var profile: PackedVector2Array = [
		Vector2(-10.85, 4.55), Vector2(-10.35, 4.55), Vector2(-9.05, 5.16),
		Vector2(-7.20, 5.42), Vector2(-5.35, 5.16), Vector2(-4.05, 4.55), Vector2(-3.55, 4.55),
	]
	var surface: SurfaceTool = SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var west: float = x - 0.18
	var east: float = x + 0.18
	for index: int in range(profile.size() - 1):
		var north: Vector2 = profile[index]
		var south: Vector2 = profile[index + 1]
		var a: Vector3 = Vector3(west, north.y, north.x)
		var b: Vector3 = Vector3(west, south.y, south.x)
		var c: Vector3 = Vector3(east, south.y, south.x)
		var d: Vector3 = Vector3(east, north.y, north.x)
		_arch_quad(surface, a, Vector3(west, 5.75, north.x), Vector3(west, 5.75, south.x), b)
		_arch_quad(surface, d, c, Vector3(east, 5.75, south.x), Vector3(east, 5.75, north.x))
		_arch_quad(surface, a, b, c, d)
	_arch_quad(surface, Vector3(east, 4.55, -10.85), Vector3(east, 5.75, -10.85),
		Vector3(west, 5.75, -10.85), Vector3(west, 4.55, -10.85))
	_arch_quad(surface, Vector3(west, 4.55, -3.55), Vector3(west, 5.75, -3.55),
		Vector3(east, 5.75, -3.55), Vector3(east, 4.55, -3.55))
	surface.generate_normals()
	var rib: MeshInstance3D = MeshInstance3D.new()
	rib.name = "NorthVaultRib"
	rib.mesh = surface.commit()
	rib.material_override = _formed_concrete
	add_child(rib, true)
	_register_cutaway(rib, rib.get_aabb())


func _build_arch_placeholder(ring: Node3D) -> void:
	const SEGMENTS: int = 16
	var surface: SurfaceTool = SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var inner: PackedVector2Array = [Vector2(PORTAL_WIDTH * 0.5, 0.0)]
	var outer: PackedVector2Array = [Vector2(2.30, 0.0)]
	# Straight sides end at station y=2.50. The crown rises another 0.95 m.
	for index: int in range(SEGMENTS + 1):
		var angle: float = PI * float(index) / float(SEGMENTS)
		inner.append(Vector2(cos(angle) * PORTAL_WIDTH * 0.5, 3.65 + sin(angle) * 0.95))
		outer.append(Vector2(cos(angle) * 2.30, 3.65 + sin(angle) * 1.20))
	inner.append(Vector2(-PORTAL_WIDTH * 0.5, 0.0))
	outer.append(Vector2(-2.30, 0.0))
	var front: float = PORTAL_DEPTH * 0.5
	var back: float = -front
	for index: int in range(inner.size() - 1):
		var a: Vector2 = inner[index]
		var b: Vector2 = inner[index + 1]
		var c: Vector2 = outer[index + 1]
		var d: Vector2 = outer[index]
		_arch_quad(surface, Vector3(a.x, a.y, front), Vector3(b.x, b.y, front), Vector3(c.x, c.y, front), Vector3(d.x, d.y, front))
		_arch_quad(surface, Vector3(d.x, d.y, back), Vector3(c.x, c.y, back), Vector3(b.x, b.y, back), Vector3(a.x, a.y, back))
		_arch_quad(surface, Vector3(a.x, a.y, back), Vector3(b.x, b.y, back), Vector3(b.x, b.y, front), Vector3(a.x, a.y, front))
		_arch_quad(surface, Vector3(d.x, d.y, front), Vector3(c.x, c.y, front), Vector3(c.x, c.y, back), Vector3(d.x, d.y, back))
	surface.generate_normals()
	var arch: MeshInstance3D = MeshInstance3D.new()
	arch.mesh = surface.commit()
	arch.material_override = _concrete
	ring.add_child(arch)


func _arch_quad(surface: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3) -> void:
	for vertex: Vector3 in [a, b, c, a, c, d]:
		surface.add_vertex(vertex)


func _build_platform_props() -> void:
	for x: float in [-13.0, -9.0, 13.0]:
		var door: Node3D = _place_prop("C01_screen_door.glb", Vector3(x, 0.0, -6.80))
		_register_cutaway(door, AABB(Vector3(-2.0, 0.0, -0.175), Vector3(4.0, 2.40, 0.35)))
	_build_broken_door(-11.0, true)
	_build_broken_door(15.80, false)

	for x: float in [-9.0, 1.0, 11.0]:
		var pos: Vector3 = Vector3(x, 0.0, COLUMN_Z)
		var pillar: StaticBody3D = _solid_box("PlatformPillar", pos + Vector3.UP * 2.10, Vector3(1.18, 4.20, 1.18))
		pillar.add_to_group(&"arena_pillar")
		var column: Node3D = _place_prop("C02_platform_column.glb", pos)
		_register_cutaway(column, AABB(Vector3(-0.70, 0.0, -0.70), Vector3(1.40, 4.20, 1.40)))
		_box(self, pos + Vector3.UP * 0.004, Vector3(1.40, 0.008, 1.40), _steel)

	for x: float in [-4.60, 6.40]:
		var pos: Vector3 = Vector3(x, 0.0, -5.50)
		var bench: Node3D = _place_prop("C04_iron_bench.glb", pos)
		_register_cutaway(bench, AABB(Vector3(-1.20, 0.0, -0.36), Vector3(2.40, 0.925, 0.725)))
		_solid_box("BenchCollision", pos + Vector3.UP * 0.45, Vector3(2.36, 0.90, 0.69))

	for x: float in [-9.375, 0.0, 12.0]:
		# Stop the west beam before the escalator approach to clear the portal sightline.
		var length: float = 6.75 if x < 0.0 else 12.0
		var beam: MeshInstance3D = _box(self, Vector3(x, 4.375, COLUMN_Z),
			Vector3(length, 0.35, 0.65), _formed_concrete)
		_register_cutaway(beam, beam.get_aabb())
	var sign_node: Node3D = _place_prop("C05_overhead_sign.glb", Vector3(-4.40, 2.95, COLUMN_Z))
	var sign_bounds: AABB = AABB(Vector3(-1.60, -0.008, -0.16), Vector3(3.20, 1.258, 0.32))
	_register_cutaway(sign_node, sign_bounds)
	_signs[sign_node] = sign_node.global_transform * sign_bounds

	_place_prop("C06_metro_train_head.glb", Vector3(-3.98, -0.95, -TRACK_Z), -90.0)
	for x: float in [-13.70, -21.20]:
		_place_prop("C06_metro_coach_blender.glb", Vector3(x, -0.95, -TRACK_Z), -90.0)

	var stair_pos: Vector3 = Vector3(-15.25, 0.0, -3.80)
	var stair: Node3D = _place_prop("C07_escalator_stairwell.glb", stair_pos, -90.0)
	if stair.has_meta(&"missing_asset"):
		_build_stair_placeholder(stair)
	else:
		# C07's 3.20 m envelope measures the guards. Its actual comb plates
		# are at 0.126 m and 2.226 m. Fit the tread run between the two decks.
		stair.scale.y = 3.20 / (2.226 - 0.126)
		stair.position.y = -0.126 * stair.scale.y
		var parapet: Node3D = stair.find_child("Upper*parapet", true, false) as Node3D
		if parapet != null:
			parapet.free()
	_register_cutaway(stair, _visual_bounds(stair))
	_solid_box("EscalatorCollision", stair_pos + Vector3.UP * 1.60, Vector3(5.0, 3.20, 2.80))

	var ad: Node3D = _place_prop("C09_damaged_ad_lightbox.glb", Vector3(8.0, 0.75, -10.64))
	if ad.has_meta(&"missing_asset"):
		_box(ad, Vector3(0.0, 0.625, -0.015), Vector3(2.40, 1.25, 0.19), _steel)
		_box(ad, Vector3(0.0, 0.625, 0.085), Vector3(2.22, 1.06, 0.05), _inset)
		_box(ad, Vector3(-0.80, 0.625, 0.107), Vector3(0.41, 0.94, 0.006), _emissive(Color(0.64, 0.75, 0.81), 0.55))

	var hydrant: Node3D = _place_prop("C10_fire_hydrant_conduit.glb", Vector3(-15.25, 0.0, -2.20))
	if hydrant.has_meta(&"missing_asset"):
		_box(hydrant, Vector3(0.0, 1.175, -0.04), Vector3(0.80, 1.05, 0.32), _material(Color(0.27, 0.075, 0.06), 0.88))
		_box(hydrant, Vector3(0.0, 0.325, -0.08), Vector3(0.07, 0.65, 0.08), _steel)
	_register_cutaway(hydrant, _visual_bounds(hydrant))

	var kiosk_pos: Vector3 = Vector3(15.40, 0.0, -2.90)
	var kiosk: Node3D = _place_prop("C11_station_kiosk.glb", kiosk_pos)
	if kiosk.has_meta(&"missing_asset"):
		_box(kiosk, Vector3(0.0, 0.925, 0.0), Vector3(0.85, 1.85, 0.65), _steel)
		_box(kiosk, Vector3(0.0, 1.42, 0.325), Vector3(0.59, 0.48, 0.007), _inset)
		_box(kiosk, Vector3(0.08, 1.01, 0.325), Vector3(0.34, 0.042, 0.008), _inset)
	var kiosk_bounds: AABB = _visual_bounds(kiosk)
	if kiosk_bounds.has_volume():
		_register_cutaway(kiosk, kiosk_bounds)
		_solid_box("KioskCollision", kiosk_pos + kiosk_bounds.get_center(), kiosk_bounds.size)


func _visual_bounds(node: Node3D) -> AABB:
	var bounds: AABB = AABB()
	var geometry: MeshInstance3D = node as MeshInstance3D
	if geometry != null:
		bounds = geometry.get_aabb()
	for child: Node in node.get_children():
		var visual: Node3D = child as Node3D
		if visual == null:
			continue
		var child_bounds: AABB = visual.transform * _visual_bounds(visual)
		if child_bounds.has_surface():
			bounds = bounds.merge(child_bounds) if bounds.has_surface() else child_bounds
	return bounds


func _build_stair_placeholder(stair: Node3D) -> void:
	for side: float in [-1.0, 1.0]:
		_box(stair, Vector3(side * 1.275, 0.53, 0.0), Vector3(0.25, 1.06, 5.0), _concrete)
	for step: int in range(16):
		var height: float = 0.20 * float(step + 1)
		_box(stair, Vector3(0.0, height * 0.5, -2.34 + float(step) * 0.292), Vector3(2.30, height, 0.30), _inset)
	_box(stair, Vector3(0.0, 3.04, 2.34), Vector3(2.80, 0.32, 0.32), _concrete)
	_box(stair, Vector3(0.0, 0.69, -2.32), Vector3(2.35, 0.06, 0.06), _steel)


func _build_broken_door(x: float, has_jamb: bool) -> void:
	var remnant: Node3D = Node3D.new()
	remnant.name = "SouthDoorRemnant"
	remnant.position = Vector3(x, 0.0, 6.80)
	add_child(remnant, true)
	_box(remnant, Vector3.UP * 0.024, Vector3(4.0, 0.048, 0.30), _inset)
	for z: float in [-0.105, 0.105]:
		_box(remnant, Vector3(0.0, 0.064, z), Vector3(4.0, 0.032, 0.034), _steel)
	if has_jamb:
		var jamb: MeshInstance3D = _box(remnant, Vector3(-1.875, 0.525, 0.0), Vector3(0.25, 1.05, 0.30), _steel)
		_box(jamb, Vector3(0.0, 0.518, 0.0), Vector3(0.18, 0.014, 0.23), _inset)
		_register_cutaway(jamb, jamb.get_aabb())
	else:
		for bolt_x: float in [-1.75, -1.65, 1.65, 1.75]:
			_box(remnant, Vector3(bolt_x, 0.063, 0.0), Vector3(0.034, 0.030, 0.033), _steel)
	var glass: StandardMaterial3D = _material(Color(0.34, 0.54, 0.57, 0.69), 0.28, 0.33)
	glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass.cull_mode = BaseMaterial3D.CULL_DISABLED
	var shards: SurfaceTool = SurfaceTool.new()
	shards.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng: RandomNumberGenerator = RandomNumberGenerator.new()
	rng.seed = 27 if has_jamb else 38
	for index: int in range(17):
		var piece: Vector3 = Vector3(rng.randf_range(-1.81, 1.81), 0.007, rng.randf_range(-0.47, -0.18))
		shards.add_vertex(piece)
		shards.add_vertex(piece + Vector3(rng.randf_range(0.035, 0.17), 0.006, rng.randf_range(-0.07, 0.07)))
		shards.add_vertex(piece + Vector3(rng.randf_range(-0.054, 0.045), 0.001, rng.randf_range(0.022, 0.09)))
	shards.generate_normals()
	var debris: MeshInstance3D = MeshInstance3D.new()
	debris.mesh = shards.commit()
	debris.material_override = glass
	remnant.add_child(debris)
	_register_cutaway(remnant, AABB(Vector3(-2.0, 0.0, -0.55), Vector3(4.0, 0.08, 0.70)))


func _place_prop(file: String, pos: Vector3, yaw: float = 0.0) -> Node3D:
	var mount: Node3D = Node3D.new()
	mount.name = file.get_basename()
	mount.position = pos
	mount.rotation_degrees.y = yaw
	var path: String = ASSET_DIR.path_join(file)
	var visual: Node3D = _instantiate_glb(path)
	if visual != null:
		mount.add_child(visual)
	elif file.substr(1, 2).to_int() >= 7 and not FileAccess.file_exists(path) and not ResourceLoader.exists(path):
		mount.set_meta(&"missing_asset", true)
	else:
		push_error("Cannot load station asset: %s" % path)
	add_child(mount, true)
	return mount


func _instantiate_glb(path: String) -> Node3D:
	if ResourceLoader.exists(path, "PackedScene"):
		var scene: PackedScene = ResourceLoader.load(path, "PackedScene") as PackedScene
		if scene != null:
			return scene.instantiate() as Node3D
	if not FileAccess.file_exists(path):
		return null
	# The active folder can receive raw assets before the editor has generated imports.
	if not _raw_assets.has(path):
		var document: GLTFDocument = GLTFDocument.new()
		var state: GLTFState = GLTFState.new()
		state.handle_binary_image_mode = GLTFState.HANDLE_BINARY_IMAGE_MODE_EMBED_AS_UNCOMPRESSED
		if document.append_from_file(path, state) != OK:
			return null
		var template: Node3D = document.generate_scene(state) as Node3D
		if template == null:
			return null
		_raw_assets[path] = template
	return _raw_assets[path].duplicate() as Node3D


func _build_set_dressing() -> void:
	var barricade: Node3D = Node3D.new()
	barricade.name = "FallenCrowdBarricade"
	barricade.position = Vector3(-12.20, 0.134, 5.85)
	barricade.rotation_degrees = Vector3(95.0, -14.0, 0.0)
	add_child(barricade)
	var frame: StandardMaterial3D = _material(Color(0.23, 0.22, 0.18), 0.78, 0.66)
	for x: float in [-0.91, 0.91]:
		_cylinder(barricade, Vector3(x, -0.28, 0.0), Vector3(x, 0.54, 0.0), 0.024, frame)
		_cylinder(barricade, Vector3(x, -0.28, -0.13), Vector3(x, -0.28, 0.13), 0.024, frame)
	for y: float in [-0.14, 0.54]:
		_cylinder(barricade, Vector3(-0.91, y, 0.0), Vector3(0.91, y, 0.0), 0.022, frame)
	for x: float in [-0.61, -0.31, 0.0, 0.31, 0.61]:
		_cylinder(barricade, Vector3(x, -0.14, 0.0), Vector3(x, 0.54, 0.0), 0.012, frame)
	_box(barricade, Vector3(0.0, 0.34, 0.022), Vector3(1.84, 0.19, 0.035), _wall_material(WallFinish.HAZARD_STEEL))
	_register_cutaway(barricade, _visual_bounds(barricade))
	_safety_cone(Vector3(-11.32, 0.0, 5.55))
	_safety_cone(Vector3(-12.30, 0.0, -4.95))

	var bin: Node3D = Node3D.new()
	bin.name = "RivetedPlatformBin"
	bin.position = Vector3(12.15, 0.0, -4.35)
	add_child(bin)
	var enamel: StandardMaterial3D = _material(Color(0.17, 0.22, 0.21), 0.76, 0.51)
	_cylinder(bin, Vector3(0.0, 0.025, 0.0), Vector3(0.0, 0.71, 0.0), 0.247, enamel, 0.247, 24)
	for y: float in [0.045, 0.68]:
		_cylinder(bin, Vector3(0.0, y - 0.027, 0.0), Vector3(0.0, y + 0.027, 0.0), 0.255, _steel, 0.255, 24)
	_cylinder(bin, Vector3(0.0, 0.71, 0.0), Vector3(0.0, 0.79, 0.0), 0.257, _steel, 0.226, 24)
	_box(bin, Vector3(0.0, 0.744, 0.247), Vector3(0.19, 0.043, 0.019), _inset)
	_box(bin, Vector3(0.0, 0.53, 0.247), Vector3(0.16, 0.080, 0.015), frame)
	for rivet: int in range(10):
		var angle: float = TAU * float(rivet) / 10.0
		var radial: Vector3 = Vector3(cos(angle), 0.0, sin(angle))
		for y: float in [0.12, 0.63]:
			var center: Vector3 = Vector3.UP * y
			_cylinder(bin, center + radial * 0.244, center + radial * 0.254, 0.008, _steel, -1.0, 6)
	_register_cutaway(bin, _visual_bounds(bin))
	_solid_box("BinCollision", bin.position + Vector3.UP * 0.385, Vector3(0.45, 0.77, 0.45))

	var stock: StandardMaterial3D = _material(Color(0.43, 0.40, 0.33), 0.90)
	var ink: StandardMaterial3D = _material(Color(0.19, 0.20, 0.18), 0.95)
	_discarded_paper(Vector3(-8.30, 0.008, -3.40), -21.0, stock, ink)
	_discarded_paper(Vector3(1.60, 0.008, -4.20), 34.0, stock, ink)
	_discarded_paper(Vector3(-4.20, 0.008, -5.20), 12.0, stock, ink)
	_discarded_paper(Vector3(14.40, 0.008, -2.50), -34.0, stock, ink)
	_coiled_cable(Vector3(14.20, 0.018, -2.80))


func _safety_cone(pos: Vector3) -> void:
	var rubber: StandardMaterial3D = _material(Color(0.065, 0.065, 0.057), 0.96)
	var orange: StandardMaterial3D = _material(Color(0.46, 0.22, 0.082), 0.86)
	var tape: StandardMaterial3D = _material(Color(0.50, 0.46, 0.35), 0.79)
	_box(self, pos + Vector3.UP * 0.020, Vector3(0.32, 0.04, 0.32), rubber)
	_cylinder(self, pos + Vector3.UP * 0.04, pos + Vector3.UP * 0.19, 0.116, orange, 0.081, 16)
	_cylinder(self, pos + Vector3.UP * 0.19, pos + Vector3.UP * 0.26, 0.081, tape, 0.064, 16)
	_cylinder(self, pos + Vector3.UP * 0.26, pos + Vector3.UP * 0.42, 0.064, orange, 0.023, 16)


func _discarded_paper(pos: Vector3, yaw: float, stock: Material, ink: Material) -> void:
	var paper: Node3D = Node3D.new()
	paper.name = "DampNewspaper"
	paper.position = pos
	paper.rotation_degrees.y = yaw
	add_child(paper, true)
	_box(paper, Vector3.ZERO, Vector3(0.25, 0.003, 0.34), stock)
	_box(paper, Vector3(0.029, 0.004, 0.058), Vector3(0.223, 0.005, 0.21), stock).rotation_degrees.y = 9.0
	_box(paper, Vector3(-0.013, 0.002, -0.116), Vector3(0.18, 0.001, 0.021), ink)
	for line: int in range(6):
		var z: float = 0.016 + float(line) * 0.020
		_box(paper, Vector3(0.053, 0.007, z), Vector3(0.12 - 0.014 * float(line % 3), 0.001, 0.005), ink)


func _coiled_cable(pos: Vector3) -> void:
	var surface: SurfaceTool = SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rings: Array[PackedVector3Array] = []
	for step: int in range(81):
		var progress: float = float(step) / 80.0
		var angle: float = progress * TAU * 3.1
		var radial: Vector3 = Vector3(cos(angle), 0.0, sin(angle))
		var center: Vector3 = radial * lerpf(0.088, 0.25, progress)
		var ring: PackedVector3Array = []
		for sample: int in range(6):
			var around: float = TAU * float(sample) / 6.0
			ring.append(center + (radial * cos(around) + Vector3.UP * sin(around)) * 0.011)
		rings.append(ring)
	for step: int in range(rings.size() - 1):
		for sample: int in range(6):
			var next_sample: int = (sample + 1) % 6
			_arch_quad(surface, rings[step][sample], rings[step + 1][sample],
				rings[step + 1][next_sample], rings[step][next_sample])
	surface.generate_normals()
	var cable: MeshInstance3D = MeshInstance3D.new()
	cable.name = "CoiledMaintenanceCable"
	cable.position = pos
	cable.mesh = surface.commit()
	cable.material_override = _inset
	add_child(cable)
	var tip: Vector3 = pos + Vector3(cos(TAU * 3.1), 0.0, sin(TAU * 3.1)) * 0.25
	var terminal: Vector3 = tip + Vector3(-0.035, 0.0, 0.068)
	_cylinder(self, tip, terminal, 0.011, _inset, -1.0, 8)
	_cylinder(self, terminal, terminal + Vector3(-0.021, 0.0, 0.040), 0.017, _steel, -1.0, 8)


func _build_lighting() -> void:
	for x: float in [-14.0, -7.0, 0.0, 7.0, 14.0]:
		var rail_graze: SpotLight3D = _spot(Vector3(x, 1.55, 6.85), Vector3(x, -0.95, 8.65), 5200.0,
			Color(0.76, 0.88, 0.98), 1.40, 11.5, 68.0)
		rail_graze.name = "RailGraze"
		rail_graze.light_volumetric_fog_energy = 0.06
	var first_light: int = get_child_count()
	for x: float in [-9.5, 0.0, 9.5]:
		var south_lip: SpotLight3D = _spot(Vector3(x, 6.20, 4.15), Vector3(x, 0.0, 5.85), 4800.0,
			Color(0.74, 0.86, 0.94), 2.15, 13.0, 62.0)
		south_lip.light_volumetric_fog_energy = 0.06
	var tube_tint: Color = Color(0.84, 0.96, 0.94)
	for x: float in [-11.5, -4.4, 3.5, 11.5]:
		var tube: StandardMaterial3D = _fluorescent_fixture(Vector3(x, 4.14, COLUMN_Z), true, tube_tint)
		var pool: SpotLight3D = _spot(Vector3(x, 4.08, COLUMN_Z), Vector3(x, 0.0, 0.55), 4400.0,
			Color(0.82, 0.94, 0.96), 5.9, 13.5, 60.0, true)
		pool.light_volumetric_fog_energy = 0.72
		_omni(Vector3(x, 4.02, COLUMN_Z + 0.12), Color(0.81, 0.88, 0.90), 0.84, 8.5)
		# Scatter off the reflector's lip picks up the front edge and rib soffit.
		var ceiling_spill: SpotLight3D = _spot(Vector3(x, 4.14, -3.24),
			Vector3(x + 1.55, 5.61, -5.85), 4600.0, Color(0.80, 0.87, 0.89), 2.65, 8.2, 58.0)
		ceiling_spill.light_volumetric_fog_energy = 0.06
		if x > 10.0:
			_ballast_tube = tube
			_ballast_light = pool
		else:
			_overhead_tubes.append(tube)
	for x: float in [-7.5, 7.5]:
		_fluorescent_fixture(Vector3(x, 4.14, COLUMN_Z), false, tube_tint)
	_overhead_tubes.append(_fluorescent_fixture(Vector3(-2.0, 4.58, -6.45), true, tube_tint, 5.75))
	_spot(Vector3(-2.0, 4.52, -6.45), Vector3(-5.4, 1.15, -8.35), 5400.0,
		Color(0.72, 0.87, 0.95), 3.9, 14.0, 58.0)
	_spot(Vector3(4.1, 2.75, -7.0), Vector3(1.65, 1.50, -8.55), 6900.0,
		Color(0.55, 0.87, 1.0), 5.8, 11.0, 47.0)
	for x: float in [-9.0, 1.0, 11.0]:
		_spot(Vector3(x + 0.40, 4.38, -3.13), Vector3(x, 1.65, -3.12), 4600.0,
			Color(0.78, 0.91, 0.93), 1.6, 4.5, 28.0)
	_omni(Vector3(-12.4, 2.80, -6.45), Color(0.72, 0.83, 0.89), 0.95, 8.0)
	_omni(Vector3(10.4, 3.28, -8.15), Color(0.74, 0.80, 0.83), 0.95, 9.0)
	_omni(Vector3(14.5, 2.65, -2.10), Color(0.76, 0.88, 0.96), 0.65, 6.0)
	for index: int in range(first_light, get_child_count()):
		var light: Light3D = get_child(index) as Light3D
		if light != null and light != _ballast_light:
			_overhead_lights[light] = light.light_energy
	_omni(Vector3(7.50, 1.40, -10.10), Color(1.0, 0.81, 0.62), 0.53, 3.2)
	_ad_light = _omni(Vector3(7.20, 1.37, -10.33), Color(0.68, 0.83, 1.0), 0.29, 2.5)


func _fluorescent_fixture(
		pos: Vector3, lit: bool, tint: Color, mount_y: float = 4.20
) -> StandardMaterial3D:
	var fixture: Node3D = Node3D.new()
	fixture.name = "CagedFluorescent" if lit else "BrokenFluorescent"
	fixture.position = pos
	add_child(fixture, true)
	var reflector: StandardMaterial3D = _material(Color(0.23, 0.26, 0.25), 0.67, 0.57)
	var cage: StandardMaterial3D = _material(Color(0.091, 0.10, 0.096), 0.63, 0.71)
	var tube: StandardMaterial3D = _emissive(tint, 3.2) if lit else _material(Color(0.27, 0.28, 0.25), 0.57)
	_box(fixture, Vector3(0.0, 0.068, 0.0), Vector3(1.46, 0.075, 0.26), reflector)
	for z: float in [-0.117, 0.117]:
		_box(fixture, Vector3(0.0, 0.027, z), Vector3(1.44, 0.065, 0.027), reflector).rotation_degrees.x = z * 155.0
		_cylinder(fixture, Vector3(-0.72, -0.049, z), Vector3(0.72, -0.049, z), 0.009, cage, -1.0, 8)
	for x: float in [-0.645, 0.645]:
		_box(fixture, Vector3(x, 0.013, 0.0), Vector3(0.080, 0.095, 0.163), cage)
		if mount_y > pos.y + 0.12:
			_cylinder(fixture, Vector3(x, 0.09, 0.0), Vector3(x, mount_y - pos.y + 0.02, 0.0),
				0.015, _steel)
			_box(fixture, Vector3(x, mount_y - pos.y, 0.0), Vector3(0.13, 0.035, 0.12), reflector)
	for x: float in [-0.68, -0.43, -0.18, 0.18, 0.43, 0.68]:
		var low: float = -0.085 if lit or x < 0.1 else -0.105
		_cylinder(fixture, Vector3(x, 0.025, -0.12), Vector3(x, low, -0.082), 0.007, cage, -1.0, 6)
		_cylinder(fixture, Vector3(x, low, -0.082), Vector3(x, low, 0.082), 0.007, cage, -1.0, 6)
		_cylinder(fixture, Vector3(x, low, 0.082), Vector3(x, 0.025, 0.12), 0.007, cage, -1.0, 6)
	if lit:
		_cylinder(fixture, Vector3(-0.62, -0.015, 0.0), Vector3(0.62, -0.015, 0.0), 0.028, tube)
	else:
		_cylinder(fixture, Vector3(-0.62, -0.015, 0.0), Vector3(-0.36, -0.016, 0.0), 0.028, tube, 0.021)
		_cylinder(fixture, Vector3(0.50, -0.025, 0.017), Vector3(0.62, -0.015, 0.0), 0.017, tube, 0.028)
	_register_cutaway(fixture, _visual_bounds(fixture))
	return tube


func _spot(
		origin: Vector3, target: Vector3, kelvin: float, tint: Color, energy: float, reach: float,
		angle: float, shadows: bool = false
) -> SpotLight3D:
	var light: SpotLight3D = SpotLight3D.new()
	light.position = origin
	# With physical units disabled, the color supplies the temperature tint.
	light.light_color = tint
	light.light_temperature = kelvin
	light.light_energy = energy
	light.light_volumetric_fog_energy = 0.23
	light.spot_range = reach
	light.spot_angle = angle
	light.spot_attenuation = 1.0
	light.shadow_enabled = shadows
	add_child(light)
	light.look_at(to_global(target))
	return light


func _omni(pos: Vector3, tint: Color, energy: float, reach: float) -> OmniLight3D:
	var light: OmniLight3D = OmniLight3D.new()
	light.position = pos
	light.light_color = tint
	light.light_energy = energy
	light.omni_range = reach
	light.light_volumetric_fog_energy = 0.17
	add_child(light)
	return light


func _build_dust() -> void:
	var motes: GPUParticles3D = GPUParticles3D.new()
	motes.amount = 56
	motes.lifetime = 12.0
	motes.preprocess = 12.0
	motes.position = Vector3(0.0, 0.6, -1.0)
	motes.visibility_aabb = AABB(Vector3(-17.0, -1.0, -9.0), Vector3(34.0, 8.0, 18.0))
	var drift: ParticleProcessMaterial = ParticleProcessMaterial.new()
	drift.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	drift.emission_box_extents = Vector3(16.0, 0.6, 8.0)
	drift.direction = Vector3(0.22, 0.8, 0.12)
	drift.spread = 27.0
	drift.initial_velocity_min = 0.075
	drift.initial_velocity_max = 0.28
	drift.gravity = Vector3.ZERO
	drift.scale_min = 0.24
	drift.scale_max = 1.0
	motes.process_material = drift
	var dust_material: StandardMaterial3D = _material(Color(0.63, 0.74, 0.83, 0.23), 1.0)
	dust_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dust_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dust_material.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	var speck: QuadMesh = QuadMesh.new()
	speck.size = Vector2(0.028, 0.028)
	speck.material = dust_material
	motes.draw_pass_1 = speck
	add_child(motes)


func _solid_box(body_name: String, pos: Vector3, size: Vector3) -> StaticBody3D:
	var body: StaticBody3D = StaticBody3D.new()
	body.name = body_name
	body.position = pos
	body.collision_layer = 1
	body.collision_mask = 0
	var shape: BoxShape3D = BoxShape3D.new()
	shape.size = size
	var collision: CollisionShape3D = CollisionShape3D.new()
	collision.shape = shape
	body.add_child(collision)
	add_child(body, true)
	return body


func _emissive(tint: Color, energy: float) -> StandardMaterial3D:
	var material: StandardMaterial3D = _material(tint * 0.50, 0.55, 0.18)
	material.emission_enabled = true
	material.emission = tint
	material.emission_energy_multiplier = energy
	return material


func _box(parent: Node3D, pos: Vector3, size: Vector3, material: Material) -> MeshInstance3D:
	var visual: MeshInstance3D = MeshInstance3D.new()
	var geometry: BoxMesh = BoxMesh.new()
	geometry.size = size
	visual.mesh = geometry
	visual.material_override = material
	visual.position = pos
	parent.add_child(visual)
	return visual


func _cylinder(
		parent: Node3D, start: Vector3, finish: Vector3, radius: float, material: Material,
		top_radius: float = -1.0, sides: int = 12
) -> void:
	var span: Vector3 = finish - start
	var geometry: CylinderMesh = CylinderMesh.new()
	geometry.height = span.length()
	geometry.bottom_radius = radius
	geometry.top_radius = radius if top_radius < 0.0 else top_radius
	geometry.radial_segments = sides
	geometry.rings = 0
	var visual: MeshInstance3D = MeshInstance3D.new()
	visual.mesh = geometry
	visual.material_override = material
	visual.position = (start + finish) * 0.5
	visual.basis = Basis(Quaternion(Vector3.UP, span.normalized()))
	parent.add_child(visual)


func _terrazzo(parent: Node3D, pos: Vector3, size: Vector2, platform: bool) -> MeshInstance3D:
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = FLOOR_SHADER
	material.set_shader_parameter(&"platform_surface", platform)
	var plane: PlaneMesh = PlaneMesh.new()
	plane.size = size
	var surface: MeshInstance3D = MeshInstance3D.new()
	surface.mesh = plane
	surface.material_override = material
	surface.position = pos
	parent.add_child(surface)
	return surface


func _wall_material(surface_kind: WallFinish, tile_base_y: float = 0.0) -> ShaderMaterial:
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = WALL_SHADER
	material.set_shader_parameter(&"surface_kind", surface_kind)
	material.set_shader_parameter(&"tile_base_y", tile_base_y)
	return material


func _wall_text(
		parent: Node3D, content: String, pos: Vector3, yaw: float, tint: Color, point_size: int, pixel: float
) -> Label3D:
	var label: Label3D = Label3D.new()
	label.text = content
	label.font_size = point_size
	label.pixel_size = pixel
	label.modulate = tint
	label.outline_size = 0
	label.shaded = true
	label.position = pos
	label.rotation_degrees.y = yaw
	parent.add_child(label)
	return label


func _material(tint: Color, roughness: float, metallic: float = 0.0) -> StandardMaterial3D:
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.albedo_color = tint
	material.roughness = roughness
	material.metallic = metallic
	return material
