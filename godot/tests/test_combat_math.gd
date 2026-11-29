extends SceneTree

const MATH = preload("res://scripts/combat/combat_math.gd")
const SFX = preload("res://scripts/combat/sfx_synth.gd")
const ATOMIC_WRITER = preload("res://scripts/tools/atomic_file_writer.gd")
const ORIGIN: Vector3 = Vector3.ZERO
const FORWARD: Vector3 = Vector3.BACK

var _passed: int = 0
var _failed: int = 0


func _initialize() -> void:
	_test_arc()
	_test_corridor()
	_test_parry()
	_test_lunge_parry()
	_test_sword_seal_radius()
	_test_damage()
	_test_knockback()
	_test_angle_lerp()
	_test_combo()
	_test_audio_loop_end()
	_test_atomic_file_writer()

	if _failed == 0:
		print("PASS combat_math (%d checks)" % _passed)
		quit(0)
	else:
		printerr("FAIL combat_math (%d passed, %d failed)" % [_passed, _failed])
		quit(1)


func _test_arc() -> void:
	_check(MATH.is_in_arc(ORIGIN, FORWARD, Vector3(0, 6, 2), 3.0, 45.0), "arc ignores elevation")
	_check(not MATH.is_in_arc(ORIGIN, FORWARD, Vector3.FORWARD, 3.0, 45.0), "arc rejects behind")
	_check(not MATH.is_in_arc(ORIGIN, FORWARD, FORWARD * 3.1, 3.0, 45.0), "arc rejects out of range")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, Vector3(1, 0, 1), 3.0, 45.0), "arc includes angle boundary")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, FORWARD * 3.25, 3.0, 45.0, 0.26), "arc includes range radius")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, Vector3(1.2, 0, 1), 3.0, 45.0, 0.20), "arc includes angular radius")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, ORIGIN, 3.0, 45.0), "arc accepts coincident points")
	_check(not MATH.is_in_arc(ORIGIN, ORIGIN, FORWARD, 3.0, 45.0), "arc rejects undefined forward")
	_check(MATH.is_in_arc(ORIGIN, FORWARD, FORWARD * 3.0, 3.0, 45.0), "arc includes range boundary")
	var corner_rad: float = deg_to_rad(70.0)
	var corner_target: Vector3 = Vector3(sin(corner_rad) * 4.52, 0.0, cos(corner_rad) * 4.52)
	_check(not MATH.is_in_arc(ORIGIN, FORWARD, corner_target, 4.1, 65.0, 0.43), "arc rejects outer corner beyond sector distance")
	var edge_touch: Vector3 = Vector3(sin(corner_rad) * 4.1, 0.0, cos(corner_rad) * 4.1)
	_check(MATH.is_in_arc(ORIGIN, FORWARD, edge_touch, 4.1, 65.0, 0.43), "arc accepts circle touching sector corner")


func _test_corridor() -> void:
	_check(MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(0, 2, 3), 5.0, 1.0), "corridor centerline")
	_check(MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(1, 0, 4), 5.0, 1.0), "corridor lateral boundary")
	_check(not MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(1.01, 0, 4), 5.0, 1.0), "corridor beyond width")
	_check(not MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(0, 0, -0.1), 5.0, 1.0), "corridor behind origin")
	_check(not MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(0, 0, 5.1), 5.0, 1.0), "corridor beyond length")
	_check(MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(1.2, 0, 5.2), 5.0, 1.0, 0.30), "corridor circle corner touch")
	_check(not MATH.is_in_corridor(ORIGIN, FORWARD, Vector3(1.2, 0, 5.2), 5.0, 1.0, 0.25), "corridor rejects short circle corner")
	_check(MATH.is_in_corridor(ORIGIN, Vector3.RIGHT, Vector3(3, 0, 0.8), 5.0, 1.0), "corridor rotates with forward")


func _test_parry() -> void:
	_check(MATH.classify_parry(-0.01) == "miss", "parry negative elapsed")
	_check(MATH.classify_parry(0.0) == "perfect", "parry starts immediately")
	_check(MATH.classify_parry(0.24) == "perfect", "parry includes perfect boundary")
	_check(MATH.classify_parry(0.2401) == "guard", "guard starts after perfect boundary")
	_check(MATH.classify_parry(0.42) == "guard", "guard includes final boundary")
	_check(MATH.classify_parry(0.4201) == "miss", "outside guard is a miss")
	_check(MATH.classify_parry(0.10, 0.07, 0.11) == "guard", "parry honors supplied windows")


func _test_damage() -> void:
	_check(MATH.compute_damage(20.0, false, false) == 20, "normal damage")
	_check(MATH.compute_damage(20.0, false, true) == 29, "parry damage")
	_check(MATH.compute_damage(20.0, true, false) == 40, "posture damage")
	_check(MATH.compute_damage(20.0, true, true) == 44, "stacked damage cap")
	_check(MATH.compute_damage(-20.0, true, true) == 0, "damage cannot heal")


func _test_lunge_parry() -> void:
	const DT: float = 1.0 / 60.0
	const SPEED: float = 15.5
	const REACH: float = 0.88
	const RADIUS: float = 0.43
	const PERFECT: float = 0.24
	for distance: float in [2.0, 4.25, 6.0]:
		var first_flash: int = -1
		var contact: int = -1
		var remaining: float = 0.72
		var travel: float = 0.0
		var first_flash_in_windup: bool = false
		for frame: int in range(90):
			if remaining > 0.0:
				remaining = maxf(0.0, remaining - DT)
			else:
				travel += SPEED * DT
				if MATH.is_in_corridor(ORIGIN, FORWARD, FORWARD * distance, travel + REACH, 0.93, RADIUS):
					contact = frame
					break
			if first_flash < 0 and MATH.should_flash_lunge_parry(
				remaining, distance - travel, SPEED, REACH, RADIUS, PERFECT, DT
			):
				first_flash = frame
				first_flash_in_windup = remaining > 0.0
		var description: String = "lunge at %.2fm" % distance
		_check(first_flash >= 0 and contact > first_flash, "%s flashes before contact" % description)
		_check(first_flash_in_windup == (distance < 6.0), "%s flashes in the expected phase" % description)
		var input_frame: int = first_flash + 1
		# Player physics runs first and advances the parry timer on the input frame.
		var elapsed: float = float(contact - input_frame + 1) * DT
		_check(MATH.classify_parry(elapsed, PERFECT) == "perfect", "%s next-frame input is perfect" % description)
		_check(elapsed <= PERFECT - 0.005, "%s retains the safety margin" % description)
	_check(not MATH.should_flash_lunge_parry(0.0, 6.0, SPEED, REACH, RADIUS, PERFECT),
		"a full 6m lunge cannot flash before travel closes the gap")


func _test_sword_seal_radius() -> void:
	const RADIUS: float = 4.6
	_check(MATH.is_in_radius(ORIGIN, Vector3(0.0, 5.0, -4.6), RADIUS),
		"sword seal includes the horizontal boundary and ignores elevation")
	_check(MATH.is_in_radius(Vector3(1.0, 0.0, 1.0), Vector3(4.0, 0.0, 4.0), RADIUS),
		"sword seal reaches a diagonal target within radius")
	_check(not MATH.is_in_radius(ORIGIN, Vector3(4.0, 0.0, 4.0), RADIUS),
		"sword seal rejects a target outside the circle but within its bounding box")
	_check(not MATH.is_in_radius(ORIGIN, FORWARD * 4.61, RADIUS),
		"sword seal rejects a target just beyond its radius")


func _test_knockback() -> void:
	var impulse: Vector3 = Vector3(3.0, 0.0, 4.0)
	var velocity: Vector3 = impulse
	for _index: int in range(5):
		var next_velocity: Vector3 = MATH.step_knockback(velocity, 10.0, 0.1)
		_check(next_velocity.length() < velocity.length(), "knockback decays monotonically")
		velocity = next_velocity
	_check(velocity.is_zero_approx(), "knockback reaches zero")
	_check(MATH.step_knockback(impulse, 10.0, 1.0) == Vector3.ZERO, "knockback cannot overshoot zero")
	_check(MATH.step_knockback(impulse, 10.0, 0.0) == impulse, "knockback zero delta")


func _test_angle_lerp() -> void:
	var left: float = deg_to_rad(170.0)
	var right: float = deg_to_rad(-170.0)
	var middle: float = MATH.angle_lerp_rad(left, right, 0.5)
	_check(is_equal_approx(absf(middle), PI), "angle uses shortest path through PI")
	var reverse: float = MATH.angle_lerp_rad(right, left, 0.25)
	_check(is_equal_approx(rad_to_deg(reverse), -175.0), "angle wraps the reverse direction")
	_check(is_equal_approx(MATH.angle_lerp_rad(left, right, 0.0), left), "angle zero weight")


func _test_combo() -> void:
	_check(MATH.COMBO_STEPS.size() == 3, "exactly three steps")
	var previous_damage: int = 0
	var previous_posture: int = 0
	var previous_animation_start: float = -1.0
	for step: Dictionary in MATH.COMBO_STEPS:
		var damage: int = int(step["damage"])
		var posture_damage: int = int(step["posture"])
		var animation_start: float = float(step["anim_start"])
		_check(damage > previous_damage, "combo damage increases")
		_check(posture_damage > previous_posture, "combo posture damage increases")
		_check(animation_start > previous_animation_start, "combo slices advance through animation")
		_check(float(step["windup"]) < float(step["cancel_at"]), "combo cannot cancel in windup")
		_check(float(step["cancel_at"]) < float(step["recovery"]), "combo cancels before recovery duration")
		_check(float(step["active"]) > 0.0 and float(step["hitstop"]) > 0.0, "combo active and hitstop are positive")
		previous_damage = damage
		previous_posture = posture_damage
		previous_animation_start = animation_start


func _test_audio_loop_end() -> void:
	var amb: AudioStreamWAV = ResourceLoader.load("res://assets/audio/subway_ambience.wav") as AudioStreamWAV
	_check(amb != null, "subway_ambience.wav loads as AudioStreamWAV")
	if amb != null:
		var expected: int = roundi(amb.get_length() * float(amb.mix_rate))
		var computed: int = SFX.compute_loop_end(amb)
		_check(computed == expected, "compute_loop_end matches get_length * mix_rate even when QOA compressed")
		_check(computed >= 350000, "8-second 44.1kHz ambience computes full frame count (~352800)")
	_check(SFX.compute_loop_end(null) == 0, "compute_loop_end guards null stream")


func _test_atomic_file_writer() -> void:
	var existing: String = ProjectSettings.globalize_path("res://project.godot")
	_check(ATOMIC_WRITER.write_exclusive_bytes(existing, PackedByteArray([0])) == ERR_ALREADY_EXISTS,
		"atomic writer refuses to overwrite an existing file")
	_check(ATOMIC_WRITER.write_exclusive_bytes("", PackedByteArray([0])) == ERR_INVALID_PARAMETER,
		"atomic writer rejects empty destination path")


func _check(condition: bool, description: String) -> void:
	if condition:
		_passed += 1
	else:
		_failed += 1
		printerr("FAIL: %s" % description)
