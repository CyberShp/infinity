extends "res://scripts/pixel_2d/pixel_main.gd"

const Layout = preload("res://scripts/pixel_2d/station_layout.gd")
const TravelAssets = preload("res://scripts/pixel_2d/station_travel_assets.gd")
const TravelArena = preload("res://scripts/pixel_2d/station_travel_arena.gd")
const RouteHud = preload("res://scripts/pixel_2d/station_travel_hud.gd")
const LOOK_OFFSET := Vector2(10, -48)
const EXIT_UV := Vector2(2505, 151)
const EXIT_RANGE := 44.0

var inspector_cleared := false
var _route_hud: RouteHud


func _init() -> void:
	assets_script = TravelAssets
	arena_script = TravelArena
	hud_script = RouteHud
	pixel_scale = 3
	player_start = Layout.project(288, 178)
	ally_start = Layout.project(339, 202)
	boss_start = Layout.project(1400, 167)
	_camera_center = player_start + LOOK_OFFSET
	capture_files = ["01_west_arrival.png", "02_waiting_platform.png", "03_signal_encounter.png", "04_east_maintenance.png", "05_inspection_walkway.png"]


func _ready() -> void:
	super._ready()
	_route_hud = hud as RouteHud
	boss.encounter_changed.connect(_route_hud.set_encounter)
	player.facing = Layout.ALONG.normalized()
	_pose(player, player_start, player.facing)
	_route_hud.update_route(Layout.unproject(player_start).x, false, false)
	camera.force_update_scroll()


func _clamp_camera(center: Vector2) -> Vector2:
	# Keep the lens near the station at the two ends, while allowing the track
	# and the retaining wall to fill the frame on either side of the island.
	var uv := Layout.unproject(center)
	return Layout.project(clampf(uv.x, 52.0, 2548.0), clampf(uv.y, 50.0, 392.0))


func _process(delta: float) -> void:
	if not _staging:
		_clock += delta
		_shake = move_toward(_shake, 0.0, delta * 19.0)
		var look: Vector2 = player.global_position + LOOK_OFFSET + Vector2(player.facing.x * 13.0, 0.0)
		_camera_center = _camera_center.lerp(_clamp_camera(look), 1.0 - exp(-delta * 5.0))
		var jitter := Vector2(sin(_clock * 75.0), cos(_clock * 92.0)) * _shake
		camera.position = (_camera_center + jitter).round()
		var uv := Layout.unproject(player.position)
		_route_hud.update_route(uv.x, inspector_cleared, _at_exit(), uv.y > Layout.WALK_V_MAX + 6)
	sync_reflections()


func _finish(victory: bool) -> void:
	if not victory:
		super._finish(false)
		return
	inspector_cleared = true
	boss.hide()
	_route_hud.set_encounter(false)


func _at_exit() -> bool:
	return player.position.distance_to(Layout.project(EXIT_UV.x, EXIT_UV.y)) <= EXIT_RANGE


func use_rescue_or_seal() -> bool:
	if not ally.downed and inspector_cleared and _at_exit():
		super._finish(true)
		return true
	return super.use_rescue_or_seal()


func stage_capture(index: int) -> bool:
	if index < 0 or index >= capture_files.size():
		return false
	_freeze_for_capture()
	effects.clear_effects()
	hud.broadcast("")
	_route_hud.set_encounter(index == 2)
	var stations := [Layout.unproject(player_start).x, 843.0, 1400.0, 2470.0, 1922.0]
	var u: float = stations[index]
	var center := Layout.project(u, 176)
	camera.zoom = Vector2.ONE
	camera.position = (center + LOOK_OFFSET).round()
	_pose(player, Layout.project(u - 16, 197), Layout.ALONG)
	_pose(ally, Layout.project(u + 22, 164), Layout.ALONG)
	_pose(boss, boss_start, Vector2.LEFT)
	if index == 0:
		_pose(player, player_start, player.facing)
		_pose(ally, ally_start, Vector2.RIGHT)
	if index == 2:
		_pose(player, center + Vector2(-44, 22), Vector2.RIGHT, "attack")
		_pose(ally, center + Vector2(-7, 39), Vector2.UP, "attack")
		_pose(boss, center + Vector2(22, 0), Vector2.LEFT, "attack")
		var contact := center + Vector2(-13, -12)
		effects.animate("xiaolian_slash", contact, -0.25, 1.15)
		effects.animate("parry_starburst", contact + Vector2(9, -2), 0.0, 0.76)
		effects.set_telegraph(boss.position, boss.position.direction_to(player.position), false, 0.72)
	if index == 3:
		camera.position = (Layout.project(u, 156) + Vector2(-10, -51)).round()
	if index == 4:
		center = Layout.project(u, 365)
		camera.position = (center + Vector2(0, -53)).round()
		_pose(player, center, Layout.ALONG)
		_pose(ally, center - Layout.ALONG * 44.0, Layout.ALONG)
	_route_hud.update_route(u, index >= 3, false, index == 4)
	hud.frame_capture(index != 0)
	effects.advance_effects(0.11)
	sync_reflections()
	camera.force_update_scroll()
	return true
