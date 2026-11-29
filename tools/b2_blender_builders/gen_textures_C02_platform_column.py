"""Generate C02's six deterministic, matched PBR sets with system Python, Pillow and NumPy."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


OUT = Path(__file__).resolve().parent / "textures" / "C02_platform_column"
SQUARE = (1024, 1024)
SIGN = (2048, 1024)
FONT_DIR = Path("/System/Library/Fonts")
CHANNELS = ("albedo", "roughness", "metallic", "normal")


def bounded(value):
    return np.clip(value, 0, 1)


def transition(value, low, high):
    t = bounded((value - low) / (high - low))
    return t * t * (3 - 2 * t)


def mix(base, accent, mask):
    return base + (np.asarray(accent, dtype=np.float32) - base) * mask[..., None]


def tinted(color, variation):
    return np.asarray(color, dtype=np.float32) + variation[..., None]


class Surface:
    """All maps share an offset-free height field and the same wear masks."""

    def __init__(self, width, height, seed):
        self.w, self.h = width, height
        self.rng = np.random.default_rng(seed)
        self.x, self.y = np.meshgrid(np.arange(width, dtype=np.float32) + 0.5,
                                     np.arange(height, dtype=np.float32) + 0.5)
        self.grain = self.rng.standard_normal((height, width), dtype=np.float32)

    def cloud(self, across, down=None):
        """Bicubic periodic value noise; pad the lattice before resampling."""
        down = down or across
        grid = self.rng.standard_normal((down, across), dtype=np.float32)
        periodic = Image.fromarray(np.pad(grid, 2, mode="wrap"))
        field = np.asarray(periodic.resize(
            (self.w, self.h), Image.Resampling.BICUBIC, box=(2, 2, 2 + across, 2 + down)
        ))
        return (field - field.mean()) / max(field.std(), 0.001)

    def scarring(self, count, length, branches=False):
        """Sparse bent scratches or branching cracks, rasterized across repeat borders."""
        im = Image.new("L", (self.w, self.h))
        pen = ImageDraw.Draw(im)
        rng = self.rng

        def stroke(points, value, width):
            xs, ys = zip(*points)
            x_offsets = [0] + ([self.w] if min(xs) <= 1 else []) + ([-self.w] if max(xs) >= self.w - 1 else [])
            y_offsets = [0] + ([self.h] if min(ys) <= 1 else []) + ([-self.h] if max(ys) >= self.h - 1 else [])
            for dx in x_offsets:
                for dy in y_offsets:
                    pen.line([(x + dx, y + dy) for x, y in points], fill=value, width=width)

        for _ in range(count):
            start = rng.uniform([0, 0], [self.w, self.h])
            angle = rng.uniform(0, 2 * np.pi)
            n = int(rng.integers(4, 11))
            step = length * rng.uniform(.2, 1) / n
            points = [tuple(start)]
            for _ in range(n):
                angle += rng.normal(0, .36 if branches else .075)
                start = start + np.asarray([np.cos(angle), np.sin(angle)]) * step
                points.append(tuple(start))
            opacity = int(rng.integers(40, 170))
            stroke(points, opacity, 1)
            if branches:
                branch = np.asarray(points[n // 2])
                offset = angle + rng.choice([-1, 1]) * rng.uniform(.6, 1.2)
                points = [tuple(branch)]
                for _ in range(max(2, n // 2)):
                    offset += rng.normal(0, .35)
                    branch = branch + np.asarray([np.cos(offset), np.sin(offset)]) * step * .7
                    points.append(tuple(branch))
                stroke(points, opacity // 2, 1)
        return np.asarray(im, dtype=np.float32) / 255

    def write(self, key, color, rough, metal, height, aspect=1):
        # PNG scanlines point down, Blender UV +V points up. The finite differences
        # are expressed in units of horizontal texel pitch, including the chart aspect.
        left = np.roll(height, 1, axis=1)
        right = np.roll(height, -1, axis=1)
        up = np.roll(height, 1, axis=0)
        down = np.roll(height, -1, axis=0)
        gx = (np.roll(right - left, 1, axis=0) + 2 * (right - left) + np.roll(right - left, -1, axis=0)) / 8
        gy = (np.roll(down - up, 1, axis=1) + 2 * (down - up) + np.roll(down - up, -1, axis=1)) / 8
        gy *= aspect * self.h / self.w
        normal = np.stack((-gx, gy, np.ones_like(gx)), axis=-1)
        normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
        layers = (color, bounded(rough) * 255, bounded(metal) * 255, (normal + 1) * 127.5)
        for channel, layer in zip(CHANNELS, layers):
            path = OUT / f"{key}_{channel}.png"
            pixels = np.round(np.clip(layer, 0, 255)).astype(np.uint8)
            Image.fromarray(pixels).save(path, compress_level=6)
            with Image.open(path) as saved:
                assert saved.size == (self.w, self.h)
                assert saved.mode == ("RGB" if channel in ("albedo", "normal") else "L")
                saved.verify()
        print(f"{key}: {(self.w, self.h)}, 4 verified PNGs", flush=True)


def cast_iron():
    s = Surface(*SQUARE, 2302)
    scale, oxidation, pock = s.cloud(5), s.cloud(39), s.cloud(141)
    fine, streak, scratch = s.grain, s.cloud(74, 5), s.scarring(150, 90)
    rust = transition(.65 * scale + .45 * s.cloud(15) + .27 * oxidation + .14 * pock + .08 * fine, .48, 1.32) * 0.55
    # Abraded iron beneath old mill scale is smoother than oxidized cavities.
    burnish = transition(-.7 * scale + .5 * s.cloud(27, 9) + .15 * pock, .4, 1.5) * (1 - rust)
    oil = transition(s.cloud(9, 4) * .55 + streak * .22, .28, 1.15) * (1 - .8 * rust)
    pits = transition(pock + .45 * s.cloud(256) + rust * .45, 1.55, 2.4)
    color = tinted((50, 52, 52), 3.8 * scale + 3 * oxidation + 2.3 * fine)
    color = mix(color, tinted((62, 50, 42), 5 * pock + 3 * fine + 4 * oxidation), rust)
    color = mix(color, tinted((90, 90, 82), 2.7 * fine + 4 * streak), .62 * burnish)
    color *= (1 - .22 * oil - .2 * pits)[..., None]
    color += (scratch * (17 - 29 * rust))[..., None]
    rough = .56 + .28 * rust - .24 * burnish - .17 * oil + .04 * pock + .05 * pits - .14 * scratch
    metal = .70 - .67 * rust + .23 * burnish - .24 * oil + .10 * scratch
    height = .62 * oxidation + .29 * pock + .14 * fine + 1.6 * rust - 1.7 * pits - 1.8 * scratch
    s.write("steel", color, rough, metal, height)


def glazed_tiles():
    s = Surface(*SQUARE, 2303)
    size = s.w // 4
    u, v = np.mod(s.x, size), np.mod(s.y, size)
    row, col = (s.y // size).astype(int), (s.x // size).astype(int)
    edge = np.minimum(np.minimum(u, size - u), np.minimum(v, size - v) * 2)
    mottling, glaze, patina = s.cloud(21, 28), s.cloud(75, 91), s.cloud(65, 14)
    grit, fine = s.cloud(249, 310), s.grain
    # The bottom atlas row (low texture V) is reserved for the courses next to the collar.
    dampness = np.array((.05, .12, .26, .72), dtype=np.float32)[row]
    wet = dampness * (.52 + .48 * transition(patina + .33 * mottling, -.75, 1.25))
    chips = (1 - transition(edge + 1.1 * grit + 1.7 * glaze + 2.1 * mottling, 1, 6))
    chips *= transition(.7 * glaze + .55 * mottling + .24 * fine, -.1, 1.4)
    lime = transition(.7 * patina + .44 * glaze + .25 * grit, 1.12, 2.02) * (.24 + .76 * wet)
    hairlines = s.scarring(17, 217, branches=True)
    shade = s.rng.normal(0, 4.8, (4, 4))[row, col]
    color = tinted((47, 69, 69), shade + 2.2 * mottling + 1.3 * glaze + .9 * fine)
    color *= (1 - .29 * wet)[..., None]
    color = mix(color, tinted((118, 115, 99), 6 * grit), lime * .52)
    color = mix(color, tinted((118, 98, 76), 8 * glaze + 5 * fine), chips)
    color *= (1 - .38 * hairlines)[..., None]
    edge_roll = transition(edge, 0, 8)
    rough = .26 + .045 * mottling + .023 * grit + .46 * chips + .23 * lime - .09 * wet + .17 * hairlines
    height = 3.4 * edge_roll + .33 * glaze + .085 * fine - 2.4 * chips - 1.4 * hairlines + .5 * lime
    s.write("tile", color, rough, np.zeros_like(rough), height, aspect=.5)


def board_concrete():
    s = Surface(*SQUARE, 2304)
    macro, medium, grain, sand = s.cloud(7), s.cloud(31), s.cloud(170), s.grain
    wood = .60 * s.cloud(115, 6) + .34 * s.cloud(272, 12) + .20 * s.cloud(431, 17)
    joint_distance = np.full_like(s.x, 1024)
    warp = .8 * s.cloud(3, 12) + .21 * grain
    for pos in (69, 295, 511, 794):
        distance = np.abs((s.x - pos + warp + 512) % 1024 - 512)
        joint_distance = np.minimum(joint_distance, distance)
    seam = 1 - transition(joint_distance, .65, 2.4)
    chipped_seam = (1 - transition(joint_distance + .8 * grain, 1.8, 5.5)) * transition(grain + .55 * medium, .25, 1.7)
    pours = .50 * s.cloud(83) + .38 * grain + .20 * s.cloud(300) + .12 * sand
    holes = transition(pours + .12 * macro, 1.08, 1.64)
    pinholes = transition(s.cloud(287) + .31 * sand, 1.75, 2.4)
    hairlines = s.scarring(13, 203, branches=True)
    water = transition(.52 * s.cloud(31, 4) + .36 * s.cloud(71, 8) + .20 * macro, .10, 1.55)
    calcium = transition(.47 * medium + .36 * grain - .45 * macro, .40, 1.50)
    color = tinted((141, 138, 128), 4.7 * macro + 3.6 * medium + 3.8 * grain + 2.8 * sand + 2.4 * wood)
    color = mix(color, tinted((89, 87, 76), 3 * wood + 3.2 * grain), .56 * water)
    color += (8 * calcium - 22 * holes - 18 * pinholes - 20 * seam - 13 * chipped_seam - 22 * hairlines)[..., None]
    rough = .82 + .04 * medium + .03 * grain - .18 * water + .08 * holes + .05 * chipped_seam
    height = (.67 * wood + .31 * medium + .37 * grain + .22 * sand - 4.7 * holes - 1.9 * pinholes
              - 2.9 * seam - 2.4 * chipped_seam - 1.8 * hairlines)
    s.write("concrete", color, rough, np.zeros_like(rough), height)


def zinc_spangles(s, sites=113):
    # Jittered nearest crystal nuclei produce irregular facets. The fan on each facet
    # grows in that crystal's own direction and gently modulates the zinc finish.
    jx, jy, tone, direction = s.rng.random((4, sites, sites), dtype=np.float32)
    x = s.x * sites / s.w
    y = s.y * sites / s.h
    ix, iy = x.astype(int), y.astype(int)
    nearest = np.full_like(x, 9)
    facets = np.zeros_like(x)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            sx, sy = (ix + dx) % sites, (iy + dy) % sites
            off_x, off_y = ix + dx + jx[sy, sx] - x, iy + dy + jy[sy, sx] - y
            dist = off_x * off_x + off_y * off_y
            angle = direction[sy, sx] * np.pi * 2
            fan = np.sin((np.cos(angle) * off_x + np.sin(angle) * off_y) * 24)
            facets = np.where(dist < nearest, tone[sy, sx] - .5 + .10 * fan, facets)
            nearest = np.minimum(nearest, dist)
    return facets.astype(np.float32)


def galvanized_pipe():
    s = Surface(*SQUARE, 2305)
    facets, haze, crystal = zinc_spangles(s), s.cloud(15), s.cloud(105)
    scratch = s.scarring(92, 115)
    stain = transition(.75 * s.cloud(13, 5) + .25 * s.cloud(65, 13), .30, 1.8)
    oxide = transition(.53 * haze + .41 * crystal + .21 * s.grain, .80, 1.6)
    color = tinted((128, 131, 126), 20 * facets + 3 * haze + 1.6 * s.grain + 2.2 * crystal)
    color = mix(color, tinted((115, 110, 91), 3 * crystal), .62 * stain)
    color = mix(color, tinted((157, 157, 146), 10 * facets), .6 * oxide)
    color += (scratch * 16)[..., None]
    rough = .38 + .13 * facets + .17 * stain + .25 * oxide + .022 * crystal - .18 * scratch
    metal = .87 - .29 * stain - .57 * oxide + .12 * scratch
    height = .29 * facets + .16 * crystal + .08 * s.grain + .59 * oxide - 1.38 * scratch
    s.write("galvanized", color, rough, metal, height)


def font(name, size, face=0):
    return ImageFont.truetype(str(FONT_DIR / name), size, index=face)


def tracked_text(canvas, words, face, center, spacing):
    """Optically center the actual ink, then distribute the tracked characters."""
    advances = [face.getlength(c) + spacing for c in words]
    left_edges = np.concatenate(([0], np.cumsum(advances[:-1])))
    extents = [face.getbbox(c, anchor="ls") for c in words]
    left = min(pos + b[0] for pos, b in zip(left_edges, extents))
    right = max(pos + b[2] for pos, b in zip(left_edges, extents))
    top, bottom = min(b[1] for b in extents), max(b[3] for b in extents)
    origin = center[0] - (left + right) / 2
    baseline = center[1] - (top + bottom) / 2
    draw = ImageDraw.Draw(canvas)
    for pos, c in zip(left_edges, words):
        draw.text((origin + pos, baseline), c, fill=255, font=face, anchor="ls")


def as_field(im, size):
    return np.asarray(im.resize(size, Image.Resampling.LANCZOS), dtype=np.float32) / 255


def perimeter(s, radius, aspect):
    # Rounded perimeter signed distance, in horizontal texels, corrected for physical aspect.
    h = s.w / aspect
    x = np.abs(s.x - s.w / 2) - (s.w / 2 - radius)
    y = np.abs((s.y / s.h - .5) * h) - (h / 2 - radius)
    return radius - np.hypot(np.maximum(x, 0), np.maximum(y, 0)) - np.minimum(np.maximum(x, y), 0)


def fastener_stains(s, us, vs, aspect, radius):
    shadow = np.zeros_like(s.x)
    wick = np.zeros_like(s.x)
    for u in us:
        for v in vs:
            dx = s.x - u * s.w
            # v is bottom-up, PNG y is top-down.
            dy = (s.y - (1 - v) * s.h) * s.w / (aspect * s.h)
            dist = np.hypot(dx, dy)
            shadow += np.exp(-.5 * (dist / radius) ** 2)
            run = np.exp(-np.maximum(dy, 0) / (3.5 * radius))
            drift = dx - .13 * np.sin(dy / radius) * radius
            wick += np.exp(-.5 * (drift / (.32 * radius)) ** 2) * run * transition(dy, 0, radius)
    return bounded(shadow), bounded(wick)


def enamel_sign():
    s = Surface(*SIGN, 2306)
    aspect = 2.4
    design_size = (s.w, round(s.w / aspect))
    art = Image.new("L", design_size)
    subtitle = Image.new("L", design_size)
    try:
        chinese = font("Supplemental/Songti.ttc", 383, 1)
    except OSError:
        chinese = font("STHeiti Medium.ttc", 367, 1)
    tracked_text(art, "零号站", chinese, (s.w * .5, art.height * .402), 80)
    tracked_text(subtitle, "STATION ZERO · B2", font("Supplemental/Times New Roman.ttf", 94),
                 (s.w * .5, art.height * .767), 13)
    ink = np.maximum(as_field(art, SIGN), as_field(subtitle, SIGN))
    edge = perimeter(s, radius=56, aspect=aspect)
    # Twin kiln-fired rules echo the rounded pressed-steel surround on the model.
    rules = np.maximum(1 - transition(np.abs(edge - 23), 2.2, 3.3),
                       1 - transition(np.abs(edge - 38), .85, 1.8)) * .86
    graphic = np.maximum(ink, rules)
    broad, patina, speckle = s.cloud(10, 6), s.cloud(39, 25), s.cloud(184, 109)
    oxide = 2.9 * patina + 2.1 * speckle + s.grain
    flakes = (1 - transition(edge - 2.2 * oxide, 2, 16)) * transition(oxide + 1.1 * broad, -1.5, 4)
    rim_scuff = (1 - transition(edge - oxide, .7, 4)) * (1 - .78 * flakes)
    halo, wick = fastener_stains(s, (.045, .955), (.105, .895), aspect, 23)
    rust_bleed = bounded(.60 * halo + .58 * wick) * bounded(.72 + .13 * patina + .12 * speckle)
    pinholes = transition(.48 * speckle + .31 * s.grain + .28 * patina, 1.5, 2.2)
    dry_scratches = s.scarring(65, 98)
    scuff = bounded(.87 * pinholes + .64 * dry_scratches)
    print_bleach = bounded(1 - .45 * scuff - .14 * transition(speckle + patina, .65, 2.5))
    color = tinted((26, 43, 58), 2.7 * broad + 1.9 * patina + 1.8 * speckle + 1.05 * s.grain)
    color = mix(color, tinted((212, 193, 148), 3.7 * broad + 4.6 * speckle), graphic * print_bleach)
    color = mix(color, tinted((117, 76, 46), 7 * speckle + 4 * s.grain), bounded(flakes + rust_bleed))
    color = mix(color, tinted((154, 142, 115), 3 * speckle), rim_scuff * .65)
    color += (dry_scratches * (19 - 30 * graphic))[..., None]
    rough = .27 + .03 * broad + .023 * speckle + .08 * graphic + .54 * flakes + .28 * rust_bleed + .21 * scuff
    metal = .53 * rim_scuff + .09 * flakes + .19 * pinholes
    height = (.42 * graphic + 2.2 * transition(edge, 0, 20) + .19 * patina + .09 * s.grain
              - 2.15 * flakes - 1.5 * scuff + .37 * rust_bleed)
    s.write("enamel", color, rough, metal, height, aspect)


def intercom_panel():
    s = Surface(*SQUARE, 2307)
    aspect = .258 / .4
    width, height = s.w, round(s.w / aspect)
    art = Image.new("L", (width, height))
    tracked_text(art, "紧急报警", font("STHeiti Medium.ttc", 116, 1),
                 (width * .5, height * .797), 12)
    tracked_text(art, "EMERGENCY", font("Supplemental/Arial Narrow Bold.ttf", 66),
                 (width * .5, height * .858), 8)
    ink = as_field(art, SQUARE)
    broad, cloudy, fine = s.cloud(8), s.cloud(45), s.grain
    brush = .55 * s.cloud(7, 256) + .45 * s.cloud(15, 511) + .19 * fine
    halo, wick = fastener_stains(s, (.07, .93), (.047, .953), aspect, 13)
    edge = perimeter(s, radius=33, aspect=aspect)
    grime = (1 - transition(edge + 2 * cloudy, 3, 24)) * bounded(.56 + .2 * broad + .16 * cloudy)
    stain = bounded(.58 * halo + .50 * wick + .7 * grime)
    # A rubbed crescent around the call control, outside its physical circular bezel.
    dx, dy = s.x - .50 * width, (s.y / s.h - .4) * height
    radius = np.hypot(dx, dy)
    polish = np.exp(-.5 * ((radius - .12 * width) / (.049 * width)) ** 2)
    polish *= bounded(.46 + .23 * dx / (.14 * width) + .07 * cloudy)
    scratch = s.scarring(79, 102)
    color = tinted((146, 146, 134), 3.5 * broad + 2.1 * cloudy + 4.6 * brush + 1.5 * fine)
    color = mix(color, tinted((93, 79, 62), 3 * cloudy + 4.1 * brush), stain)
    color += (7 * polish + 17 * scratch)[..., None]
    color = mix(color, tinted((35, 40, 37), 2.4 * cloudy + 1.6 * fine), ink * (1 - .42 * scratch))
    rough = .42 + .05 * brush + .035 * cloudy + .31 * stain - .22 * polish + .15 * ink - .19 * scratch
    metal = .86 - .5 * stain - .84 * ink + .08 * polish
    surface = .28 * brush + .11 * fine - 1.8 * scratch - .28 * ink + .34 * stain
    s.write("intercom", color, rough, metal, surface, aspect)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for generate in (cast_iron, glazed_tiles, board_concrete, galvanized_pipe, enamel_sign, intercom_panel):
        generate()
