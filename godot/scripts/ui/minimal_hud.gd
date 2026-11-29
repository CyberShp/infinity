class_name MinimalHud
extends CanvasLayer

const PALE: Color = Color(0.85, 0.90, 0.94)
const CYAN: Color = Color(0.30, 0.81, 0.94)
const CRIMSON: Color = Color(0.79, 0.13, 0.22)
const GOLD: Color = Color(0.96, 0.69, 0.28)
const ALLY_PORTRAIT: Texture2D = preload("res://assets/portraits/lujin.webp")

var ally: AllyLuJinAI
var arena: TrainingHallBuilder

var _root: Control
var _hp_fill: ColorRect
var _hp_trail: ColorRect
var _stamina_fill: ColorRect
var _boss_fill: ColorRect
var _boss_panel: Panel
var _boss_trail: ColorRect
var _posture_fill: ColorRect
var _streak: Label
var _ally_fill: ColorRect
var _ally_status: Label
var _ally_status_panel: Panel
var _rescue_arrow: Label
var _seal_label: Label
var _fps: Label
var _hints: Panel
var _result: Panel
var _result_title: Label
var _result_stats: Label
var _edge: Control
var _flash: Tween

var _hp_ratio: float = 1.0
var _boss_ratio: float = 1.0
var _hp_tail: float = 1.0
var _boss_tail: float = 1.0
var _hp_delay: float = 0.0
var _boss_delay: float = 0.0
var _fps_delay: float = 0.0
var _posture_phase: float = 0.0
var _posture_broken: bool = false
var _ally_critical: bool = false
var _ally_state: StringName
var _ally_raging: bool = false
var _bleedout_ratio: float = 0.0
var _seal_tenths: int = -1


func _ready() -> void:
	layer = 12
	_root = Control.new()
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_build_edge_flash()
	_build_player_stats()
	_build_ally_stats()
	_build_boss_stats()
	_build_controls()
	_build_result()
	HitstopManager.screen_flash_requested.connect(_flash_edges)


func toggle_hints() -> void:
	_hints.visible = not _hints.visible


func prepare_capture() -> void:
	_fps.hide()


func update_player(hp: float, max_hp: float, stamina: float, max_stamina: float, streak: int) -> void:
	var hp_ratio: float = clampf(hp / max_hp, 0.0, 1.0)
	if hp_ratio < _hp_ratio:
		_hp_delay = 0.25
	elif hp_ratio > _hp_ratio:
		_hp_tail = hp_ratio
		_hp_delay = 0.0
	_hp_ratio = hp_ratio
	_fill(_hp_fill, _hp_ratio)
	_fill(_stamina_fill, clampf(stamina / max_stamina, 0.0, 1.0))
	_streak.visible = streak > 0
	_streak.text = "弹反连击  ×%d" % streak


func update_boss(hp: float, max_hp: float, posture: float, max_posture: float, broken: bool) -> void:
	var hp_ratio: float = clampf(hp / max_hp, 0.0, 1.0)
	if hp_ratio < _boss_ratio:
		_boss_delay = 0.28
	elif hp_ratio > _boss_ratio:
		_boss_tail = hp_ratio
		_boss_delay = 0.0
	_boss_ratio = hp_ratio
	_fill(_boss_fill, _boss_ratio)
	_fill(_posture_fill, clampf(posture / max_posture, 0.0, 1.0))
	_posture_broken = broken


func update_ally(hp: float, max_hp: float, state_name: StringName, bleedout_ratio: float, rage_active: bool) -> void:
	_fill(_ally_fill, clampf(hp / max_hp, 0.0, 1.0))
	_bleedout_ratio = bleedout_ratio
	if state_name == _ally_state and rage_active == _ally_raging:
		return
	_ally_state = state_name
	_ally_raging = rage_active
	_ally_critical = state_name == &"CRITICAL_DOWNED"
	_ally_fill.color = CRIMSON if _ally_critical else Color(0.98, 0.54, 0.27)
	var incapacitated: bool = state_name == &"INCAPACITATED"
	_ally_status_panel.visible = _ally_critical or rage_active or incapacitated
	_ally_status.modulate.a = 1.0
	if _ally_critical:
		_ally_status.text = "濒死 · [E]救援/挡刀"
		_ally_status.add_theme_color_override(&"font_color", Color(1.0, 0.42, 0.43))
	elif rage_active:
		_ally_status.text = "狂刃合击"
		_ally_status.add_theme_color_override(&"font_color", GOLD)
	elif incapacitated:
		_ally_status.text = "重伤退场"
		_ally_status.add_theme_color_override(&"font_color", Color(0.59, 0.63, 0.68))


func update_seal_cooldown(remaining: float, _max_cd: float) -> void:
	var tenths: int = ceili(remaining * 10.0)
	if _seal_tenths == tenths:
		return
	_seal_tenths = tenths
	if tenths > 0:
		_seal_label.text = "[E] 断锋剑印  %.1fs" % (float(tenths) / 10.0)
		_seal_label.add_theme_color_override(&"font_color", PALE)
	else:
		_seal_label.text = "[E] 断锋剑印"
		_seal_label.add_theme_color_override(&"font_color", CYAN)


func reset_duel() -> void:
	_result.hide()
	_hp_tail = 1.0
	_boss_tail = 1.0
	_hp_delay = 0.0
	_boss_delay = 0.0
	_posture_phase = 0.0
	_fill(_hp_trail, 1.0)
	_fill(_boss_trail, 1.0)
	if is_instance_valid(_flash):
		_flash.kill()
	_edge.modulate.a = 0.0


func show_result(victory: bool, elapsed: float, parries: int, posture_breaks: int, rescues: int) -> void:
	_result_title.text = "试炼通关" if victory else "试炼败北"
	_result_title.add_theme_color_override(&"font_color", GOLD if victory else Color(1.0, 0.47, 0.44))
	_result_stats.text = "用时 %.1f 秒   精准弹反 %d   架势击破 %d   成功救援 %d" % [elapsed, parries, posture_breaks, rescues]
	_result.show()


func _process(delta: float) -> void:
	_hp_delay = maxf(0.0, _hp_delay - delta)
	_boss_delay = maxf(0.0, _boss_delay - delta)
	if _hp_delay <= 0.0:
		_hp_tail = move_toward(_hp_tail, _hp_ratio, delta * 0.76)
	if _boss_delay <= 0.0:
		_boss_tail = move_toward(_boss_tail, _boss_ratio, delta * 0.44)
	_fill(_hp_trail, _hp_tail)
	_fill(_boss_trail, _boss_tail)
	_posture_phase += delta * 10.0
	if _ally_critical:
		_ally_status.modulate.a = 0.78 + 0.22 * sin(_posture_phase * lerpf(1.9, 0.8, _bleedout_ratio))
	_update_rescue_arrow()
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera != null and is_instance_valid(arena):
		var sign_clearance: Rect2 = _boss_panel.get_global_rect().grow(6.0) if visible else Rect2()
		arena.keep_signs_clear_of_hud(camera, sign_clearance)
	_posture_fill.color = GOLD.lerp(Color(1.0, 0.93, 0.73), 0.55 + 0.45 * sin(_posture_phase)) if _posture_broken else GOLD
	_fps_delay -= delta
	if _fps_delay <= 0.0:
		var fps: int = int(Engine.get_frames_per_second())
		_fps.text = "[R] 重开    %d FPS" % fps if fps >= 10 else "[R] 重开"
		_fps_delay = 0.25


func _build_player_stats() -> void:
	var panel: Panel = _panel(_root, Vector2.ZERO, Rect2(30, 29, 210, 42), 0.86)
	var hp_track: ColorRect = _rect(panel, Color(0.24, 0.29, 0.33), Vector2.ZERO, Rect2(10, 10, 190, 10))
	_hp_trail = _bar(hp_track, Color(0.91, 0.95, 1.0))
	_hp_fill = _bar(hp_track, Color(0.80, 0.20, 0.29))
	var stamina_track: ColorRect = _rect(panel, Color(0.12, 0.20, 0.25), Vector2.ZERO, Rect2(10, 27, 190, 4))
	_stamina_fill = _bar(stamina_track, CYAN)
	_streak = _label(_root, "", 15, GOLD, Vector2.ZERO, Rect2(32, 122, 210, 21), HORIZONTAL_ALIGNMENT_LEFT)
	_streak.hide()

func _build_ally_stats() -> void:
	var panel: Panel = _panel(_root, Vector2.ZERO, Rect2(30, 77, 210, 39), 0.84)
	var portrait: TextureRect = TextureRect.new()
	portrait.texture = ALLY_PORTRAIT
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_place(portrait, panel, Vector2.ZERO, Rect2(7, 5, 28, 28))
	_label(panel, "陆烬", 14, GOLD, Vector2.ZERO, Rect2(43, 4, 35, 20), HORIZONTAL_ALIGNMENT_LEFT)
	var track: ColorRect = _rect(panel, Color(0.26, 0.17, 0.13), Vector2.ZERO, Rect2(43, 26, 157, 4))
	_ally_fill = _bar(track, Color(0.98, 0.54, 0.27))
	_ally_status_panel = _panel(panel, Vector2.ZERO, Rect2(79, 5, 121, 18), 0.80)
	_ally_status = _label(_ally_status_panel, "", 12, PALE, Vector2.ZERO, Rect2(0, 0, 121, 18))
	_ally_status_panel.hide()
	_rescue_arrow = _label(_root, "➤", 26, Color(1.0, 0.28, 0.28), Vector2.ZERO, Rect2(0, 0, 34, 34))
	_rescue_arrow.add_theme_color_override(&"font_outline_color", Color(0.11, 0.015, 0.025))
	_rescue_arrow.add_theme_constant_override(&"outline_size", 5)
	_rescue_arrow.pivot_offset = Vector2(17.0, 17.0)
	_rescue_arrow.hide()


func _update_rescue_arrow() -> void:
	var camera: Camera3D = get_viewport().get_camera_3d()
	if not _ally_critical or _result.visible or camera == null or not is_instance_valid(ally):
		_rescue_arrow.hide()
		return
	var viewport_size: Vector2 = _root.size
	var center: Vector2 = viewport_size * 0.5
	var indicator_pos: Vector3 = ally.global_position + Vector3.UP * 0.65
	var projected: Vector2 = camera.unproject_position(indicator_pos)
	var behind: bool = camera.is_position_behind(indicator_pos)
	var safe_extents: Vector2 = (center - Vector2(92.0, 112.0)).max(Vector2.ONE)
	var direction: Vector2 = projected - center
	if behind:
		direction = -direction
	var edge_scale: float = maxf(absf(direction.x) / safe_extents.x, absf(direction.y) / safe_extents.y)
	_rescue_arrow.visible = behind or edge_scale >= 1.0
	if _rescue_arrow.visible:
		_rescue_arrow.position = center + direction / maxf(edge_scale, 0.001) - _rescue_arrow.pivot_offset
		_rescue_arrow.rotation = direction.angle()
		_rescue_arrow.modulate.a = 0.62 + 0.28 * sin(_posture_phase * 1.1)


func _build_boss_stats() -> void:
	var panel: Panel = _panel(_root, Vector2(0.5, 0), Rect2(-231, 24, 462, 57), 0.76)
	_boss_panel = panel
	_label(panel, "零号检票员 · 试炼体", 16, PALE, Vector2.ZERO, Rect2(0, 3, 462, 21))
	var health: ColorRect = _rect(panel, Color(0.22, 0.12, 0.17), Vector2.ZERO, Rect2(16, 31, 430, 9))
	_boss_trail = _bar(health, Color(1.0, 0.64, 0.66))
	_boss_fill = _bar(health, CRIMSON)
	var stagger: ColorRect = _rect(panel, Color(0.20, 0.16, 0.13), Vector2.ZERO, Rect2(16, 45, 430, 3))
	_posture_fill = _bar(stagger, GOLD)
	_fill(_posture_fill, 0.0)


func _build_controls() -> void:
	_fps = _label(_root, "[R] 重开", 14, Color(0.82, 0.87, 0.91, 0.82),
		Vector2(1, 0), Rect2(-220, 26, 192, 22), HORIZONTAL_ALIGNMENT_RIGHT)
	_hints = _panel(_root, Vector2(0.5, 1.0), Rect2(-396, -57, 792, 34), 0.63)
	_label(_hints, "WASD 移动  |  左键 三段剑击  |  右键 精准弹反  |  空格 闪避  |  E 断锋剑印/救援  |  R 重置  |  H 隐藏",
		14, Color(0.83, 0.88, 0.91, 0.86), Vector2.ZERO, Rect2(0, 0, 792, 34))
	var seal_panel: Panel = _panel(_root, Vector2(0.5, 1.0), Rect2(-77, -88, 154, 24), 0.76)
	_seal_label = _label(seal_panel, "[E] 断锋剑印", 13, CYAN, Vector2.ZERO, Rect2(0, 0, 154, 24))


func _build_result() -> void:
	_result = _panel(_root, Vector2(0.5, 0.5), Rect2(-230, -83, 460, 166), 0.96)
	_result_title = _label(_result, "", 38, GOLD, Vector2.ZERO, Rect2(0, 17, 460, 55))
	_result_stats = _label(_result, "", 16, PALE, Vector2.ZERO, Rect2(0, 80, 460, 26))
	_label(_result, "[R] 再战一场", 15, GOLD, Vector2.ZERO, Rect2(0, 120, 460, 26))
	_result.hide()


func _build_edge_flash() -> void:
	_edge = Control.new()
	_edge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_edge)
	_edge.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var edges: Array[Rect2] = [
		Rect2(0, 0, 0.10, 1), Rect2(0.90, 0, 0.10, 1),
		Rect2(0, 0, 1, 0.10), Rect2(0, 0.90, 1, 0.10),
	]
	var starts: Array[Vector2] = [Vector2.ZERO, Vector2.RIGHT, Vector2.ZERO, Vector2.DOWN]
	var ends: Array[Vector2] = [Vector2.RIGHT, Vector2.ZERO, Vector2.DOWN, Vector2.ZERO]
	var fade: Gradient = Gradient.new()
	fade.set_color(0, Color(1.0, 1.0, 1.0, 0.82))
	fade.set_color(1, Color(1.0, 1.0, 1.0, 0.0))
	for index: int in range(edges.size()):
		var bounds: Rect2 = edges[index]
		var texture: GradientTexture2D = GradientTexture2D.new()
		texture.gradient = fade
		texture.fill_from = starts[index]
		texture.fill_to = ends[index]
		var strip: TextureRect = TextureRect.new()
		strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
		strip.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		strip.texture = texture
		_edge.add_child(strip)
		strip.anchor_left = bounds.position.x
		strip.anchor_top = bounds.position.y
		strip.anchor_right = bounds.end.x
		strip.anchor_bottom = bounds.end.y
		strip.offset_left = 0.0
		strip.offset_top = 0.0
		strip.offset_right = 0.0
		strip.offset_bottom = 0.0
	_edge.modulate.a = 0.0


func _flash_edges(color: Color, intensity: float, duration: float) -> void:
	if is_instance_valid(_flash):
		_flash.kill()
	_edge.modulate = Color(color.r, color.g, color.b, clampf(intensity, 0.0, 1.0))
	_flash = create_tween().set_ignore_time_scale(true)
	_flash.tween_property(_edge, "modulate:a", 0.0, duration).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


func _fill(bar: ColorRect, fraction: float) -> void:
	bar.set_anchor_and_offset(SIDE_RIGHT, fraction, 0.0)


func _bar(parent: Control, tint: Color) -> ColorRect:
	var bar: ColorRect = ColorRect.new()
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.color = tint
	parent.add_child(bar)
	bar.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	return bar


func _panel(parent: Control, anchor: Vector2, bounds: Rect2, opacity: float) -> Panel:
	var panel: Panel = Panel.new()
	var style: StyleBoxFlat = StyleBoxFlat.new()
	style.bg_color = Color(0.026, 0.035, 0.054, opacity)
	style.border_color = Color(0.41, 0.47, 0.53, 0.32)
	style.set_border_width_all(1)
	style.set_corner_radius_all(5)
	panel.add_theme_stylebox_override(&"panel", style)
	_place(panel, parent, anchor, bounds)
	return panel


func _rect(parent: Control, tint: Color, anchor: Vector2, bounds: Rect2) -> ColorRect:
	var rect: ColorRect = ColorRect.new()
	rect.color = tint
	_place(rect, parent, anchor, bounds)
	return rect


func _label(
		parent: Control, caption: String, font_size: int, tint: Color, anchor: Vector2,
		bounds: Rect2, alignment: HorizontalAlignment = HORIZONTAL_ALIGNMENT_CENTER
) -> Label:
	var label: Label = Label.new()
	label.text = caption
	label.horizontal_alignment = alignment
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override(&"font_size", font_size)
	label.add_theme_color_override(&"font_color", tint)
	_place(label, parent, anchor, bounds)
	return label


func _place(control: Control, parent: Control, anchor: Vector2, bounds: Rect2) -> void:
	control.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(control)
	control.anchor_left = anchor.x
	control.anchor_right = anchor.x
	control.anchor_top = anchor.y
	control.anchor_bottom = anchor.y
	control.offset_left = bounds.position.x
	control.offset_right = bounds.end.x
	control.offset_top = bounds.position.y
	control.offset_bottom = bounds.end.y
