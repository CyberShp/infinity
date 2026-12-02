extends CanvasLayer

const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const Player = preload("res://scripts/pixel_2d/pixel_player.gd")
const Ally = preload("res://scripts/pixel_2d/pixel_ally_lujin.gd")
const Boss = preload("res://scripts/pixel_2d/pixel_boss_inspector.gd")
const INK := Color("#101a24")
const EDGE := Color("#41606c")
const TEXT := Color("#dbe8eb")
const MUTED := Color("#95afba")
const CYAN := Color("#74dfeb")
const AMBER := Color("#edbd73")
const RED := Color("#f27581")

var _player_hp: ProgressBar
var _stamina: ProgressBar
var _ally_hp: ProgressBar
var _boss_hp: ProgressBar
var _posture: ProgressBar
var _player_values: Label
var _ally_status: Label
var _boss_values: Label
var _exposure: Label
var _skills: Label
var _weapon_labels: Array[Label] = []
var _broadcast_panel: Panel
var _broadcast: Label
var _hints: Panel
var _hint_controls: Label
var _summary: Control
var _summary_title: Label
var _summary_detail: Label
var _root: Control


func setup(assets: Assets) -> void:
	layer = 10
	_root = Control.new()
	_root.name = "StationHUD"
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var player_panel: Panel = _panel(_root, Vector2(20, 18), Vector2(253, 85))
	_portrait(player_panel, assets.slice("portraits", "linche"), Vector2(6, 10), 64)
	_label(player_panel, Vector2(79, 5), Vector2(168, 24), "林彻  /  LIN CHE", 17, TEXT)
	_player_values = _label(player_panel, Vector2(79, 28), Vector2(168, 15), "", 12, TEXT)
	_player_hp = _bar(player_panel, Vector2(79, 49), 160, Color("#82cda9"), Player.MAX_HP)
	_stamina = _bar(player_panel, Vector2(79, 60), 160, CYAN, Player.MAX_STAMINA)
	_exposure = _label(player_panel, Vector2(79, 68), Vector2(170, 16), "", 11, AMBER)

	var ally_panel: Panel = _panel(_root, Vector2(20, 110), Vector2(218, 73))
	_portrait(ally_panel, assets.slice("portraits", "lujin"), Vector2(4, 5), 64)
	_label(ally_panel, Vector2(75, 6), Vector2(136, 21), "陆烬  /  LU JIN", 15, AMBER)
	_ally_status = _label(ally_panel, Vector2(75, 29), Vector2(140, 18), "", 12, TEXT)
	_ally_hp = _bar(ally_panel, Vector2(75, 53), 131, AMBER, Ally.MAX_HP)

	var boss_panel: Panel = _panel(_root, Vector2(-333, 18), Vector2(313, 80))
	boss_panel.set_anchor(SIDE_LEFT, 1.0, true)
	boss_panel.set_anchor(SIDE_RIGHT, 1.0, true)
	_portrait(boss_panel, assets.slice("portraits", "inspector"), Vector2(5, 8), 64)
	_label(boss_panel, Vector2(75, 5), Vector2(223, 24), "零号检票员", 18, TEXT)
	_boss_values = _label(boss_panel, Vector2(75, 30), Vector2(223, 17), "", 12, MUTED)
	_boss_hp = _bar(boss_panel, Vector2(75, 51), 225, RED, Boss.MAX_HP)
	_posture = _bar(boss_panel, Vector2(75, 64), 225, AMBER, Boss.MAX_POSTURE)

	_broadcast_panel = _panel(_root, Vector2(-218, 19), Vector2(436, 34), Color("#40282a"))
	_broadcast_panel.set_anchor(SIDE_LEFT, 0.5, true)
	_broadcast_panel.set_anchor(SIDE_RIGHT, 0.5, true)
	_broadcast = _label(_broadcast_panel, Vector2(5, 5), Vector2(426, 23), "", 15, Color("#ffd2ba"), HORIZONTAL_ALIGNMENT_CENTER)
	_broadcast_panel.hide()

	var loadout: Panel = _panel(_root, Vector2(-602, -80), Vector2(582, 62))
	for side: Side in [SIDE_LEFT, SIDE_RIGHT, SIDE_TOP, SIDE_BOTTOM]:
		loadout.set_anchor(side, 1.0, true)
	for index: int in range(Player.DEFAULT_LOADOUT.size()):
		var option: Label = _label(loadout, Vector2([10, 166, 389][index], 5), Vector2([151, 218, 183][index], 25),
			"", 15, TEXT)
		_weapon_labels.append(option)
	_skills = _label(loadout, Vector2(9, 33), Vector2(458, 21), "", 13, MUTED)

	_hints = _panel(_root, Vector2(20, -49), Vector2(667, 31))
	_hints.set_anchor(SIDE_TOP, 1.0, true)
	_hints.set_anchor(SIDE_BOTTOM, 1.0, true)
	_hint_controls = _label(_hints, Vector2(8, 4), Vector2(651, 22),
		"[WASD / ↑↓←→] 移动   [Shift] 潜行   [J / 左键] 攻击   [K / 右键] 招架   [Space] 闪避   [H] 隐藏", 13, TEXT)

	_create_summary()


func update_player(player: Player) -> void:
	_player_hp.value = player.hp
	_stamina.value = player.stamina
	_player_values.text = "生命 %d / %d     体力 %d" % [player.hp, Player.MAX_HP, roundi(player.stamina)]
	_exposure.text = "黄线暴露 · 检票员优先锁定" if player.yellow_exposure else ""
	var seal: String = "%ds" % ceili(player.seal_cooldown) if player.seal_cooldown > 0.0 else "剑印 / 救援"
	var sanctuary: String = "%ds" % ceili(player.sanctuary_cooldown) if player.sanctuary_cooldown > 0.0 else "九锋镇界"
	_skills.text = "[E] %s      [R] %s" % [seal, sanctuary]


func update_ally(ally: Ally) -> void:
	_ally_hp.value = ally.hp
	_ally_status.text = "%d / %d  ·  %s" % [ally.hp, Ally.MAX_HP, ally.status()]
	_ally_status.add_theme_color_override("font_color", RED if ally.downed or ally.lost else TEXT)


func update_boss(boss: Boss) -> void:
	_boss_hp.value = boss.hp
	_posture.value = boss.posture
	_boss_values.text = "%d / %d    %s" % [boss.hp, Boss.MAX_HP, "架势崩解" if boss.broken else "架势 %d%%" % roundi(boss.posture)]


func show_weapon(slot: int, player: Player) -> void:
	for index: int in range(_weapon_labels.size()):
		_weapon_labels[index].text = "[%d] %s" % [index + 1, player.slot_weapon_name(index)]
		_weapon_labels[index].add_theme_color_override("font_color", CYAN if slot == index else MUTED)


func broadcast(message: String) -> void:
	_broadcast.text = "B2  /  " + message
	_broadcast_panel.visible = not message.is_empty()


func toggle_hints() -> void:
	_hints.visible = not _hints.visible


func frame_capture(closeup: bool) -> void:
	_root.visible = not closeup


func show_summary(victory: bool, ally_status: String) -> void:
	_summary_title.text = "零号站台 · 通关" if victory else "检票失败"
	_summary_title.add_theme_color_override("font_color", CYAN if victory else RED)
	_summary_detail.text = ("检票员已击破" if victory else "林彻失去战斗能力") + "    /    陆烬" + ally_status
	_summary.show()


func _create_summary() -> void:
	var shade := ColorRect.new()
	shade.color = Color(0.02, 0.04, 0.07, 0.74)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(shade)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_summary = shade
	var card: Panel = _panel(shade, Vector2(-232, -96), Vector2(464, 192))
	for side: Side in [SIDE_LEFT, SIDE_TOP, SIDE_RIGHT, SIDE_BOTTOM]:
		card.set_anchor(side, 0.5, true)
	_summary_title = _label(card, Vector2(18, 25), Vector2(428, 45), "", 32, TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	_summary_detail = _label(card, Vector2(14, 83), Vector2(436, 30), "", 17, TEXT, HORIZONTAL_ALIGNMENT_CENTER)
	_label(card, Vector2(14, 136), Vector2(436, 25), "[F5] / [Enter] 重新挑战", 16, MUTED, HORIZONTAL_ALIGNMENT_CENTER)
	shade.hide()


func _panel(parent: Control, at: Vector2, extent: Vector2, fill: Color = INK) -> Panel:
	var panel := Panel.new()
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.position = at
	panel.size = extent
	panel.add_theme_stylebox_override("panel", _box(Color(fill, 0.84), EDGE))
	parent.add_child(panel)
	return panel


func _portrait(parent: Control, portrait: Texture2D, at: Vector2, extent: int) -> void:
	var picture := TextureRect.new()
	picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	picture.texture = portrait
	picture.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.position = at
	picture.size = Vector2.ONE * extent
	parent.add_child(picture)


func _bar(parent: Control, at: Vector2, width: float, tint: Color, capacity: float) -> ProgressBar:
	var bar := ProgressBar.new()
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.show_percentage = false
	bar.max_value = capacity
	bar.position = at
	bar.size = Vector2(width, 6)
	bar.add_theme_stylebox_override("background", _box(Color("#202e38"), Color("#2e434e")))
	bar.add_theme_stylebox_override("fill", _box(tint, tint))
	parent.add_child(bar)
	return bar


func _label(parent: Control, at: Vector2, extent: Vector2, message: String, point_size: int,
		tint: Color, align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var label := Label.new()
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.position = at
	label.size = extent
	label.text = message
	label.horizontal_alignment = align
	label.add_theme_font_size_override("font_size", point_size)
	label.add_theme_color_override("font_color", tint)
	parent.add_child(label)
	return label


func _box(fill: Color, border: Color) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = fill
	box.border_color = border
	box.set_border_width_all(1)
	box.anti_aliasing = false
	return box
