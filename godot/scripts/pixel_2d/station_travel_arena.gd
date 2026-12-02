extends "res://scripts/pixel_2d/pixel_station_arena.gd"

const Layout = preload("res://scripts/pixel_2d/station_layout.gd")
const Steering = preload("res://scripts/pixel_2d/station_steering.gd")
const Ground = preload("res://scripts/pixel_2d/station_ground.gd")
const Scenery = preload("res://scripts/pixel_2d/station_scenery.gd")

const PUDDLE_LAYOUT := preload("res://assets/pixel_2d/station/puddles.json")
const PUDDLE_ATLAS := preload("res://assets/pixel_2d/station/puddles.png")


func setup(assets: Assets, vfx: Effects) -> void:
	add_to_group(&"station_journey")
	_assets = assets
	effects = vfx
	_reflection_material = ShaderMaterial.new()
	_reflection_material.shader = REFLECTION_SHADER
	var ambient := CanvasModulate.new()
	ambient.color = Color(0.82, 0.87, 0.9)
	add_child(ambient)

	_ground = Ground.new()
	_ground.name = "StationGround"
	_ground.z_index = -4
	add_child(_ground)
	actors_layer = Node2D.new()
	actors_layer.name = "PlatformYSort"
	actors_layer.y_sort_enabled = true
	add_child(actors_layer)
	(_ground as Ground).place_rails(actors_layer)
	Scenery.new().build(self, _ground, actors_layer)

	var wet_layer := Node2D.new()
	wet_layer.name = "Puddles"
	wet_layer.z_index = -2
	add_child(wet_layer)
	var layout: Dictionary = PUDDLE_LAYOUT.data
	var centers: Array = layout.centers_uv
	var cell_size := Vector2i(Assets.point(layout.cell_px))
	var columns := int(layout.columns)
	var water_pixels: Image = PUDDLE_ATLAS.get_image()
	for index: int in range(centers.size()):
		var uv := Assets.point(centers[index])
		var cell := Rect2i(Vector2i(index % columns, floori(float(index) / columns)) * cell_size, cell_size)
		var patch := assets.sprite(PUDDLE_ATLAS, -Vector2(cell_size) * 0.5)
		patch.region_enabled = true
		patch.region_filter_clip_enabled = true
		patch.region_rect = cell
		patch.position = Layout.project(uv.x, uv.y).round()
		patch.clip_children = CanvasItem.CLIP_CHILDREN_AND_DRAW
		wet_layer.add_child(patch)
		puddles.append(patch)
		var mask := BitMap.new()
		mask.create_from_image_alpha(water_pixels.get_region(cell))
		_wet_masks.append(mask)
		_reflections.append({})
	_create_motes()
	_update_motes()


func _update_motes() -> void:
	# Dust drifts through the light around the camera, across the entire station.
	var current_camera := get_viewport().get_camera_2d()
	if current_camera == null:
		return
	var center := current_camera.get_screen_center_position()
	for index: int in range(_motes.size()):
		var seed_value := float(index) * 1.67
		var offset_px := Vector2(
			fposmod(index * 83.0 + _clock * (2.0 + index % 3) - center.x, 492.0) - 246.0,
			fposmod(index * 37.0 + sin(_clock * 0.56 + seed_value) * 8.0 - center.y, 310.0) - 155.0)
		_motes[index].position = (center + offset_px).round()
		_motes[index].self_modulate = Color(0.7, 0.84, 0.82, 0.19 + sin(_clock + seed_value) * 0.13)


func restrict_feet(at: Vector2) -> Vector2:
	return Layout.clamp_feet(at)


func warning_strip(at: Vector2, _radius: float) -> bool:
	return Layout.yellow_exposed(at)


func input_direction(input: Vector2) -> Vector2:
	var projected := Layout.ALONG.normalized() * input.x + Layout.ACROSS.normalized() * input.y
	return projected.normalized() * input.limit_length().length()


func approach(body: CharacterBody2D, goal: Vector2) -> Vector2:
	return Steering.direction(body, goal)
