shader_type spatial;
// The liquid core samples the fogged opaque scene directly.
render_mode unshaded, fog_disabled, blend_mix, cull_disabled, depth_draw_never;

uniform sampler2D splash_atlas : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D flow_noise : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform float effect_time = 0.0;
uniform float opacity : hint_range(0.0, 1.0) = 1.0;
uniform float frame : hint_range(0.0, 15.0) = 0.0;
uniform float warmth : hint_range(0.0, 1.0) = 0.0;
uniform bool mist_puff = false;
varying vec4 mist_color;
varying float mist_seed;

void vertex() {
	mist_color = COLOR;
	mist_seed = fract(float(INSTANCE_ID) * 0.61803399 + 0.155);
	if (mist_puff) {
		// Columns of MODEL_MATRIX include the analytical MultiMesh instance dimensions.
		vec3 size = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz),
				length(MODEL_MATRIX[2].xyz));
		MODELVIEW_MATRIX = mat4(vec4(size.x, 0.0, 0.0, 0.0), vec4(0.0, size.y, 0.0, 0.0),
				vec4(0.0, 0.0, size.z, 0.0), MODELVIEW_MATRIX[3]);
	}
}

vec4 sample_cell(float index, vec2 local_uv) {
	vec2 tile = vec2(mod(index, 4.0), floor(index * 0.25));
	// Inset in atlas space. Reserve extra room for the mip footprint on distant cards.
	vec2 atlas_uv = (tile + local_uv) * 0.25;
	vec2 dx = dFdx(local_uv) * 0.25;
	vec2 dy = dFdy(local_uv) * 0.25;
	float footprint = max(length(dx), length(dy));
	float limit = min(1.0, 0.0625 / max(footprint, 0.00001));
	vec2 inset = max(1.5 / vec2(textureSize(splash_atlas, 0)), vec2(1.5 * footprint * limit));
	vec2 cell_min = tile * 0.25;
	return textureGrad(splash_atlas, clamp(atlas_uv, cell_min + inset, cell_min + vec2(0.25) - inset),
			dx * limit, dy * limit);
}

vec4 splash_layer(vec2 card_uv, vec2 screen_uv) {
	vec2 curl = texture(flow_noise, card_uv * 0.81 + vec2(-effect_time * 0.11, effect_time * 0.09)).rg * 2.0 - 1.0;
	vec2 uv = card_uv + 0.013 * curl * (4.0 * card_uv * (1.0 - card_uv));
	float phase = clamp(frame, 0.0, 15.0);
	float i = floor(phase);
	vec4 a = sample_cell(i, uv);
	vec4 b = sample_cell(min(i + 1.0, 15.0), uv);
	float f = smoothstep(0.0, 1.0, fract(phase));
	float density = mix(a.a, b.a, f);
	// Blend coverage and radiance together to preserve thin moving foam and isolated droplets.
	vec3 baked = mix(a.rgb * a.a, b.rgb * b.a, f) / max(0.001, density);
	float luminance = dot(baked, vec3(0.2126, 0.7152, 0.0722));
	float liquid_light = smoothstep(0.32, 0.81, luminance);
	float foam = smoothstep(0.72, 0.94, luminance);
	// Only continuous, darker folds bend the opaque scene. Isolated spray carries its own glint.
	float core = smoothstep(0.28, 0.78, density) * (1.0 - liquid_light);
	vec2 refract_uv = clamp(screen_uv + curl * (0.009 * core * opacity), vec2(0.002), vec2(0.998));
	vec3 glass = textureLod(screen_tex, refract_uv, 0.0).rgb * vec3(0.77, 0.90, 0.97);
	vec3 trough = mix(vec3(0.035, 0.091, 0.14), glass, core);
	vec3 silver = vec3(0.43, 0.59, 0.66);
	vec3 water = mix(mix(trough, silver, liquid_light), vec3(1.48, 1.63, 1.70), foam);
	float droplet = foam * (1.0 - smoothstep(0.30, 0.72, density));
	water += vec3(0.39, 0.47, 0.52) * droplet;
	float coverage = density * mix(0.62 + 0.16 * liquid_light, 1.0, foam);
	coverage += 0.22 * droplet * smoothstep(0.025, 0.20, density) * (1.0 - density);

	// Ground contact is at v = 0.73 in the bake. Only lit folds near the pillar foot catch its color.
	vec2 foot = (uv - vec2(0.50, 0.73)) / vec2(0.34, 0.145);
	float bounce = (1.0 - smoothstep(0.27, 1.0, length(foot))) * smoothstep(0.30, 0.84, warmth);
	float thin_film = 1.0 - smoothstep(0.50, 0.96, density);
	float rim = max(foam, thin_film * liquid_light);
	vec3 reflected = mix(vec3(1.14, 0.16, 0.24), vec3(1.72, 0.96, 0.43), foam);
	return vec4(mix(water, reflected, 0.87 * bounce * rim), coverage);
}

vec4 vapor_layer(vec2 card_uv, float seed, vec4 tint) {
	vec2 p = 2.0 * card_uv - 1.0;
	vec2 drift = vec2(0.067, -0.11) * effect_time + seed * vec2(1.37, 3.13);
	vec4 curls = texture(flow_noise, card_uv * 0.58 + drift);
	vec2 bend = (curls.rg - 0.5) * 0.23;
	vec4 filaments = texture(flow_noise, card_uv * vec2(1.41, 2.72) + bend + drift * 0.61);
	float cloud = 0.66 * curls.a + 0.34 * filaments.a;
	float radius = length(p + bend * 0.79);
	float edge = (1.0 - smoothstep(0.31, 0.99, radius)) * (1.0 - smoothstep(0.82, 1.0, length(p)));
	// Intersections of two caustic ridges concentrate the light into small spray flecks.
	float flecks = smoothstep(0.87, 0.99, filaments.b) * smoothstep(0.83, 0.98, curls.b);
	float density = smoothstep(0.16, 0.73, cloud) * (0.49 + 0.51 * flecks);
	vec3 scatter = tint.rgb * (0.75 + 0.34 * cloud) + vec3(1.15, 1.42, 1.61) * flecks;
	return vec4(scatter, tint.a * density * edge * 0.20);
}

void fragment() {
	vec4 layer;
	if (mist_puff) {
		layer = vapor_layer(UV, mist_seed, mist_color);
	} else {
		layer = splash_layer(UV, SCREEN_UV);
	}
	ALBEDO = layer.rgb;
	ALPHA = layer.a * opacity;
}
