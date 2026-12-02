extends RefCounted

const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const Layout = preload("res://scripts/pixel_2d/station_layout.gd")
const ATLAS := {"albedo":"station/scenery.png", "normal":"station/scenery_n.png", "emission":"station/scenery_e.png"}
const MANIFEST := "res://assets/pixel_2d/station/scenery.json"

# The art, foot polygons and opaque projectile silhouettes share the native grid.
var _cover_polygons: Dictionary = {}
var _atlas_image: Image
var _assets := Assets.new()
var _cells: Dictionary
var _ground: Node2D
var _actors: Node2D
var _arena: Node2D


func build(arena: Node2D, ground: Node2D, actors: Node2D) -> void:
	_arena = arena
	_ground = ground
	_actors = actors
	_cells = JSON.parse_string(FileAccess.get_file_as_string(MANIFEST))

	_atlas_image = _assets.texture(ATLAS.albedo).get_image()

	# From the farthest carriage to the near cab. The end face of the nearer
	# module overlaps the coupler, as it would on a single train.
	for u: int in [960, 800, 640, 480]:
		_place("car", u, 32, true)
	_place("cab", 320, 32, true)
	for u: int in [272, 448, 704, 912]:
		_light(u, 48, 35, 128.0, 0.25)

	# The two load-bearing bases run along the same rail axis, seven metres apart.
	_place("pillar", 336, 144)
	_place("pillar", 448, 144)
	_place("gantry", 392, 144)
	_place("extinguisher", 472, 152)
	_light(400, 152, 48, 172.0, 0.55)

	for group: Array in [
		["lamp", 64, 224], ["trunk", 120, 136], ["bench", 176, 136],
		["bench", 536, 128], ["trunk", 592, 136],
		["pier", 656, 112], ["clock", 712, 144], ["bench", 784, 128],
		["bench", 888, 144], ["map", 984, 128], ["trunk", 1008, 152],
		["pier", 1088, 104], ["lamp", 1152, 232], ["relay", 1224, 128],
		["signal", 1320, 112], ["signal_box", 1432, 128],
		["extinguisher", 1504, 144], ["bench", 1584, 128],
		["lamp", 1688, 144], ["pier", 1816, 112], ["map", 1872, 136],
		["relay", 1968, 128], ["relay", 2008, 128],
		["signal", 2080, 232], ["pump", 2192, 144], ["relay", 2280, 128],
		["trunk", 2312, 152], ["service_crate", 2344, 144], ["lamp", 2400, 224], ["shutter", 2504, 120],
		["extinguisher", 2568, 128], ["service_underpass", 2536, 98],
	]:
		_place(group[0], group[1], group[2])

	for at: Vector2 in [Vector2(64,224), Vector2(1152,232), Vector2(1688,152), Vector2(2400,224)]:
		_light(at.x, at.y, 53.0, 143.0, 0.52)
	_light(1434, 145, 34.0, 164.0, 0.56)
	_light(2503, 137, 66.0, 126.0, 0.42)


func _place(id: String, u: float, v: float, background: bool = false) -> void:
	var cell: Dictionary = _cells[id]
	var rect := Assets.rect(cell.rect)
	var anchor := Assets.point(cell.anchor_px)
	var span := Assets.point(cell.footprint_tiles) * 16.0
	var image := _assets.region_sprite(ATLAS, rect)
	image.name = id
	image.offset = -anchor
	# Placement is authored by centre. Pivot, Y sort and collision use the closest corner.
	image.position = Layout.project(u - span.x * 0.5, v + span.y * 0.5)
	var parent := _ground if background else _actors
	parent.add_child(image)
	if cell.emits:
		var overlay := _assets.sprite(_assets.emission(ATLAS), -anchor)
		overlay.region_enabled = true
		overlay.region_filter_clip_enabled = true
		overlay.region_rect = rect
		overlay.material = _assets.unshaded()
		image.add_child(overlay)
	if background:
		return
	if id != "gantry":
		var footprint := PackedVector2Array()
		for xy: Array in cell.footprint_polygon_px:
			footprint.append(Assets.point(xy) - anchor)
		_collision(image, [footprint], 1, "Footprint")
	if cell.has("shadow_rect"):
		var shade := _assets.sprite(_assets.texture("station/scenery_shadow.png"), -Assets.point(cell.shadow_anchor_px))
		shade.region_enabled = true
		shade.region_filter_clip_enabled = true
		shade.region_rect = Assets.rect(cell.shadow_rect)
		shade.material = _assets.unshaded()
		shade.position = image.position
		_ground.add_child(shade)
	if not _cover_polygons.has(id):
		var mask := BitMap.new()
		mask.create_from_image_alpha(_atlas_image.get_region(Rect2i(rect)), 0.55)
		var polygons: Array = []
		for outline: PackedVector2Array in mask.opaque_to_polygons(Rect2i(Vector2i.ZERO, Vector2i(rect.size)), 1.15):
			if outline.size() < 3:
				continue
			for i: int in range(outline.size()):
				outline[i] -= anchor
			polygons.append(outline)
		_cover_polygons[id] = polygons
	_collision(image, _cover_polygons[id], 4, "ProjectileCover")


func _collision(image: Sprite2D, polygons: Array, layer: int, label: String) -> void:
	var body := StaticBody2D.new()
	body.name = label
	body.collision_layer = layer
	body.collision_mask = 0
	for points: PackedVector2Array in polygons:
		var polygon := CollisionPolygon2D.new()
		polygon.polygon = points
		body.add_child(polygon)
	image.add_child(body)


func _light(u: float, v: float, height: float, diameter: float, energy: float) -> void:
	_arena.call("_light", _ground, Layout.project(u, v) - Vector2(0, height), diameter, energy)
