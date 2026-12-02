extends Node2D

const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const ActorRig = preload("res://scripts/pixel_2d/pixel_actor_rig.gd")
const Effects = preload("res://scripts/pixel_2d/pixel_vfx.gd")
const REFLECTION_SHADER = preload("res://shaders/pixel_puddle_ripple.gdshader")
const WORLD_SIZE := Vector2(720, 450)
const STATION_AMBIENT := Color(0.80, 0.85, 0.87)
const WARM := Color(1.0, 0.72, 0.43)

class Reflection:
	var mirror: Node2D
	var glow: Sprite2D
	var copies: Array[Sprite2D] = []

var actors_layer: Node2D
var puddles: Array[Sprite2D] = []
var effects: Effects
var _assets: Assets
var _ground: Node2D
var _reflections: Array[Dictionary] = []
var _wet_masks: Array[BitMap] = []
var _footprints: Array[Rect2] = []
var _north_lip_y0: float
var _south_lip_y0: float
var _walk_graphs: Dictionary = {}
var _reflection_material: ShaderMaterial
var _motes: Array[Sprite2D] = []
var _clock: float = 0.0


func setup(assets: Assets, vfx: Effects) -> void:
	_assets = assets
	effects = vfx
	_reflection_material = ShaderMaterial.new()
	_reflection_material.shader = REFLECTION_SHADER

	var ambient := CanvasModulate.new()
	ambient.color = STATION_AMBIENT
	add_child(ambient)
	_ground = Node2D.new()
	_ground.name = "StationGround"
	_ground.z_index = -4
	add_child(_ground)
	actors_layer = Node2D.new()
	actors_layer.name = "PlatformYSort"
	actors_layer.y_sort_enabled = true
	add_child(actors_layer)

	var layout: Dictionary = assets.manifest().station_layout
	_north_lip_y0 = layout.north_lip_y0
	_south_lip_y0 = layout.south_lip_y0
	_prop(_ground, "station_plate", Assets.point(assets.asset("props", "station_plate").at_px))
	for source: Dictionary in layout.lights:
		_light(self, Assets.point(source.at_px), source.diameter_px, source.energy)
	var wet_layer := Node2D.new()
	wet_layer.name = "Puddles"
	wet_layer.z_index = -2
	add_child(wet_layer)
	for index: int in range(4):
		var id := "puddle_%d" % index
		var entry: Dictionary = _assets.asset("props", id)
		var puddle := _prop(wet_layer, id, Assets.point(entry.at_px))
		puddle.clip_children = CanvasItem.CLIP_CHILDREN_AND_DRAW
		puddles.append(puddle)
		_reflections.append({})
		var wet := BitMap.new()
		wet.create_from_image_alpha(_assets.texture(entry.albedo).get_image())
		_wet_masks.append(wet)

	for placement: Dictionary in layout.placements:
		var at := Assets.point(placement.at_px)
		var prop := _prop(actors_layer, placement.id, at, placement.get("sort_y_px", at.y))
		var entry := assets.asset("props", placement.id)
		if not entry.get("shot_cover_polygon_px", []).is_empty():
			var footprint := _collision_polygon(prop, "Footprint", 1, entry.footprint_polygon_px)
			var bounds := Rect2(prop.position + footprint[0], Vector2.ZERO)
			for vertex: Vector2 in footprint:
				bounds = bounds.expand(prop.position + vertex)
			_footprints.append(bounds)
			_collision_polygon(prop, "ProjectileCover", 4, entry.shot_cover_polygon_px)
			for contact: Array in entry.get("contact_polygons_px", [entry.footprint_polygon_px]):
				var shadow := Polygon2D.new()
				shadow.polygon = _sprite_polygon(prop, contact)
				shadow.position = prop.position + Vector2(2, 1)
				shadow.color = Color(0.063, 0.122, 0.145, 0.42)
				_ground.add_child(shadow)
	_create_motes()
	_update_motes()


func _prop(parent: Node2D, id: String, at: Vector2, sort_y: float = NAN) -> Sprite2D:
	var entry: Dictionary = _assets.asset("props", id)
	var sort_point := at if is_nan(sort_y) else Vector2(at.x, sort_y)
	# Wall fittings sort with the front of their supporting column. Keep
	# their drawn pixels and collision attached to the original floor anchor.
	var offset_px := at - sort_point - Assets.point(entry.anchor_px)
	var image := _assets.sprite(_assets.lit(entry), offset_px)
	image.name = id
	image.position = sort_point
	parent.add_child(image)
	var emission: Texture2D = _assets.emission(entry)
	if emission != null:
		var overlay := _assets.sprite(emission, offset_px)
		overlay.material = _assets.unshaded()
		image.add_child(overlay)
	return image


func _collision_polygon(image: Sprite2D, label: String, layer: int, pixels: Array) -> PackedVector2Array:
	var body := StaticBody2D.new()
	body.name = label
	body.collision_layer = layer
	body.collision_mask = 0
	var shape := CollisionPolygon2D.new()
	shape.polygon = _sprite_polygon(image, pixels)
	body.add_child(shape)
	image.add_child(body)
	return shape.polygon


func _sprite_polygon(image: Sprite2D, pixels: Array) -> PackedVector2Array:
	var points := PackedVector2Array()
	for pixel: Array in pixels:
		points.append(Assets.point(pixel) + image.offset)
	return points


func _light(parent: Node2D, at: Vector2, diameter: float, strength: float) -> void:
	var light: PointLight2D = _assets.point_light(WARM, diameter, strength)
	light.position = at
	light.height = 40.0
	parent.add_child(light)


func _create_motes() -> void:
	var dot := Image.create_empty(1, 1, false, Image.FORMAT_RGBA8)
	dot.fill(Color.WHITE)
	var pixel := ImageTexture.create_from_image(dot)
	for index: int in range(9):
		var mote := _assets.sprite(pixel)
		mote.material = _assets.glow()
		mote.z_index = 5
		add_child(mote)
		_motes.append(mote)


func _process(delta: float) -> void:
	_clock += delta
	_update_motes()


func _update_motes() -> void:
	for index: int in range(_motes.size()):
		var seed: float = float(index) * 1.67
		var mote: Sprite2D = _motes[index]
		mote.position = Vector2(
			fposmod(107.0 + index * 83.0 + _clock * (2.0 + index % 3), WORLD_SIZE.x),
			81.0 + index * 37.0 + sin(_clock * 0.56 + seed) * 8.0
		).round()
		mote.self_modulate = Color(0.58, 0.80, 0.77, 0.22 + sin(_clock * 1.7 + seed) * 0.12)


func sync_reflections(actors: Array) -> void:
	for rig: ActorRig in actors:
		var sources: Array[Sprite2D] = rig.reflection_sources()
		var inverse := Transform2D(0.0, -rig.global_position)
		var light: PointLight2D = rig.weapon_light
		for index: int in range(puddles.size()):
			var puddle: Sprite2D = puddles[index]
			var by_actor: Dictionary = _reflections[index]
			var key: int = rig.get_instance_id()
			if not by_actor.has(key):
				by_actor[key] = _make_reflection(puddle)
			var reflection: Reflection = by_actor[key]
			var feet: Vector2 = puddle.to_local(rig.global_position.round())
			var bounds: Rect2 = puddle.get_rect()
			reflection.mirror.position = feet + Vector2(0, 2)
			reflection.mirror.visible = rig.is_visible_in_tree() and bounds.intersects(
				Rect2(feet - Vector2(76, 2), Vector2(152, 105)))
			# Mirror the actual lamp/blade across the foot line, using the same
			# foreshortening as its sprite. The parent clips the colored light too.
			var lamp_offset: Vector2 = light.global_position - rig.global_position
			reflection.glow.position = reflection.mirror.position + lamp_offset * Vector2(1, -0.80)
			reflection.glow.visible = light.enabled and reflection.mirror.visible
			reflection.glow.self_modulate = Color(light.color, minf(0.38, light.energy * 0.22))
			if not reflection.mirror.visible:
				continue
			while reflection.copies.size() < sources.size():
				var copy: Sprite2D = _assets.sprite(null)
				copy.material = _reflection_material
				reflection.mirror.add_child(copy)
				reflection.copies.append(copy)
			for slot: int in range(reflection.copies.size()):
				var copy: Sprite2D = reflection.copies[slot]
				copy.visible = slot < sources.size()
				if copy.visible:
					var source: Sprite2D = sources[slot]
					copy.texture = source.texture
					copy.offset = source.offset
					copy.centered = source.centered
					copy.flip_h = source.flip_h
					copy.flip_v = source.flip_v
					copy.region_enabled = source.region_enabled
					copy.region_rect = source.region_rect
					copy.region_filter_clip_enabled = true
					copy.transform = inverse * source.global_transform
					copy.self_modulate = Color(source.self_modulate, source.self_modulate.a * 0.56)


func _make_reflection(puddle: Sprite2D) -> Reflection:
	var reflection := Reflection.new()
	reflection.mirror = Node2D.new()
	reflection.mirror.name = "Mirror"
	reflection.mirror.scale.y = -0.80
	puddle.add_child(reflection.mirror, true)
	reflection.glow = Sprite2D.new()
	reflection.glow.texture = _assets.light_texture()
	reflection.glow.scale = Vector2(0.25, 0.10)
	reflection.glow.material = _assets.glow()
	puddle.add_child(reflection.glow)
	return reflection


func spawn_puddle_ripple(at: Vector2) -> void:
	for index: int in range(puddles.size()):
		var puddle: Sprite2D = puddles[index]
		var pixel := Vector2i((puddle.to_local(at) - puddle.offset).floor())
		var mask: BitMap = _wet_masks[index]
		if Rect2i(Vector2i.ZERO, mask.get_size()).has_point(pixel) and mask.get_bitv(pixel):
			effects.animate("puddle_ripple", at, 0.0, 0.62)
			return


# Both tactile strips follow the same (-2, +1) station axis as the rails.
func restrict_feet(at: Vector2) -> Vector2:
	var x := clampf(at.x, 16.0, WORLD_SIZE.x - 16.0)
	var north := maxf(5.0, _north_lip_y0 - x * 0.5 + 3.0)
	var south := minf(WORLD_SIZE.y - 5.0, _south_lip_y0 - x * 0.5 - 3.0)
	return Vector2(x, clampf(at.y, north, south))


func input_direction(input: Vector2) -> Vector2:
	return input


func warning_strip(at: Vector2, radius: float) -> bool:
	var depth := at.y + at.x * 0.5
	return minf(depth - _north_lip_y0, _south_lip_y0 - depth) <= 15.0 + radius


func approach(body: CharacterBody2D, goal: Vector2) -> Vector2:
	var start := body.global_position
	goal = restrict_feet(goal)
	if _can_walk(body, start, goal):
		return start.direction_to(goal)
	# Columns and seats are stationary. Cache corner-to-corner visibility for
	# each foot radius, and connect only the two moving endpoints of each chase.
	var radius: float = 9.0
	for child: Node in body.get_children():
		if child is CollisionShape2D and child.shape is CircleShape2D:
			radius = child.shape.radius
			break
	if not _walk_graphs.has(radius):
		_walk_graphs[radius] = _make_walk_graph(body, radius)
	var graph: AStar2D = _walk_graphs[radius]
	var corners := graph.get_point_ids()
	graph.add_point(0, start)
	graph.add_point(1, goal)
	for id: int in corners:
		var corner := graph.get_point_position(id)
		if _can_walk(body, start, corner):
			graph.connect_points(0, id)
		if _can_walk(body, corner, goal):
			graph.connect_points(id, 1)
	var path := graph.get_point_path(0, 1, true)
	graph.remove_point(0)
	graph.remove_point(1)
	return start.direction_to(path[1]) if path.size() > 1 else Vector2.ZERO


func _make_walk_graph(body: CharacterBody2D, radius: float) -> AStar2D:
	var graph := AStar2D.new()
	var id: int = 2
	for footprint: Rect2 in _footprints:
		var margin := footprint.grow(radius + 3.0)
		for point: Vector2 in [
			margin.position, Vector2(margin.end.x, margin.position.y),
			margin.end, Vector2(margin.position.x, margin.end.y),
		]:
			if restrict_feet(point).is_equal_approx(point):
				graph.add_point(id, point)
				id += 1
	var ids := graph.get_point_ids()
	for a: int in ids:
		for b: int in ids:
			if a < b and _can_walk(body, graph.get_point_position(a), graph.get_point_position(b)):
				graph.connect_points(a, b)
	return graph


func _can_walk(body: CharacterBody2D, from: Vector2, to: Vector2) -> bool:
	var placement: Transform2D = body.global_transform
	placement.origin = from
	return not body.test_move(placement, to - from, null, 0.1)


func clear_between(from: Vector2, to: Vector2) -> bool:
	var ray := PhysicsRayQueryParameters2D.create(from, to, 1)
	ray.hit_from_inside = true
	return get_world_2d().direct_space_state.intersect_ray(ray).is_empty()


static func combat_vector(vector: Vector2) -> Vector3:
	return Vector3(vector.x, 0.0, vector.y)
