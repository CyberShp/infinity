class_name WaterComboSfx
extends RefCounted

const STREAMS: Dictionary[StringName, AudioStream] = {
	&"crescent_wave": preload("res://assets/audio/water_combo/water_01_crescent_slash.wav"),
	&"body_surge": preload("res://assets/audio/water_combo/water_02_body_dissolve.wav"),
	&"twin_pierce": preload("res://assets/audio/water_combo/water_03_twin_pierce.wav"),
	&"crimson_pillars": preload("res://assets/audio/water_combo/water_04_crimson_pillars.wav"),
	&"frost_gather": preload("res://assets/audio/water_combo/water_05_frost_gather.wav"),
	&"hydro_blade": preload("res://assets/audio/water_combo/water_06_hydro_blade.wav"),
}
const PITCH_RNG_META: StringName = &"_water_combo_pitch_rng"


static func get_stream(cue_id: StringName) -> AudioStream:
	return STREAMS.get(cue_id) as AudioStream


static func prepare_voice(host: Node) -> AudioStreamPlayer:
	if DisplayServer.get_name() == "headless" or not is_instance_valid(host):
		return null
	if not host.is_inside_tree() or host.is_queued_for_deletion():
		return null
	# Keep pitch variation deterministic and independent of gameplay randomness.
	if not host.has_meta(PITCH_RNG_META):
		var pitch_rng: RandomNumberGenerator = RandomNumberGenerator.new()
		pitch_rng.seed = 0x57415645
		host.set_meta(PITCH_RNG_META, pitch_rng)
	var player: AudioStreamPlayer = AudioStreamPlayer.new()
	player.bus = &"SubwaySfx" if AudioServer.get_bus_index(&"SubwaySfx") >= 0 else &"Master"
	host.add_child(player)
	return player


static func play_cue(
	host: Node, cue_id: StringName, volume_db_offset: float = 0.0, voice: AudioStreamPlayer = null
) -> AudioStreamPlayer:
	var stream: AudioStream = get_stream(cue_id)
	if stream == null:
		return null
	if voice == null:
		voice = prepare_voice(host)
		if voice == null:
			return null
		voice.finished.connect(voice.queue_free, CONNECT_ONE_SHOT)
	var pitch_rng: RandomNumberGenerator = host.get_meta(PITCH_RNG_META) as RandomNumberGenerator
	voice.stop()
	voice.stream = stream
	voice.volume_db = volume_db_offset
	voice.pitch_scale = pitch_rng.randf_range(0.97, 1.03)
	voice.play()
	return voice


static func all_cue_ids() -> Array[StringName]:
	var ids: Array[StringName] = []
	ids.assign(STREAMS.keys())
	return ids
