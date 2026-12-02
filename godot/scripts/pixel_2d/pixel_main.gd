extends Node

const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const Arena = preload("res://scripts/pixel_2d/pixel_station_arena.gd")
const Player = preload("res://scripts/pixel_2d/pixel_player.gd")
const Ally = preload("res://scripts/pixel_2d/pixel_ally_lujin.gd")
const Boss = preload("res://scripts/pixel_2d/pixel_boss_inspector.gd")
const Effects = preload("res://scripts/pixel_2d/pixel_vfx.gd")
const Hud = preload("res://scripts/pixel_2d/pixel_hud.gd")
const MathRules = preload("res://scripts/combat/combat_math.gd")
const Writer = preload("res://scripts/tools/atomic_file_writer.gd")
const LOGICAL_SIZE := Vector2i(720, 450)
const CAPTURE_SIZE := Vector2i(1440, 900)
const PIXEL_SCALE := 2
const CAPTURE_FLAG := "--verify-capture"
const CAPTURE_FILES: Array[String] = [
	"01_pixel_b2_overview.png",
	"02_pixel_combat_clash.png",
	"03_pixel_weapons_and_rescue.png",
	"04_pixel_closeup_zoom.png",
]
const WEAPON_ACTIONS: Array[StringName] = [&"module_slot_1", &"module_slot_2", &"module_slot_3"]

# The compact duel and the full station share the same combat loop.
var assets_script: Script = Assets
var arena_script: Script = Arena
var hud_script: Script = Hud
var capture_files: Array[String] = CAPTURE_FILES
var player_start: Vector2
var ally_start: Vector2
var boss_start: Vector2
var pixel_scale := PIXEL_SCALE

var assets: Assets
var world: SubViewport
var screen: SubViewportContainer
var arena: Arena
var player: Player
var ally: Ally
var boss: Boss
var effects: Effects
var camera: Camera2D
var hud: Hud
var _camera_center := Vector2(360, 225)
var _shake: float = 0.0
var _clock: float = 0.0
var _finished: bool = false
var _staging: bool = false


func _ready() -> void:
	assets = assets_script.new()
	if arena_script == Arena:
		var starts: Dictionary = assets.manifest().station_layout.actor_starts
		player_start = Assets.point(starts.linche)
		ally_start = Assets.point(starts.lujin)
		boss_start = Assets.point(starts.inspector)
	_build_viewport()
	effects = Effects.new()
	effects.name = "PixelVfx"
	effects.assets = assets
	world.add_child(effects)
	arena = arena_script.new()
	arena.name = "B2StationArena"
	world.add_child(arena)
	arena.setup(assets, effects)

	boss = Boss.new()
	boss.name = "InspectorZero"
	boss.position = boss_start
	arena.actors_layer.add_child(boss)
	boss.setup(assets, effects, arena)

	player = Player.new()
	player.name = "LinChe"
	player.position = player_start
	arena.actors_layer.add_child(player)
	player.setup(assets, arena, boss, effects)

	ally = Ally.new()
	ally.name = "LuJin"
	ally.position = ally_start
	arena.actors_layer.add_child(ally)
	ally.setup(assets, arena, boss, effects)
	_pose(player, player_start, Vector2(0.65, -0.76))
	_pose(ally, ally_start, Vector2.RIGHT)
	ally.player = player
	boss.player = player
	boss.ally = ally

	camera = Camera2D.new()
	camera.name = "Camera2D"
	camera.position = _camera_center
	world.add_child(camera)
	camera.make_current()
	hud = hud_script.new()
	hud.name = "PixelHud"
	add_child(hud)
	hud.setup(assets)
	_connect_combat()

	var args: PackedStringArray = OS.get_cmdline_user_args()
	var capture_index: int = args.find(CAPTURE_FLAG)
	if capture_index >= 0:
		var directory := args[capture_index + 1] if capture_index + 1 < args.size() else ""
		if directory.strip_edges().is_empty() or directory.begins_with("--"):
			push_error("Usage: --verify-capture <output_dir>")
			get_tree().quit(2)
			return
		_freeze_for_capture()
		_capture.call_deferred(directory)


func _build_viewport() -> void:
	screen = SubViewportContainer.new()
	screen.name = "PixelScreen"
	screen.size = Vector2(CAPTURE_SIZE)
	screen.mouse_filter = Control.MOUSE_FILTER_IGNORE
	screen.focus_mode = Control.FOCUS_NONE
	screen.stretch = true
	screen.stretch_shrink = pixel_scale
	screen.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	add_child(screen)
	screen.set_anchors_preset(Control.PRESET_CENTER, true)
	screen.offset_left = -CAPTURE_SIZE.x * 0.5
	screen.offset_right = CAPTURE_SIZE.x * 0.5
	screen.offset_top = -CAPTURE_SIZE.y * 0.5
	screen.offset_bottom = CAPTURE_SIZE.y * 0.5

	world = SubViewport.new()
	world.name = "PixelWorld"
	world.size = CAPTURE_SIZE / pixel_scale
	world.disable_3d = true
	world.snap_2d_transforms_to_pixel = true
	world.snap_2d_vertices_to_pixel = true
	world.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_NEAREST
	world.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	world.handle_input_locally = false
	screen.add_child(world)


func _connect_combat() -> void:
	player.stats_changed.connect(hud.update_player.bind(player))
	player.weapon_changed.connect(hud.show_weapon.bind(player))
	player.parry_succeeded.connect(func() -> void: _shake = 4.0)
	player.died.connect(_finish.bind(false))
	ally.stats_changed.connect(hud.update_ally.bind(ally))
	boss.stats_changed.connect(hud.update_boss.bind(boss))
	boss.broadcast_changed.connect(hud.broadcast)
	boss.strike_requested.connect(_resolve_strike)
	boss.defeated.connect(_finish.bind(true))
	hud.update_player(player)
	hud.show_weapon(player.weapon_slot, player)
	hud.update_ally(ally)
	hud.update_boss(boss)


func _physics_process(_delta: float) -> void:
	if _staging:
		return
	if Input.is_action_just_pressed("toggle_hints"):
		hud.toggle_hints()
	if Input.is_action_just_pressed("restart") or (_finished and Input.is_action_just_pressed("ui_accept") and (
			Input.is_physical_key_pressed(KEY_ENTER) or Input.is_physical_key_pressed(KEY_KP_ENTER))):
		get_tree().reload_current_scene()
		return
	if _finished:
		return

	boss.player_exposed = player.yellow_exposure
	boss.ally_available = not ally.downed and not ally.lost
	for slot: int in range(WEAPON_ACTIONS.size()):
		if Input.is_action_just_pressed(WEAPON_ACTIONS[slot]):
			player.switch_weapon(slot)
	if Input.is_action_just_pressed("dodge"):
		player.dash(player.input_direction(Input.get_vector("move_left", "move_right", "move_up", "move_down")))
	if Input.is_action_just_pressed("parry"):
		player.parry()
	if Input.is_action_just_pressed("attack"):
		var aim := Vector2.ZERO
		if Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
			var world_mouse: Vector2 = world.get_canvas_transform().affine_inverse() * (screen.get_local_mouse_position() / float(pixel_scale))
			var origin: Vector2 = player.rig.hand_position() if player.uses_carbine() else player.global_position
			aim = world_mouse - origin
		else:
			var movement: Vector2 = Input.get_vector("move_left", "move_right", "move_up", "move_down")
			aim = player.input_direction(movement) if not movement.is_zero_approx() else player.facing
		player.attack(aim)
	if Input.is_action_just_pressed("rescue_skill"):
		use_rescue_or_seal()
	if Input.is_action_just_pressed("ultimate_skill") and player.cast_sanctuary():
		_shake = 2.8


func use_rescue_or_seal() -> bool:
	if ally.downed:
		var rescued: bool = ally.try_rescue(player.global_position)
		if not rescued:
			effects.callout(player.global_position + Vector2(0, -48), "靠近陆烬再按 [E]", Effects.AMBER)
		return rescued
	return player.cast_seal()


func _resolve_strike(origin: Vector2, direction: Vector2, lunge: bool, reach: float) -> void:
	var origin_xz: Vector3 = Arena.combat_vector(origin)
	var direction_xz: Vector3 = Arena.combat_vector(direction)
	for actor: CharacterBody2D in [player, ally]:
		var destination: Vector3 = Arena.combat_vector(actor.global_position)
		var in_range: bool = MathRules.is_in_corridor(origin_xz, direction_xz, destination, reach,
			Boss.LUNGE_HALF_WIDTH, Player.BODY_RADIUS) if lunge else MathRules.is_in_arc(
				origin_xz, direction_xz, destination, reach, Boss.CLEAVE_ANGLE, Player.BODY_RADIUS)
		if not in_range:
			continue
		if not arena.clear_between(origin, actor.global_position):
			continue
		var knock: Vector2 = origin.direction_to(actor.global_position)
		if actor == player:
			if player.receive_strike(32 if lunge else 25, knock):
				_shake = maxf(_shake, 2.3)
				return
		else:
			ally.receive_strike(36 if lunge else 27, knock)
		_shake = maxf(_shake, 2.3)


func _process(delta: float) -> void:
	if not _staging:
		_clock += delta
		_shake = move_toward(_shake, 0.0, delta * 19.0)
		var look: Vector2 = player.global_position + Vector2(player.facing.x * 25.0, -26.0)
		_camera_center = _camera_center.lerp(_clamp_camera(look), 1.0 - exp(-delta * 4.8))
		var jitter: Vector2 = Vector2(sin(_clock * 75.0), cos(_clock * 92.0)) * _shake
		camera.position = _clamp_camera(_camera_center + jitter).round()
	sync_reflections()


func sync_reflections() -> void:
	arena.sync_reflections([player.rig, ally.rig, boss.rig])


func _clamp_camera(center: Vector2) -> Vector2:
	var half_frame: Vector2 = Vector2(LOGICAL_SIZE) / camera.zoom * 0.5
	return center.clamp(half_frame, Arena.WORLD_SIZE - half_frame)


func _finish(victory: bool) -> void:
	if _finished:
		return
	_finished = true
	_stop_combat()
	hud.show_summary(victory, ally.status())


func _stop_combat() -> void:
	player.set_physics_process(false)
	ally.set_physics_process(false)
	boss.set_physics_process(false)
	effects.set_physics_process(false)
	effects.set_telegraph(Vector2.ZERO, Vector2.RIGHT, false, -1.0)


func _freeze_for_capture() -> void:
	_staging = true
	_stop_combat()
	arena.set_process(false)
	effects.set_process(false)


func stage_capture(index: int) -> bool:
	if index < 0 or index >= CAPTURE_FILES.size():
		return false
	_freeze_for_capture()
	effects.clear_effects()
	hud.frame_capture(index == 3)
	hud.broadcast("")
	camera.zoom = Vector2(2.0, 2.0) if index == 3 else Vector2.ONE
	camera.position = _clamp_camera(Vector2(368, 265) if index == 3 else Arena.WORLD_SIZE * 0.5).round()
	var shot_weapons: Array[int] = [0, 1, 2, 0]
	player.switch_weapon(shot_weapons[index])
	match index:
		0:
			_pose(player, player_start, Vector2(0.65, -0.76))
			_pose(ally, ally_start, Vector2.RIGHT)
			_pose(boss, boss_start, Vector2.LEFT)
		1:
			_pose(player, Vector2(320, 340), Vector2.RIGHT, "attack")
			_pose(ally, Vector2(424, 317), Vector2.LEFT, "attack")
			_pose(boss, Vector2(376, 320), Vector2.LEFT, "attack")
			var contact := player.rig.hand_position() + Vector2(17, 2)
			effects.animate("lujin_slash", contact, -0.13, 1.10)
			effects.animate("parry_starburst", contact + Vector2(9, -2), 0.0, 0.74)
			effects.set_telegraph(boss.position, boss.position.direction_to(player.position), false, 0.82)
			hud.broadcast("紧急广播  /  剪刃交锋")
		2:
			# Stage the instant after the normal E interaction has brought Lu Jin back.
			_pose(ally, Vector2(349, 296), Vector2.RIGHT)
			player.position = ally.position + Vector2(-24, 11)
			ally.receive_strike(Ally.MAX_HP, Vector2.ZERO)
			effects.clear_effects()
			use_rescue_or_seal()
			_pose(player, Vector2(280, 340), Vector2.RIGHT, "attack")
			_pose(boss, Vector2(453, 320), Vector2.LEFT)
			var muzzle := player.rig.carbine_muzzle()
			var aim := muzzle.direction_to(boss.rig.torso_position())
			effects.rail_bolt(muzzle + aim * 23.0, aim, boss.rig, Callable())
			hud.broadcast("侧翼救援  /  T017-C 电磁卡宾")
		3:
			_pose(player, Vector2(286, 339), Vector2.RIGHT)
			_pose(ally, Vector2(360, 303), Vector2.RIGHT)
			_pose(boss, Vector2(454, 303), Vector2.LEFT)
			arena.spawn_puddle_ripple(player.position)
	effects.advance_effects(0.11)
	sync_reflections()
	camera.force_update_scroll()
	return true


func _pose(actor: CharacterBody2D, at: Vector2, facing: Vector2, state: String = "idle") -> void:
	actor.position = at
	actor.set("facing", facing.normalized())
	var rig: Node2D = actor.rig
	rig.pose(facing, state, 0.17, 0.65)


func _capture(directory: String) -> void:
	if DisplayServer.get_name() == "headless":
		push_error("%s needs a rendered window." % CAPTURE_FLAG)
		get_tree().quit(2)
		return
	var output: String = ProjectSettings.globalize_path(directory.replace("\\", "/")).simplify_path()
	if not output.is_absolute_path():
		var working_dir: DirAccess = DirAccess.open(".")
		if working_dir == null:
			get_tree().quit(2)
			return
		output = working_dir.get_current_dir().path_join(output).simplify_path()
	var result: Error = DirAccess.make_dir_recursive_absolute(output)
	if result != OK:
		push_error("Cannot create capture directory %s (%s)" % [output, error_string(result)])
		get_tree().quit(2)
		return
	var lock: String = output.path_join(".verify_capture.lock")
	result = DirAccess.make_dir_absolute(lock)
	if result != OK:
		push_error("Cannot lock capture directory %s (%s)" % [output, error_string(result)])
		get_tree().quit(2)
		return

	var success: bool = await _capture_frames(output)
	var released: Error = DirAccess.remove_absolute(lock)
	if released != OK:
		push_error("Cannot release capture lock %s (%s)" % [lock, error_string(released)])
	get_tree().quit(0 if success and released == OK else 2)


func _capture_frames(output: String) -> bool:
	var directory: DirAccess = DirAccess.open(output)
	if directory == null:
		return false
	for file: String in capture_files:
		if directory.file_exists(file) or directory.dir_exists(file) or directory.is_link(file):
			push_error("Refusing to overwrite %s" % output.path_join(file))
			return false
	var window: Window = get_window()
	window.mode = Window.MODE_WINDOWED
	window.size = CAPTURE_SIZE
	for index: int in range(capture_files.size()):
		if not stage_capture(index):
			push_error("Cannot stage capture %s" % capture_files[index])
			return false
		for frame: int in range(3):
			await RenderingServer.frame_post_draw
		var image: Image = window.get_texture().get_image()
		if image == null or image.is_empty():
			push_error("Viewport returned no pixels for %s" % capture_files[index])
			return false
		var pixels := image.get_size()
		if pixels != CAPTURE_SIZE:
			# Retina may return 2x backing pixels. Only reduce an exact integer
			# multiple, so a clipped or resized window cannot pass as a 2x shot.
			if pixels.x % CAPTURE_SIZE.x != 0 or pixels.y % CAPTURE_SIZE.y != 0 or (
					pixels.x * CAPTURE_SIZE.y != pixels.y * CAPTURE_SIZE.x):
				push_error("Capture expected %s or an integer multiple, got %s" % [CAPTURE_SIZE, pixels])
				return false
			image.resize(CAPTURE_SIZE.x, CAPTURE_SIZE.y, Image.INTERPOLATE_NEAREST)
		var buffer: PackedByteArray = image.save_png_to_buffer()
		if buffer.is_empty():
			push_error("Cannot encode %s" % capture_files[index])
			return false
		var path: String = output.path_join(capture_files[index])
		var result: Error = Writer.write_exclusive_bytes(path, buffer)
		if result != OK:
			push_error("Cannot write %s (%s)" % [path, error_string(result)])
			return false
		print("Captured %s" % path)
	return true
