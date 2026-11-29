class_name AllyLuJinAI
extends CharacterBody3D

signal entered_critical(teammate: AllyLuJinAI)
signal incapacitated
signal rescued(from_parry: bool)
signal stats_changed(hp: float, max_hp: float, state_name: StringName, bleedout_ratio: float, rage_active: bool)

enum State { FLANK_CHASE, ATTACK, EVADE, HURT, CRITICAL_DOWNED, INCAPACITATED }

const PRESENTATION = preload("res://scripts/actors/actor_presentation.gd")
const MODEL: PackedScene = preload("res://assets/models/player_male_48h.glb")
const WEAPONS: PackedScene = preload("res://assets/models/weapons_pack.glb")
const AMBER: Color = Color(1.0, 0.52, 0.16)
const GOLD: Color = Color(1.0, 0.79, 0.31)
const CRIMSON: Color = Color(1.0, 0.12, 0.15)
const MAX_HP: float = 135.0
const CRITICAL_BLEEDOUT_SEC: float = 14.0
const RAGE_DURATION: float = 6.0
const BODY_RADIUS: float = 0.43
const SPEED: float = 5.6
const EVADE_COOLDOWN: float = 4.8

var player: Node3D
var boss: Node3D
var effects: Node3D
var resolve_strike: Callable
var hp: float = MAX_HP

var _state: State = State.FLANK_CHASE
var _elapsed: float = 0.0
var _bleedout: float = 0.0
var _rage: float = 0.0
var _evade_left: float = 0.0
var _attack_left: float = 0.0
var _next_image: float = 0.0
var _second_swing: bool = false
var _rage_swing: bool = false
var _swing_done: bool = false
var _vertical_velocity: float = 0.0
var _movement: Vector3 = Vector3.ZERO
var _recoil: Vector3 = Vector3.ZERO
var _evade_dir: Vector3 = Vector3.ZERO
var _hit_flash: float = 0.0
var _callout_left: float = 0.0
var _animation: AnimationPlayer
var _rim: ShaderMaterial
var _blade_light: OmniLight3D
var _callout: Label3D
var _ring: MeshInstance3D
var _ring_material: StandardMaterial3D


func _ready() -> void:
	collision_layer = 8
	collision_mask = 1 | 4
	PRESENTATION.add_capsule(self, BODY_RADIUS, 1.72)
	var model: Node3D = MODEL.instantiate() as Node3D
	add_child(model)
	_animation = model.get_node("AnimationPlayer") as AnimationPlayer
	PRESENTATION.prepare_animation(_animation)
	_rim = PRESENTATION.apply_rim(model, Color(1.0, 0.56, 0.20), 0.18)
	var skeleton: Skeleton3D = model.get_node("Player/Skeleton3D") as Skeleton3D
	var socket: BoneAttachment3D = PRESENTATION.attach_socket(skeleton, "RightHandSocket")
	var pack: Node3D = WEAPONS.instantiate() as Node3D
	var sword: MeshInstance3D = pack.get_node("weapon_tactical") as MeshInstance3D
	pack.remove_child(sword)
	sword.owner = null
	socket.add_child(sword)
	sword.transform = Transform3D.IDENTITY
	pack.free()
	_blade_light = OmniLight3D.new()
	_blade_light.position.z = 0.43
	_blade_light.light_color = AMBER
	_blade_light.light_energy = 0.85
	_blade_light.omni_range = 2.25
	socket.add_child(_blade_light)
	_build_indicators()
	_animation.play(&"idle")


func reset_actor(spawn_pos: Vector3) -> void:
	global_position = spawn_pos
	rotation.y = PI
	reset_physics_interpolation()
	collision_layer = 8
	hp = MAX_HP
	_bleedout = 0.0
	_rage = 0.0
	_evade_left = 0.0
	_attack_left = 0.55
	_vertical_velocity = 0.0
	_movement = Vector3.ZERO
	_recoil = Vector3.ZERO
	velocity = Vector3.ZERO
	_hit_flash = 0.0
	_ring.hide()
	_set_state(State.FLANK_CHASE)
	_animation.stop(true)
	_animation.play(&"idle", 0.0)
	_animation.advance(0.0)
	_say("我从侧翼切入！", AMBER)
	set_physics_process(true)
	_emit_stats()


func is_critical() -> bool:
	return _state == State.CRITICAL_DOWNED


func can_fight() -> bool:
	return not is_critical() and _state != State.INCAPACITATED


func react_to_telegraph(attacker_pos: Vector3) -> void:
	if not can_fight() or _evade_left > 0.0 or _state == State.HURT:
		return
	var away: Vector3 = _horizontal(global_position - attacker_pos).normalized()
	var side: Vector3 = Vector3(away.z, 0.0, -away.x)
	if side.dot(global_position - player.global_position) < 0.0:
		side = -side
	var dash: Vector3 = (side + away * 0.55).normalized()
	if not PRESENTATION.has_clear_path(self, global_position, global_position + dash * 3.6):
		dash = (-side + away * 0.55).normalized()
	_evade_dir = dash
	_evade_left = EVADE_COOLDOWN
	_next_image = 0.0
	_set_state(State.EVADE)
	_animation.stop(true)
	_animation.play_section(&"dash", 0.03, 0.82, 0.035, 2.7)
	SfxSynth.play_dodge()


func receive_boss_attack(damage: float, attacker_pos: Vector3, heavy: bool) -> void:
	if not can_fight() or (_state == State.EVADE and _elapsed <= 0.24):
		return
	var away: Vector3 = _horizontal(global_position - attacker_pos).normalized()
	hp -= damage
	_hit_flash = 1.0
	if hp <= 28.0:
		_enter_critical()
	else:
		_recoil = away * (5.2 if heavy else 3.6)
		_set_state(State.HURT)
		_animation.stop(true)
		_animation.play_section(&"hurt_down", 0.0, 0.30, 0.04, 1.3)
		_emit_stats()
	ImpactVfx.spawn_hit_sparks(effects, global_position + Vector3.UP, away, CRIMSON, heavy)
	SfxSynth.play_player_hurt()


func receive_execution() -> void:
	if not is_critical():
		return
	hp = 0.0
	_bleedout = 0.0
	collision_layer = 0
	_ring.hide()
	_callout.hide()
	_set_state(State.INCAPACITATED)
	_animation.stop(true)
	_animation.play(&"hurt_down", 0.08)
	_emit_stats()
	incapacitated.emit()


func rescue(from_parry: bool) -> void:
	if not is_critical():
		return
	hp = MAX_HP * 0.62
	_bleedout = 0.0
	_rage = RAGE_DURATION
	_attack_left = 0.0
	_ring.hide()
	_set_state(State.FLANK_CHASE)
	_animation.play(&"run", 0.12)
	_say("谢了！一起劈了它！", GOLD)
	_emit_stats()
	rescued.emit(from_parry)


func _physics_process(delta: float) -> void:
	_elapsed += delta
	_evade_left = maxf(0.0, _evade_left - delta)
	_attack_left = maxf(0.0, _attack_left - delta)
	if _rage > 0.0:
		_rage = maxf(0.0, _rage - delta)
		if _rage <= 0.0:
			_emit_stats()
	if is_critical():
		_bleedout = maxf(0.0, _bleedout - delta)
		if _bleedout <= 0.0:
			receive_execution()
		else:
			_emit_stats()
		return
	if _state == State.INCAPACITATED:
		return

	var desired: Vector3 = Vector3.ZERO
	match _state:
		State.FLANK_CHASE:
			desired = _flank()
		State.ATTACK:
			_update_attack()
		State.EVADE:
			if _elapsed >= 0.32:
				_set_state(State.FLANK_CHASE)
			else:
				desired = _evade_dir * 11.6
				if _elapsed >= _next_image:
					ImpactVfx.spawn_dash_afterimage(effects, global_position, rotation.y, AMBER)
					_next_image += 0.058
		State.HURT:
			if _elapsed >= 0.26:
				_set_state(State.FLANK_CHASE)

	_movement = desired if _state == State.EVADE else _movement.move_toward(desired, 29.0 * delta)
	var push: Vector3 = PRESENTATION.teammate_separation(global_position, player.global_position, Vector3.LEFT)
	_recoil = CombatMath.step_knockback(_recoil, 23.0, delta)
	_vertical_velocity = -0.25 if is_on_floor() else _vertical_velocity - 24.0 * delta
	velocity = _movement + _recoil + push + Vector3.UP * _vertical_velocity
	move_and_slide()


func _process(delta: float) -> void:
	_hit_flash = move_toward(_hit_flash, 0.0, delta * 5.0)
	_rim.set_shader_parameter(&"u_hit_flash", _hit_flash)
	_rim.set_shader_parameter(&"u_stagger_glow", 0.85 if _rage > 0.0 else 0.0)
	_blade_light.light_energy = 2.55 if _rage > 0.0 else 0.85
	_blade_light.light_color = GOLD if _rage > 0.0 else AMBER
	if _callout_left > 0.0:
		_callout_left = maxf(0.0, _callout_left - delta)
		_callout.visible = _callout_left > 0.0
	if _ring.visible:
		var pulse: float = 0.5 + 0.5 * sin(_elapsed * 13.0)
		_ring_material.albedo_color = CRIMSON.lerp(GOLD, pulse * 0.55) * (1.1 + pulse * 0.9)
		_ring.scale = Vector3(1.0 + pulse * 0.12, 1.0, 1.0 + pulse * 0.12)


func force_visual_state_for_capture(mode: String) -> void:
	set_physics_process(false)
	set_process(false)
	_callout.hide()
	_ring.hide()
	_hit_flash = 0.0
	_rim.set_shader_parameter(&"u_hit_flash", 0.0)
	_rim.set_shader_parameter(&"u_stagger_glow", 0.0)
	_face(_horizontal(boss.global_position - global_position).normalized())
	if mode == "clash":
		PRESENTATION.hold_pose(_animation, &"slash_combo", 1.14)
		_spawn_slash(1, false).hold_for_capture(0.44)
	elif mode == "crisis":
		_enter_critical()
		_ring_material.albedo_color = Color(1.8, 0.24, 0.11)
	else:
		hp = MAX_HP
		_bleedout = 0.0
		_rage = 0.0
		_set_state(State.FLANK_CHASE)
		PRESENTATION.hold_pose(_animation, &"idle", 0.46)
		_emit_stats()


func _flank() -> Vector3:
	var offset: Vector3 = _horizontal(boss.global_position - global_position)
	var away_from_player: Vector3 = _horizontal(boss.global_position - player.global_position).normalized()
	var flank_pos: Vector3 = boss.global_position + away_from_player * 2.35
	var direct: Vector3 = offset.normalized()
	var facing_away_from_player: bool = direct.dot(away_from_player) < -0.1
	var close: bool = offset.length() <= (3.15 if _rage > 0.0 else 2.72)
	var path_to_boss: bool = PRESENTATION.has_clear_path(self, global_position, boss.global_position)
	if _attack_left <= 0.0 and close and path_to_boss and (facing_away_from_player or _rage > 0.0):
		_start_attack(false)
		return Vector3.ZERO
	if close and path_to_boss and (facing_away_from_player or _rage > 0.0):
		_face(direct)
		_locomotion(&"idle")
		return Vector3.ZERO

	var flank_offset: Vector3 = _horizontal(flank_pos - global_position)
	var heading: Vector3 = flank_offset.normalized()
	if _rage > 0.0 or offset.length() > 6.0 or flank_offset.length_squared() < 0.36:
		heading = direct
	elif not facing_away_from_player and offset.length_squared() < 13.0:
		# Travel around the Inspector rather than crossing his collision capsule.
		var tangent: Vector3 = Vector3(direct.z, 0.0, -direct.x)
		if tangent.dot(away_from_player) < -0.05:
			tangent = -tangent
		heading = (tangent + direct * clampf((offset.length() - 2.4) * 0.65, -0.9, 0.8)).normalized()
	heading = PRESENTATION.steer_around_wall(self, heading)
	_face(heading)
	_locomotion(&"run")
	return heading * SPEED * (1.35 if _rage > 0.0 else 1.0)


func _start_attack(second_swing: bool) -> void:
	_set_state(State.ATTACK)
	_second_swing = second_swing
	_rage_swing = _rage > 0.0
	_swing_done = false
	_face(_horizontal(boss.global_position - global_position).normalized())
	var start: float = 1.72 if _rage_swing else (0.85 if second_swing else 0.12)
	var length: float = 0.79 if _rage_swing else 0.64
	_animation.stop(true)
	_animation.play_section(&"slash_combo", start, start + length, 0.05, 2.15)


func _update_attack() -> void:
	if not _swing_done and _elapsed >= (0.16 if _rage_swing else 0.11):
		_swing_done = true
		var index: int = 1 if _second_swing else 0
		var step_index: int = 2 if _rage_swing else index
		_spawn_slash(index, _rage_swing)
		SfxSynth.play_slash(step_index)
		var step: Dictionary = CombatMath.COMBO_STEPS[step_index].duplicate()
		step["damage"] = 36 if _rage_swing else (24 if _second_swing else 16)
		step["posture"] = 22 if _rage_swing else (14 if _second_swing else 8)
		step["range"] = 3.30 if _rage_swing else 2.78
		step["knockback"] = 4.8 if _rage_swing else 2.2
		var hit: Dictionary = resolve_strike.call(step, global_position, global_basis.z)
		if not hit.is_empty():
			var hit_pos: Vector3 = hit["position"]
			ImpactVfx.spawn_hit_sparks(effects, hit_pos, global_basis.z, AMBER, _rage_swing)
			SfxSynth.play_hit(_rage_swing, bool(hit["critical"]))
	if _elapsed >= 0.33:
		if not _second_swing and not _rage_swing:
			_start_attack(true)
		else:
			_attack_left = 0.49 if _rage > 0.0 else 1.05
			_set_state(State.FLANK_CHASE)


func _spawn_slash(index: int, blazing: bool) -> SlashArcVfx:
	var step: Dictionary = CombatMath.COMBO_STEPS[2 if blazing else index].duplicate()
	step["color"] = GOLD if blazing else AMBER
	step["damage"] = 36 if blazing else (24 if index == 1 else 16)
	step["range"] = 3.30 if blazing else 2.78
	var arc: SlashArcVfx = SlashArcVfx.new()
	arc.build(step)
	effects.add_child(arc)
	arc.global_position = global_position + Vector3.UP * 0.96
	arc.rotation.y = rotation.y
	return arc


func _enter_critical() -> void:
	hp = 24.0
	_bleedout = CRITICAL_BLEEDOUT_SEC
	_rage = 0.0
	_movement = Vector3.ZERO
	_recoil = Vector3.ZERO
	velocity = Vector3.ZERO
	_set_state(State.CRITICAL_DOWNED)
	PRESENTATION.hold_pose(_animation, &"hurt_down", 0.46)
	_ring.show()
	_say("顶不住了！快打断他！", Color(1.0, 0.42, 0.32))
	_emit_stats()
	entered_critical.emit(self)


func _build_indicators() -> void:
	_callout = Label3D.new()
	_callout.position.y = 2.0
	_callout.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_callout.no_depth_test = true
	_callout.font_size = 50
	_callout.outline_size = 9
	_callout.pixel_size = 0.0046
	_callout.hide()
	add_child(_callout)
	var ring: TorusMesh = TorusMesh.new()
	ring.inner_radius = 0.76
	ring.outer_radius = 0.86
	ring.rings = 40
	ring.ring_segments = 8
	_ring_material = StandardMaterial3D.new()
	_ring_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ring_material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_ring = MeshInstance3D.new()
	_ring.mesh = ring
	_ring.material_override = _ring_material
	_ring.position.y = 0.04
	_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_ring.hide()
	add_child(_ring)


func _say(message: String, tint: Color) -> void:
	_callout.text = message
	_callout.modulate = tint
	_callout.show()
	_callout_left = 2.2


func _face(direction: Vector3) -> void:
	if not direction.is_zero_approx():
		rotation.y = atan2(direction.x, direction.z)


func _locomotion(clip: StringName) -> void:
	if _animation.current_animation != clip:
		_animation.play(clip, 0.12, 1.2 if _rage > 0.0 else 1.0)


func _set_state(next: State) -> void:
	_state = next
	_elapsed = 0.0


func _emit_stats() -> void:
	stats_changed.emit(hp, MAX_HP, StringName(State.keys()[_state]), _bleedout / CRITICAL_BLEEDOUT_SEC, _rage > 0.0)


static func _horizontal(vector: Vector3) -> Vector3:
	return Vector3(vector.x, 0.0, vector.z)
