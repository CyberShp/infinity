extends Node2D

const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const ActorRig = preload("res://scripts/pixel_2d/pixel_actor_rig.gd")
const CYAN := Color(0.43, 0.92, 1.0)
const AMBER := Color(1.0, 0.74, 0.37)
const RED := Color(1.0, 0.30, 0.37)
const SHOT_COVER_MASK := 1 | 4
const BOLT_RADIUS := 2.5
const BOLT_SPEED := 315.0
const BOLT_RANGE := 190.0
const TARGET_RADIUS := 16.0

class Effect:
	var node: Node2D
	var age: float = 0.0
	var life: float = 0.0
	var sprite: Sprite2D
	var emission: Sprite2D
	var frames: Array[String] = []
	var origin: Vector2
	var drift: Vector2

class RailBolt:
	var node: Node2D
	var direction: Vector2
	var distance: float = 0.0
	var target: ActorRig
	var on_hit: Callable

var assets: Assets
var telegraph_origin: Vector2
var telegraph_direction: Vector2 = Vector2.RIGHT
var telegraph_lunge: bool = false
var telegraph_progress: float = -1.0
var _effects: Array[Effect] = []
var _bolts: Array[RailBolt] = []
var _ground_telegraph: Node2D
var _bolt_shape := CircleShape2D.new()


func _ready() -> void:
	_bolt_shape.radius = BOLT_RADIUS
	z_index = 4
	_ground_telegraph = Node2D.new()
	_ground_telegraph.name = "GroundTelegraph"
	_ground_telegraph.z_as_relative = false
	_ground_telegraph.z_index = -1
	_ground_telegraph.material = assets.unshaded()
	_ground_telegraph.draw.connect(_draw_telegraph)
	add_child(_ground_telegraph)


func animate(id: String, at: Vector2, angle: float = 0.0, size_factor: float = 1.0) -> void:
	var frames: Array[String] = [id]
	if id in ["xiaolian_slash", "lujin_slash", "shear_cleave"]:
		frames.assign([id + "_0", id + "_1", id + "_2"])
	var effect: Effect = _effect(at, 0.30 if frames.size() > 1 else 0.38)
	effect.frames = frames
	effect.node.rotation = angle
	effect.node.scale = Vector2.ONE * size_factor
	effect.sprite = assets.sprite(assets.slice("vfx", frames[0]), Vector2(-16, -16))
	effect.sprite.material = assets.unshaded()
	effect.node.add_child(effect.sprite)
	effect.emission = assets.sprite(assets.slice("vfx", frames[0], "emission"), Vector2(-16, -16))
	effect.emission.material = assets.glow()
	effect.emission.self_modulate.a = 0.65
	effect.sprite.add_child(effect.emission)


func callout(at: Vector2, message: String, tint: Color) -> void:
	var effect: Effect = _effect(at, 0.95)
	effect.drift = Vector2(0, -19)
	var label := Label.new()
	label.text = message
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.position = Vector2(-80, -10)
	label.size.x = 160.0
	label.add_theme_font_size_override("font_size", 10)
	label.add_theme_color_override("font_color", tint)
	label.add_theme_color_override("font_outline_color", Color("#101a24"))
	label.add_theme_constant_override("outline_size", 3)
	effect.node.add_child(label)


func ring(at: Vector2, radius: float, tint: Color, swords: bool) -> void:
	var effect: Effect = _effect(at, 0.72)
	var ring_color := Color(tint, 0.86)
	var outline: Line2D = _line(_circle(radius, 32), ring_color, 1.0)
	outline.closed = true
	effect.node.add_child(outline)
	var inner: Line2D = _line(_circle(radius * 0.76, 28), Color(tint, 0.58), 1.0)
	inner.closed = true
	effect.node.add_child(inner)
	var rays: int = 9 if swords else 6
	for index: int in range(rays):
		var axis: Vector2 = Vector2.from_angle(index * TAU / float(rays))
		var tip: Vector2 = (axis * (radius + 6.0)).round()
		var base: Vector2 = (axis * (radius - 6.0)).round()
		effect.node.add_child(_line([base, tip], tint, 2.0 if swords else 1.0))
		if swords:
			var crossbar: Vector2 = axis.orthogonal() * 3.0
			effect.node.add_child(_line([(base - crossbar).round(), (base + crossbar).round()], tint, 1.0))


func rail_bolt(at: Vector2, direction: Vector2, target: ActorRig, on_hit: Callable) -> void:
	var bolt := RailBolt.new()
	bolt.node = Node2D.new()
	add_child(bolt.node)
	bolt.node.global_position = at
	bolt.node.rotation = direction.angle()
	bolt.direction = direction.normalized()
	bolt.target = target
	bolt.on_hit = on_hit
	bolt.node.add_child(_line([Vector2(-21, 0), Vector2.ZERO], Color("#168ea8"), 4.0))
	bolt.node.add_child(_line([Vector2(-16, 0), Vector2.ZERO], CYAN, 2.0))
	bolt.node.add_child(_line([Vector2(-7, 0), Vector2.ZERO], Color("#e7ffff"), 1.0))
	_bolts.append(bolt)


# Use the same visible bolt width at release and in flight. cast_motion skips
# shapes already overlapping its origin, which can happen while turning by cover.
func clear_shot_fraction(start: Vector2, end: Vector2) -> float:
	var query := PhysicsShapeQueryParameters2D.new()
	query.shape = _bolt_shape
	query.transform = Transform2D(0.0, start)
	query.collision_mask = SHOT_COVER_MASK
	var space := get_world_2d().direct_space_state
	if not space.intersect_shape(query, 1).is_empty():
		return 0.0
	query.motion = end - start
	if query.motion.is_zero_approx():
		return 1.0
	return space.cast_motion(query)[0]


func set_telegraph(at: Vector2, direction: Vector2, lunge: bool, progress: float) -> void:
	telegraph_origin = to_local(at)
	telegraph_direction = direction
	telegraph_lunge = lunge
	telegraph_progress = progress
	_ground_telegraph.queue_redraw()


func clear_effects() -> void:
	for effect: Effect in _effects:
		effect.node.free()
	for bolt: RailBolt in _bolts:
		bolt.node.free()
	_effects.clear()
	_bolts.clear()
	set_telegraph(Vector2.ZERO, Vector2.RIGHT, false, -1.0)


func advance_effects(delta: float) -> void:
	for index: int in range(_effects.size() - 1, -1, -1):
		var effect: Effect = _effects[index]
		effect.age += delta
		var progress: float = effect.age / effect.life
		if progress >= 1.0:
			effect.node.queue_free()
			_effects.remove_at(index)
			continue
		effect.node.modulate.a = 1.0 - smoothstep(0.45, 1.0, progress)
		effect.node.global_position = (effect.origin + effect.age * effect.drift).round()
		if effect.frames.size() > 1:
			var frame: String = effect.frames[mini(floori(progress * effect.frames.size()), effect.frames.size() - 1)]
			effect.sprite.texture = assets.slice("vfx", frame)
			effect.emission.texture = assets.slice("vfx", frame, "emission")


func _process(delta: float) -> void:
	advance_effects(delta)


func _physics_process(delta: float) -> void:
	for index: int in range(_bolts.size() - 1, -1, -1):
		var bolt: RailBolt = _bolts[index]
		var start: Vector2 = bolt.node.global_position
		var travel: float = minf(BOLT_SPEED * delta, BOLT_RANGE - bolt.distance)
		var motion: Vector2 = bolt.direction * travel
		var clear: float = clear_shot_fraction(start, start + motion)
		var end: Vector2 = start + motion * clear
		var hit: bool = false
		if clear > 0.0 and is_instance_valid(bolt.target) and bolt.on_hit.is_valid():
			var chest: Vector2 = bolt.target.torso_position()
			var contact: Vector2 = Geometry2D.get_closest_point_to_segment(chest, start, end)
			# A target's hit radius may extend around an intervening thin wall.
			hit = contact.distance_squared_to(chest) <= TARGET_RADIUS * TARGET_RADIUS and clear_shot_fraction(contact, chest) == 1.0
			if hit:
				bolt.on_hit.call()
		bolt.node.global_position = end
		bolt.distance += travel * clear
		if hit or clear < 1.0 or bolt.distance >= BOLT_RANGE:
			bolt.node.queue_free()
			_bolts.remove_at(index)


func _draw_telegraph() -> void:
	if telegraph_progress < 0.0:
		return
	var axis: Vector2 = telegraph_direction
	var vertices := PackedVector2Array()
	if telegraph_lunge:
		var across: Vector2 = axis.orthogonal() * 14.0
		var end: Vector2 = telegraph_origin + axis * 108.0
		vertices.append_array(PackedVector2Array([
			(telegraph_origin - across).round(), (end - across).round(),
			(end + across).round(), (telegraph_origin + across).round(),
		]))
	else:
		vertices.append(telegraph_origin.round())
		for index: int in range(17):
			var angle: float = lerpf(-1.19, 1.19, index / 16.0)
			vertices.append((telegraph_origin + axis.rotated(angle) * 51.0).round())
	_ground_telegraph.draw_colored_polygon(vertices, Color(0.94, 0.12, 0.23, lerpf(0.12, 0.28, telegraph_progress)))
	vertices.append(vertices[0])
	_ground_telegraph.draw_polyline(vertices, Color("#fa5867"), 1.0)
	if telegraph_progress > 0.70:
		_ground_telegraph.draw_polyline(vertices, Color(1.0, 0.70, 0.60, 0.85), 1.0)


func _effect(at: Vector2, life: float) -> Effect:
	var effect := Effect.new()
	effect.node = Node2D.new()
	effect.node.material = assets.unshaded()
	effect.node.use_parent_material = false
	effect.life = life
	effect.origin = at
	add_child(effect.node)
	effect.node.global_position = at.round()
	_effects.append(effect)
	return effect


func _circle(radius: float, samples: int) -> PackedVector2Array:
	var points := PackedVector2Array()
	for index: int in range(samples):
		var point: Vector2 = Vector2.from_angle(index * TAU / float(samples)) * radius
		point.y *= 0.70
		points.append(point.round())
	return points


func _line(points: PackedVector2Array, tint: Color, width_px: float) -> Line2D:
	var line := Line2D.new()
	line.points = points
	line.width = width_px
	line.default_color = tint
	line.material = assets.unshaded()
	return line
