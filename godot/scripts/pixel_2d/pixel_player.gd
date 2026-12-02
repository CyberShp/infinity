extends CharacterBody2D

signal stats_changed
signal weapon_changed(slot: int)
signal parry_succeeded
signal died

const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const ActorRig = preload("res://scripts/pixel_2d/pixel_actor_rig.gd")
const Arena = preload("res://scripts/pixel_2d/pixel_station_arena.gd")
const Boss = preload("res://scripts/pixel_2d/pixel_boss_inspector.gd")
const Effects = preload("res://scripts/pixel_2d/pixel_vfx.gd")
const MathRules = preload("res://scripts/combat/combat_math.gd")
const Catalog = preload("res://scripts/combat/loadout_catalog.gd")
const MAX_HP := 120
const MAX_STAMINA := 100.0
const WALK_SPEED := 116.0
const CROUCH_FACTOR := 0.54
const BODY_RADIUS := 5.0
const DEFAULT_LOADOUT: Array[StringName] = [&"eq_bronze_sword", &"eq_heavy_blade", &"eq_cyber_disruptor"]

var hp: int = MAX_HP
var stamina: float = MAX_STAMINA
var weapon_slot: int = 0
var _loadout: Array[StringName] = DEFAULT_LOADOUT.duplicate()
var _weapon_art: Dictionary[StringName, Dictionary] = {}
var rig: ActorRig
var facing := Vector2.RIGHT
var crouching: bool = false
var yellow_exposure: bool = false
var dash_left: float = 0.0
var dash_cooldown: float = 0.0
var parry_elapsed: float = -1.0
var seal_cooldown: float = 0.0
var sanctuary_cooldown: float = 0.0
var _boss: Boss
var _arena: Arena
var _effects: Effects
var _combo: int = -1
var _elapsed: float = 0.0
var _released: bool = false
var _struck: bool = false
var _queued: bool = false
var _dash_direction: Vector2
var _ghost_timer: float = 0.0
var _counter_left: float = 0.0
var _hurt_left: float = 0.0
var _immune_left: float = 0.0
var _knockback := Vector2.ZERO
var _step_ripple: float = 0.0


func setup(assets: Assets, arena: Arena, boss: Boss, effects: Effects) -> void:
	_arena = arena
	_boss = boss
	_effects = effects
	collision_layer = 2
	collision_mask = 1
	var feet := CollisionShape2D.new()
	var shape := CircleShape2D.new()
	shape.radius = BODY_RADIUS
	feet.shape = shape
	add_child(feet)
	for cell: Dictionary in assets.asset("weapons")["cells"]:
		if cell.has("catalog_id"):
			var id := StringName(cell["catalog_id"])
			var spec: Dictionary = Catalog.PRIMARY_WEAPONS.get(id, Catalog.OFFHAND_GEARS.get(id, {}))
			if spec.get("mesh_node") == cell["id"]:
				_weapon_art[id] = cell
	rig = ActorRig.new()
	add_child(rig)
	rig.setup(assets, "linche", _weapon_art[_loadout[weapon_slot]]["id"])
	rig.pose(facing, "idle", 0.0)


func _physics_process(delta: float) -> void:
	var movement: Vector2 = Input.get_vector("move_left", "move_right", "move_up", "move_down")
	step(delta, input_direction(movement), Input.is_action_pressed("stealth_step"))


func input_direction(input: Vector2) -> Vector2:
	return _arena.input_direction(input)


func step(delta: float, movement: Vector2, sneak: bool) -> void:
	if hp == 0:
		return
	var previous_stamina: float = stamina
	var previous_exposure: bool = yellow_exposure
	var previous_seal: float = seal_cooldown
	var previous_sanctuary: float = sanctuary_cooldown
	dash_cooldown = maxf(0.0, dash_cooldown - delta)
	_immune_left = maxf(0.0, _immune_left - delta)
	_counter_left = maxf(0.0, _counter_left - delta)
	_hurt_left = maxf(0.0, _hurt_left - delta)
	seal_cooldown = maxf(0.0, seal_cooldown - delta)
	sanctuary_cooldown = maxf(0.0, sanctuary_cooldown - delta)
	_step_ripple -= delta
	if parry_elapsed >= 0.0:
		parry_elapsed += delta
		if MathRules.classify_parry(parry_elapsed) == "miss":
			parry_elapsed = -1.0
	if _combo < 0 and dash_left <= 0.0 and parry_elapsed < 0.0:
		stamina = minf(MAX_STAMINA, stamina + 27.0 * delta)

	var active_action: bool = _combo >= 0 or dash_left > 0.0 or parry_elapsed >= 0.0 or _hurt_left > 0.0
	crouching = sneak and not active_action
	if not active_action and not movement.is_zero_approx():
		facing = movement.normalized()
	velocity = movement_velocity(movement, crouching)
	var state: String = "walk" if not movement.is_zero_approx() else "idle"
	var swing: float = 0.0
	if dash_left > 0.0:
		dash_left = maxf(0.0, dash_left - delta)
		velocity = _dash_direction * 318.0
		_ghost_timer -= delta
		if _ghost_timer <= 0.0:
			rig.spawn_afterimage(_arena.actors_layer)
			_ghost_timer = 0.043
	elif _hurt_left > 0.0:
		state = "hurt"
		velocity *= 0.25
	elif parry_elapsed >= 0.0:
		state = "parry"
		velocity *= 0.26
	elif _combo >= 0:
		state = "attack"
		var spec: Dictionary = MathRules.COMBO_STEPS[_combo]
		_elapsed += delta
		var windup: float = spec["windup"]
		var active: float = spec["active"]
		swing = clampf((_elapsed - 0.025) / (windup + active), 0.0, 1.0)
		velocity *= 0.28
		if _elapsed >= windup and (not _released or _elapsed <= windup + active):
			_strike(spec, swing)
			if not uses_carbine():
				velocity += facing * float(spec["lunge"]) * 10.0
		var ended: bool = _elapsed >= windup + active + float(spec["recovery"])
		if _queued and _released and _elapsed >= maxf(windup + active, float(spec["cancel_at"])) and _combo < 2:
			if not _start_step(_combo + 1):
				_queued = false
		elif ended:
			_combo = -1

	velocity += _knockback
	var slow: Vector3 = MathRules.step_knockback(Arena.combat_vector(_knockback), 1000.0, delta)
	_knockback = Vector2(slow.x, slow.z)
	move_and_slide()
	global_position = _arena.restrict_feet(global_position)
	yellow_exposure = _arena.warning_strip(global_position, BODY_RADIUS)
	if _step_ripple <= 0.0 and velocity.length_squared() > 800.0:
		_arena.spawn_puddle_ripple(global_position)
		_step_ripple = 0.20
	rig.pose(facing, state, delta * (0.65 if crouching else 1.0), swing)
	rig.flash(clampf(_hurt_left * 4.4, 0.0, 0.87))
	if not is_equal_approx(previous_stamina, stamina) or previous_exposure != yellow_exposure or (
		ceili(previous_seal) != ceili(seal_cooldown) or ceili(previous_sanctuary) != ceili(sanctuary_cooldown)):
		stats_changed.emit()


static func movement_velocity(movement: Vector2, sneak: bool) -> Vector2:
	return movement.limit_length() * WALK_SPEED * (CROUCH_FACTOR if sneak else 1.0)


func switch_weapon(slot: int) -> bool:
	if slot < 0 or slot >= _loadout.size() or slot == weapon_slot:
		return false
	return equip_catalog_weapon(_loadout[slot], slot)


func equip_catalog_weapon(catalog_id: StringName, slot: int) -> bool:
	if slot < 0 or slot >= _loadout.size() or _combo >= 0 or not _weapon_art.has(catalog_id):
		return false
	_loadout[slot] = catalog_id
	weapon_slot = slot
	rig.right_weapon = _weapon_art[catalog_id]["id"]
	rig.pose(facing, "idle", 0.0)
	weapon_changed.emit(weapon_slot)
	return true


func slot_weapon_name(slot: int) -> String:
	return _weapon_art[_loadout[slot]]["display_name"]


func uses_carbine() -> bool:
	return _weapon_art[_loadout[weapon_slot]]["combat_style"] == "rail"


func attack(aim: Vector2 = Vector2.ZERO) -> bool:
	if hp == 0 or dash_left > 0.0 or parry_elapsed >= 0.0 or _hurt_left > 0.0:
		return false
	if _combo >= 0:
		if _combo >= 2:
			return false
		_queued = true
		return true
	if not aim.is_zero_approx():
		facing = aim.normalized()
	return _start_step(0)


func _start_step(index: int) -> bool:
	if not _spend(8.0 + index * 2.0):
		return false
	_combo = index
	_elapsed = 0.0
	_released = false
	_struck = false
	_queued = false
	return true


func _strike(spec: Dictionary, swing: float) -> void:
	if _struck:
		return
	var counter: bool = _counter_left > 0.0
	var damage: float = float(spec["damage"])
	var posture_damage: float = float(spec["posture"])
	var impulse: Vector2 = facing * float(spec["knockback"]) * 17.0
	if uses_carbine():
		_released = true
		_struck = true
		rig.pose(facing, "attack", 0.0, swing)
		var grip_origin: Vector2 = rig.hand_position()
		var aim_origin: Vector2 = rig.carbine_muzzle()
		if _effects.clear_shot_fraction(global_position, grip_origin) == 1.0 and (
			_effects.clear_shot_fraction(grip_origin, aim_origin) == 1.0 and
			_effects.clear_shot_fraction(global_position, aim_origin) == 1.0):
			_effects.rail_bolt(aim_origin, facing, _boss.rig, func() -> void:
				_boss.receive_hit(damage * 0.85, posture_damage * 0.56, impulse * 0.52, counter)
			)
		else:
			_effects.animate("spirit_motes", grip_origin, 0.0, 0.7)
		_counter_left = 0.0
		return
	var tactical: bool = _weapon_art[_loadout[weapon_slot]]["combat_style"] == "thermal"
	var reach: float = float(spec["range"]) * (10.0 if tactical else 11.8)
	if not _released:
		_released = true
		var arc_id: String = "lujin_slash" if tactical else "xiaolian_slash"
		rig.pose(facing, "attack", 0.0, swing)
		_effects.animate(arc_id, rig.hand_position() + facing * 13.0, facing.angle(), 1.15 + _combo * 0.20)
	if MathRules.is_in_arc(Arena.combat_vector(global_position), Arena.combat_vector(facing),
			Arena.combat_vector(_boss.global_position), reach, float(spec["half_angle_deg"]), 9.0) and (
			_arena.clear_between(global_position, _boss.global_position)):
		_struck = true
		_boss.receive_hit(damage * (0.93 if tactical else 1.0), posture_damage * (1.34 if tactical else 1.0), impulse, counter)
		_counter_left = 0.0


func parry() -> bool:
	if hp == 0 or dash_left > 0.0 or _hurt_left > 0.0 or parry_elapsed >= 0.0 or not _spend(9.0):
		return false
	_combo = -1
	parry_elapsed = 0.0
	return true


func dash(direction: Vector2) -> bool:
	if hp == 0 or dash_cooldown > 0.0 or not _spend(17.0):
		return false
	_dash_direction = facing if direction.is_zero_approx() else direction.normalized()
	facing = _dash_direction
	_combo = -1
	parry_elapsed = -1.0
	dash_left = 0.15
	dash_cooldown = 0.64
	_ghost_timer = 0.043
	rig.spawn_afterimage(_arena.actors_layer)
	_arena.spawn_puddle_ripple(global_position)
	return true


func receive_strike(damage: int, direction: Vector2) -> bool:
	if hp <= 0 or dash_left > 0.0 or _immune_left > 0.0:
		return false
	match MathRules.classify_parry(parry_elapsed):
		"perfect":
			parry_elapsed = -1.0
			stamina = minf(MAX_STAMINA, stamina + 22.0)
			_counter_left = 1.35
			_immune_left = 0.14
			_boss.parry_recoil(-direction)
			_effects.animate("parry_starburst", rig.hand_position(), 0.0, 1.4)
			_effects.callout(global_position + Vector2(0, -47), "完美招架", Effects.AMBER)
			parry_succeeded.emit()
			stats_changed.emit()
			return true
		"guard":
			parry_elapsed = -1.0
			damage = maxi(1, roundi(damage * 0.23))
			direction *= 0.35
			_effects.callout(global_position + Vector2(0, -47), "格挡", Effects.AMBER)
	hp = maxi(0, hp - damage)
	_combo = -1
	_hurt_left = 0.20
	_immune_left = 0.32
	_knockback = direction * 185.0
	_effects.callout(global_position + Vector2(0, -45), str(-damage), Effects.RED)
	stats_changed.emit()
	if hp == 0:
		rig.pose(facing, "hurt", 0.0)
		rig.modulate = Color(0.65, 0.69, 0.76)
		died.emit()
	return false


func cast_seal() -> bool:
	if hp == 0 or seal_cooldown > 0.0 or not _spend(16.0):
		return false
	seal_cooldown = 4.0
	stats_changed.emit()
	var center: Vector2 = global_position + facing * 24.0
	_effects.ring(center, 30.0, Effects.CYAN, false)
	if center.distance_to(_boss.global_position) <= 40.0:
		_boss.receive_hit(26.0, 31.0, facing * 56.0)
	return true


func cast_sanctuary() -> bool:
	if hp == 0 or sanctuary_cooldown > 0.0 or not _spend(35.0):
		return false
	sanctuary_cooldown = 12.0
	stats_changed.emit()
	_immune_left = 0.42
	_effects.ring(global_position, 63.0, Effects.CYAN, true)
	if global_position.distance_to(_boss.global_position) <= 74.0:
		_boss.interrupt(0.7)
		_boss.receive_hit(63.0, 46.0, facing * 88.0, _counter_left > 0.0)
		_counter_left = 0.0
	return true


func _spend(amount: float) -> bool:
	if stamina < amount:
		return false
	stamina -= amount
	stats_changed.emit()
	return true
