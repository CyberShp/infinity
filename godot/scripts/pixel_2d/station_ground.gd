extends Node2D

# The imported strips are cuts from one continuous painting, including the normal map.
# Shifting their origins vertically keeps the long diagonal station inside one small atlas.
const STATION_COLOR := preload("res://assets/pixel_2d/station/platform.png")
const STATION_NORMAL := preload("res://assets/pixel_2d/station/platform_n.png")
const RAILS := preload("res://assets/pixel_2d/station/rails/manifest.json")
const RAIL_ATLAS := preload("res://assets/pixel_2d/station/rails/rails.png")
const Layout = preload("res://scripts/pixel_2d/station_layout.gd")
const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const STRIP_WIDTH := 512
const BAND_HEIGHT := 1248
const STRIP_COUNT := 7
const FIRST_X := -256


func _ready() -> void:
	var surface := CanvasTexture.new()
	surface.diffuse_texture = STATION_COLOR
	surface.normal_texture = STATION_NORMAL
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	for index: int in range(STRIP_COUNT):
		var strip := Sprite2D.new()
		strip.centered = false
		strip.texture = surface
		strip.region_enabled = true
		strip.region_rect = Rect2(index * STRIP_WIDTH, 0, STRIP_WIDTH, BAND_HEIGHT)
		var x: int = FIRST_X + index * STRIP_WIDTH
		strip.position = Vector2(x, floori(1020.0 - (x - 160) * 0.5) - 696)
		add_child(strip)


func place_rails(layer: Node2D) -> void:
	var manifest: Dictionary = RAILS.data
	for part: String in manifest.placements_uv:
		var cell: Dictionary = manifest.assets[part]
		for placement: Array in manifest.placements_uv[part]:
			var rail := Sprite2D.new()
			rail.name = "GalleryRail_" + part
			rail.texture = RAIL_ATLAS
			rail.centered = false
			rail.region_enabled = true
			rail.region_filter_clip_enabled = true
			rail.region_rect = Assets.rect(cell.rect)
			rail.offset = -Assets.point(cell.anchor_px)
			rail.position = Layout.project(placement[0], placement[1]).round()
			layer.add_child(rail, true)
