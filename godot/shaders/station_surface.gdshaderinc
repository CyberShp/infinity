float station_hash(vec2 cell) {
	vec3 p = fract(cell.xyx * 0.1031);
	p += dot(p, p.yzx + 33.33);
	return fract((p.x + p.y) * p.z);
}

float station_noise(vec2 p) {
	vec2 cell = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(station_hash(cell), station_hash(cell + vec2(1.0, 0.0)), u.x),
		mix(station_hash(cell + vec2(0.0, 1.0)), station_hash(cell + vec2(1.0)), u.x),
		u.y
	);
}

// Fade each grain octave toward its mean once it is too fine for a pixel.
float station_filtered_noise(vec2 p) {
	vec2 footprint = fwidth(p);
	float coverage = 1.0 - smoothstep(0.45, 1.2, max(footprint.x, footprint.y));
	return mix(0.5, station_noise(p), coverage);
}

// Convert a height field in meters into a surface gradient in view space.
vec3 station_bump(vec3 view_pos, vec3 normal, vec2 height_derivative) {
	vec3 dpdx = dFdx(view_pos);
	vec3 dpdy = dFdy(view_pos);
	vec3 r1 = cross(dpdy, normal);
	vec3 r2 = cross(normal, dpdx);
	float det = dot(dpdx, r1);
	vec3 gradient = height_derivative.x * r1 + height_derivative.y * r2;
	return normalize(normal - gradient * sign(det) / max(abs(det), 1e-12));
}
