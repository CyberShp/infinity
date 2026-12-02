extends RefCounted

# u runs along the rails. v runs from the far platform edge to the near one.
const ORIGIN := Vector2(160, 1020)
# One square metre has two 16 × 8 diagonals on the native pixel grid.
const UNITS_PER_METER := 16
const HEIGHT_PX_PER_METER := 20
const ALONG := Vector2(1.0, -0.5)
const ACROSS := Vector2(1.0, 0.5)
const DEPTH_ORIGIN := 172.0
const WALK_U_MIN := 8.0
const WALK_U_MAX := 2592.0
const WALK_V_MIN := 94.0
const WALK_V_MAX := 250.0
const PLATFORM := Rect2(8, 94, 2584, 156)
const GANTRIES := [Rect2(1796, 250, 46, 95), Rect2(2020, 250, 46, 95)]
const WALKWAY := Rect2(1775, 338, 315, 54)
const ZONES := ["西侧到发线", "候车区", "中央信号所", "东端检修区"]


static func project(u: float, v: float) -> Vector2:
	return ORIGIN + ALONG * u + ACROSS * (v - DEPTH_ORIGIN)


static func unproject(point: Vector2) -> Vector2:
	var local := point - ORIGIN
	var determinant := ALONG.cross(ACROSS)
	return Vector2(local.cross(ACROSS), ALONG.cross(local)) / determinant + Vector2(0, DEPTH_ORIGIN)


static func _inside_rect(uv: Vector2, rect: Rect2) -> Vector2:
	return uv.clamp(rect.position, rect.end)


static func clamp_feet(point: Vector2) -> Vector2:
	var uv := unproject(point)
	var best := _inside_rect(uv, PLATFORM)
	if best.is_equal_approx(uv):
		return point
	var distance := project(best.x, best.y).distance_squared_to(point)
	for rect: Rect2 in [GANTRIES[0], GANTRIES[1], WALKWAY]:
		var candidate := _inside_rect(uv, rect)
		var d := project(candidate.x, candidate.y).distance_squared_to(point)
		if d < distance:
			best = candidate
			distance = d
	return project(best.x, best.y)


static func yellow_exposed(point: Vector2) -> bool:
	var uv := unproject(point)
	if uv.y <= WALK_V_MIN + 11.0:
		return true
	if uv.y < WALK_V_MAX - 11.0 or uv.y > WALK_V_MAX + 0.01:
		return false
	for bridge: Rect2 in GANTRIES:
		if uv.x >= bridge.position.x and uv.x <= bridge.end.x:
			return false
	return true


# Only the gap between the two decks can interrupt a straight ground segment.
# Both intersections with that band must belong to the same bridge.
static func _has_floor_between(a: Vector2, b: Vector2) -> bool:
	var low := PLATFORM.end.y
	var high := WALKWAY.position.y
	if maxf(a.y, b.y) <= low or minf(a.y, b.y) >= high:
		return true
	var first := a.x
	var last := b.x
	if not is_equal_approx(a.y, b.y):
		first = lerpf(a.x, b.x, clampf((low - a.y) / (b.y - a.y), 0, 1))
		last = lerpf(a.x, b.x, clampf((high - a.y) / (b.y - a.y), 0, 1))
	for bridge: Rect2 in GANTRIES:
		if minf(first, last) >= bridge.position.x and maxf(first, last) <= bridge.end.x:
			return true
	return false


static func route_waypoint(start: Vector2, goal: Vector2) -> Vector2:
	# Projecting the east end back to UV can put an exact deck edge a fraction
	# of a millipixel in the gap. Both legs must agree on which deck owns it.
	var a := unproject(start).snappedf(1.0 / 1024.0)
	var b := unproject(goal).snappedf(1.0 / 1024.0)
	if _has_floor_between(a, b):
		return goal
	var best_bridge: Rect2 = GANTRIES[0]
	var cost := INF
	for bridge: Rect2 in GANTRIES:
		var mid := bridge.get_center().x
		var travel := absf(a.x - mid) + absf(b.x - mid)
		if a.y > PLATFORM.end.y and a.y < WALKWAY.position.y:
			travel = absf(a.x - mid)
		elif b.y > PLATFORM.end.y and b.y < WALKWAY.position.y:
			travel = absf(b.x - mid)
		if travel < cost:
			cost = travel
			best_bridge = bridge
	var axis := best_bridge.get_center().x
	var inside_y := PLATFORM.end.y - 8.0
	var outside_y := WALKWAY.position.y + 8.0
	if a.y > PLATFORM.end.y and a.y < WALKWAY.position.y:
		var towards_main := b.y <= PLATFORM.end.y or (b.y < WALKWAY.position.y and a.y + b.y < PLATFORM.end.y + WALKWAY.position.y)
		return project(axis, inside_y if towards_main else outside_y)
	var from_main := a.y <= PLATFORM.end.y
	var far_end := Vector2(axis, outside_y if from_main else inside_y)
	if _has_floor_between(a, far_end):
		return project(far_end.x, far_end.y)
	return project(axis, inside_y if from_main else outside_y)


static func zone_index(u: float) -> int:
	if u < 600.0:
		return 0
	if u < 1120.0:
		return 1
	if u < 1860.0:
		return 2
	return 3
