shader_type spatial;

#include "res://shaders/station_surface.gdshaderinc"

uniform bool platform_surface = true;
varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float contact_halo(vec2 p, vec2 center, vec2 half_size, float spread) {
	vec2 outside = max(abs(p - center) - half_size, vec2(0.0));
	return 1.0 - smoothstep(0.0, spread, length(outside));
}

float drainage_grime(vec2 p, float column) {
	float edges = smoothstep(6.04, 7.0, abs(p.y));
	float ends = smoothstep(17.0, 18.0, abs(p.x));
	float benches = max(contact_halo(p, vec2(-4.6, -5.5), vec2(0.96, 0.21), 0.52),
		contact_halo(p, vec2(6.4, -5.5), vec2(0.96, 0.21), 0.52));
	float stair = contact_halo(p, vec2(-13.2, -3.8), vec2(0.32, 1.15), 0.94);
	return max(max(max(edges, ends) * 0.76, column), max(benches * 0.76, stair));
}

float marked_segment(vec2 p, vec2 start, vec2 end, float width, float aa) {
	vec2 span = end - start;
	float along = clamp(dot(p - start, span) / dot(span, span), 0.0, 1.0);
	return 1.0 - smoothstep(width - aa, width + aa, length(p - start - span * along));
}

float boarding_guide(vec2 p, float aa) {
	float door_x = p.x + 13.0;
	if (p.x > -11.0) {
		door_x = p.x + 9.0;
	}
	if (p.x > 2.0) {
		door_x = p.x - 13.0;
	}
	vec2 q = vec2(abs(door_x), p.y + 5.69);
	float corners = max(marked_segment(q, vec2(0.61, -0.25), vec2(0.61, 0.24), 0.018, aa),
		marked_segment(q, vec2(0.46, -0.25), vec2(0.61, -0.25), 0.018, aa));
	float arrow = max(marked_segment(q, vec2(0.0, -0.16), vec2(0.0, 0.17), 0.022, aa),
		marked_segment(q, vec2(0.0, -0.16), vec2(0.124, -0.012), 0.022, aa));
	return max(corners, arrow);
}

void fragment() {
	vec2 p = v_world_pos.xz;
	float edge_z = abs(p.y);
	vec2 footprint = fwidth(p);
	float aa = clamp(max(footprint.x, footprint.y) * 0.5, 0.0008, 0.065);

	vec2 grid = (p + vec2(0.37, -0.23)) / 1.20;
	vec2 cell = fract(grid);
	vec2 tile_edge = min(cell, 1.0 - cell) * 1.20;
	float joint_distance = min(tile_edge.x, tile_edge.y);
	float tile = station_hash(floor(grid));
	float mottling = station_noise(p * 2.8);
	float grit = station_filtered_noise(p * 38.0);
	float fines = station_filtered_noise(p * 117.0 + vec2(4.6, 8.3));
	float pits = smoothstep(0.58, 0.86, fines) * smoothstep(0.49, 0.82, grit);
	float chip = (1.0 - smoothstep(0.027 - aa, 0.088 + aa, length(tile_edge)))
		* smoothstep(0.34, 0.77, mottling);
	float bevel = smoothstep(0.005 - aa, 0.017 + aa, joint_distance - chip * 0.017);
	vec2 fracture_cell = mix(cell, 1.0 - cell, step(vec2(0.5), vec2(
		station_hash(floor(grid) + vec2(6.1, 7.4)), station_hash(floor(grid) - vec2(9.6, 4.9)))));
	float crack_line = abs(fracture_cell.y - mix(0.27, 0.88, tile) * fracture_cell.x
		- (mottling - 0.5) * 0.072);
	float crack = (1.0 - smoothstep(0.001, 0.004 + aa, crack_line))
		* (1.0 - smoothstep(0.22, 0.61, fracture_cell.x)) * smoothstep(0.81, 0.94, tile)
		* (1.0 - smoothstep(0.013, 0.048, aa));

	float aggregate = (grit - 0.5) * 0.40 + (fines - 0.5) * 0.22 - pits * 0.18;
	vec3 slate = vec3(0.091, 0.106, 0.116) * (0.75 + 0.44 * tile + 0.18 * mottling + aggregate);
	vec3 base = mix(vec3(0.030, 0.033, 0.032), slate, bevel) * (1.0 - 0.32 * crack - 0.17 * chip);

	vec2 warp = vec2(station_noise(p * 0.62), station_noise(p * 0.62 + vec2(17.1, 8.3)));
	vec2 basin = p * vec2(0.66, 0.91) + (warp - 0.5) * 1.28 + vec2(8.2, 3.6);
	float moisture = station_noise(basin) * 0.64
		+ station_noise(basin * 2.19 + 5.0) * 0.27 + station_noise(basin * 5.1 + 9.8) * 0.09;

	float band = 0.0;
	float stud = 0.0;
	float strip_joint = 1.0;
	float grime = 0.0;
	float drainage = 0.60;
	if (platform_surface) {
		float column_x = min(abs(p.x + 9.0), min(abs(p.x - 1.0), abs(p.x - 11.0)));
		float column = contact_halo(vec2(column_x, p.y), vec2(0.0, -3.75), vec2(0.69), 1.05);
		grime = drainage_grime(p, column) * mix(0.55, 1.0, station_noise(p * 4.3));
		base = mix(base, base * vec3(0.73, 0.57, 0.47), grime * 0.86);
		float north = smoothstep(-6.61, -6.23, p.y) * (1.0 - smoothstep(-5.68, -5.30, p.y));
		float south = smoothstep(4.46, 5.01, p.y) * (1.0 - smoothstep(5.95, 6.32, p.y));
		drainage = max(max(north, south), column);

		// Keep the 35 cm tactile inlay proud of the terrazzo and clear of standing water.
		band = 1.0 - smoothstep(0.175 - aa, 0.175 + aa, abs(edge_z - 6.45));
		vec2 blister = (fract(vec2(p.x, edge_z - 6.275) / 0.07) - 0.5) * 0.07;
		float radius = length(blister) / 0.024;
		stud = max(0.0, 1.0 - radius * radius) * (1.0 - smoothstep(0.019, 0.066, aa * 2.0));
		strip_joint = smoothstep(0.001, 0.006 + aa, abs(fract(p.x / 0.70 + 0.5) - 0.5) * 0.70);
		float stop_line = 1.0 - smoothstep(0.012 - aa, 0.012 + aa, abs(edge_z - 6.10));
		float paint_wear = mix(0.33, 0.90, smoothstep(0.23, 0.64, grit * 0.62 + mottling * 0.38));
		float end_band = (1.0 - smoothstep(0.31 - aa, 0.31 + aa, abs(abs(p.x) - 17.40)))
			* (1.0 - smoothstep(5.99 - aa, 5.99 + aa, edge_z));
		float hatch = abs(fract((abs(p.x) - p.y) / 0.52) - 0.5) * 0.52;
		float stripe = 1.0 - smoothstep(0.113 - aa, 0.113 + aa, hatch);
		vec3 yellow = vec3(0.48, 0.30, 0.060);
		base = mix(base, mix(vec3(0.027, 0.029, 0.024), yellow * 0.69, stripe), end_band * paint_wear);
		base = mix(base, yellow * 0.64, stop_line * paint_wear);
		base = mix(base, vec3(0.35, 0.34, 0.30), boarding_guide(p, aa) * paint_wear * 0.61);
		float boot_wear = smoothstep(0.20, 0.72, station_noise(vec2(p.x * 2.7, p.y * 7.1)));
		vec3 strip = yellow * (0.57 + 0.26 * boot_wear + 0.14 * stud + aggregate - grime * 0.15);
		base = mix(base, mix(strip * 0.36, strip, strip_joint), band);
	}

	float seepage = moisture + drainage * 0.19;
	float damp = smoothstep(0.38, 0.68, seepage + grime * 0.05) * mix(0.14, 1.0, drainage);
	float water = smoothstep(0.66, 0.77, seepage) * smoothstep(0.24, 0.60, drainage) * (1.0 - band);
	float dry_height = bevel * 0.0032 - 0.0015 * chip - 0.0017 * crack - 0.00095 * pits;
	float height = mix(dry_height, strip_joint * 0.002 + stud * 0.0042, band)
		+ (grit - 0.5) * 0.0017 + (fines - 0.5) * 0.00055;
	vec2 slope = clamp(vec2(dFdx(height), dFdy(height)), vec2(-0.0026), vec2(0.0026))
		* (1.0 - water * 0.85);
	NORMAL = station_bump(VERTEX, normalize(NORMAL), slope);
	ALBEDO = base * mix(mix(1.0, 0.78, damp * (1.0 - band)), 0.68, water);
	ROUGHNESS = mix(mix(mix(0.78 + 0.14 * grit, 0.67, band), 0.36, damp * (1.0 - band)),
		0.13 + 0.06 * mottling, water);
	SPECULAR = mix(0.42, 0.50, water);
	AO = mix(mix(0.74 + 0.26 * bevel, 0.92, band), 1.0, water) * (1.0 - 0.26 * grime);
	AO_LIGHT_AFFECT = 0.25;
}
