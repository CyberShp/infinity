shader_type spatial;

uniform sampler2D slate_texture : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D wet_roughness : filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 uv1_scale = vec3(11.0, 8.6, 1.0);

void fragment() {
	float finish = texture(wet_roughness, UV).r;
	vec3 tile = texture(slate_texture, UV * uv1_scale.xy).rgb;
	ALBEDO = tile * mix(0.77, 1.0, smoothstep(0.27, 0.97, finish));
	ROUGHNESS = finish * 0.84;
	SPECULAR = mix(0.6, 0.38, finish);
}
