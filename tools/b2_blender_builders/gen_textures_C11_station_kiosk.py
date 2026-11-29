"""Bake C11 station kiosk PBR maps with system Python, NumPy and Pillow."""
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


OUT = Path(__file__).resolve().parent / 'textures' / 'C11_station_kiosk'
TILE = (1024, 1024)  # (width, height), also used for a complete glass pane
PLAQUE = (1536, 384)
DIAL = (512, 512)
FONTS = Path('/System/Library/Fonts')


def value_noise(rng, size, nx, ny):
    """Periodic interpolated noise, with frequencies measured over the whole tile."""
    width, height = size
    grid = rng.uniform(-1, 1, (ny, nx)).astype('f4')
    x = np.arange(width, dtype='f4') * nx / width
    y = np.arange(height, dtype='f4') * ny / height
    ix, iy = x.astype('i4'), y.astype('i4')
    x -= ix
    y -= iy
    x = x * x * (3 - 2 * x)
    y = (y * y * (3 - 2 * y))[:, None]
    rows = (1 - x) * grid[:, ix] + x * grid[:, (ix + 1) % nx]
    return (1 - y) * rows[iy] + y * rows[(iy + 1) % ny]


def smooth(values, start, end):
    t = np.clip((values - start) / (end - start), 0, 1)
    return t * t * (3 - 2 * t)


def mottled_field(rng, size, cells):
    """Bend two octaves of noise so worn patches do not follow a square lattice."""
    w, h = size
    field = 0.7 * value_noise(rng, size, cells, cells) + 0.3 * value_noise(
        rng, size, 2 * cells + 1, 2 * cells + 1)
    y, x = np.mgrid[:h, :w].astype('f4')
    warp = max(4, cells // 3)
    x += 0.73 * w / cells * value_noise(rng, size, warp, warp)
    y += 0.73 * h / cells * value_noise(rng, size, warp, warp)
    i, j = np.floor(x).astype('i4'), np.floor(y).astype('i4')
    fx, fy = x - i, y - j
    top = field[j % h, i % w] * (1 - fx) + field[j % h, (i + 1) % w] * fx
    bottom = field[(j + 1) % h, i % w] * (1 - fx) + field[(j + 1) % h, (i + 1) % w] * fx
    return np.asarray(top * (1 - fy) + bottom * fy, dtype='f4')


def mix(first, second, mask):
    a, b = np.asarray(first, dtype='f4'), np.asarray(second, dtype='f4')
    return a + (b - a) * np.clip(mask, 0, 1)[..., None]


def noise_pixels(rng, size):
    return rng.standard_normal(size=(size[1], size[0]), dtype='f4')


def normals(relief, periodic=True):
    """OpenGL tangent-space normals. Image rows point toward negative texture V."""
    mode = 'wrap' if periodic else 'edge'
    h = np.pad(relief, 1, mode=mode)
    dx = 0.5 * (h[1:-1, 2:] - h[1:-1, :-2])
    dy = 0.5 * (h[2:, 1:-1] - h[:-2, 1:-1])
    length = np.sqrt(dx * dx + dy * dy + 1)
    return (np.stack((-dx, dy, np.ones_like(dx)), axis=-1) / length[..., None] + 1) * 127.5


def save_maps(name, color, rough, metal, relief, alpha=None, periodic=True):
    maps = {'albedo': color, 'roughness': rough * 255, 'metallic': metal * 255,
            'normal': normals(relief, periodic)}
    if alpha is not None:
        maps['alpha'] = alpha * 255
    for channel, pixels in maps.items():
        if not np.isfinite(pixels).all():
            raise ValueError(f'{name}_{channel} contains invalid samples')
        pixels = np.uint8(np.rint(np.clip(pixels, 0, 255)))
        Image.fromarray(pixels).save(OUT / f'{name}_{channel}.png', compress_level=6)


def wrapped_marks(rng, size, count, aggregate=False):
    """Rasterize either clustered scratches or angular aggregate across tile seams."""
    w, h = size
    scale = 2
    mask = Image.new('L', (w * scale, h * scale))
    pen = ImageDraw.Draw(mask)
    for _ in range(count):
        x, y = rng.uniform([0, 0], [w, h])
        angle = rng.normal(-0.25, 0.68)
        if aggregate:
            angle = rng.uniform(0, 2 * pi)
            radius = min(rng.lognormal(0.47, 0.78), 10)
            points = [(x + cos(angle + i * 2 * pi / 5) * radius * rng.uniform(0.55, 1.15),
                       y + sin(angle + i * 2 * pi / 5) * radius * rng.uniform(0.48, 0.98))
                      for i in range(5)]
            trace_count = 1
        else:
            length = min(2 + rng.exponential(18), 107)
            dx, dy = cos(angle) * length, sin(angle) * length
            points = [(x, y), (x + dx * 0.57, y + dy * 0.57 + rng.normal(0, length * 0.035)),
                      (x + dx, y + dy)]
            trace_count = rng.choice([1, 1, 1, 2, 3])
        brightness = int(rng.integers(61, 231))
        stroke = int(rng.choice([1, 1, 2, 3]))
        for trace in range(trace_count):
            path = [(px + trace * 1.5, py + trace * 2.3) for px, py in points]
            xs, ys = zip(*path)
            x_offsets = [0] + ([w] if min(xs) < 2 else []) + ([-w] if max(xs) > w - 2 else [])
            y_offsets = [0] + ([h] if min(ys) < 2 else []) + ([-h] if max(ys) > h - 2 else [])
            for tx in x_offsets:
                for ty in y_offsets:
                    p = [(round((px + tx) * scale), round((py + ty) * scale)) for px, py in path]
                    if aggregate:
                        pen.polygon(p, fill=brightness)
                    else:
                        pen.line(p, width=stroke, fill=brightness)
    # Pad the high resolution mask before Lanczos resampling for a periodic kernel.
    enlarged = np.pad(np.asarray(mask), 8, mode='wrap')
    filtered = Image.fromarray(enlarged).resize((w + 8, h + 8), Image.Resampling.LANCZOS)
    return np.asarray(filtered.crop((4, 4, w + 4, h + 4)), dtype='f4') / 255


def metal_surfaces():
    for name, seed in [('paint', 11814), ('steel', 11815)]:
        rng = np.random.default_rng(seed)
        cloud = mottled_field(rng, TILE, 6) * 0.65 + mottled_field(rng, TILE, 17) * 0.35
        mottling = mottled_field(rng, TILE, 46)
        spot = value_noise(rng, TILE, 157, 162)
        dust = noise_pixels(rng, TILE)
        runoff = smooth(value_noise(rng, TILE, 65, 4) + cloud * 0.4, 0.21, 0.98)
        runoff *= smooth(value_noise(rng, TILE, 8, 13) + 0.25 * mottling, -0.47, 0.66)
        fine = value_noise(rng, TILE, 9, 550)
        scratches = wrapped_marks(rng, TILE, 310 if name == 'paint' else 595)
        scratches *= 0.69 + 0.31 * smooth(spot, -0.7, 0.5)
        pits = smooth(0.42 * cloud + 0.26 * mottling + 0.55 * spot + 0.08 * dust, 0.45, 0.87)
        # Oxide gathers in mottled patches; exposed rims are smoother and more metallic.
        damage = 0.68 * cloud + 0.24 * mottling + 0.23 * spot + 0.06 * dust
        rim = smooth(damage, 0.40, 0.49)
        rust = smooth(damage, 0.49, 0.64)
        rust_color = mix((70, 48, 38), (117, 77, 52), smooth(spot + dust * 0.10, -0.5, 0.7))
        if name == 'paint':
            coat = mix((47, 60, 65), (77, 89, 91), smooth(cloud + 0.28 * mottling, -0.7, 0.71))
            color = mix(coat, (48, 49, 44), runoff * 0.62)
            color = mix(color, (107, 113, 111), rim * 0.91)
            color = mix(color, rust_color, rust)
            color = mix(color, (151, 151, 138), scratches * 0.87)
            color += (dust * 1.9 + mottling * 4 + fine * 1.8 - pits * 10)[..., None]
            rough = 0.52 + 0.09 * cloud + 0.06 * mottling + 0.10 * runoff + 0.20 * rust - 0.28 * scratches
            metal = 0.05 + 0.85 * rim * (1 - rust) + 0.91 * scratches * (1 - rim)
            height = 0.19 * spot + 0.045 * dust + 0.34 * rust - 0.81 * rim - 0.46 * scratches - 0.72 * pits
        else:
            polished = smooth(0.74 * cloud + 0.37 * mottling + 0.07 * fine, -0.68, 0.72)
            color = mix((84, 87, 87), (129, 132, 129), polished)
            color = mix(color, (68, 65, 58), runoff * 0.51 + pits * 0.29)
            color = mix(color, rust_color, rust * 0.84)
            color = mix(color, (177, 175, 164), scratches)
            color += (fine * 3.5 + dust * 1.6 + spot * 2.4)[..., None]
            rough = 0.47 - 0.20 * polished + 0.065 * fine + 0.20 * runoff + 0.31 * rust - 0.17 * scratches
            metal = 0.93 - 0.24 * runoff - 0.87 * rust - 0.17 * pits + 0.07 * scratches
            height = 0.16 * fine + 0.05 * spot + 0.03 * dust - 0.5 * scratches - 0.85 * pits + 0.29 * rust
        save_maps(name, color, rough + 0.014 * dust, metal, height)


def concrete():
    rng = np.random.default_rng(11816)
    cloud = 0.59 * value_noise(rng, TILE, 7, 8) + 0.41 * value_noise(rng, TILE, 22, 26)
    sand = value_noise(rng, TILE, 239, 235)
    grain = noise_pixels(rng, TILE)
    # Cast mortar contains pale mineral chips, dark basalt grains and air-void pockets.
    chips = wrapped_marks(rng, TILE, 5700, aggregate=True)
    basalt = wrapped_marks(rng, TILE, 3900, aggregate=True)
    holes = smooth(value_noise(rng, TILE, 157, 171) + 0.27 * sand + 0.23 * cloud, 0.72, 0.97)
    stain = smooth(value_noise(rng, TILE, 10, 5) + 0.25 * cloud, 0.37, 0.89)
    color = mix((103, 100, 94), (153, 149, 136), smooth(cloud, -0.62, 0.72))
    color = mix(color, (83, 76, 65), stain * 0.54)
    color = mix(color, (188, 183, 164), chips)
    color = mix(color, (59, 62, 59), basalt)
    color += (grain * 5 + sand * 9 - 26 * holes)[..., None]
    rough = 0.86 + 0.06 * stain + 0.05 * sand + 0.028 * grain - 0.13 * (chips + basalt)
    height = 0.14 * grain + 0.38 * sand - 1.75 * holes + 1.22 * chips + 0.77 * basalt
    save_maps('concrete', color, rough, np.zeros_like(rough), height)


def corner_fracture(size):
    w, h = size
    scale = 3
    layer = Image.new('L', (w * scale, h * scale))
    pen = ImageDraw.Draw(layer)
    def trace(points, strength, width):
        xy = [(round(x * w * scale), round(y * h * scale)) for x, y in points]
        pen.line(xy, fill=strength, width=width)
    trace([(0, .076), (.018, .071), (.031, .056), (.043, .054), (.058, .041), (.071, .038),
           (.084, .018), (.102, .005)], 224, 4)
    trace([(.031, .056), (.036, .071), (.049, .076), (.056, .088), (.073, .095),
           (.078, .111), (.093, .124)], 176, 3)
    trace([(.056, .088), (.049, .097), (.053, .111)], 128, 2)
    trace([(.071, .038), (.067, .022), (.074, .009), (.072, 0)], 147, 2)
    trace([(.018, .071), (.014, .092), (0, .105)], 110, 2)
    return np.asarray(layer.resize(size, Image.Resampling.LANCZOS), dtype='f4') / 255


def glass():
    rng = np.random.default_rng(11817)
    w, h = TILE
    y, x = np.mgrid[0:h, 0:w].astype('f4') / w
    edge_dist = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    cloud = value_noise(rng, TILE, 12, 13)
    speck = value_noise(rng, TILE, 157, 165)
    grit = noise_pixels(rng, TILE)
    edge = np.exp(-edge_dist * 31) * (0.76 + 0.16 * cloud + 0.13 * speck)
    # Cleaning arcs change microscopic roughness, with occasional mineral drip lines.
    radius = np.hypot((x + 0.02) * 0.91, y - 1.12)
    sweep = (0.5 + 0.5 * np.cos(73 * radius + cloud)) ** 3
    sweep *= np.exp(-((radius - 0.79) / 0.20) ** 2) * (0.55 + 0.45 * cloud)
    rain = smooth(value_noise(rng, TILE, 169, 5) + 0.22 * cloud, 0.63, 0.99)
    rain *= np.exp(-y * 3.5) + np.exp(-(1 - y) * 7.5) * 0.35
    cracks = corner_fracture(TILE)
    grime = edge * 0.79 + rain * 0.22 + 0.17 * sweep
    color = mix((142, 170, 169), (162, 161, 145), grime)
    color = mix(color, (218, 221, 208), cracks * 0.95)
    color += (1.7 * cloud + grit * 0.55)[..., None]
    alpha = 0.068 + 0.013 * cloud + 0.245 * grime + 0.47 * cracks
    rough = 0.10 + 0.012 * speck + 0.17 * grime + 0.075 * sweep + 0.18 * cracks
    relief = 0.022 * speck + 0.064 * edge * grit - 0.86 * cracks
    save_maps('glass', color, rough, np.zeros_like(rough), relief, alpha, periodic=False)


def font(size, weight='Medium'):
    return ImageFont.truetype(str(FONTS / f'STHeiti {weight}.ttc'), size)


def ink_array(mask):
    return np.asarray(mask, dtype='f4') / 255


def sign():
    w, h = PLAQUE
    rng = np.random.default_rng(11818)
    paint_mask = Image.new('L', PLAQUE)
    draw = ImageDraw.Draw(paint_mask)
    draw.rounded_rectangle((21, 20, w - 22, h - 21), radius=20, outline=205, width=3)
    draw.rounded_rectangle((30, 29, w - 31, h - 30), radius=13, outline=175, width=1)
    draw.text((w / 2, 162), '站台值班室 · 紧急求助', anchor='mm', font=font(121), fill=255)
    draw.line((98, 245, w - 99, 245), fill=197, width=2)
    draw.text((99, 292), '站务   /   B2', anchor='lm', font=font(32), fill=220)
    draw.text((w - 97, 292), 'PLATFORM DUTY OFFICE   /   EMERGENCY ASSISTANCE',
              font=font(28, 'Light'), anchor='rm', fill=219)
    ink = ink_array(paint_mask)
    y, x = np.mgrid[:h, :w]
    edge = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    cloud = value_noise(rng, PLAQUE, 13, 5)
    fine = value_noise(rng, PLAQUE, 218, 51)
    grit = noise_pixels(rng, PLAQUE)
    scratches = wrapped_marks(rng, PLAQUE, 130)
    damage = 0.4 * cloud + 0.36 * fine + 0.12 * grit + 0.72 * np.exp(-edge / 10)
    chips = smooth(damage, 0.52, 0.76)
    rim = 1 - smooth(edge, 4, 9)
    color = mix((33, 53, 55), (56, 76, 75), smooth(cloud, -0.85, 0.85))
    color = mix(color, (219, 211, 180), ink)
    color = mix(color, (129, 112, 81), rim * 0.84 + chips * 0.94 + scratches * 0.63)
    color += (2.3 * grit + 2.4 * fine)[..., None]
    rough = 0.42 + 0.08 * cloud + 0.12 * ink + 0.20 * chips - 0.09 * scratches + 0.018 * grit
    metal = 0.03 + 0.81 * np.maximum(rim, chips) + 0.48 * scratches
    height = 0.30 * ink + 0.065 * fine + 0.035 * grit - 0.65 * chips - 0.25 * scratches
    save_maps('plaque', color, rough, metal, height, periodic=False)


def gauge():
    w, h = DIAL
    ink_img = Image.new('L', DIAL)
    hot_img = Image.new('L', DIAL)
    ink, hot = ImageDraw.Draw(ink_img), ImageDraw.Draw(hot_img)
    cx, cy = 256, 296
    def radial(angle, radius):
        radians = angle * pi / 180
        return cx + cos(radians) * radius, cy + sin(radians) * radius
    for i in range(61):
        angle = 204 + i * 2.2
        length = 24 if i % 10 == 0 else 16 if i % 5 == 0 else 8
        pen = hot if i >= 51 else ink
        pen.line([radial(angle, 187), radial(angle, 187 - length)], fill=237, width=4 if i % 5 == 0 else 2)
        if i % 10 == 0:
            pen.text(radial(angle, 143), str(i // 2), font=font(24), anchor='mm', fill=237)
    ink.arc((cx - 190, cy - 190, cx + 190, cy + 190), 204, 316, fill=216, width=3)
    hot.arc((cx - 190, cy - 190, cx + 190, cy + 190), 316, 336, fill=240, width=5)
    ink.text((cx, 212), 'V', font=font(44), anchor='mm', fill=244)
    ink.text((cx, 367), '直流电压', font=font(25, 'Light'), anchor='mm', fill=223)
    ink.text((cx, 398), 'DC VOLTS', font=font(16), anchor='mm', fill=196)
    ink.ellipse((40, 40, w - 41, h - 41), outline=118, width=2)
    pointer_img = Image.new('L', DIAL)
    pointer = ImageDraw.Draw(pointer_img)
    pointer.polygon([radial(210, 180), (cx + 4, cy - 6), (cx + 13, cy + 5), (cx + 6, cy + 12),
                     (cx - 4, cy + 6)], fill=255)
    pointer.ellipse((cx - 9, cy - 9, cx + 9, cy + 9), fill=220)
    rng = np.random.default_rng(11819)
    grain = noise_pixels(rng, DIAL)
    ink, hot, pointer = map(ink_array, (ink_img, hot_img, pointer_img))
    color = mix((34, 38, 39), (216, 206, 175), ink)
    color = mix(color, (176, 88, 60), hot)
    color = mix(color, (205, 168, 83), pointer)
    color += (grain * 1.7 + 2 * value_noise(rng, DIAL, 16, 16))[..., None]
    rough = 0.47 + grain * 0.016 - 0.06 * ink - 0.13 * pointer
    metal = 0.06 + pointer * 0.56
    save_maps('dial', color, rough, metal, 0.18 * ink + 0.85 * pointer + 0.035 * grain,
              periodic=False)


def verify_outputs():
    total = 0
    for name, size in [('paint', TILE), ('steel', TILE), ('concrete', TILE), ('glass', TILE),
                       ('plaque', PLAQUE), ('dial', DIAL)]:
        channels = ['albedo', 'roughness', 'metallic', 'normal']
        if name == 'glass':
            channels.append('alpha')
        for channel in channels:
            path = OUT / f'{name}_{channel}.png'
            with Image.open(path) as image:
                expected_mode = 'RGB' if channel in ('albedo', 'normal') else 'L'
                if (image.format, image.size, image.mode) != ('PNG', size, expected_mode):
                    raise ValueError(f'{path}: unexpected format, dimensions or mode')
                image.verify()
            with Image.open(path) as image:
                image.load()
            total += 1
    print(f'{total} PNGs verified in {OUT}')


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    metal_surfaces()
    concrete()
    glass()
    sign()
    gauge()
    verify_outputs()
