"""Bake the C07 escalator PBR maps with system Python, NumPy and Pillow."""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "textures" / "C07_escalator_stairwell"
SQUARE = (1024, 1024)
SIGN_SIZES = {"overhead": (2048, 512), "transfer": (1536, 384), "warning": (1152, 384)}
CHANNELS = {"albedo": "RGB", "roughness": "L", "metallic": "L", "normal": "RGB"}


def noise(rng, size, nx, ny):
    """Periodic smooth value field, including across the texture borders."""
    w, h = size
    grid = rng.uniform(-1, 1, (ny, nx)).astype(np.float32)
    x = np.arange(w, dtype=np.float32) * (nx / w)
    y = np.arange(h, dtype=np.float32) * (ny / h)
    ix, iy = x.astype(int), y.astype(int)
    x -= ix
    y -= iy
    x = x * x * (3 - 2 * x)
    y = (y * y * (3 - 2 * y))[:, None]
    rows = grid[:, ix] * (1 - x) + grid[:, (ix + 1) % nx] * x
    return rows[iy] * (1 - y) + rows[(iy + 1) % ny] * y


def ramp(field, low, high):
    t = np.clip((field - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, weight):
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    return a + (b - a) * weight[..., None]


def gray(image):
    return np.asarray(image, dtype=np.float32) / 255


def normal_map(height, periodic=True):
    # Tangent +V points up in the image, opposite to NumPy's row direction.
    if periodic:
        dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
        dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    else:
        dy, dx = np.gradient(height)
    length = np.sqrt(1 + dx * dx + dy * dy)
    return np.stack((-dx / length, dy / length, 1 / length), axis=-1) * 127.5 + 127.5


def png(data):
    return Image.fromarray(np.uint8(np.rint(np.clip(data, 0, 255))))


def channels(albedo, roughness, metallic, height, periodic=True):
    return {"albedo": png(albedo), "roughness": png(roughness * 255),
            "metallic": png(metallic * 255), "normal": png(normal_map(height, periodic))}


def save_set(material, images):
    for suffix, image in images.items():
        image.save(OUT / f"{material}_{suffix}.png", compress_level=6)


def scratches(rng, size, count, length, angle, spread):
    """Antialiased, slightly bowed scratches. Continue stray marks over UV seams."""
    w, h = size
    scale = 2
    mask = Image.new("L", (w * scale, h * scale))
    draw = ImageDraw.Draw(mask)
    for _ in range(count):
        x, y = rng.uniform((0, 0), (w, h))
        direction = rng.normal(angle, spread)
        span = min(length * 4, 2 + rng.exponential(length))
        dx, dy = span * math.cos(direction), span * math.sin(direction)
        bow = rng.normal(0, 0.025)
        points = [(x, y), (x + dx * .42 - dy * bow, y + dy * .42 + dx * bow), (x + dx, y + dy)]
        xs, ys = zip(*points)
        shifts_x = [0] + ([w] if min(xs) < 1 else []) + ([-w] if max(xs) > w - 1 else [])
        shifts_y = [0] + ([h] if min(ys) < 1 else []) + ([-h] if max(ys) > h - 1 else [])
        tone = int(rng.uniform(85, 236))
        width = int(rng.choice([1, 1, 2, 3]))
        for tx in shifts_x:
            for ty in shifts_y:
                draw.line([(round((u + tx) * scale), round((v + ty) * scale)) for u, v in points],
                          fill=tone, width=width)
    return gray(mask.resize(size, Image.Resampling.LANCZOS))


def glazed_tile():
    rng = np.random.default_rng(70710)
    w, h = SQUARE
    y, x = np.mgrid[:h, :w].astype(np.float32)
    # Six square tiles fill a 1.20 m physical repeat. Disturb their fired edges.
    cycle = w / 6
    shift = noise(rng, SQUARE, 73, 69)
    u = ((x + .5) / cycle) % 1
    v = ((y + .5) / cycle) % 1
    edge = cycle * np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) + .55 * shift
    body = ramp(edge, 1.15, 3.65)
    glaze = ramp(edge, 2.2, 6.5)
    fire = rng.uniform(-1, 1, (6, 6)).astype(np.float32)[(y / cycle).astype(int), (x / cycle).astype(int)]
    wash = .6 * noise(rng, SQUARE, 11, 11) + .4 * noise(rng, SQUARE, 48, 48)
    grain = rng.normal(0, 1, (h, w)).astype(np.float32)
    salt = ramp(noise(rng, SQUARE, 28, 31) + .43 * wash + .3 * shift, .6, 1.05)
    runoff = ramp(noise(rng, SQUARE, 71, 6) + .45 * wash, .44, 1.04)
    # Partial flakes grow inwards from a few mortar joints, exposing matte biscuit.
    flake = ramp(noise(rng, SQUARE, 13, 14) + .45 * noise(rng, SQUARE, 104, 91)
                 + .12 * grain - edge * .028, .62, .84) * body
    pale = ramp(fire, .68, .97)
    pigment = mix((49, 75, 72), (82, 102, 96), np.clip(.5 + .49 * fire + .24 * wash, 0, 1))
    pigment = mix(pigment, (124, 130, 118), pale * .66)
    pigment = mix(pigment, (129, 137, 124), salt * .28)
    pigment = mix(pigment, (47, 50, 43), runoff * .22)
    pigment = mix(pigment, (106, 95, 80), flake * .97)
    mortar = (np.array([68, 67, 59]) + (18 * wash + 6 * grain)[..., None])
    albedo = mix(mortar, pigment, body) + (grain * 1.5)[..., None]
    rough = .84 * (1 - body) + (.22 + .12 * (1 - glaze) + .11 * wash + .14 * salt
                                + .18 * runoff + .44 * flake) * body
    height = 2.9 * body + 1.5 * glaze - 2.1 * flake + .53 * wash + (.09 + .26 * (1 - body)) * grain
    return channels(albedo, rough, np.zeros_like(rough), height)


def cast_concrete():
    rng = np.random.default_rng(70711)
    cloud = .56 * noise(rng, SQUARE, 6, 7) + .30 * noise(rng, SQUARE, 27, 29)
    stone = noise(rng, SQUARE, 137, 132)
    grit = rng.normal(0, 1, SQUARE).astype(np.float32)
    pits = ramp(stone - .43 * cloud + .12 * grit, .59, .91)
    lime = ramp(noise(rng, SQUARE, 49, 41) + .61 * cloud, .42, .91)
    runoff = ramp(noise(rng, SQUARE, 47, 5) + .87 * cloud, .40, .88)
    exposed = ramp(.64 * noise(rng, SQUARE, 64, 70) + .55 * stone, .48, .89)
    albedo = mix((104, 106, 99), (144, 141, 127), np.clip(.52 + .80 * cloud, 0, 1))
    albedo = mix(albedo, (167, 161, 143), lime * .40 + exposed * .44)
    albedo = mix(albedo, (78, 75, 67), .57 * runoff)
    albedo = mix(albedo, (55, 59, 54), pits * .57) + (grit * 3.3)[..., None]
    rough = .84 + .06 * pits - .07 * lime + .035 * stone
    height = 1.1 * stone + .22 * grit - 2.4 * pits + .79 * exposed + .75 * cloud
    return channels(albedo, rough, np.zeros_like(rough), height)


def brushed_metal(name):
    # Direction of the brushed finish follows the stock the part was formed from.
    palette = {
        "steel": (70712, (135, 143, 142), (188, 187, 175), .30, .94),
        "skirt": (70713, (65, 71, 73), (112, 119, 118), .37, .89),
        "tread": (70714, (88, 91, 88), (156, 155, 144), .42, .91),
        "iron":  (70715, (42, 45, 44), (79, 79, 72), .55, .77),
    }
    seed, dark, bright, base_rough, base_metal = palette[name]
    rng = np.random.default_rng(seed)
    transport = name == "tread"
    old = name == "iron"
    satin = noise(rng, SQUARE, 560 if transport else 11, 13 if transport else 539)
    fine = rng.normal(0, 1, SQUARE).astype(np.float32)
    cloud = .62 * noise(rng, SQUARE, 6, 8) + .38 * noise(rng, SQUARE, 24, 28)
    spot = noise(rng, SQUARE, 72, 65)
    scratch = scratches(rng, SQUARE, 630 if transport else 330, 17, 1.48 if transport else -.09,
                        .64 if transport else .41)
    rust = ramp(.9 * cloud + .49 * spot + .15 * fine, .24 if old else .62, .76 if old else .97)
    streaks = ramp(noise(rng, SQUARE, 81, 8) + .52 * cloud, .63, 1.12)
    oil = ramp(cloud + .42 * streaks + .20 * spot, .02, .68)
    albedo = mix(dark, bright, np.clip(.52 + .37 * satin + .29 * cloud + .04 * fine, 0, 1))
    albedo = mix(albedo, (55, 53, 46), oil * (.30 if transport else .18))
    oxide = mix((67, 47, 35), (128, 83, 49), np.clip(.5 + .48 * spot, 0, 1))
    albedo = mix(albedo, oxide, rust * (.94 if old else .62))
    albedo = mix(albedo, (182, 181, 164), scratch * (.65 if old else .40))
    rough = base_rough + .11 * cloud + .07 * satin + .15 * streaks + .24 * rust - .16 * scratch
    metallic = base_metal - (.65 if old else .56) * rust - .12 * oil + .09 * scratch
    height = .5 * satin + (.13 if old else .07) * fine - 1.12 * scratch + rust * (.72 + spot)
    return channels(albedo, rough, metallic, height)


def return_rubber():
    rng = np.random.default_rng(70716)
    fine = rng.normal(0, 1, SQUARE).astype(np.float32)
    pores = ramp(noise(rng, SQUARE, 245, 239) + .20 * fine, .40, 1.01)
    mould = noise(rng, SQUARE, 9, 183)
    ageing = noise(rng, SQUARE, 10, 17)
    polish = ramp(.75 * noise(rng, SQUARE, 28, 4) - .34 * ageing, -.23, .66)
    scuff = scratches(rng, SQUARE, 270, 11, -.24, .70)
    albedo = mix((27, 29, 29), (49, 48, 44), np.clip(.48 + .42 * ageing + .1 * mould, 0, 1))
    albedo = mix(albedo, (78, 75, 65), scuff * .60)
    rough = .60 - .23 * polish + .08 * pores + .08 * scuff + .04 * ageing
    return channels(albedo, rough, np.zeros_like(rough), .25 * mould + .06 * fine - .91 * pores - .78 * scuff)


def fracture(rng, variant, size):
    """Propagate primary and forked cracks outwards, then bridge selected branches."""
    w, h = size
    scale = 2
    mask = Image.new("L", (w * scale, h * scale))
    lip = Image.new("L", mask.size)
    void = Image.new("L", mask.size)
    draw = ImageDraw.Draw(mask)
    edge_draw = ImageDraw.Draw(lip)
    # Off-edge strikes leave longer, calmer panes between the two visibly broken ones.
    cx, cy, count = [(0.30, .64, 15), (1.07, .14, 13), (.63, .28, 18), (-.14, .97, 12)][variant]
    origin = np.array((cx * w, cy * h))
    strong_spokes = ((0, 4, 7, 10, 13), (4, 6, 8), (2, 5, 8, 12, 16), (0, 10, 11))[variant]

    def coords(points):
        return [(round(p[0] * scale), round(p[1] * scale)) for p in points]

    def stroke(points, tone, thickness):
        draw.line(coords(points), fill=int(tone), width=max(1, round(thickness * scale)))

    spokes = []
    for i in range(count):
        angle = (i + rng.uniform(-.32, .32)) * math.tau / count
        bend = rng.uniform(-.10, .10)
        ray = [origin]
        for j, radius in enumerate((23, 64, 135, 245, 447, 755, 1430)):
            direction = angle + bend * j / 3 + rng.uniform(-.084, .084)
            ray.append(origin + radius * rng.uniform(.76, 1.24) * np.array([math.cos(direction),
                                                                            math.sin(direction)]))
        spokes.append(ray)

    for i, ray in enumerate(spokes):
        # Some fissures arrest in the glass. Others reach its clamped perimeter.
        primary = i in strong_spokes
        last = len(ray) - 1 if primary or rng.random() < .73 else int(rng.integers(3, len(ray) - 1))
        for j in range(last):
            segment = ray[j + 1] - ray[j]
            length = np.linalg.norm(segment)
            transverse = np.array((-segment[1], segment[0])) / length
            middle = ray[j] + .54 * segment + rng.uniform(-.06, .06) * length * transverse
            if primary:
                # A 7 px split becomes about one pixel on a 100 px distant pane.
                # One face catches light; intermittently the other exposes a dark edge.
                split = (6.7 if j < 4 else 4.8) * rng.uniform(.85, 1.14)
                stroke([ray[j], middle, ray[j + 1]], 249, split)
                if j in (2, 3, 4, 5) and (i + j) % 3 != 0:
                    a = ray[j] * .72 + middle * .28
                    b = ray[j + 1] * .77 + middle * .23
                    dark_edge = [a + 2.3 * transverse, middle + .91 * split * transverse,
                                 b + 2.3 * transverse]
                    edge_draw.line(coords(dark_edge), fill=235, width=round(split * scale))
                    if (i + j) % 4 == 0:
                        # A wider bevel on short sheared fragments remains visible in the mip chain.
                        stroke([a, middle], 255, 9.1)
            else:
                stroke([ray[j], middle, ray[j + 1]], rng.uniform(165, 241),
                       rng.uniform(1.6, 3.1) if j < 4 else rng.uniform(1.1, 2.1))
            if j >= 2 and rng.random() < .50:
                branch = ray[j] + .54 * segment
                perp = np.array((-segment[1], segment[0]))
                tip = branch + rng.uniform(.28, .70) * segment + rng.choice([-1, 1]) * .3 * perp
                stroke([middle, (branch + tip) / 2 + .035 * perp, tip], 225 if primary else 157,
                       3.5 if primary else 1.15)
        neighbor = spokes[(i + 1) % count]
        for ring, prob in enumerate((.86, .68, .52, .25), start=1):
            if rng.random() < prob:
                start, end = ray[ring], neighbor[ring]
                middle = (start + end) / 2
                middle += rng.uniform(-.25, .10) * (middle - origin)
                stroke([start, middle, end], rng.uniform(158, 239),
                       rng.uniform(2.2, 3.5) if primary else rng.uniform(1, 1.7))

    if variant in (0, 2):
        # Thin missing wedge at a strike, surrounded by granular tempered spall.
        i = 5 if variant == 2 else 9
        shard = [origin, spokes[i][2], spokes[(i + 1) % count][2], spokes[(i + 1) % count][1]]
        ImageDraw.Draw(void).polygon(coords(shard), fill=255)
        for _ in range(170):
            angle = rng.uniform(0, math.tau)
            radius = min(58, rng.exponential(12))
            p = origin + np.array((math.cos(angle), math.sin(angle))) * radius
            x, y = coords([p])[0]
            r = int(rng.integers(1, 4))
            draw.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.integers(130, 251)))
    return tuple(gray(im.resize(size, Image.Resampling.LANCZOS)) for im in (mask, lip, void))


def safety_glass():
    w, h = size = (1024, 768)
    y, x = np.mgrid[0:h, 0:w]
    panels = {}
    for index in range(4):
        rng = np.random.default_rng(70740 + index)
        fissure, dark_lip, missing = fracture(rng, index, size)
        cloud = .62 * noise(rng, size, 9, 7) + .38 * noise(rng, size, 45, 35)
        runoff = noise(rng, size, 66, 5)
        distance = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
        seal = np.exp(-distance / 21)
        film = ramp(.75 * cloud + .40 * runoff + .56 * seal, .12, .88)
        abrasion = scratches(rng, size, 90, 8, -.28, .98)
        field = np.clip(.43 + .32 * cloud + .32 * film, 0, 1)
        albedo = mix((126, 166, 157), (164, 177, 163), field)
        albedo = mix(albedo, (35, 57, 52), dark_lip)
        albedo = mix(albedo, (241, 245, 233), fissure)
        alpha = np.clip((.14 + .12 * film + .055 * field + .08 * seal + .16 * abrasion
                         + .85 * np.maximum(fissure, dark_lip)) * (1 - missing), 0, 1)
        rough = .12 + .25 * film + .065 * seal + .36 * fissure + .11 * dark_lip + .11 * abrasion
        height = .13 * cloud - 2.55 * fissure + 1.80 * dark_lip - .45 * abrasion
        pane = channels(albedo, rough, np.zeros_like(rough), height, periodic=False)
        pane["alpha"] = png(alpha * 255)
        for channel, image in pane.items():
            if channel not in panels:
                panels[channel] = Image.new(image.mode, (2 * w, 2 * h))
            panels[channel].paste(image, (w * (index % 2), h * (index // 2)))
    return panels


def sign_font(size, light=False):
    font = Path("/System/Library/Fonts") / f"STHeiti {'Light' if light else 'Medium'}.ttc"
    return ImageFont.truetype(str(font), size)


def lettering(mask, text, box, light=False):
    """Center the actual glyph ink in a normalized layout cell."""
    w, h = mask.size
    x0, y0, x1, y1 = (round(v * s) for v, s in zip(box, (w, h, w, h)))
    sample = sign_font(128, light)
    left, top, right, bottom = sample.getbbox(text)
    scale = min((x1 - x0) / (right - left), (y1 - y0) / (bottom - top))
    font = sign_font(max(1, int(128 * scale)), light)
    left, top, right, bottom = font.getbbox(text)
    x = (x0 + x1 - right - left) / 2
    y = (y0 + y1 - bottom - top) / 2
    ImageDraw.Draw(mask).text((round(x), round(y)), text, font=font, fill=255)


def sign_art(name):
    w, h = size = SIGN_SIZES[name]
    primary, secondary, accent = [Image.new("L", size) for _ in range(3)]
    symbol = ImageDraw.Draw(primary)
    rule = ImageDraw.Draw(accent)

    def points(norms):
        return [(round(u * w), round(v * h)) for u, v in norms]

    if name == "overhead":
        lettering(primary, "B2", (.050, .175, .230, .655))
        lettering(secondary, "PLATFORM", (.069, .737, .210, .821), True)
        lettering(primary, "通往 B1 大厅", (.285, .195, .775, .600))
        lettering(secondary, "TO B1 CONCOURSE", (.288, .700, .660, .808), True)
        rule.line(points([(.259, .172), (.259, .830)]), fill=245, width=5)
        symbol.polygon(points([(.873, .173), (.945, .456), (.922, .545), (.888, .420),
                               (.888, .818), (.857, .818), (.857, .420), (.824, .545), (.801, .456)]),
                       fill=255)
    elif name == "transfer":
        lettering(primary, "B1", (.062, .195, .293, .819))
        rule.line(points([(.330, .175), (.330, .832)]), fill=235, width=4)
        lettering(primary, "换乘", (.374, .166, .681, .589))
        lettering(secondary, "· TRANSFER TO B1", (.375, .676, .910, .825), True)
    else:
        # Draw the warning glyph as geometry so the triangle/exclamation is independent of emoji fallback.
        p0, p1, p2 = (.136, .178), (.237, .767), (.035, .767)
        symbol.line(points([p0, p1, p2, p0]), fill=255, width=9, joint="curve")
        symbol.polygon(points([(.130, .363), (.144, .363), (.141, .574), (.132, .574)]), fill=255)
        symbol.ellipse(points([(.128, .624), (.145, .673)]), fill=255)
        lettering(primary, "停运 · 请勿使用", (.274, .173, .945, .584))
        lettering(secondary, "ESCALATOR OUT OF SERVICE", (.285, .689, .937, .827), True)
        rule.line(points([(.269, .636), (.945, .636)]), fill=250, width=2)
    return tuple(gray(layer) for layer in (primary, secondary, accent))


def enamel(name):
    seed = {"overhead": 70721, "transfer": 70722, "warning": 70723}[name]
    rng = np.random.default_rng(seed)
    w, h = size = SIGN_SIZES[name]
    y, x = np.mgrid[:h, :w].astype(np.float32)
    margin = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    cloud = .60 * noise(rng, size, 16, 6) + .40 * noise(rng, size, 47, 16)
    speckle = noise(rng, size, max(2, w // 8), max(2, h // 8))
    grit = rng.normal(0, 1, (h, w)).astype(np.float32)
    fine = scratches(rng, size, 170, 11, .13, .78)
    rim = np.exp(-margin / (h * .035))
    worn = ramp(.55 * speckle + .52 * cloud + .14 * grit + .72 * rim, .58, .91)
    primary, secondary, accent = sign_art(name)
    if name == "warning":
        field = mix((82, 28, 27), (131, 42, 36), np.clip(.50 + .75 * cloud, 0, 1))
        field = mix(field, (39, 40, 38), ramp(y / h, .630, .642) * .89)
        ink, quiet, band = (237, 222, 191), (213, 187, 158), (183, 111, 78)
    else:
        field = mix((31, 48, 46), (53, 70, 65), np.clip(.46 + .56 * cloud, 0, 1))
        ink, quiet, band = (226, 222, 202), (191, 198, 183), (148, 156, 138)
    # Narrow keyline is printed inside the rolled metal frame.
    keyline = 1 - ramp(abs(margin - h * .044), h * .002, h * .005)
    paint = mix(field, band, np.maximum(keyline * .74, accent))
    paint = mix(paint, ink, primary)
    paint = mix(paint, quiet, secondary)
    chip = mix((80, 65, 47), (133, 126, 105), np.clip(.48 + .48 * speckle, 0, 1))
    albedo = mix(paint, chip, worn * .95)
    albedo = mix(albedo, (157, 151, 130), .42 * fine) + (1.2 * grit)[..., None]
    rough = .35 + .08 * cloud + .05 * speckle + .25 * worn + .08 * (primary + secondary)
    metal = .025 + .72 * worn + .19 * fine
    height = .10 * speckle + .03 * grit - 1.26 * worn - .6 * fine + .19 * (primary + secondary)
    maps = channels(albedo, rough, metal, height, periodic=False)
    if name == "overhead":
        lamp = np.maximum(primary, .67 * secondary) * (1 - worn) * (1 - .20 * fine)
        maps["emission"] = png(lamp[..., None] * np.array([92, 88, 72]))
    return maps


def verify():
    expected = {name: SQUARE for name in ("tile", "concrete", "steel", "skirt", "tread", "rubber", "iron")}
    expected.update(SIGN_SIZES)
    expected["glass"] = (2048, 1536)
    count = 0
    for name, size in expected.items():
        modes = dict(CHANNELS)
        if name == "glass":
            modes["alpha"] = "L"
        if name == "overhead":
            modes["emission"] = "RGB"
        for channel, mode in modes.items():
            path = OUT / f"{name}_{channel}.png"
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                image.load()
                if image.size != size or image.mode != mode:
                    raise ValueError(f"{path}: expected {size} {mode}, got {image.size} {image.mode}")
            count += 1
    print(f"Verified {count} decoded PNG maps across {len(expected)} materials in {OUT}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    save_set("tile", glazed_tile())
    save_set("concrete", cast_concrete())
    for name in ("steel", "skirt", "tread", "iron"):
        save_set(name, brushed_metal(name))
    save_set("rubber", return_rubber())
    save_set("glass", safety_glass())
    for name in SIGN_SIZES:
        save_set(name, enamel(name))
    verify()


if __name__ == "__main__":
    main()
