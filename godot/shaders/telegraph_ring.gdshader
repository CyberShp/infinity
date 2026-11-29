shader_type spatial;
render_mode unshaded, cull_disabled, blend_mix, depth_draw_never;

uniform int u_mode = 0;
uniform float u_half_angle_rad = 1.134464;
uniform float u_fill : hint_range(0.0, 1.0) = 0.0;
uniform float u_parry_flash : hint_range(0.0, 1.0) = 0.0;
uniform vec4 u_base_color : source_color = vec4(0.98, 0.18, 0.085, 1.0);
uniform vec4 u_flash_color : source_color = vec4(1.0, 0.82, 0.39, 1.0);
uniform float u_alpha : hint_range(0.0, 1.0) = 1.0;

void fragment() {
	vec2 point = UV * 2.0 - 1.0;
	float progress;
	float interior;
	if (u_mode == 0) {
		progress = length(point);
		float side = point.y * sin(u_half_angle_rad) - abs(point.x) * cos(u_half_angle_rad);
		interior = min(1.0 - progress, side);
	} else {
		progress = UV.y;
		interior = min((1.0 - abs(point.x)) * 0.32, min(progress, 1.0 - progress));
	}
	float boundary = smoothstep(0.0, 0.009, interior);
	float outline = 1.0 - smoothstep(0.014, 0.030, interior);
	float wave = 1.0 - smoothstep(0.0, 0.065, abs(progress - u_fill));
	float fill = 1.0 - smoothstep(u_fill, u_fill + 0.055, progress);
	float etched = 0.035 * step(0.87, fract((point.x - point.y) * 24.0));
	vec3 tint = mix(u_base_color.rgb, u_flash_color.rgb, u_parry_flash);
	ALBEDO = tint * (0.9 + 0.95 * outline + u_parry_flash * (0.75 + wave));
	ALPHA = u_alpha * boundary * (0.075 + etched + 0.24 * fill + 0.22 * wave
		+ 0.64 * outline + u_parry_flash * 0.15);
}
