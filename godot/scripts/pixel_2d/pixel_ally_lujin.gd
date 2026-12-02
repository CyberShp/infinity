extends CharacterBody2D

signal stats_changed

const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const ActorRig = preload("res://scripts/pixel_2d/pixel_actor_rig.gd")
const Arena = preload("res://scripts/pixel_2d/pixel_station_arena.gd")
const Boss = preload("res://scripts/pixel_2d/pixel_boss_inspector.gd")
const Effects = preload("res://scripts/pixel_2d/pixel_vfx.gd")
const MathRules = preload("res://scripts/combat/combat_math.gd")
const MAX_HP := 76
const BLEEDOUT_TIME := 18.0
const RESCUE_RANGE := 32.0

var hp: int = MAX_HP
var downed: bool = false
var lost: bool = false
var bleedout: float = 0.0
var facing := Vector2.UP
var rig: ActorRig
var player: Node2D
var _boss: Boss
var _arena: Arena
var _effects: Effects
var _cooldown: float = 1.55
var _windup: float = 0.0
var _recovery: float = 0.0
var _hurt_left: float = 0.0
var _knockback := Vector2.ZERO
var _on_journey: bool


func setup(assets: Assets, arena: Arena, boss: Boss, effects: Effects) -> void:
	_arena = arena
	_boss = boss
	_effects = effects
	_on_journey = arena.is_in_group(&"station_journey")
	if _on_journey:
		boss.encounter_changed.connect(_on_encounter_changed)
	collision_layer = 2
	collision_mask = 1
	var feet := CollisionShape2D.new()
	var shape := CircleShape2D.new()
	shape.radius = 5.0
	feet.shape = shape
	add_child(feet)
	rig = ActorRig.new()
	add_child(rig)
	rig.setup(assets, "lujin", "weapon_tactical")
	rig.pose(facing, "idle", 0.0)


func _physics_process(delta: float) -> void:
	if lost:
		return
	if downed:
		var previous: int = ceili(bleedout)
		bleedout = maxf(0.0, bleedout - delta)
		rig.modulate = Color(0.82, 0.72, 0.68, 0.82 + sin(bleedout * 6.0) * 0.18)
		if bleedout <= 0.0:
			lost = true
			downed = false
			rig.modulate = Color(0.51, 0.58, 0.60)
			rig.weapon_light.enabled = false
			_effects.callout(global_position + Vector2(0, -44), "陆烬失联", Effects.RED)
		if previous != ceili(bleedout) or lost:
			stats_changed.emit()
		return

	_cooldown = maxf(0.0, _cooldown - delta)
	_hurt_left = maxf(0.0, _hurt_left - delta)
	_recovery = maxf(0.0, _recovery - delta)
	rig.flash(_hurt_left * 4.0)
	var following: bool = _on_journey and not _boss.engaged
	var destination: Vector2 = player.global_position if following else _boss.global_position
	var offset: Vector2 = destination - global_position
	if offset.length_squared() > 4.0:
		facing = offset.normalized()
	velocity = Vector2.ZERO
	var state: String = "idle"
	var swing: float = 0.0
	if _hurt_left > 0.0:
		state = "hurt"
	elif following:
		# Allow a little room for the player's long weapon or a sudden turn.
		var distance: float = offset.length()
		if distance > 35.0:
			facing = _arena.approach(self, destination)
			velocity = facing * minf(157.0, (distance - 34.0) * 5.0)
			state = "walk"
	elif _windup > 0.0:
		_windup -= delta
		state = "attack"
		swing = 0.32
		if _windup <= 0.0:
			_flank_slash()
	elif _recovery > 0.0:
		state = "attack"
		swing = 0.86
	else:
		var flank: Vector2 = _flank_position()
		if _cooldown <= 0.0 and offset.length() < 42.0 and flank.distance_to(global_position) < 27.0:
			_windup = 0.18
		elif flank.distance_to(global_position) > 7.0:
			var axis: Vector2 = _arena.approach(self, flank)
			velocity = axis * 87.0
			facing = axis
			state = "walk"
	velocity += _knockback
	var slow: Vector3 = MathRules.step_knockback(Arena.combat_vector(_knockback), 930.0, delta)
	_knockback = Vector2(slow.x, slow.z)
	move_and_slide()
	global_position = _arena.restrict_feet(global_position)
	rig.pose(facing, state, delta, swing)


func _flank_position() -> Vector2:
	var away: Vector2 = player.global_position.direction_to(_boss.global_position)
	if away.is_zero_approx():
		away = Vector2.RIGHT
	var side: Vector2 = away.orthogonal()
	if side.y < 0.0:
		side = -side
	var flank := _arena.restrict_feet(_boss.global_position + away * 23.0 + side * 20.0)
	if _on_journey and not _arena.clear_between(_boss.global_position, flank):
		flank = _arena.restrict_feet(_boss.global_position + away * 23.0 - side * 20.0)
		if not _arena.clear_between(_boss.global_position, flank):
			flank = _boss.global_position
	return flank


func _on_encounter_changed(active: bool) -> void:
	if not active:
		_windup = 0.0
		_recovery = 0.0
	stats_changed.emit()


func _flank_slash() -> void:
	_cooldown = 2.45
	_recovery = 0.24
	var impact: Vector2 = rig.hand_position() + facing * 12.0
	_effects.animate("lujin_slash", impact, facing.angle(), 1.20)
	if MathRules.is_in_arc(Arena.combat_vector(global_position), Arena.combat_vector(facing),
			Arena.combat_vector(_boss.global_position), 40.0, 67.0, 9.0) and (
			_arena.clear_between(global_position, _boss.global_position)):
		_effects.callout(global_position + Vector2(0, -44), "侧翼命中", Effects.AMBER)
		_boss.receive_hit(15.0, 17.0, facing * 38.0)


func receive_strike(damage: int, direction: Vector2) -> void:
	if downed or lost:
		return
	hp = maxi(0, hp - damage)
	_windup = 0.0
	_recovery = 0.0
	_hurt_left = 0.16
	_knockback = direction * 130.0
	if hp == 0:
		downed = true
		bleedout = BLEEDOUT_TIME
		rig.pose(facing, "hurt", 0.0)
		rig.rotation = -PI * 0.31
		_effects.callout(global_position + Vector2(0, -41), "陆烬倒地  [E] 救援", Effects.RED)
	stats_changed.emit()


func try_rescue(from: Vector2) -> bool:
	if not downed or from.distance_to(global_position) > RESCUE_RANGE:
		return false
	hp = 42
	downed = false
	bleedout = 0.0
	_cooldown = 1.0
	_knockback = Vector2.ZERO
	rig.rotation = 0.0
	rig.modulate = Color.WHITE
	rig.pose(facing, "idle", 0.0)
	_effects.ring(global_position, 23.0, Effects.AMBER, false)
	_effects.callout(global_position + Vector2(0, -50), "陆烬归队", Effects.AMBER)
	stats_changed.emit()
	return true


func status() -> String:
	if lost:
		return "失联"
	if downed:
		return "倒地 %ds · [E] 救援" % ceili(bleedout)
	if _on_journey and not _boss.engaged:
		return "随队同行"
	return "侧翼支援"
