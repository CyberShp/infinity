extends RefCounted

const Layout = preload("res://scripts/pixel_2d/station_layout.gd")
const AISLE_DEPTH := 191.0
const ACCESS_OFFSETS := [0.0, -20.0, 20.0, -48.0, 48.0, -86.0, 86.0]


# Check the whole foot shape. Both allies and the larger inspector can use the
# unobstructed central aisle to walk around a seat, column or piece of luggage.
static func direction(body: CharacterBody2D, goal: Vector2) -> Vector2:
	var start: Vector2 = body.global_position
	goal = Layout.route_waypoint(start, goal)
	if _clear(body, start, goal):
		return start.direction_to(goal)
	for waypoint: Vector2 in _aisle_access(body, goal):
		if _clear(body, start, waypoint):
			return start.direction_to(waypoint)
	var entry := _aisle_access(body, start)
	return start.direction_to(entry[0]) if not entry.is_empty() else Vector2.ZERO


static func _aisle_access(body: CharacterBody2D, point: Vector2) -> PackedVector2Array:
	var local: Vector2 = Layout.unproject(point)
	var depth := AISLE_DEPTH if local.y <= Layout.WALK_V_MAX else Layout.WALKWAY.get_center().y
	for offset: float in ACCESS_OFFSETS:
		var u: float = clampf(local.x + offset, Layout.WALK_U_MIN, Layout.WALK_U_MAX)
		var access: Vector2 = Layout.project(u, depth)
		if _clear(body, point, access):
			return PackedVector2Array([access])
	# Immediately behind the signal booth, its wide back wall blocks diagonal
	# routes to the aisle. Walk along the back wall before turning the corner.
	for offset: float in ACCESS_OFFSETS:
		var u: float = clampf(local.x + offset, Layout.WALK_U_MIN, Layout.WALK_U_MAX)
		var corner: Vector2 = Layout.project(u, local.y)
		var access: Vector2 = Layout.project(u, depth)
		if _clear(body, point, corner) and _clear(body, corner, access):
			return PackedVector2Array([corner, access])
	return PackedVector2Array()


static func _clear(body: CharacterBody2D, start: Vector2, finish: Vector2) -> bool:
	if not Layout.clamp_feet(finish).is_equal_approx(finish):
		return false
	if not Layout.route_waypoint(start, finish).is_equal_approx(finish):
		return false
	var query: Transform2D = body.global_transform
	query.origin = start
	return not body.test_move(query, finish - start)
