class_name ModuleDeckOverlay
extends CanvasLayer

signal open_changed(is_open: bool)
signal equipment_changed

const CATALOG: GDScript = preload("res://scripts/combat/loadout_catalog.gd")
const PALE: Color = Color(0.86, 0.92, 0.95)
const CYAN: Color = Color(0.42, 0.88, 0.97)
const GOLD: Color = Color(0.98, 0.76, 0.37)

var loadout: CATALOG.LoadoutState
var player: PlayerController
var is_open: bool = false

var _root: Control
var _slots: Array[Button] = []
var _skills: Dictionary[StringName, Button] = {}
var _weapons: Dictionary[StringName, Button] = {}
var _gears: Dictionary[StringName, Button] = {}
var _selection: Label
var _detail: Label
var _status: Label
var _clear: Button
var _selected: int = 0


func _ready() -> void:
	layer = 20
	process_priority = 100
	set_process(false)
	_root = Control.new()
	add_child(_root)
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE

	var shade: ColorRect = ColorRect.new()
	shade.color = Color(0.01, 0.02, 0.03, 0.50)
	shade.mouse_filter = Control.MOUSE_FILTER_STOP
	_root.add_child(shade)
	shade.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	shade.offset_bottom = 588.0

	var frame: PanelContainer = PanelContainer.new()
	_root.add_child(frame)
	frame.anchor_left = 0.5
	frame.anchor_right = 0.5
	frame.offset_left = -400.0
	frame.offset_right = 400.0
	frame.offset_top = 160.0
	var style: StyleBoxFlat = StyleBoxFlat.new()
	style.bg_color = Color(0.034, 0.053, 0.076, 0.98)
	style.border_color = Color(0.27, 0.55, 0.64)
	style.set_border_width_all(1)
	style.set_corner_radius_all(8)
	style.content_margin_left = 18.0
	style.content_margin_right = 18.0
	style.content_margin_top = 14.0
	style.content_margin_bottom = 14.0
	frame.add_theme_stylebox_override(&"panel", style)
	var body: VBoxContainer = VBoxContainer.new()
	body.add_theme_constant_override(&"separation", 7)
	frame.add_child(body)

	var header: HBoxContainer = _row(body)
	var title: Label = _label(header, "战前整备", 22, PALE)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_button(header, "关闭 [M / B]", set_open.bind(false), 100.0)

	var presets: HBoxContainer = _row(body)
	_label(presets, "配装", 15, GOLD)
	for count: int in [3, 6, 10]:
		_button(presets, "%d 技能" % count, _apply_preset.bind(count), 74.0)
	_selection = _label(presets, "", 14, CYAN)
	_selection.size_flags_horizontal = Control.SIZE_EXPAND_FILL

	var slots: HBoxContainer = _row(body)
	for slot: int in range(10):
		var button: Button = _button(slots, "", _select_slot.bind(slot), 67.0)
		button.custom_minimum_size.y = 48.0
		_slots.append(button)

	var skill_rows: GridContainer = GridContainer.new()
	skill_rows.columns = 5
	skill_rows.add_theme_constant_override(&"h_separation", 7)
	skill_rows.add_theme_constant_override(&"v_separation", 5)
	body.add_child(skill_rows)
	for id: StringName in CATALOG.SKILL_ORDER:
		var skill: Dictionary = CATALOG.SKILLS[id]
		var button: Button = _button(skill_rows, String(skill["name"]), _assign_skill.bind(id), 140.0)
		button.tooltip_text = String(skill["desc"])
		button.mouse_entered.connect(_show_detail.bind(String(skill["desc"])))
		_skills[id] = button
	var actions: HBoxContainer = _row(body)
	_clear = _button(actions, "清空当前槽", _assign_skill.bind(&""), 112.0)
	_status = _label(actions, "", 13, GOLD)
	_detail = _label(body, "", 14, PALE)
	_detail.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS

	var weapons: HBoxContainer = _row(body)
	_label(weapons, "主手", 15, GOLD)
	for id: StringName in CATALOG.PRIMARY_WEAPONS:
		var entry: Dictionary = CATALOG.PRIMARY_WEAPONS[id]
		var button: Button = _button(weapons, String(entry["name"]), _equip_primary.bind(id))
		button.tooltip_text = String(entry["desc"])
		button.mouse_entered.connect(_show_detail.bind(String(entry["desc"])))
		_weapons[id] = button
	var gears: HBoxContainer = _row(body)
	_label(gears, "副手", 15, GOLD)
	for id: StringName in CATALOG.OFFHAND_GEARS:
		var entry: Dictionary = CATALOG.OFFHAND_GEARS[id]
		var button: Button = _button(gears, String(entry["name"]), _equip_offhand.bind(id))
		button.tooltip_text = String(entry["desc"])
		button.mouse_entered.connect(_show_detail.bind(String(entry["desc"])))
		_gears[id] = button

	loadout.changed.connect(_sync)
	_sync()
	hide()


func set_open(value: bool) -> void:
	if value == is_open:
		return
	is_open = value
	visible = value
	HitstopManager.reset_timescale()
	Engine.time_scale = 0.05 if value else 1.0
	set_process(value)
	if value:
		_selected = CombatMath.resolve_module_slot_index(loadout.active_page, 0)
		_status.text = ""
		_select_slot(_selected)
	open_changed.emit(value)


func _process(_delta: float) -> void:
	# Run after hitstop so combat feedback cannot end the deck's slow motion.
	Engine.time_scale = 0.05


func _exit_tree() -> void:
	if is_open:
		Engine.time_scale = 1.0


func _apply_preset(count: int) -> void:
	player.edit_module_preset(count)
	_select_slot(_selected)


func _select_slot(slot: int) -> void:
	_selected = slot
	_status.text = ""
	var current: StringName = loadout.module_slots[slot]
	_detail.text = "选择下方技能，或点击已装备的技能与当前槽交换。" if current == &"" else String(
		CATALOG.SKILLS[current]["desc"])
	_sync()


func _assign_skill(id: StringName) -> void:
	if player.edit_module_slot(_selected, id):
		_select_slot(_selected)
	else:
		_status.text = "至少保留 1 个技能"


func _equip_primary(id: StringName) -> void:
	if loadout.set_primary_weapon(id):
		equipment_changed.emit()


func _equip_offhand(id: StringName) -> void:
	if loadout.set_offhand_gear(id):
		equipment_changed.emit()


func _show_detail(detail: String) -> void:
	_detail.text = detail


func _sync() -> void:
	_selection.text = "已装 %d/10 · 当前槽 %d" % [loadout.count_equipped_skills(), _selected + 1]
	for slot: int in range(_slots.size()):
		var id: StringName = loadout.module_slots[slot]
		var caption: String = "空槽" if id == &"" else String(CATALOG.SKILLS[id]["short"])
		_slots[slot].text = "%d%s\n%s" % [slot + 1, " 封" if loadout.slot_sealed_timers[slot] > 0.0 else "", caption]
		_slots[slot].modulate = CYAN if slot == _selected else PALE
	for id: StringName in _skills:
		_skills[id].modulate = CYAN if loadout.find_skill_slot(id) >= 0 else PALE
	for id: StringName in _weapons:
		_weapons[id].modulate = GOLD if id == loadout.primary_weapon_id else PALE
	for id: StringName in _gears:
		_gears[id].modulate = GOLD if id == loadout.offhand_gear_id else PALE
	_clear.disabled = loadout.module_slots[_selected] == &"" or loadout.count_equipped_skills() <= 1


func _row(parent: BoxContainer) -> HBoxContainer:
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override(&"separation", 7)
	parent.add_child(row)
	return row


func _label(parent: Container, caption: String, font_size: int, tint: Color) -> Label:
	var label: Label = Label.new()
	label.text = caption
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_color_override(&"font_color", tint)
	label.add_theme_font_size_override(&"font_size", font_size)
	parent.add_child(label)
	return label


func _button(parent: Container, caption: String, action: Callable, width: float = 0.0) -> Button:
	var button: Button = Button.new()
	button.text = caption
	button.focus_mode = Control.FOCUS_NONE
	button.custom_minimum_size = Vector2(width, 30.0)
	button.add_theme_font_size_override(&"font_size", 14)
	button.pressed.connect(action)
	parent.add_child(button)
	return button
