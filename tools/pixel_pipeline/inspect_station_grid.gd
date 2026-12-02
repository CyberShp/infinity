extends SceneTree

# Read only. The accompanying Python tool compares these live transforms with the PNGs.
const Layout = preload("res://scripts/pixel_2d/station_layout.gd")


func _initialize() -> void:
	_inspect.call_deferred()


func xy(point: Vector2) -> Array:
	return [point.x, point.y]


func sprite_data(sprite: Sprite2D) -> Dictionary:
	var texture: Texture2D = sprite.texture
	if texture is CanvasTexture:
		texture = (texture as CanvasTexture).diffuse_texture
	var rect := sprite.region_rect
	return {
		"source": texture.resource_path.trim_prefix("res://assets/pixel_2d/"),
		"rect": [rect.position.x, rect.position.y, rect.size.x, rect.size.y],
		"world": xy(sprite.global_position), "offset": xy(sprite.offset),
		"scale": xy(sprite.global_scale),
	}


func _inspect() -> void:
	var scene: PackedScene = load(ProjectSettings.get_setting("application/run/main_scene"))
	if change_scene_to_packed(scene) != OK:
		quit(1)
		return
	await scene_changed
	var game = current_scene
	var arena: Node2D = game.arena
	if not arena.is_in_group(&"station_journey"):
		push_error("The playable entrance must open Station Zero's long platform.")
		quit(1)
		return
	var report := {"props": [], "floor": [], "shadows": [], "cast": {}, "grid_origin": xy(Layout.project(0, 172)),
		"along": xy(Layout.project(16, 172) - Layout.project(0, 172)),
		"across": xy(Layout.project(0, 188) - Layout.project(0, 172))}
	var ground := arena.get_node("StationGround")
	for child: Node in ground.get_children() + game.arena.actors_layer.get_children():
		if not child is Sprite2D or child.texture == null or not child.region_enabled:
			continue
		var item := sprite_data(child)
		if item.source == "station/platform.png":
			report.floor.append(item)
		elif item.source == "station/scenery_shadow.png":
			report.shadows.append(item)
		elif item.source == "station/scenery.png" and child.material == null:
			var footprint: Node = child.get_node_or_null("Footprint")
			var corners := []
			if footprint != null:
				for shape in footprint.get_children():
					if shape is CollisionPolygon2D:
						for point in shape.polygon:
							corners.append(xy(shape.to_global(point)))
			item["foot"] = corners
			report.props.append(item)
	for name_and_actor: Array in [["linche", game.player], ["lujin", game.ally], ["inspector", game.boss]]:
		var rig = name_and_actor[1].rig
		# Use the same frontal standing frame as the project height measurements.
		rig.pose(Vector2.DOWN, "idle", 0.0)
		report.cast[name_and_actor[0]] = sprite_data(rig.body)
	print("STATION_GRID ", JSON.stringify(report))
	quit()
