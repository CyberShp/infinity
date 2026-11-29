shader_type spatial;
render_mode unshaded, cull_back, blend_add, depth_draw_never;

uniform float dome_alpha : hint_range(0.0, 1.0) = 0.0;
uniform float time_offset = 0.0;

void fragment() {
	// The back half of SphereMesh's UV range belongs to the flat underside.
	float height_ratio = max(cos(UV.y * PI), 0.0);
	float shell = 1.0 - smoothstep(0.50, 0.505, UV.y);
	float grazing = 1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float fresnel = pow(grazing, 2.1);
	float contact = exp(-height_ratio * 42.0);
	float upper_ring = exp(-abs(height_ratio - 0.085) * 75.0) * 0.28;
	float azimuth = UV.x * TAU;
	float scroll = sin(azimuth * 9.0 + height_ratio * 23.0 - time_offset * 3.2)
		+ 0.54 * sin(azimuth * 17.0 - height_ratio * 15.0 + time_offset * 2.5);
	float wisps = smoothstep(0.55, 1.42, scroll) * (0.06 + fresnel * 0.16);
	float glow = 0.045 + fresnel * 0.74 + contact * 0.92 + upper_ring + wisps;
	ALBEDO = mix(vec3(1.0, 0.74, 0.32), vec3(1.0, 0.96, 0.82), max(fresnel, contact))
		* (1.35 + fresnel * 1.85 + contact * 2.1);
	ALPHA = clamp(glow * shell * dome_alpha, 0.0, 0.92);
}
