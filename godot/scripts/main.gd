extends Node3D

const PLAYER_SPAWN: Vector3 = Vector3(-4.50, 0.0, 1.30)
const BOSS_SPAWN: Vector3 = Vector3(2.50, 0.0, -0.65)
const ALLY_SPAWN: Vector3 = Vector3(-7.00, 0.0, 0.40)
const CAPTURE_FLAG: String = "--verify-capture"
const CAPTURE_SIZE: Vector2i = Vector2i(1440, 900)
const CAPTURE_FILES: Array[String] = [
	"01_station_hall_overview.png",
	"02_coop_combat_clash.png",
	"03_ally_crisis_rescue.png",
	"04_environment_closeup.png",
]

var _arena: TrainingHallBuilder
var _player: PlayerController
var _boss: BossInspectorAI
var _ally: AllyLuJinAI
var _camera: TacticalCamera
var _hud: MinimalHud
var _effects: Node3D
var _parries: int = 0
var _posture_breaks: int = 0
var _rescues: int = 0
var _started_at: int = 0
var _finished: bool = false
var _capturing: bool = false


func _ready() -> void:
	_ensure_input_actions()
	_arena = TrainingHallBuilder.new()
	_arena.name = "TrainingHall"
	add_child(_arena)
	_effects = Node3D.new()
	_effects.name = "CombatEffects"
	add_child(_effects)
	_camera = TacticalCamera.new()
	_camera.name = "TacticalCamera"
	add_child(_camera)

	_player = PlayerController.new()
	_player.name = "Player"
	_player.camera_rig = _camera
	_player.effects = _effects
	add_child(_player)

	_boss = BossInspectorAI.new()
	_ally = AllyLuJinAI.new()
	_boss.name = "BossInspector"
	_boss.player = _player
	_boss.ally = _ally
	_boss.effects = _effects
	_boss.camera_rig = _camera
	add_child(_boss)

	_ally.name = "AllyLuJin"
	_ally.player = _player
	_ally.boss = _boss
	_ally.effects = _effects
	_ally.resolve_strike = _boss.receive_ally_strike
	add_child(_ally)

	_player.ally = _ally
	_player.resolve_strike = _boss.receive_player_strike
	_player.can_rescue_with_seal = _can_rescue_with_seal
	_player.resolve_seal_cast = _resolve_seal_cast
	_camera.player = _player
	_camera.boss = _boss
	_camera.ally = _ally
	_camera.arena = _arena
	_camera.telegraph = _clip_boss_telegraph_to_deck()

	_hud = MinimalHud.new()
	_hud.name = "DuelHud"
	_hud.ally = _ally
	_hud.arena = _arena
	add_child(_hud)
	_player.stats_changed.connect(_hud.update_player)
	_player.seal_cooldown_changed.connect(_hud.update_seal_cooldown)
	_boss.stats_changed.connect(_hud.update_boss)
	_ally.stats_changed.connect(_hud.update_ally)
	_ally.rescued.connect(_record_rescue)
	_player.parry_succeeded.connect(_record_parry)
	_boss.posture_broken.connect(_record_posture_break)
	_player.died.connect(_finish_duel.bind(false))
	_boss.defeated.connect(_finish_duel.bind(true))

	_restart_duel()
	var args: PackedStringArray = OS.get_cmdline_user_args()
	if CAPTURE_FLAG not in args:
		args = OS.get_cmdline_args()
	var index: int = args.find(CAPTURE_FLAG)
	if index >= 0:
		if index + 1 >= args.size() or args[index + 1].begins_with("--") or args[index + 1].is_empty():
			push_error("--verify-capture requires an output directory.")
			get_tree().quit(2)
			return
		_capturing = true
		_capture_duel.call_deferred(args[index + 1])


func _unhandled_input(event: InputEvent) -> void:
	if _capturing:
		return
	if event.is_action_pressed(&"restart"):
		_restart_duel()
	elif event.is_action_pressed(&"toggle_hints"):
		_hud.toggle_hints()


func _restart_duel() -> void:
	HitstopManager.reset_timescale()
	SfxSynth.reset_voices()
	_clear_effects()
	_finished = false
	_parries = 0
	_posture_breaks = 0
	_rescues = 0
	_started_at = Time.get_ticks_usec()
	_player.reset_actor(PLAYER_SPAWN)
	_boss.reset_actor(BOSS_SPAWN)
	_ally.reset_actor(ALLY_SPAWN)
	_face_actor(_player, BOSS_SPAWN)
	_face_actor(_ally, BOSS_SPAWN)
	_face_actor(_boss, PLAYER_SPAWN)
	_camera.begin_opening()
	_hud.reset_duel()


func _face_actor(actor: Node3D, target: Vector3) -> void:
	var direction: Vector3 = target - actor.global_position
	actor.rotation.y = atan2(direction.x, direction.z)
	actor.reset_physics_interpolation()


func _clip_boss_telegraph_to_deck() -> MeshInstance3D:
	for child: Node in _boss.get_children():
		var visual: MeshInstance3D = child as MeshInstance3D
		if visual == null:
			continue
		var material: ShaderMaterial = visual.material_override as ShaderMaterial
		if material == null or material.shader != BossInspectorAI.TELEGRAPH_SHADER:
			continue
		# Keep the same material instance so the boss still drives its timing and colors.
		var clipped: Shader = Shader.new()
		var fragment: String = """void fragment() {
	vec2 deck_pos = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xz;
	if (abs(deck_pos.x) > %.2f || abs(deck_pos.y) > %.2f) {
		discard;
	}""" % [TrainingHallBuilder.WIDTH * 0.5, TrainingHallBuilder.DEPTH * 0.5]
		clipped.code = material.shader.code.replace("void fragment() {", fragment)
		material.shader = clipped
		return visual
	return null


func _record_parry() -> void:
	_parries += 1


func _record_posture_break() -> void:
	_posture_breaks += 1


func _record_rescue(_from_parry: bool) -> void:
	_rescues += 1


func _can_rescue_with_seal(origin: Vector3) -> bool:
	return _ally.is_critical() and CombatMath.is_in_radius(origin, _ally.global_position, PlayerController.SEAL_RADIUS)


func _resolve_seal_cast(origin: Vector3) -> void:
	if _can_rescue_with_seal(origin):
		_ally.rescue(false)
		_player.restore_stamina(35.0)
	_boss.receive_sword_seal(origin)


func _finish_duel(victory: bool) -> void:
	if _finished:
		return
	_finished = true
	_boss.set_physics_process(false)
	_player.set_physics_process(false)
	_ally.set_physics_process(false)
	var elapsed: float = float(Time.get_ticks_usec() - _started_at) / 1000000.0
	_hud.show_result(victory, elapsed, _parries, _posture_breaks, _rescues)


func _clear_effects() -> void:
	for effect: Node in _effects.get_children():
		_effects.remove_child(effect)
		effect.queue_free()


func _capture_duel(directory: String) -> void:
	if DisplayServer.get_name() == "headless":
		push_error("--verify-capture requires a rendered viewport.")
		get_tree().quit(2)
		return
	var path: String = ProjectSettings.globalize_path(directory.replace("\\", "/"))
	if not path.is_absolute_path():
		var working_dir: DirAccess = DirAccess.open(".")
		if working_dir == null:
			push_error("Cannot resolve capture directory %s" % directory)
			get_tree().quit(2)
			return
		path = working_dir.get_current_dir().path_join(path)
	path = path.simplify_path()
	var result: Error = DirAccess.make_dir_recursive_absolute(path)
	if result != OK:
		push_error("Cannot create capture directory %s (%s)" % [path, error_string(result)])
		get_tree().quit(2)
		return
	var lock_path: String = path.path_join(".verify_capture.lock")
	result = DirAccess.make_dir_absolute(lock_path)
	if result != OK:
		push_error("Cannot acquire capture lock %s (%s)" % [lock_path, error_string(result)])
		get_tree().quit(2)
		return
	var captured: bool = await _capture_frames(path)
	result = DirAccess.remove_absolute(lock_path)
	if result != OK:
		push_error("Cannot release capture lock %s (%s)" % [lock_path, error_string(result)])
	get_tree().quit(0 if captured and result == OK else 2)


func _capture_frames(path: String) -> bool:
	var output: DirAccess = DirAccess.open(path)
	if output == null:
		push_error("Cannot open capture directory %s" % path)
		return false
	for file_name: String in CAPTURE_FILES:
		if output.file_exists(file_name) or output.dir_exists(file_name) or output.is_link(file_name):
			push_error("Refusing to overwrite existing capture file: %s" % path.path_join(file_name))
			return false

	var window: Window = get_window()
	window.mode = Window.MODE_WINDOWED
	window.size = CAPTURE_SIZE
	_hud.prepare_capture()
	_hud.hide()
	_player.global_position = PLAYER_SPAWN
	_boss.global_position = BOSS_SPAWN
	_ally.global_position = ALLY_SPAWN
	_face_actor(_player, BOSS_SPAWN)
	_face_actor(_ally, BOSS_SPAWN)
	_face_actor(_boss, PLAYER_SPAWN)
	_player.force_visual_state_for_capture("overview")
	_boss.force_visual_state_for_capture("overview")
	_ally.force_visual_state_for_capture("overview")
	_camera.frame_capture(TacticalCamera.OPENING_TARGET,
		TacticalCamera.OPENING_EYE - TacticalCamera.OPENING_TARGET)
	for _frame: int in range(7):
		await RenderingServer.frame_post_draw
	if not _save_capture(path, CAPTURE_FILES[0]):
		return false

	_hud.show()
	_player.global_position = Vector3(-1.50, 0.0, 1.40)
	_boss.global_position = Vector3(1.20, 0.0, -0.40)
	_ally.global_position = Vector3(2.80, 0.0, -1.80)
	_player.force_visual_state_for_capture("slash")
	_boss.force_visual_state_for_capture("clash")
	_ally.force_visual_state_for_capture("clash")
	_camera.frame_combat_capture(Vector3(0.55, 0.80, 0.0))
	var contact: Vector3 = _boss.global_position + Vector3(-0.28, 1.39, 0.23)
	var sparks: Tween = ImpactVfx.spawn_hit_sparks(_effects, contact, Vector3(0.8, 0.0, -0.56),
		Color(1.0, 0.84, 0.42), true)
	sparks.pause()
	sparks.custom_step(0.068)
	for _frame: int in range(3):
		await RenderingServer.frame_post_draw
	if not _save_capture(path, CAPTURE_FILES[1]):
		return false

	_clear_effects()
	_player.global_position = Vector3(-2.20, 0.0, 1.80)
	_boss.global_position = Vector3(3.80, 0.0, -0.60)
	_ally.global_position = Vector3(2.00, 0.0, 0.80)
	_ally.force_visual_state_for_capture("crisis")
	_boss.force_visual_state_for_capture("crisis")
	_player.force_visual_state_for_capture("seal")
	_face_actor(_player, _ally.global_position)
	_camera.frame_combat_capture(Vector3(0.65, 0.80, 0.70), true)
	var burst: Tween = ImpactVfx.spawn_sword_seal_burst(
		_effects, _player.global_position, _ally.global_position, _boss.global_position, true)
	burst.pause()
	burst.custom_step(0.24)
	for _frame: int in range(3):
		await RenderingServer.frame_post_draw
	if not _save_capture(path, CAPTURE_FILES[2]):
		return false

	_clear_effects()
	_player.hide()
	_boss.hide()
	_ally.hide()
	_hud.hide()
	var closeup_target: Vector3 = Vector3(-4.5, 2.25, -4.55)
	_camera.frame_capture(closeup_target, Vector3(5.0, 4.15, 9.3) - closeup_target, 46.0)
	for _frame: int in range(12):
		await RenderingServer.frame_post_draw
	return _save_capture(path, CAPTURE_FILES[3])


func _save_capture(directory: String, file_name: String) -> bool:
	var image: Image = get_viewport().get_texture().get_image()
	var path: String = directory.path_join(file_name)
	if image == null or image.is_empty():
		push_error("Empty frame for %s" % path)
		return false
	if image.get_size() != CAPTURE_SIZE:
		image.resize(CAPTURE_SIZE.x, CAPTURE_SIZE.y, Image.INTERPOLATE_LANCZOS)
	var png_bytes: PackedByteArray = image.save_png_to_buffer()
	if png_bytes.is_empty():
		push_error("Cannot encode PNG for %s" % path)
		return false
	var result: Error = AtomicFileWriter.write_exclusive_bytes(path, png_bytes)
	if result != OK:
		push_error("Cannot save %s (%s)" % [path, error_string(result)])
		return false
	print("Captured %s" % path)
	return true


func _ensure_input_actions() -> void:
	_bind_key(&"move_up", KEY_W)
	_bind_key(&"move_up", KEY_UP)
	_bind_key(&"move_down", KEY_S)
	_bind_key(&"move_down", KEY_DOWN)
	_bind_key(&"move_left", KEY_A)
	_bind_key(&"move_left", KEY_LEFT)
	_bind_key(&"move_right", KEY_D)
	_bind_key(&"move_right", KEY_RIGHT)
	_bind_key(&"attack", KEY_J)
	_bind_key(&"parry", KEY_Q)
	_bind_key(&"dodge", KEY_SPACE)
	_bind_key(&"dodge", KEY_SHIFT)
	_bind_key(&"rescue_skill", KEY_E)
	_bind_key(&"restart", KEY_R)
	_bind_key(&"toggle_hints", KEY_H)
	_bind_mouse(&"attack", MOUSE_BUTTON_LEFT)
	_bind_mouse(&"parry", MOUSE_BUTTON_RIGHT)


func _bind_key(action: StringName, key: Key) -> void:
	var event: InputEventKey = InputEventKey.new()
	event.physical_keycode = key
	_bind_action(action, event)


func _bind_mouse(action: StringName, button: MouseButton) -> void:
	var event: InputEventMouseButton = InputEventMouseButton.new()
	event.button_index = button
	_bind_action(action, event)


func _bind_action(action: StringName, event: InputEvent) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, 0.2)
	if not InputMap.action_has_event(action, event):
		InputMap.action_add_event(action, event)
