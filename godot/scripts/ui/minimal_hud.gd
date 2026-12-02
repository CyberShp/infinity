class_name MinimalHud
extends CanvasLayer

const IMPACT_SHADER: Shader = preload("res://shaders/impact_invert.gdshader")
const IMPACT_PHASE_USEC: int = 33_000

const CATALOG: GDScript = preload("res://scripts/combat/loadout_catalog.gd")
const PALE: Color = Color(0.85, 0.90, 0.94)
const CYAN: Color = Color(0.30, 0.81, 0.94)
const CRIMSON: Color = Color(0.79, 0.13, 0.22)
const GOLD: Color = Color(0.96, 0.69, 0.28)
const ALLY_PORTRAIT: Texture2D = preload("res://assets/portraits/lujin.webp")

var ally: AllyLuJinAI
var arena: TrainingHallBuilder
var player: PlayerController
var loadout: CATALOG.LoadoutState

var _player_panel: Panel
var _module_panel: Panel
var _ticket: Label
var _noise_status: Label
var _module_header: Label
var _offpage: Label
var _skill_names: Array[Label] = []
var _skill_keys: Array[Label] = []
var _skill_status: Array[Label] = []
var _gear: Label
var _items: Array[Label] = []
var _rule_badge: Label
var _broadcast: Panel
var _broadcast_title: Label
var _broadcast_subtitle: Label
var _broadcast_detail: String = ""
var _impact: ColorRect
var _impact_material: ShaderMaterial
var _impact_phase: int = -1
var _impact_phase_started: int = 0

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


func _ready() -> void:
	layer = 12
	_root = Control.new()
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_build_edge_flash()
	_build_player_stats()
	_build_ally_stats(_player_panel)
	_build_boss_stats()
	_build_modules()
	_build_controls()
	_build_result()
	_impact = ColorRect.new()
	_impact.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_impact_material = ShaderMaterial.new()
	_impact_material.shader = IMPACT_SHADER
	_impact.material = _impact_material
	_root.add_child(_impact)
	_root.move_child(_impact, 0)
	_impact.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_impact.hide()
	RenderingServer.frame_pre_draw.connect(_advance_impact_frame)
	HitstopManager.screen_flash_requested.connect(_flash_edges)


func toggle_hints() -> void:
	_hints.visible = not _hints.visible


func prepare_capture(impact_only: bool = false) -> void:
	_fps.hide()
	if impact_only:
		for child: Control in _root.get_children():
			if child != _impact:
				child.hide()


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


func update_noise(noise: float, silent: bool, crouching: bool) -> void:
	var stance: String = " · 潜行" if crouching else ""
	_noise_status.text = "声纹 %s %02d%s" % ["静默" if silent else "暴露", roundi(noise), stance]
	_noise_status.add_theme_color_override(&"font_color", CYAN if silent else GOLD)


func set_rule_state(phase: int, shell_active: bool, paradox_exposed: bool) -> void:
	var badge: String = "悖论暴露" if paradox_exposed else ("规则护壳" if shell_active else "试炼体")
	_rule_badge.text = "%d 阶 · %s" % [phase, badge]
	_rule_badge.add_theme_color_override(&"font_color", CYAN if paradox_exposed else GOLD)


func set_mimic_broadcast(active: bool, title: String, subtitle: String) -> void:
	_broadcast.visible = active
	_broadcast_title.text = title
	_broadcast_detail = subtitle


func trigger_impact_frame() -> void:
	if DisplayServer.get_name() == "headless":
		return
	hold_impact_for_capture(0)
	_impact_phase = 0
	_impact_phase_started = 0


func hold_impact_for_capture(phase: int) -> void:
	_impact_phase = -1
	_set_impact_phase(phase)
	_impact.show()


func _advance_impact_frame() -> void:
	if _impact_phase < 0:
		return
	var now: int = Time.get_ticks_usec()
	if _impact_phase_started == 0:
		_impact_phase_started = now
		return
	if now - _impact_phase_started < IMPACT_PHASE_USEC:
		return
	# Change phases at the render boundary so a slow frame cannot skip either image.
	if _impact_phase == 0:
		_impact_phase = 1
		_impact_phase_started = now
		_set_impact_phase(1)
	else:
		_impact_phase = -1
		_impact.hide()


func _set_impact_phase(phase: int) -> void:
	_impact_material.set_shader_parameter(&"u_phase", phase)
	_impact_material.set_shader_parameter(&"u_strength", 1.0)


func reset_duel() -> void:
	_result.hide()
	set_mimic_broadcast(false, "", "")
	_impact_phase = -1
	_impact.hide()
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
		var rects: Array[Rect2] = []
		if visible:
			rects.assign([
				_player_panel.get_global_rect().grow(6.0),
				_boss_panel.get_global_rect().grow(6.0),
				_module_panel.get_global_rect().grow(6.0),
			])
			if _broadcast.visible:
				rects.append(_broadcast.get_global_rect().grow(6.0))
			if _hints.visible:
				rects.append(_hints.get_global_rect().grow(6.0))
		arena.keep_signs_clear_of_hud_rects(camera, rects)
	_update_modules()
	if _broadcast.visible:
		var gear: Dictionary = CATALOG.OFFHAND_GEARS[loadout.offhand_gear_id]
		_broadcast_subtitle.text = _broadcast_detail if bool(gear["reveals_broadcast"]) else "43.2Hz · 信号干扰"
		var tick: float = floorf(float(Time.get_ticks_msec()) / 52.0)
		_broadcast_title.position.x = 7.0 + (3.0 * sin(tick * 9.1) if fposmod(tick, 11.0) < 2.0 else 0.0)
	_posture_fill.color = GOLD.lerp(Color(1.0, 0.93, 0.73), 0.55 + 0.45 * sin(_posture_phase)) if _posture_broken else GOLD
	_fps_delay -= delta
	if _fps_delay <= 0.0:
		var fps: int = int(Engine.get_frames_per_second())
		_fps.text = "%d FPS  ·  [H] 操作" % fps if fps >= 10 else "[H] 操作"
		_fps_delay = 0.25


func _build_player_stats() -> void:
	_player_panel = _panel(_root, Vector2.ZERO, Rect2(26, 24, 236, 134), 0.88)
	_label(_player_panel, "生 命", 12, PALE, Vector2.ZERO, Rect2(9, 5, 37, 17), HORIZONTAL_ALIGNMENT_LEFT)
	var hp_track: ColorRect = _rect(_player_panel, Color(0.24, 0.29, 0.33), Vector2.ZERO, Rect2(48, 10, 176, 9))
	_hp_trail = _bar(hp_track, Color(0.91, 0.95, 1.0))
	_hp_fill = _bar(hp_track, Color(0.80, 0.20, 0.29))
	_label(_player_panel, "体 力", 12, PALE, Vector2.ZERO, Rect2(9, 24, 37, 17), HORIZONTAL_ALIGNMENT_LEFT)
	var stamina_track: ColorRect = _rect(_player_panel, Color(0.12, 0.20, 0.25), Vector2.ZERO, Rect2(48, 31, 176, 5))
	_stamina_fill = _bar(stamina_track, CYAN)
	_ticket = _label(_player_panel, "车票 ○○○", 13, GOLD, Vector2.ZERO, Rect2(9, 44, 90, 19), HORIZONTAL_ALIGNMENT_LEFT)
	_noise_status = _label(_player_panel, "", 12, CYAN, Vector2.ZERO, Rect2(102, 44, 125, 19), HORIZONTAL_ALIGNMENT_LEFT)
	_streak = _label(_player_panel, "", 12, GOLD, Vector2.ZERO, Rect2(9, 109, 210, 17), HORIZONTAL_ALIGNMENT_LEFT)
	_streak.hide()


func _build_ally_stats(parent: Panel) -> void:
	var panel: Panel = _panel(parent, Vector2.ZERO, Rect2(8, 66, 220, 39), 0.84)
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
		if _rescue_arrow.position.x > 256.0:
			_rescue_arrow.position.y = minf(_rescue_arrow.position.y, 585.0)
		_rescue_arrow.rotation = direction.angle()
		_rescue_arrow.modulate.a = 0.62 + 0.28 * sin(_posture_phase * 1.1)


func _build_boss_stats() -> void:
	var panel: Panel = _panel(_root, Vector2(0.5, 0), Rect2(-231, 24, 462, 57), 0.76)
	_boss_panel = panel
	_label(panel, "零号检票员", 16, PALE, Vector2.ZERO, Rect2(16, 3, 140, 21), HORIZONTAL_ALIGNMENT_LEFT)
	_rule_badge = _label(panel, "", 13, GOLD, Vector2.ZERO, Rect2(238, 4, 208, 20), HORIZONTAL_ALIGNMENT_RIGHT)
	set_rule_state(1, false, false)
	var health: ColorRect = _rect(panel, Color(0.22, 0.12, 0.17), Vector2.ZERO, Rect2(16, 31, 430, 9))
	_boss_trail = _bar(health, Color(1.0, 0.64, 0.66))
	_boss_fill = _bar(health, CRIMSON)
	var stagger: ColorRect = _rect(panel, Color(0.20, 0.16, 0.13), Vector2.ZERO, Rect2(16, 45, 430, 3))
	_posture_fill = _bar(stagger, GOLD)
	_fill(_posture_fill, 0.0)


	_broadcast = _panel(_root, Vector2(0.5, 0), Rect2(-290, 89, 580, 57), 0.94)
	_broadcast_title = _label(_broadcast, "", 16, Color(0.49, 1.0, 0.74),
		Vector2.ZERO, Rect2(7, 4, 566, 25))
	_broadcast_subtitle = _label(_broadcast, "", 13, PALE, Vector2.ZERO, Rect2(7, 30, 566, 19))
	_broadcast.hide()


func _build_modules() -> void:
	_module_panel = _panel(_root, Vector2(0, 1), Rect2(20, -186, 238, 168), 0.90)
	_module_header = _label(_module_panel, "", 13, PALE, Vector2.ZERO, Rect2(7, 4, 224, 20))
	_offpage = _label(_module_panel, "", 12, CYAN, Vector2.ZERO, Rect2(8, 24, 222, 16), HORIZONTAL_ALIGNMENT_LEFT)
	for index: int in range(5):
		var card: Panel = _panel(_module_panel, Vector2.ZERO, Rect2(8 + index * 45, 44, 42, 55), 0.98)
		_skill_keys.append(_label(card, "", 12, PALE, Vector2.ZERO, Rect2(0, 2, 42, 15)))
		_skill_names.append(_label(card, "", 14, CYAN, Vector2.ZERO, Rect2(0, 17, 42, 19)))
		_skill_status.append(_label(card, "", 11, PALE, Vector2.ZERO, Rect2(0, 36, 42, 15)))
	var gear_panel: Panel = _panel(_module_panel, Vector2.ZERO, Rect2(8, 103, 222, 22), 0.94)
	_gear = _label(gear_panel, "", 13, GOLD, Vector2.ZERO, Rect2(6, 1, 210, 20), HORIZONTAL_ALIGNMENT_LEFT)
	for index: int in range(4):
		var pill: Panel = _panel(_module_panel, Vector2.ZERO, Rect2(8 + index * 56, 129, 54, 31), 0.94)
		_items.append(_label(pill, "", 11, PALE, Vector2.ZERO, Rect2(0, 0, 54, 31)))
	_update_modules()


func _update_modules() -> void:
	var page: int = loadout.active_page
	var punches: int = loadout.ticket_punches
	_ticket.text = "车票 " + "●".repeat(punches) + "○".repeat(3 - punches)
	_ticket.modulate = Color(1.0, 0.50, 0.46) if punches >= 2 else Color.WHITE
	_module_header.text = "%s [Tab] [M整备 %d/10]" % [
		"【剑枢 1-5】" if page == 0 else "【阵枢 6-10】", loadout.count_equipped_skills(),
	]
	var pips: String = "阵枢 " if page == 0 else "剑枢 "
	for index: int in range(5):
		var slot: int = CombatMath.resolve_module_slot_index(page, index)
		var other: int = CombatMath.resolve_module_slot_index(1 - page, index)
		var skill_id: StringName = loadout.module_slots[slot]
		var key: String = str(slot + 1) if slot < 9 else "0"
		_skill_keys[index].text = key
		_skill_names[index].text = "—" if skill_id == &"" else String(CATALOG.SKILLS[skill_id]["short"])
		var sealed: bool = loadout.slot_sealed_timers[slot] > 0.0
		var cooldown: float = loadout.slot_cooldowns[slot]
		var recall: bool = skill_id == &"star_blink" and is_instance_valid(player) and player.has_blink_recall()
		_skill_status[index].text = "封" if sealed else (
			"召回" if recall else ("%.1fs" % cooldown if cooldown > 0.0 else ""))
		_skill_status[index].add_theme_color_override(&"font_color", Color(1.0, 0.41, 0.39) if sealed else PALE)
		if loadout.module_slots[other] == &"":
			pips += "○ "
		elif loadout.slot_sealed_timers[other] > 0.0:
			pips += "× "
		else:
			pips += "● " if loadout.slot_cooldowns[other] <= 0.0 else "◐ "
	_offpage.text = pips
	var gear: Dictionary = CATALOG.OFFHAND_GEARS[loadout.offhand_gear_id]
	_gear.text = "[F] %s   %s" % [
		gear["name"], "%.1fs" % loadout.gear_cooldown if loadout.gear_cooldown > 0.0 else "就绪"]
	for index: int in range(loadout.belt_items.size()):
		var item: Dictionary = CATALOG.ITEMS[loadout.belt_items[index]]
		var selected: bool = index == loadout.selected_item_slot
		_items[index].text = "%s%s
%s ×%d" % [
			item["key_label"], " [Q]" if selected else "", item["short"], loadout.item_charges[index]]
		var tint: Color = item["color"] if selected else PALE
		_items[index].add_theme_color_override(&"font_color", tint)
		_items[index].modulate.a = 1.0 if loadout.item_charges[index] > 0 else 0.48


func _build_controls() -> void:
	_fps = _label(_root, "[H] 操作", 14, Color(0.82, 0.87, 0.91, 0.82),
		Vector2(1, 0), Rect2(-220, 26, 192, 22), HORIZONTAL_ALIGNMENT_RIGHT)
	_hints = _panel(_root, Vector2(1, 0), Rect2(-324, 58, 298, 136), 0.90)
	_label(_hints, "方向键/WASD 移动 · Shift 潜行
左键/J 剑击 · 右键/K 弹反 · 空格 闪避
E 救援 · R 九锋 · F5/退格 重开
[T] 沧溟四式·水浪连斩
Alt+1–5 直用阵枢 · [ / ] 切换 [Q] 道具",
		13, PALE, Vector2.ZERO, Rect2(7, 5, 284, 126))
	_hints.hide()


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
		Rect2(0, 0, 0.10, 1), Rect2(0.90, 0, 0.10, 0), Rect2(0, 0, 1, 0.10),
	]
	var starts: Array[Vector2] = [Vector2.ZERO, Vector2.RIGHT, Vector2.ZERO]
	var ends: Array[Vector2] = [Vector2.RIGHT, Vector2.ZERO, Vector2.DOWN]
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
		strip.offset_bottom = 620.0 if index == 1 else 0.0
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
