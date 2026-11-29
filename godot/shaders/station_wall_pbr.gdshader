shader_type spatial;

#include "res://shaders/station_surface.gdshaderinc"

uniform int surface_kind : hint_enum("Glazed tile", "Track tunnel", "Board-formed concrete", "Rusted steel", "Hazard steel") = 0;
uniform float tile_base_y = 0.0;
varying vec3 v_world_pos;
varying vec3 v_world_normal;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = MODEL_NORMAL_MATRIX * NORMAL;
}

void fragment() {
	vec3 orientation = abs(normalize(v_world_normal));
	float u = orientation.x > orientation.z ? v_world_pos.z : v_world_pos.x;
	vec2 p = orientation.y > 0.6 ? v_world_pos.xz : vec2(u, v_world_pos.y);
	vec2 aa = clamp(fwidth(p) * 0.5, vec2(0.0005), vec2(0.035));
	float grain = station_filtered_noise(p * 54.0);
	float fine = station_filtered_noise(p * 139.0 + vec2(5.0, 9.0));
	float weather = station_noise(p * vec2(2.7, 0.71));
	float streak = smoothstep(0.24, 0.79, station_noise(p * vec2(11.4, 0.41))) * (0.36 + 0.64 * weather);
	float oxide = smoothstep(0.40, 0.77, station_noise(p * 5.3) * 0.65 + grain * 0.35);

	// Board impressions and dark form ties continue across ribs and overhead soffits.
	float board = p.x / 0.285;
	float board_tone = station_hash(vec2(floor(board), 19.0));
	float board_edge = (0.5 - abs(fract(board) - 0.5)) * 0.285;
	float panel_edge = (0.5 - abs(fract(p.x / 1.14) - 0.5)) * 1.14;
	float board_face = smoothstep(0.001 - aa.x, 0.007 + aa.x, board_edge);
	float panel_face = smoothstep(0.004 - aa.x, 0.019 + aa.x, panel_edge);
	vec2 tie_spacing = vec2(1.14, 1.08);
	vec2 tie_pos = (fract((p - vec2(0.24, 0.57)) / tie_spacing + 0.5) - 0.5) * tie_spacing;
	float tie_aa = max(aa.x, aa.y);
	float tie_recess = 1.0 - smoothstep(0.017 - tie_aa, 0.033 + tie_aa, length(tie_pos));
	float tie_stain = (1.0 - smoothstep(0.012, 0.080, abs(tie_pos.x)))
		* (1.0 - smoothstep(0.0, 0.49, -tie_pos.y)) * (1.0 - smoothstep(0.0, 0.028, tie_pos.y));
	float pit = smoothstep(0.61, 0.86, grain) * smoothstep(0.53, 0.78, fine);
	float soot = 0.0;
	if (surface_kind == 1) {
		float train_height = v_world_pos.y + (weather - 0.5) * 0.69;
		soot = smoothstep(-0.78, 0.36, train_height)
			* (1.0 - smoothstep(1.74, 2.78, train_height)) * (0.65 + 0.35 * weather);
	}
	vec3 color = vec3(0.101, 0.111, 0.111)
		* (0.71 + 0.25 * board_tone + 0.20 * grain + 0.09 * fine)
		* (1.0 - 0.39 * streak - 0.19 * tie_stain - 0.33 * tie_recess - 0.31 * soot - 0.11 * pit)
		* mix(0.65, 1.0, panel_face);
	color = mix(color, color * vec3(0.95, 0.70, 0.54), oxide * streak * 0.61);
	float height = 0.0023 * panel_face + 0.0011 * board_face - 0.0038 * tie_recess
		+ 0.0014 * grain + 0.00042 * fine - 0.0011 * pit;
	float roughness = 0.87 - 0.32 * streak + 0.055 * grain;
	float ao = (0.78 + 0.22 * panel_face - 0.22 * tie_recess) * (1.0 - 0.23 * soot);
	float metal = 0.0;

	if (surface_kind == 0) {
		// Tile height follows the B1 deck so the concrete takes over at eye level.
		vec2 tile_p = vec2(p.x, v_world_pos.y - tile_base_y);
		vec2 block_size = vec2(0.38, 0.192);
		float row = floor(tile_p.y / block_size.y);
		vec2 bond = (tile_p + vec2(mod(row, 2.0) * 0.19, 0.0)) / block_size;
		vec2 edge = (0.5 - abs(fract(bond) - 0.5)) * block_size;
		vec2 bevel = smoothstep(vec2(0.003) - aa, vec2(0.013) + aa, edge);
		float ceramic_face = bevel.x * bevel.y;
		float glaze = station_hash(floor(bond) + vec2(21.0, 6.0));
		float damp = (1.0 - smoothstep(0.03, 0.38, tile_p.y)) * (0.62 + 0.38 * streak);
		vec3 tile = vec3(0.037, 0.084, 0.078) * (0.69 + 0.44 * glaze + 0.11 * grain);
		tile = mix(vec3(0.024, 0.030, 0.029), tile, ceramic_face) * (1.0 - 0.33 * damp - 0.24 * streak);
		float tile_mask = (1.0 - smoothstep(1.33 - aa.y, 1.33 + aa.y, tile_p.y))
			* (1.0 - smoothstep(0.12, 0.65, orientation.y));
		color = mix(color, tile, tile_mask);
		height = mix(height, ceramic_face * (0.0021 + glaze * 0.0008) + grain * 0.00045, tile_mask);
		roughness = mix(roughness, mix(0.84, 0.30 + 0.16 * glaze, ceramic_face), tile_mask);
		ao = mix(ao, 0.73 + 0.27 * ceramic_face - 0.15 * damp, tile_mask);
	} else if (surface_kind == 3 || surface_kind == 4) {
		float corrosion = max(oxide * 0.81, streak * 0.68);
		vec3 steel = mix(vec3(0.085, 0.091, 0.087), vec3(0.18, 0.079, 0.036), corrosion);
		if (surface_kind == 4) {
			float diagonal = abs(fract((p.x + p.y) / 0.37) - 0.5);
			float stripe = 1.0 - smoothstep(0.23 - tie_aa, 0.23 + tie_aa, diagonal);
			vec3 paint = mix(vec3(0.035, 0.036, 0.029), vec3(0.40, 0.26, 0.047), stripe);
			steel = mix(steel, paint, 0.87 * (1.0 - corrosion));
		}
		color = steel * (0.72 + 0.28 * grain + 0.14 * fine);
		height = 0.0011 * grain - 0.0009 * pit;
		roughness = mix(0.48, 0.91, corrosion);
		metal = mix(0.76, 0.16, corrosion);
		ao = 0.97 - 0.21 * pit;
	}
	NORMAL = station_bump(VERTEX, normalize(NORMAL), vec2(dFdx(height), dFdy(height)));
	ALBEDO = color;
	ROUGHNESS = roughness;
	METALLIC = metal;
	AO = ao;
	AO_LIGHT_AFFECT = 0.25;
}
