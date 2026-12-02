shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;

uniform float u_progress : hint_range(0.0, 1.0) = 0.0;
uniform vec4 u_color_core : source_color = vec4(0.45, 0.94, 1.0, 1.0);
uniform vec4 u_color_edge : source_color = vec4(0.92, 0.99, 1.0, 1.0);
uniform float u_alpha : hint_range(0.0, 1.0) = 1.0;
uniform float u_direction = 1.0;
uniform bool u_stroke = false;
uniform bool u_tapered_quad = false;
uniform float u_stroke_band = 0.42;
uniform float u_razor_strength : hint_range(0.0, 1.0) = 1.0;
uniform bool u_camera_ribbon = false;

float hash(vec2 cell) {
	return fract(sin(dot(cell, vec2(127.1, 311.7))) * 43758.5453);
}

float threshold(float x, float edge) {
	float aa = max(fwidth(x) * 0.55, 0.0001);
	return smoothstep(edge - aa, edge + aa, x);
}

float band_mask(float y, float low, float high) {
	return threshold(y, low) * (1.0 - threshold(y, high));
}

float bristle_tip(float y, float age, float center, float width, float tip, float bend) {
	float taper = 1.0 - clamp((age - 0.42) / (tip - 0.42), 0.0, 1.0);
	float delta = abs(y - center - bend * (1.0 - taper));
	return (1.0 - threshold(delta - width * taper, 0.0)) * (1.0 - threshold(age, tip));
}

void vertex() {
	if (u_camera_ribbon) {
		// NORMAL carries the path direction. UV2.x holds the width at this sample.
		mat3 view_basis = mat3(MODELVIEW_MATRIX);
		vec3 tangent = normalize(view_basis * NORMAL);
		vec3 view_point = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
		vec3 eye = -view_point / max(length(view_point), 0.00001);
		vec3 side = cross(tangent, eye);
		if (dot(side, side) < 0.000001) {
			side = vec3(1.0, 0.0, 0.0);
		}
		VERTEX += inverse(view_basis) * (normalize(side) * UV2.x * (UV.y - 0.5));
	}
}

void fragment() {
	float along = mix(1.0 - UV.x, UV.x, step(0.0, u_direction));
	float ends = band_mask(UV.x, 0.002, 0.998);
	float y = UV.y;
	float ink;
	float cel;
	float razor;
	float opacity;
	vec3 mineral;
	if (u_stroke) {
		float span = mix(1.0, max(0.025, sin(PI * UV.x)), float(u_tapered_quad));
		y = (y - 0.5) / span + 0.5;
		ink = band_mask(y, 0.022, 0.999);
		cel = band_mask(y, 0.5 - u_stroke_band * 0.5, 0.5 + u_stroke_band * 0.5);
		razor = band_mask(y, 0.46, 0.58);
		opacity = ink * mix(0.88, 1.0, max(cel, razor));
		mineral = u_color_core.rgb * 1.35;
	} else {
		float age = min(u_progress * 2.15, 1.035) - along;
		float head = threshold(age, 0.0);
		float head_taper = mix(0.10, 1.0, smoothstep(0.0, 0.18, age));
		float wake_y = 0.975 + (y - 0.975) / head_taper;

		// Stretch the ink gaps along the direction of the stroke.
		float grain_y = (wake_y + 0.022 * sin(along * 23.0 + wake_y * 12.0)) * 31.0;
		float row = floor(grain_y);
		float grain = hash(vec2(floor(along * 8.0 + hash(vec2(row, 17.0))), row));
		float dry_edge = 0.08 + 0.12 * step(0.70, grain);
		float gap = step(0.77, grain) * band_mask(fract(grain_y), 0.20, 0.64);
		float wake = band_mask(wake_y, dry_edge, 0.998) *
			(1.0 - 0.72 * gap * (1.0 - threshold(wake_y, 0.52)));

		float split = smoothstep(0.42, 0.58, age);
		float tail_ink = max(
			bristle_tip(y, age, 0.17, 0.087, 0.79, -0.072),
			bristle_tip(y, age, 0.37, 0.105, 1.025, -0.10)
		);
		float tail_jade = max(
			bristle_tip(y, age, 0.59, 0.092, 0.91, 0.067),
			bristle_tip(y, age, 0.80, 0.072, 0.73, 0.12)
		);
		ink = mix(wake, max(tail_ink, tail_jade), split);
		cel = mix(band_mask(wake_y, 0.48, 0.88), tail_jade * 0.82, split);
		razor = band_mask(wake_y, 0.88, 0.975) * (1.0 - smoothstep(0.39, 0.61, age));
		opacity = ink * head * mix(0.88, 1.0, max(cel, razor));
		mineral = u_color_core.rgb * 0.95;
	}
	vec3 sumi = vec3(0.012, 0.016, 0.025);
	vec3 white = vec3(2.35, 2.50, 2.60) * mix(vec3(1.0), u_color_edge.rgb, 0.08);
	ALBEDO = mix(mix(sumi, mineral, cel), white, razor * u_razor_strength);
	ALPHA = u_alpha * ends * opacity;
}
