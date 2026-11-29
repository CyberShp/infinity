shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;

uniform float progress : hint_range(0.0, 1.0) = 0.0;
uniform float alpha_scale : hint_range(0.0, 1.0) = 0.0;
uniform float time_offset = 0.0;
uniform bool shockwave = false;

// Outer-to-inner line order, clockwise from Qian.
const int TRIGRAMS[8] = {7, 3, 5, 1, 6, 2, 4, 0};

float stroke(float distance_to_line, float width) {
	float aa = max(fwidth(distance_to_line), 0.0008);
	return 1.0 - smoothstep(width, width + aa, abs(distance_to_line));
}

float box_sdf(vec2 point, vec2 extent) {
	vec2 delta = abs(point) - extent;
	return length(max(delta, vec2(0.0))) + min(max(delta.x, delta.y), 0.0);
}

float segment_sdf(vec2 point, vec2 start, vec2 end) {
	vec2 edge = end - start;
	return length(point - start - edge * clamp(dot(point - start, edge) / dot(edge, edge), 0.0, 1.0));
}

float trigrams(float angle, float radius) {
	float octant = angle / (TAU / 8.0);
	float nearest = floor(octant + 0.5);
	float local_angle = (octant - nearest) * TAU / 8.0;
	vec2 sector = vec2(sin(local_angle), cos(local_angle)) * radius;
	int pattern = TRIGRAMS[int(mod(nearest, 8.0))];
	float marks = 0.0;
	for (int row = 0; row < 3; row++) {
		vec2 point = sector - vec2(0.0, 0.775 - float(row) * 0.065);
		bool solid = (pattern & (4 >> row)) != 0;
		if (!solid) {
			point.x = abs(point.x) - 0.070;
		}
		float line_distance = box_sdf(point, vec2(solid ? 0.115 : 0.045, 0.010));
		marks = max(marks, 1.0 - smoothstep(0.0, max(fwidth(line_distance), 0.001), line_distance));
	}
	return marks;
}

float cloud_petals(float angle, float radius) {
	float tangent = (fract(angle / TAU * 32.0 + 0.5) - 0.5) * 0.18;
	vec2 point = vec2(tangent, radius - 0.909);
	float petal = max(length(point - vec2(0.028, 0.0)), length(point + vec2(0.028, 0.0))) - 0.057;
	vec2 curl = vec2(abs(tangent) - 0.055, radius - 0.891);
	float spiral = length(curl) - (0.014 + 0.004 * atan(curl.y, curl.x + 0.0001));
	return max(stroke(petal, 0.0025), 0.75 * stroke(spiral, 0.0018));
}

float fret_band(float angle, float radius) {
	vec2 point = vec2(fract(angle / TAU * 24.0) * 0.132, radius - 0.50);
	float distance_to_key = segment_sdf(point, vec2(0.0, -0.026), vec2(0.033, -0.026));
	distance_to_key = min(distance_to_key, segment_sdf(point, vec2(0.033, -0.026), vec2(0.033, 0.027)));
	distance_to_key = min(distance_to_key, segment_sdf(point, vec2(0.033, 0.027), vec2(0.099, 0.027)));
	distance_to_key = min(distance_to_key, segment_sdf(point, vec2(0.099, 0.027), vec2(0.099, -0.026)));
	distance_to_key = min(distance_to_key, segment_sdf(point, vec2(0.099, -0.026), vec2(0.132, -0.026)));
	return stroke(distance_to_key, 0.0027);
}

float spectral_mist(float angle, float radius) {
	float drift = radius * 28.0 - time_offset * 2.6;
	float swirl = sin(angle * 9.0 + drift) + 0.48 * sin(angle * 19.0 - drift * 1.72)
		+ 0.22 * sin(angle * 37.0 + drift * 2.41);
	float envelope = smoothstep(0.70, 0.89, radius) * (1.0 - smoothstep(0.93, 1.0, radius));
	return smoothstep(0.12, 1.5, swirl) * envelope;
}

void fragment() {
	vec2 point = UV * 2.0 - 1.0;
	float radius = length(point);
	vec3 gold = vec3(1.0, 0.74, 0.34);
	vec3 jade = vec3(0.32, 0.95, 1.0);
	if (shockwave) {
		float wave_radius = mix(0.10, 0.92, progress);
		float distance_to_wave = radius - wave_radius;
		float angle = atan(point.x, point.y + 0.00001);
		float wisp = 0.62 + 0.38 * sin(angle * 11.0 - time_offset * 9.0 + radius * 14.0)
			* cos(angle * 7.0 + time_offset * 5.0);
		float crest = exp(-distance_to_wave * distance_to_wave * 950.0) * (0.45 + 0.55 * wisp);
		float wake = exp(-max(-distance_to_wave, 0.0) * 14.0) * step(distance_to_wave, 0.03) * wisp * 0.46;
		float outer_fade = (1.0 - smoothstep(0.72, 0.98, radius)) * (1.0 - progress * 0.35);
		ALBEDO = mix(gold * 0.85, jade, 0.62 + crest * 0.30) * (0.95 + crest * 0.85);
		ALPHA = clamp((crest * 0.44 + wake * 0.34) * outer_fade * alpha_scale, 0.0, 0.68);
	} else {
		float angle = atan(point.x, -point.y + 0.00001);
		float outer = cloud_petals(angle, radius) * 0.85;
		outer = max(outer, max(stroke(radius - 0.856, 0.002), stroke(radius - 0.963, 0.003)));
		float rings = 0.0;
		for (int ring = 0; ring < 3; ring++) {
			float ring_radius = ring == 0 ? 0.84 : (ring == 1 ? 0.56 : 0.44);
			rings = max(rings, stroke(radius - ring_radius, 0.0037));
			rings = max(rings, stroke(radius - ring_radius + 0.013, 0.0025) * 0.74);
		}
		float glyphs = trigrams(angle, radius);
		float fret = fret_band(angle, radius) * 0.72;
		float center_light = exp(-radius * radius * 26.0) * 0.28;
		float mist = spectral_mist(angle, radius) * 0.26;
		float ink = max(max(glyphs, outer), max(rings, fret));
		float pulse = 0.92 + 0.08 * sin(radius * 16.0 - time_offset * 4.8);
		float reveal = 1.0 - smoothstep(progress - 0.08, progress, radius);
		ALBEDO = mix(gold, jade, clamp(mist * 2.5 + rings * 0.35, 0.0, 0.85)) * (1.3 + ink * 1.6);
		ALPHA = clamp((ink * 0.83 + center_light + mist) * pulse * reveal * alpha_scale, 0.0, 1.0);
	}
}
