shader_type spatial;
render_mode unshaded, cull_disabled, blend_add, depth_draw_never;

uniform float u_progress : hint_range(0.0, 1.0) = 0.0;
uniform vec4 u_color_core : source_color = vec4(0.45, 0.94, 1.0, 1.0);
uniform vec4 u_color_edge : source_color = vec4(0.92, 0.99, 1.0, 1.0);
uniform float u_alpha : hint_range(0.0, 1.0) = 1.0;
uniform float u_direction = 1.0;

float hash(vec2 cell) {
	return fract(sin(dot(cell, vec2(127.1, 311.7))) * 43758.5453);
}

void fragment() {
	float along = mix(1.0 - UV.x, UV.x, step(0.0, u_direction));
	float head = smoothstep(0.0, 0.65, u_progress) * 1.12;
	float age = head - along;
	float sweep = smoothstep(-0.045, 0.025, age);
	float streak = hash(floor(vec2(along * 22.0 + UV.y * 3.0, UV.y * 47.0 - along * 2.0)));
	float wake = exp(-max(age, 0.0) * mix(2.4, 5.0, streak));
	float inside = smoothstep(0.02, 0.58, UV.y);
	float edge_d = (UV.y - 0.925) * 16.0;
	float edge = exp(-(edge_d * edge_d));
	float tip_d = age * 12.0;
	float tip_light = exp(-(tip_d * tip_d));
	float fringe = 1.0 - smoothstep(0.95, 1.0, UV.y);
	float ends = smoothstep(0.0, 0.055, along) * (1.0 - smoothstep(0.94, 1.0, along));
	ALBEDO = u_color_core.rgb * (1.2 + 1.2 * tip_light) + u_color_edge.rgb * edge * 3.4;
	ALPHA = u_alpha * ends * fringe * sweep * wake *
		(inside * mix(0.25, 0.69, streak) + edge * 0.48);
}
