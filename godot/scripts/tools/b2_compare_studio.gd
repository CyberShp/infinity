extends Node3D

const PROP_DIR: String = "res://assets/b2_props"
const PLAYER_PATH: String = "res://assets/models/player_male_48h.glb"
const TRACK_ID: String = "C03_subway_track"
const TRAIN_ID: String = "C06_metro_train_head"
const PROP_IDS: Array[String] = [
	"C01_screen_door",
	"C02_platform_column",
	TRACK_ID,
	"C04_iron_bench",
	"C05_overhead_sign",
	TRAIN_ID,
]
const CAPTURE_SIZE: Vector2i = Vector2i(1600, 900)
const FRAME_ASPECT: float = 1600.0 / 900.0
const HERO_FOV: float = 40.0
const CLOSE_FOV_LIMIT: float = 72.0
const CLOSE_DISTANCE_RATIO: float = 0.58
# Usable half-extents in normalized screen coordinates, including clearance for the header.
const HERO_FILL: Vector2 = Vector2(0.76, 0.76)
const CLOSE_FILL: Vector2 = Vector2(0.93, 0.80)


class ModelSample:
	var pivot: Node3D
	var resource_path: String
	var status: String = "missing"
	var triangles: int = 0
	var measured_bounds: AABB
	var stage_bounds: AABB
	var corners: PackedVector3Array = PackedVector3Array()

	func report() -> Dictionary:
		var size_m: Vector3 = measured_bounds.size
		return {
			"path": resource_path,
			"status": status,
			"aabb_size_m": [size_m.x, size_m.y, size_m.z] if status == "ok" else null,
			"triangles": triangles if status == "ok" else null,
		}


@onready var _viewport: SubViewport = $CaptureViewport
@onready var _preview: TextureRect = $Preview
@onready var _stage: Node3D = $CaptureViewport/Stage
@onready var _camera: Camera3D = $CaptureViewport/StudioCamera
@onready var _left_title: Label = $CaptureViewport/HUD/Header/Titles/Blender
@onready var _center_title: Label = $CaptureViewport/HUD/Header/Titles/Prop
@onready var _right_title: Label = $CaptureViewport/HUD/Header/Titles/Cloud


func _ready() -> void:
	var out_dir: String = _read_out_dir()
	if not out_dir.is_absolute_path():
		push_error("B2 Compare Studio requires --out-dir <absolute directory>.")
		get_tree().quit(2)
		return
	var mkdir_error: Error = DirAccess.make_dir_recursive_absolute(out_dir)
	if mkdir_error != OK:
		push_error("Could not create %s (%s)." % [out_dir, error_string(mkdir_error)])
		get_tree().quit(2)
		return
	var lock_path: String = out_dir.path_join(".compare_studio.lock")
	var lock_error: Error = DirAccess.make_dir_absolute(lock_path)
	if lock_error != OK:
		push_error("Cannot acquire compare studio lock %s (%s)." % [lock_path, error_string(lock_error)])
		get_tree().quit(2)
		return
	if _has_existing_outputs(out_dir):
		DirAccess.remove_absolute(lock_path)
		get_tree().quit(2)
		return

	var can_capture: bool = DisplayServer.get_name() != "headless"
	if can_capture:
		var window: Window = get_window()
		window.content_scale_size = CAPTURE_SIZE
		window.size = CAPTURE_SIZE
		_preview.texture = _viewport.get_texture()
	_run.call_deferred(out_dir, lock_path, can_capture)


func _has_existing_outputs(out_dir: String) -> bool:
	var dir: DirAccess = DirAccess.open(out_dir)
	if dir == null:
		push_error("Could not open %s." % out_dir)
		return true
	var targets: Array[String] = ["compare_report.json"]
	for prop_id: String in PROP_IDS:
		targets.append("%s_01_hero34.png" % prop_id)
		targets.append("%s_02_closeup.png" % prop_id)
	for file_name: String in targets:
		if dir.file_exists(file_name) or dir.dir_exists(file_name) or dir.is_link(file_name):
			push_error("Refusing to overwrite existing compare output: %s" % out_dir.path_join(file_name))
			return true
	return false


func _read_out_dir() -> String:
	var args: PackedStringArray = OS.get_cmdline_user_args()
	var flag_index: int = args.find("--out-dir")
	if flag_index < 0:
		args = OS.get_cmdline_args()
		flag_index = args.find("--out-dir")
	if flag_index < 0 or flag_index + 1 >= args.size():
		return ""
	var value: String = args[flag_index + 1]
	if value.strip_edges().is_empty() or value.begins_with("--"):
		return ""
	return ProjectSettings.globalize_path(value.replace("\\", "/")).simplify_path()


func _run(out_dir: String, lock_path: String, can_capture: bool) -> void:
	var player: ModelSample = _load_model(_stage, PLAYER_PATH)
	var props: Dictionary[String, Dictionary] = {}
	var failed: bool = false
	for prop_id: String in PROP_IDS:
		var batch: Node3D = Node3D.new()
		_stage.add_child(batch)
		var entry: Dictionary = await _compare_prop(batch, prop_id, player, out_dir, can_capture)
		props[prop_id] = entry
		if entry["capture_status"] == "capture_failed":
			failed = true
		batch.queue_free()
		await get_tree().process_frame

	var report: Dictionary = {
		"resolution": [CAPTURE_SIZE.x, CAPTURE_SIZE.y],
		"rendering_driver": RenderingServer.get_current_rendering_driver_name(),
		"rendering_method": RenderingServer.get_current_rendering_method(),
		"character_reference": player.report(),
		"props": props,
	}
	var report_path: String = out_dir.path_join("compare_report.json")
	# Enable full precision for the measured Godot dimensions.
	var report_bytes: PackedByteArray = (JSON.stringify(report, "\t", true, true) + "\n").to_utf8_buffer()
	var report_error: Error = AtomicFileWriter.write_exclusive_bytes(report_path, report_bytes)
	var written: bool = report_error == OK
	if not written:
		push_error("Could not write %s (%s)." % [report_path, error_string(report_error)])
	var unlock_error: Error = DirAccess.remove_absolute(lock_path)
	if unlock_error != OK:
		push_error("Cannot release compare studio lock %s (%s)." % [lock_path, error_string(unlock_error)])
	get_tree().quit(1 if failed or not written or unlock_error != OK else 0)


func _compare_prop(
	batch: Node3D, prop_id: String, player: ModelSample, out_dir: String, can_capture: bool
) -> Dictionary:
	# The train's -Z nose turns toward the +Z camera, showing the cab and flank together.
	var yaw: float = 125.0 if prop_id == TRAIN_ID else 0.0
	var blender_path: String = "%s/blender/%s.glb" % [PROP_DIR, prop_id]
	var cloud_path: String = "%s/cloud/%s.glb" % [PROP_DIR, prop_id]
	var blender: ModelSample = _load_model(batch, blender_path, yaw)
	var cloud: ModelSample = _load_model(batch, cloud_path, yaw)
	var images: Array[String] = []
	var entry: Dictionary = {
		"blender": blender.report(),
		"cloud": cloud.report(),
		"capture_status": "no_models",
		"images": images,
	}
	if blender.pivot == null and cloud.pivot == null:
		return entry
	if not can_capture:
		entry["capture_status"] = "headless"
		return entry

	_left_title.text = "[方案1] Blender 高精硬表面 + 2K PBR (%s)" % _sample_label(blender)
	_right_title.text = "[方案2] TokenHub HY-3D-3.6 云端 AI (%s)" % _sample_label(cloud)
	var reference: String = "中: 1.76m 角色尺" if player.pivot != null else "角色尺不可用"
	_center_title.text = "%s · 实机 Metal 4.0 同光对比 (%s)" % [prop_id, reference]

	var points: PackedVector3Array = _stage_models(blender, cloud, player)
	var target: Vector3 = _bounds_from_points(points).get_center()
	# Keep the character near screen center even if only one track has a model.
	target.x = 0.0
	var hero_view: Vector3 = Vector3(-0.16, 0.40, 1.0).normalized()
	var close_view: Vector3 = Vector3(-0.06, 0.18, 1.0).normalized()
	if prop_id == TRACK_ID:
		# A straighter view keeps the long rails from crossing behind the character.
		hero_view = Vector3(-0.04, 0.46, 1.0).normalized()
		close_view = Vector3(0.0, 0.32, 1.0).normalized()
	elif prop_id == TRAIN_ID:
		hero_view = Vector3(-0.27, 0.40, 1.0).normalized()
	var hero_tan: float = tan(deg_to_rad(HERO_FOV * 0.5))
	var hero_distance: float = _fit_distance(points, target, hero_view, HERO_FILL, hero_tan)
	_set_camera(target, hero_view, hero_distance, HERO_FOV)
	await _capture_png(out_dir, prop_id + "_01_hero34.png", images)

	# Widen the detail shot only as much as needed to keep both models in frame.
	var max_close_tan: float = tan(deg_to_rad(CLOSE_FOV_LIMIT * 0.5))
	var close_distance: float = maxf(
		hero_distance * CLOSE_DISTANCE_RATIO,
		_fit_distance(points, target, close_view, CLOSE_FILL, max_close_tan)
	)
	var close_tan: float = _fit_tan(points, target, close_view, CLOSE_FILL, close_distance)
	var close_fov: float = rad_to_deg(2.0 * atan(maxf(hero_tan, close_tan)))
	_set_camera(target, close_view, close_distance, close_fov)
	await _capture_png(out_dir, prop_id + "_02_closeup.png", images)
	entry["capture_status"] = "ok" if images.size() == 2 else "capture_failed"
	return entry


func _stage_models(blender: ModelSample, cloud: ModelSample, player: ModelSample) -> PackedVector3Array:
	var max_w: float = maxf(blender.stage_bounds.size.x, cloud.stage_bounds.size.x)
	var offset_x: float = maxf(2.2, max_w * 0.65 + 1.0)
	var points: PackedVector3Array = PackedVector3Array()
	points.append_array(_place_model(blender, -offset_x, 0.0))
	points.append_array(_place_model(cloud, offset_x, 0.0))
	var prop_half_depth: float = maxf(blender.stage_bounds.size.z, cloud.stage_bounds.size.z) * 0.5
	# On deep props, keep the scale reference close enough to the pair for perspective.
	var front_z: float = prop_half_depth * 0.60 + player.stage_bounds.size.z * 0.5 + 0.6
	points.append_array(_place_model(player, 0.0, front_z))
	return points


func _sample_label(sample: ModelSample) -> String:
	match sample.status:
		"ok":
			return "%d tris" % sample.triangles
		"missing":
			return "缺少模型"
		"unimported":
			return "尚未导入"
		_:
			return "模型不可用"


func _load_model(parent: Node3D, path: String, yaw: float = 0.0) -> ModelSample:
	var sample: ModelSample = ModelSample.new()
	sample.resource_path = path
	if not ResourceLoader.exists(path, "PackedScene"):
		if FileAccess.file_exists(path):
			sample.status = "unimported"
		return sample
	var scene: PackedScene = ResourceLoader.load(path, "PackedScene") as PackedScene
	if scene == null:
		sample.status = "load_failed"
		return sample
	var model: Node = scene.instantiate()
	var model_root: Node3D = model as Node3D
	if model_root == null:
		if model != null:
			model.free()
		sample.status = "load_failed"
		return sample

	var pivot: Node3D = Node3D.new()
	parent.add_child(pivot)
	pivot.add_child(model_root)
	_measure_meshes(model_root, sample)
	if sample.corners.is_empty():
		pivot.queue_free()
		sample.status = "no_mesh"
		return sample
	# Report dimensions in the asset's original orientation, before the showcase yaw.
	sample.measured_bounds = _bounds_from_points(sample.corners)
	pivot.rotation_degrees.y = yaw
	var showcase_basis: Basis = pivot.global_basis
	for index: int in range(sample.corners.size()):
		sample.corners[index] = showcase_basis * sample.corners[index]
	sample.stage_bounds = _bounds_from_points(sample.corners)
	sample.pivot = pivot
	sample.status = "ok"
	return sample


func _measure_meshes(node: Node, sample: ModelSample) -> void:
	var mesh_instance: MeshInstance3D = node as MeshInstance3D
	if mesh_instance != null and mesh_instance.mesh != null and mesh_instance.is_visible_in_tree():
		var mesh_bounds: AABB = mesh_instance.get_aabb()
		var mesh_transform: Transform3D = mesh_instance.global_transform
		for index: int in range(8):
			sample.corners.append(mesh_transform * mesh_bounds.get_endpoint(index))
		sample.triangles += _count_triangles(mesh_instance.mesh)
	for child: Node in node.get_children():
		_measure_meshes(child, sample)


func _count_triangles(mesh: Mesh) -> int:
	var array_mesh: ArrayMesh = mesh as ArrayMesh
	if array_mesh == null:
		return floori(float(mesh.get_faces().size()) / 3.0)
	var count: int = 0
	for surface: int in range(array_mesh.get_surface_count()):
		var elements: int = array_mesh.surface_get_array_index_len(surface)
		if elements == 0:
			elements = array_mesh.surface_get_array_len(surface)
		match array_mesh.surface_get_primitive_type(surface):
			Mesh.PRIMITIVE_TRIANGLES:
				count += floori(float(elements) / 3.0)
			Mesh.PRIMITIVE_TRIANGLE_STRIP:
				count += maxi(0, elements - 2)
	return count


func _bounds_from_points(points: PackedVector3Array) -> AABB:
	var bounds: AABB = AABB(points[0], Vector3.ZERO)
	for point: Vector3 in points:
		bounds = bounds.expand(point)
	return bounds


func _place_model(sample: ModelSample, center_x: float, center_z: float) -> PackedVector3Array:
	var points: PackedVector3Array = PackedVector3Array()
	if sample.pivot == null:
		return points
	var center: Vector3 = sample.stage_bounds.get_center()
	var shift: Vector3 = Vector3(
		center_x - center.x, -sample.stage_bounds.position.y, center_z - center.z
	)
	sample.pivot.position = shift
	for point: Vector3 in sample.corners:
		points.append(point + shift)
	return points


func _fit_distance(
	points: PackedVector3Array, target: Vector3, view: Vector3, fill: Vector2, fov_tan: float
) -> float:
	# Perspective projection divides each camera-space point by distance - corner.z.
	var world_to_view: Basis = Basis.looking_at(-view).transposed()
	var distance: float = 0.1
	for point: Vector3 in points:
		var corner: Vector3 = world_to_view * (point - target)
		var required_depth: float = maxf(
			absf(corner.x) / (FRAME_ASPECT * fill.x * fov_tan),
			absf(corner.y) / (fill.y * fov_tan)
		)
		distance = maxf(distance, corner.z + maxf(required_depth, _camera.near * 2.0))
	return distance


func _fit_tan(
	points: PackedVector3Array, target: Vector3, view: Vector3, fill: Vector2, distance: float
) -> float:
	var world_to_view: Basis = Basis.looking_at(-view).transposed()
	var fov_tan: float = 0.0
	for point: Vector3 in points:
		var corner: Vector3 = world_to_view * (point - target)
		var depth: float = distance - corner.z
		var required_tan: float = maxf(
			absf(corner.x) / (FRAME_ASPECT * fill.x * depth),
			absf(corner.y) / (fill.y * depth)
		)
		fov_tan = maxf(fov_tan, required_tan)
	return fov_tan


func _set_camera(target: Vector3, view: Vector3, distance: float, fov_degrees: float) -> void:
	_camera.fov = fov_degrees
	_camera.look_at_from_position(target + view * distance, target)


func _capture_png(out_dir: String, filename: String, images: Array[String]) -> void:
	for _frame: int in range(4):
		await get_tree().process_frame
		await RenderingServer.frame_post_draw
	var image: Image = _viewport.get_texture().get_image()
	if image == null or image.is_empty() or image.get_size() != CAPTURE_SIZE:
		push_error("Could not read the 1600×900 viewport for %s." % filename)
		return
	var path: String = out_dir.path_join(filename)
	var png_bytes: PackedByteArray = image.save_png_to_buffer()
	if png_bytes.is_empty():
		push_error("Could not encode PNG for %s." % path)
		return
	var save_error: Error = AtomicFileWriter.write_exclusive_bytes(path, png_bytes)
	if save_error != OK:
		push_error("Could not save %s (%s)." % [path, error_string(save_error)])
		return
	images.append(filename)
