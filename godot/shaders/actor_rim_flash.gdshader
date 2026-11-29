shader_type spatial;
render_mode blend_add, depth_draw_never, cull_back, unshaded;

uniform vec4 u_rim_color : source_color = vec4(0.45, 0.94, 1.0, 1.0);
uniform float u_rim_power = 3.0;
uniform float u_rim_strength = 0.12;
uniform float u_hit_flash : hint_range(0.0, 1.0) = 0.0;
uniform float u_stagger_glow : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	float fresnel = pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), u_rim_power);
	float pulse = 0.65 + 0.35 * sin(TIME * 10.0);
	vec3 stagger_color = mix(vec3(1.0, 0.22, 0.045), vec3(1.0, 0.68, 0.21), pulse);
	vec3 edge = mix(u_rim_color.rgb, stagger_color, u_stagger_glow);
	ALBEDO = mix(edge * 1.65, vec3(2.0, 1.94, 1.80), u_hit_flash);
	ALPHA = clamp(fresnel * (u_rim_strength + u_stagger_glow * pulse * 0.55) +
		u_hit_flash * 0.68 + u_stagger_glow * 0.075, 0.0, 1.0);
}
