extends SceneTree

const Journey = preload("res://scripts/pixel_2d/station_journey.gd")
const Layout = preload("res://scripts/pixel_2d/station_layout.gd")
class RuntimeErrors extends Logger:
	var count := 0

	func _log_error(_function: String, _file: String, _line: int, _code: String, _rationale: String,
			_editor_notify: bool, type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		if type in [Logger.ERROR_TYPE_SCRIPT, Logger.ERROR_TYPE_SHADER]:
			count += 1

var _errors := RuntimeErrors.new()
var game: Journey
var failed := 0


func _initialize() -> void:
	OS.add_logger(_errors)
	_run.call_deferred()


func _run() -> void:
	var watchdog := create_timer(90.0)
	watchdog.timeout.connect(func() -> void:
		printerr("Station journey timed out before reaching the east exit")
		quit(1)
	)
	var entry: String = ProjectSettings.get_setting("application/run/main_scene")
	var scene := load(entry) as PackedScene
	game = scene.instantiate() as Journey
	if game == null:
		printerr("Default entry did not instantiate the full station")
		quit(1)
		return
	root.add_child(game)
	await physics_frame
	if game.player == null or game.boss == null or game.ally == null:
		printerr("Station did not finish initializing")
		quit(1)
		return
	var tile := Layout.project(0, 172)
	_check(Layout.project(16, 172) - tile == Vector2(16, -8), "one metre along the platform")
	_check(Layout.project(0, 188) - tile == Vector2(16, 8), "one metre across the platform")
	_check(game.world.size == Vector2i(480, 300), "480 × 300 native world")
	_check(not game.boss.engaged, "station guard stays at his post on arrival")
	_test_cast()
	var start := game.camera.position
	await _walk_to(&"move_left", Vector2(8, 178))
	_check(absf(Layout.unproject(game.player.position).x - 8.0) < 2.5, "western buffer stop")
	await _walk_to(&"move_right", Vector2(880, 178))
	_check(game.camera.position.distance_to(start) > 450.0, "camera follows across the waiting area")
	_check(not game.boss.engaged and game.player.position.distance_to(game.ally.position) < 85, "ally accompanies exploration")
	await _walk_to(&"move_right", Vector2(1280, 178))
	_check(game.boss.engaged, "the central post triggers the encounter")
	await _walk_to(&"move_left", Vector2(990, 178))
	_check(not game.boss.engaged, "retreat releases the encounter")
	await _walk_to(&"move_right", Vector2(1350, 178))
	_check(game.boss.engaged, "the guard can engage again")
	# End the fight through its ordinary damage/defeat signal and then walk the east route.
	game.boss.receive_hit(game.boss.MAX_HP * 2, 0.0, Vector2.ZERO)
	_check(game.inspector_cleared and not game._finished, "winning unlocks onward travel")
	await _walk_to(&"move_right", Vector2(1819, 178))
	await _walk_to(&"move_down", Vector2(1819, 365))
	await _walk_to(&"move_right", Vector2(2043, 365))
	await _walk_to(&"move_up", Vector2(2043, 178))
	await _walk_to(&"move_right", Vector2(2505, 178))
	_check(game._at_exit(), "the exit interaction is in reach of its doorway")
	Input.action_press("rescue_skill")
	await physics_frame
	await physics_frame
	Input.action_release("rescue_skill")
	_check(game._finished and game.hud._summary.visible, "normal E input boards the exit")
	game.free()
	OS.remove_logger(_errors)
	_check(_errors.count == 0, "the playthrough completed without script or shader errors")
	if failed == 0:
		print("PASS station journey: west end, four zones, encounter, both bridges, east exit")
	quit(0 if failed == 0 else 1)


func _test_cast() -> void:
	for character: String in ["linche", "lujin", "inspector"]:
		var data := game.assets.asset("characters", character)
		var sprite: Image = game.assets.texture(data.albedo).get_image()
		var frame := Rect2i(Vector2i.ZERO, Vector2i(game.assets.point(data.cell_size_px)))
		var standing_height := sprite.get_region(frame).get_used_rect().size.y
		_check(standing_height == roundi(float(data.height_m) * Layout.HEIGHT_PX_PER_METER),
			"native %s stands at its design height" % character)
	var player := game.player
	_check(player.switch_weapon(2), "journey equips the native-resolution carbine")
	for direction: Vector2 in [Vector2.RIGHT, Vector2.LEFT, Vector2.UP, Vector2.DOWN]:
		player.rig.pose(direction, "attack", 0, 0.7)
		var gun := game.assets.cell("weapons", player.rig.right_weapon)
		var cell := game.assets.cell("weapons", gun.direction_cells.get(player.rig.facing, gun.id))
		var image: Sprite2D = player.rig.weapon_sprite
		var support := image.to_global(game.assets.point(cell.support_pivot_px) + image.offset)
		_check(support.distance_to(player.rig.hand_position("left")) <= 1.5,
			"native supporting grip is aligned while facing %s" % direction)
	_check(player.switch_weapon(0), "journey restores the default sword")


func _walk_to(action: StringName, target: Vector2) -> void:
	Input.action_press(action)
	var arrived := false
	for tick: int in range(1750):
		await physics_frame
		var feet := Layout.unproject(game.player.position)
		if feet.distance_to(target) < 2.5:
			arrived = true
			break
		var companion: Vector2 = game.ally.position
		if companion.distance_to(Layout.clamp_feet(companion)) > 0.05:
			_check(false, "the companion left the walkable surface")
			break
	Input.action_release(action)
	_check(arrived, "%s reached %s, actual %s" % [action, target, Layout.unproject(game.player.position)])


func _check(condition: bool, detail: String) -> void:
	if not condition:
		push_error(detail)
		failed += 1
