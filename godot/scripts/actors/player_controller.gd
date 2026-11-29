class_name PlayerController
extends CharacterBody3D

signal stats_changed(hp: float, max_hp: float, stamina: float, max_stamina: float, streak: int)
signal parry_succeeded
signal seal_cooldown_changed(remaining: float, max_cd: float)
signal died

enum State { MOVE, ATTACK, DODGE, PARRY, SEAL_CAST, HURT, DEAD }

const PRESENTATION = preload("res://scripts/actors/actor_presentation.gd")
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
const SEAL_COOLDOWN: float = 6.5
const SEAL_COST: float = 18.0
const SEAL_DURATION: float = 0.34
const SEAL_IFRAMES: float = 0.18
const SEAL_RADIUS: float = 4.60

var camera_rig: TacticalCamera
var effects: Node3D
var ally: AllyLuJinAI
var resolve_strike: Callable
var resolve_seal_cast: Callable
var can_rescue_with_seal: Callable
var hp: float = MAX_HP
var stamina: float = MAX_STAMINA
var parry_streak: int = 0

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
var _seal_until: float = -1.0
var _seal_remaining: float = 0.0
var _move_velocity: Vector3 = Vector3.ZERO
var _knockback: Vector3 = Vector3.ZERO
var _action_dir: Vector3 = Vector3.BACK
var _vertical_velocity: float = 0.0
var _hit_flash: float = 0.0
var _animation: AnimationPlayer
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
	var socket: BoneAttachment3D = PRESENTATION.attach_socket(skeleton, "RightHandSocket")
	var pack: Node3D = WEAPONS_MODEL.instantiate() as Node3D
	var sword: MeshInstance3D = pack.get_node("weapon_sword") as MeshInstance3D
	pack.remove_child(sword)
	sword.owner = null
	socket.add_child(sword)
	sword.transform = Transform3D.IDENTITY
	pack.free()
	var blade_light: OmniLight3D = OmniLight3D.new()
	blade_light.position.z = 0.64
	blade_light.light_color = CYAN
	blade_light.light_energy = 0.70
	blade_light.omni_range = 2.05
	socket.add_child(blade_light)

	_build_reticle()
	_animation.play(&"idle")


func reset_actor(spawn_pos: Vector3) -> void:
	global_position = spawn_pos
	rotation.y = PI
	reset_physics_interpolation()
	hp = MAX_HP
	stamina = MAX_STAMINA
	parry_streak = 0
	_clock = 0.0
	_attack_until = -1.0
	_dodge_until = -1.0
	_parry_until = -1.0
	_seal_until = -1.0
	_seal_remaining = 0.0
	seal_cooldown_changed.emit(0.0, SEAL_COOLDOWN)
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
	if _state == State.DEAD or not is_physics_processing():
		return
	if event.is_action_pressed(&"attack"):
		_attack_until = _clock + INPUT_WINDOW
	if event.is_action_pressed(&"dodge"):
		_dodge_until = _clock + INPUT_WINDOW
	if event.is_action_pressed(&"parry"):
		_parry_until = _clock + INPUT_WINDOW
	if event.is_action_pressed(&"rescue_skill"):
		_seal_until = _clock + INPUT_WINDOW


func _process(delta: float) -> void:
	_hit_flash = move_toward(_hit_flash, 0.0, delta * 5.1)
	_rim.set_shader_parameter(&"u_hit_flash", _hit_flash)


func _physics_process(delta: float) -> void:
	_clock += delta
	if _seal_remaining > 0.0:
		_seal_remaining = maxf(0.0, _seal_remaining - delta)
		seal_cooldown_changed.emit(_seal_remaining, SEAL_COOLDOWN)
	var movement: Vector3 = _movement_input()
	var aim: Vector3 = _update_aim()
	_finish_elapsed_action()
	_consume_buffer(movement, aim)
	var previous_elapsed: float = _elapsed
	_elapsed += delta
	_regen_stamina(delta)

	match _state:
		State.MOVE:
			var accel: float = 42.0 if not movement.is_zero_approx() else 36.0
			_move_velocity = _move_velocity.move_toward(movement * SPEED, accel * delta)
			if not movement.is_zero_approx():
				_face(movement, 1.0 - exp(-delta * 22.0))
			_locomotion(&"run" if _move_velocity.length_squared() > 0.48 else &"idle")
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
	velocity = _move_velocity + _knockback + separation + Vector3.UP * _vertical_velocity
	move_and_slide()

	if _state == State.ATTACK:
		_update_swing(previous_elapsed)


func receive_boss_attack(damage: float, attacker_pos: Vector3, heavy: bool) -> String:
	if _state == State.DEAD or not is_physics_processing():
		return "ignored"
	if _state == State.SEAL_CAST and _elapsed <= SEAL_IFRAMES:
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
			parry_succeeded.emit()
			HitstopManager.trigger_parry_slowmo()
			ImpactVfx.spawn_parry_burst(effects, global_position + Vector3.UP * 1.12 - recoil * 0.70)
			ImpactVfx.spawn_floating_text(effects, global_position + Vector3.UP * 2.10, "精准弹反", GOLD)
			SfxSynth.play_parry_perfect()
			camera_rig.add_shake(0.30, 0.36, recoil)
			camera_rig.pulse_fov(-3.5, 0.39)
			return "perfect_parry"
		var guard_cost: float = 23.0 if heavy else 16.0
		if window != "miss" and stamina >= guard_cost:
			_spend_stamina(guard_cost)
			_knockback = recoil * 2.1
			_apply_damage(damage * 0.25)
			SfxSynth.play_guard_block()
			HitstopManager.trigger_hitstop(0.026)
			ImpactVfx.spawn_hit_sparks(effects, global_position + Vector3.UP * 1.05, -recoil, GOLD, false)
			camera_rig.add_shake(0.12, 0.20, recoil)
			return "guarded"

	parry_streak = 0
	_hit_flash = 1.0
	_knockback = recoil * (7.8 if heavy else 5.0)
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
			if _elapsed >= SEAL_DURATION:
				_set_state(State.MOVE)
		State.HURT:
			if _elapsed >= 0.30:
				_set_state(State.MOVE)


func _consume_buffer(movement: Vector3, aim: Vector3) -> void:
	var attack_cancel: bool = false
	var recovery_cancel: bool = false
	if _state == State.ATTACK:
		var step: Dictionary = CombatMath.COMBO_STEPS[_combo_index]
		attack_cancel = _elapsed >= float(step["cancel_at"])
		recovery_cancel = _elapsed >= float(step["windup"]) + float(step["active"])
	if _state == State.MOVE or recovery_cancel:
		if _parry_until >= _clock:
			_parry_until = -1.0
			_start_parry(aim)
			return
		if _dodge_until >= _clock and stamina >= 25.0:
			_dodge_until = -1.0
			_start_dodge(movement if not movement.is_zero_approx() else aim)
			return
		if _seal_until >= _clock and _seal_remaining <= 0.0 and resolve_seal_cast.is_valid():
			var free_cast: bool = can_rescue_with_seal.is_valid() and bool(can_rescue_with_seal.call(global_position))
			if free_cast or stamina >= SEAL_COST:
				_seal_until = -1.0
				_start_seal(aim, free_cast)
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


func _start_seal(aim: Vector3, free_cast: bool) -> void:
	_set_state(State.SEAL_CAST)
	_face(aim, 1.0)
	_move_velocity *= 0.2
	_seal_remaining = SEAL_COOLDOWN
	seal_cooldown_changed.emit(_seal_remaining, SEAL_COOLDOWN)
	if not free_cast:
		_spend_stamina(SEAL_COST)
	var clip: Animation = _animation.get_animation(&"occult_cast")
	_animation.stop(true)
	_animation.play(&"occult_cast", 0.035, clip.length / SEAL_DURATION)
	var ally_pos: Vector3 = ally.global_position if is_instance_valid(ally) else Vector3.INF
	var boss: Node3D = camera_rig.boss
	var boss_pos: Vector3 = Vector3.INF
	if is_instance_valid(boss):
		var boss_in_range: bool = CombatMath.is_in_radius(global_position, boss.global_position, SEAL_RADIUS)
		# Rescue interception also needs the boss's direction when it is beyond hit range.
		if free_cast or boss_in_range:
			boss_pos = boss.global_position
	var burst: Tween = SwordArrayVfx.spawn_sword_seal_burst(effects, global_position, ally_pos, boss_pos, free_cast, aim)
	SfxSynth.play_sword_seal()
	get_tree().create_timer(0.18, false).timeout.connect(_seal_impact_feedback.bind(burst, aim, free_cast))
	resolve_seal_cast.call(global_position)


func _seal_impact_feedback(burst: Tween, aim: Vector3, rescuing: bool) -> void:
	if not burst.is_valid() or _seal_remaining <= 0.0 or _state == State.DEAD:
		return
	camera_rig.pulse_fov(-3.4 if rescuing else -2.5, 0.22)
	camera_rig.add_shake(0.24 if rescuing else 0.18, 0.18, aim)
	HitstopManager.trigger_hitstop(0.056 if rescuing else 0.042, 0.05)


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
	var hit: Dictionary = resolve_strike.call(step, global_position, _action_dir)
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
	hp = maxf(0.0, hp - amount)
	_emit_stats()
	if hp <= 0.0:
		_set_state(State.DEAD)
		velocity = Vector3.ZERO
		_reticle.hide()
		_animation.stop(true)
		_animation.play(&"hurt_down", 0.0)
		died.emit()


func _movement_input() -> Vector3:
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
