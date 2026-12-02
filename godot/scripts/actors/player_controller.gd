class_name PlayerController
extends CharacterBody3D

signal stats_changed(hp: float, max_hp: float, stamina: float, max_stamina: float, streak: int)
signal parry_succeeded
signal noise_changed(noise: float, silent: bool, crouching: bool)
signal impact_frame_requested
signal died

enum State { MOVE, ATTACK, DODGE, PARRY, SEAL_CAST, HURT, DEAD }

const CATALOG: GDScript = preload("res://scripts/combat/loadout_catalog.gd")
const FIELD: GDScript = preload("res://scripts/vfx/tactical_field_vfx.gd")
const ULT: GDScript = preload("res://scripts/vfx/nine_swords_ult_vfx.gd")
const WATER_WAVE: GDScript = preload("res://scripts/vfx/water_wave_combo_vfx.gd")
const PRESENTATION: GDScript = preload("res://scripts/actors/actor_presentation.gd")
const PLAYER_MODEL: PackedScene = preload("res://assets/models/player_male_48h.glb")
const WEAPONS_MODEL: PackedScene = preload("res://assets/models/weapons_pack.glb")
const CYAN: Color = Color(0.35, 0.89, 1.0)
const GOLD: Color = Color(1.0, 0.82, 0.40)
const MAX_HP: float = 120.0
const MAX_STAMINA: float = 100.0
const BODY_RADIUS: float = 0.43
const SPEED: float = 6.8
const INPUT_WINDOW: float = 0.16
const DODGE_DURATION: float = 0.26
const DODGE_IFRAMES: float = 0.22
const PARRY_PERFECT: float = 0.24
const PARRY_GUARD: float = 0.42
const SEAL_IFRAMES: float = 0.18
const SEAL_RADIUS: float = 4.60
const WATER_WAVE_COOLDOWN: float = 30.0
const WATER_WAVE_COST: float = 20.0
# Base HP and posture damage for each contact, before the boss's existing defenses.
const WATER_WAVE_HITS: Dictionary[StringName, Vector2] = {
	&"crescent_wave": Vector2(18.0, 10.0), &"body_surge": Vector2(22.0, 14.0),
	&"twin_pierce": Vector2(24.0, 16.0), &"crimson_pillars": Vector2(34.0, 24.0),
	&"hydro_blade": Vector2(46.0, 36.0),
}

var camera_rig: TacticalCamera
var effects: Node3D
var ally: AllyLuJinAI
var resolve_strike: Callable
var loadout: CATALOG.LoadoutState = CATALOG.LoadoutState.new()
var boss: BossInspectorAI
var deck_open: bool = false
var hp: float = MAX_HP
var stamina: float = MAX_STAMINA
var parry_streak: int = 0
var water_wave_cooldown: float = 0.0

var _state: State = State.MOVE
var _elapsed: float = 0.0
var _clock: float = 0.0
var _combo_index: int = 0
var _swing_started: bool = false
var _swing_connected: bool = false
var _dodge_rewarded: bool = false
var _next_afterimage: float = 0.0
var _parry_resolved: bool = false
var _stamina_delay: float = 0.0
var _attack_until: float = -1.0
var _dodge_until: float = -1.0
var _parry_until: float = -1.0
var _module_until: float = -1.0
var _queued_slot: int = -1
var _cast_duration: float = 0.0
var _cast_iframes: float = 0.0
var _action_token: int = 0
var _noise: float = 0.0
var _crouching: bool = false
var _horizontal_speed: float = 0.0
var _aegis_until: float = 0.0
var _shield: float = 0.0
var _silence_until: float = 0.0
var _anchor_until: float = 0.0
var _mist_until: float = 0.0
var _ward_until: float = 0.0
var _ward_center: Vector3
var _ward_radius: float = 0.0
var _dome_until: float = 0.0
var _dome_center: Vector3
var _pending_sanctuary: Node3D
var _candle_until: float = 0.0
var _candle_center: Vector3
var _recall_until: float = 0.0
var _recall_point: Vector3
var _veil: Node3D
var _beacon: Node3D
var _draw_until: float = 0.0
var _right_weapons: Dictionary[String, MeshInstance3D] = {}
var _left_weapons: Dictionary[String, MeshInstance3D] = {}
# Absolute cooldown and seal expirations for skills removed during this duel.
var _benched_skill_timers: Dictionary[StringName, Vector2] = {}
var _move_velocity: Vector3 = Vector3.ZERO
var _knockback: Vector3 = Vector3.ZERO
var _action_dir: Vector3 = Vector3.BACK
var _vertical_velocity: float = 0.0
var _hit_flash: float = 0.0
var _animation: AnimationPlayer
var _water_wave_vfx: WATER_WAVE
var _water_wave_standby: WATER_WAVE
var _water_wave_voice: AudioStreamPlayer
var _water_wave_origin: Vector3
var _water_wave_target: Vector3
var _water_wave_previous_feet: Vector3
var _water_wave_model_rest: Vector3
var _water_wave_blade_slash_played: bool = false
var _water_wave_blade_connected: bool = false
var _rim: ShaderMaterial
var _reticle: MeshInstance3D


func _ready() -> void:
	collision_layer = 2
	collision_mask = 1 | 4
	PRESENTATION.add_capsule(self, BODY_RADIUS, 1.72)

	var model: Node3D = PLAYER_MODEL.instantiate() as Node3D
	add_child(model)
	_animation = model.get_node("AnimationPlayer") as AnimationPlayer
	PRESENTATION.prepare_animation(_animation)
	_rim = PRESENTATION.apply_rim(model, CYAN, 0.11)

	var skeleton: Skeleton3D = model.get_node("Player/Skeleton3D") as Skeleton3D
	var right: BoneAttachment3D = PRESENTATION.attach_socket(skeleton, "RightHandSocket")
	var left: BoneAttachment3D = PRESENTATION.attach_socket(skeleton, "LeftHandSocket")
	var pack: Node3D = WEAPONS_MODEL.instantiate() as Node3D
	for mesh_name: String in ["weapon_sword", "weapon_tactical", "weapon_cyber"]:
		_right_weapons[mesh_name] = _attach_weapon(pack, right, mesh_name)
	for mesh_name: String in ["weapon_occult", "weapon_tactical"]:
		_left_weapons[mesh_name] = _attach_weapon(pack, left, mesh_name)
	pack.free()
	refresh_equipment_visuals()
	var blade_light: OmniLight3D = OmniLight3D.new()
	blade_light.position.z = 0.64
	blade_light.light_color = CYAN
	blade_light.light_energy = 0.70
	blade_light.omni_range = 2.05
	right.add_child(blade_light)

	_build_reticle()
	_animation.play(&"idle")
	_water_wave_voice = WaterComboSfx.prepare_voice(self)


func reset_actor(spawn_pos: Vector3) -> void:
	invalidate_actions()
	water_wave_cooldown = 0.0
	_benched_skill_timers.clear()
	global_position = spawn_pos
	rotation.y = PI
	reset_physics_interpolation()
	hp = MAX_HP
	stamina = MAX_STAMINA
	parry_streak = 0
	_clock = 0.0
	_noise = 0.0
	_crouching = false
	_horizontal_speed = 0.0
	_shield = 0.0
	_aegis_until = 0.0
	_silence_until = 0.0
	_anchor_until = 0.0
	_mist_until = 0.0
	if is_instance_valid(_veil):
		_veil.queue_free()
	_veil = null
	_ward_until = 0.0
	_dome_until = 0.0
	_candle_until = 0.0
	_recall_until = 0.0
	_draw_until = 0.0
	_beacon = null
	refresh_equipment_visuals()
	_emit_noise()
	_combo_index = 0
	_stamina_delay = 0.0
	_hit_flash = 0.0
	_move_velocity = Vector3.ZERO
	_knockback = Vector3.ZERO
	_action_dir = Vector3.FORWARD
	_vertical_velocity = 0.0
	velocity = Vector3.ZERO
	_set_state(State.MOVE)
	_animation.stop(true)
	_animation.play(&"idle", 0.0)
	_animation.advance(0.0)
	set_physics_process(true)
	_emit_stats()


func _unhandled_input(event: InputEvent) -> void:
	if _state == State.DEAD or deck_open or not is_physics_processing():
		return
	if event.is_action_pressed(&"attack"):
		_attack_until = _clock + INPUT_WINDOW
	if event.is_action_pressed(&"dodge"):
		_dodge_until = _clock + INPUT_WINDOW
	if event.is_action_pressed(&"parry"):
		_parry_until = _clock + INPUT_WINDOW


func _process(delta: float) -> void:
	_hit_flash = move_toward(_hit_flash, 0.0, delta * 5.1)
	_rim.set_shader_parameter(&"u_hit_flash", _hit_flash)
	if is_instance_valid(_water_wave_vfx):
		# Interpolate the capsule's two collision-resolved positions for this render.
		var fraction: float = Engine.get_physics_interpolation_fraction()
		var feet: Vector3 = _water_wave_previous_feet.lerp(global_position, fraction)
		_face(_water_wave_target - feet, 1.0 - exp(-24.0 * delta))
		get_water_wave_model().position = _water_wave_model_rest + to_local(feet)
		_sample_water_wave_pose(_water_wave_vfx.elapsed)


func _physics_process(delta: float) -> void:
	_clock += delta
	water_wave_cooldown = maxf(0.0, water_wave_cooldown - delta)
	loadout.step_timers(delta)
	if _draw_until > 0.0 and _clock >= _draw_until:
		_draw_until = 0.0
		refresh_equipment_visuals()
	if _clock < _ward_until:
		_shatter_husks_in_radius(_ward_center, _ward_radius)
	var movement: Vector3 = _movement_input()
	var aim: Vector3 = _update_aim()
	_finish_elapsed_action()
	if not deck_open:
		_consume_buffer(movement, aim)
	_crouching = _state == State.MOVE and not deck_open and Input.is_action_pressed(&"stealth_step")
	var previous_elapsed: float = _elapsed
	_elapsed += delta
	_regen_stamina(delta)

	match _state:
		State.MOVE:
			var accel: float = 42.0 if not movement.is_zero_approx() else 36.0
			_move_velocity = _move_velocity.move_toward(movement * SPEED * (0.54 if _crouching else 1.0), accel * delta)
			if not movement.is_zero_approx():
				_face(movement, 1.0 - exp(-delta * 22.0))
			if _move_velocity.length_squared() > 0.48:
				_locomotion(&"sneak_torch" if _crouching else &"run")
				if not _crouching:
					_add_noise(48.0 * delta)
			else:
				_locomotion(&"idle")
		State.ATTACK:
			var step: Dictionary = CombatMath.COMBO_STEPS[_combo_index]
			var windup: float = float(step["windup"])
			var active_end: float = windup + float(step["active"])
			var lunge: float = float(step["lunge"])
			var swing_speed: float = lunge if _elapsed >= windup and previous_elapsed < active_end else 0.0
			_move_velocity = _move_velocity.move_toward(_action_dir * swing_speed, 65.0 * delta)
		State.DODGE:
			_move_velocity = _action_dir * 13.8
			if _elapsed >= _next_afterimage:
				ImpactVfx.spawn_dash_afterimage(effects, global_position, rotation.y, CYAN)
				_next_afterimage += 0.047
		_:
			_move_velocity = _move_velocity.move_toward(Vector3.ZERO, 44.0 * delta)

	_knockback = CombatMath.step_knockback(_knockback, 23.0, delta)
	_vertical_velocity = -0.25 if is_on_floor() else _vertical_velocity - 24.0 * delta
	var separation: Vector3 = Vector3.ZERO
	if is_instance_valid(ally) and ally.collision_layer != 0:
		separation = PRESENTATION.teammate_separation(global_position, ally.global_position, Vector3.RIGHT)
	var pull: Vector3 = boss.get_suction_pull_for(global_position, get_suction_resistance()) if is_instance_valid(boss) else Vector3.ZERO
	velocity = _move_velocity + _knockback + separation + pull + Vector3.UP * _vertical_velocity
	if is_instance_valid(_water_wave_vfx):
		_water_wave_previous_feet = global_position
		var feet: Vector3 = _water_wave_footwork(
			_water_wave_vfx.elapsed, _water_wave_origin, _water_wave_target, _action_dir)
		var distance: Vector3 = (feet - global_position).slide(Vector3.UP)
		# Follow the sampled path without catching up an entire missed render in one physics tick.
		var speed_limit: float = maxf(SPEED, 1.5 * _water_wave_origin.distance_to(_water_wave_target))
		var step: Vector3 = distance * (1.0 - exp(-30.0 * delta))
		var travel: Vector3 = (step / maxf(delta, 0.000001)).limit_length(speed_limit)
		velocity = Vector3(travel.x, _vertical_velocity, travel.z)
		_reticle.hide()
	move_and_slide()
	var actual: Vector3 = get_real_velocity()
	_horizontal_speed = Vector2(actual.x, actual.z).length()
	if _is_silenced():
		_noise = 0.0
	else:
		var decay: float = 68.0 if _crouching else (20.0 if movement.is_zero_approx() else 12.0)
		_noise = maxf(0.0, _noise - decay * delta)
	_emit_noise()

	if _state == State.ATTACK:
		_update_swing(previous_elapsed)


func receive_boss_attack(damage: float, attacker_pos: Vector3, heavy: bool) -> String:
	if _state == State.DEAD or not is_physics_processing():
		return "ignored"
	if is_instance_valid(_water_wave_vfx):
		return "ignored"
	if _state == State.SEAL_CAST and _cast_iframes > 0.0 and _elapsed <= _cast_iframes:
		return "ignored"
	var recoil: Vector3 = global_position - attacker_pos
	recoil.y = 0.0
	recoil = recoil.normalized()
	if _state == State.DODGE and _elapsed <= DODGE_IFRAMES:
		if _dodge_rewarded:
			return "ignored"
		_dodge_rewarded = true
		stamina = minf(MAX_STAMINA, stamina + 25.0)
		_emit_stats()
		ImpactVfx.spawn_floating_text(effects, global_position + Vector3.UP * 1.95, "极限闪避!", CYAN)
		HitstopManager.screen_flash_requested.emit(CYAN, 0.22, 0.21)
		camera_rig.pulse_fov(-1.8, 0.21)
		return "perfect_dodge"
	if _state == State.PARRY:
		var window: String = CombatMath.classify_parry(_elapsed, PARRY_PERFECT, PARRY_GUARD)
		if window == "perfect" and not _parry_resolved:
			_parry_resolved = true
			stamina = minf(MAX_STAMINA, stamina + 35.0)
			parry_streak += 1
			_emit_stats()
			_clear_ticket_punches(2.5, 1.5)
			parry_succeeded.emit()
			HitstopManager.trigger_parry_slowmo()
			ImpactVfx.spawn_parry_burst(effects, global_position + Vector3.UP * 1.12 - recoil * 0.70)
			ImpactVfx.spawn_floating_text(effects, global_position + Vector3.UP * 2.10, "精准弹反", GOLD)
			SfxSynth.play_parry_perfect()
			camera_rig.add_shake(0.30, 0.36, recoil)
			camera_rig.pulse_fov(-3.5, 0.39)
			return "perfect_parry"
		if _try_mist_evade():
			return "perfect_dodge"
		var gear: Dictionary = CATALOG.OFFHAND_GEARS[loadout.offhand_gear_id]
		var guard_cost: float = (23.0 if heavy else 16.0) * float(gear["guard_cost_mult"])
		if window != "miss" and stamina >= guard_cost:
			_spend_stamina(guard_cost)
			_knockback = Vector3.ZERO if _clock < _anchor_until else recoil * 2.1
			_apply_damage(damage * 0.25)
			SfxSynth.play_guard_block()
			HitstopManager.trigger_hitstop(0.026)
			ImpactVfx.spawn_hit_sparks(effects, global_position + Vector3.UP * 1.05, -recoil, GOLD, false)
			camera_rig.add_shake(0.12, 0.20, recoil)
			return "guarded"

	if _try_mist_evade():
		return "perfect_dodge"
	invalidate_actions()
	parry_streak = 0
	_hit_flash = 1.0
	_knockback = Vector3.ZERO if _clock < _anchor_until else recoil * (7.8 if heavy else 5.0)
	_set_state(State.HURT)
	_animation.stop(true)
	_animation.play(&"hurt_down", 0.035, 2.4)
	_apply_damage(damage)
	SfxSynth.play_player_hurt()
	HitstopManager.trigger_hitstop(0.056 if heavy else 0.036)
	HitstopManager.screen_flash_requested.emit(Color(1.0, 0.13, 0.10), 0.62, 0.29)
	ImpactVfx.spawn_hit_sparks(effects, global_position + Vector3.UP * 1.0, recoil, Color(1.0, 0.33, 0.18), heavy)
	camera_rig.add_shake(0.23 if heavy else 0.15, 0.25, recoil)
	return "hit"


func force_visual_state_for_capture(mode: String) -> void:
	set_physics_process(false)
	_reticle.hide()
	if mode == "slash":
		rotation.y = PI * 0.69
		PRESENTATION.hold_pose(_animation, &"slash_combo", 2.10)
		var step: Dictionary = CombatMath.COMBO_STEPS[2].duplicate()
		step["color"] = CYAN
		var arc: SlashArcVfx = _spawn_slash(step, global_basis.z)
		arc.hold_for_capture(0.49)
	elif mode == "parry":
		rotation.y = PI * 0.69
		PRESENTATION.hold_pose(_animation, &"parry", 0.31)
	elif mode == "gear":
		_draw_until = _clock + 0.32
		refresh_equipment_visuals()
		PRESENTATION.hold_pose(_animation, &"ranged_fire", 0.16)
	elif mode == "seal":
		_face(Vector3.FORWARD, 1.0)
		PRESENTATION.hold_pose(_animation, &"occult_cast", 0.24)
	else:
		PRESENTATION.hold_pose(_animation, &"idle", 0.22)


func _finish_elapsed_action() -> void:
	match _state:
		State.ATTACK:
			var step: Dictionary = CombatMath.COMBO_STEPS[_combo_index]
			if _elapsed >= float(step["windup"]) + float(step["active"]) + float(step["recovery"]):
				# Preserve a press on the last frame of recovery as the next combo step.
				if _attack_until >= _clock and _combo_index < CombatMath.COMBO_STEPS.size() - 1:
					return
				_set_state(State.MOVE)
		State.DODGE:
			if _elapsed >= DODGE_DURATION:
				_move_velocity = _move_velocity.limit_length(SPEED)
				_set_state(State.MOVE)
		State.PARRY:
			if _elapsed >= PARRY_GUARD:
				_set_state(State.MOVE)
		State.SEAL_CAST:
			if not is_instance_valid(_water_wave_vfx) and _elapsed >= _cast_duration:
				_set_state(State.MOVE)
		State.HURT:
			if _elapsed >= 0.30:
				_set_state(State.MOVE)


func _consume_buffer(movement: Vector3, aim: Vector3) -> void:
	var attack_cancel: bool = false
	if _state == State.ATTACK:
		var step: Dictionary = CombatMath.COMBO_STEPS[_combo_index]
		attack_cancel = _elapsed >= float(step["cancel_at"])
	if _has_action_window():
		if _parry_until >= _clock:
			_parry_until = -1.0
			_start_parry(aim)
			return
		if _dodge_until >= _clock and stamina >= 25.0:
			_dodge_until = -1.0
			_start_dodge(movement if not movement.is_zero_approx() else aim)
			return
		if _module_until >= _clock:
			var slot: int = _queued_slot
			_module_until = -1.0
			if _cast_module_slot(slot, aim):
				return
	if _attack_until < _clock:
		return
	if _state == State.MOVE:
		_attack_until = -1.0
		_start_attack(0, aim)
	elif attack_cancel and _combo_index < CombatMath.COMBO_STEPS.size() - 1:
		_attack_until = -1.0
		_start_attack(_combo_index + 1, aim)


func _start_attack(index: int, aim: Vector3) -> void:
	_set_state(State.ATTACK)
	_add_noise(20.0 + float(index) * 5.0)
	_combo_index = index
	_swing_started = false
	_swing_connected = false
	_action_dir = aim
	_face(aim, 1.0)
	var step: Dictionary = CombatMath.COMBO_STEPS[index]
	var start: float = float(step["anim_start"])
	var speed: float = float(step["anim_speed"])
	var duration: float = float(step["windup"]) + float(step["active"]) + float(step["recovery"])
	var end: float = minf(start + duration * speed, _animation.get_animation(&"slash_combo").length)
	if index < CombatMath.COMBO_STEPS.size() - 1:
		end = minf(end, float(CombatMath.COMBO_STEPS[index + 1]["anim_start"]))
	_animation.stop(true)
	_animation.play_section(&"slash_combo", start, end, 0.035, speed)


func _start_dodge(direction: Vector3) -> void:
	_set_state(State.DODGE)
	_add_noise(26.0)
	_dodge_rewarded = false
	_next_afterimage = 0.0
	_action_dir = direction
	_face(direction, 1.0)
	_spend_stamina(25.0)
	_animation.stop(true)
	_animation.play_section(&"dash", 0.03, 0.82, 0.035, 3.0)
	SfxSynth.play_dodge()


func _start_parry(aim: Vector3) -> void:
	_set_state(State.PARRY)
	_parry_resolved = false
	_face(aim, 1.0)
	_move_velocity *= 0.25
	_animation.stop(true)
	_animation.play_section(&"parry", 0.04, 0.80, 0.03, 1.8)


func restore_stamina(amount: float) -> void:
	stamina = minf(MAX_STAMINA, stamina + amount)
	_emit_stats()


func _update_swing(previous_elapsed: float) -> void:
	var step: Dictionary = CombatMath.COMBO_STEPS[_combo_index]
	var windup: float = float(step["windup"])
	var active_end: float = windup + float(step["active"])
	if _elapsed < windup or previous_elapsed >= active_end:
		return
	if not _swing_started:
		_swing_started = true
		_spawn_slash(step, _action_dir)
		SfxSynth.play_slash(_combo_index)
	if _swing_connected or not resolve_strike.is_valid():
		return
	var weapon: Dictionary = CATALOG.PRIMARY_WEAPONS[loadout.primary_weapon_id]
	var strike: Dictionary = step.duplicate()
	strike["damage"] = float(step["damage"]) * float(weapon["attack_mult"])
	var hit: Dictionary = resolve_strike.call(strike, global_position, _action_dir)
	if hit.is_empty():
		return
	_swing_connected = true
	var heavy: bool = _combo_index == 2
	var critical: bool = bool(hit["critical"])
	var hit_pos: Vector3 = hit["position"]
	var tint: Color = GOLD if critical else step["color"]
	ImpactVfx.spawn_hit_sparks(effects, hit_pos, _action_dir, tint, heavy)
	ImpactVfx.spawn_floating_text(effects, hit_pos + Vector3.UP * 0.94, str(hit["damage"]), tint, 1.22 if heavy else 1.0)
	SfxSynth.play_hit(heavy, critical)
	HitstopManager.trigger_hitstop(float(step["hitstop"]))
	camera_rig.add_shake(0.27 if heavy else 0.12, 0.26, _action_dir)
	if heavy:
		camera_rig.pulse_fov(-2.8, 0.28)


func _spawn_slash(step: Dictionary, direction: Vector3) -> SlashArcVfx:
	var arc: SlashArcVfx = SlashArcVfx.new()
	arc.build(step)
	effects.add_child(arc)
	arc.global_position = global_position + Vector3.UP * 1.03
	arc.rotation.y = atan2(direction.x, direction.z)
	return arc


func _apply_damage(amount: float) -> void:
	var damage: float = amount * (0.65 if _clock < _anchor_until else 1.0)
	if in_sanctuary_dome():
		damage *= 0.35
	if _clock < _aegis_until:
		var absorbed: float = minf(_shield, damage)
		_shield -= absorbed
		damage -= absorbed
	hp = maxf(0.0, hp - damage)
	_emit_stats()
	if hp <= 0.0:
		_set_state(State.DEAD)
		velocity = Vector3.ZERO
		_reticle.hide()
		_animation.stop(true)
		_animation.play(&"hurt_down", 0.0)
		died.emit()


func _movement_input() -> Vector3:
	if deck_open:
		return Vector3.ZERO
	var input: Vector2 = Input.get_vector(&"move_left", &"move_right", &"move_up", &"move_down")
	var axes: Dictionary = camera_rig.get_camera_basis_xz()
	var right: Vector3 = axes["right"]
	var forward: Vector3 = axes["forward"]
	return right * input.x - forward * input.y


func _update_aim() -> Vector3:
	var aim: Dictionary = camera_rig.screen_to_ground(get_viewport().get_mouse_position())
	var fallback: Vector3 = global_basis.z
	if not bool(aim["valid"]):
		_reticle.hide()
		return fallback
	var point: Vector3 = aim["point"]
	_reticle.visible = absf(point.x) < 12.5 and absf(point.z) < 9.5
	_reticle.global_position = point + Vector3.UP * 0.035
	var direction: Vector3 = point - global_position
	direction.y = 0.0
	return direction.normalized() if direction.length_squared() > 0.045 else fallback


func _build_reticle() -> void:
	var ring: TorusMesh = TorusMesh.new()
	ring.inner_radius = 0.25
	ring.outer_radius = 0.273
	ring.rings = 40
	ring.ring_segments = 5
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_color = Color(0.54, 0.91, 0.98, 0.48)
	_reticle = MeshInstance3D.new()
	_reticle.top_level = true
	_reticle.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_reticle.mesh = ring
	_reticle.material_override = material
	add_child(_reticle)


func _face(direction: Vector3, blend: float) -> void:
	rotation.y = CombatMath.angle_lerp_rad(rotation.y, atan2(direction.x, direction.z), blend)


func _locomotion(clip: StringName) -> void:
	if _animation.current_animation != clip:
		_animation.play(clip, 0.10)


func _set_state(next: State) -> void:
	_state = next
	_elapsed = 0.0


func _regen_stamina(delta: float) -> void:
	_stamina_delay = maxf(0.0, _stamina_delay - delta)
	if _stamina_delay <= 0.0 and stamina < MAX_STAMINA and _state == State.MOVE:
		stamina = minf(MAX_STAMINA, stamina + 29.0 * delta)
		_emit_stats()


func _spend_stamina(amount: float) -> void:
	stamina = maxf(0.0, stamina - amount)
	_stamina_delay = 0.37
	_emit_stats()


func _emit_stats() -> void:
	stats_changed.emit(hp, MAX_HP, stamina, MAX_STAMINA, parry_streak)


func invalidate_actions() -> void:
	_action_token += 1
	clear_input_buffer()
	_stop_water_wave_voice()
	if is_instance_valid(_water_wave_vfx):
		_water_wave_vfx.set_process(false)
		_water_wave_vfx.restore_actor()
		_water_wave_vfx.hide()
		_water_wave_vfx.queue_free()
		_end_water_wave(_water_wave_vfx)
	if is_instance_valid(_pending_sanctuary):
		_pending_sanctuary.queue_free()
	_pending_sanctuary = null


func clear_input_buffer() -> void:
	_attack_until = -1.0
	_dodge_until = -1.0
	_parry_until = -1.0
	_module_until = -1.0


func request_module_slot(slot: int) -> void:
	if _state != State.DEAD and not deck_open and is_physics_processing():
		_queued_slot = slot
		_module_until = _clock + INPUT_WINDOW


func edit_module_slot(slot: int, skill_id: StringName) -> bool:
	var previous: Dictionary[StringName, Vector2] = _equipped_skill_timers()
	if not loadout.set_module_slot(slot, skill_id):
		return false
	_reconcile_module_timers(previous)
	return true


func edit_module_preset(count: int) -> void:
	var previous: Dictionary[StringName, Vector2] = _equipped_skill_timers()
	loadout.apply_skill_count_preset(count)
	_reconcile_module_timers(previous)


func _equipped_skill_timers() -> Dictionary[StringName, Vector2]:
	var timers: Dictionary[StringName, Vector2] = {}
	for slot: int in range(loadout.module_slots.size()):
		var id: StringName = loadout.module_slots[slot]
		if id != &"":
			timers[id] = Vector2(_clock + loadout.slot_cooldowns[slot], _clock + loadout.slot_sealed_timers[slot])
	return timers


func _reconcile_module_timers(previous: Dictionary[StringName, Vector2]) -> void:
	for id: StringName in previous:
		if loadout.find_skill_slot(id) < 0 and (previous[id].x > _clock or previous[id].y > _clock):
			_benched_skill_timers[id] = previous[id]
	for slot: int in range(loadout.module_slots.size()):
		var id: StringName = loadout.module_slots[slot]
		if _benched_skill_timers.has(id):
			var expiry: Vector2 = _benched_skill_timers[id]
			loadout.slot_cooldowns[slot] = maxf(0.0, expiry.x - _clock)
			loadout.slot_sealed_timers[slot] = maxf(0.0, expiry.y - _clock)
			_benched_skill_timers.erase(id)


func _clear_ticket_punches(immunity: float, cooldown_refund: float = 0.0) -> void:
	for slot: int in range(loadout.slot_cooldowns.size()):
		loadout.slot_cooldowns[slot] = maxf(0.0, loadout.slot_cooldowns[slot] - cooldown_refund)
	for id: StringName in _benched_skill_timers:
		_benched_skill_timers[id] = Vector2(_benched_skill_timers[id].x - cooldown_refund, _clock)
	loadout.clear_ticket_punches(immunity)


func _attach_weapon(pack: Node3D, socket: BoneAttachment3D, mesh_name: String) -> MeshInstance3D:
	var source: MeshInstance3D = pack.get_node(NodePath(mesh_name)) as MeshInstance3D
	var mesh: MeshInstance3D = source.duplicate() as MeshInstance3D
	socket.add_child(mesh)
	mesh.transform = Transform3D.IDENTITY
	return mesh


func refresh_equipment_visuals() -> void:
	var weapon: Dictionary = CATALOG.PRIMARY_WEAPONS[loadout.primary_weapon_id]
	var gear: Dictionary = CATALOG.OFFHAND_GEARS[loadout.offhand_gear_id]
	var right_mesh: String = "weapon_cyber" if _clock < _draw_until else String(weapon["mesh_node"])
	for mesh_name: String in _right_weapons:
		_right_weapons[mesh_name].visible = mesh_name == right_mesh
	for mesh_name: String in _left_weapons:
		_left_weapons[mesh_name].visible = mesh_name == String(gear["mesh_node"])


func get_noise_snapshot() -> Dictionary:
	return {"noise": _noise, "speed": _horizontal_speed, "crouching": _crouching}


func _is_silenced() -> bool:
	return _clock < _aegis_until or _clock < _silence_until


func _add_noise(base_noise: float) -> void:
	var gear: Dictionary = CATALOG.OFFHAND_GEARS[loadout.offhand_gear_id]
	_noise = minf(100.0, _noise + CombatMath.compute_action_noise(
		base_noise, float(gear["noise_mult"]), _is_silenced()))


func _emit_noise() -> void:
	var violation: bool = CombatMath.is_yellow_line_violation(global_position, 6.05, BODY_RADIUS)
	var exposed: bool = CombatMath.is_exposed_by_noise(
		_noise, _horizontal_speed, _crouching, violation)
	noise_changed.emit(_noise, not exposed, _crouching)


func in_bagua_ward() -> bool:
	return _clock < _ward_until and CombatMath.is_in_radius(global_position, _ward_center, _ward_radius)


func in_sanctuary_dome() -> bool:
	return _clock < _dome_until and CombatMath.is_in_radius(global_position, _dome_center, ULT.SANCTUARY_RADIUS)


func _in_paradox_candle_field() -> bool:
	return _clock < _candle_until and CombatMath.is_in_radius(global_position, _candle_center, 3.8)


func has_field_punch_immunity() -> bool:
	return in_bagua_ward() or in_sanctuary_dome() or _in_paradox_candle_field()


func get_suction_resistance() -> float:
	var weapon: Dictionary = CATALOG.PRIMARY_WEAPONS[loadout.primary_weapon_id]
	if _clock < _anchor_until:
		return 1.0
	var remaining: float = 1.0 - float(weapon["suction_resist"])
	if loadout.offhand_gear_id == &"eq_aegis_gauntlet":
		remaining *= 0.8
	if in_bagua_ward():
		remaining *= 0.15
	if in_sanctuary_dome():
		return 1.0
	if _in_paradox_candle_field():
		remaining *= 0.35
	return 1.0 - remaining


func get_parry_posture_multiplier() -> float:
	return float(CATALOG.PRIMARY_WEAPONS[loadout.primary_weapon_id]["parry_posture_mult"])


func _begin_cast(aim: Vector3, duration: float, clip_name: StringName = &"occult_cast") -> void:
	_action_token += 1
	_set_state(State.SEAL_CAST)
	_cast_duration = duration
	_cast_iframes = 0.0
	_face(aim, 1.0)
	_move_velocity *= 0.2
	if clip_name == &"":
		return
	var clip: Animation = _animation.get_animation(clip_name)
	_animation.stop(true)
	_animation.play(clip_name, 0.035, clip.length / duration)


func get_water_wave_model() -> Node3D:
	return _animation.get_parent() as Node3D


func prepare_water_wave_standby() -> void:
	if not is_instance_valid(effects) or _has_water_wave_standby():
		return
	_water_wave_standby = WATER_WAVE.create_standby(effects, get_water_wave_model())
	var end_cast: Callable = _end_water_wave.bind(_water_wave_standby)
	_water_wave_standby.finished.connect(end_cast)
	_water_wave_standby.tree_exiting.connect(end_cast, CONNECT_ONE_SHOT)


func _has_water_wave_standby() -> bool:
	return is_instance_valid(_water_wave_standby) and not _water_wave_standby.is_queued_for_deletion() \
		and _water_wave_standby.get_parent() == effects


func _has_action_window() -> bool:
	if _state != State.ATTACK:
		return _state == State.MOVE
	var step: Dictionary = CombatMath.COMBO_STEPS[_combo_index]
	return _elapsed >= float(step["windup"]) + float(step["active"])


func cast_water_wave_combo(aim: Vector3) -> bool:
	if deck_open or not is_physics_processing() or not _has_action_window() or is_instance_valid(_water_wave_vfx):
		return false
	if water_wave_cooldown > 0.0 or stamina < WATER_WAVE_COST or not is_instance_valid(effects):
		return false
	_water_wave_origin = global_position
	_water_wave_previous_feet = global_position
	_water_wave_model_rest = get_water_wave_model().position
	var offset: Vector3 = boss.global_position - _water_wave_origin if is_instance_valid(boss) else Vector3.ZERO
	offset.y = 0.0
	if offset.is_zero_approx():
		var flat_aim: Vector3 = Vector3(aim.x, 0.0, aim.z).normalized()
		offset = (global_basis.z if flat_aim.is_zero_approx() else flat_aim) * 3.6
	_water_wave_target = _water_wave_origin + offset
	_action_dir = offset.normalized()
	invalidate_actions()
	_begin_cast(_action_dir, WATER_WAVE.TOTAL_DURATION, &"")
	_cast_iframes = WATER_WAVE.TOTAL_DURATION
	_move_velocity = Vector3.ZERO
	_knockback = Vector3.ZERO
	_draw_until = 0.0
	refresh_equipment_visuals()
	water_wave_cooldown = WATER_WAVE_COOLDOWN
	_spend_stamina(WATER_WAVE_COST)
	_add_noise(35.0)
	_water_wave_blade_slash_played = false
	_water_wave_blade_connected = false
	var on_hit: Callable = _on_water_wave_impact.bind(_action_token)
	if _has_water_wave_standby():
		_water_wave_vfx = _water_wave_standby
		_water_wave_vfx.activate(_water_wave_origin, _water_wave_target, _action_dir, on_hit, _on_water_wave_stage_enter)
	else:
		_water_wave_vfx = WATER_WAVE.spawn(effects, _water_wave_origin, _water_wave_target,
			_action_dir, get_water_wave_model(), on_hit, _on_water_wave_stage_enter)
		var end_cast: Callable = _end_water_wave.bind(_water_wave_vfx)
		_water_wave_vfx.finished.connect(end_cast, CONNECT_ONE_SHOT)
		_water_wave_vfx.tree_exiting.connect(end_cast, CONNECT_ONE_SHOT)
	return true


func _end_water_wave(effect: WATER_WAVE) -> void:
	if effect != _water_wave_vfx:
		return
	_water_wave_vfx = null
	_water_wave_blade_slash_played = false
	_water_wave_blade_connected = false
	_cast_iframes = 0.0
	if is_inside_tree():
		get_water_wave_model().position = _water_wave_model_rest
	if _state == State.SEAL_CAST:
		_set_state(State.MOVE)
		if is_inside_tree():
			_animation.play(&"idle", 0.10)


func _water_wave_footwork(t: float, origin: Vector3, target: Vector3, heading: Vector3) -> Vector3:
	var flank: Vector3 = target - heading * 2.45 + heading.cross(Vector3.UP) * 0.85
	var draw: Vector3 = target - heading * 2.8
	var surge: Vector3 = origin.lerp(flank, smoothstep(1.25, 2.25, t))
	return surge.lerp(draw, smoothstep(6.95, 7.55, t))


func pose_water_wave_for_capture(t: float, origin: Vector3, target: Vector3) -> void:
	set_physics_process(false)
	_reticle.hide()
	var heading: Vector3 = (target - origin).slide(Vector3.UP).normalized()
	global_position = _water_wave_footwork(t, origin, target, heading)
	_face(target - global_position, 1.0)
	reset_physics_interpolation()
	_sample_water_wave_pose(t)


func _sample_water_wave_pose(t: float) -> void:
	var clip: StringName = &"slash_combo"
	var sample: float
	match WATER_WAVE.classify_stage(t):
		&"crescent_wave":
			# The 0.30 s sword key puts the wrist above the head at the bow-wave crest.
			sample = lerpf(0.12, 0.30, smoothstep(0.0, 0.70, t)) + 0.50 * smoothstep(0.72, 1.18, t)
		&"body_surge":
			clip = &"dash"
			sample = lerpf(0.06, 0.82, smoothstep(1.25, 2.55, t))
		&"twin_pierce":
			sample = lerpf(0.85, 1.62, smoothstep(2.65, 4.35, t))
		&"crimson_pillars":
			clip = &"occult_cast"
			sample = lerpf(0.04, 0.46, smoothstep(4.5, 6.95, t))
		&"frost_gather":
			clip = &"interact_crouch"
			sample = lerpf(0.38, 1.22, smoothstep(7.10, 8.28, t))
		&"hydro_blade":
			sample = lerpf(1.72, 2.71, smoothstep(8.35, 9.16, t))
		_:
			clip = &"idle"
			sample = 0.0
	if _animation.assigned_animation != clip or _animation.is_playing():
		_animation.play(clip, 0.0)
		_animation.pause()
	_animation.seek(sample, true, true)


func _on_water_wave_stage_enter(stage_id: StringName) -> void:
	if is_instance_valid(_water_wave_voice):
		WaterComboSfx.play_cue(self, stage_id, 0.0, _water_wave_voice)


func _stop_water_wave_voice() -> void:
	if is_instance_valid(_water_wave_voice):
		_water_wave_voice.stop()


func _on_water_wave_impact(stage_id: StringName, impact_pos: Vector3, token: int) -> void:
	if token != _action_token or not is_instance_valid(_water_wave_vfx):
		return
	var is_blade: bool = stage_id == &"hydro_blade"
	if is_blade and _water_wave_blade_connected:
		return
	var heavy: bool = stage_id == &"crimson_pillars" or is_blade
	if stage_id == &"crimson_pillars":
		SfxSynth.play_sword_seal()
	elif is_blade:
		if not _water_wave_blade_slash_played:
			_water_wave_blade_slash_played = true
			SfxSynth.play_slash(2)
	else:
		SfxSynth.play_slash(2 if heavy else 1)
	if not is_instance_valid(boss) or not _water_wave_connects(stage_id, impact_pos):
		return
	if is_blade:
		_water_wave_blade_connected = true
		_water_wave_vfx.mark_blade_connected()
	var amounts: Vector2 = WATER_WAVE_HITS[stage_id]
	var hit: Dictionary = boss.take_hit(amounts.x, amounts.y, _action_dir * (8.0 if heavy else 2.0), heavy)
	if hit.is_empty():
		return
	var contact: Vector3 = hit["position"]
	ImpactVfx.spawn_floating_text(effects, contact + Vector3.UP * 0.6, str(hit["damage"]),
		GOLD if stage_id == &"crimson_pillars" else CYAN)
	SfxSynth.play_hit(heavy, bool(hit["critical"]))
	if is_blade:
		HitstopManager.trigger_hitstop(0.042)
	camera_rig.add_shake(0.30 if heavy else 0.13, 0.22, _action_dir)
	if heavy:
		camera_rig.pulse_fov(-3.0, 0.26)


func _water_wave_connects(stage_id: StringName, impact: Vector3) -> bool:
	var point: Vector3 = boss.global_position
	var radius: float = BossInspectorAI.BODY_RADIUS
	match stage_id:
		&"crescent_wave":
			return CombatMath.is_in_arc(_water_wave_origin, _action_dir, point, 3.5, 105.0, radius)
		&"body_surge":
			var reach: float = _water_wave_origin.distance_to(impact) + 0.8
			return CombatMath.is_in_corridor(_water_wave_origin, _action_dir, point, reach, 1.2, radius)
		&"twin_pierce":
			return CombatMath.is_in_corridor(impact - _action_dir * 3.47, _action_dir, point, 6.94, 1.0, radius)
		&"crimson_pillars":
			return CombatMath.is_in_radius(impact, point, 3.5 + radius)
		&"hydro_blade":
			var sweep_start: float = _water_wave_vfx.blade_sweep_start
			var sweep_len: float = _water_wave_vfx.blade_sweep_end - sweep_start
			if sweep_len <= 0.001:
				return false
			var draw: Vector3 = _water_wave_target - _action_dir * 2.8 + _action_dir * sweep_start
			return CombatMath.is_in_corridor(draw, _action_dir, point, sweep_len, 0.9, radius)
	return false


func has_blink_recall() -> bool:
	return _clock < _recall_until and is_instance_valid(_beacon)


func _cast_module_slot(slot: int, aim: Vector3) -> bool:
	var origin: Vector3 = global_position
	var skill_id: StringName = loadout.module_slots[slot] if slot >= 0 and slot < loadout.module_slots.size() else &""
	if skill_id == &"star_blink" and has_blink_recall():
		if loadout.slot_sealed_timers[slot] > 0.0:
			return false
		_recall_blink(aim)
		return true
	var free_cast: bool = skill_id == &"seal_break" and _can_rescue_ally(origin, SEAL_RADIUS)
	var cast: Dictionary = loadout.can_cast_slot(slot, stamina, free_cast)
	if not bool(cast["ok"]):
		return false
	var skill: Dictionary = CATALOG.SKILLS[skill_id]
	var duration: float = minf(float(skill["duration"]), 0.52)
	var radius: float = float(skill["radius"])
	var reach: float = float(skill["range"])
	var tint: Color = skill["color"]
	var damage: float = float(skill["damage"])
	var posture: float = float(skill["posture"])
	loadout.slot_cooldowns[slot] = float(skill["cooldown"])
	_begin_cast(aim, duration)
	if not free_cast:
		_spend_stamina(float(skill["stamina_cost"]))
	_add_noise(float(skill["noise"]))
	match skill_id:
		&"seal_break":
			_cast_iframes = SEAL_IFRAMES
			_cast_sword_seal(origin, aim, free_cast, damage, posture)
		&"sword_arc_wave":
			FIELD.spawn_sword_wave(effects, origin, aim, reach, tint)
			for node: Node in get_tree().get_nodes_in_group(&"inspector_husk"):
				var husk: Node3D = node as Node3D
				if effects.is_ancestor_of(husk) and CombatMath.is_in_corridor(origin, aim, husk.global_position, reach, radius):
					husk.queue_free()
			if CombatMath.is_in_corridor(origin, aim, boss.global_position, reach, radius, BossInspectorAI.BODY_RADIUS):
				boss.interrupt_broadcast_or_bind(origin, damage, posture, 0.0, "")
		&"golden_lock_aegis":
			_aegis_until = _clock + float(skill["duration"])
			_shield = 45.0
			_noise = 0.0
			FIELD.spawn_orbiting_talismans(effects, self, float(skill["duration"]))
		&"bagua_ward":
			_ward_center = origin
			_ward_radius = radius
			_ward_until = _clock + float(skill["duration"])
			FIELD.spawn_bagua_ward(effects, origin, radius, float(skill["duration"]))
			_shatter_husks_in_radius(origin, radius)
			_hit_in_radius(origin, radius, damage, posture)
		&"nine_swords_ult":
			_cast_ultimate(origin, aim, radius, reach, damage, posture)
		&"star_blink":
			_recall_point = origin
			_recall_until = _clock + 5.0
			_beacon = FIELD.spawn_blink_beacon(effects, origin, 5.0)
			_blink_along(aim * reach)
			FIELD.spawn_blink_cut(effects, origin, global_position)
			_hit_in_radius(global_position, radius, damage, posture)
		&"huangzhong_chime":
			FIELD.spawn_huangzhong_chime(effects, origin, radius, tint)
			boss.shatter_husks()
			var boss_in_range: bool = CombatMath.is_in_radius(origin, boss.global_position, radius)
			var broadcasting: bool = boss.is_mimic_broadcasting()
			if boss_in_range or broadcasting:
				boss.interrupt_broadcast_or_bind(origin, damage if boss_in_range else 0.0,
					posture if boss_in_range else 0.0, 0.32 if broadcasting else 0.0, "")
			_heal_ally(origin, radius, 38.0, true)
			_heal(24.0)
		&"dayan_pulse":
			var acquired: bool = CombatMath.is_in_radius(origin, boss.global_position, reach)
			FIELD.spawn_dayan_pulse(effects, origin, aim, boss if acquired else null, float(skill["duration"]))
			if acquired:
				boss.interrupt_broadcast_or_bind(origin, damage, 0.0, 0.2 if boss.is_mimic_broadcasting() else 0.0, "")
				boss.expose_institutional_paradox(float(skill["duration"]), posture, "大衍破妄·制度悖论!")
		&"immortal_silk":
			if CombatMath.is_in_radius(origin, boss.global_position, reach):
				FIELD.spawn_silk_tether(effects, origin, boss)
				boss.interrupt_broadcast_or_bind(origin, damage, posture, 1.35, "捆仙丝·缚影!")
		&"wuyan_veil":
			_mist_until = _clock + float(skill["duration"])
			_veil = FIELD.spawn_wuyan_veil(effects, self, float(skill["duration"]))
	return true


func _cast_sword_seal(
		origin: Vector3, aim: Vector3, rescuing: bool, damage: float, posture_dmg: float
) -> void:
	var ally_pos: Vector3 = ally.global_position if is_instance_valid(ally) else Vector3.INF
	var boss_pos: Vector3 = boss.global_position if rescuing or CombatMath.is_in_radius(
		origin, boss.global_position, SEAL_RADIUS) else Vector3.INF
	SwordArrayVfx.spawn_sword_seal_burst(effects, origin, ally_pos, boss_pos, rescuing, aim)
	SfxSynth.play_sword_seal()
	if rescuing:
		ally.rescue(false)
		restore_stamina(35.0)
	get_tree().create_timer(SwordArrayVfx.IMPACT_TIME, false).timeout.connect(
		_seal_impact.bind(_action_token, aim, rescuing))
	# The boss stages its stagger and delayed hit VFX from the cast start.
	boss.receive_sword_seal(origin, damage, posture_dmg)


func _seal_impact(token: int, aim: Vector3, rescuing: bool) -> void:
	if token != _action_token:
		return
	camera_rig.pulse_fov(-3.4 if rescuing else -2.5, 0.22)
	camera_rig.add_shake(0.24 if rescuing else 0.18, 0.18, aim)
	HitstopManager.trigger_hitstop(0.056 if rescuing else 0.042, 0.05)


func _cast_ultimate(origin: Vector3, aim: Vector3, radius: float, reach: float, damage: float, posture: float) -> void:
	var rescuing: bool = _can_rescue_ally(origin, radius)
	var center: Vector3 = ally.global_position if rescuing else origin
	var hits_boss: bool = CombatMath.is_in_radius(origin, boss.global_position, reach) or (
		rescuing and CombatMath.is_in_radius(center, boss.global_position, ULT.SANCTUARY_RADIUS))
	var impact_pos: Vector3 = boss.global_position if hits_boss else center + aim * ULT.SANCTUARY_RADIUS
	var sanctuary: Dictionary = ULT.spawn_nine_swords_sanctuary(effects, origin, impact_pos, center, aim)
	_pending_sanctuary = sanctuary["node"]
	SfxSynth.play_sword_seal()
	get_tree().create_timer(ULT.IMPACT_TIME, false).timeout.connect(
		_ultimate_impact.bind(_action_token, origin, center, aim, radius, reach, damage, posture))
	if hits_boss and boss._state in [
		BossInspectorAI.State.MIMIC_BROADCAST,
		BossInspectorAI.State.SHADOW_BACKSTAB_WINDUP,
		BossInspectorAI.State.SHADOW_BACKSTAB_STRIKE,
		BossInspectorAI.State.TELEGRAPH_EXECUTE,
		BossInspectorAI.State.STRIKE_EXECUTE,
		BossInspectorAI.State.PURGE_EXECUTION,
	]:
		boss.interrupt_broadcast_or_bind(origin, 0.0, 0.0, ULT.IMPACT_TIME + 0.05, "")


func _ultimate_impact(
		token: int, origin: Vector3, center: Vector3, aim: Vector3,
		radius: float, reach: float, damage: float, posture: float
) -> void:
	if token != _action_token:
		return
	_pending_sanctuary = null
	_dome_center = center
	_dome_until = _clock + ULT.SANCTUARY_DURATION
	if _can_rescue_ally(origin, radius):
		ally.rescue(false)
		restore_stamina(35.0)
	impact_frame_requested.emit()
	camera_rig.pulse_fov(-5.5, 0.30)
	camera_rig.add_shake(0.42, 0.32, aim)
	HitstopManager.trigger_hitstop(0.068, 0.05)
	if CombatMath.is_in_radius(origin, boss.global_position, reach) or CombatMath.is_in_radius(
			center, boss.global_position, ULT.SANCTUARY_RADIUS):
		boss.receive_ultimate_sanctuary(origin, damage, posture)


func _can_rescue_ally(origin: Vector3, radius: float) -> bool:
	return is_instance_valid(ally) and ally.is_critical() and CombatMath.is_in_radius(origin, ally.global_position, radius)


func _heal_ally(origin: Vector3, radius: float, hp_amount: float, inspire: bool) -> void:
	if _can_rescue_ally(origin, radius):
		ally.rescue(false)
	elif is_instance_valid(ally) and ally.can_fight() and CombatMath.is_in_radius(origin, ally.global_position, radius):
		ally.hp = minf(AllyLuJinAI.MAX_HP, ally.hp + hp_amount)
		if inspire:
			ally._rage = AllyLuJinAI.RAGE_DURATION
		ally._emit_stats()


func _heal(amount: float) -> void:
	hp = minf(MAX_HP, hp + amount)
	_emit_stats()


func _hit_in_radius(origin: Vector3, radius: float, damage: float, posture: float, force: float = 0.0) -> void:
	if CombatMath.is_in_radius(origin, boss.global_position, radius):
		var away: Vector3 = boss.global_position - origin
		away.y = 0.0
		boss.take_hit(damage, posture, away.normalized() * force, true)


func _shatter_husks_in_radius(origin: Vector3, radius: float) -> void:
	for node: Node in get_tree().get_nodes_in_group(&"inspector_husk"):
		var husk: Node3D = node as Node3D
		if effects.is_ancestor_of(husk) and CombatMath.is_in_radius(origin, husk.global_position, radius):
			husk.queue_free()


func _recall_blink(aim: Vector3) -> void:
	var origin: Vector3 = global_position
	var displacement: Vector3 = _recall_point - origin
	displacement.y = 0.0
	_blink_along(displacement)
	FIELD.spawn_blink_cut(effects, origin, global_position)
	_recall_until = 0.0
	_beacon.queue_free()
	_beacon = null
	_begin_cast(aim, 0.22)
	_add_noise(8.0)
	_hit_in_radius(global_position, 2.4, 18.0, 14.0, 15.0)


func _blink_along(displacement: Vector3) -> void:
	var target: Vector3 = global_position + displacement
	var x_limit: float = TrainingHallBuilder.WIDTH * 0.5 - BODY_RADIUS
	var z_limit: float = TrainingHallBuilder.DEPTH * 0.5 - BODY_RADIUS
	target.x = clampf(target.x, -x_limit, x_limit)
	target.z = clampf(target.z, -z_limit, z_limit)
	target.y = global_position.y
	var motion: Vector3 = target - global_position
	var contact: KinematicCollision3D = move_and_collide(motion, true)
	global_position += contact.get_travel() if contact != null else motion
	_move_velocity = Vector3.ZERO
	reset_physics_interpolation()


func _try_mist_evade() -> bool:
	if _clock >= _mist_until:
		return false
	_mist_until = 0.0
	if is_instance_valid(_veil):
		_veil.queue_free()
	_veil = null
	restore_stamina(35.0)
	FIELD.spawn_wuyan_veil(effects, self, 0.27)
	ImpactVfx.spawn_dash_afterimage(effects, global_position, rotation.y, CYAN)
	ImpactVfx.spawn_floating_text(effects, global_position + Vector3.UP * 1.95, "五烟罗·化雾", CYAN)
	return true


func cast_gear() -> void:
	if deck_open or _state == State.DEAD or not is_physics_processing() or loadout.gear_cooldown > 0.0:
		return
	if _state != State.MOVE:
		return
	var gear: Dictionary = CATALOG.OFFHAND_GEARS[loadout.offhand_gear_id]
	loadout.gear_cooldown = float(gear["cooldown"])
	var origin: Vector3 = global_position
	var aim: Vector3 = _update_aim()
	match loadout.offhand_gear_id:
		&"eq_cyber_disruptor":
			_begin_cast(aim, 0.32, &"ranged_fire")
			_draw_until = _clock + 0.32
			refresh_equipment_visuals()
			_add_noise(30.0)
			var muzzle: Vector3 = origin + Vector3.UP * 1.17
			var hit: bool = CombatMath.is_in_corridor(origin, aim, boss.global_position, 12.5, 0.65, BossInspectorAI.BODY_RADIUS)
			var end: Vector3 = boss.global_position + Vector3.UP * 1.2 if hit else muzzle + aim * 12.5
			FIELD.spawn_cyber_beam(effects, muzzle, end)
			if hit:
				boss.interrupt_broadcast_or_bind(origin, 22.0, 24.0,
					2.4 if boss.is_mimic_broadcasting() else 0.0, "")
		&"eq_occult_tome":
			_begin_cast(aim, 0.28)
			_silence_until = _clock + 2.8
			_noise = 0.0
			FIELD.spawn_ground_seal(effects, origin, 2.8, 3, FIELD.JADE, 2.8)
		&"eq_aegis_gauntlet":
			_begin_cast(aim, 0.30)
			_anchor_until = _clock + 2.8
			_knockback = Vector3.ZERO
			_add_noise(10.0)
			FIELD.spawn_orbiting_talismans(effects, self, 2.8)


func use_belt_item(slot: int) -> void:
	if deck_open or _state == State.DEAD or not is_physics_processing():
		return
	var item: StringName = loadout.consume_item(slot)
	var origin: Vector3 = global_position
	match item:
		&"item_med_spray":
			_heal(48.0)
			restore_stamina(30.0)
			_heal_ally(origin, 3.8, 0.0, false)
			FIELD.spawn_ground_seal(effects, origin, 3.8, 1, Color(0.42, 0.92, 0.56), 0.42)
		&"item_arc_decoy":
			var point: Vector3 = origin + global_basis.z * 2.2
			point.x = clampf(point.x, -TrainingHallBuilder.WIDTH * 0.5 + 1.0, TrainingHallBuilder.WIDTH * 0.5 - 1.0)
			point.z = clampf(point.z, -6.0, 6.0)
			boss.register_field_decoy(FIELD.spawn_arc_decoy(effects, point))
		&"item_mud_seal":
			_clear_ticket_punches(5.5)
			FIELD.spawn_ground_seal(effects, origin, 2.5, 0, GOLD, 0.52)
		&"item_paradox_candle":
			_candle_center = origin
			_candle_until = _clock + 4.5
			FIELD.spawn_paradox_candle(effects, origin)
			boss.expose_institutional_paradox(4.5, 45.0, "红鬼烛·制度悖论!")
