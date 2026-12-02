shader_type canvas_item;
render_mode unshaded;

varying vec4 sprite_tint;

void vertex() {
	sprite_tint = COLOR;
}

void fragment() {
	float row = floor(FRAGCOORD.y);
	float shift = round(sin(row * 0.52 + TIME * 3.0) * 0.85);
	vec2 texel = TEXTURE_PIXEL_SIZE;
	vec2 uv = UV + vec2(shift * texel.x, 0.0);
	vec2 first = REGION_RECT.xy + 0.5 * texel;
	vec2 last = REGION_RECT.xy + REGION_RECT.zw - 0.5 * texel;
	vec4 reflection = texture(TEXTURE, clamp(uv, first, last));
	COLOR = reflection * sprite_tint * vec4(0.41, 0.69, 0.75, 1.0);
}
