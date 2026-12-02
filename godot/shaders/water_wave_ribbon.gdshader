shader_type spatial;
// The opaque screen copy already includes the station's volumetric fog.
render_mode unshaded, fog_disabled, blend_mix, cull_disabled, depth_draw_never;

uniform sampler2D ribbon_sheet : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D flow_noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wave_normal : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform float effect_time = 0.0;
uniform float opacity : hint_range(0.0, 1.0) = 1.0;
uniform float flow_offset = 0.0;
uniform float u_tiles = 1.25;
uniform float emission_boost : hint_range(0.1, 2.5) = 1.0;

void fragment() {
	float stream = UV.x * u_tiles + flow_offset;
	vec4 field = texture(flow_noise, vec2(stream * 0.61 - effect_time * 0.12, UV.y * 0.48));
	vec2 curl = field.rg * 2.0 - 1.0;
	float across = UV.y + curl.y * 0.046 * sin(PI * UV.y);
	// The baked foaming edge occupies the TOP of the PNG, at mesh V = 1.
	vec2 water_uv = vec2(stream - effect_time * 0.51 + curl.x * 0.039,
			clamp(1.0 - across, 0.001, 0.999));
	vec4 water = texture(ribbon_sheet, water_uv);
	vec2 slope = texture(wave_normal, water_uv).rg * 2.0 - 1.0;
	vec2 ripple_uv = vec2(stream * 1.65 - effect_time * 0.88 + curl.x * 0.039, water_uv.y * 1.65);
	vec2 ripple = texture(wave_normal, ripple_uv).rg * 2.0 - 1.0;
	vec3 n_ts = normalize(vec3(slope + 0.20 * ripple, sqrt(max(0.0001, 1.0 - dot(slope, slope)))));

	// Folded strips can lack a usable tangent frame. Keep their geometric normal at the fold.
	vec3 n_view = VIEW;
	if (dot(NORMAL, NORMAL) > 0.000001) {
		n_view = normalize(NORMAL);
		if (abs(dot(cross(TANGENT, BINORMAL), n_view)) > 0.0001) {
			n_view = normalize(TANGENT * n_ts.x + BINORMAL * n_ts.y + NORMAL * n_ts.z);
		}
	}
	if (dot(n_view, VIEW) < 0.0) {
		n_view = -n_view;
	}
	vec3 half_vector = normalize(vec3(-0.46, 0.78, 0.42)) + VIEW;
	vec3 half_dir = half_vector * inversesqrt(max(dot(half_vector, half_vector), 0.000001));
	float specular = pow(max(dot(n_view, half_dir), 0.0), 96.0);
	float fresnel = pow(1.0 - clamp(abs(dot(n_view, VIEW)), 0.0, 1.0), 2.8);

	float tips = smoothstep(0.0, 0.07, UV.x) * smoothstep(0.0, 0.16, 1.0 - UV.x);
	vec2 refract_uv = clamp(SCREEN_UV + n_ts.xy * (0.017 * water.r * opacity * tips), vec2(0.002), vec2(0.998));
	vec3 bg = texture(screen_tex, refract_uv).rgb;
	vec3 body = bg * mix(vec3(1.0), vec3(0.68, 0.88, 0.96), water.r * 0.65);
	body += water.r * emission_boost * (vec3(0.23, 0.43, 0.54) * fresnel + vec3(1.75, 2.02, 2.12) * specular);

	// The baked bow saturates G across a wide band. Confine its white highlight to the lip.
	float crest_distance = abs(across - (0.918 + 0.014 * curl.x));
	float crest = (1.0 - smoothstep(0.005, 0.034, crest_distance))
			* smoothstep(0.52, 0.94, water.g) * (0.5 + 0.5 * water.b);
	float wake = 1.0 - smoothstep(0.73, 0.86, across);
	float filaments = smoothstep(0.52, 0.90, water.g) * (0.32 + 0.68 * water.b);
	float beads = smoothstep(0.27, 0.71, water.g) * (1.0 - smoothstep(0.08, 0.66, water.r));
	float foam = max(crest, wake * max(filaments, beads));
	ALBEDO = mix(body, vec3(1.50, 1.82, 2.02) * emission_boost, foam);

	// Each surge coil sees the same opaque scene copy. Limit coverage where the six coils cross.
	float single_sheet = smoothstep(0.60, 0.88, emission_boost);
	float strand_density = 0.46 * water.g + 0.28 * water.b + 0.26 * field.a;
	float erosion = smoothstep(0.13, 0.72, strand_density);
	float film_alpha = water.r * mix(0.15, 0.64, single_sheet) * mix(0.22, 1.0, erosion);
	float highlight = max(foam, water.r * max(specular, 0.40 * fresnel));
	ALPHA = opacity * tips * water.a * mix(film_alpha, mix(0.43, 0.92, single_sheet), highlight);
}
