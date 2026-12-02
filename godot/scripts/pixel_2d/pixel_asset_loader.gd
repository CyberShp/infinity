extends RefCounted

const ROOT := "res://assets/pixel_2d/"
const MANIFEST := "res://assets/pixel_2d/manifest.json"

static var _manifest: Dictionary = {}
var _textures: Dictionary[String, Texture2D] = {}
var _lit: Dictionary[String, CanvasTexture] = {}
var _slices: Dictionary[String, AtlasTexture] = {}
var _cells: Dictionary[String, Dictionary] = {}
var _light_texture: GradientTexture2D
var _unshaded: CanvasItemMaterial
var _glow: CanvasItemMaterial


func manifest() -> Dictionary:
	if _manifest.is_empty():
		var decoded: Variant = JSON.parse_string(FileAccess.get_file_as_string(MANIFEST))
		assert(decoded is Dictionary, "Cannot read the Station Zero pixel manifest.")
		_manifest = decoded
	return _manifest


func asset(group: String, id: String = "") -> Dictionary:
	var section: Dictionary = manifest()[group]
	return section if id.is_empty() else section[id]


func cell(group: String, id: String) -> Dictionary:
	if not _cells.has(group):
		var by_id: Dictionary = {}
		for entry: Dictionary in asset(group)["cells"]:
			by_id[entry["id"]] = entry
		_cells[group] = by_id
	return _cells[group][id]


static func point(values: Array) -> Vector2:
	return Vector2(float(values[0]), float(values[1]))


static func rect(values: Array) -> Rect2:
	return Rect2(float(values[0]), float(values[1]), float(values[2]), float(values[3]))


func texture(file: String) -> Texture2D:
	if not _textures.has(file):
		var path: String = ROOT + file
		var loaded: Texture2D
		if ResourceLoader.exists(path, "Texture2D"):
			loaded = load(path) as Texture2D
		else:
			# Headless checks can read the source PNG before the editor imports it.
			var source := Image.new()
			if source.load_png_from_buffer(FileAccess.get_file_as_bytes(path)) == OK:
				loaded = ImageTexture.create_from_image(source)
		assert(loaded != null, "Missing Station Zero texture: " + path)
		_textures[file] = loaded
	return _textures[file]


func lit(entry: Dictionary) -> CanvasTexture:
	var file: String = entry["albedo"]
	if not _lit.has(file):
		var canvas := CanvasTexture.new()
		canvas.diffuse_texture = texture(file)
		canvas.normal_texture = texture(entry["normal"])
		canvas.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		_lit[file] = canvas
	return _lit[file]


func emission(entry: Dictionary) -> Texture2D:
	if not entry.has("emission"):
		return null
	return texture(entry["emission"])


func slice(group: String, id: String, channel: String = "albedo") -> AtlasTexture:
	var entry: Dictionary = asset(group)
	if not entry.has(channel):
		return null
	var key: String = "%s/%s/%s" % [group, id, channel]
	if not _slices.has(key):
		var atlas := AtlasTexture.new()
		atlas.atlas = texture(entry[channel])
		atlas.region = rect(cell(group, id)["rect_px"])
		atlas.filter_clip = true
		_slices[key] = atlas
	return _slices[key]


func sprite(texture_resource: Texture2D, offset_px: Vector2 = Vector2.ZERO) -> Sprite2D:
	var image := Sprite2D.new()
	image.texture = texture_resource
	image.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	image.centered = false
	image.offset = offset_px
	return image


func region_sprite(entry: Dictionary, region: Rect2) -> Sprite2D:
	var image: Sprite2D = sprite(lit(entry))
	image.region_enabled = true
	image.region_filter_clip_enabled = true
	image.region_rect = region
	return image


func unshaded() -> CanvasItemMaterial:
	if _unshaded == null:
		_unshaded = CanvasItemMaterial.new()
		_unshaded.light_mode = CanvasItemMaterial.LIGHT_MODE_UNSHADED
	return _unshaded


func glow() -> CanvasItemMaterial:
	if _glow == null:
		_glow = CanvasItemMaterial.new()
		_glow.light_mode = CanvasItemMaterial.LIGHT_MODE_UNSHADED
		_glow.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	return _glow


func light_texture() -> GradientTexture2D:
	if _light_texture == null:
		var ramp := Gradient.new()
		ramp.offsets = PackedFloat32Array([0.0, 0.20, 0.52, 0.78, 1.0])
		ramp.colors = PackedColorArray([
			Color.WHITE, Color(1.0, 1.0, 1.0, 0.82), Color(1.0, 1.0, 1.0, 0.39),
			Color(1.0, 1.0, 1.0, 0.10), Color(1.0, 1.0, 1.0, 0.0),
		])
		_light_texture = GradientTexture2D.new()
		_light_texture.gradient = ramp
		_light_texture.width = 256
		_light_texture.height = 256
		_light_texture.fill = GradientTexture2D.FILL_RADIAL
		_light_texture.fill_from = Vector2(0.5, 0.5)
		_light_texture.fill_to = Vector2(1.0, 0.5)
	return _light_texture


func point_light(tint: Color, diameter: float, strength: float) -> PointLight2D:
	var light := PointLight2D.new()
	light.texture = light_texture()
	light.texture_scale = diameter / 256.0
	light.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	light.color = tint
	light.energy = strength
	light.height = 23.0
	return light
