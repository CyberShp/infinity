shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;

uniform float progress : hint_range(0.0, 1.0) = 1.0;
uniform float alpha_scale : hint_range(0.0, 1.0) = 1.0;
uniform float time_offset = 0.0;
uniform int u_style : hint_range(0, 3) = 0;
uniform vec4 u_tint : source_color = vec4(0.87, 0.59, 0.25, 1.0);

float line_distance(vec2 p, vec2 a, vec2 b) {
	vec2 ab = b - a;
	return length(p - a - ab * clamp(dot(p - a, ab) / dot(ab, ab), 0.0, 1.0));
}

float stroke(float distance_to_line, float width, float aa) {
	return 1.0 - smoothstep(width - aa, width + aa, distance_to_line);
}

float brush_hash(vec2 cell) {
	return fract(sin(dot(cell, vec2(127.1, 311.7))) * 43758.5453);
}

vec4 brush_seal(vec2 p) {
	float theta = atan(p.y, p.x + 0.00001);
	float around = fract(theta / TAU + 0.57);
	float radius = length(p);
	float center = 0.875 + 0.018 * sin(theta * 2.0 + 0.55) + 0.011 * sin(theta * 5.0 - 0.4);
	float gap = min(min(abs(around - 0.10) - 0.040, abs(around - 0.38) - 0.023),
		min(abs(around - 0.67) - 0.032, abs(around - 0.91) - 0.036));
	float pressure = smoothstep(-0.012, 0.061, gap) *
		(0.77 + 0.23 * sin(theta * 3.0 + 0.40));
	float grain = (radius - center) * 156.0 + 0.63 * sin(theta * 15.0);
	float row = floor(grain);
	float bristle = brush_hash(vec2(floor(around * 22.0 + brush_hash(vec2(row, 5.0))), row));
	float edge = abs(radius - center) - (0.068 - step(0.75, bristle) * 0.027) * pressure;
	float radial_aa = max(fwidth(radius) * 0.61, 0.0004);
	float wash = stroke(edge, 0.0, radial_aa) * smoothstep(-0.011, 0.017, gap);
	float dry = step(0.64, bristle) * smoothstep(0.27, 0.38, fract(grain)) *
		(1.0 - smoothstep(0.67, 0.83, fract(grain)));
	wash *= 1.0 - dry * 0.82;

	float calligraphy = abs(radius - center - 0.021 * sin(theta * 2.0 + 0.7) - 0.012);
	float marks = smoothstep(0.18, 0.34, sin(theta * 4.0 + 0.74 * sin(theta * 3.0)));
	float accent = stroke(calligraphy, 0.005, max(fwidth(calligraphy) * 0.56, 0.0003)) * marks *
		smoothstep(0.008, 0.036, gap) * (1.0 - 0.7 * dry);
	vec3 gold = mix(u_tint.rgb, vec3(0.21, 0.43, 0.34), 0.38 * (0.5 + 0.5 * sin(theta * 3.0)));
	vec3 pigment = mix(vec3(0.010, 0.014, 0.019), gold, accent);
	float footprint = stroke(abs(radius - 0.875), 0.075, radial_aa);
	return vec4(pigment, footprint * max(0.72 * wash, 0.84 * accent));
}

void fragment() {
	vec2 p = 2.0 * UV - 1.0;
	if (u_style == 0) {
		vec4 seal = brush_seal(p);
		ALBEDO = seal.rgb;
		ALPHA = seal.a * alpha_scale;
	} else {
		vec2 q = abs(p);
		float d = 1.0;
		float width = 0.007;
		if (u_style == 1) {
			float angle = atan(p.y, p.x + 0.00001);
			float sector = floor(angle / (TAU / 6.0) + 0.5);
			float arc = angle - sector * (TAU / 6.0);
			float radius = mix(0.08, 0.92, progress);
			float angular_rail = radius * (0.99 - 0.34 * abs(arc));
			float limit = 0.35 + 0.09 * cos(sector * 4.7);
			d = max(abs(length(p) - angular_rail), (abs(arc) - limit) * radius);
			width = mix(0.010, 0.004, progress);
		} else if (u_style == 2) {
			vec2 rotated = abs(vec2(p.x + p.y, p.x - p.y) * 0.707107);
			vec2 edge = vec2(max(rotated.x, rotated.y), min(rotated.x, rotated.y));
			float bracket = line_distance(edge, vec2(0.62, 0.39), vec2(0.62, 0.62));
			float tick = line_distance(vec2(max(q.x, q.y), min(q.x, q.y)), vec2(0.69, 0.0), vec2(0.95, 0.0));
			d = min(bracket, tick);
			width = 0.015;
		} else {
			float angle = atan(p.y, p.x + 0.00001);
			float sector = floor(angle / (TAU / 12.0) + 0.5);
			float axis = sector * TAU / 12.0;
			vec2 radial = vec2(cos(axis), sin(axis));
			float inner = mod(sector, 3.0) == 0.0 ? 0.74 : 0.84;
			float ticks = line_distance(p, radial * inner, radial * 0.96);
			vec2 hand = vec2(sin(time_offset), -cos(time_offset));
			d = min(ticks, min(line_distance(p, -hand * 0.12, hand * 0.70),
				line_distance(p, vec2(0.0), vec2(0.42, 0.25))));
			width = 0.009;
		}
		float aa = max(fwidth(d) * 0.60, 0.0002);
		float backing = stroke(d, width * 2.4, aa);
		float band = stroke(d, width, aa);
		float razor = stroke(d, width * 0.28, aa);
		ALBEDO = mix(vec3(0.01, 0.015, 0.022), u_tint.rgb * 1.35, band);
		ALBEDO = mix(ALBEDO, vec3(2.3, 2.5, 2.6), razor);
		ALPHA = backing * mix(0.90, 1.0, band) * alpha_scale;
	}
}
