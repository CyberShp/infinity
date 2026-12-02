extends Node2D

const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const CYAN := Color(0.30, 0.90, 1.0)
const AMBER := Color(1.0, 0.63, 0.26)
const CRIMSON := Color(1.0, 0.21, 0.33)

var facing := "down"
var column := 0
var stance_id := ""
var right_weapon := ""
var left_weapon := ""
var body: Sprite2D
var weapon_sprite: Sprite2D
var front_hand: Sprite2D
var weapon_light: PointLight2D

var _assets: Assets
var _character: Dictionary
var _stance: Dictionary
var _grips: Dictionary
var _origin := Vector2.ZERO
var _muzzle_px := Vector2.ZERO
var _body_emission: Sprite2D
var _weapon_emission: Sprite2D
var _motes: Node2D
var _flash: Sprite2D
var _clock := 0.0
var _state_clock := 0.0
var _state := ""


func setup(assets: Assets, character_id: String, right: String, left: String = "") -> void:
	_assets = assets
	_character = assets.asset("characters", character_id)
	right_weapon = right
	left_weapon = left

	var effect_scale := float(_character.get("effect_scale", 1.0))
	var shadow := Sprite2D.new()
	shadow.texture = assets.light_texture()
	shadow.scale = Vector2(0.21, 0.064) if character_id == "inspector" else Vector2(0.15, 0.045)
	shadow.scale *= effect_scale
	shadow.self_modulate = Color(0.032, 0.046, 0.055, 0.90)
	shadow.material = assets.unshaded()
	add_child(shadow)

	# Draw order is local to a single Y-sorted actor. Equipment never acquires an
	# independent world Z, even when moving behind a foreground pillar.
	body = _layer("Body")
	_body_emission = _layer("BodyEmission", true)
	weapon_sprite = _layer("EquippedWeapon")
	_weapon_emission = _layer("WeaponEmission", true)
	_motes = Node2D.new()
	_motes.name = "BladeMotes"
	_motes.scale = Vector2.ONE * effect_scale
	_motes.material = assets.unshaded()
	_motes.draw.connect(_draw_motes)
	_motes.hide()
	add_child(_motes)
	front_hand = _layer("FrontFingers")
	_flash = _layer("HitFlash", true)
	var shader := Shader.new()
	shader.code = "shader_type canvas_item; render_mode unshaded; void fragment() { COLOR.rgb = vec3(1.0); }"
	var flash_material := ShaderMaterial.new()
	flash_material.shader = shader
	_flash.material = flash_material
	_flash.hide()

	weapon_light = assets.point_light(CYAN, 97.0, 0.55)
	weapon_light.scale = Vector2.ONE * effect_scale
	add_child(weapon_light)
	pose(Vector2.DOWN, "idle", 0.0)


func _layer(label: String, unlit: bool = false) -> Sprite2D:
	var layer := _assets.sprite(null)
	layer.name = label
	layer.region_enabled = true
	layer.region_filter_clip_enabled = true
	if unlit:
		layer.material = _assets.unshaded()
	add_child(layer)
	return layer


func _select_stance(entry: Dictionary) -> void:
	var next: String = entry.get("stance", "integrated")
	if next == stance_id:
		return
	stance_id = next
	var options: Dictionary = _character.get("stances", {})
	_stance = options.get(stance_id, _character)
	_origin = Assets.point(_stance["origin_px"])
	body.texture = _assets.lit(_stance)
	_body_emission.texture = _assets.emission(_stance)
	_flash.texture = _assets.texture(_stance["albedo"])
	body.offset = -_origin
	_body_emission.offset = -_origin
	_flash.offset = -_origin
	var modular: bool = _stance.has("hand_front")
	front_hand.visible = modular
	weapon_sprite.visible = modular
	_weapon_emission.visible = modular
	if modular:
		front_hand.texture = _assets.lit(_stance["hand_front"])
		front_hand.offset = -_origin
		weapon_sprite.texture = _assets.lit(_assets.asset("weapons"))
		_weapon_emission.texture = _assets.emission(_assets.asset("weapons"))


func pose(direction: Vector2, state: String, delta: float, swing: float = 0.0) -> void:
	if not direction.is_zero_approx():
		if absf(direction.x) > absf(direction.y):
			facing = "right" if direction.x > 0.0 else "left"
		else:
			facing = "down" if direction.y > 0.0 else "up"
	if state != _state:
		_state = state
		_state_clock = 0.0
	_state_clock += delta
	_clock += delta
	var entry: Dictionary = {}
	if _character.has("stances"):
		entry = _assets.cell("weapons", right_weapon)
	_select_stance(entry)
	var span: Array = _stance["animation_columns"][state]
	var first := int(span[0])
	var length := int(span[1]) - first + 1
	var fps := 9.0 if state == "walk" else 3.2
	column = first + floori(_state_clock * fps) % length
	if state == "attack":
		column = first + int(swing >= 0.38)
	var row: int = int(_stance["direction_rows"][facing])
	var size_px := Assets.point(_stance["cell_size_px"])
	var region := Rect2(Vector2(column, row) * size_px, size_px)
	body.region_rect = region
	_body_emission.region_rect = region
	_flash.region_rect = region
	_grips = _stance["frame_hand_sockets_px"][facing][column]
	if not entry.is_empty():
		front_hand.region_rect = region
		_mount(entry, swing)
	else:
		var lantern := right_weapon == "boss_lantern"
		weapon_light.position = Assets.point(_grips["light"]) - _origin
		weapon_light.color = CRIMSON if lantern else AMBER
		weapon_light.energy = 0.92 + sin(_clock * 5.0) * 0.09 if lantern else 0.49
		weapon_light.texture_scale = (134.0 if lantern else 76.0) / 256.0


func _mount(base: Dictionary, swing: float) -> void:
	var views: Dictionary = base.get("direction_cells", {})
	var cell: Dictionary = _assets.cell("weapons", views[facing]) if views.has(facing) else base
	var grip := Assets.point(cell["grip_pivot_px"])
	var flip := -1.0 if facing == "left" and not views.has("left") else 1.0
	var angle := 0.0
	if stance_id == "melee_1h":
		if _state == "attack":
			angle = lerpf(-1.45, 0.45, clampf(swing, 0, 1)) * flip
		elif _state == "parry":
			angle = -1.30 * flip
	# The painted palm stays on the translated grip in every action frame.
	# Give a two-handed weapon the exact distance between the stance's hands.
	var spacing := 1.0
	if cell.has("support_pivot_px"):
		var authored := (Assets.point(cell["support_pivot_px"]) - grip) * Vector2(flip, 1)
		var socket := Assets.point(_grips["left"]) - Assets.point(_grips["right"])
		if authored.length_squared() > 1.0 and socket.length_squared() > 0.0:
			spacing = socket.length() / authored.length()
			angle = authored.angle_to(socket)
	weapon_sprite.position = Assets.point(_grips["right"]) - _origin
	weapon_sprite.rotation = angle
	weapon_sprite.scale = Vector2(flip * spacing, spacing)
	weapon_sprite.offset = -grip
	weapon_sprite.region_rect = Assets.rect(cell["rect_px"])
	_weapon_emission.transform = weapon_sprite.transform
	_weapon_emission.offset = weapon_sprite.offset
	_weapon_emission.region_rect = weapon_sprite.region_rect
	_muzzle_px = Assets.point(cell.get("muzzle_px", cell["grip_pivot_px"])) - grip
	weapon_light.position = weapon_sprite.transform * (Assets.point(cell["light_offset_px"]) - grip)
	_motes.visible = base.get("motes", false)
	if _motes.visible:
		_motes.position = weapon_light.position.round()
		_motes.queue_redraw()
	weapon_light.color = AMBER if base["light_color"] == "amber" else CYAN
	weapon_light.energy = 0.53 if stance_id == "melee_1h" else 0.34
	weapon_light.texture_scale = 0.38 if stance_id == "melee_1h" else 0.27


func _draw_motes() -> void:
	for i: int in range(5):
		var phase := fposmod(_clock * 0.55 + i * 0.23, 1.0)
		var dx := sin(float(i * 7) + phase * 2.4) * 8.0
		var offset := Vector2(dx, 4.0 - phase * 15.0).round()
		_motes.draw_rect(Rect2(offset, Vector2.ONE), Color(0.64, 1.0, 0.93, sin(phase * PI) * 0.77))


func hand_position(hand: String = "right") -> Vector2:
	return to_global(Assets.point(_grips[hand]) - _origin)


func torso_position() -> Vector2:
	return to_global(Assets.point(_stance["torso_offset_px"]))


func carbine_muzzle() -> Vector2:
	return weapon_sprite.to_global(_muzzle_px)


func flash(amount: float) -> void:
	_flash.visible = amount > 0.0
	_flash.self_modulate.a = amount


func reflection_sources() -> Array[Sprite2D]:
	var sprites: Array[Sprite2D] = [body, _body_emission]
	if weapon_sprite.visible:
		sprites.append_array([weapon_sprite, _weapon_emission, front_hand])
	return sprites


func spawn_afterimage(parent: Node2D) -> void:
	var ghost := Node2D.new()
	parent.add_child(ghost)
	ghost.global_position = global_position.round()
	for source: Sprite2D in reflection_sources():
		if source.material != null:
			continue
		var copy := _assets.sprite(source.texture, source.offset)
		copy.region_enabled = true
		copy.region_rect = source.region_rect
		copy.region_filter_clip_enabled = true
		copy.material = _assets.unshaded()
		copy.self_modulate = Color(0.33, 0.93, 1.0, 0.52)
		ghost.add_child(copy)
		copy.global_transform = source.global_transform
	var fade := ghost.create_tween()
	fade.tween_property(ghost, "modulate:a", 0.0, 0.24)
	fade.tween_callback(ghost.queue_free)
