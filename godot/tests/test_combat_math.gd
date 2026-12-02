extends SceneTree

const CATALOG: GDScript = preload("res://scripts/combat/loadout_catalog.gd")
const MATH: GDScript = preload("res://scripts/combat/combat_math.gd")
const SFX: GDScript = preload("res://scripts/combat/sfx_synth.gd")
const ATOMIC_WRITER: GDScript = preload("res://scripts/tools/atomic_file_writer.gd")
const WATER_COMBO: GDScript = preload("res://scripts/vfx/water_wave_combo_vfx.gd")
const WATER_SFX: GDScript = preload("res://scripts/combat/water_combo_sfx.gd")
const ORIGIN: Vector3 = Vector3.ZERO
const FORWARD: Vector3 = Vector3.BACK

var _passed: int = 0
var _failed: int = 0


func _initialize() -> void:
	_test_arc()
	_test_corridor()
	_test_parry()
	_test_lunge_parry()
	_test_sword_seal_radius()
	_test_damage()
	_test_knockback()
	_test_angle_lerp()
	_test_combo()
	_test_audio_loop_end()
	_test_atomic_file_writer()
	_test_rule_math()
	_test_module_presets()
	_test_module_casts_and_tickets()
	_test_equipment_and_belt()
	_test_duel.call_deferred()


func _finish() -> void:
	if _failed == 0:
		print("PASS combat_math (%d checks)" % _passed)
		quit(0)
	else:
		printerr("FAIL combat_math (%d passed, %d failed)" % [_passed, _failed])
		quit(1)


func _test_arc() -> void:
	_check(MATH.is_in_arc(ORIGIN, FORWARD, Vector3(0, 6, 2), 3.0, 45.0), "arc ignores elevation")
	_check(not MATH.is_in_arc(ORIGIN, FORWARD, Vector3.FORWARD, 3.0, 45.0), "arc rejects behind")
	_check(not MATH.is_in_arc(ORIGIN, FORWARD, FORWARD * 3.1, 3.0, 45.0), "arc rejects out of range")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, Vector3(1, 0, 1), 3.0, 45.0), "arc includes angle boundary")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, FORWARD * 3.25, 3.0, 45.0, 0.26), "arc includes range radius")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, Vector3(1.2, 0, 1), 3.0, 45.0, 0.20), "arc includes angular radius")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, ORIGIN, 3.0, 45.0), "arc accepts coincident points")
	_check(not MATH.is_in_arc(ORIGIN, ORIGIN, FORWARD, 3.0, 45.0), "arc rejects undefined forward")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, FORWARD * 3.0, 3.0, 45.0), "arc includes range boundary")
	var corner_rad: float = deg_to_rad(70.0)
	var corner_target: Vector3 = Vector3(sin(corner_rad) * 4.52, 0.0, cos(corner_rad) * 4.52)
	_check(not MATH.is_in_arc(ORIGIN, FORWARD, corner_target, 4.1, 65.0, 0.43), "arc rejects outer corner beyond sector distance")
	var edge_touch: Vector3 = Vector3(sin(corner_rad) * 4.1, 0.0, cos(corner_rad) * 4.1)
	_check(MATH.is_in_arc(ORIGIN, FORWARD, edge_touch, 4.1, 65.0, 0.43), "arc accepts circle touching sector corner")


func _test_corridor() -> void:
	_check(MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(0, 2, 3), 5.0, 1.0), "corridor centerline")
	_check(MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(1, 0, 4), 5.0, 1.0), "corridor lateral boundary")
	_check(not MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(1.01, 0, 4), 5.0, 1.0), "corridor beyond width")
	_check(not MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(0, 0, -0.1), 5.0, 1.0), "corridor behind origin")
	_check(not MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(0, 0, 5.1), 5.0, 1.0), "corridor beyond length")
	_check(MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(1.2, 0, 5.2), 5.0, 1.0, 0.30), "corridor circle corner touch")
	_check(not MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(1.2, 0, 5.2), 5.0, 1.0, 0.25), "corridor rejects short circle corner")
	_check(MATH.is_in_corridor(ORIGIN, Vector3.RIGHT, Vector3(3, 0, 0.8), 5.0, 1.0), "corridor rotates with forward")


func _test_parry() -> void:
	_check(MATH.classify_parry(-0.01) == "miss", "parry negative elapsed")
	_check(MATH.classify_parry(0.0) == "perfect", "parry starts immediately")
	_check(MATH.classify_parry(0.24) == "perfect", "parry includes perfect boundary")
	_check(MATH.classify_parry(0.2401) == "guard", "guard starts after perfect boundary")
	_check(MATH.classify_parry(0.42) == "guard", "guard includes final boundary")
	_check(MATH.classify_parry(0.4201) == "miss", "outside guard is a miss")
	_check(MATH.classify_parry(0.10, 0.07, 0.11) == "guard", "parry honors supplied windows")


func _test_damage() -> void:
	_check(MATH.compute_damage(20.0, false, false) == 20, "normal damage")
	_check(MATH.compute_damage(20.0, false, true) == 29, "parry damage")
	_check(MATH.compute_damage(20.0, true, false) == 40, "posture damage")
	_check(MATH.compute_damage(20.0, true, true) == 44, "stacked damage cap")
	_check(MATH.compute_damage(-20.0, true, true) == 0, "damage cannot heal")


func _test_lunge_parry() -> void:
	const DT: float = 1.0 / 60.0
	const SPEED: float = 15.5
	const REACH: float = 0.88
	const RADIUS: float = 0.43
	const PERFECT: float = 0.24
	for distance: float in [2.0, 4.25, 6.0]:
		var first_flash: int = -1
		var contact: int = -1
		var remaining: float = 0.72
		var travel: float = 0.0
		var first_flash_in_windup: bool = false
		for frame: int in range(90):
			if remaining > 0.0:
				remaining = maxf(0.0, remaining - DT)
			else:
				travel += SPEED * DT
				if MATH.is_in_corridor(ORIGIN, FORWARD, FORWARD * distance, travel + REACH, 0.93, RADIUS):
					contact = frame
					break
			if first_flash < 0 and MATH.should_flash_lunge_parry(
				remaining, distance - travel, SPEED, REACH, RADIUS, PERFECT, DT
			):
				first_flash = frame
				first_flash_in_windup = remaining > 0.0
		var description: String = "lunge at %.2fm" % distance
		_check(first_flash >= 0 and contact > first_flash, "%s flashes before contact" % description)
		_check(first_flash_in_windup == (distance < 6.0), "%s flashes in the expected phase" % description)
		var input_frame: int = first_flash + 1
		# Player physics runs first and advances the parry timer on the input frame.
		var elapsed: float = float(contact - input_frame + 1) * DT
		_check(MATH.classify_parry(elapsed, PERFECT) == "perfect", "%s next-frame input is perfect" % description)
		_check(elapsed <= PERFECT - 0.005, "%s retains the safety margin" % description)
	_check(not MATH.should_flash_lunge_parry(0.0, 6.0, SPEED, REACH, RADIUS, PERFECT),
		"a full 6m lunge cannot flash before travel closes the gap")


func _test_sword_seal_radius() -> void:
	const RADIUS: float = 4.6
	_check(MATH.is_in_radius(ORIGIN, Vector3(0.0, 5.0, -4.6), RADIUS),
		"sword seal includes the horizontal boundary and ignores elevation")
	_check(MATH.is_in_radius(Vector3(1.0, 0.0, 1.0), Vector3(4.0, 0.0, 4.0), RADIUS),
		"sword seal reaches a diagonal target within radius")
	_check(not MATH.is_in_radius(ORIGIN, Vector3(4.0, 0.0, 4.0), RADIUS),
		"sword seal rejects a target outside the circle but within its bounding box")
	_check(not MATH.is_in_radius(ORIGIN, FORWARD * 4.61, RADIUS),
		"sword seal rejects a target just beyond its radius")


func _test_knockback() -> void:
	var impulse: Vector3 = Vector3(3.0, 0.0, 4.0)
	var velocity: Vector3 = impulse
	for _index: int in range(5):
		var next_velocity: Vector3 = MATH.step_knockback(velocity, 10.0, 0.1)
		_check(next_velocity.length() < velocity.length(), "knockback decays monotonically")
		velocity = next_velocity
	_check(velocity.is_zero_approx(), "knockback reaches zero")
	_check(MATH.step_knockback(impulse, 10.0, 1.0) == Vector3.ZERO, "knockback cannot overshoot zero")
	_check(MATH.step_knockback(impulse, 10.0, 0.0) == impulse, "knockback zero delta")


func _test_angle_lerp() -> void:
	var left: float = deg_to_rad(170.0)
	var right: float = deg_to_rad(-170.0)
	var middle: float = MATH.angle_lerp_rad(left, right, 0.5)
	_check(is_equal_approx(absf(middle), PI), "angle uses shortest path through PI")
	var reverse: float = MATH.angle_lerp_rad(right, left, 0.25)
	_check(is_equal_approx(rad_to_deg(reverse), -175.0), "angle wraps the reverse direction")
	_check(is_equal_approx(MATH.angle_lerp_rad(left, right, 0.0), left), "angle zero weight")


func _test_combo() -> void:
	_check(MATH.COMBO_STEPS.size() == 3, "exactly three steps")
	var previous_damage: int = 0
	var previous_posture: int = 0
	var previous_animation_start: float = -1.0
	for step: Dictionary in MATH.COMBO_STEPS:
		var damage: int = int(step["damage"])
		var posture_damage: int = int(step["posture"])
		var animation_start: float = float(step["anim_start"])
		_check(damage > previous_damage, "combo damage increases")
		_check(posture_damage > previous_posture, "combo posture damage increases")
		_check(animation_start > previous_animation_start, "combo slices advance through animation")
		_check(float(step["windup"]) < float(step["cancel_at"]), "combo cannot cancel in windup")
		_check(float(step["cancel_at"]) < float(step["recovery"]), "combo cancels before recovery duration")
		_check(float(step["active"]) > 0.0 and float(step["hitstop"]) > 0.0, "combo active and hitstop are positive")
		previous_damage = damage
		previous_posture = posture_damage
		previous_animation_start = animation_start


func _test_audio_loop_end() -> void:
	var amb: AudioStreamWAV = ResourceLoader.load("res://assets/audio/subway_ambience.wav") as AudioStreamWAV
	_check(amb != null, "subway_ambience.wav loads as AudioStreamWAV")
	if amb != null:
		var expected: int = roundi(amb.get_length() * float(amb.mix_rate))
		var computed: int = SFX.compute_loop_end(amb)
		_check(computed == expected, "compute_loop_end matches get_length * mix_rate even when QOA compressed")
		_check(computed >= 350000, "8-second 44.1kHz ambience computes full frame count (~352800)")
	_check(SFX.compute_loop_end(null) == 0, "compute_loop_end guards null stream")


func _test_atomic_file_writer() -> void:
	var existing: String = ProjectSettings.globalize_path("res://project.godot")
	var existing_dir: String = ProjectSettings.globalize_path("res://scripts")
	_check(ATOMIC_WRITER.write_exclusive_bytes(existing, PackedByteArray([0])) == ERR_ALREADY_EXISTS,
		"atomic writer refuses to overwrite an existing file")
	_check(ATOMIC_WRITER.write_exclusive_bytes("", PackedByteArray([0])) == ERR_INVALID_PARAMETER,
		"atomic writer rejects empty destination path")
	_check(ATOMIC_WRITER._link_exclusive(existing, existing_dir, existing_dir.get_base_dir(), existing_dir.get_file()) == ERR_ALREADY_EXISTS,
		"atomic writer link step refuses existing directory target")
	_check(not FileAccess.file_exists(existing_dir.path_join("project.godot")),
		"atomic writer link step does not link into an existing directory")


func _test_rule_math() -> void:
	_check(MATH.compute_rail_suction_velocity(ORIGIN).is_equal_approx(FORWARD * 3.2), "rail pulls south")
	_check(is_equal_approx(MATH.compute_rail_suction_velocity(Vector3(0, 2, 5.85)).z, 0.8), "rail near-edge ramp")
	var suction_target: Vector3 = Vector3(0, 0, 6.35)
	_check(MATH.compute_rail_suction_velocity(suction_target, suction_target.z) == ORIGIN, "rail stops at target")
	_check(MATH.compute_rail_suction_velocity(Vector3(0, 0, 7.0)) == ORIGIN, "rail stops past target")
	_check(MATH.compute_rail_suction_velocity(ORIGIN, 6.35, -1.0) == ORIGIN, "disabled rail pull")
	_check(is_equal_approx(MATH.compute_rail_suction_velocity(ORIGIN, 6.35, 3.2, 0.5).z, 1.6), "half suction resistance")
	_check(MATH.compute_rail_suction_velocity(ORIGIN, 6.35, 3.2, 2.0) == ORIGIN, "full suction resistance")
	_check(is_equal_approx(MATH.compute_rail_suction_velocity(ORIGIN, 6.35, 3.2, -1.0).z, 3.2), "negative resistance clamped")
	_check(not MATH.is_yellow_line_violation(Vector3(0, 10, 6.0), 6.0), "yellow line includes boundary")
	_check(MATH.is_yellow_line_violation(Vector3(0, 0, 6.06)), "yellow line positive violation")
	_check(MATH.is_yellow_line_violation(Vector3(0, 0, -6.06)), "yellow line negative violation")
	_check(not MATH.is_yellow_line_violation(Vector3(0, 0, 5.95)), "point caller preserves center-only limit")
	_check(not MATH.is_yellow_line_violation(Vector3(0, 0, 5.95), 6.05, -0.43), "negative body radius clamps")
	_check(is_equal_approx(MATH.compute_action_noise(20.0, 0.45), 9.0), "equipment scales noise")
	_check(MATH.compute_action_noise(80.0, 1.0, true) == 0.0, "veil zeroes action noise")
	_check(MATH.compute_action_noise(80.0, 2.0) == 100.0, "noise caps at 100")
	_check(MATH.compute_action_noise(-1.0, 2.0) == 0.0, "negative action noise clamps")
	_check(MATH.compute_action_noise(20.0, -1.0) == 0.0, "negative noise multiplier clamps")
	_check(MATH.is_in_silence_blindspot(12.0, 0.65, false, false), "still at blindspot boundary")
	_check(MATH.is_in_silence_blindspot(12.0, 3.0, true, false), "crouching moves in blindspot")
	_check(not MATH.is_in_silence_blindspot(12.0, 0.66, false, false), "running leaves blindspot")
	_check(not MATH.is_in_silence_blindspot(12.01, 0.0, true, false), "noise leaves blindspot")
	_check(not MATH.is_in_silence_blindspot(0.0, 0.0, true, true), "rail violation defeats blindspot")
	_check(MATH.compute_rule_damage(0.0, false, false, true, true) == 0, "posture-only attack deals zero HP damage")
	_check(MATH.compute_rule_damage(100.0, false, false, true, false) == 32, "rule shell mitigates damage")
	_check(MATH.compute_rule_damage(100.0, true, false, true, false) == 200, "posture break bypasses shell")
	_check(MATH.compute_rule_damage(100.0, false, false, true, true) == 135, "paradox wins over shell")
	_check(MATH.compute_rule_damage(100.0, true, true, true, true) == 297, "paradox scales capped counter")
	_check(MATH.compute_rule_damage(1.0, false, false, true, false) == 1, "shell chip damage floor")
	_check(MATH.compute_rule_damage(26.0 * 1.14, false, false, false, true) == 40, "round damage once")
	_check(MATH.resolve_module_slot_index(0, 0) == 0, "first page start")
	_check(MATH.resolve_module_slot_index(0, 4) == 4, "first page end")
	_check(MATH.resolve_module_slot_index(1, 0) == 5, "second page start")
	_check(MATH.resolve_module_slot_index(1, 4) == 9, "second page end")
	_check(MATH.resolve_module_slot_index(-1, -1) == 0, "module indices clamp low")
	_check(MATH.resolve_module_slot_index(2, 9) == 9, "module indices clamp high")


func _test_module_presets() -> void:
	var loadout: CATALOG.LoadoutState = CATALOG.LoadoutState.new()
	_check(loadout.module_slots == CATALOG.SKILL_ORDER, "full ordered default deck")
	for count: int in range(1, 11):
		loadout.apply_skill_count_preset(count)
		_check(loadout.count_equipped_skills() == count, "preset equips %d" % count)
		_check(loadout.module_slots.slice(0, count) == CATALOG.SKILL_ORDER.slice(0, count), "preset skill identities %d" % count)
	loadout.apply_skill_count_preset(0)
	_check(loadout.count_equipped_skills() == 1, "preset clamps to minimum one")
	_check(not loadout.set_module_slot(0, &""), "cannot clear last skill")
	_check(loadout.set_module_slot(9, &"seal_break"), "last skill can move to another slot")
	_check(loadout.count_equipped_skills() == 1 and loadout.find_skill_slot(&"seal_break") == 9, "move preserves count")
	_check(not loadout.set_module_slot(9, &"invented"), "invalid skill rejected")
	_check(not loadout.set_module_slot(10, &"seal_break"), "invalid slot rejected")
	loadout.apply_skill_count_preset(20)
	_check(loadout.count_equipped_skills() == 10, "preset clamps to ten")
	_check(loadout.toggle_page() == 1 and loadout.active_page == 1, "flip to array page")
	_check(loadout.toggle_page() == 0 and loadout.active_page == 0, "flip to sword page")
	_check(loadout.find_skill_slot(&"") == -1, "empty skill has no slot")


func _test_module_casts_and_tickets() -> void:
	var loadout: CATALOG.LoadoutState = CATALOG.LoadoutState.new()
	_check(loadout.can_cast_slot(0, 18.0)["ok"], "stamina boundary may cast")
	_check(loadout.can_cast_slot(0, 17.9)["reason"] == &"stamina", "low stamina rejected")
	_check(loadout.can_cast_slot(0, 0.0, true)["ok"], "rescue override bypasses stamina")
	_check(loadout.can_cast_slot(-1, 100.0)["reason"] == &"bounds", "cast bounds guard")
	loadout.slot_cooldowns[0] = 3.0
	_check(loadout.can_cast_slot(0, 100.0)["reason"] == &"cooldown", "cooldown guard")
	var first: Dictionary = loadout.apply_ticket_punch(-2)
	var sealed: int = int(first["sealed_slot"])
	_check(first["applied"] and first["punches"] == 1 and sealed >= 0, "first ticket punch seals a skill")
	_check(sealed != 4, "ticket avoids ultimate when alternatives exist")
	_check(loadout.can_cast_slot(sealed, 100.0, true)["reason"] == &"sealed", "free cast cannot bypass seal")
	var second: Dictionary = loadout.apply_ticket_punch(-2)
	_check(second["sealed_slot"] != sealed and not second["purge_ready"], "second punch chooses a new slot")
	_check(loadout.apply_ticket_punch(7)["purge_ready"], "third punch arms purge")
	_check(loadout.apply_ticket_punch(7)["punches"] == 3, "punch count cannot overflow")
	loadout.clear_ticket_punches(2.5)
	_check(loadout.ticket_punches == 0 and not loadout.slot_sealed_timers.has(6.5), "clear removes punches and seals")
	_check(not loadout.apply_ticket_punch()["applied"], "immunity blocks ticket punches")
	loadout.step_timers(2.5)
	_check(is_equal_approx(loadout.slot_cooldowns[0], 0.5), "timer advances cooldowns")
	_check(loadout.apply_ticket_punch()["applied"], "immunity expires")
	loadout.step_timers(6.5)
	_check(not loadout.slot_sealed_timers.has(6.5) and loadout.can_cast_slot(0, 100.0)["ok"], "seals and cooldown expire")
	loadout.slot_cooldowns[1] = 2.0
	loadout.slot_sealed_timers[1] = 4.0
	_check(loadout.set_module_slot(0, &"sword_arc_wave"), "equipped skills swap")
	_check(loadout.module_slots[1] == &"seal_break" and loadout.slot_cooldowns[0] == 2.0, "swap carries skill cooldown")
	_check(loadout.slot_sealed_timers[0] == 4.0 and loadout.can_cast_slot(0, 100.0)["reason"] == &"sealed", "swap carries seal")
	loadout.apply_skill_count_preset(3)
	_check(loadout.slot_cooldowns[1] == 2.0 and loadout.slot_sealed_timers[1] == 4.0, "preset carries retained skill timers")
	_check(loadout.can_cast_slot(9, 100.0)["reason"] == &"empty", "empty slot cannot cast")
	loadout.apply_skill_count_preset(1)
	loadout.set_module_slot(0, &"nine_swords_ult")
	_check(loadout.apply_ticket_punch()["sealed_slot"] == 0, "lone ultimate can be sealed")


func _test_equipment_and_belt() -> void:
	var loadout: CATALOG.LoadoutState = CATALOG.LoadoutState.new()
	_check(loadout.primary_weapon_id == &"eq_bronze_sword", "default primary weapon")
	_check(loadout.offhand_gear_id == &"eq_cyber_disruptor", "default offhand gear")
	_check(loadout.set_primary_weapon(&"eq_heavy_blade") and loadout.primary_weapon_id == &"eq_heavy_blade", "switch primary")
	_check(not loadout.set_primary_weapon(&"eq_occult_tome"), "primary rejects offhand")
	for id: StringName in CATALOG.OFFHAND_GEARS:
		_check(loadout.set_offhand_gear(id) and loadout.offhand_gear_id == id, "equip %s" % id)
	_check(not loadout.set_offhand_gear(&"eq_bronze_sword"), "offhand rejects primary")
	loadout.gear_cooldown = 4.0
	loadout.step_timers(1.5)
	_check(is_equal_approx(loadout.gear_cooldown, 2.5), "gear timer advances")
	_check(loadout.belt_items == CATALOG.ITEM_ORDER, "default belt order")
	_check(loadout.item_charges == PackedInt32Array([2, 2, 2, 1]), "default belt quantities")
	_check(loadout.cycle_selected_item(-2) == 3, "cycle backward wraps")
	_check(loadout.cycle_selected_item(1) == 0, "cycle forward wraps")
	for index: int in range(CATALOG.ITEM_ORDER.size()):
		_check(loadout.consume_item(index) == CATALOG.ITEM_ORDER[index], "consume item %d" % index)
		_check(loadout.selected_item_slot == index, "consumption selects item %d" % index)
	_check(loadout.consume_item(3) == &"" and loadout.item_charges[3] == 0, "cannot over-consume")
	_check(loadout.consume_item(-1) == &"" and loadout.consume_item(4) == &"", "belt bounds guard")
	loadout.apply_ticket_punch()
	loadout.reset_runtime_for_duel()
	_check(loadout.gear_cooldown == 0.0 and loadout.ticket_punches == 0, "restart clears duel timers")
	_check(loadout.item_charges == PackedInt32Array([2, 2, 2, 1]), "restart refills belt")
	_check(loadout.primary_weapon_id == &"eq_heavy_blade", "restart retains equipment")


func _test_duel() -> void:
	_test_water_wave_combo()
	await _test_water_warmup()
	# Load the duel only after SceneTree has registered its autoloads.
	var script: GDScript = load("res://scripts/main.gd") as GDScript
	var scene: PackedScene = load("res://scenes/archive_3d/station_zero_3d.tscn") as PackedScene
	if scene == null or script == null or not script.can_instantiate():
		_check(false, "duel scene compiles")
		_finish()
		return
	var duel: Node3D = scene.instantiate() as Node3D
	root.add_child(duel)
	var player: Node3D = duel.get_node_or_null("Player") as Node3D
	var boss: Node3D = duel.get_node_or_null("BossInspector") as Node3D
	var ally: Node3D = duel.get_node_or_null("AllyLuJin") as Node3D
	var arena: Node3D = duel.get_node_or_null("TrainingHall") as Node3D
	if player == null or boss == null or ally == null or arena == null:
		_check(false, "duel instantiates all actors and arena")
		duel.free()
		_finish()
		return
	_test_actor_rig_contracts(player, boss, ally)
	var watchdog := Timer.new()
	watchdog.one_shot = true
	watchdog.process_mode = Node.PROCESS_MODE_ALWAYS
	watchdog.ignore_time_scale = true
	duel.add_child(watchdog)
	watchdog.timeout.connect(_duel_timeout)
	watchdog.start(25.0)
	var loadout: CATALOG.LoadoutState = player.get("loadout") as CATALOG.LoadoutState
	var boss_script: GDScript = boss.get_script() as GDScript
	var player_script: GDScript = player.get_script() as GDScript
	boss.set_physics_process(false)
	ally.set_physics_process(false)
	_check(ProjectSettings.get_setting("debug/file_logging/enable_file_logging") == false, "disable Godot file log")
	_check(ProjectSettings.get_setting("debug/file_logging/enable_file_logging.pc") == false, "disable PC file log")
	_check(_key_matches(&"restart", KEY_F5) and _key_matches(&"restart", KEY_BACKSPACE), "runtime restart bindings")
	_check(_key_matches(&"parry", KEY_K) and not _key_matches(&"parry", KEY_Q), "K parry frees Q")
	_check(_key_matches(&"item_quick", KEY_Q) and not _key_matches(&"dodge", KEY_SHIFT), "Shift freed for stealth")
	for action: StringName in [&"restart", &"dodge", &"parry", &"stealth_step", &"module_page",
			&"module_slot_10", &"item_cycle_prev", &"item_cycle_next", &"toggle_module_deck", &"ultimate_skill",
			&"water_wave_combo"]:
		var settings: Dictionary = ProjectSettings.get_setting("input/" + String(action))
		var serialized: Array = settings["events"]
		var live: Array[InputEvent] = InputMap.action_get_events(action)
		_check(serialized.size() == live.size(), "%s serialized event count matches" % action)
		for event: InputEvent in serialized:
			_check(InputMap.action_has_event(action, event), "%s serialized event matches live" % action)
	_send_key(KEY_M)
	_check(is_equal_approx(Engine.time_scale, 0.05) and player.deck_open, "M opens deck and slows duel")
	_send_key(KEY_B)
	_check(is_equal_approx(Engine.time_scale, 1.0) and not player.deck_open, "B closes deck and restores speed")
	_send_key(KEY_TAB)
	_check(loadout.active_page == 1, "Tab flips real duel page")
	_send_key(KEY_2)
	_check(player._queued_slot == 6, "normal number resolves active page")
	_send_key(KEY_TAB)
	_send_key(KEY_1, true)
	_check(player._queued_slot == 5, "Alt number resolves second page")
	_send_key(KEY_0)
	_check(player._queued_slot == 9, "0 directly addresses slot 10")
	_send_key(KEY_E)
	_check(player._queued_slot == loadout.find_skill_slot(&"seal_break"), "E addresses equipped rescue")
	_send_key(KEY_R)
	_check(player._queued_slot == loadout.find_skill_slot(&"nine_swords_ult"), "live R queues ultimate")
	_send_key(KEY_X)
	_check(loadout.item_charges[1] == 1 and is_instance_valid(boss.active_decoy), "belt decoy reaches boss")
	_send_key(KEY_Q)
	_check(loadout.item_charges[1] == 0, "Q consumes selected decoy")
	boss._begin_blackout()
	_check(is_equal_approx(arena._environment.ambient_light_energy, 0.28 * 0.28), "blackout dims ambient")
	boss._begin_mimic_broadcast()
	_check(is_equal_approx(arena._environment.ambient_light_energy, 0.28), "blackout exit restores ambient")
	boss.ticket_punch_triggered.emit("check")
	boss.ticket_punch_triggered.emit("check")
	boss.ticket_punch_triggered.emit("check")
	_check(loadout.ticket_punches == 3 and boss._state == boss_script.State.PURGE_EXECUTION,
		"third ticket triggers actual boss purge")
	_send_key(KEY_C)
	_check(loadout.ticket_punches == 0 and loadout.punch_immune_timer > 0.0, "belt mud seal clears and protects")
	ally.global_position = player.global_position + Vector3.RIGHT * 2.0
	ally.force_visual_state_for_capture("crisis")
	_send_key(KEY_R)
	await create_timer(0.65).timeout
	_check(ally.can_fight() and player.in_sanctuary_dome(), "ultimate impacts, rescues Lu Jin and leaves dome")
	var hp_before_dome_hit: float = player.hp
	player.receive_boss_attack(40.0, boss.global_position, true)
	_check(is_equal_approx(player.hp, hp_before_dome_hit - 14.0), "actual sanctuary dome mitigates 65% of damage")
	loadout.punch_immune_timer = 0.0
	boss.ticket_punch_triggered.emit("sanctuary punch check")
	_check(loadout.ticket_punches == 0, "dome alone blocks ticket punches")
	player.global_position = player._dome_center + Vector3.LEFT * 5.0
	boss.ticket_punch_triggered.emit("outside sanctuary punch check")
	_check(not player.in_sanctuary_dome() and loadout.ticket_punches == 1, "outside dome no field immunity")
	_send_key(KEY_F5)
	_check(is_equal_approx(player.hp, player_script.MAX_HP) and loadout.item_charges[1] == 2,
		"restart resets actual duel")
	await _test_duel_skills(duel, player, boss, ally, loadout)
	await _test_duel_gear(duel, player, boss, ally, loadout)
	await _test_duel_stealth(player, boss, ally)
	await _test_round_one_combat(duel, player, boss, ally, loadout)
	await _test_round_one_feedback(duel, player, boss, ally, loadout)
	_test_water_wave_duel(duel, player, boss, ally)
	_send_key(KEY_F5)
	var idle_slot: WATER_COMBO = player._water_wave_standby
	var idle_sheet: WeakRef
	if is_instance_valid(idle_slot):
		var ribbon := idle_slot.get_node_or_null(^"crescent_wave/BowWave/SurgingCrescent1") as MeshInstance3D
		if ribbon != null and ribbon.mesh != null:
			idle_sheet = weakref(ribbon.mesh)
	duel.free()
	_check(not is_instance_valid(idle_slot) and idle_sheet != null and idle_sheet.get_ref() == null,
		"freeing the duel frees its last water standby and its generated mesh")
	await process_frame
	await process_frame
	_finish()


func _test_actor_rig_contracts(player: Node3D, boss: Node3D, ally: Node3D) -> void:
	var clips: Array[StringName] = [
		&"idle", &"sneak_torch", &"run", &"dash", &"interact_crouch",
		&"slash_combo", &"ranged_fire", &"occult_cast", &"parry", &"hurt_down",
	]
	for entry: Array in [
		[player, "Player", "player_male_48h"],
		[boss, "BossInspector", "boss_inspector"],
		[ally, "LuJin", "lujin"],
	]:
		var actor: Node3D = entry[0]
		var rig_name: String = entry[1]
		var animation: AnimationPlayer = actor.get("_animation") as AnimationPlayer
		_check(animation != null, "%s has an imported animation player" % rig_name)
		if animation == null:
			continue
		var model: Node = animation.get_parent()
		var expected_path: String = "res://assets/models/%s.glb" % entry[2]
		_check(model.scene_file_path == expected_path, "%s uses %s" % [rig_name, expected_path])
		var skeleton: Skeleton3D = model.get_node_or_null(rig_name + "/Skeleton3D") as Skeleton3D
		_check(skeleton != null, "%s/Skeleton3D exists" % rig_name)
		if skeleton != null:
			for socket_name: String in ["RightHandSocket", "LeftHandSocket"]:
				_check(skeleton.find_bone(socket_name) >= 0, "%s resolves %s" % [rig_name, socket_name])
			for node: Node in skeleton.get_children():
				var socket: BoneAttachment3D = node as BoneAttachment3D
				if socket != null and socket.bone_name in ["RightHandSocket", "LeftHandSocket"]:
					_check(socket.bone_idx >= 0, "%s binds %s" % [rig_name, socket.bone_name])
		for clip: StringName in clips:
			_check(animation.has_animation(clip), "%s contains %s" % [rig_name, clip])
		if animation.has_animation(&"slash_combo"):
			_check(animation.get_animation(&"slash_combo").length >= 2.8, "%s slash combo covers fight timestamps" % rig_name)

		if actor == boss:
			continue
		var body: MeshInstance3D = model.find_child("SkinnedMesh", true, false) as MeshInstance3D
		var has_surfaces: bool = body != null and body.mesh != null and body.mesh.get_surface_count() > 0
		_check(has_surfaces, "%s has a skinned body mesh" % rig_name)
		if has_surfaces:
			for surface: int in range(body.mesh.get_surface_count()):
				var material: StandardMaterial3D = body.get_active_material(surface) as StandardMaterial3D
				_check(material != null and material.albedo_texture != null
					and material.normal_enabled and material.normal_texture != null
					and material.roughness_texture != null
					and material.shading_mode == BaseMaterial3D.SHADING_MODE_PER_PIXEL
					and material.next_pass is ShaderMaterial, "%s surface %d retains PBR and rim pass" % [rig_name, surface])

	var capsule: CapsuleShape3D
	for child: Node in ally.get_children():
		var collision: CollisionShape3D = child as CollisionShape3D
		if collision != null and collision.shape is CapsuleShape3D:
			capsule = collision.shape as CapsuleShape3D
			break
	var callout: Label3D = ally.get("_callout") as Label3D
	_check(capsule != null and is_equal_approx(capsule.height, 1.76), "LuJin capsule is 1.76 m")
	_check(callout != null and is_equal_approx(callout.position.y, 2.06), "LuJin callout is 2.06 m above the actor")


func _reset_test_duel(boss: Node3D, ally: Node3D) -> void:
	_send_key(KEY_F5)
	boss.set_physics_process(false)
	ally.set_physics_process(false)


func _test_water_wave_combo() -> void:
	const TEXTURE_SIZES: Dictionary[String, Vector2i] = {
		"res://assets/textures/vfx/water_splash_flipbook_4x4.png": Vector2i(2048, 2048),
		"res://assets/textures/vfx/water_wave_ribbon_sheet.png": Vector2i(2048, 2048),
		"res://assets/textures/vfx/water_wave_normal.png": Vector2i(1024, 1024),
		"res://assets/textures/vfx/water_flow_noise.png": Vector2i(512, 512),
	}
	for path: String in TEXTURE_SIZES:
		var texture: Texture2D = load(path) as Texture2D if ResourceLoader.exists(path) else null
		_check(texture != null and Vector2i(texture.get_size()) == TEXTURE_SIZES[path], "water texture loads: " + path)

	const BOUNDS: Array[float] = [0.0, 1.25, 2.6, 4.5, 7.1, 8.35, 9.6]
	const STAGES: Array[StringName] = [&"crescent_wave", &"body_surge", &"twin_pierce",
			&"crimson_pillars", &"frost_gather", &"hydro_blade", &"finished"]
	var cues: Array[StringName] = WATER_SFX.all_cue_ids()
	var expected_cues: Array[StringName] = STAGES.slice(0, 6)
	_check(cues.size() == expected_cues.size(), "water exposes exactly six audio cues")
	for cue: StringName in expected_cues:
		_check(cue in cues, "water audio lists %s" % cue)
		_check(WATER_SFX.get_stream(cue) is AudioStream, "water audio loads %s" % cue)
	for index: int in range(BOUNDS.size()):
		_check(WATER_COMBO.classify_stage(BOUNDS[index]) == STAGES[index], "water starts %s at boundary" % STAGES[index])
		if index > 0:
			_check(WATER_COMBO.classify_stage(BOUNDS[index] - 0.001) == STAGES[index - 1],
				"water holds %s until next boundary" % STAGES[index - 1])
	_check(WATER_COMBO.classify_stage(10.0) == &"finished", "water remains finished after 9.6 seconds")
	_check(not WATER_COMBO.is_actor_dissolved(1.299) and WATER_COMBO.is_actor_dissolved(1.30)
		and WATER_COMBO.is_actor_dissolved(2.25) and not WATER_COMBO.is_actor_dissolved(2.251),
		"water body dissolve includes both endpoints")

	var host: Node3D = Node3D.new()
	root.add_child(host)
	var beats: Array[StringName] = []
	var stage_entries: Array[StringName] = []
	var record_stage: Callable = func(stage: StringName) -> void: stage_entries.append(stage)
	var record_beat: Callable = func(stage: StringName, impact: Vector3) -> void:
		_check(impact.is_finite(), "finite world impact for %s" % stage)
		beats.append(stage)
	const TARGET: Vector3 = Vector3(3.6, 0.0, 0.0)
	var actor := MeshInstance3D.new()
	actor.mesh = BoxMesh.new()
	var original_surface := StandardMaterial3D.new()
	actor.set_surface_override_material(0, original_surface)
	host.add_child(actor)
	var combo: WATER_COMBO = WATER_COMBO.spawn(host, Vector3.ZERO, TARGET, Vector3.RIGHT, actor, record_beat, record_stage)
	var normal: Texture2D = load("res://assets/textures/vfx/water_wave_normal.png") as Texture2D
	var ribbons: int = 0
	var all_bound: bool = true
	for piece: MeshInstance3D in combo.find_children("*", "MeshInstance3D", true, false):
		var skin := piece.material_override as ShaderMaterial
		if skin != null and skin.shader == WATER_COMBO.RIBBON:
			ribbons += 1
			all_bound = all_bound and skin.get_shader_parameter(&"wave_normal") == normal
	_check(normal != null and ribbons > 0 and all_bound, "all water ribbons bind the baked wave normal")
	var crest_geometry: Dictionary[NodePath, Transform3D] = {}
	var crest_spray: Array[Transform3D] = []
	var sheet_ref: WeakRef
	var droplet_ref: WeakRef
	const SAMPLES: Array[float] = [0.0, 0.72, 1.65, 3.55, 5.55, 7.85, 8.75, 9.6]
	const MIN_DROPLETS: Array[int] = [80, 140, 150, 180, 100, 160]
	const LANDMARKS: Array[NodePath] = [^"BowWave/SurgingCrescent1", ^"TravellingTorrent/LiquidCoil5",
			^"PiercingCut1", ^"SwordLight8", ^"CausticReflection", ^"HydroBlade/BeveledIceSpine"]
	for index: int in range(SAMPLES.size()):
		combo.seek_for_capture(SAMPLES[index])
		_check(not combo.is_processing() and is_equal_approx(combo.elapsed, SAMPLES[index]),
			"water seeks and holds %.2fs" % SAMPLES[index])
		if index == SAMPLES.size() - 1:
			_check(_water_visible_geometry(combo).is_empty(), "finished water effect has no visible meshes")
			continue
		if index == 0:
			continue
		var stage: int = index - 1
		var phase: Node3D = combo.get_node_or_null(NodePath(String(STAGES[stage]))) as Node3D
		_check(phase != null and phase.is_visible_in_tree(), "active water stage is %s" % STAGES[stage])
		if phase == null:
			continue
		var landmark: MeshInstance3D = phase.get_node_or_null(LANDMARKS[stage]) as MeshInstance3D
		_check(landmark != null and landmark.mesh != null and landmark.is_visible_in_tree(), "visible %s" % LANDMARKS[stage])
		var spray: Array[Transform3D] = _sample_water_spray(phase, SAMPLES[index] - BOUNDS[stage], MIN_DROPLETS[stage])
		if index == 1:
			crest_geometry = _water_visible_geometry(combo)
			crest_spray = spray
			if landmark != null and landmark.mesh != null:
				sheet_ref = weakref(landmark.mesh)
			var batch := phase.get_node_or_null(^"Spray") as MultiMeshInstance3D
			if batch != null and batch.multimesh != null and batch.multimesh.mesh != null:
				droplet_ref = weakref(batch.multimesh.mesh)
	combo.seek_for_capture(0.72)
	_check(not crest_geometry.is_empty() and crest_geometry == _water_visible_geometry(combo),
		"backward seek from finished restores the exact crescent geometry")
	var crest: Node3D = combo.get_node_or_null(^"crescent_wave") as Node3D
	_check(crest != null and crest_spray.size() == 3 and _sample_water_spray(crest, 0.72, 80) == crest_spray,
		"backward seek restores the same particle positions, directions and sizes")
	_check(beats.is_empty(), "scrubbing through every beat never triggers combat")
	combo.seek_for_capture(1.65)
	_check(stage_entries == [&"crescent_wave"], "capture seeks never dispatch stage cues")
	combo.free()
	_check(sheet_ref != null and sheet_ref.get_ref() == null, "freeing a cast releases its ribbon mesh")
	_check(droplet_ref != null and droplet_ref.get_ref() == null, "freeing a cast releases its spray mesh")
	_check(actor.visible and actor.material_override == null and actor.get_active_material(0) == original_surface,
		"freeing a dissolved combo restores the original actor surface and visibility")

	stage_entries.clear()
	combo = WATER_COMBO.spawn(host, Vector3.ZERO, TARGET, Vector3.RIGHT, null, record_beat, record_stage)
	_check(stage_entries == [&"crescent_wave"], "live water cues the crescent immediately on cast")
	combo._process(0.54)
	_check(beats.is_empty(), "no water impact before the first beat")
	combo._process(0.02)
	_check(beats == [&"crescent_wave"], "first live water impact crosses 0.55")
	_check(stage_entries == [&"crescent_wave"], "water impact does not replay the crescent cue")
	combo._process(2.90)
	_check(beats == [&"crescent_wave", &"body_surge", &"twin_pierce"], "hitch dispatches both crossed water impacts")
	_check(stage_entries == expected_cues.slice(0, 3), "hitch dispatches both crossed stage starts")
	combo._process(5.18)
	combo.mark_blade_connected()
	combo._process(0.03)
	_check(beats == [&"crescent_wave", &"body_surge", &"twin_pierce", &"crimson_pillars", &"hydro_blade"],
		"all five live water impacts fire once in order")
	_check(stage_entries == expected_cues, "all six stage cues fire once in order, including frost gather")
	_check(WATER_COMBO.hydro_blade_reach_at(8.60) < 4.0 and is_equal_approx(WATER_COMBO.hydro_blade_reach_at(8.75), 9.5),
		"hydro blade reach matches visual tip sweep")
	combo.free()
	host.free()


func _test_water_warmup() -> void:
	var host := Node3D.new()
	root.add_child(host)
	var camera := Camera3D.new()
	host.add_child(camera)
	camera.position = Vector3(4.0, 2.0, 3.0)
	camera.rotation.y = 0.7
	camera.make_current()
	var actor := MeshInstance3D.new()
	actor.mesh = BoxMesh.new()
	host.add_child(actor)
	var warm: Node3D = WATER_COMBO.warmup(host, actor)
	_check(is_instance_valid(warm) and warm.get_parent() == host, "warmup belongs to the supplied scene")
	if is_instance_valid(warm):
		var visible_phases: int = 0
		for id: StringName in WATER_COMBO.STAGES:
			var phase := warm.get_node_or_null(NodePath(String(id))) as Node3D
			if phase != null and phase.is_visible_in_tree():
				visible_phases += 1
		_check(visible_phases == WATER_COMBO.STAGES.size() and warm.scale.is_equal_approx(Vector3.ONE * 0.0005)
			and warm.global_position.is_equal_approx(camera.to_global(Vector3.FORWARD * 2.5)),
			"all six phases warm up inside the camera frustum")
		var shaders: Array[Shader] = []
		var flare_modes: Array[bool] = []
		var mist_visible: bool = false
		var spray_visible: bool = false
		for piece: GeometryInstance3D in warm.find_children("*", "GeometryInstance3D", true, false):
			if not piece.is_visible_in_tree():
				continue
			var material := piece.material_override as ShaderMaterial
			if material != null:
				shaders.append(material.shader)
				if material.shader == WATER_COMBO.MIST and piece is MultiMeshInstance3D:
					mist_visible = true
				elif material.shader == WATER_COMBO.FLOOR_FX:
					flare_modes.append(true if material.get_shader_parameter(&"star_flare") else false)
			elif piece is MultiMeshInstance3D:
				spray_visible = true
		_check(WATER_COMBO.RIBBON in shaders and WATER_COMBO.GHOST in shaders and WATER_COMBO.PILLAR in shaders
			and WATER_COMBO.SPLASH in shaders and WATER_COMBO.MIST in shaders and mist_visible
			and true in flare_modes and false in flare_modes and spray_visible,
			"warmup submits all six water shaders, mist batches, both flare modes, and droplet instances")
		_check(not WATER_COMBO.MIST.code.contains("hint_screen_texture"),
			"mist shader avoids hint_screen_texture screen copies")
		await process_frame
		_check(is_instance_valid(warm) and actor.visible and actor.material_override == null,
			"the first warmup frame preserves the live actor")
		for frame in range(5):
			await process_frame
		_check(not is_instance_valid(warm), "warmup retires after its startup frames")
	_check(actor.visible and actor.material_override == null, "warmup leaves the live actor visible with its own material")
	host.free()


func _water_visible_geometry(effect: Node3D) -> Dictionary[NodePath, Transform3D]:
	var geometry: Dictionary[NodePath, Transform3D] = {}
	for child: Node in effect.find_children("*", "MeshInstance3D", true, false):
		var mesh: MeshInstance3D = child as MeshInstance3D
		if mesh.mesh != null and mesh.is_visible_in_tree():
			geometry[effect.get_path_to(mesh)] = mesh.global_transform
	return geometry


func _check_crest_tangents(mesh: Mesh) -> void:
	if mesh == null or mesh.get_surface_count() == 0:
		_check(false, "the prepared crest has a mesh surface")
		return
	var surface: Array = mesh.surface_get_arrays(0)
	if (surface.size() != Mesh.ARRAY_MAX or not (surface[Mesh.ARRAY_VERTEX] is PackedVector3Array)
			or not (surface[Mesh.ARRAY_NORMAL] is PackedVector3Array) or not (surface[Mesh.ARRAY_TEX_UV] is PackedVector2Array)
			or not (surface[Mesh.ARRAY_TANGENT] is PackedFloat32Array)):
		_check(false, "the prepared crest uploads position, normal, UV and tangent channels")
		return
	var vertices: PackedVector3Array = surface[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = surface[Mesh.ARRAY_NORMAL]
	var uvs: PackedVector2Array = surface[Mesh.ARRAY_TEX_UV]
	var tangents: PackedFloat32Array = surface[Mesh.ARRAY_TANGENT]
	var complete: bool = vertices.size() > 0 and normals.size() == vertices.size() and uvs.size() == vertices.size() \
		and tangents.size() == 4 * vertices.size()
	_check(complete, "each crest vertex carries a normal, UV and signed tangent")
	if not complete:
		return
	var valid: bool = true
	for i: int in range(vertices.size()):
		var row: int = 4 * i
		var tangent := Vector3(tangents[row], tangents[row + 1], tangents[row + 2])
		valid = valid and tangent.is_finite() and not tangent.is_zero_approx() and is_equal_approx(absf(tangents[row + 3]), 1.0)
	_check(valid, "all crest tangents are finite and nonzero with unit handedness")
	var mid: int = vertices.size() >> 1
	if mid < 1 or mid + 1 >= vertices.size():
		_check(false, "the folded crest has an interior vertex")
		return
	var offset: int = 4 * mid
	var axis := Vector3(tangents[offset], tangents[offset + 1], tangents[offset + 2])
	var bitangent: Vector3 = normals[mid].cross(axis) * tangents[offset + 3]
	_check(uvs[mid].x > 0.0 and uvs[mid].x < 1.0 and uvs[mid - 1].y < uvs[mid].y and uvs[mid].y < uvs[mid + 1].y
		and is_equal_approx(uvs[mid - 1].x, uvs[mid + 1].x) and absf(normals[mid].dot(axis)) < 0.001
		and bitangent.dot(vertices[mid + 1] - vertices[mid - 1]) > 0.0, "crest handedness points across the fold toward increasing V")


func _check_flank_swords(combo: WATER_COMBO) -> void:
	for path: NodePath in [^"twin_pierce/GoldSwordsman", ^"twin_pierce/CyanSwordsman"]:
		var ghost := combo.get_node_or_null(path) as Node3D
		var weapons: Array[MeshInstance3D] = []
		if ghost != null:
			for weapon: MeshInstance3D in ghost.find_children("weapon_*", "MeshInstance3D", true, false):
				if weapon.is_visible_in_tree():
					weapons.append(weapon)
		var socket: BoneAttachment3D
		if weapons.size() == 1 and weapons[0].name == &"weapon_sword" and weapons[0].mesh != null:
			socket = weapons[0].get_parent() as BoneAttachment3D
		_check(socket != null and socket.bone_name == &"RightHandSocket" and socket.bone_idx >= 0,
			"%s draws one sword attached to its right hand" % path)


func _sample_water_spray(phase: Node3D, age: float, min_count: int) -> Array[Transform3D]:
	var samples: Array[Transform3D] = []
	var batch: WATER_COMBO.SprayBatch = phase.get_node_or_null(^"Spray") as WATER_COMBO.SprayBatch
	if batch == null or batch.multimesh == null or batch.multimesh.mesh == null:
		_check(false, "%s has a spray mesh" % phase.name)
		return samples
	var buffer: MultiMesh = batch.multimesh
	var count: int = buffer.instance_count if buffer.visible_instance_count < 0 else buffer.visible_instance_count
	var packed: PackedFloat32Array = batch.instance_data
	var populated: bool = batch._seeds.size() == buffer.instance_count and packed.size() == buffer.instance_count * WATER_COMBO.SprayBatch.STRIDE
	_check(batch.is_visible_in_tree() and count >= min_count and populated,
		"%s has sufficient visible, individually seeded droplets" % phase.name)
	if count < min_count or not populated:
		return samples
	var valid: bool = true
	for i: int in [0, 1, count - 1]:
		# Inspect the actual upload buffer even when RenderingServer uses its dummy backend.
		var row: int = i * WATER_COMBO.SprayBatch.STRIDE
		var x_axis: Vector3 = Vector3(packed[row], packed[row + 4], packed[row + 8])
		var y_axis: Vector3 = Vector3(packed[row + 1], packed[row + 5], packed[row + 9])
		var z_axis: Vector3 = Vector3(packed[row + 2], packed[row + 6], packed[row + 10])
		var point: Vector3 = Vector3(packed[row + 3], packed[row + 7], packed[row + 11])
		var uploaded: Transform3D = Transform3D(Basis(x_axis, y_axis, z_axis), point)
		valid = valid and uploaded.is_equal_approx(batch._trajectory(age, i, batch._seeds[i]))
		valid = valid and uploaded.is_finite() and point.y >= 0.0 and y_axis.length() > 0.0
		if DisplayServer.get_name() != "headless":
			valid = valid and buffer.get_instance_transform(i).is_equal_approx(uploaded)
		samples.append(uploaded)
	_check(valid and samples[0].origin.distance_squared_to(samples[1].origin) > 0.00001,
		"%s emits finite, spatially distinct droplets" % phase.name)
	return samples


func _test_water_wave_duel(duel: Node3D, player: Node3D, boss: Node3D, ally: Node3D) -> void:
	_reset_test_duel(boss, ally)
	var effects: Node3D = duel.get_node("CombatEffects")
	var slot: WATER_COMBO = player._water_wave_standby
	_check(is_instance_valid(slot) and slot.get_parent() == effects and not slot.visible and not slot.is_processing(),
		"restart prepares an idle scene-owned water slot")
	var prepared_sheet: Mesh
	if is_instance_valid(slot):
		var ribbon := slot.get_node_or_null(^"crescent_wave/BowWave/SurgingCrescent1") as MeshInstance3D
		if ribbon != null:
			prepared_sheet = ribbon.mesh
	_check_crest_tangents(prepared_sheet)
	boss.global_position = player.global_position + Vector3.RIGHT * 3.2
	player.stamina = 19.0
	_check(not player.cast_water_wave_combo(Vector3.RIGHT) and player.water_wave_cooldown == 0.0,
		"water requires 20 stamina before consuming cooldown")
	player.stamina = 20.0
	_check(player.cast_water_wave_combo(Vector3.RIGHT) and player.water_wave_cooldown > 0.0
		and is_zero_approx(player.stamina), "water starts at exactly 20 stamina and starts cooldown")
	var combo: WATER_COMBO = player.get("_water_wave_vfx") as WATER_COMBO
	var model: Node3D = player.get_water_wave_model()
	if is_instance_valid(combo):
		var ribbon := combo.get_node_or_null(^"crescent_wave/BowWave/SurgingCrescent1") as MeshInstance3D
		_check(combo == slot and prepared_sheet != null and ribbon != null and ribbon.mesh == prepared_sheet,
			"the first cast reuses the standby node and its prebuilt crest mesh")
	_check(is_instance_valid(combo) and combo.get_parent() == duel.get_node("CombatEffects"),
		"water cast spawns the live VFX under CombatEffects")
	if is_instance_valid(combo):
		player.stamina = 80.0
		_check(not player.cast_water_wave_combo(Vector3.RIGHT) and player._water_wave_vfx == combo and player.stamina == 80.0,
			"active water cast refuses a duplicate without cost")
		var player_hp: float = player.hp
		var boss_hp: float = boss.hp
		player.receive_boss_attack(40.0, boss.global_position, true)
		_check(is_equal_approx(player_hp, player.hp), "water cast protects the player")
		combo._process(0.56)
		_check(boss.hp < boss_hp and boss.posture > 0.0, "live water beat applies boss damage and posture")
		var animation: AnimationPlayer = player._animation
		player._process(1.0 / 120.0)
		var pose_time: float = animation.current_animation_position
		combo._process(1.0 / 120.0)
		player._process(1.0 / 120.0)
		_check(animation.current_animation_position > pose_time,
			"the sword pose advances between two draws without a physics tick")
		combo.seek_for_capture(1.65)
		_check(not model.is_visible_in_tree(), "body surge hides the actual player model")
	_reset_test_duel(boss, ally)
	_check(model.is_visible_in_tree() and player.water_wave_cooldown == 0.0 and not is_instance_valid(player._water_wave_vfx),
		"restart during water dissolve clears cast and restores player visibility")
	_check(is_instance_valid(player._water_wave_standby) and player._water_wave_standby.get_parent() == effects
		and (not is_instance_valid(slot) or slot.get_parent() == null), "restart detaches the old slot and prepares a replacement")
	boss.global_position = player.global_position + Vector3.RIGHT * 3.2
	var initial_hp: float = boss.hp
	_send_key(KEY_T)
	combo = player._water_wave_vfx
	_check(is_instance_valid(combo), "physical T starts water combo through duel input")
	if is_instance_valid(combo):
		combo._process(1.65)
		_check(not model.visible, "live surge dissolves the player")
		combo._process(1.90)
		_check_flank_swords(combo)
		combo._process(1.70)
		_check(is_equal_approx(Engine.time_scale, 1.0), "the first four connected beats preserve the running clock")
		combo._process(WATER_COMBO.TOTAL_DURATION - combo.elapsed + 0.01)
		_check(Engine.time_scale < 1.0, "the connected hydro blade triggers hitstop")
		_check(is_equal_approx(initial_hp - boss.hp, 144.0) and duel._posture_breaks == 1,
			"five connected beats damage and break the stationary inspector")
		_check(model.visible and not is_instance_valid(player._water_wave_vfx) and player._cast_iframes == 0.0,
			"natural finish releases cast protection and restores the player")
	_check(player.water_wave_cooldown > 0.0 and not player.cast_water_wave_combo(Vector3.RIGHT),
		"water cooldown blocks a repeat after the finisher")
	_check(is_instance_valid(combo) and combo.get_parent() == effects and not combo.visible and not combo.is_processing(),
		"the finished cast returns to standby")
	if is_instance_valid(combo):
		player.water_wave_cooldown = 0.0
		boss.global_position = player.global_position + Vector3.BACK * 5.8
		_check(player.cast_water_wave_combo(Vector3.BACK) and player._water_wave_vfx == combo and is_zero_approx(combo.elapsed),
			"recasting after cooldown reuses the same slot and resets its timeline")
		combo.seek_for_capture(5.55)
		var pillar := combo.get_node("crimson_pillars/SwordLight8") as MeshInstance3D
		_check(pillar.global_position.slide(Vector3.UP).is_equal_approx(boss.global_position.slide(Vector3.UP)),
			"reused pillar geometry follows the second target's heading and range")

	# Mechanical guard: a Boss 6m ahead of the hydro-blade draw origin must not take finisher
	# damage before the visual blade tip reaches 6m (t=8.60s -> ~3.66m), and must be hit once on arrival.
	_reset_test_duel(boss, ally)
	boss.global_position = player.global_position + Vector3.RIGHT * 3.2
	slot = player._water_wave_standby
	duel._clear_effects(true)
	_check(not is_instance_valid(slot), "clearing effects frees the idle water slot")
	_check(player.cast_water_wave_combo(Vector3.RIGHT), "re-cast water combo for blade tip sweep guard")
	combo = player._water_wave_vfx
	if is_instance_valid(combo):
		var draw_origin: Vector3 = player._water_wave_target - Vector3.RIGHT * 2.8
		combo._process(8.35)
		boss.global_position = draw_origin + Vector3.RIGHT * 6.0
		var hp_before_blade: float = boss.hp
		var posture_before_blade: float = boss.posture
		combo._process(0.25)
		_check(is_equal_approx(boss.hp, hp_before_blade) and is_equal_approx(boss.posture, posture_before_blade),
			"hydro blade does not hit 6m boss before tip arrival at 8.60s")
		combo._process(0.15)
		var hp_after_blade: float = boss.hp
		var posture_after_blade: float = boss.posture
		_check(hp_after_blade < hp_before_blade and posture_after_blade > posture_before_blade,
			"hydro blade hits 6m boss once tip sweeps through at 8.75s")
		combo._process(0.90)
		_check(is_equal_approx(boss.hp, hp_after_blade) and is_equal_approx(boss.posture, posture_after_blade),
			"hydro blade connects only once across remaining sweep frames")


func _test_duel_skills(
		duel: Node3D, player: Node3D, boss: Node3D, ally: Node3D, loadout: CATALOG.LoadoutState
) -> void:
	_reset_test_duel(boss, ally)
	ally.global_position = player.global_position + Vector3.RIGHT * 2.0
	ally.force_visual_state_for_capture("crisis")
	boss.global_position = player.global_position + Vector3.LEFT * 3.0
	var seal: Dictionary = CATALOG.SKILLS[&"seal_break"]
	var boss_hp_before_seal: float = boss.hp
	player.stamina = 0.0
	_send_key(KEY_E)
	await create_timer(0.05).timeout
	_check(ally.can_fight() and is_equal_approx(player.stamina, 35.0), "E rescues at zero stamina")
	_check(boss_hp_before_seal - boss.hp == float(seal["damage"]) and boss.posture == float(seal["posture"]),
		"sword seal deals catalog 26 damage and 30 posture against unshelled inspector")

	_reset_test_duel(boss, ally)
	boss.global_position = player.global_position + Vector3.LEFT * 3.0
	boss_hp_before_seal = boss.hp
	boss._begin_mimic_broadcast()
	player._cast_module_slot(loadout.find_skill_slot(&"seal_break"), Vector3.LEFT)
	_check(not boss.is_mimic_broadcasting() and boss_hp_before_seal - boss.hp == float(seal["damage"])
		and boss.posture == float(seal["posture"]), "sword seal applies catalog damage and posture when interrupting mimic")

	_reset_test_duel(boss, ally)
	var hud: CanvasLayer = duel.get_node("DuelHud") as CanvasLayer
	var effects: Node3D = duel.get_node("CombatEffects") as Node3D
	var field: GDScript = load("res://scripts/vfx/tactical_field_vfx.gd") as GDScript
	boss.global_position = player.global_position + Vector3.RIGHT * 4.0
	boss._begin_mimic_broadcast()
	var husk: Node3D = field.spawn_time_loop_husk(
		effects, player.global_position + Vector3.RIGHT * 3.0, player.global_position)
	_check(hud._broadcast.visible, "boss broadcast shows live HUD banner")
	_check(player._cast_module_slot(1, Vector3.RIGHT), "sword wave casts")
	_check(not boss.is_mimic_broadcasting() and not hud._broadcast.visible and husk.is_queued_for_deletion(),
		"sword wave interrupts broadcast and destroys intersected husk")

	_reset_test_duel(boss, ally)
	player._add_noise(55.0)
	_check(player._cast_module_slot(2, Vector3.RIGHT) and player.get_noise_snapshot()["noise"] == 0.0,
		"golden lock erases existing noise")
	var hp: float = player.hp
	player.receive_boss_attack(50.0, boss.global_position, true)
	_check(is_equal_approx(player.hp, hp - 5.0), "golden lock absorbs 45 incoming damage")

	_reset_test_duel(boss, ally)
	husk = field.spawn_time_loop_husk(effects, player.global_position + Vector3.RIGHT, player.global_position)
	_check(player._cast_module_slot(3, Vector3.RIGHT) and player.in_bagua_ward(), "bagua field surrounds player")
	_check(husk.is_queued_for_deletion() and player.get_suction_resistance() >= 0.85, "bagua destroys husk and resists pull")
	boss.ticket_punch_triggered.emit("check")
	_check(loadout.ticket_punches == 0, "bagua protects against ticket punch")

	_reset_test_duel(boss, ally)
	var origin: Vector3 = player.global_position
	_check(player._cast_module_slot(5, Vector3.RIGHT), "first blink casts")
	_check(player.global_position.distance_to(origin) > 3.0 and player.has_blink_recall(), "blink moves and leaves beacon")
	_check(player._cast_module_slot(5, Vector3.LEFT), "recall casts despite initial cooldown")
	_check(player.global_position.distance_to(origin) < 0.05 and not player.has_blink_recall(), "recall returns to beacon")

	_reset_test_duel(boss, ally)
	ally.global_position = player.global_position + Vector3.RIGHT * 2.0
	ally.hp = 50.0
	player.hp = 50.0
	boss._begin_mimic_broadcast()
	_check(player._cast_module_slot(6, Vector3.RIGHT), "huangzhong casts")
	_check(player.hp == 74.0 and ally.hp == 88.0 and ally._rage > 0.0 and not boss.is_mimic_broadcasting(),
		"huangzhong heals, inspires ally and ends broadcast")

	_reset_test_duel(boss, ally)
	boss._begin_mimic_broadcast()
	_check(player._cast_module_slot(7, Vector3.RIGHT), "dayan casts")
	_check(boss._paradox_exposed and not boss.is_mimic_broadcasting(), "dayan reveals and exposes paradox")

	_reset_test_duel(boss, ally)
	var boss_script: GDScript = boss.get_script() as GDScript
	boss.global_position = player.global_position + Vector3.RIGHT * 4.0
	boss._begin_backstab("check")
	_check(player._cast_module_slot(8, Vector3.RIGHT), "immortal silk casts")
	_check(boss._state == boss_script.State.PARRIED_STUN and is_equal_approx(boss._duration, 1.35),
		"immortal silk cancels backstab and binds")

	_reset_test_duel(boss, ally)
	_check(player._cast_module_slot(9, Vector3.RIGHT), "wuyan casts")
	player.stamina = 40.0
	hp = player.hp
	_check(player.receive_boss_attack(27.0, boss.global_position, true) == "perfect_dodge"
		and player.hp == hp and player.stamina == 75.0, "wuyan evades first hit and refunds stamina")
	_check(player.receive_boss_attack(27.0, boss.global_position, true) == "hit" and player.hp < hp,
		"wuyan triggers once")

	_reset_test_duel(boss, ally)
	ally.global_position = player.global_position + Vector3.RIGHT * 2.0
	ally.force_visual_state_for_capture("crisis")
	_check(player._cast_module_slot(4, Vector3.RIGHT), "ultimate starts windup")
	_reset_test_duel(boss, ally)
	ally.force_visual_state_for_capture("crisis")
	await create_timer(0.43).timeout
	_check(ally.is_critical() and player._dome_until == 0.0 and not boss._paradox_exposed,
		"restart invalidates pending ultimate impact")


func _test_duel_gear(
		duel: Node3D, player: Node3D, boss: Node3D, ally: Node3D, loadout: CATALOG.LoadoutState
) -> void:
	_reset_test_duel(boss, ally)
	_send_key(KEY_F)
	_check(player._right_weapons["weapon_cyber"].visible and loadout.gear_cooldown > 0.0,
		"F draws disruptor onto right-hand socket")
	await create_timer(0.39).timeout
	_check(player._right_weapons["weapon_sword"].visible and not player._right_weapons["weapon_cyber"].visible,
		"blade returns after disruptor draw")

	_reset_test_duel(boss, ally)
	_send_key(KEY_M)
	var deck: CanvasLayer = duel.get_node("ModuleDeckOverlay") as CanvasLayer
	var tome_button: Button = deck._gears[&"eq_occult_tome"]
	tome_button.pressed.emit()
	_check(player._left_weapons["weapon_occult"].visible and loadout.offhand_gear_id == &"eq_occult_tome",
		"deck gear button updates left-hand mesh live")
	var heavy_button: Button = deck._weapons[&"eq_heavy_blade"]
	heavy_button.pressed.emit()
	_check(player._right_weapons["weapon_tactical"].visible and loadout.primary_weapon_id == &"eq_heavy_blade",
		"deck primary button updates right-hand mesh live")
	loadout.slot_cooldowns[4] = 12.0
	loadout.slot_sealed_timers[4] = 6.0
	deck._apply_preset(3)
	deck._apply_preset(10)
	_check(is_equal_approx(loadout.slot_cooldowns[4], 12.0) and is_equal_approx(loadout.slot_sealed_timers[4], 6.0),
		"deck edits preserve outstanding seal and cooldown")
	_send_key(KEY_B)
	player._add_noise(55.0)
	_send_key(KEY_F)
	_check(player.get_noise_snapshot()["noise"] == 0.0 and player._silence_until > player._clock,
		"tome F opens silence veil and clears noise")

	_reset_test_duel(boss, ally)
	_send_key(KEY_M)
	var gauntlet_button: Button = deck._gears[&"eq_aegis_gauntlet"]
	gauntlet_button.pressed.emit()
	_send_key(KEY_B)
	_send_key(KEY_F)
	var hp: float = player.hp
	player.receive_boss_attack(40.0, boss.global_position, true)
	_check(player.get_suction_resistance() == 1.0 and player._knockback == Vector3.ZERO
		and is_equal_approx(player.hp, hp - 26.0), "gauntlet F anchors and mitigates damage")
	player.stamina = 20.0
	_send_key(KEY_Z)
	_check(player.hp == hp and player.stamina == 50.0 and loadout.item_charges[0] == 1, "Z heals and restores stamina")
	_send_key(KEY_V)
	_check(boss._paradox_exposed and boss.posture >= 45.0 and loadout.item_charges[3] == 0, "V exposes paradox and adds posture")
	boss.ticket_punch_triggered.emit("candle punch check")
	_check(player.has_field_punch_immunity() and loadout.ticket_punches == 0, "paradox candle blocks punches in its field")

	_reset_test_duel(boss, ally)
	loadout.apply_ticket_punch()
	loadout.slot_cooldowns[4] = 8.0
	_send_key(KEY_K)
	await create_timer(0.055).timeout
	boss._deliver_player_strike(45.0, true)
	await process_frame
	_check(loadout.ticket_punches == 0 and loadout.punch_immune_timer > 2.4
		and loadout.slot_cooldowns[4] <= 6.5, "perfect parry clears punches and refunds cooldown")
	_check(is_equal_approx(boss.posture, 38.0 * 1.05), "perfect parry applies equipped heavy blade multiplier")


func _test_duel_stealth(player: Node3D, boss: Node3D, ally: Node3D) -> void:
	_reset_test_duel(boss, ally)
	_set_key(KEY_D, true)
	await create_timer(0.44).timeout
	var running: Dictionary = player.get_noise_snapshot()
	_check(float(running["noise"]) > 10.0 and float(running["speed"]) > 6.0, "running raises noise at normal speed")
	_set_key(KEY_SHIFT, true)
	await create_timer(0.33).timeout
	var crouching: Dictionary = player.get_noise_snapshot()
	var animation: AnimationPlayer = player.get("_animation") as AnimationPlayer
	_check(crouching["crouching"] and is_equal_approx(float(crouching["speed"]), 6.8 * 0.54),
		"holding Shift crouch-walks at 54% speed")
	_check(float(crouching["noise"]) <= 0.01 and animation.current_animation == &"sneak_torch",
		"crouch decays noise and plays sneak_torch")
	_set_key(KEY_SHIFT, false)
	_set_key(KEY_D, false)


func _test_round_one_combat(
		duel: Node3D, player: Node3D, boss: Node3D, ally: Node3D, loadout: CATALOG.LoadoutState
) -> void:
	_reset_test_duel(boss, ally)
	var player_script: GDScript = player.get_script() as GDScript
	var boss_script: GDScript = boss.get_script() as GDScript
	var radius: float = player_script.BODY_RADIUS
	_check(MATH.is_yellow_line_violation(Vector3(0, 0, 5.95), 6.05, radius), "south capsule crosses before wall")
	_check(MATH.is_yellow_line_violation(Vector3(0, 0, -5.95), 6.05, radius), "north capsule crosses before wall")
	_check(not MATH.is_yellow_line_violation(Vector3(0, 0, 5.61), 6.05, radius), "capsule inside warning band stays legal")
	var hud: CanvasLayer = duel.get_node("DuelHud") as CanvasLayer
	var noise_status: Label = hud.get("_noise_status") as Label
	player._noise = 31.9
	player._emit_noise()
	_check(noise_status.text.contains("静默") and not boss._player_exposed_by_noise(), "HUD and boss agree below 32 noise")
	player._noise = 32.0
	player._emit_noise()
	_check(noise_status.text.contains("暴露") and boss._player_exposed_by_noise(), "HUD and boss agree at 32 noise")
	player._noise = 0.0
	player.global_position.z = 5.95
	player._emit_noise()
	_check(noise_status.text.contains("暴露") and boss._player_exposed_by_noise(), "yellow line exposes even at zero noise")
	boss._begin_mimic_broadcast()
	boss._update_mimic_broadcast()
	_check(loadout.ticket_punches == 1, "mimic broadcast punches at reachable yellow line")

	_reset_test_duel(boss, ally)
	loadout.set_primary_weapon(&"eq_bronze_sword")
	boss.global_position = Vector3.ZERO
	player.global_position = Vector3.RIGHT * 2.0
	ally.global_position = Vector3(2.5, 0.0, -0.65)
	ally.force_visual_state_for_capture("crisis")
	boss._enter_state(boss_script.State.STRIKE_EXECUTE, 0.26)
	boss._lock_dir = Vector3.RIGHT
	player._start_parry(Vector3.LEFT)
	boss._resolve_execution()
	await process_frame
	_check(ally.can_fight() and is_equal_approx(boss.posture, 50.0 * 1.18), "bronze execution parry rescues and deals 59 posture")

	_reset_test_duel(boss, ally)
	boss._enter_state(boss_script.State.SHADOW_BACKSTAB_STRIKE, 0.16)
	boss.apply_parried_recoil(player.global_position)
	_check(is_equal_approx(boss.posture, 48.0 * 1.18), "backstab parry scales its own 48 posture")

	_reset_test_duel(boss, ally)
	boss.set_physics_process(true)
	var husk_origin: Vector3 = player.global_position + Vector3.RIGHT * 2.0
	player._start_parry(Vector3.RIGHT)
	boss._resolve_husk_strike(husk_origin, Vector3.LEFT)
	boss.set_physics_process(false)
	await process_frame
	_check(player.parry_streak == 1 and is_zero_approx(boss.posture), "parried 1999 husk adds zero boss posture")

	_reset_test_duel(boss, ally)
	boss.set_physics_process(true)
	boss.receive_ultimate_sanctuary(player.global_position, 0.0, 0.0)
	var token: int = boss._seal_vfx_token
	_check(boss._ultimate_pending, "boss has pending ultimate stun before finish")
	duel._finish_duel(false)
	var finished_state: int = boss._state
	_check(boss._seal_vfx_token > token and not boss._ultimate_pending, "finish invalidates boss action token")
	await create_timer(0.42).timeout
	_check(boss._state == finished_state and not boss._counter_vulnerable, "boss ultimate timer cannot stun after finish")

	_reset_test_duel(boss, ally)
	boss.receive_ultimate_sanctuary(player.global_position, 0.0, 0.0)
	boss._resolve_ultimate_stun(boss._seal_vfx_token, Vector3.RIGHT)
	_check(not boss._counter_vulnerable and not boss._ultimate_pending, "boss skips stun while physics is stopped")

	_reset_test_duel(boss, ally)
	var effects: Node3D = duel.get_node("CombatEffects") as Node3D
	boss.global_position = player.global_position + Vector3.RIGHT * 2.0
	boss.hp = 1.0
	boss.receive_sword_seal(player.global_position)
	_check(duel._finished, "lethal sword seal ends the duel")
	await create_timer(0.26, true, false, true).timeout
	_check(effects.find_children("*", "Label3D", false, false).is_empty(),
		"lethal seal cannot schedule delayed post-duel hit text")


func _test_round_one_feedback(
		duel: Node3D, player: Node3D, boss: Node3D, ally: Node3D, loadout: CATALOG.LoadoutState
) -> void:
	_reset_test_duel(boss, ally)
	var effects: Node3D = duel.get_node("CombatEffects") as Node3D
	player.edit_module_slot(0, &"")
	player.edit_module_slot(4, &"")
	player.edit_module_slot(0, &"sword_arc_wave")
	player.edit_module_slot(4, &"star_blink")
	_send_key(KEY_E)
	_send_key(KEY_R)
	var labels: Array[Node] = effects.find_children("*", "Label3D", false, false)
	var rescue_notice: Label3D = labels[0] as Label3D if labels.size() >= 2 else null
	var ultimate_notice: Label3D = labels[1] as Label3D if labels.size() >= 2 else null
	_check(rescue_notice != null and rescue_notice.text == "未装载断锋剑印", "unslotted E gives its specific notice")
	_check(ultimate_notice != null and ultimate_notice.text == "未装载九锋镇界", "unslotted R gives its specific notice")
	if rescue_notice != null and ultimate_notice != null:
		_check(is_equal_approx(ultimate_notice.global_position.y - rescue_notice.global_position.y, 0.44),
			"same-position E and R notices stack vertically")
	await create_timer(0.05).timeout
	_check(loadout.slot_cooldowns[0] == 0.0 and loadout.slot_cooldowns[4] == 0.0, "unslotted shortcuts never cast replacements")
	player.edit_module_preset(10)

	var impact: GDScript = load("res://scripts/vfx/impact_vfx.gd") as GDScript
	var popup_origin: Vector3 = player.global_position + Vector3.UP * 1.95
	impact.spawn_floating_text(effects, popup_origin + Vector3.RIGHT * 2.0, "far", Color.WHITE)
	var far_label: Label3D = effects.get_child(effects.get_child_count() - 1) as Label3D
	_check(is_equal_approx(far_label.global_position.y, popup_origin.y), "distant labels use a separate stack")
	await create_timer(0.20, true, false, true).timeout
	impact.spawn_floating_text(effects, popup_origin, "expired", Color.WHITE)
	var fresh_label: Label3D = effects.get_child(effects.get_child_count() - 1) as Label3D
	_check(is_equal_approx(fresh_label.global_position.y, popup_origin.y), "label stack expires after 180 ms")

	var field: GDScript = load("res://scripts/vfx/tactical_field_vfx.gd") as GDScript
	var husk: Node3D = field.spawn_time_loop_husk(effects, player.global_position + Vector3.RIGHT * 2.0, player.global_position)
	var ultimate: GDScript = load("res://scripts/vfx/nine_swords_ult_vfx.gd")
	var burst: Dictionary = ultimate.spawn_nine_swords_sanctuary(
		effects, player.global_position, boss.global_position, player.global_position)
	var sanctuary: Node3D = burst["node"]
	var timeline: Tween = burst["tween"]
	timeline.pause()
	timeline.custom_step(0.42)
	_check(sanctuary.find_child("GuardianDome", true, false) == null, "sanctuary has no GuardianDome")
	var has_sphere: bool = false
	var guardians: int = 0
	for node: Node in sanctuary.find_children("*", "MeshInstance3D", true, false):
		var mesh: MeshInstance3D = node as MeshInstance3D
		has_sphere = has_sphere or mesh.mesh is SphereMesh
		if mesh.name.begins_with("GuardianBlade") and mesh.visible:
			guardians += 1
	_check(not has_sphere and guardians == 6, "sanctuary has six planted blades and no spherical mesh")
	sanctuary.free()
	var decoy: Node3D = field.spawn_arc_decoy(effects, Vector3.ZERO)
	var candle: Node3D = field.spawn_paradox_candle(effects, Vector3.ZERO)
	for prop: Node3D in [decoy, candle, husk]:
		_check(prop.find_children("*", "Label3D", true, false).is_empty(), "%s has no floating label" % prop.name)
	decoy.free()
	candle.free()
	var spectral: Node3D = husk.get_node_or_null("SpectralInspector") as Node3D
	_check(spectral != null, "husk instantiates spectral inspector model")
	if spectral != null:
		var ghosts: Array[Node] = spectral.find_children("*", "MeshInstance3D", true, false)
		_check(ghosts.size() >= 3, "husk contains rigged body, shears and lantern")
		var all_spectral: bool = true
		for node: Node in ghosts:
			var mesh: MeshInstance3D = node as MeshInstance3D
			var material: StandardMaterial3D = mesh.material_override as StandardMaterial3D
			all_spectral = all_spectral and mesh.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF 				and material != null and material.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED 				and material.albedo_color.is_equal_approx(Color(0.03, 0.05, 0.07, 0.76)) and material.next_pass is ShaderMaterial
		_check(all_spectral, "all husk meshes are translucent, unshaded and shadow-free")
		field.hold_time_loop_husk_for_capture(husk)
		await create_timer(0.09).timeout
		var animation: AnimationPlayer = spectral.get_node("AnimationPlayer") as AnimationPlayer
		_check(husk.process_mode == Node.PROCESS_MODE_DISABLED and animation.assigned_animation == &"slash_combo"
			and is_equal_approx(animation.current_animation_position, 1.78), "disabled capture keeps raised-shears pose")
	_test_south_rail_framing(duel, player)
	husk.free()


func _test_south_rail_framing(duel: Node3D, player: Node3D) -> void:
	var rig: Node3D = duel.get_node("TacticalCamera") as Node3D
	var camera: Camera3D = rig.get("_camera") as Camera3D
	var camera_script: GDScript = rig.get_script() as GDScript
	var hud: CanvasLayer = duel.get_node("DuelHud") as CanvasLayer
	var module_panel: Panel = hud.get("_module_panel") as Panel
	var dock: Rect2 = module_panel.get_global_rect()
	_check(dock.size == Vector2(238, 168), "module dock has exact compact bounds")
	player.global_position = Vector3(14.0, 0.0, 5.5)
	camera.fov = camera_script.MIN_LIVE_FOV
	var subjects: Array[AABB] = rig._protected_bounds()
	rig._frame_live(Vector3(14.0, 0.80, 5.5), subjects)
	var rails_clear: bool = true
	for index: int in range(subjects.size() - 3, subjects.size()):
		var bounds: AABB = subjects[index]
		var projected_rail: Rect2 = Rect2(camera.unproject_position(bounds.get_endpoint(0)), Vector2.ZERO)
		for corner: int in range(1, 8):
			projected_rail = projected_rail.expand(camera.unproject_position(bounds.get_endpoint(corner)))
		rails_clear = rails_clear and not dock.intersects(projected_rail)
	_check(rails_clear, "six-meter south rail and lip clear left dock at far-right warning band")

	var view_size: Vector2 = get_root().get_visible_rect().size
	var offset: Vector3 = camera_script.OFFSET
	var base_distance: float = offset.length()
	var half_height: float = tan(deg_to_rad(camera.fov * 0.5))
	var half_width: float = half_height * view_size.x / view_size.y
	var center: Vector3 = Vector3.UP * 0.8
	var sample: Vector3 = center + Basis.looking_at(-offset) * Vector3(
		-0.76 * base_distance * half_width, -0.70 * base_distance * half_height, 0.0)
	var corner_subjects: Array[AABB] = [AABB(sample, Vector3.ZERO)]
	rig._frame_live(center, corner_subjects)
	var screen: Vector2 = camera.unproject_position(sample)
	var ndc: Vector2 = Vector2(2.0 * screen.x / view_size.x - 1.0, 1.0 - 2.0 * screen.y / view_size.y)
	_check(camera.global_position.distance_to(center) > base_distance
		and (ndc.x >= -0.5801 or ndc.y >= -0.5201), "camera backs out when a point enters dock corner")


func _duel_timeout() -> void:
	_check(false, "headless duel integration timed out")
	_finish()


func _key_matches(action: StringName, key: Key) -> bool:
	var event: InputEventKey = InputEventKey.new()
	event.physical_keycode = key
	event.pressed = true
	return event.is_action_pressed(action)


func _send_key(key: Key, alt: bool = false) -> void:
	_set_key(key, true, alt)
	_set_key(key, false, alt)


func _set_key(key: Key, pressed: bool, alt: bool = false) -> void:
	var event: InputEventKey = InputEventKey.new()
	event.physical_keycode = key
	event.alt_pressed = alt
	event.pressed = pressed
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func _check(condition: bool, description: String) -> void:
	if condition:
		_passed += 1
	else:
		_failed += 1
		printerr("FAIL: %s" % description)
