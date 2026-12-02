shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;

uniform sampler2D flow_noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float effect_time = 0.0;
uniform float opacity : hint_range(0.0, 1.0) = 1.0;
uniform float gather : hint_range(0.0, 1.0) = 1.0;
uniform float warmth : hint_range(0.0, 1.0) = 0.0;
uniform bool star_flare = false;

// Only the intersections of two caustic ridges catch a bright pin of light.
float caustic_flecks(float ridge, float crossing) {
	return smoothstep(0.82, 0.98, ridge) * smoothstep(0.68, 0.94, crossing);
}

vec3 impact_puddle(vec2 p, vec2 footprint_offset) {
	// Each pillar samples a different patch of the same tileable water field.
	vec2 drift = vec2(0.029, -0.018) * effect_time;
	vec4 flow = texture(flow_noise, p * 0.37 + footprint_offset + drift);
	vec2 warped = p + (flow.rg - 0.5) * 0.49;
	vec4 film = texture(flow_noise, warped * vec2(0.64, 1.28) + footprint_offset - drift);
	float shore = length(warped * vec2(1.04, 0.91)) + (flow.a - 0.5) * 0.46;
	float wet = (1.0 - smoothstep(0.44, 0.85, shore)) * smoothstep(0.10, 0.59, film.a + 0.13);
	float bounce = exp(-dot(warped, warped) * 7.0);
	float flecks = caustic_flecks(film.b, flow.b);
	vec3 rose = mix(vec3(0.17, 0.034, 0.053), vec3(0.64, 0.18, 0.12), bounce);
	vec3 glints = mix(vec3(1.24, 0.53, 0.52), vec3(1.88, 1.33, 0.94), bounce);
	return wet * (rose * (0.21 + 0.30 * film.a) + glints * flecks);
}

// The gap between the two closest ice grains vanishes along a fracture.
float ice_fracture(vec2 pos) {
	vec2 cell = floor(pos);
	vec2 local = fract(pos);
	float closest = 8.0;
	float second = 8.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 neighbor = vec2(float(x), float(y));
			vec2 id = cell + neighbor;
			vec2 jitter = fract(sin(vec2(dot(id, vec2(127.1, 311.7)),
					dot(id, vec2(269.5, 183.3)))) * 4375.53);
			vec2 delta = neighbor + 0.17 + 0.66 * jitter - local;
			float distance_sq = dot(delta, delta);
			second = min(second, max(closest, distance_sq));
			closest = min(closest, distance_sq);
		}
	}
	float gap = sqrt(second) - sqrt(closest);
	float half_width = 0.016;
	float footprint = max(0.5 * fwidth(gap), 0.003);
	float coverage = 1.0 - smoothstep(max(0.0, half_width - footprint), half_width + footprint, gap);
	return coverage * min(1.0, half_width / footprint);
}

vec3 frost_gather(vec2 p) {
	float radius = length(p);
	vec4 flow = texture(flow_noise, p * 0.34 + vec2(0.21, 0.09));
	vec2 warped = p + (flow.rg - 0.5) * 0.40;
	vec4 detail = texture(flow_noise, warped * 0.93 - vec2(0.021, 0.033) * effect_time);
	float flecks = caustic_flecks(detail.b, flow.b);
	float cracks = ice_fracture(mix(p, warped, 0.32) * vec2(3.10, 2.58) + vec2(0.37, 0.14));
	cracks *= smoothstep(0.18, 0.64, flow.a) * (0.32 + 0.68 * detail.b);
	float phase = TAU * (length(warped) * 2.7 + (detail.a - 0.5) * 0.48 + effect_time * 0.95);
	float ripples = pow(0.5 + 0.5 * cos(phase), 6.0) * smoothstep(0.52, 0.80, detail.a);
	float falloff = exp(-radius * radius * 2.6);
	vec3 frost = vec3(0.045, 0.20, 0.26) * (0.09 + 0.20 * flow.a);
	frost += vec3(0.63, 1.15, 1.34) * cracks * (0.56 + 0.48 * gather);
	frost += vec3(0.44, 0.88, 1.05) * (0.24 * ripples);
	frost += vec3(0.96, 1.44, 1.62) * flecks * (0.24 + 0.34 * gather);
	float core = exp(-radius * radius * 940.0) * (0.38 + 0.62 * gather);
	float freezing = smoothstep(0.18, 0.52, gather);
	// Before the frost gathers, the lateral cut leaves a diffuse film of water.
	vec3 water = vec3(0.060, 0.18, 0.24) * (0.18 + 0.40 * flow.a);
	water += vec3(0.28, 0.48, 0.54) * (0.10 + 0.33 * detail.b) * smoothstep(0.32, 0.71, detail.a);
	vec3 reflected = mix(water, frost, freezing) * falloff;
	return mix(reflected, vec3(1.15, 1.85, 2.20), core * freezing);
}

vec3 star_light(vec2 p) {
	vec2 d = abs(p);
	float horizontal = exp(-d.y * 185.0 - d.x * 4.9);
	float vertical = exp(-d.x * 145.0 - d.y * 11.3);
	float core = exp(-dot(p, p) * 1480.0);
	float star = max(core, max(horizontal, 0.76 * vertical));
	vec3 halo = mix(vec3(0.10, 0.51, 0.68), vec3(0.74, 0.21, 0.14), warmth);
	vec3 glint = mix(vec3(1.48, 1.82, 1.90), vec3(1.90, 1.60, 1.39), warmth);
	return mix(halo * exp(-length(p) * 19.0), glint, star);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	if (star_flare) {
		// Ordered edges give the inward smoothstep(0.92, 0.28, r) on every backend.
		float window = 1.0 - smoothstep(0.28, 0.92, length(p));
		ALBEDO = star_light(p) * window;
		ALPHA = opacity * window;
	} else {
		if (warmth > 0.5) {
			ALBEDO = impact_puddle(p, NODE_POSITION_WORLD.xz * vec2(0.237, 0.319));
		} else {
			ALBEDO = frost_gather(p);
		}
		ALPHA = opacity * (1.0 - smoothstep(0.67, 0.98, length(p)));
	}
}
