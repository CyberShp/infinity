extends Node

const VOICE_COUNT: int = 10
const AUDIO_DIR: String = "res://assets/audio"
const AMBIENCE_FILE: String = "subway_ambience.wav"

const CLIP_FILES: Dictionary = {
	&"slash_0": "slash_0.wav",
	&"slash_1": "slash_1.wav",
	&"slash_2": "slash_2.wav",
	&"hit": "hit.wav",
	&"heavy": "heavy.wav",
	&"crit": "crit.wav",
	&"perfect": "parry_perfect.wav",
	&"guard": "guard.wav",
	&"dodge": "dodge.wav",
	&"ping": "ping.wav",
	&"execution": "execution.wav",
	&"sword_seal": "sword_seal.wav",
	&"break": "break.wav",
	&"hurt": "hurt.wav",
}

const CLIP_GAIN_DB: Dictionary = {
	&"slash_0": -6.5,
	&"slash_1": -6.5,
	&"slash_2": -5.0,
	&"hit": -4.0,
	&"heavy": -2.5,
	&"crit": -2.0,
	&"perfect": -1.5,
	&"guard": -4.5,
	&"dodge": -7.0,
	&"ping": -6.0,
	&"execution": -3.5,
	&"sword_seal": -1.5,
	&"break": -1.5,
	&"hurt": -3.5,
}

var _voices: Array[AudioStreamPlayer] = []
var _clips: Dictionary[StringName, AudioStream] = {}
var _ambience: AudioStreamPlayer
var _next_voice: int = 0
var _rng: RandomNumberGenerator = RandomNumberGenerator.new()


func _ready() -> void:
	_rng.randomize()
	_setup_subway_reverb_bus()
	for index: int in range(VOICE_COUNT):
		var voice: AudioStreamPlayer = AudioStreamPlayer.new()
		voice.name = "FoleyVoice%d" % index
		voice.bus = &"SubwaySfx"
		voice.volume_db = -5.0
		add_child(voice)
		_voices.append(voice)

	for clip_key: StringName in CLIP_FILES:
		var file_name: String = str(CLIP_FILES[clip_key])
		var stream: AudioStream = _load_wav(AUDIO_DIR.path_join(file_name))
		if stream != null:
			_clips[clip_key] = stream

	var amb_stream: AudioStream = _load_wav(AUDIO_DIR.path_join(AMBIENCE_FILE), true)
	if amb_stream != null and DisplayServer.get_name() != "headless":
		_ambience = AudioStreamPlayer.new()
		_ambience.name = "SubwayAmbience"
		_ambience.stream = amb_stream
		_ambience.volume_db = -21.0
		add_child(_ambience)
		_ambience.play()


func play_slash(combo_index: int) -> void:
	_play(StringName("slash_%d" % clampi(combo_index, 0, 2)), 0.045)


func play_hit(heavy: bool, crit: bool) -> void:
	if crit:
		_play(&"crit", 0.03)
	elif heavy:
		_play(&"heavy", 0.035)
	else:
		_play(&"hit", 0.05)


func play_parry_perfect() -> void:
	_play(&"perfect", 0.025)


func play_guard_block() -> void:
	_play(&"guard", 0.04)


func play_dodge() -> void:
	_play(&"dodge", 0.05)


func play_telegraph_ping() -> void:
	_play(&"ping", 0.02)


func play_execution_ping() -> void:
	_play(&"execution", 0.015)


func play_sword_seal() -> void:
	_play(&"sword_seal", 0.02)


func play_posture_break() -> void:
	_play(&"break", 0.025)


func play_player_hurt() -> void:
	_play(&"hurt", 0.04)


func _exit_tree() -> void:
	reset_voices()
	if _ambience != null:
		_ambience.stop()
		_ambience.stream = null
	for voice: AudioStreamPlayer in _voices:
		voice.stream = null
	_clips.clear()


func reset_voices() -> void:
	for voice: AudioStreamPlayer in _voices:
		voice.stop()
	_next_voice = 0


func _play(clip_name: StringName, pitch_jitter: float = 0.03) -> void:
	if not _clips.has(clip_name):
		return
	var target_voice: AudioStreamPlayer = _voices[_next_voice]
	var selected: bool = false
	for offset: int in range(VOICE_COUNT):
		var index: int = (_next_voice + offset) % VOICE_COUNT
		if not _voices[index].playing:
			target_voice = _voices[index]
			_next_voice = (index + 1) % VOICE_COUNT
			selected = true
			break
	if not selected:
		_next_voice = (_next_voice + 1) % VOICE_COUNT
	target_voice.stream = _clips[clip_name]
	target_voice.volume_db = float(CLIP_GAIN_DB.get(clip_name, -5.0))
	target_voice.pitch_scale = 1.0 + _rng.randf_range(-pitch_jitter, pitch_jitter)
	target_voice.play()


func _setup_subway_reverb_bus() -> void:
	if AudioServer.get_bus_index(&"SubwaySfx") >= 0:
		return
	var idx: int = AudioServer.bus_count
	AudioServer.add_bus(idx)
	AudioServer.set_bus_name(idx, &"SubwaySfx")
	AudioServer.set_bus_send(idx, &"Master")
	var reverb: AudioEffectReverb = AudioEffectReverb.new()
	reverb.room_size = 0.42
	reverb.damping = 0.58
	reverb.spread = 0.72
	reverb.wet = 0.14
	reverb.dry = 0.94
	AudioServer.add_bus_effect(idx, reverb)


static func compute_loop_end(wav: AudioStreamWAV) -> int:
	if wav == null or wav.mix_rate <= 0:
		return 0
	return maxi(0, roundi(wav.get_length() * float(wav.mix_rate)))


func _load_wav(path: String, looping: bool = false) -> AudioStream:
	if ResourceLoader.exists(path):
		var loaded: AudioStream = ResourceLoader.load(path) as AudioStream
		if loaded is AudioStreamWAV:
			var wav: AudioStreamWAV = loaded as AudioStreamWAV
			if looping:
				wav = wav.duplicate() as AudioStreamWAV
				wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
				wav.loop_begin = 0
				wav.loop_end = compute_loop_end(wav)
			return wav
		if loaded != null:
			return loaded
	if not FileAccess.file_exists(path):
		push_warning("Missing combat audio file: %s" % path)
		return null
	var raw_wav: AudioStreamWAV = AudioStreamWAV.load_from_file(path)
	if raw_wav != null and looping:
		raw_wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
		raw_wav.loop_begin = 0
		raw_wav.loop_end = compute_loop_end(raw_wav)
	return raw_wav
