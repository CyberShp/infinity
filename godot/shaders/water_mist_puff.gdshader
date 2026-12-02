shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never;

uniform sampler2D flow_noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float effect_time = 0.0;
uniform float opacity : hint_range(0.0, 1.0) = 1.0;
varying vec4 mist_color;
varying float mist_seed;

void vertex() {
	mist_color = COLOR;
	mist_seed = fract(float(INSTANCE_ID) * 0.61803399 + 0.155);
	vec3 size = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz),
			length(MODEL_MATRIX[2].xyz));
	MODELVIEW_MATRIX = mat4(vec4(size.x, 0.0, 0.0, 0.0), vec4(0.0, size.y, 0.0, 0.0),
			vec4(0.0, 0.0, size.z, 0.0), MODELVIEW_MATRIX[3]);
}

void fragment() {
	vec2 p = 2.0 * UV - 1.0;
	vec2 drift = vec2(0.067, -0.11) * effect_time + mist_seed * vec2(1.37, 3.13);
	vec4 curls = texture(flow_noise, UV * 0.58 + drift);
	vec2 bend = (curls.rg - 0.5) * 0.23;
	vec4 filaments = texture(flow_noise, UV * vec2(1.41, 2.72) + bend + drift * 0.61);
	float cloud = 0.66 * curls.a + 0.34 * filaments.a;
	float radius = length(p + bend * 0.79);
	float edge = (1.0 - smoothstep(0.31, 0.99, radius)) * (1.0 - smoothstep(0.82, 1.0, length(p)));
	float sparkle = pow(filaments.b, 2.2) * 0.78;
	float density = smoothstep(0.22, 0.76, cloud) * (0.45 + 0.55 * filaments.b);
	ALBEDO = mist_color.rgb * (0.58 + 0.40 * cloud + sparkle);
	ALPHA = mist_color.a * (density + sparkle * 0.32) * edge * 0.20 * opacity;
}
