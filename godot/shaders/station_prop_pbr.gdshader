shader_type spatial;
render_mode cull_disabled;

#include "res://shaders/station_surface.gdshaderinc"

uniform sampler2D base_texture : source_color, hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D emission_texture : source_color, hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 base_tint : source_color = vec4(1.0);
uniform vec4 emission_tint : source_color = vec4(1.0);
uniform float emission_energy = 1.0;
uniform float base_roughness = 0.66;
uniform float base_metallic = 0.22;
instance uniform float brushed_finish : hint_range(0.0, 1.0) = 0.72;

varying vec3 v_world_pos;
varying vec3 v_world_normal;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = MODEL_NORMAL_MATRIX * NORMAL;
}

float prop_grain(vec3 p, vec3 weights, vec2 frequency) {
	return dot(weights, vec3(
		station_filtered_noise(p.zy * frequency),
		station_filtered_noise(p.xz * frequency),
		station_filtered_noise(p.xy * frequency)
	));
}

void fragment() {
	vec3 weights = pow(abs(normalize(v_world_normal)), vec3(4.0));
	weights /= weights.x + weights.y + weights.z;
	float grain = prop_grain(v_world_pos, weights, mix(vec2(58.0), vec2(15.0, 152.0), brushed_finish));
	float wear = prop_grain(v_world_pos + vec3(2.6, 7.4, 4.1), weights, vec2(11.0));
	float contact = 1.0 - smoothstep(0.0, 0.45, v_world_pos.y + (wear - 0.5) * 0.075);
	vec3 texel = texture(base_texture, UV).rgb * base_tint.rgb;
	float luminance = dot(texel, vec3(0.2126, 0.7152, 0.0722));
	vec3 grounded = mix(texel, vec3(luminance), 0.46) * vec3(0.78, 0.81, 0.84);
	float height = (grain - 0.5) * mix(0.00125, 0.00056, brushed_finish) + (wear - 0.5) * 0.0014;
	NORMAL = station_bump(VERTEX, normalize(NORMAL), vec2(dFdx(height), dFdy(height)));
	ALBEDO = grounded * (0.94 + 0.12 * grain) * (1.0 - 0.32 * contact);
	ROUGHNESS = clamp(base_roughness + (grain - 0.5) * 0.21 + (wear - 0.5) * 0.09, 0.32, 0.95);
	METALLIC = base_metallic;
	AO = 1.0 - 0.48 * contact;
	AO_LIGHT_AFFECT = 0.22;
	vec3 detail_light = texture(emission_texture, UV).rgb * emission_tint.rgb;
	float detail_value = dot(detail_light, vec3(0.2126, 0.7152, 0.0722));
	EMISSION = mix(detail_light, vec3(detail_value), 0.53) * min(emission_energy, 1.0) * 0.31;
}
