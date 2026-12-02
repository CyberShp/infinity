shader_type spatial;
render_mode unshaded, blend_mix, cull_back, depth_draw_never;

uniform sampler2D flow_noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float effect_time = 0.0;
uniform float opacity : hint_range(0.0, 1.0) = 1.0;
uniform float warmth : hint_range(0.0, 1.0) = 0.0;
uniform float dissolve : hint_range(0.0, 1.0) = 0.0;
varying vec3 spirit_point;

void vertex() {
	// Keep the water pattern attached to the dashing figure and continuous across UV seams.
	spirit_point = mat3(MODEL_MATRIX) * VERTEX;
}

float wire_line(float phase) {
	float distance_to_line = abs(fract(phase + 0.5) - 0.5);
	float footprint = max(fwidth(phase), 0.001);
	float half_width = max(0.038, footprint * 0.5);
	return (1.0 - smoothstep(0.0, 2.0 * half_width, distance_to_line)) * (0.038 / half_width);
}

void fragment() {
	vec2 uv = vec2(dot(spirit_point.xz, vec2(0.62, 0.83)), spirit_point.y) * vec2(0.87, 0.63);
	uv += vec2(effect_time * 0.081, -effect_time * 0.26);
	vec4 field = texture(flow_noise, uv);
	vec2 cross_uv = vec2(dot(spirit_point.xz, vec2(-0.83, 0.62)), spirit_point.y) * 1.28;
	vec4 detail = texture(flow_noise, cross_uv + (field.rg - 0.5) * 0.12);
	float level = field.a * 0.76 + detail.a * 0.24 - mix(-0.12, 1.12, dissolve);
	float aa = clamp(fwidth(level), 0.018, 0.10);
	float remaining = smoothstep(-aa, aa, level);
	float exposed = (1.0 - smoothstep(aa, aa + 0.048, abs(level))) * smoothstep(0.0, 0.12, dissolve);

	vec3 n = dot(NORMAL, NORMAL) > 0.000001 ? normalize(NORMAL) : VIEW;
	// Bend the highlight along the skin using the same flow that opens the dissolve.
	vec3 ripple = mat3(VIEW_MATRIX) * (vec3(field.r, detail.g, field.g) - vec3(0.5));
	vec3 wet_normal = normalize(n + (ripple - n * dot(n, ripple)) * 0.20);
	float grazing = 1.0 - clamp(abs(dot(wet_normal, VIEW)), 0.0, 1.0);
	float fresnel = pow(grazing, 3.2);
	vec3 key = normalize(vec3(-0.46, 0.72, 0.52));
	vec3 half_vector = key + VIEW;
	vec3 half_dir = half_vector * inversesqrt(max(dot(half_vector, half_vector), 0.000001));
	float glint = pow(clamp(dot(wet_normal, half_dir), 0.0, 1.0), 96.0) * (0.52 + 0.48 * detail.b);
	float lattice = max(wire_line(dot(spirit_point, vec3(2.4, 3.7, -1.6)) + 0.26 * field.a),
			wire_line(dot(spirit_point, vec3(-1.7, 2.8, 2.6)) - 0.21 * detail.a));
	float wire = lattice * (0.48 + 0.52 * detail.b) * (1.0 - warmth);
	float line = max(max(fresnel, exposed), wire);
	float form = smoothstep(-0.65, 0.95, dot(n, key));
	vec3 body = mix(mix(vec3(0.035, 0.11, 0.17), vec3(0.10, 0.27, 0.36), form),
			mix(vec3(0.32, 0.23, 0.17), vec3(1.27, 1.06, 0.85), form), warmth);
	vec3 rim = mix(vec3(0.72, 1.56, 1.90), vec3(1.95, 1.72, 1.42), warmth);
	vec3 sheen = mix(vec3(1.72, 2.02, 2.16), vec3(2.00, 1.84, 1.56), warmth);
	ALBEDO = mix(mix(body, rim, line), sheen, glint);
	ALPHA = opacity * remaining * mix(mix(0.17, 0.74, warmth), 0.97, max(line, glint));
}
