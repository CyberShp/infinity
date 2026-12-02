extends "res://scripts/pixel_2d/pixel_asset_loader.gd"

const STATION_CAST = preload("res://assets/pixel_2d/station/cast/manifest.json")
var _station_manifest: Dictionary


func manifest() -> Dictionary:
	if _station_manifest.is_empty():
		_station_manifest = super.manifest().merged(STATION_CAST.data, true)
	return _station_manifest
