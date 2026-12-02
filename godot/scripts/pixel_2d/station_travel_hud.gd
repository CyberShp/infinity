extends "res://scripts/pixel_2d/pixel_hud.gd"

const Layout = preload("res://scripts/pixel_2d/station_layout.gd")
var _area: Label
var _destination: Label
var _route: Panel
var _cursor: ColorRect
var _fighting := false


func setup(assets: Assets) -> void:
	super.setup(assets)
	_hint_controls.text = "[A / D] 沿轨道走    [W / S] 横穿站台    [J] 攻击    [K] 招架    [Space] 闪避    [H] 隐藏提示"
	_route = _panel(_root, Vector2(24, 22), Vector2(247, 82), Color("#18252a"))
	var code := _panel(_route, Vector2(10, 9), Vector2(43, 30), Color("#433b29"))
	_label(code, Vector2(0, 1), Vector2(43, 27), "B2", 19, AMBER, HORIZONTAL_ALIGNMENT_CENTER)
	_area = _label(_route, Vector2(64, 7), Vector2(173, 28), "", 20, TEXT)
	_destination = _label(_route, Vector2(12, 53), Vector2(225, 21), "", 13, MUTED)
	_line(Vector2(13, 45), Vector2(221, 2), EDGE)
	for marker: float in [0.0, 600.0, 1120.0, 1860.0, 2600.0]:
		_line(Vector2(12 + roundf(221.0 * marker / 2600.0), 43), Vector2(3, 6), MUTED)
	_cursor = _line(Vector2(12, 42), Vector2(5, 8), AMBER)
	set_encounter(false)


func _line(at: Vector2, extent: Vector2, tint: Color) -> ColorRect:
	var piece := ColorRect.new()
	piece.mouse_filter = Control.MOUSE_FILTER_IGNORE
	piece.color = tint
	piece.position = at
	piece.size = extent
	_route.add_child(piece)
	return piece


func set_encounter(active: bool) -> void:
	_fighting = active
	_boss_hp.get_parent().visible = active
	_player_hp.get_parent().visible = active
	_ally_hp.get_parent().visible = active
	_skills.get_parent().visible = active
	_route.visible = not active


func update_route(u: float, cleared: bool, at_exit: bool, on_walkway: bool = false) -> void:
	if _fighting:
		return
	var title: String = "跨轨检修栈台" if on_walkway else Layout.ZONES[Layout.zone_index(u)]
	var objective := "沿站台向东  →  中央信号所"
	if on_walkway:
		objective = "沿栈桥返回主站台"
	elif at_exit:
		objective = "[E]  从检修通道离站" if cleared else "通道封锁中  ←  中央信号所"
	elif cleared:
		objective = "沿站台向东  →  检修通道"
	elif u >= 1580:
		objective = "返回中央信号所  ←  检票员"
	_area.text = title
	_destination.text = objective
	_cursor.position.x = 11.0 + roundf(221.0 * clampf(u / 2600.0, 0.0, 1.0))
