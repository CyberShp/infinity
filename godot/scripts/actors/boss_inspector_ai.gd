class_name BossInspectorAI
extends CharacterBody3D

signal stats_changed(hp: float, max_hp: float, posture: float, max_posture: float, broken: bool)
signal posture_broken
signal defeated
signal broadcast_changed(active: bool, title: String, subtitle: String)
signal blackout_changed(active: bool, dim_factor: float)
signal rule_state_changed(phase: int, shell_active: bool, paradox_exposed: bool)
signal ticket_punch_triggered(reason: String)

enum State {
	STALK, TELEGRAPH_SWEEP, STRIKE_SWEEP, TELEGRAPH_LUNGE, STRIKE_LUNGE,
	TELEGRAPH_EXECUTE, STRIKE_EXECUTE, DOUBLE_CLEAVE, RECOVER, PARRIED_STUN, POSTURE_BROKEN, DEAD,
	MIMIC_BROADCAST, BLACKOUT_PROWL, SHADOW_BACKSTAB_WINDUP, SHADOW_BACKSTAB_STRIKE, PURGE_EXECUTION,
}

const PRESENTATION: GDScript = preload("res://scripts/actors/actor_presentation.gd")
const FIELD_VFX: GDScript = preload("res://scripts/vfx/tactical_field_vfx.gd")
const ULT_VFX: GDScript = preload("res://scripts/vfx/nine_swords_ult_vfx.gd")
const MODEL: PackedScene = preload("res://assets/models/boss_inspector.glb")
const TELEGRAPH_SHADER: Shader = preload("res://shaders/telegraph_ring.gdshader")

const MAX_HP: float = 920.0
const MAX_POSTURE: float = 100.0
const BODY_RADIUS: float = 0.66
const SWEEP_RANGE: float = 4.1
const SWEEP_HALF_ANGLE: float = 65.0
const SWEEP_ACTIVE: float = 0.16
const LUNGE_DURATION: float = 0.36
const LUNGE_SPEED: float = 15.5
const LUNGE_HALF_WIDTH: float = 0.93
const LUNGE_REACH: float = 0.88
const LUNGE_LENGTH: float = LUNGE_SPEED * LUNGE_DURATION + LUNGE_REACH
const EXECUTE_WINDUP: float = 2.1
const EXECUTE_TRIGGER_RANGE: float = 3.6
const EXECUTE_RANGE: float = 4.15
const EXECUTE_HALF_ANGLE: float = 72.0
const GOLD: Color = Color(1.0, 0.75, 0.35)
const RADIO_GREEN: Color = Color(0.25, 1.0, 0.58)
const LANTERN_RED: Color = Color(1.0, 0.29, 0.14)
const BLACKOUT_PALE: Color = Color(0.68, 0.90, 1.0)
const MIMIC_DURATION: float = 1.95
const MIMIC_COOLDOWN: float = 13.5
const BLACKOUT_DURATION: float = 3.6
const BLACKOUT_COOLDOWN: float = 16.0
const BACKSTAB_WINDUP: float = 0.38
const BACKSTAB_RANGE: float = 3.05
const PURGE_WINDUP: float = 0.68
const HUSK_COOLDOWN: float = 11.5
const HUSK_WINDUP: float = 1.65

var player: PlayerController
var ally: AllyLuJinAI
var effects: Node3D
var camera_rig: TacticalCamera
var hp: float = MAX_HP
var posture: float = 0.0
var active_decoy: Node3D

var _state: State = State.STALK
var _elapsed: float = 0.0
var _duration: float = 0.0
var _attack_count: int = 0
var _target: CharacterBody3D
var _player_threat: float = 0.0
var _ally_threat: float = 0.0
var _orbit_sign: float = 1.0
var _cleave: int = 0
var _lock_dir: Vector3 = Vector3.BACK
var _charge_origin: Vector3 = Vector3.ZERO
var _strike_delivered: bool = false
var _ally_hit: bool = false
var _warned: bool = false
var _player_warned: bool = false
var _ally_warned: bool = false
var _second_ping: bool = false
var _counter_vulnerable: bool = false
var _posture_cooldown: float = 0.0
var _vertical_velocity: float = 0.0
var _movement: Vector3 = Vector3.ZERO
var _knockback: Vector3 = Vector3.ZERO
var _hit_flash: float = 0.0
var _visual_clock: float = 0.0
var _seal_vfx_token: int = 0
var _ultimate_pending: bool = false
var _phase: int = 1
var _rule_shell_active: bool = false
var _paradox_exposed: bool = false
var _paradox_remaining: float = 0.0
var _mimic_cooldown: float = 0.0
var _blackout_cooldown: float = 0.0
var _next_mimic_after: int = 3
var _decoy_elapsed: float = 0.0
var _backstab_punch_reason: String = ""
var _husk_cooldown: float = 0.0
var _active_husk: Node3D
var _anim_clock: float = 0.0
var _anim_sample: float = -1.0
var _lantern_dormant: bool = false

var _animation: AnimationPlayer
var _rim: ShaderMaterial
var _lantern: OmniLight3D
var _radio_light: OmniLight3D
var _telegraph: MeshInstance3D
var _telegraph_mesh: PlaneMesh
var _telegraph_material: ShaderMaterial


func _ready() -> void:
	collision_layer = 4
	collision_mask = 1 | 2 | 8
	PRESENTATION.add_capsule(self, BODY_RADIUS, 2.58)
	var model: Node3D = MODEL.instantiate() as Node3D
	add_child(model)
	_animation = model.get_node("AnimationPlayer") as AnimationPlayer
	PRESENTATION.prepare_animation(_animation)
	_rim = PRESENTATION.apply_rim(model, Color(1.0, 0.24, 0.10), 0.16)

	var skeleton: Skeleton3D = model.get_node("BossInspector/Skeleton3D") as Skeleton3D
	var socket: BoneAttachment3D = PRESENTATION.attach_socket(skeleton, "RightHandSocket")
	_lantern = OmniLight3D.new()
	_lantern.position = Vector3(0.0, -0.16, 0.21)
	_lantern.light_color = LANTERN_RED
	_lantern.light_energy = 3.2
	_lantern.omni_range = 6.0
	_lantern.omni_attenuation = 1.45
	socket.add_child(_lantern)
	var radio_socket: BoneAttachment3D = PRESENTATION.attach_socket(skeleton, "Spine2")
	_radio_light = OmniLight3D.new()
	_radio_light.name = "InspectorRadio"
	_radio_light.position = Vector3(0.14, 0.0, 0.22)
	_radio_light.light_color = RADIO_GREEN
	_radio_light.light_energy = 0.0
	_radio_light.omni_range = 2.7
	_radio_light.omni_attenuation = 1.55
	radio_socket.add_child(_radio_light)
	_build_telegraph()
	_animation.play(&"idle")


func reset_actor(spawn_pos: Vector3) -> void:
	global_position = spawn_pos
	rotation.y = 0.0
	reset_physics_interpolation()
	hp = MAX_HP
	posture = 0.0
	_posture_cooldown = 0.0
	_attack_count = 0
	_target = player
	_player_threat = 0.0
	_ally_threat = 0.0
	_orbit_sign = 1.0
	_cleave = 0
	_lock_dir = Vector3.BACK
	_counter_vulnerable = false
	_hit_flash = 0.0
	_visual_clock = 0.0
	invalidate_pending_actions()
	_phase = 1
	_rule_shell_active = false
	_paradox_exposed = false
	_paradox_remaining = 0.0
	_mimic_cooldown = 0.0
	_blackout_cooldown = 0.0
	_next_mimic_after = 3
	_husk_cooldown = 0.0
	shatter_husks()
	register_field_decoy(null)
	_radio_light.light_energy = 0.0
	_lantern.light_color = LANTERN_RED
	_vertical_velocity = 0.0
	_movement = Vector3.ZERO
	_knockback = Vector3.ZERO
	velocity = Vector3.ZERO
	_enter_state(State.STALK, 0.42)
	_animation.stop(true)
	_animation.play(&"idle", 0.0)
	_animation.advance(0.0)
	set_physics_process(true)
	set_process(true)
	_emit_rule_state()
	_emit_stats()


func invalidate_pending_actions() -> void:
	_seal_vfx_token += 1
	_ultimate_pending = false


func _process(delta: float) -> void:
	_visual_clock += delta
	_step_uncanny_pose(delta)
	_hit_flash = move_toward(_hit_flash, 0.0, delta * 5.7)
	_rim.set_shader_parameter(&"u_hit_flash", _hit_flash)
	var stagger: float = 0.0
	if _state == State.POSTURE_BROKEN:
		stagger = 1.0
	elif _state == State.PARRIED_STUN:
		stagger = 0.67
	_rim.set_shader_parameter(&"u_stagger_glow", stagger)
	var flicker: float = sin(_visual_clock * 10.1) * 0.32 + sin(_visual_clock * 23.4) * 0.16
	var lantern_energy: float = 3.20
	if _state == State.DEAD or _state == State.BLACKOUT_PROWL:
		lantern_energy = 1.30
	_lantern.light_energy = 0.0 if _lantern_dormant else lantern_energy + flicker
	var radio_level: float = 0.0
	if _state == State.MIMIC_BROADCAST or (_state != State.DEAD and _uncanny_gait_active()):
		var pulse: float = 0.65 + 0.35 * sin(CombatMath.quantize_anim_time(_visual_clock) * 17.1)
		radio_level = pulse * (2.5 if _state == State.MIMIC_BROADCAST else 0.66)
	_radio_light.light_energy = radio_level


func _physics_process(delta: float) -> void:
	_elapsed += delta
	_update_rule_timers(delta)
	_update_posture(delta)
	_player_threat = move_toward(_player_threat, 0.0, 13.0 * delta)
	_ally_threat = move_toward(_ally_threat, 0.0, 13.0 * delta)
	var desired: Vector3 = Vector3.ZERO
	var was_charging: bool = _state == State.STRIKE_LUNGE
	match _state:
		State.STALK:
			desired = _stalk(delta)
		State.TELEGRAPH_SWEEP, State.TELEGRAPH_LUNGE:
			_update_telegraph(delta)
		State.TELEGRAPH_EXECUTE:
			_update_execution_telegraph()
		State.STRIKE_LUNGE:
			desired = _lock_dir * LUNGE_SPEED
		State.DOUBLE_CLEAVE:
			if _elapsed >= _duration:
				_begin_sweep(0.46)
		State.RECOVER:
			if not _ultimate_pending:
				if ally.is_critical():
					desired = _pursue_execution()
				elif _elapsed >= _duration:
					_enter_state(State.STALK, 0.22)
		State.PARRIED_STUN:
			if _elapsed >= _duration:
				_counter_vulnerable = false
				if _cleave == 1:
					_prepare_reverse_cleave()
				else:
					_recover(0.20)
		State.POSTURE_BROKEN:
			if _elapsed >= _duration:
				posture = 0.0
				_counter_vulnerable = false
				_recover(0.23)
				_emit_stats()
		State.MIMIC_BROADCAST:
			_update_mimic_broadcast()
		State.BLACKOUT_PROWL:
			desired = _update_blackout(delta)
		State.SHADOW_BACKSTAB_WINDUP, State.PURGE_EXECUTION:
			_update_rule_telegraph()
		State.DEAD:
			return

	_movement = desired if was_charging else _movement.move_toward(desired, delta * 26.0)
	_knockback = CombatMath.step_knockback(_knockback, 24.0, delta)
	_vertical_velocity = -0.25 if is_on_floor() else _vertical_velocity - 24.0 * delta
	var recoil: Vector3 = Vector3.ZERO if _state == State.STRIKE_LUNGE else _knockback
	velocity = _movement + recoil + Vector3.UP * _vertical_velocity
	var start: Vector3 = global_position
	move_and_slide()

	if was_charging:
		_update_charge(start, delta)
	elif _state == State.STRIKE_SWEEP:
		_update_sweep()
	elif _state == State.STRIKE_EXECUTE:
		_resolve_execution()
	elif _state == State.SHADOW_BACKSTAB_STRIKE or (_state == State.PURGE_EXECUTION and _elapsed >= _duration):
		_resolve_rule_strike()


func receive_player_strike(step: Dictionary, origin: Vector3, forward: Vector3) -> Dictionary:
	return _receive_melee(step, origin, forward, false)


func receive_ally_strike(step: Dictionary, origin: Vector3, forward: Vector3) -> Dictionary:
	return _receive_melee(step, origin, forward, true)


func _receive_melee(step: Dictionary, origin: Vector3, forward: Vector3, from_ally: bool) -> Dictionary:
	if _state == State.DEAD:
		return {}
	if not CombatMath.is_in_arc(origin, forward, global_position, float(step["range"]),
			float(step["half_angle_deg"]), BODY_RADIUS):
		return {}
	if not PRESENTATION.has_clear_path(self, origin, global_position):
		return {}
	var hit: Dictionary = take_hit(
		float(step["damage"]), float(step["posture"]), forward * float(step["knockback"]),
		int(step["damage"]) >= 40
	)
	if from_ally:
		_ally_threat += float(hit["damage"])
	else:
		_player_threat += float(hit["damage"])
	return hit


func receive_sword_seal(origin: Vector3, damage: float = 26.0, posture_dmg: float = 30.0) -> void:
	if _state == State.DEAD or not CombatMath.is_in_radius(origin, global_position, PlayerController.SEAL_RADIUS):
		return
	var token: int = _seal_vfx_token
	var away: Vector3 = global_position - origin
	away.y = 0.0
	away = away.normalized() if not away.is_zero_approx() else -global_basis.z
	var interrupted: bool = is_mimic_broadcasting()
	var hit: Dictionary
	if interrupted:
		hit = interrupt_broadcast_or_bind(origin, damage, posture_dmg, 0.74, "")
	else:
		hit = take_hit(damage, posture_dmg, Vector3.ZERO, true)
	_player_threat += float(hit["damage"])
	if not interrupted and _state == State.POSTURE_BROKEN:
		_knockback += away * 5.8
	elif not interrupted and _state != State.DEAD:
		_cleave = 0
		_counter_vulnerable = false
		_enter_stun(0.74, away * 6.4)
	if token != _seal_vfx_token:
		return
	var pos: Vector3 = hit["position"]
	var dealt_text: String = str(hit["damage"])
	get_tree().create_timer(SwordArrayVfx.IMPACT_TIME, false).timeout.connect(
		_emit_seal_hit_vfx.bind(token, pos, away, dealt_text)
	)


func _emit_seal_hit_vfx(token: int, pos: Vector3, away: Vector3, dealt_text: String) -> void:
	if token != _seal_vfx_token or not is_instance_valid(effects):
		return
	var current_pos: Vector3 = global_position + Vector3.UP * 1.46 if is_inside_tree() else pos
	ImpactVfx.spawn_hit_sparks(effects, current_pos, away, PlayerController.CYAN, true)
	ImpactVfx.spawn_floating_text(effects, current_pos + Vector3.UP * 0.8, dealt_text, PlayerController.CYAN)


func take_hit(damage: float, posture_damage: float, knockback: Vector3, is_heavy: bool) -> Dictionary:
	if _state == State.DEAD:
		return {}
	var broken: bool = _state == State.POSTURE_BROKEN
	var dealt: int = CombatMath.compute_rule_damage(damage, broken, _counter_vulnerable, _rule_shell_active, _paradox_exposed)
	var hit_pos: Vector3 = global_position + Vector3.UP * 1.46
	hp = maxf(0.0, hp - float(dealt))
	_hit_flash = 1.0
	var resistance: float = 0.18
	if _state == State.PARRIED_STUN or broken:
		resistance = 0.34
	_knockback += knockback * resistance * (1.0 if is_heavy else 0.78)
	var critical: bool = broken or _counter_vulnerable
	if hp <= 0.0:
		_enter_state(State.DEAD)
		shatter_husks()
		_counter_vulnerable = false
		velocity = Vector3.ZERO
		_animation.stop(true)
		_animation.play(&"hurt_down", 0.0)
		_emit_stats()
		defeated.emit()
	else:
		if _phase == 1 and hp <= MAX_HP * 0.58:
			_begin_phase_two()
		_add_posture(posture_damage)
		_emit_stats()
	return {"damage": dealt, "critical": critical, "position": hit_pos}


func apply_parried_recoil(from_pos: Vector3) -> void:
	if _state == State.DEAD or _state == State.POSTURE_BROKEN:
		return
	_counter_vulnerable = true
	var away: Vector3 = global_position - from_pos
	away.y = 0.0
	var recoil_posture: float = 38.0
	var stun_duration: float = 1.35
	if _state == State.SHADOW_BACKSTAB_STRIKE:
		recoil_posture = 48.0
	elif _state == State.PURGE_EXECUTION:
		stun_duration = 1.9
	_enter_stun(stun_duration, away.normalized() * 5.1)
	var multiplier: float = player.get_parry_posture_multiplier() if is_instance_valid(player) else 1.0
	_add_posture(recoil_posture * multiplier)
	_emit_stats()


func force_visual_state_for_capture(mode: String) -> void:
	set_physics_process(false)
	set_process(false)
	_lantern.light_energy = 3.2
	_lantern.light_color = LANTERN_RED
	_radio_light.light_energy = 0.0
	_animation.speed_scale = 1.0
	_telegraph.hide()
	_hit_flash = 0.0
	_rim.set_shader_parameter(&"u_hit_flash", 0.0)
	_rim.set_shader_parameter(&"u_stagger_glow", 0.0)
	if mode == "clash":
		_radio_light.light_energy = 1.45
		_face((player.global_position - global_position).normalized(), 1.0)
		PRESENTATION.hold_pose(_animation, &"hurt_down", 0.14)
		_hit_flash = 0.58
		_rim.set_shader_parameter(&"u_hit_flash", _hit_flash)
	elif mode == "crisis":
		_begin_execution((ally.global_position - global_position).normalized())
		_elapsed = 1.82
		_paint_telegraph(_elapsed / _duration, 0.22)
		PRESENTATION.hold_pose(_animation, &"slash_combo", 1.81)
		posture = 62.0
		_emit_stats()
	else:
		PRESENTATION.hold_pose(_animation, &"idle", 0.31)


func is_mimic_broadcasting() -> bool:
	return _state == State.MIMIC_BROADCAST


func get_suction_pull_for(actor_pos: Vector3, resist: float = 0.0) -> Vector3:
	if is_mimic_broadcasting():
		return CombatMath.compute_rail_suction_velocity(actor_pos, 6.32, 3.35 if _phase >= 2 else 2.65, resist)
	# The Phase 2 aura is powered by the institutional shell.
	if _phase >= 2 and _rule_shell_active and _state != State.DEAD:
		return CombatMath.compute_rail_suction_velocity(actor_pos, 6.32, 1.15, resist)
	return Vector3.ZERO


func interrupt_broadcast_or_bind(
		source_pos: Vector3, damage: float, posture_dmg: float, stun_sec: float, banner_text: String
) -> Dictionary:
	if _state == State.DEAD:
		return {}
	var interrupted: bool = is_mimic_broadcasting()
	if interrupted:
		_recover(0.25)
	var away: Vector3 = _horizontal_direction(global_position - source_pos, -global_basis.z)
	var hit: Dictionary = take_hit(damage, posture_dmg, Vector3.ZERO, true)
	if _state != State.DEAD and _state != State.POSTURE_BROKEN and (interrupted or stun_sec > 0.0):
		_cleave = 0
		_counter_vulnerable = true
		_enter_stun(maxf(stun_sec, 0.0), away * 2.8)
	var caption: String = banner_text
	if caption.is_empty() and interrupted:
		caption = "43.2Hz 伪播报截断!"
	if not caption.is_empty():
		_rule_banner(caption, RADIO_GREEN)
	hit["interrupted"] = interrupted
	return hit


func register_field_decoy(node: Node3D) -> void:
	if is_instance_valid(active_decoy) and active_decoy == node:
		return
	active_decoy = node if is_instance_valid(node) else null
	_decoy_elapsed = 0.0


func trigger_ticket_purge() -> void:
	if _state in [State.DEAD, State.POSTURE_BROKEN, State.PURGE_EXECUTION] or _ultimate_pending:
		return
	if not is_instance_valid(player) or not player.is_inside_tree():
		return
	SfxSynth.play_execution_ping()
	var forward: Vector3 = _horizontal_direction(player.global_basis.z, Vector3.BACK)
	_teleport_near(player.global_position, forward * 3.4)
	_begin_rule_windup(State.PURGE_EXECUTION, PURGE_WINDUP)


func expose_institutional_paradox(
		duration: float = 5.5, posture_bonus: float = 35.0, reason_text: String = "制度悖论崩解!"
) -> void:
	if _state == State.DEAD:
		return
	_paradox_exposed = true
	_paradox_remaining = maxf(_paradox_remaining, duration)
	_rule_shell_active = false
	shatter_husks()
	if is_instance_valid(effects):
		ImpactVfx.spawn_hit_sparks(effects, global_position + Vector3.UP * 1.30, global_basis.z, GOLD, true)
		FIELD_VFX.spawn_pulse_ring(effects, global_position, 3.2, Color(1.0, 0.18, 0.23))
	_rule_banner(reason_text, GOLD)
	_add_posture(posture_bonus)
	_emit_rule_state()
	_emit_stats()


func shatter_husks() -> int:
	_active_husk = null
	if not is_instance_valid(effects) or not effects.is_inside_tree():
		return 0
	var freed: int = 0
	for node: Node in effects.get_tree().get_nodes_in_group(&"inspector_husk"):
		if effects.is_ancestor_of(node) and not node.is_queued_for_deletion():
			node.queue_free()
			freed += 1
	return freed


func receive_ultimate_sanctuary(origin: Vector3, damage: float, posture_dmg: float) -> void:
	if _state == State.DEAD:
		return
	var token: int = _seal_vfx_token
	_ultimate_pending = true
	if _state in [
		State.MIMIC_BROADCAST, State.BLACKOUT_PROWL, State.TELEGRAPH_EXECUTE, State.STRIKE_EXECUTE,
		State.SHADOW_BACKSTAB_WINDUP, State.SHADOW_BACKSTAB_STRIKE, State.PURGE_EXECUTION,
	]:
		_recover(ULT_VFX.IMPACT_TIME)
	var away: Vector3 = _horizontal_direction(global_position - origin, -global_basis.z)
	expose_institutional_paradox(6.0, posture_dmg, "九锋镇界·规则破除!")
	take_hit(damage, 0.0, away * 7.5, true)
	if token == _seal_vfx_token:
		get_tree().create_timer(ULT_VFX.IMPACT_TIME, false).timeout.connect(
			_resolve_ultimate_stun.bind(token, away)
		)


func _resolve_ultimate_stun(token: int, away: Vector3) -> void:
	if token != _seal_vfx_token or not _ultimate_pending:
		return
	_ultimate_pending = false
	if not is_physics_processing() or _state == State.DEAD or _state == State.POSTURE_BROKEN:
		return
	_cleave = 0
	_counter_vulnerable = true
	_enter_stun(1.40, away * 5.6)


func _uncanny_gait_active() -> bool:
	return _phase >= 2 or _state in [State.MIMIC_BROADCAST, State.BLACKOUT_PROWL, State.SHADOW_BACKSTAB_WINDUP]


func _step_uncanny_pose(delta: float) -> void:
	if not _uncanny_gait_active() or _state not in [
		State.STALK, State.RECOVER, State.DOUBLE_CLEAVE, State.MIMIC_BROADCAST,
		State.BLACKOUT_PROWL, State.SHADOW_BACKSTAB_WINDUP,
	]:
		return
	var clip_name: StringName = _animation.assigned_animation
	var clip: Animation = _animation.get_animation(clip_name)
	if clip == null or clip.length <= 0.0:
		return
	_animation.speed_scale = 0.0
	_anim_clock += delta
	var sample: float = CombatMath.quantize_anim_time(_anim_clock, 8.0)
	if sample == _anim_sample:
		return
	_anim_sample = sample
	var pose_time: float = fposmod(sample, clip.length)
	if _state == State.MIMIC_BROADCAST:
		pose_time = clampf(sample / MIMIC_DURATION, 0.0, 1.0) * clip.length
	elif _state == State.SHADOW_BACKSTAB_WINDUP:
		pose_time = lerpf(0.04, 0.39, clampf(sample / BACKSTAB_WINDUP, 0.0, 1.0))
	_animation.seek(pose_time, true, true)


func _begin_mimic_broadcast() -> void:
	_mimic_cooldown = MIMIC_COOLDOWN
	_next_mimic_after = _attack_count + 3
	_cleave = 0
	_enter_state(State.MIMIC_BROADCAST, MIMIC_DURATION)
	_movement = Vector3.ZERO
	_face(_horizontal_direction(player.global_position - global_position, global_basis.z), 1.0)
	_animation.stop(true)
	_animation.play(&"occult_cast", 0.0)
	_step_uncanny_pose(0.0)
	broadcast_changed.emit(
		true, "【系统紧急通告】零号列车即将进站，请立即越过南侧黄线候车！",
		"43.2Hz 尾音延迟 0.3s · 腕表无震动（勿越黄线，可逆频打断）"
	)


func _update_mimic_broadcast() -> void:
	if CombatMath.is_yellow_line_violation(player.global_position, 6.05, PlayerController.BODY_RADIUS):
		_begin_backstab("检票钳打孔")
		ticket_punch_triggered.emit("越过黄线·逃票判定")
	elif _elapsed >= _duration:
		_recover(0.46)


func _begin_blackout() -> void:
	_blackout_cooldown = BLACKOUT_COOLDOWN
	_decoy_elapsed = 0.0
	_cleave = 0
	_enter_state(State.BLACKOUT_PROWL, BLACKOUT_DURATION)
	_lantern.light_color = BLACKOUT_PALE
	_locomotion(&"sneak_torch")
	_step_uncanny_pose(0.0)
	blackout_changed.emit(true, 0.72)


func _update_blackout(delta: float) -> Vector3:
	if is_instance_valid(active_decoy) and active_decoy.is_inside_tree() and not active_decoy.is_queued_for_deletion():
		_decoy_elapsed += delta
		if _decoy_elapsed >= 0.60:
			_resolve_decoy()
			return Vector3.ZERO
	else:
		register_field_decoy(null)
		if _elapsed >= 0.55 and _player_exposed_by_noise():
			_begin_backstab("声纹暴露·贴喉剪票")
			return Vector3.ZERO

	if _elapsed >= _duration:
		_counter_vulnerable = true
		_enter_stun(1.25, Vector3.ZERO)
		_lantern_dormant = true
		_rule_banner("静默盲区·丢失目标", BLACKOUT_PALE)
		return Vector3.ZERO
	var direction: Vector3 = _horizontal_direction(player.global_position - global_position, global_basis.z)
	_face(direction, 1.0 - exp(-delta * 5.8))
	var orbit: Vector3 = direction.rotated(Vector3.UP, _orbit_sign * 0.95)
	return PRESENTATION.steer_around_wall(self, orbit) * 1.22


func _player_exposed_by_noise() -> bool:
	var snapshot: Dictionary = {"noise": 0.0, "speed": player.velocity.length(), "crouching": false}
	if player.has_method(&"get_noise_snapshot"):
		var supplied: Variant = player.call(&"get_noise_snapshot")
		if supplied is Dictionary:
			snapshot.merge(supplied as Dictionary, true)
	var noise: float = float(snapshot["noise"])
	var speed: float = float(snapshot["speed"])
	var crouching: bool = bool(snapshot["crouching"])
	var violation: bool = CombatMath.is_yellow_line_violation(player.global_position, 6.05, PlayerController.BODY_RADIUS)
	return CombatMath.is_exposed_by_noise(noise, speed, crouching, violation)


func _resolve_decoy() -> void:
	var location: Vector3 = active_decoy.global_position
	var offset: Vector3 = _horizontal_direction(global_position - location, Vector3.FORWARD) * 1.2
	_teleport_near(location, offset)
	_face(_horizontal_direction(location - global_position, global_basis.z), 1.0)
	active_decoy.queue_free()
	register_field_decoy(null)

	var nearest: StaticBody3D = null
	var distance: float = 2.35
	for node: Node in get_tree().get_nodes_in_group(&"arena_pillar"):
		var pillar: StaticBody3D = node as StaticBody3D
		if pillar == null:
			continue
		var relative: Vector3 = pillar.global_position - location
		var gap: float = Vector2(relative.x, relative.z).length()
		if gap <= distance:
			nearest = pillar
			distance = gap
	if nearest != null:
		var contact: Vector3 = Vector3(nearest.global_position.x, location.y, nearest.global_position.z)
		var normal: Vector3 = _horizontal_direction(global_position - contact, -global_basis.z)
		_counter_vulnerable = true
		_crash_into_pillar(contact + normal * 0.59, normal)
		_rule_banner("声纹嫁祸·撞柱破防!", GOLD)
	else:
		_recover(0.62)


func _begin_backstab(punch_reason: String) -> void:
	var behind: Vector3 = -_horizontal_direction(player.global_basis.z, Vector3.BACK)
	_teleport_near(player.global_position, behind * 1.65)
	_backstab_punch_reason = punch_reason
	_begin_rule_windup(State.SHADOW_BACKSTAB_WINDUP, BACKSTAB_WINDUP)


func _begin_rule_windup(state: State, windup: float) -> void:
	_cleave = 0
	_target = player
	_lock_dir = _horizontal_direction(player.global_position - global_position, global_basis.z)
	_strike_delivered = false
	_enter_state(state, windup)
	_movement = Vector3.ZERO
	_knockback = Vector3.ZERO
	_face(_lock_dir, 1.0)
	_animation.stop(true)
	if state == State.PURGE_EXECUTION:
		_animation.play_section(&"slash_combo", 1.54, 2.03, 0.06, 0.49 / windup)
	else:
		_animation.play_section(&"dash", 0.04, 0.39, 0.0, 0.35 / windup)
		_step_uncanny_pose(0.0)
	_show_telegraph(false)


func _update_rule_telegraph() -> void:
	if _strike_delivered:
		return
	var remaining: float = _duration - _elapsed
	var can_parry: bool = remaining <= PlayerController.PARRY_PERFECT
	if can_parry:
		_warn_attack()
	_paint_telegraph(clampf(_elapsed / _duration, 0.0, 1.0), 0.98 if can_parry else 0.0)
	if remaining <= 0.0 and _state == State.SHADOW_BACKSTAB_WINDUP:
		_enter_state(State.SHADOW_BACKSTAB_STRIKE, SWEEP_ACTIVE)


func _resolve_rule_strike() -> void:
	var strike_state: State = _state
	var purge: bool = strike_state == State.PURGE_EXECUTION
	if not _strike_delivered:
		var reach: float = EXECUTE_RANGE if purge else BACKSTAB_RANGE
		var half_angle: float = EXECUTE_HALF_ANGLE if purge else SWEEP_HALF_ANGLE
		var damage: float = 54.0 if purge else 38.0
		_telegraph.hide()
		_animation.stop(true)
		_animation.play_section(&"slash_combo", 2.03, 2.50, 0.02, 2.50)
		_spawn_attack_arc(reach, half_angle, int(damage))
		SfxSynth.play_slash(2)
		if _in_sector(player, reach, half_angle, PlayerController.BODY_RADIUS):
			_deliver_player_strike(damage, true, "" if purge else _backstab_punch_reason)
		if _state != strike_state:
			return
		_strike_delivered = true
		if purge:
			_elapsed = 0.0
			_duration = SWEEP_ACTIVE
	if _elapsed >= _duration:
		_recover(0.62 if purge else 0.46)


func _teleport_near(target_pos: Vector3, offset: Vector3) -> void:
	var destination: Vector3 = _find_open_position(target_pos, offset)
	if not destination.is_finite():
		return
	if is_instance_valid(effects):
		ImpactVfx.spawn_dash_afterimage(effects, global_position, rotation.y, Color(1.0, 0.12, 0.23))
	global_position = destination
	_vertical_velocity = 0.0
	reset_physics_interpolation()


func _find_open_position(center: Vector3, offset: Vector3) -> Vector3:
	var capsule: CapsuleShape3D = CapsuleShape3D.new()
	capsule.radius = BODY_RADIUS
	capsule.height = 2.58
	var query: PhysicsShapeQueryParameters3D = PhysicsShapeQueryParameters3D.new()
	query.shape = capsule
	query.collision_mask = collision_mask
	query.exclude = [get_rid()]
	var space: PhysicsDirectSpaceState3D = get_world_3d().direct_space_state
	for turn: float in [0.0, -0.60, 0.60, -1.20, 1.20, PI]:
		var point: Vector3 = center + offset.rotated(Vector3.UP, turn)
		point.x = clampf(point.x, -16.8, 16.8)
		point.z = clampf(point.z, -5.8, 5.8)
		if CombatMath.is_in_radius(center, point, 0.92):
			continue
		query.transform = Transform3D(Basis.IDENTITY, point + Vector3.UP * 1.34)
		if space.intersect_shape(query, 1).is_empty():
			return point
	return Vector3.INF


func _begin_phase_two() -> void:
	_phase = 2
	_rule_shell_active = not _paradox_exposed
	_emit_rule_state()
	if not _rule_shell_active:
		return
	if is_instance_valid(effects):
		FIELD_VFX.spawn_pulse_ring(effects, global_position, 5.0, Color(1.0, 0.16, 0.25), 0.55)
		FIELD_VFX.spawn_pulse_ring(effects, global_position, 3.5, Color(0.30, 0.91, 1.0), 0.42)
	_rule_banner("零号环线·规则护壳展开", BLACKOUT_PALE)
	_spawn_husk()


func _update_rule_timers(delta: float) -> void:
	if _state == State.DEAD:
		return
	_mimic_cooldown = maxf(0.0, _mimic_cooldown - delta)
	_blackout_cooldown = maxf(0.0, _blackout_cooldown - delta)
	_husk_cooldown = maxf(0.0, _husk_cooldown - delta)
	if _paradox_exposed:
		_paradox_remaining = maxf(0.0, _paradox_remaining - delta)
		if _paradox_remaining == 0.0:
			_paradox_exposed = false
			_rule_shell_active = _phase >= 2 or _state == State.BLACKOUT_PROWL
			_emit_rule_state()
	if _phase >= 2 and not _paradox_exposed and _husk_cooldown <= 0.0:
		_spawn_husk()


func _spawn_husk() -> void:
	if not is_instance_valid(effects) or not effects.is_inside_tree() or not is_instance_valid(player):
		return
	if is_instance_valid(_active_husk) and _active_husk.is_inside_tree() and not _active_husk.is_queued_for_deletion():
		return
	var target_pos: Vector3 = player.global_position
	var away: Vector3 = _horizontal_direction(global_position - target_pos, -player.global_basis.z)
	var offset: Vector3 = away.rotated(Vector3.UP, _orbit_sign * 1.12) * 2.9
	var point: Vector3 = _find_open_position(target_pos, offset)
	if not point.is_finite() or CombatMath.is_in_radius(global_position, point, 1.1):
		_husk_cooldown = 0.55
		return
	_husk_cooldown = HUSK_COOLDOWN
	_active_husk = FIELD_VFX.spawn_time_loop_husk(effects, point, target_pos, HUSK_WINDUP, _resolve_husk_strike)


func _resolve_husk_strike(origin: Vector3, strike_dir: Vector3) -> void:
	if _state == State.DEAD or not is_physics_processing() or not is_instance_valid(player):
		return
	if CombatMath.is_in_arc(origin, strike_dir, player.global_position, 3.4, 52.0, PlayerController.BODY_RADIUS):
		if PRESENTATION.has_clear_path(self, origin, player.global_position):
			player.receive_boss_attack(24.0, origin, false)


func _rule_banner(caption: String, color: Color) -> void:
	if is_instance_valid(effects) and not caption.is_empty():
		ImpactVfx.spawn_floating_text(effects, global_position + Vector3.UP * 2.80, caption, color)


func _emit_rule_state() -> void:
	rule_state_changed.emit(_phase, _rule_shell_active, _paradox_exposed)


static func _horizontal_direction(direction: Vector3, fallback: Vector3) -> Vector3:
	var flat: Vector3 = Vector3(direction.x, 0.0, direction.z)
	return fallback if flat.is_zero_approx() else flat.normalized()


func _stalk(delta: float) -> Vector3:
	if ally.is_critical():
		return _pursue_execution()
	if _elapsed >= _duration:
		if _attack_count >= _next_mimic_after and _mimic_cooldown <= 0.0:
			_begin_mimic_broadcast()
			return Vector3.ZERO
		if _attack_count >= 2 and _blackout_cooldown <= 0.0:
			_begin_blackout()
			return Vector3.ZERO
	var pressure_phase: int = _attack_count % 6
	var forced_pressure: bool = pressure_phase >= 1 and pressure_phase <= 3
	var ally_pressure: bool = _ally_threat + 22.0 > _player_threat
	_target = player
	if ally.can_fight() and (forced_pressure or ally_pressure and pressure_phase == 4):
		_target = ally
	var offset: Vector3 = _target.global_position - global_position
	offset.y = 0.0
	var distance: float = offset.length()
	if distance < 0.001:
		return Vector3.ZERO
	var direct: Vector3 = offset / distance
	_face(direct, 1.0 - exp(-delta * 10.0))

	if _elapsed >= _duration and distance <= LUNGE_LENGTH and PRESENTATION.has_clear_path(
			self, global_position, _target.global_position):
		if distance <= SWEEP_RANGE and (distance < 3.2 or _attack_count % 3 != 2):
			_cleave = 1 if hp < MAX_HP * 0.60 and _attack_count % 3 != 1 else 0
			_lock_dir = direct
			_attack_count += 1
			_begin_sweep(0.48 if _cleave == 1 else 0.62)
			return Vector3.ZERO
		if distance > 3.0:
			_lock_dir = direct
			_attack_count += 1
			_begin_lunge()
			return Vector3.ZERO

	var orbit: Vector3 = Vector3(direct.z, 0.0, -direct.x) * _orbit_sign
	var toward: float = clampf((distance - 2.7) * 0.40, -0.28, 1.0)
	var heading: Vector3 = direct * toward + orbit * 0.60
	var probe: Vector3 = global_position + heading.normalized() * 1.7
	if not PRESENTATION.has_clear_path(self, global_position, probe):
		_orbit_sign = -_orbit_sign
		heading = direct * toward - orbit * 1.1
	var speed: float = minf(heading.length(), 1.0) * 3.7
	var stalk_velocity: Vector3 = PRESENTATION.steer_around_wall(self, heading.normalized()) * speed
	_locomotion(&"run" if stalk_velocity.length_squared() > 0.40 else &"idle")
	return stalk_velocity


func _begin_sweep(duration: float) -> void:
	_enter_state(State.TELEGRAPH_SWEEP, duration)
	_movement = Vector3.ZERO
	_face(_lock_dir, 1.0)
	var opening: float = 0.12
	if _cleave == 2:
		opening = 1.56
	_animation.stop(true)
	_animation.play_section(&"slash_combo", opening, opening + 0.47, 0.09, 0.47 / duration)
	_show_telegraph(false)


func _begin_lunge() -> void:
	_cleave = 0
	_enter_state(State.TELEGRAPH_LUNGE, 0.72)
	_movement = Vector3.ZERO
	_face(_lock_dir, 1.0)
	_animation.stop(true)
	_animation.play_section(&"dash", 0.04, 0.39, 0.09, 0.35 / _duration)
	_show_telegraph(true)


func _update_telegraph(delta: float) -> void:
	var remaining: float = _duration - _elapsed
	var lunge: bool = _state == State.TELEGRAPH_LUNGE
	if not lunge and remaining > PlayerController.PARRY_PERFECT:
		var track: Vector3 = _target.global_position - global_position
		track.y = 0.0
		if not track.is_zero_approx():
			_face(track, 1.0 - exp(-delta * 9.0))
			_lock_dir = global_basis.z.normalized()
	_telegraph.global_rotation = Vector3(0.0, atan2(_lock_dir.x, _lock_dir.z), 0.0)
	var can_parry: bool = remaining <= PlayerController.PARRY_PERFECT
	if lunge:
		can_parry = _update_lunge_warnings(remaining, delta, true, ally.can_fight())
	elif can_parry:
		_warn_attack()
	_paint_telegraph(clampf(_elapsed / _duration, 0.0, 1.0), 0.94 if can_parry else 0.0)
	if remaining > 0.0:
		return

	_strike_delivered = false
	_ally_hit = false
	_animation.stop(true)
	if lunge:
		_charge_origin = global_position
		_enter_state(State.STRIKE_LUNGE, LUNGE_DURATION)
		_telegraph.show()
		_paint_telegraph(1.0, 0.94 if can_parry else 0.0)
		_animation.play_section(&"dash", 0.39, 1.05, 0.03, 1.85)
	else:
		var start: float = 2.03 if _cleave == 2 else 0.59
		_enter_state(State.STRIKE_SWEEP, SWEEP_ACTIVE)
		_animation.play_section(&"slash_combo", start, start + 0.47, 0.03, 2.50)
		_spawn_attack_arc(SWEEP_RANGE, SWEEP_HALF_ANGLE, 36 if _cleave == 2 else 26)
	SfxSynth.play_slash(2)


func _warn_attack() -> void:
	if _warned:
		return
	_warned = true
	SfxSynth.play_telegraph_ping()
	if _target == ally:
		ally.react_to_telegraph(global_position)


func _update_sweep() -> void:
	if not _strike_delivered and _in_sector(player, SWEEP_RANGE, SWEEP_HALF_ANGLE, PlayerController.BODY_RADIUS):
		var second_cleave: bool = _cleave == 2
		_deliver_player_strike(
			36.0 if second_cleave else 26.0, second_cleave, "检票钳打孔" if second_cleave else ""
		)
	if _state != State.STRIKE_SWEEP:
		return
	if not _ally_hit and ally.can_fight() and _in_sector(ally, SWEEP_RANGE, SWEEP_HALF_ANGLE, AllyLuJinAI.BODY_RADIUS):
		_ally_hit = true
		ally.receive_boss_attack(46.0 if _cleave == 2 else 38.0, global_position, _cleave == 2)
	if _elapsed >= _duration:
		if _cleave == 1 and not ally.is_critical():
			_prepare_reverse_cleave()
		else:
			_recover(0.55)


func _update_charge(start: Vector3, delta: float) -> void:
	var blocked: bool = false
	for index: int in range(get_slide_collision_count()):
		var collision: KinematicCollision3D = get_slide_collision(index)
		var collider: Node = collision.get_collider() as Node
		if collider == null:
			continue
		if collider.is_in_group(&"arena_pillar"):
			_crash_into_pillar(collision.get_position(), collision.get_normal())
			return
		if collider is StaticBody3D and collision.get_normal().dot(_lock_dir) < -0.45:
			blocked = true

	var moved: float = maxf(0.0, (global_position - start).dot(_lock_dir))
	if not _strike_delivered and _lunge_contact(start, moved, player, PlayerController.BODY_RADIUS):
		_deliver_player_strike(30.0, true, "检票钳打孔")
	if _state != State.STRIKE_LUNGE:
		return
	if not _ally_hit and ally.can_fight() and _lunge_contact(start, moved, ally, AllyLuJinAI.BODY_RADIUS):
		_ally_hit = true
		ally.receive_boss_attack(50.0, global_position, true)
	if blocked or _elapsed >= _duration:
		_recover(0.67)
		return
	var player_pending: bool = not _strike_delivered
	var ally_pending: bool = not _ally_hit and ally.can_fight()
	if not player_pending and not ally_pending:
		_telegraph.hide()
		return

	_telegraph.global_position = _charge_origin + Vector3.UP * 0.05
	var flash: bool = _update_lunge_warnings(0.0, delta, player_pending, ally_pending)
	_paint_telegraph(1.0, 0.94 if flash else 0.0)


func _update_lunge_warnings(remaining: float, delta: float, player_pending: bool, ally_pending: bool) -> bool:
	var player_flash: bool = player_pending and _lunge_flash_for(player, PlayerController.BODY_RADIUS, remaining, delta)
	var ally_flash: bool = ally_pending and _lunge_flash_for(ally, AllyLuJinAI.BODY_RADIUS, remaining, delta)
	if player_flash and not _player_warned:
		_player_warned = true
		_flash_lunge_target(player)
	if ally_flash and not _ally_warned:
		_ally_warned = true
		_flash_lunge_target(ally)
		ally.react_to_telegraph(global_position)
	return player_flash or ally_flash


func _flash_lunge_target(target: Node3D) -> void:
	SfxSynth.play_telegraph_ping()
	# Mark each target separately, including when the shared corridor is already gold.
	var ring: TorusMesh = TorusMesh.new()
	ring.inner_radius = 0.55
	ring.outer_radius = 0.62
	ring.rings = 32
	ring.ring_segments = 8
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	material.albedo_color = Color(1.65, 1.15, 0.45, 0.96)
	var marker: MeshInstance3D = MeshInstance3D.new()
	marker.name = "%sLungeWarning" % target.name
	marker.mesh = ring
	marker.material_override = material
	marker.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	marker.scale = Vector3(0.72, 0.30, 0.72)
	effects.add_child(marker)
	marker.global_position = target.global_position + Vector3.UP * 0.069
	var tween: Tween = marker.create_tween().set_parallel()
	tween.tween_property(marker, "scale", Vector3(1.52, 0.17, 1.52), 0.18
	).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tween.tween_property(material, "albedo_color:a", 0.0, 0.18)
	tween.chain().tween_callback(marker.queue_free)


func _lunge_contact(start: Vector3, moved: float, target: Node3D, radius: float) -> bool:
	return (
		CombatMath.is_in_corridor(start, _lock_dir, target.global_position, moved + LUNGE_REACH, LUNGE_HALF_WIDTH, radius)
		and CombatMath.is_in_corridor(_charge_origin, _lock_dir, target.global_position, LUNGE_LENGTH, LUNGE_HALF_WIDTH, radius)
		and PRESENTATION.has_clear_path(self, global_position, target.global_position)
	)


func _lunge_flash_for(target: Node3D, radius: float, remaining: float, delta: float) -> bool:
	var origin: Vector3 = _charge_origin if _state == State.STRIKE_LUNGE else global_position
	if not CombatMath.is_in_corridor(origin, _lock_dir, target.global_position, LUNGE_LENGTH, LUNGE_HALF_WIDTH, radius):
		return false
	var rel: Vector3 = target.global_position - global_position
	var along: float = rel.dot(_lock_dir)
	if along < -radius:
		return false
	var side_axis: Vector3 = Vector3(_lock_dir.z, 0.0, -_lock_dir.x)
	var lateral_excess: float = maxf(0.0, absf(rel.dot(side_axis)) - LUNGE_HALF_WIDTH)
	# Near a lane corner, only the forward portion of the target circle adds reach.
	var forward_radius: float = sqrt(maxf(0.0, radius * radius - lateral_excess * lateral_excess))
	return CombatMath.should_flash_lunge_parry(
		remaining, along, LUNGE_SPEED, LUNGE_REACH, forward_radius, PlayerController.PARRY_PERFECT, delta
	)


func _deliver_player_strike(damage: float, heavy: bool, punch_reason: String = "") -> void:
	_strike_delivered = true
	var result: String = player.receive_boss_attack(damage, global_position, heavy)
	if result == "perfect_parry":
		apply_parried_recoil(player.global_position)
	elif (result == "hit" or result == "guarded") and not punch_reason.is_empty():
		ticket_punch_triggered.emit(punch_reason)


func _pursue_execution() -> Vector3:
	var offset: Vector3 = ally.global_position - global_position
	offset.y = 0.0
	var direct: Vector3 = offset.normalized() if not offset.is_zero_approx() else global_basis.z
	if offset.length() <= EXECUTE_TRIGGER_RANGE and PRESENTATION.has_clear_path(self, global_position, ally.global_position):
		_begin_execution(direct)
		return Vector3.ZERO
	_face(direct, 0.24)
	_locomotion(&"run")
	return PRESENTATION.steer_around_wall(self, direct) * 4.25


func _begin_execution(direction: Vector3) -> void:
	_cleave = 0
	_target = ally
	_lock_dir = direction
	_strike_delivered = false
	_enter_state(State.TELEGRAPH_EXECUTE, EXECUTE_WINDUP)
	_movement = Vector3.ZERO
	_knockback = Vector3.ZERO
	_face(_lock_dir, 1.0)
	_animation.stop(true)
	_animation.play_section(&"slash_combo", 1.54, 2.03, 0.09, 0.49 / EXECUTE_WINDUP)
	_show_telegraph(false)


func _update_execution_telegraph() -> void:
	if not ally.is_critical():
		_recover(0.45)
		return
	var remaining: float = _duration - _elapsed
	var flash: float = 0.0
	if remaining <= 0.34:
		flash = 0.72 + 0.28 * cos(remaining * TAU / 0.17)
		if not _warned:
			_warned = true
			SfxSynth.play_telegraph_ping()
		if remaining <= 0.17 and not _second_ping:
			_second_ping = true
			SfxSynth.play_execution_ping()
	_paint_telegraph(clampf(_elapsed / _duration, 0.0, 1.0), flash)
	if remaining <= 0.0:
		_enter_state(State.STRIKE_EXECUTE, 0.26)


func _resolve_execution() -> void:
	if _strike_delivered:
		if _elapsed >= _duration:
			_recover(0.54)
		return
	if not ally.is_critical():
		_recover(0.45)
		return
	_strike_delivered = true
	_animation.stop(true)
	_animation.play_section(&"slash_combo", 2.03, 2.50, 0.02, 2.50)
	_spawn_attack_arc(EXECUTE_RANGE, EXECUTE_HALF_ANGLE, 48)
	SfxSynth.play_slash(2)
	if _in_sector(player, EXECUTE_RANGE, EXECUTE_HALF_ANGLE, PlayerController.BODY_RADIUS):
		var result: String = player.receive_boss_attack(48.0, global_position, true)
		if result == "perfect_parry":
			var away: Vector3 = global_position - player.global_position
			away.y = 0.0
			_counter_vulnerable = true
			_enter_stun(1.8, away.normalized() * 6.5)
			var multiplier: float = player.get_parry_posture_multiplier() if is_instance_valid(player) else 1.0
			_add_posture(50.0 * multiplier)
			ally.rescue(true)
			player.restore_stamina(PlayerController.MAX_STAMINA)
			ImpactVfx.spawn_floating_text(effects, player.global_position + Vector3.UP * 2.65, "挡刀破杀！", GOLD, 1.2)
			_emit_stats()
			return
	if _in_sector(ally, EXECUTE_RANGE, EXECUTE_HALF_ANGLE, AllyLuJinAI.BODY_RADIUS):
		ally.receive_execution()
		ImpactVfx.spawn_hit_sparks(effects, ally.global_position + Vector3.UP * 0.55, _lock_dir, Color(1.0, 0.12, 0.11), true)
		SfxSynth.play_hit(true, false)


func _in_sector(target: Node3D, reach: float, half_angle: float, radius: float) -> bool:
	return (
		CombatMath.is_in_arc(global_position, _lock_dir, target.global_position, reach, half_angle, radius)
		and PRESENTATION.has_clear_path(self, global_position, target.global_position)
	)


func _spawn_attack_arc(reach: float, half_angle: float, damage: int) -> void:
	var arc_step: Dictionary = {
		"range": reach, "arc_sweep_deg": half_angle * 2.0,
		"arc_tilt_deg": 12.0 if _cleave == 2 else -11.0,
		"arc_dir": -1.0 if _cleave == 2 else 1.0,
		"damage": damage, "color": Color(1.0, 0.22, 0.09),
	}
	var arc: SlashArcVfx = SlashArcVfx.new()
	arc.build(arc_step)
	effects.add_child(arc)
	arc.global_position = global_position + Vector3.UP * 1.38
	arc.rotation.y = rotation.y


func _crash_into_pillar(contact: Vector3, normal: Vector3) -> void:
	_cleave = 0
	_enter_stun(1.1, Vector3(normal.x, 0.0, normal.z) * 4.4)
	ImpactVfx.spawn_pillar_dust(effects, contact + Vector3.UP * 0.58)
	ImpactVfx.spawn_hit_sparks(effects, contact + Vector3.UP * 0.90, normal, GOLD, true)
	SfxSynth.play_hit(true, false)
	HitstopManager.trigger_hitstop(0.06)
	camera_rig.add_shake(0.30, 0.29, normal)
	_add_posture(25.0)
	_emit_stats()


func _enter_stun(duration: float, recoil: Vector3) -> void:
	_enter_state(State.PARRIED_STUN, duration)
	_movement = Vector3.ZERO
	_knockback = recoil
	_hit_flash = 0.86
	_animation.stop(true)
	_animation.play_section(&"hurt_down", 0.02, 0.45, 0.025, 1.28)


func _prepare_reverse_cleave() -> void:
	_cleave = 2
	_enter_state(State.DOUBLE_CLEAVE, 0.34)
	_locomotion(&"idle")


func _recover(duration: float) -> void:
	_cleave = 0
	_enter_state(State.RECOVER, duration)
	_locomotion(&"idle")


func _add_posture(amount: float) -> void:
	if _state == State.POSTURE_BROKEN:
		return
	posture = clampf(posture + amount, 0.0, MAX_POSTURE)
	_posture_cooldown = 4.1
	if posture < MAX_POSTURE:
		return
	_cleave = 0
	_enter_state(State.POSTURE_BROKEN, 2.4)
	_movement = Vector3.ZERO
	_hit_flash = 1.0
	_animation.stop(true)
	_animation.play(&"hurt_down", 0.03)
	posture_broken.emit()
	SfxSynth.play_posture_break()
	HitstopManager.screen_flash_requested.emit(GOLD, 0.5, 0.36)
	ImpactVfx.spawn_parry_burst(effects, global_position + Vector3.UP * 0.82)
	ImpactVfx.spawn_floating_text(effects, global_position + Vector3.UP * 2.57, "架势击破", GOLD, 1.18)
	camera_rig.add_shake(0.35, 0.34)
	camera_rig.pulse_fov(-3.1, 0.36)


func _update_posture(delta: float) -> void:
	_posture_cooldown = maxf(0.0, _posture_cooldown - delta)
	if _posture_cooldown <= 0.0 and posture > 0.0 and (_state == State.STALK or _state == State.RECOVER):
		posture = maxf(0.0, posture - delta * 8.0)
		_emit_stats()


func _enter_state(next: State, duration: float = 0.0) -> void:
	var previous: State = _state
	_state = next
	_elapsed = 0.0
	_duration = duration
	_anim_clock = 0.0
	_anim_sample = -1.0
	_lantern_dormant = false
	_animation.speed_scale = 1.0
	_warned = false
	# Keep warnings already delivered in the windup when the charge starts.
	if next != State.STRIKE_LUNGE:
		_player_warned = false
		_ally_warned = false
	_second_ping = false
	_telegraph.hide()
	if next == State.BLACKOUT_PROWL or previous == State.BLACKOUT_PROWL:
		var shell: bool = (_phase >= 2 or next == State.BLACKOUT_PROWL) and not _paradox_exposed
		if shell != _rule_shell_active:
			_rule_shell_active = shell
			_emit_rule_state()
	if previous == State.MIMIC_BROADCAST and next != previous:
		_radio_light.light_energy = 0.0
		broadcast_changed.emit(false, "", "")
	if previous == State.BLACKOUT_PROWL and next != previous:
		_lantern.light_color = LANTERN_RED
		blackout_changed.emit(false, 0.0)


func _show_telegraph(lunge: bool) -> void:
	var execution: bool = _state == State.TELEGRAPH_EXECUTE or _state == State.PURGE_EXECUTION
	var radius: float = EXECUTE_RANGE if execution else SWEEP_RANGE
	if _state == State.SHADOW_BACKSTAB_WINDUP:
		radius = BACKSTAB_RANGE
	radius += 0.035
	_telegraph_mesh.size = Vector2(LUNGE_HALF_WIDTH * 2.0, LUNGE_LENGTH) if lunge else Vector2.ONE * radius * 2.0
	_telegraph_mesh.center_offset = Vector3.BACK * LUNGE_LENGTH * 0.5 if lunge else Vector3.ZERO
	_telegraph.position = Vector3.UP * 0.05
	_telegraph.global_rotation = Vector3(0.0, atan2(_lock_dir.x, _lock_dir.z), 0.0)
	_telegraph_material.set_shader_parameter(&"u_mode", 1 if lunge else 0)
	_telegraph_material.set_shader_parameter(&"u_half_angle_rad", deg_to_rad(EXECUTE_HALF_ANGLE if execution else SWEEP_HALF_ANGLE))
	_telegraph_material.set_shader_parameter(&"u_base_color", Color(1.0, 0.075, 0.17) if execution else Color(0.98, 0.18, 0.085))
	_telegraph_material.set_shader_parameter(&"u_flash_color", Color(1.0, 0.93, 0.64) if execution else Color(1.0, 0.82, 0.39))
	_paint_telegraph(0.0, 0.0)
	_telegraph.show()


func _paint_telegraph(fill: float, flash: float) -> void:
	_telegraph_material.set_shader_parameter(&"u_fill", fill)
	_telegraph_material.set_shader_parameter(&"u_parry_flash", flash)


func _build_telegraph() -> void:
	_telegraph_material = ShaderMaterial.new()
	_telegraph_material.shader = TELEGRAPH_SHADER
	_telegraph_mesh = PlaneMesh.new()
	_telegraph = MeshInstance3D.new()
	_telegraph.mesh = _telegraph_mesh
	_telegraph.material_override = _telegraph_material
	_telegraph.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_telegraph.hide()
	add_child(_telegraph)


func _face(direction: Vector3, blend: float) -> void:
	rotation.y = CombatMath.angle_lerp_rad(rotation.y, atan2(direction.x, direction.z), blend)


func _locomotion(clip: StringName) -> void:
	if _animation.assigned_animation != clip or not _animation.is_playing():
		_anim_clock = 0.0
		_anim_sample = -1.0
		if _uncanny_gait_active():
			_animation.play(clip, 0.0)
		else:
			_animation.play(clip, 0.14, 0.93)


func _emit_stats() -> void:
	stats_changed.emit(hp, MAX_HP, posture, MAX_POSTURE, _state == State.POSTURE_BROKEN)
