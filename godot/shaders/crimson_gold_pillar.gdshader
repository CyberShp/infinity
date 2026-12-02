shader_type spatial;
render_mode unshaded, blend_add, cull_back, depth_draw_never;

uniform sampler2D flow_noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float effect_time = 0.0;
uniform float opacity : hint_range(0.0, 1.0) = 1.0;
uniform float mesh_height = 1.0;
varying float height_fraction;
varying vec3 column_axis;

void vertex() {
	height_fraction = clamp(VERTEX.y / max(mesh_height, 0.001) + 0.5, 0.0, 1.0);
	column_axis = normalize(MODELVIEW_MATRIX[1].xyz);
}

void fragment() {
	float h = height_fraction;
	// Measure across the column in the camera's view, even when looking down on it.
	vec3 side = cross(column_axis, VIEW);
	vec3 radial = NORMAL - column_axis * dot(NORMAL, column_axis);
	float across = dot(radial, side) * inversesqrt(max(dot(radial, radial) * dot(side, side), 0.000001));
	float foot = exp(-h * 14.0);
	float width = mix(0.092, 0.16, foot);
	// Conserve the needle's brightness as its width falls below one screen pixel.
	float pixel = fwidth(across);
	float filtered_width = sqrt(width * width + 0.49 * pixel * pixel);
	float needle = exp(-across * across / (filtered_width * filtered_width)) * width / filtered_width;

	vec4 flow = texture(flow_noise, vec2(UV.x, h * 0.37 - effect_time * 0.46));
	float cycles = UV.x * 29.0 + (flow.a - 0.5) * 0.72 + 0.06 * sin(TAU * (h - effect_time));
	float thread = pow(0.5 + 0.5 * cos(TAU * cycles), 6.0);
	thread = mix(thread, 0.226, smoothstep(0.18, 0.55, fwidth(cycles)));
	float veil = (1.0 - smoothstep(0.20, 1.0, abs(across))) * (0.22 + 0.78 * flow.a);
	vec3 aura = mix(vec3(0.72, 0.055, 0.14), vec3(1.32, 0.22, 0.095), 0.66 * flow.b + 0.34 * foot);
	aura *= veil * (0.25 + 0.72 * thread + 0.26 * foot);

	float taper = exp(-1.48 * h * h) * (1.0 - smoothstep(0.74, 1.0, h));
	ALBEDO = mix(aura, vec3(2.4, 1.95, 1.65), needle);
	ALPHA = opacity * taper * (1.0 - smoothstep(0.80, 1.0, abs(across)));
}
