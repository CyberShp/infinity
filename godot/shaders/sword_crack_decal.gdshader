shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;

uniform float crack_intensity : hint_range(0.0, 1.0) = 0.0;
uniform float alpha_scale : hint_range(0.0, 1.0) = 0.0;
uniform float crack_seed = 0.0;

float hash_cell(float cell) {
	return fract(sin(cell * 127.1 + crack_seed * 23.7) * 43758.5453);
}

float jagged_offset(float radius, float salt) {
	float cell = radius * 10.0;
	float offset = mix(hash_cell(floor(cell) + salt), hash_cell(floor(cell) + salt + 1.0), fract(cell));
	return (offset - 0.5) * min(radius * 0.46, 0.17);
}

float coverage(float distance_to_line, float width, float aa) {
	return 1.0 - smoothstep(width - aa, width + aa, distance_to_line);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float radius = length(p);
	float angle = atan(p.x, p.y + 0.00001) + crack_seed * 1.31;
	float sector = floor(angle / (TAU / 5.0) + 0.5);
	float arc = angle - sector * (TAU / 5.0);
	float salt = mod(sector, 5.0) * 41.0;
	vec2 ray = vec2(sin(arc) * radius, radius);
	float skew = (hash_cell(salt + 29.0) - 0.5) * radius * 0.6;
	float d = abs(ray.x - skew - jagged_offset(radius, salt));
	float end = mix(0.40, 0.99, hash_cell(salt + 12.0));
	float fork_start = 0.23 + hash_cell(salt + 7.0) * 0.15;
	float fork_run = radius - fork_start;
	float fork_x = skew + jagged_offset(fork_start, salt) + fork_run * mix(-0.55, 0.60, hash_cell(salt + 6.0));
	fork_x += jagged_offset(max(fork_run, 0.0), salt + 21.0);
	float fork = abs(ray.x - fork_x) + max(0.0, max(-fork_run, fork_run - 0.28));
	d = min(d, fork + 0.012 + 0.025 * step(0.55, hash_cell(salt)));
	float width = mix(0.064, 0.010, clamp(radius, 0.0, 1.0));
	float aa = max(fwidth(d) * 0.60, 0.00015);
	float ink = coverage(d, width, aa) * coverage(radius, end, max(fwidth(radius), 0.001));
	float ember_dist = length((p - vec2(0.017, -0.012)) * vec2(1.35, 0.85));
	float ember_aa = max(fwidth(ember_dist) * 0.55, 0.001);
	float ember = coverage(ember_dist, 0.063, ember_aa) * coverage(radius, 0.21, ember_aa) * crack_intensity;
	float core = coverage(ember_dist, 0.032, ember_aa) * ember;
	ALBEDO = mix(vec3(0.01, 0.014, 0.02), vec3(0.16, 0.72, 0.73), ember);
	ALBEDO = mix(ALBEDO, vec3(1.7, 2.15, 2.24), core);
	ALPHA = max(0.88 * ink, ember) * alpha_scale;
}
