extends CharacterBody2D

signal stats_changed
signal broadcast_changed(message: String)
signal encounter_changed(active: bool)
signal strike_requested(origin: Vector2, direction: Vector2, lunge: bool, reach: float)
signal defeated

const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const ActorRig = preload("res://scripts/pixel_2d/pixel_actor_rig.gd")
const Arena = preload("res://scripts/pixel_2d/pixel_station_arena.gd")
const Effects = preload("res://scripts/pixel_2d/pixel_vfx.gd")
const MathRules = preload("res://scripts/combat/combat_math.gd")
const SIGHT_RANGE := 172.0
const POST_RADIUS := 360.0
const MAX_HP := 405
const MAX_POSTURE := 100.0
const CLEAVE_REACH := 51.0
const LUNGE_REACH := 108.0
const CLEAVE_ANGLE := 68.0
const LUNGE_HALF_WIDTH := 14.0
const WINDUP := 0.68

var hp: int = MAX_HP
var posture: float = 0.0
var stagger_left: float = 0.0
var broken: bool = false
var rig: ActorRig
var player: Node2D
var ally: Node2D
var ally_available: bool = false
var player_exposed: bool = false
var engaged: bool = false
var facing := Vector2.LEFT
var _post: Vector2
var _guards_station: bool
var _effects: Effects
var _arena: Arena
var _state: String = "stalk"
var _left: float = 0.88
var _attack_count: int = 0
var _lunge: bool = false
var _origin: Vector2
var _knockback := Vector2.ZERO
var _flash_left: float = 0.0
var _posture_hold: float = 0.0


func setup(assets: Assets, effects: Effects, arena: Arena) -> void:
	_effects = effects
	_arena = arena
	_post = global_position
	_guards_station = arena.is_in_group(&"station_journey")
	engaged = not _guards_station
	collision_layer = 2
	collision_mask = 1
	var feet := CollisionShape2D.new()
	var shape := CircleShape2D.new()
	shape.radius = 9.0
	feet.shape = shape
	add_child(feet)
	rig = ActorRig.new()
	add_child(rig)
	rig.setup(assets, "inspector", "boss_lantern", "boss_shears")
	rig.pose(facing, "idle", 0.0)


func _physics_process(delta: float) -> void:
	if hp == 0 or player == null:
		return
	if _guards_station:
		if _post.distance_to(player.global_position) > POST_RADIUS:
			_set_engaged(false)
		elif global_position.distance_to(player.global_position) <= SIGHT_RANGE:
			_set_engaged(true)
	_flash_left = maxf(_flash_left - delta, 0.0)
	rig.flash(_flash_left * 9.0)
	var previous_posture: float = posture
	_posture_hold = maxf(_posture_hold - delta, 0.0)
	if _posture_hold <= 0.0 and not broken:
		posture = maxf(posture - 13.0 * delta, 0.0)
	if not is_equal_approx(previous_posture, posture):
		stats_changed.emit()

	var pose_state: String = "idle"
	var swing: float = 0.0
	velocity = Vector2.ZERO
	if stagger_left > 0.0:
		stagger_left = maxf(stagger_left - delta, 0.0)
		pose_state = "hurt"
		if stagger_left <= 0.0:
			if broken:
				broken = false
				posture = 0.0
				stats_changed.emit()
			broadcast_changed.emit("")
	elif not engaged:
		if global_position.distance_to(_post) > 2.0:
			facing = _arena.approach(self, _post)
			velocity = facing * 68.0
			pose_state = "walk"
	else:
		_left -= delta
		match _state:
			"stalk":
				var target: Node2D = _pick_target()
				var offset: Vector2 = target.global_position - global_position
				if offset.length_squared() > 4.0:
					facing = offset.normalized()
				if _left <= 0.0 and offset.length() <= (102.0 if _next_lunge() else 48.0):
					_begin_telegraph()
				elif offset.length() > 27.0:
					velocity = _stalk_velocity(offset)
					pose_state = "walk"
			"telegraph":
				pose_state = "attack"
				_effects.set_telegraph(_origin, facing, _lunge, clampf(1.0 - _left / WINDUP, 0.0, 1.0))
				if _left <= 0.0:
					_effects.set_telegraph(_origin, facing, _lunge, -1.0)
					if _lunge:
						_state = "lunge"
						_left = 0.25
					else:
						_release(CLEAVE_REACH)
			"lunge":
				pose_state = "attack"
				swing = 0.86
				velocity = facing * 320.0
				if _left <= 0.0:
					_release(minf(LUNGE_REACH, _origin.distance_to(global_position) + 26.0))
			"recover":
				pose_state = "attack" if _left > 0.42 else "idle"
				swing = 1.0
				if _left <= 0.0:
					_state = "stalk"
					_left = 0.22
					broadcast_changed.emit("")

	velocity += _knockback
	var slowed: Vector3 = MathRules.step_knockback(Arena.combat_vector(_knockback), 960.0, delta)
	_knockback = Vector2(slowed.x, slowed.z)
	var collided: bool = move_and_slide()
	global_position = _arena.restrict_feet(global_position)
	if collided and _state == "lunge" and get_real_velocity().dot(facing) < 100.0:
		_release(minf(LUNGE_REACH, _origin.distance_to(global_position) + 16.0))
	rig.pose(facing, pose_state, delta, swing)


func _stalk_velocity(offset: Vector2) -> Vector2:
	var direction: Vector2 = _arena.approach(self, global_position + offset)
	return direction * (65.0 if player_exposed else 49.0)


func _set_engaged(active: bool) -> void:
	if engaged == active:
		return
	engaged = active
	_state = "stalk"
	_left = 0.70
	if not active:
		_effects.set_telegraph(global_position, facing, false, -1.0)
		broadcast_changed.emit("")
	encounter_changed.emit(active)


func _pick_target() -> Node2D:
	if ally_available and not player_exposed:
		var ally_gap: float = global_position.distance_to(ally.global_position)
		var player_gap: float = global_position.distance_to(player.global_position)
		if ally_gap < 40.0 and (ally_gap + 12.0 < player_gap or _attack_count % 4 == 3):
			return ally
	return player


func _next_lunge() -> bool:
	return _attack_count % 2 == 1


func _begin_telegraph() -> void:
	_origin = global_position
	_lunge = _next_lunge()
	_attack_count += 1
	_state = "telegraph"
	_left = WINDUP
	_effects.set_telegraph(_origin, facing, _lunge, 0.0)
	broadcast_changed.emit("紧急广播  /  越过黄线将优先锁定" if player_exposed else (
		"紧急广播  /  检票员开始冲刺检票" if _lunge else "紧急广播  /  剪刃落下前按 K 招架"))


func _release(reach: float) -> void:
	_left = 0.62
	_state = "recover"
	_effects.animate("shear_cleave", rig.hand_position("left") + facing * 16.0, facing.angle(), 1.55)
	strike_requested.emit(_origin, facing, _lunge, reach)


func parry_recoil(direction: Vector2) -> void:
	interrupt(0.84)
	_knockback = direction.normalized() * 225.0
	receive_hit(0.0, 37.0, Vector2.ZERO, false)
	if not broken:
		broadcast_changed.emit("完美招架  /  检票员后仰，反击伤害提高")


func interrupt(duration: float) -> void:
	stagger_left = maxf(stagger_left, duration)
	_state = "stalk"
	_left = 0.38
	_effects.set_telegraph(global_position, facing, false, -1.0)


func receive_hit(base_damage: float, posture_damage: float, impulse: Vector2, counter: bool = false) -> void:
	if hp == 0:
		return
	if _guards_station and player != null and _post.distance_to(player.global_position) <= POST_RADIUS:
		_set_engaged(true)
	var damage: int = MathRules.compute_damage(base_damage, broken, counter)
	hp = maxi(0, hp - damage)
	_posture_hold = 2.4
	_flash_left = 0.095
	_knockback += impulse
	if not broken:
		posture = minf(MAX_POSTURE, posture + posture_damage)
		if posture >= MAX_POSTURE:
			broken = true
			interrupt(2.25)
			broadcast_changed.emit("架势崩解  /  抓住破绽，伤害翻倍")
	if damage > 0:
		_effects.callout(global_position + Vector2(1, -55), str(damage), Effects.AMBER if counter or broken else Effects.CYAN)
	stats_changed.emit()
	if hp <= 0:
		_set_engaged(false)
		rig.pose(facing, "hurt", 0.0)
		rig.modulate = Color(0.72, 0.64, 0.67)
		_effects.set_telegraph(global_position, facing, false, -1.0)
		broadcast_changed.emit("")
		defeated.emit()
