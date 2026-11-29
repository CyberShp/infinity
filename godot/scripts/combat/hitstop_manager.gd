extends Node

signal screen_flash_requested(color: Color, intensity: float, duration: float)

var _freeze_until: int = 0
var _slow_until: int = 0
var _freeze_scale: float = 1.0
var _slow_scale: float = 1.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_process(false)


func trigger_hitstop(freeze_sec: float, scale: float = 0.04) -> void:
	var now: int = Time.get_ticks_usec()
	_extend_freeze(now, freeze_sec, scale)
	_apply_timescale(now)


func trigger_parry_slowmo(
		freeze_sec: float = 0.11, slow_sec: float = 0.18, slow_scale: float = 0.26
) -> void:
	var now: int = Time.get_ticks_usec()
	_extend_freeze(now, freeze_sec, 0.025)
	_slow_until = maxi(_slow_until, maxi(now, _freeze_until) + _to_usec(slow_sec))
	_slow_scale = clampf(slow_scale, 0.01, 1.0)
	_apply_timescale(now)
	screen_flash_requested.emit(Color(1.0, 0.82, 0.35), 0.72, 0.30)


func reset_timescale() -> void:
	_freeze_until = 0
	_slow_until = 0
	_freeze_scale = 1.0
	_slow_scale = 1.0
	Engine.time_scale = 1.0
	set_process(false)


func _process(_delta: float) -> void:
	_apply_timescale(Time.get_ticks_usec())


func _exit_tree() -> void:
	Engine.time_scale = 1.0


func _extend_freeze(now: int, duration: float, scale: float) -> void:
	var span: int = _to_usec(duration)
	if span <= 0:
		return
	var clamped_scale: float = clampf(scale, 0.01, 1.0)
	_freeze_scale = clamped_scale if now >= _freeze_until else minf(_freeze_scale, clamped_scale)
	var previous_cutoff: int = maxi(now, _freeze_until)
	_freeze_until = maxi(previous_cutoff, now + span)
	if _slow_until > previous_cutoff:
		_slow_until += _freeze_until - previous_cutoff


func _apply_timescale(now: int) -> void:
	if now < _freeze_until:
		Engine.time_scale = _freeze_scale
	elif now < _slow_until:
		Engine.time_scale = _slow_scale
	else:
		reset_timescale()
		return
	set_process(true)


func _to_usec(seconds: float) -> int:
	return roundi(maxf(seconds, 0.0) * 1000000.0)
