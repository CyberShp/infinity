extends Node3D

const DECK: GDScript = preload("res://scripts/ui/module_deck_overlay.gd")
const FIELD: GDScript = preload("res://scripts/vfx/tactical_field_vfx.gd")
const ULT: GDScript = preload("res://scripts/vfx/nine_swords_ult_vfx.gd")
const WATER_COMBO: GDScript = preload("res://scripts/vfx/water_wave_combo_vfx.gd")
const MODULE_ACTIONS: Array[StringName] = [
	&"module_slot_1", &"module_slot_2", &"module_slot_3", &"module_slot_4", &"module_slot_5",
	&"module_slot_6", &"module_slot_7", &"module_slot_8", &"module_slot_9", &"module_slot_10",
]
const ITEM_ACTIONS: Array[StringName] = [&"item_slot_1", &"item_slot_2", &"item_slot_3", &"item_slot_4"]
const PLAYER_SPAWN: Vector3 = Vector3(-4.50, 0.0, 1.30)
const BOSS_SPAWN: Vector3 = Vector3(2.50, 0.0, -0.65)
const ALLY_SPAWN: Vector3 = Vector3(-7.00, 0.0, 0.40)
const CAPTURE_FLAG: String = "--verify-capture"
const VFX_FLAG: String = "--verify-vfx"
const WATER_VFX_FLAG: String = "--verify-water-vfx"
const WATER_BENCH_FLAG: String = "--benchmark-water-vfx"
const CAPTURE_SIZE: Vector2i = Vector2i(1440, 900)
const CAPTURE_FILES: Array[String] = [
	"01_station_hall_overview.png",
	"02_coop_combat_clash.png",
	"03_ally_crisis_rescue.png",
	"04_environment_closeup.png",
]
const VFX_FILES: Array[String] = [
	"vfx_01_heavy_ink_slash.png",
	"vfx_02_sword_seal_drop.png",
	"vfx_03_nine_swords_sanctuary.png",
	"vfx_04_impact_invert_frame.png",
	"vfx_05_talismans_silk_lightning.png",
	"vfx_06_props_and_ink_husk.png",
]
const WATER_VFX_FILES: Array[String] = [
	"water_01_crescent_wave_slash.png",
	"water_02_body_dissolve_surge.png",
	"water_03_twin_shadow_pierce.png",
	"water_04_crimson_gold_pillars.png",
	"water_05_frost_cyan_gather.png",
	"water_06_hydro_blade_pierce.png",
]
const WATER_VFX_TIMES: Array[float] = [0.72, 1.65, 3.55, 5.55, 7.85, 8.75]


var _arena: TrainingHallBuilder
var _player: PlayerController
var _boss: BossInspectorAI
var _ally: AllyLuJinAI
var _camera: TacticalCamera
var _hud: MinimalHud
var _deck: DECK
var _effects: Node3D
var _parries: int = 0
var _posture_breaks: int = 0
var _rescues: int = 0
var _started_at: int = 0
var _finished: bool = false
var _capturing: bool = false
var _benchmarking_water: bool = false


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
	_player.boss = _boss
	_camera.player = _player
	_camera.boss = _boss
	_camera.ally = _ally
	_camera.arena = _arena
	_camera.telegraph = _clip_boss_telegraph_to_deck()

	_hud = MinimalHud.new()
	_hud.name = "DuelHud"
	_hud.ally = _ally
	_hud.arena = _arena
	_hud.loadout = _player.loadout
	_hud.player = _player
	add_child(_hud)
	_player.stats_changed.connect(_hud.update_player)
	_player.noise_changed.connect(_hud.update_noise)
	_player.impact_frame_requested.connect(_hud.trigger_impact_frame)
	_boss.broadcast_changed.connect(_hud.set_mimic_broadcast)
	_boss.blackout_changed.connect(_set_blackout)
	_boss.rule_state_changed.connect(_hud.set_rule_state)
	_boss.ticket_punch_triggered.connect(_apply_ticket_punch)
	_boss.stats_changed.connect(_hud.update_boss)
	_ally.stats_changed.connect(_hud.update_ally)
	_ally.rescued.connect(_record_rescue)
	_player.parry_succeeded.connect(_record_parry)
	_boss.posture_broken.connect(_record_posture_break)
	_player.died.connect(_finish_duel.bind(false))
	_boss.defeated.connect(_finish_duel.bind(true))
	_deck = DECK.new()
	_deck.name = "ModuleDeckOverlay"
	_deck.loadout = _player.loadout
	_deck.player = _player
	_deck.open_changed.connect(_set_deck_open)
	_deck.equipment_changed.connect(_player.refresh_equipment_visuals)
	add_child(_deck)

	var args: PackedStringArray = OS.get_cmdline_user_args()
	if CAPTURE_FLAG not in args and VFX_FLAG not in args and WATER_VFX_FLAG not in args and WATER_BENCH_FLAG not in args:
		args = OS.get_cmdline_args()
	var flag: String = VFX_FLAG if VFX_FLAG in args else CAPTURE_FLAG
	if WATER_VFX_FLAG in args:
		flag = WATER_VFX_FLAG
	var index: int = args.find(flag)
	_capturing = index >= 0
	_benchmarking_water = WATER_BENCH_FLAG in args and not _capturing
	_restart_duel()
	if _capturing:
		if index + 1 >= args.size() or args[index + 1].begins_with("--") or args[index + 1].is_empty():
			push_error("%s requires an output directory." % flag)
			_quit_capture(2)
			return
		_capture_duel.call_deferred(args[index + 1], flag)
		return
	if DisplayServer.get_name() != "headless":
		WATER_COMBO.warmup(_effects, _player.get_water_wave_model())
	if _benchmarking_water:
		_benchmark_water_vfx.call_deferred()


func _input(event: InputEvent) -> void:
	if _capturing or _benchmarking_water:
		return
	if event.is_action_pressed(&"restart") or (_finished and event.is_action_pressed(&"ultimate_skill")):
		_restart_duel()
	elif event.is_action_pressed(&"toggle_module_deck"):
		_deck.set_open(not _deck.is_open)
	elif event.is_action_pressed(&"toggle_hints"):
		_hud.toggle_hints()
	else:
		return
	get_viewport().set_input_as_handled()


func _unhandled_input(event: InputEvent) -> void:
	if _capturing or _benchmarking_water or _finished or _deck.is_open:
		return
	if event.is_action_pressed(&"module_page"):
		_player.loadout.toggle_page()
	elif event.is_action_pressed(&"rescue_skill"):
		_request_dedicated_skill(&"seal_break", "未装载断锋剑印")
	elif event.is_action_pressed(&"ultimate_skill"):
		_request_dedicated_skill(&"nine_swords_ult", "未装载九锋镇界")
	elif event.is_action_pressed(&"water_wave_combo"):
		_player.cast_water_wave_combo(_boss.global_position - _player.global_position)
	elif event.is_action_pressed(&"gear_skill"):
		_player.cast_gear()
	elif event.is_action_pressed(&"item_quick"):
		_player.use_belt_item(_player.loadout.selected_item_slot)
	elif event.is_action_pressed(&"item_cycle_prev"):
		_player.loadout.cycle_selected_item(-1)
	elif event.is_action_pressed(&"item_cycle_next"):
		_player.loadout.cycle_selected_item(1)
	else:
		for index: int in range(MODULE_ACTIONS.size()):
			if event.is_action_pressed(MODULE_ACTIONS[index]):
				var key: InputEventKey = event as InputEventKey
				var slot: int = index
				if index < 5:
					slot = index + 5 if key != null and key.alt_pressed else CombatMath.resolve_module_slot_index(
						_player.loadout.active_page, index)
				_player.request_module_slot(slot)
				return
		for index: int in range(ITEM_ACTIONS.size()):
			if event.is_action_pressed(ITEM_ACTIONS[index]):
				_player.use_belt_item(index)
				return


func _request_dedicated_skill(skill_id: StringName, missing_caption: String) -> void:
	var slot: int = _player.loadout.find_skill_slot(skill_id)
	if slot >= 0:
		_player.request_module_slot(slot)
	else:
		ImpactVfx.spawn_floating_text(_effects, _player.global_position + Vector3.UP * 1.95,
			missing_caption, Color(1.0, 0.76, 0.43))


func _set_deck_open(is_open: bool) -> void:
	_player.deck_open = is_open
	_player.clear_input_buffer()


func _set_blackout(active: bool, dim_factor: float) -> void:
	_arena.set_blackout_factor(dim_factor if active else 0.0)


func _apply_ticket_punch(reason: String) -> void:
	if _finished or _player.has_field_punch_immunity():
		return
	var punch: Dictionary = _player.loadout.apply_ticket_punch(_parries + _posture_breaks)
	if not bool(punch["applied"]):
		return
	ImpactVfx.spawn_floating_text(_effects, _player.global_position + Vector3.UP * 1.95, reason, Color(1.0, 0.41, 0.39))
	if bool(punch["purge_ready"]):
		_boss.trigger_ticket_purge()


func _restart_duel() -> void:
	_deck.set_open(false)
	HitstopManager.reset_timescale()
	SfxSynth.reset_voices()
	_clear_effects()
	_finished = false
	_parries = 0
	_posture_breaks = 0
	_rescues = 0
	_started_at = Time.get_ticks_usec()
	_player.loadout.reset_runtime_for_duel()
	_arena.set_blackout_factor(0.0)
	_player.reset_actor(PLAYER_SPAWN)
	if not _capturing:
		_player.prepare_water_wave_standby()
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


func _finish_duel(victory: bool) -> void:
	if _finished:
		return
	_finished = true
	_deck.set_open(false)
	_player.invalidate_actions()
	_boss.invalidate_pending_actions()
	_boss.set_physics_process(false)
	_player.set_physics_process(false)
	_ally.set_physics_process(false)
	var elapsed: float = float(Time.get_ticks_usec() - _started_at) / 1000000.0
	_hud.show_result(victory, elapsed, _parries, _posture_breaks, _rescues)


func _clear_effects(immediate: bool = false) -> void:
	if _effects.has_meta(ImpactVfx.FLOATING_TEXT_STACKS):
		_effects.remove_meta(ImpactVfx.FLOATING_TEXT_STACKS)
	for effect: Node in _effects.get_children():
		_effects.remove_child(effect)
		if immediate:
			effect.free()
		else:
			effect.queue_free()


func _quit_capture(exit_code: int) -> void:
	_clear_effects(true)
	get_tree().quit(exit_code)


func _benchmark_water_vfx() -> void:
	const FRAME_COUNT: int = 160
	if DisplayServer.get_name() == "headless":
		push_error("%s requires a rendered window." % WATER_BENCH_FLAG)
		_quit_capture(2)
		return
	var window: Window = get_window()
	window.mode = Window.MODE_WINDOWED
	window.size = CAPTURE_SIZE
	# Hold a target within the crescent so every run includes the five contact effects.
	_boss.set_physics_process(false)
	_ally.set_physics_process(false)
	_player.set_process_unhandled_input(false)
	_boss.global_position = _player.global_position + Vector3.RIGHT * 3.2
	_face_actor(_boss, _player.global_position)
	# Start the samples from the gameplay camera at any refresh rate.
	_camera._opening_left = 0.0
	_camera._ease_left = 0.0
	var frame_usec: PackedInt64Array = PackedInt64Array()
	frame_usec.resize(FRAME_COUNT)
	for _frame: int in range(12):
		await RenderingServer.frame_post_draw

	var start: int = Time.get_ticks_usec()
	var accepted: bool = _player.cast_water_wave_combo(Vector3.RIGHT)
	var cast_ms: float = (Time.get_ticks_usec() - start) / 1000.0
	var combo: WATER_COMBO = _player._water_wave_vfx
	if not accepted or not is_instance_valid(combo) or combo != _player._water_wave_standby:
		push_error("Water VFX benchmark could not activate the prepared cast.")
		_quit_capture(2)
		return
	combo.set_process(false)
	# Advance the live timeline and its combat callbacks once per draw. Measure wall time
	# between completed draws, including the cost of the cast in the first frame.
	var previous_draw: int = start
	for index: int in range(FRAME_COUNT):
		var sample_time: float = WATER_COMBO.TOTAL_DURATION * (index + 1) / FRAME_COUNT
		combo.advance(sample_time - combo.elapsed)
		await RenderingServer.frame_post_draw
		var now: int = Time.get_ticks_usec()
		frame_usec[index] = now - previous_draw
		previous_draw = now

	if not is_equal_approx(combo.elapsed, WATER_COMBO.TOTAL_DURATION) or _player._water_wave_vfx != null:
		push_error("Water VFX benchmark did not finish the combo.")
		_quit_capture(2)
		return
	frame_usec.sort()
	var middle: int = FRAME_COUNT >> 1
	var median_ms: float = (frame_usec[middle - 1] + frame_usec[middle]) / 2000.0
	var p95_ms: float = frame_usec[ceili(0.95 * FRAME_COUNT) - 1] / 1000.0
	print("BENCHMARK_WATER_VFX cast_ms=%.2f median_ms=%.2f p95_ms=%.2f max_ms=%.2f" % [
		cast_ms, median_ms, p95_ms, frame_usec[-1] / 1000.0])
	HitstopManager.reset_timescale()
	SfxSynth.reset_voices()
	_quit_capture(0)


func _capture_duel(directory: String, flag: String) -> void:
	if DisplayServer.get_name() == "headless":
		push_error("%s requires a rendered viewport." % flag)
		_quit_capture(2)
		return
	var path: String = ProjectSettings.globalize_path(directory.replace("\\", "/"))
	if not path.is_absolute_path():
		var working_dir: DirAccess = DirAccess.open(".")
		if working_dir == null:
			push_error("Cannot resolve capture directory %s" % directory)
			_quit_capture(2)
			return
		path = working_dir.get_current_dir().path_join(path)
	path = path.simplify_path()
	var result: Error = DirAccess.make_dir_recursive_absolute(path)
	if result != OK:
		push_error("Cannot create capture directory %s (%s)" % [path, error_string(result)])
		_quit_capture(2)
		return
	var lock_path: String = path.path_join(".verify_capture.lock")
	result = DirAccess.make_dir_absolute(lock_path)
	if result != OK:
		push_error("Cannot acquire capture lock %s (%s)" % [lock_path, error_string(result)])
		_quit_capture(2)
		return
	var files: Array[String] = CAPTURE_FILES
	if flag == WATER_VFX_FLAG:
		files = WATER_VFX_FILES
	elif flag == VFX_FLAG:
		files = VFX_FILES
	var captured: bool = _check_capture_filenames(path, files)
	if captured:
		match flag:
			WATER_VFX_FLAG:
				captured = await _capture_water_vfx_frames(path)
			VFX_FLAG:
				captured = await _capture_vfx_frames(path)
			_:
				captured = await _capture_frames(path)
	result = DirAccess.remove_absolute(lock_path)
	if result != OK:
		push_error("Cannot release capture lock %s (%s)" % [lock_path, error_string(result)])
	_quit_capture(0 if captured and result == OK else 2)


func _check_capture_filenames(path: String, files: Array[String]) -> bool:
	var output: DirAccess = DirAccess.open(path)
	if output == null:
		push_error("Cannot open capture directory %s" % path)
		return false
	for file_name: String in files:
		if output.file_exists(file_name) or output.dir_exists(file_name) or output.is_link(file_name):
			push_error("Refusing to overwrite existing capture file: %s" % path.path_join(file_name))
			return false
	return true


func _capture_frames(path: String) -> bool:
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
	_boss._begin_mimic_broadcast()
	_ally.force_visual_state_for_capture("clash")
	var husk: Node3D = FIELD.spawn_time_loop_husk(_effects, Vector3(-3.65, 0.0, -1.1), _player.global_position)
	FIELD.hold_time_loop_husk_for_capture(husk)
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
	var sanctuary: Dictionary = ULT.spawn_nine_swords_sanctuary(
		_effects, _player.global_position, _boss.global_position, _ally.global_position, _player.global_basis.z)
	var burst: Tween = sanctuary["tween"]
	burst.pause()
	burst.custom_step(0.40)
	_ally.rescue(false)
	_boss.receive_ultimate_sanctuary(_player.global_position, 68.0, 58.0)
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


func _capture_vfx_frames(path: String) -> bool:
	var window: Window = get_window()
	window.mode = Window.MODE_WINDOWED
	window.size = CAPTURE_SIZE
	_hud.prepare_capture(true)
	_hud.hide()
	_ally.force_visual_state_for_capture("overview")
	_ally.hide()
	_boss.force_visual_state_for_capture("overview")
	_boss.hide()

	_player.global_position = Vector3(-0.37, 0.0, -0.38)
	_camera.frame_capture(Vector3(-0.05, 0.82, -1.0), Vector3(-2.9, 3.05, -4.45), 33.0)
	_player.force_visual_state_for_capture("slash")
	if not await _save_vfx_frame(path, 0):
		return false

	_clear_effects()
	_player.global_position = Vector3(-1.55, 0.0, -0.40)
	_player.force_visual_state_for_capture("seal")
	_face_actor(_player, Vector3.ZERO)
	_camera.frame_capture(Vector3(-0.43, 0.79, 0.05), Vector3(1.83, 3.55, 4.52), 32.0)
	var seal: Tween = SwordArrayVfx.spawn_sword_seal_burst(
		_effects, _player.global_position, Vector3.INF, Vector3.ZERO)
	seal.pause()
	seal.custom_step(0.295)
	if not await _save_vfx_frame(path, 1):
		return false

	_clear_effects()
	_player.global_position = Vector3(-1.23, 0.0, -0.6)
	_boss.global_position = Vector3(1.34, 0.0, -0.62)
	_boss.show()
	_boss.force_visual_state_for_capture("clash")
	_face_actor(_player, _boss.global_position)
	_camera.frame_capture(Vector3(0.0, 0.28, 0.10), Vector3(0.26, 5.14, 5.44), 34.0)
	var sanctuary: Dictionary = ULT.spawn_nine_swords_sanctuary(
		_effects, _player.global_position, _boss.global_position, Vector3.ZERO, _player.global_basis.z)
	var burst: Tween = sanctuary["tween"]
	burst.pause()
	burst.custom_step(0.42)
	if not await _save_vfx_frame(path, 2):
		return false

	_camera.frame_capture(Vector3(0.15, 0.92, -0.62), Vector3(1.1, 2.65, 5.7), 31.0)
	_hud.show()
	_hud.hold_impact_for_capture(0)
	if not await _save_vfx_frame(path, 3):
		return false
	_hud.hide()

	_clear_effects()
	_player.global_position = Vector3(-1.34, 0.0, 0.28)
	_boss.global_position = Vector3(1.29, 0.0, -0.29)
	_camera.frame_capture(Vector3(-0.02, 1.08, -0.08), Vector3(0.85, 2.58, 6.0), 32.0)
	_face_actor(_player, _boss.global_position)
	_player.force_visual_state_for_capture("gear")
	_boss.force_visual_state_for_capture("overview")
	_face_actor(_boss, _player.global_position)
	var muzzle: Vector3 = _player.global_position + Vector3.UP * 1.17
	var chest: Vector3 = _boss.global_position + Vector3.UP * 1.2
	FIELD.hold_for_capture(FIELD.spawn_orbiting_talismans(_effects, _player, 4.5), 0.49)
	FIELD.hold_for_capture(FIELD.spawn_silk_tether(_effects, muzzle, _boss), 0.35)
	FIELD.hold_for_capture(FIELD.spawn_cyber_beam(_effects, muzzle, chest), 0.065)
	if not await _save_vfx_frame(path, 4):
		return false

	_clear_effects()
	_player.hide()
	_boss.hide()
	_camera.frame_capture(Vector3(0.04, 0.82, 0.07), Vector3(-0.31, 2.24, 5.12), 30.0)
	var candle: Vector3 = Vector3(-0.69, 0.0, 1.45)
	var puck: Vector3 = Vector3(0.63, 0.0, 1.38)
	FIELD.hold_for_capture(FIELD.spawn_paradox_candle(_effects, candle), 0.32)
	FIELD.hold_for_capture(FIELD.spawn_arc_decoy(_effects, puck), 0.27)
	var husk: Node3D = FIELD.spawn_time_loop_husk(_effects, Vector3(0.11, 0.0, -0.48), Vector3(0.8, 0.0, 2.1))
	FIELD.hold_time_loop_husk_for_capture(husk)
	return await _save_vfx_frame(path, 5)


func _save_vfx_frame(path: String, index: int) -> bool:
	for _frame: int in range(5):
		await RenderingServer.frame_post_draw
	return _save_capture(path, VFX_FILES[index])


func _capture_water_vfx_frames(path: String) -> bool:
	const ORIGIN: Vector3 = Vector3(-2.0, 0.0, 0.0)
	const TARGET: Vector3 = Vector3(1.6, 0.0, 0.0)
	var window: Window = get_window()
	window.mode = Window.MODE_WINDOWED
	window.size = CAPTURE_SIZE
	_hud.hide()
	_ally.force_visual_state_for_capture("overview")
	_ally.hide()
	_arena.set_process(false)
	_arena._clock = 0.0
	_arena._process(0.0)
	_arena.set_blackout_factor(0.76)
	# Camera cuts must not inherit the preceding shot's fog illumination history.
	get_world_3d().environment.volumetric_fog_temporal_reprojection_enabled = false
	for motes: Node in _arena.find_children("*", "GPUParticles3D", true, false):
		(motes as GPUParticles3D).hide()
	_boss.global_position = TARGET
	_player.global_position = ORIGIN
	_face_actor(_player, TARGET)
	_face_actor(_boss, ORIGIN)
	_player.pose_water_wave_for_capture(0.0, ORIGIN, TARGET)
	var combo: WATER_COMBO = WATER_COMBO.spawn(_effects, ORIGIN, TARGET, Vector3.RIGHT, _player.get_water_wave_model())
	for index: int in range(WATER_VFX_TIMES.size()):
		var t: float = WATER_VFX_TIMES[index]
		_player.pose_water_wave_for_capture(t, ORIGIN, TARGET)
		_boss.force_visual_state_for_capture("overview" if index == 4 else "clash")
		_boss._hit_flash = 0.0
		_boss._rim.set_shader_parameter(&"u_hit_flash", 0.0)
		match index:
			0:
				_camera.frame_capture(Vector3(-1.25, 1.55, 0.0), Vector3(1.3, 4.4, 8.5), 39.0)
			1:
				_camera.frame_capture(Vector3(0.1, 1.40, 0.0), Vector3(2.2, 3.3, 7.0), 37.0)
			2:
				_camera.frame_capture(Vector3(1.25, 0.95, 0.0), Vector3(-2.4, 4.7, 8.5), 37.0)
			3:
				_camera.frame_capture(Vector3(1.6, 3.95, 0.0), Vector3(2.3, 7.2, 13.8), 43.0)
			4:
				_camera.frame_capture(Vector3(-0.4, 0.50, 0.0), Vector3(-3.3, 4.9, 6.8), 36.0)
			5:
				# Look along the advancing flank, with enough headroom for the nine-meter wake.
				_camera.frame_capture(Vector3(2.7, 1.05, 0.0), Vector3(-5.2, 2.15, 9.4), 39.0)
		# Billboards sample the active camera when the timeline is evaluated.
		combo.seek_for_capture(t)
		for _frame: int in range(5):
			await RenderingServer.frame_post_draw
		if not _save_capture(path, WATER_VFX_FILES[index]):
			return false
	return true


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
	# Rebuild each action so a reload cannot preserve the former Q / Shift / R bindings.
	var bindings: Dictionary[StringName, Array] = {
		&"move_up": [KEY_W, KEY_UP],
		&"move_down": [KEY_S, KEY_DOWN],
		&"move_left": [KEY_A, KEY_LEFT],
		&"move_right": [KEY_D, KEY_RIGHT],
		&"attack": [KEY_J],
		&"parry": [KEY_K],
		&"dodge": [KEY_SPACE],
		&"stealth_step": [KEY_SHIFT],
		&"module_page": [KEY_TAB],
		&"module_slot_1": [KEY_1],
		&"module_slot_2": [KEY_2],
		&"module_slot_3": [KEY_3],
		&"module_slot_4": [KEY_4],
		&"module_slot_5": [KEY_5],
		&"module_slot_6": [KEY_6],
		&"module_slot_7": [KEY_7],
		&"module_slot_8": [KEY_8],
		&"module_slot_9": [KEY_9],
		&"module_slot_10": [KEY_0],
		&"rescue_skill": [KEY_E],
		&"ultimate_skill": [KEY_R],
		&"water_wave_combo": [KEY_T],
		&"gear_skill": [KEY_F],
		&"item_slot_1": [KEY_Z],
		&"item_slot_2": [KEY_X],
		&"item_slot_3": [KEY_C],
		&"item_slot_4": [KEY_V],
		&"item_quick": [KEY_Q],
		&"item_cycle_prev": [KEY_BRACKETLEFT],
		&"item_cycle_next": [KEY_BRACKETRIGHT],
		&"toggle_module_deck": [KEY_M, KEY_B],
		&"restart": [KEY_F5, KEY_BACKSPACE],
		&"toggle_hints": [KEY_H],
	}
	for action: StringName in bindings:
		if InputMap.has_action(action):
			InputMap.action_erase_events(action)
		else:
			InputMap.add_action(action, 0.2)
		for key: Key in bindings[action]:
			var event: InputEventKey = InputEventKey.new()
			event.physical_keycode = key
			InputMap.action_add_event(action, event)
	_bind_mouse(&"attack", MOUSE_BUTTON_LEFT)
	_bind_mouse(&"parry", MOUSE_BUTTON_RIGHT)


func _bind_mouse(action: StringName, button: MouseButton) -> void:
	var event: InputEventMouseButton = InputEventMouseButton.new()
	event.button_index = button
	InputMap.action_add_event(action, event)
