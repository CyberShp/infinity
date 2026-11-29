"""Bake the C06 metro cab PBR library with system Python, NumPy and Pillow.

U follows the brush/flute direction. On upright faces V points up. The sign,
glazing, and sill-runoff decals use an entire 0..1 UV island per face.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


OUTPUT = Path(__file__).resolve().parent / "textures" / "C06_metro_train_head"
SIZE = 1024
X, Y = np.meshgrid(np.arange(SIZE, dtype=np.float32), np.arange(SIZE, dtype=np.float32))
U, V_DOWN = X / SIZE, Y / SIZE


def clip(values):
    return np.clip(values, 0.0, 1.0)


def noise(rng, columns, rows, width=SIZE, height=SIZE):
    """Wrap an interpolated lattice across both edges; keep grain tileable."""
    grid = rng.uniform(-1.0, 1.0, (rows, columns)).astype(np.float32)
    x = np.arange(width, dtype=np.float32) * (columns / width)
    y = np.arange(height, dtype=np.float32) * (rows / height)
    ix, iy = x.astype(int), y.astype(int)
    fx, fy = x - ix, y - iy
    fx = (fx * fx * (3.0 - 2.0 * fx)).astype(np.float32)
    fy = (fy * fy * (3.0 - 2.0 * fy)).astype(np.float32)[:, None]
    ix2 = (ix + 1) % columns
    iy2 = (iy + 1) % rows
    top = grid[iy[:, None], ix] * (1 - fx) + grid[iy[:, None], ix2] * fx
    bot = grid[iy2[:, None], ix] * (1 - fx) + grid[iy2[:, None], ix2] * fx
    return top * (1 - fy) + bot * fy


def grain(rng):
    return rng.normal(0, 1, (SIZE, SIZE)).astype(np.float32)


def patina(rng):
    # Clouded films, elongated drying marks, coarse corrosion islands, grain.
    cloud = 0.50 * noise(rng, 5, 6) + 0.33 * noise(rng, 11, 15) + 0.17 * noise(rng, 28, 40)
    rain = 0.54 * noise(rng, 55, 4) + 0.28 * noise(rng, 126, 8) + 0.18 * noise(rng, 250, 18)
    crust = 0.50 * noise(rng, 40, 45) + 0.30 * noise(rng, 95, 110) + 0.20 * noise(rng, 290, 325)
    brush = 0.65 * noise(rng, 13, 740) + 0.35 * noise(rng, 29, 951)
    return cloud, rain, crust, brush, grain(rng)


def delta(value, center):
    return (value - center + SIZE / 2) % SIZE - SIZE / 2


def mix(rgb, color, mask):
    return rgb + (np.asarray(color, dtype=np.float32) - rgb) * clip(mask)[..., None]


def rgb(base, variations):
    return np.asarray(base, dtype=np.float32) + variations[..., None]


def scratch_mask(rng, count, vertical=False):
    layer = Image.new("L", (SIZE, SIZE))
    draw = ImageDraw.Draw(layer)
    for _ in range(count):
        x, y = rng.uniform(0, SIZE, 2)
        length = min(170, 4 + rng.exponential(24))
        angle = rng.normal(0, 0.14) + (np.pi * 0.5 if vertical else 0)
        dx, dy = length * np.cos(angle), length * np.sin(angle)
        shade = int(rng.uniform(42, 183))
        points = [(x, y), (x + dx * 0.52, y + dy * 0.52 + rng.uniform(-0.8, 0.8)), (x + dx, y + dy)]
        # Wrapping entire strokes also preserves derivative continuity at UV seams.
        for ox in (-SIZE, 0, SIZE):
            for oy in (-SIZE, 0, SIZE):
                draw.line([(int(px + ox), int(py + oy)) for px, py in points], fill=shade)
    return np.asarray(layer.filter(ImageFilter.GaussianBlur(0.35)), dtype=np.float32) / 255


def save_image(key, channel, pixels):
    pixels = np.clip(np.rint(pixels), 0, 255).astype(np.uint8)
    path = OUTPUT / f"{key}_{channel}.png"
    Image.fromarray(pixels).save(path, compress_level=6)
    with Image.open(path) as image:
        image.verify()
    if path.stat().st_size == 0:
        raise ValueError(f"Empty texture: {path}")
    print(f"{path.name:24s} {pixels.shape[1]}x{pixels.shape[0]}  {path.stat().st_size:>9,} B")


def normal_map(height):
    """Sobel emboss in pixel units; image rows run opposite tangent-space +V."""
    h = height.astype(np.float32)
    up, down = np.roll(h, 1, 0), np.roll(h, -1, 0)
    left, right = np.roll(h, 1, 1), np.roll(h, -1, 1)
    dx = (np.roll(up, -1, 1) + 2 * right + np.roll(down, -1, 1)
          - np.roll(up, 1, 1) - 2 * left - np.roll(down, 1, 1)) / 8
    dy = (np.roll(left, -1, 0) + 2 * down + np.roll(right, -1, 0)
          - np.roll(left, 1, 0) - 2 * up - np.roll(right, 1, 0)) / 8
    scale = 1 / np.sqrt(dx * dx + dy * dy + 1)
    return (np.stack((-dx * scale, dy * scale, scale), axis=-1) + 1) * 127.5


def save_pbr(key, albedo, roughness, metallic, height, alpha=None, emission=None):
    save_image(key, "albedo", albedo)
    save_image(key, "roughness", clip(roughness) * 255)
    save_image(key, "metallic", clip(metallic) * 255)
    save_image(key, "normal", normal_map(height))
    if alpha is not None:
        save_image(key, "alpha", clip(alpha) * 255)
    if emission is not None:
        save_image(key, "emission", emission)


def riveted_lap(rng, x_pos, spacing, radius):
    """Stamped heads and rolled lap with accumulated oxide on its leeward side."""
    across = delta(X, x_pos)
    joint = np.exp(-(across / 1.7) ** 2)
    lip = np.exp(-((across - 2.8) / 1.6) ** 2)
    head, ring, halo, trails = [np.zeros_like(X) for _ in range(4)]
    count = max(1, round(SIZE / spacing))
    for i in range(count):
        cx = x_pos + 11 + rng.uniform(-0.6, 0.6)
        cy = (i + 0.47) * SIZE / count
        dx, dy = delta(X, cx), delta(Y, cy)
        dist = np.hypot(dx, dy)
        head += np.clip(1 - (dist / radius) ** 2, 0, 1)
        ring += np.exp(-((dist - radius * 1.04) / 0.9) ** 2)
        halo += np.exp(-(dist / (radius * 2.5)) ** 2)
        length, bend = rng.uniform(23, 104), rng.uniform(-2.7, 2.7)
        tail = np.maximum(dy, 0)
        path = dx - bend * np.sin(tail / 36)
        trails += (dy > 0) * np.exp(-tail / length) * np.exp(-(path / (2.5 + tail / 70)) ** 2)
    return joint, lip, head, ring, clip(halo), clip(trails)


def bake_steel():
    rng = np.random.default_rng(60601)
    cloud, rain, crust, brush, fine = patina(rng)
    joint, lip, heads, rings, halos, trails = riveted_lap(rng, 773, 176, 3.35)
    score = scratch_mask(rng, 360)
    # Neutral stainless with its high conductor reflectance under a variable oxide/dirt film.
    film = clip(0.13 + 0.52 * cloud + 0.30 * rain + 0.16 * crust)
    rust = clip((halos * 0.40 + trails * 0.62) * (0.73 + crust * 1.1) + (cloud + rain * 0.5 + crust * 0.60 - 0.73) * 1.80)
    base = rgb((192, 194, 194), cloud * 11 + rain * 9 + brush * 7 + fine * 2 + score * 21 - joint * 28 + lip * 7)
    base = mix(base, (88, 86, 79), film)
    base = mix(base, (87, 57, 41), rust)
    base = mix(base, (59, 54, 49), rings * 0.47)
    rough = 0.31 + 0.08 * brush + 0.09 * rain + 0.45 * film + 0.41 * rust + 0.11 * joint - 0.23 * score
    metal = 0.96 - 0.65 * film - 0.86 * rust - 0.25 * rings
    height = 0.12 * brush + 0.033 * fine + 0.31 * crust * rust - 0.48 * score - 2.3 * joint + 1.4 * lip + 1.6 * heads - 0.9 * rings
    save_pbr("steel", base, rough, metal, height)


def bake_stripe():
    rng = np.random.default_rng(60602)
    cloud, rain, crust, brush, fine = patina(rng)
    scores = scratch_mask(rng, 510) + scratch_mask(rng, 57, vertical=True)
    # Layer order: worn enamel, exposed grey primer, then the stainless substrate.
    islands = cloud * 0.55 + crust * 0.63 + rain * 0.30 + fine * 0.035
    primer = clip((islands - 0.34) * 9) + scores * 0.57
    exposed = clip((islands - 0.43) * 11 + scores * 1.20)
    rust = clip((islands - 0.53) * 9) * (0.65 + 0.30 * crust)
    base = rgb((39, 56, 73), cloud * 14 + rain * 11 + fine * 1.7)
    base = mix(base, (105, 107, 101), primer)
    base = mix(base, (175, 177, 173), exposed)
    base = mix(base, (105, 68, 45), rust)
    rough = 0.47 + 0.13 * cloud + 0.12 * rain + 0.13 * primer - 0.28 * exposed + 0.45 * rust
    metal = 0.025 + 0.91 * exposed * (1 - rust)
    height = 0.12 * crust + 0.035 * fine - 0.52 * primer - 0.28 * exposed + 0.18 * rust
    save_pbr("stripe", base, rough, metal, height)


def bake_roof():
    rng = np.random.default_rng(60603)
    cloud, _, crust, brush, fine = patina(rng)
    scores = scratch_mask(rng, 170)
    joint, lip, heads, rings, halos, _ = riveted_lap(rng, 86, 138, 3.2)
    pitch = SIZE / 8  # Eight subtle roll-formed channel valleys, parallel to U.
    dist = (Y + pitch / 2) % pitch - pitch / 2
    valley = np.exp(-(dist / 6.5) ** 2)
    shoulder = np.exp(-((np.abs(dist) - 8) / 2.7) ** 2)
    soot = clip(0.21 + 0.42 * cloud + 0.24 * valley + 0.20 * crust)
    oxide = clip((valley * 0.39 + halos * 0.55 + crust * 0.58 + cloud * 0.32 - 0.42) * 2.6)
    base = rgb((182, 185, 185), 11 * cloud + 8 * brush + 2.3 * fine - 13 * joint + 7 * lip - 12 * valley)
    base = mix(base, (79, 78, 72), soot)
    base = mix(base, (98, 70, 52), oxide)
    rough = 0.37 + 0.46 * soot + 0.34 * oxide + 0.06 * brush - 0.16 * scores
    metal = 0.96 - 0.68 * soot - 0.80 * oxide
    height = -2.7 * valley + 0.90 * shoulder - 1.7 * joint + lip + 1.3 * heads - 0.65 * rings + 0.12 * brush + 0.04 * fine - 0.35 * scores
    save_pbr("roof", base, rough, metal, height)


def bake_gear():
    rng = np.random.default_rng(60604)
    cloud, rain, crust, _, fine = patina(rng)
    oil = clip(0.24 + 0.56 * cloud + 0.70 * noise(rng, 17, 6) - 0.19 * crust)
    oxide = clip((0.63 * crust + 0.61 * cloud + 0.20 * rain + fine * 0.034 - 0.15) * 2.9) * (1 - 0.64 * oil)
    scores = scratch_mask(rng, 410)
    machining = noise(rng, 11, 540)
    bearing_bands = np.exp(-(delta(Y, 165) / 28) ** 2) + 0.62 * np.exp(-(delta(Y, 698) / 19) ** 2)
    rubbed = clip(bearing_bands * (0.52 + 0.65 * noise(rng, 11, 4) + 0.24 * machining)
                  + 0.68 * scores + 0.14 * clip(cloud + crust)) * (1 - oxide)
    base = rgb((84, 85, 80), 15 * cloud + 9 * crust + 2.6 * fine)
    base = mix(base, (42, 42, 39), oil)
    base = mix(base, (107, 68, 45), oxide)
    base = mix(base, (166, 168, 163), rubbed)
    rough = 0.59 + 0.18 * crust - 0.46 * oil + 0.35 * oxide - 0.24 * rubbed
    metal = 0.72 + 0.23 * rubbed - 0.66 * oxide - 0.46 * oil
    height = 0.6 * crust + 0.10 * fine + oxide * (0.8 + 0.5 * crust) + 0.18 * machining * rubbed - 0.48 * scores
    save_pbr("gear", base, rough, metal, height)


def fracture_mask(rng):
    """Broken laminated pane: rays fork and connect along partial concentric arcs."""
    ss = 3
    layer = Image.new("L", (SIZE * ss, SIZE * ss))
    draw = ImageDraw.Draw(layer)
    origin = np.array([113.0, 111.0])
    directions = np.linspace(0, 2 * np.pi, 12, endpoint=False) + rng.normal(0, 0.13, 12)
    paths = []

    def line(points, luminance, thickness):
        draw.line([tuple(np.rint(p * ss).astype(int)) for p in points],
                  fill=int(luminance), width=max(1, round(thickness * ss)))

    for angle in directions:
        extent = rng.uniform(47, 175)
        radii = np.linspace(0, extent, int(extent / 5) + 1)
        walk = angle + np.cumsum(rng.normal(0, 0.058, len(radii)))
        offsets = np.stack((np.cos(walk), np.sin(walk)), axis=1)
        points = origin + np.cumsum(offsets * np.diff(radii, prepend=0)[:, None], axis=0)
        paths.append((radii, points))
        split = int(len(points) * 0.48)
        line(points[:split + 1], rng.integers(145, 210), 1.15)
        line(points[split:], rng.integers(120, 180), 0.70)
        for i in (split, int(len(points) * 0.74)):
            side = rng.choice((-1, 1))
            yaw = walk[i] + side * rng.uniform(0.35, 0.75)
            branch = [points[i]]
            for _ in range(rng.integers(3, 9)):
                yaw += rng.normal(0, 0.12)
                branch.append(branch[-1] + np.array([np.cos(yaw), np.sin(yaw)]) * rng.uniform(3, 6))
            line(branch, rng.integers(100, 160), 0.58)
    for cluster_radius in (7, 17, 30, 52):
        for i, (radii, points) in enumerate(paths):
            if rng.random() < 0.30 + cluster_radius / 200:
                continue
            nr, nxt = paths[(i + 1) % len(paths)]
            a = points[np.argmin(abs(radii - cluster_radius))]
            b = nxt[np.argmin(abs(nr - cluster_radius * rng.uniform(0.82, 1.07)))]
            middle = origin + ((a + b) / 2 - origin) * rng.uniform(0.84, 0.96)
            line((a, middle, b), rng.integers(92, 164), 0.70)
    return np.asarray(layer.resize((SIZE, SIZE), Image.Resampling.LANCZOS), dtype=np.float32) / 255


def bake_glass():
    rng = np.random.default_rng(60605)
    cloud, rain, crust, _, fine = patina(rng)
    edge_dist = np.minimum.reduce((U, 1 - U, V_DOWN, 1 - V_DOWN))
    rim = np.exp(-edge_dist / 0.048)
    salt = clip((rim * 0.34 + crust * 0.32 + rain * 0.23 + cloud * 0.28 - 0.30) * 2.0)
    fractures = fracture_mask(rng)
    # A faint gathered dust line on the outer edge of an old wiper arc.
    arc = np.hypot((U - 0.62) * 0.90, V_DOWN + 0.09)
    sweep = np.exp(-((arc - 0.91) / 0.006) ** 2) * clip((0.45 + crust) * 1.7) * clip((0.90 - U) * 5)
    base = rgb((45, 55, 57), cloud * 4 + rain * 2.7 + fine * 0.55)
    base = mix(base, (116, 112, 97), salt * 0.75 + 0.11 * rim)
    base = mix(base, (175, 185, 181), fractures)
    base = mix(base, (111, 111, 98), sweep * 0.16)
    rough = 0.09 + 0.006 * rain + 0.15 * rim ** 2 + 0.29 * salt + 0.48 * fractures + 0.065 * sweep
    metal = np.zeros_like(rough)
    height = -1.15 * fractures + 0.15 * salt + 0.075 * sweep + 0.004 * fine
    alpha = 0.50 + 0.024 * cloud + 0.011 * rain + 0.18 * rim + 0.15 * salt + 0.44 * fractures
    save_pbr("glass", base, rough, metal, height, alpha=alpha)


def bake_optic():
    """Sealed-beam lens. One UV disc covers the glass and its silvered returns."""
    rng = np.random.default_rng(60608)
    x, y = (U - 0.5) * 2, (V_DOWN - 0.5) * 2
    r = np.hypot(x, y)
    cloud = noise(rng, 7, 8)
    grit = noise(rng, 190, 170)
    fine = grain(rng)

    # Three transverse zones in the mould split the vertical flutes. Alternating
    # pitch and offset give each group its own normal in moving station light.
    splits = 0.27 + 0.055 * x * x
    upper = clip((y - splits) * 160 + 0.5)
    lower = clip((-y - splits) * 160 + 0.5)
    outer_zones = upper + lower
    bend = x * y * y * 0.20
    phase = (x + bend + upper * 0.065 - lower * 0.047) / (0.205 + 0.040 * outer_zones)
    roll = 0.5 - 0.5 * np.cos(phase * 2 * np.pi)
    flute_height = (16 + outer_zones * 4) * roll ** 0.84
    zone_seam = np.exp(-((np.abs(y) - splits) / 0.008) ** 2)
    ribs = clip((0.80 - r) * 48)
    flute_grooves = np.exp(-(roll / 0.052) ** 2) * ribs
    flute_height = (flute_height - 2.4 * zone_seam) * ribs

    # Stepped annular refractors around the outside of the lens; each ramp
    # rises gradually towards a short return face. No light is baked into them.
    annulus = clip((r - 0.72) * 30) * clip((0.967 - r) * 45)
    fresnel_phase = ((r - 0.725) / 0.060) % 1
    fresnel = np.minimum(fresnel_phase / 0.74, (1 - fresnel_phase) / 0.26)
    ring_joins = np.exp(-((np.minimum(fresnel_phase, 1 - fresnel_phase)) / 0.070) ** 2) * annulus
    annular_height = 7.8 * fresnel * annulus
    crimp = np.exp(-((r - 0.964) / 0.008) ** 2)

    # Shallow diamond reflector facets surround the central filament shield.
    # Thin opposing support tangs terminate behind the prism bands.
    diamond = np.abs(x) * 1.0 + np.abs(y) * 1.36
    facet_area = clip((0.39 - diamond) * 55)
    facet_height = np.maximum(0.39 - diamond, 0) * 86
    tang = clip((0.52 - np.abs(x)) * 90) * clip((0.015 - np.abs(y - x * .12)) * 180)
    shield_shape = (x / 0.122) ** 2 + (y / 0.092) ** 2
    shield = clip((1 - shield_shape) * 6)
    edge = np.exp(-((np.sqrt(shield_shape) - 1.0) / 0.12) ** 2)

    margin = clip((r - 0.85) * 5) * clip(0.30 + 0.30 * cloud + 0.31 * grit + fine * 0.048)
    base = rgb((84, 98, 103), cloud * 4 + fine * 0.68)
    base = mix(base, (43, 52, 55), flute_grooves * 0.73 + zone_seam * ribs * 0.46 + ring_joins * 0.64)
    base = mix(base, (123, 135, 139), (0.18 + 0.56 * annulus) * (1 - ring_joins))
    base = mix(base, (123, 135, 137), facet_area * 0.78)
    base = mix(base, (62, 66, 62), tang * 0.82 + shield * 0.96)
    base = mix(base, (150, 153, 144), edge * 0.61)
    base = mix(base, (88, 82, 69), margin)
    rough = 0.125 + 0.026 * cloud + 0.018 * grit + 0.31 * margin + 0.14 * shield + 0.065 * flute_grooves
    metal = 0.37 + 0.16 * annulus + 0.19 * facet_area + 0.20 * shield + 0.06 * tang - 0.39 * margin
    height = (flute_height * (1 - facet_area) + facet_height + annular_height + 3.5 * crimp
              + 1.2 * tang + 2.1 * edge + 1.5 * shield + 0.50 * margin + 0.014 * fine)
    save_pbr("optic", base, rough, metal, height)


def bake_runoff():
    rng = np.random.default_rng(60606)
    cloud, rain, crust, _, fine = patina(rng)
    wash, sediment = np.zeros_like(U), np.zeros_like(U)
    warp = 0.009 * noise(rng, 4, 11) + 0.003 * noise(rng, 10, 38)
    # Small oxide and dirty-water tributaries spreading from one weeping sill corner.
    starts = [0.18, 0.24, 0.32, 0.37, 0.40, 0.53, 0.56, 0.73, 0.80]
    for origin in starts:
        length = rng.uniform(0.23, 0.86)
        width = rng.uniform(0.005, 0.021)
        drift = rng.uniform(-0.065, 0.065)
        tip = V_DOWN / length
        path = origin + drift * V_DOWN + warp * (0.5 + V_DOWN)
        span = width * (1.38 - 0.64 * np.minimum(tip, 1)) + 0.003 * np.exp(-((tip - 0.93) / 0.06) ** 2)
        d = (U - path) / span
        moisture = clip((1.0 - tip) * 3.5) * (0.91 - 0.53 * np.minimum(tip, 1))
        wash += np.exp(-0.5 * d * d) * moisture * rng.uniform(0.40, 0.72)
        sediment += np.exp(-((np.abs(d) - 0.83) / 0.28) ** 2) * moisture * rng.uniform(0.28, 0.51)
    edge = clip(np.minimum(U, 1 - U) * 24) * clip((1 - V_DOWN) * 13)
    seeping = np.exp(-((U - 0.39 - 0.12 * V_DOWN) / (0.27 + 0.15 * V_DOWN)) ** 2) * np.exp(-V_DOWN * 5)
    deposits = clip(0.57 + 0.34 * cloud + 0.48 * crust + 0.33 * rain + fine * 0.052)
    alpha = clip(((wash + sediment * 0.45 + seeping * 0.56) * deposits) * edge) * 0.85
    base = rgb((97, 73, 51), 13 * crust + 10 * rain + fine * 2.7)
    base = mix(base, (83, 67, 53), sediment * 0.73)
    base = mix(base, (125, 82, 51), clip(wash + 0.24 * cloud - 0.54))
    rough = 0.63 + 0.12 * crust + 0.14 * sediment + 0.025 * fine
    metal = np.zeros_like(alpha)
    height = (0.18 * sediment + 0.17 * crust + 0.035 * fine) * alpha
    save_pbr("runoff", base, rough, metal, height, alpha=alpha)


def route_legend(width):
    # Draw at the physical glass aspect (0.76 by 0.25m), then store a 2:1 map.
    canvas_width = round(SIZE * 0.76 / 0.25)
    canvas = Image.new("L", (canvas_width, SIZE))
    draw = ImageDraw.Draw(canvas)
    fontdir = Path("/System/Library/Fonts")
    numeral = ImageFont.truetype(str(fontdir / "Supplemental" / "DIN Alternate Bold.ttf"), 850)
    han = ImageFont.truetype(str(fontdir / "STHeiti Medium.ttc"), 121)
    def centered(text, top, font, intensity, tracking):
        boxes = [draw.textbbox((0, 0), char, font=font) for char in text]
        widths = [box[2] - box[0] for box in boxes]
        x = (canvas_width - sum(widths) - (len(text) - 1) * tracking) / 2
        for char, box, advance in zip(text, boxes, widths):
            draw.text((x - box[0], top - box[1]), char, font=font, fill=intensity)
            x += advance + tracking
    centered("0", 104, numeral, 255, 0)
    centered("零号专线", 778, han, 176, 35)
    return np.asarray(canvas.resize((width, SIZE), Image.Resampling.LANCZOS), dtype=np.float32) / 255


def bake_sign():
    rng = np.random.default_rng(60607)
    width = SIZE * 2
    x, y = np.meshgrid(np.arange(width, dtype=np.float32), np.arange(SIZE, dtype=np.float32))
    u, v = x / width, y / SIZE
    broad = noise(rng, 17, 9, width=width)
    dust = noise(rng, 79, 52, width=width)
    fibers = noise(rng, 650, 150, width=width)
    fine = rng.normal(0, 1, x.shape).astype(np.float32)
    # Woven roller blind stock; two darker selvedges disappear into the bezel.
    warp = np.sin(x * 2 * np.pi / 4) * np.sin(y * 2 * np.pi / 3)
    edges = np.minimum.reduce((u * 3.04, (1 - u) * 3.04, v, 1 - v))
    lip = np.exp(-edges / 0.034)
    fade = clip(0.07 + 0.12 * broad + 0.15 * dust + 0.10 * fibers)
    legend = route_legend(width)
    ink = legend * (1 - fade * 0.54)
    base = rgb((40, 43, 39), broad * 6 + dust * 3.7 + fibers * 3.4 + fine * 0.95 + warp * 2.3 - lip * 11)
    base = mix(base, (196, 183, 149), ink)
    warm = clip(0.81 - 0.20 * (v - 0.38) ** 2 + 0.045 * broad) * (1 - 0.73 * lip)
    emission = rgb((9, 10, 7), broad * 1.5) + np.array((158, 134, 92), dtype=np.float32) * (ink * warm)[..., None]
    rough = 0.58 + 0.12 * dust + 0.10 * fibers - ink * 0.13
    metal = np.zeros_like(rough)
    height = 0.085 * fibers + 0.085 * warp + 0.09 * ink + 0.016 * fine
    save_pbr("sign", base, rough, metal, height, emission=emission)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for bake in (bake_steel, bake_stripe, bake_roof, bake_gear, bake_glass, bake_runoff, bake_sign, bake_optic):
        bake()


if __name__ == "__main__":
    main()
