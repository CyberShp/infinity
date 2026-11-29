shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;

uniform float crack_intensity : hint_range(0.0, 1.0) = 0.0;
uniform float alpha_scale : hint_range(0.0, 1.0) = 0.0;
uniform float time_offset = 0.0;
uniform float crack_seed = 0.0;
// 0: ground fissures, 1: vertical impact ray, 2: aerial strike flare.
uniform int shape = 0;

float hash_cell(float cell) {
	return fract(sin(cell * 127.1 + crack_seed * 23.7) * 43758.5453);
}

float jagged_offset(float radius, float salt) {
	float cell = radius * 9.0;
	float offset = mix(hash_cell(floor(cell) + salt), hash_cell(floor(cell) + salt + 1.0), fract(cell));
	return (offset - 0.5) * min(radius * 0.33, 0.095);
}

float fork_distance(vec2 point, float start, float spread, float salt) {
	float along = point.y - start;
	float x = jagged_offset(start, salt) + along * spread + jagged_offset(max(along, 0.0), salt + 19.0);
	return abs(point.x - x) + max(0.0, max(-along, along - 0.31));
}

void fragment() {
	vec2 point = UV * 2.0 - 1.0;
	float core;
	float glow;
	if (shape == 1) {
		float height_ratio = 1.0 - UV.y;
		float axis = point.x + height_ratio * 0.31;
		float width = mix(0.20, 0.012, height_ratio);
		float taper = 1.0 - smoothstep(0.22, 1.0, height_ratio);
		float streak = 0.72 + 0.28 * sin(height_ratio * 33.0 - time_offset * 13.0 + crack_seed);
		core = exp(-abs(axis) / width * 2.1) * taper * streak;
		glow = exp(-abs(axis) / width * 0.62) * taper;
	} else if (shape == 2) {
		float radius = length(point);
		float axis = min(abs(point.x), abs(point.y));
		float diagonal = abs(abs(point.x) - abs(point.y));
		core = (exp(-axis * 55.0) + 0.32 * exp(-diagonal * 62.0)) * exp(-radius * 3.2);
		glow = exp(-radius * 5.0);
	} else {
		float radius = length(point);
		float sector_angle = atan(point.x, point.y + 0.00001) / (TAU / 8.0);
		float sector = floor(sector_angle + 0.5);
		float arc = (sector_angle - sector) * TAU / 8.0;
		float salt = mod(sector, 8.0) * 41.0;
		vec2 ray = vec2(sin(arc) * radius, radius);
		float main_line = abs(ray.x - jagged_offset(radius, salt));
		float left = fork_distance(ray, 0.23 + hash_cell(salt) * 0.16, -0.37, salt);
		float right = fork_distance(ray, 0.40 + hash_cell(salt + 2.0) * 0.11, 0.32, salt);
		float distance_to_crack = min(main_line, min(left + 0.002, right + 0.002));
		float width = mix(0.008, 0.0015, clamp(radius, 0.0, 1.0));
		float end = mix(0.53, 0.96, hash_cell(salt + 12.0));
		float fade = 1.0 - smoothstep(end - 0.18, end, radius);
		float flicker = 0.79 + 0.21 * sin(time_offset * 17.0 + radius * 28.0 + salt);
		core = (1.0 - smoothstep(width, width + max(fwidth(distance_to_crack), 0.001), distance_to_crack))
			* fade * flicker;
		glow = exp(-distance_to_crack * 77.0) * fade * 0.54 + exp(-radius * 21.0) * 0.66;
	}
	ALBEDO = mix(vec3(0.10, 0.76, 1.0), vec3(0.85, 1.0, 1.0), clamp(core, 0.0, 1.0)) * (1.1 + core * 2.9);
	ALPHA = clamp((core + glow * 0.36) * crack_intensity * alpha_scale, 0.0, 1.0);
}
