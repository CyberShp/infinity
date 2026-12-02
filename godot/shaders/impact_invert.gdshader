shader_type canvas_item;
render_mode unshaded;

uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform int u_phase = 0;
uniform float u_strength = 0.0;

void fragment() {
	vec3 scene = textureLod(screen_tex, SCREEN_UV, 0.0).rgb;
	float luma = dot(scene, vec3(0.2126, 0.7152, 0.0722));
	vec2 p = (SCREEN_UV - 0.5) * vec2(SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x, 1.0);
	float angle = atan(p.y, p.x + 0.00001);
	float spoke = step(0.975, cos(angle * 54.0 + 0.37 * sin(angle * 43.0)));
	float speed = spoke * step(0.24 + 0.13 * sin(angle * 17.0), length(p));
	float value = step(mix(0.25, 0.17, smoothstep(0.20, 0.59, length(p))), luma) * (1.0 - speed);
	if (u_phase == 1) {
		value = 1.0 - value;
	}
	float slash_dist = abs(p.y + p.x * 0.39 - 0.024);
	float accent = (1.0 - smoothstep(0.001, 0.003, slash_dist))
		* step(abs(p.x + 0.02), 0.24) * step(0.27, scene.b);
	vec3 ink = mix(vec3(0.012, 0.016, 0.026), vec3(1.0), value);
	COLOR = vec4(mix(scene, mix(ink, vec3(0.32, 0.91, 1.0), accent), u_strength), 1.0);
}
