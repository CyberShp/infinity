class_name BossInspectorAI
extends CharacterBody3D

signal stats_changed(hp: float, max_hp: float, posture: float, max_posture: float, broken: bool)
signal posture_broken
signal defeated

enum State {
	STALK, TELEGRAPH_SWEEP, STRIKE_SWEEP, TELEGRAPH_LUNGE, STRIKE_LUNGE,
	TELEGRAPH_EXECUTE, STRIKE_EXECUTE, DOUBLE_CLEAVE, RECOVER, PARRIED_STUN, POSTURE_BROKEN, DEAD,
}

const PRESENTATION = preload("res://scripts/actors/actor_presentation.gd")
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

var player: PlayerController
var ally: AllyLuJinAI
var effects: Node3D
var camera_rig: TacticalCamera
var hp: float = MAX_HP
var posture: float = 0.0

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

var _animation: AnimationPlayer
var _rim: ShaderMaterial
var _lantern: OmniLight3D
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
	_lantern.light_color = Color(1.0, 0.29, 0.14)
	_lantern.light_energy = 3.2
	_lantern.omni_range = 6.0
	_lantern.omni_attenuation = 1.45
	socket.add_child(_lantern)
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
	_seal_vfx_token += 1
	_vertical_velocity = 0.0
	_movement = Vector3.ZERO
	_knockback = Vector3.ZERO
	velocity = Vector3.ZERO
	_enter_state(State.STALK, 0.42)
	_animation.stop(true)
	_animation.play(&"idle", 0.0)
	_animation.advance(0.0)
	set_physics_process(true)
	_emit_stats()


func _process(delta: float) -> void:
	_visual_clock += delta
	_hit_flash = move_toward(_hit_flash, 0.0, delta * 5.7)
	_rim.set_shader_parameter(&"u_hit_flash", _hit_flash)
	var stagger: float = 0.0
	if _state == State.POSTURE_BROKEN:
		stagger = 1.0
	elif _state == State.PARRIED_STUN:
		stagger = 0.67
	_rim.set_shader_parameter(&"u_stagger_glow", stagger)
	var flicker: float = sin(_visual_clock * 10.1) * 0.32 + sin(_visual_clock * 23.4) * 0.16
	_lantern.light_energy = (1.30 if _state == State.DEAD else 3.20) + flicker


func _physics_process(delta: float) -> void:
	_elapsed += delta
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


func receive_sword_seal(origin: Vector3) -> void:
	if _state == State.DEAD or not CombatMath.is_in_radius(origin, global_position, PlayerController.SEAL_RADIUS):
		return
	var away: Vector3 = global_position - origin
	away.y = 0.0
	away = away.normalized() if not away.is_zero_approx() else -global_basis.z
	var hit: Dictionary = take_hit(24.0, 28.0, Vector3.ZERO, true)
	_player_threat += float(hit["damage"])
	if _state == State.POSTURE_BROKEN:
		_knockback += away * 5.8
	elif _state != State.DEAD:
		_cleave = 0
		_counter_vulnerable = false
		_enter_stun(0.74, away * 6.4)
	var pos: Vector3 = hit["position"]
	var dealt_text: String = str(hit["damage"])
	var token: int = _seal_vfx_token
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
	var dealt: int = CombatMath.compute_damage(damage, broken, _counter_vulnerable)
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
		_counter_vulnerable = false
		velocity = Vector3.ZERO
		_animation.stop(true)
		_animation.play(&"hurt_down", 0.0)
		_emit_stats()
		defeated.emit()
	else:
		_add_posture(posture_damage)
		_emit_stats()
	return {"damage": dealt, "critical": critical, "position": hit_pos}


func apply_parried_recoil(from_pos: Vector3) -> void:
	if _state == State.DEAD or _state == State.POSTURE_BROKEN:
		return
	_counter_vulnerable = true
	var away: Vector3 = global_position - from_pos
	away.y = 0.0
	_enter_stun(1.35, away.normalized() * 5.1)
	_add_posture(38.0)
	_emit_stats()


func force_visual_state_for_capture(mode: String) -> void:
	set_physics_process(false)
	set_process(false)
	_lantern.light_energy = 3.2
	_telegraph.hide()
	_hit_flash = 0.0
	_rim.set_shader_parameter(&"u_hit_flash", 0.0)
	_rim.set_shader_parameter(&"u_stagger_glow", 0.0)
	if mode == "clash":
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


func _stalk(delta: float) -> Vector3:
	if ally.is_critical():
		return _pursue_execution()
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
		_deliver_player_strike(36.0 if _cleave == 2 else 26.0, _cleave == 2)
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
		_deliver_player_strike(30.0, true)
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


func _deliver_player_strike(damage: float, heavy: bool) -> void:
	_strike_delivered = true
	var result: String = player.receive_boss_attack(damage, global_position, heavy)
	if result == "perfect_parry":
		apply_parried_recoil(player.global_position)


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
			_add_posture(50.0)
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
	_state = next
	_elapsed = 0.0
	_duration = duration
	_warned = false
	# Keep warnings already delivered in the windup when the charge starts.
	if next != State.STRIKE_LUNGE:
		_player_warned = false
		_ally_warned = false
	_second_ping = false
	_telegraph.hide()


func _show_telegraph(lunge: bool) -> void:
	var execution: bool = _state == State.TELEGRAPH_EXECUTE
	var radius: float = (EXECUTE_RANGE if execution else SWEEP_RANGE) + 0.035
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
	if _animation.current_animation != clip:
		_animation.play(clip, 0.14, 0.93)


func _emit_stats() -> void:
	stats_changed.emit(hp, MAX_HP, posture, MAX_POSTURE, _state == State.POSTURE_BROKEN)
