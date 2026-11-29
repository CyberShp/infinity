"""Generate the C01 platform screen door's PBR images with system Python + PIL.

Rows in saved images run downward. Normals use OpenGL tangent space (+Y is
increasing V). Except for the authored panels/graphics, the surfaces tile.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "textures" / "C01_screen_door"


def smoothstep(low, high, values):
    t = np.clip((values - low) / (high - low), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def mix(base, tint, amount):
    weight = np.asarray(amount, dtype=np.float32)[..., None]
    return base + weight * (np.asarray(tint, dtype=np.float32) - base)


def as_unit_image(values, shape):
    return Image.fromarray(
        np.rint(np.clip(np.broadcast_to(values, shape), 0, 1) * 255).astype(np.uint8)
    )


def save_maps(name, albedo, roughness, metallic, height, normal_strength=1.0):
    """Write sRGB albedo, linear scalar maps and OpenGL normals from pixel heights."""
    rgb = np.asarray(albedo)
    height = np.broadcast_to(np.asarray(height, dtype=np.float32), rgb.shape[:2])
    above = np.roll(height, 1, axis=0)
    below = np.roll(height, -1, axis=0)
    vertical = above + 2 * height + below
    horizontal = np.roll(height, 1, axis=1) + 2 * height + np.roll(height, -1, axis=1)
    dx = (np.roll(vertical, -1, axis=1) - np.roll(vertical, 1, axis=1)) * 0.125
    dy = (np.roll(horizontal, -1, axis=0) - np.roll(horizontal, 1, axis=0)) * 0.125
    normals = np.stack((-dx * normal_strength, dy * normal_strength,
                        np.ones_like(height)), axis=2)
    normals /= np.linalg.norm(normals, axis=2, keepdims=True)
    images = {
        "albedo": Image.fromarray(np.clip(rgb, 0, 255).round().astype(np.uint8)),
        "roughness": as_unit_image(roughness, height.shape),
        "metallic": as_unit_image(metallic, height.shape),
        "normal": Image.fromarray(np.rint((normals * 0.5 + 0.5) * 255).astype(np.uint8))
    }
    for channel, image in images.items():
        image.save(OUT / f"{name}_{channel}.png")


class Surface:
    """Local repeatable noise fields. Frequency scales set feature size/direction."""

    def __init__(self, width, height, seed):
        self.w, self.h = width, height
        self.rng = np.random.default_rng(seed)
        self.u = ((np.arange(width, dtype=np.float32) + 0.5) / width)[None, :]
        self.y = ((np.arange(height, dtype=np.float32) + 0.5) / height)[:, None]

    def noise(self, cols, rows):
        """Band-limit random grain on a torus; no lattice or blank border prints."""
        fx = np.fft.rfftfreq(self.w) * self.w / (.28 * cols)
        fy = np.fft.fftfreq(self.h) * self.h / (.28 * rows)
        spectrum = np.fft.rfft2(self.grain())
        spectrum *= np.exp(-.5 * (fy[:, None] ** 2 + fx[None, :] ** 2))
        spectrum[0, 0] = 0
        field = np.fft.irfft2(spectrum, s=(self.h, self.w), axes=(0, 1)).astype(np.float32)
        return field * (.67 / np.std(field))

    def grain(self):
        return self.rng.standard_normal((self.h, self.w), dtype=np.float32)

    def scratches(self, count, vertical_fraction=0.14):
        """Individual short, tapered abrasion marks drawn across tile boundaries."""
        mask = Image.new("L", (self.w, self.h))
        draw = ImageDraw.Draw(mask)
        for _ in range(count):
            x = self.rng.uniform(0, self.w)
            y = self.rng.uniform(0, self.h)
            vertical = self.rng.random() < vertical_fraction
            angle = self.rng.normal(np.pi / 2 if vertical else 0, 0.21)
            length = min(self.rng.lognormal(2.4, 0.78), 96)
            dx, dy = length * np.cos(angle), length * np.sin(angle)
            for ox in ((0, -self.w) if x + abs(dx) >= self.w
                       else (0, self.w) if x - abs(dx) < 0 else (0,)):
                for oy in ((0, -self.h) if y + abs(dy) >= self.h
                           else (0, self.h) if y - abs(dy) < 0 else (0,)):
                    start = (x + ox, y + oy)
                    end = (x + ox + dx, y + oy + dy)
                    draw.line([start, end], fill=135, width=1)
                    draw.line([(start[0] + 0.22 * dx, start[1] + 0.22 * dy),
                               (start[0] + 0.62 * dx, start[1] + 0.62 * dy)],
                              fill=210, width=1)
        return np.asarray(mask, dtype=np.float32) / 255


def steel(kind, seed):
    fascia = kind == "fascia"
    bright = kind == "brushed"
    s = Surface(2048 if fascia else 1024, 1024, seed)
    scale = s.w // 1024
    cloud = 0.58 * s.noise(6 * scale, 6) + 0.32 * s.noise(17 * scale, 22)
    mottle = s.noise(65 * scale, 72)
    speck = s.grain()
    # Wipe/rolling marks are broken along their length, unlike a repeated stripe.
    brush = s.noise(22 * scale, 670) * 0.66 + s.noise(53 * scale, 320) * 0.34
    lengthwise = s.noise(120 * scale, 8)
    rain = smoothstep(0.24, 1.35, lengthwise + 0.33 * s.noise(26 * scale, 9))
    dirt = smoothstep(0.12, 1.1, cloud * 0.65 + 0.42 * mottle + 0.48 * rain)
    scratches = s.scratches(1270 * scale) * np.clip(.60 + .22 * cloud, .18, .88)
    pits = smoothstep(.95, 1.65, s.noise(387 * scale, 398) + 0.20 * speck)
    erosion = np.zeros_like(cloud)
    rust = smoothstep(.52, 1.10, cloud + .25 * mottle + .14 * speck) * (.17 if bright else .3)
    relief = np.zeros_like(cloud)
    halo = np.zeros_like(cloud)

    if fascia:
        # The builder puts four actual fasteners here. Model the counterbore,
        # oxidised contact ring and runoff in the substrate below each washer.
        for u in (.045, .955):
            for y in (.12, .88):
                xoff, yoff = s.u - u, s.y - y
                r = np.sqrt((xoff * 3.7) ** 2 + yoff ** 2)
                halo += np.exp(-((r - .035) / .019) ** 2) * .74
                relief -= .75 * np.exp(-((r - .027) / .004) ** 2)
                leak = (np.exp(-((xoff + .00055 * mottle) / .0042) ** 2)
                        * np.exp(-np.maximum(yoff, 0) * 10) * smoothstep(0, .024, yoff))
                rust += leak * (.30 + .10 * mottle)
                dirt += leak * .22
        # Narrow folded edge and occasional bright strike-throughs on the fold.
        edge = np.minimum(np.minimum(s.u, 1 - s.u) * 3.7, np.minimum(s.y, 1 - s.y))
        erosion += (1 - smoothstep(.004, .021, edge + .0022 * mottle)) * np.clip(
            .68 + .23 * mottle + .12 * speck, 0, 1)
        relief -= .72 * np.exp(-((edge - .017) / .0035) ** 2)
        dirt += (1 - smoothstep(.016, .09, edge)) * .15

    bare = np.clip(erosion + scratches * (.37 if bright else .68), 0, .92)
    dirt, rust = np.clip(dirt, 0, 1), np.clip(rust, 0, .75)
    base = np.array([141, 146, 145] if bright else [65, 72, 75], dtype=np.float32)
    tone = (10 * cloud + 2.9 * mottle + brush * (7.1 if bright else 3.5)
            + 2.0 * speck - 6 * rain - 8 * pits)
    color = base + tone[..., None]
    color = mix(color, (48, 46, 40) if bright else (33, 35, 34), dirt * (.27 if bright else .40))
    color = mix(color, (102, 69, 45), rust)
    color = mix(color, (32, 32, 30), np.clip(halo * .58, 0, 1))
    color = mix(color, (176, 181, 178) if bright else (139, 146, 148), bare)
    rough = ((.30 if bright else .46) + .052 * cloud + .032 * mottle + .032 * brush
             + .21 * dirt + .28 * rust + .09 * pits + .11 * halo - .23 * bare)
    metal = ((.94 if bright else .80) - .52 * dirt - .78 * rust - .40 * halo
             - .13 * pits + .22 * bare)
    height = (relief + .12 * brush + .13 * mottle + .042 * speck - .54 * pits
              - .57 * scratches + .25 * rust)
    save_maps(kind, color, np.clip(rough, .17, .92), metal, height)


def glazed_tile():
    s = Surface(1024, 1024, 2065)
    sand, speck = s.noise(260, 317), s.grain()
    mottle = s.noise(57, 46)
    cloud = .69 * s.noise(8, 7) + .31 * s.noise(22, 23)
    # Repeat in 1.20 × 1.12 metres. A nominal tile measures 400 × 140 mm.
    v = 1 - s.y
    row = np.floor(v * 8).astype(int)
    across = s.u * 3 + (row % 2) * .5
    tile_x = np.floor(across).astype(int) % 3
    fx, fy = across % 1, (v * 8) % 1
    dx = np.minimum(fx, 1 - fx) * .4
    dy = np.minimum(fy, 1 - fy) * .14
    edge = np.minimum(dx, dy)
    chip_field = .59 * s.noise(120, 137) + .27 * sand + .15 * speck
    chip = ((1 - smoothstep(.0015, .010, edge))
            * smoothstep(.40, 1.03, chip_field))
    actual_edge = edge + mottle * .00052 + sand * .00031 - .0051 * chip
    glazed = smoothstep(.00155, .0031, actual_edge)
    bevel = smoothstep(.0023, .0062, actual_edge)
    tile_tones = s.rng.uniform(-7, 7, (8, 3)).astype(np.float32)[row, tile_x]
    seep = (smoothstep(.22, 1.15, s.noise(105, 6) + .27 * s.noise(31, 16))
            * (.38 + .45 * (1 - fy)))
    scratches = s.scratches(870, .3) * np.clip(.64 + .29 * cloud, 0, 1)
    limescale = smoothstep(.61, 1.35, cloud + .34 * mottle) * .24
    wear = np.clip(chip * .80 + scratches * .48, 0, 1)
    glaze_tone = (tile_tones + 6.4 * cloud + 2.9 * mottle + 2.1 * sand
                  + 1.9 * speck - 5.7 * seep)
    glaze = np.array([40, 67, 69]) + glaze_tone[..., None]
    glaze = mix(glaze, (108, 116, 107), limescale)
    glaze = mix(glaze, (123, 114, 94), wear)
    grout = np.array([52, 52, 47]) + (6 * cloud + 9 * sand + 4 * speck)[..., None]
    color = mix(grout, glaze, glazed)
    rough = (.89 + .032 * sand) * (1 - glazed) + glazed * (
        .25 + .047 * cloud + .04 * mottle + .25 * wear + .16 * seep + .48 * limescale)
    height = (2.5 * bevel + sand * (.12 + .28 * (1 - glazed))
              + .24 * cloud - .8 * wear + .035 * speck)
    # Silicate glaze and cement are dielectrics throughout.
    save_maps("tile", color, np.clip(rough, .14, .98), 0, height)


def concrete():
    s = Surface(1024, 1024, 2046)
    cloud = .70 * s.noise(7, 8) + .30 * s.noise(23, 26)
    mottle, grit, speck = s.noise(82, 93), s.noise(380, 402), s.grain()
    # Exposed mixed aggregate: irregular light inclusions and small spalled pits.
    aggregate = Image.new("L", (s.w, s.h), 128)
    draw = ImageDraw.Draw(aggregate)
    for _ in range(7200):
        x, y = s.rng.uniform(0, 1024, 2)
        radius = min(5.2, s.rng.lognormal(.35, .56))
        count = int(s.rng.integers(4, 8))
        angles = np.arange(count) * 2 * np.pi / count + s.rng.uniform(-.18, .18, count)
        radii = s.rng.uniform(.65, 1.1, count) * radius
        offsets = list(zip(np.cos(angles) * radii, np.sin(angles) * radii))
        tint = int(s.rng.choice([45, 69, 93, 160, 177, 194, 212]))
        for ox in ((0, 1024) if x < 6 else (0, -1024) if x > 1018 else (0,)):
            for oy in ((0, 1024) if y < 6 else (0, -1024) if y > 1018 else (0,)):
                draw.polygon([(x + ox + a, y + oy + b) for a, b in offsets], fill=tint)
    stone = (np.asarray(aggregate, dtype=np.float32) - 128) / 128
    pits = smoothstep(.78, 1.65, grit - .21 * mottle + .15 * speck)
    damp = smoothstep(.09, 1.12, cloud + .31 * s.noise(54, 7))
    tone = 10 * cloud + 4.4 * mottle + 7 * grit + 4 * speck + 36 * stone - 18 * pits
    color = np.array([105, 104, 97]) + tone[..., None]
    color = mix(color, [64, 64, 56], damp * .46)
    rough = .79 + .052 * grit - .17 * np.maximum(stone, 0) + .12 * pits - .094 * damp
    height = .38 * mottle + .32 * grit + .15 * speck + 1.18 * stone - 1.1 * pits
    save_maps("concrete", color, rough, 0, height)


def gasket():
    s = Surface(1024, 1024, 2047)
    cloud, grain, fibre = s.noise(10, 12), s.grain(), s.noise(17, 610)
    bloom = smoothstep(.28, 1.27, .63 * cloud + .45 * s.noise(57, 41))
    wear = s.scratches(710, .34) * np.clip(.55 + .22 * cloud, 0, 1)
    # Worn, talced EPDM extrusion. The slight longitudinal drawing texture
    # belongs to the moulded skin and stays subdued along the narrow seals.
    tone = 2 * cloud + 1.4 * grain + 1.8 * fibre + 10 * bloom + 14 * wear
    color = np.array([31, 33, 32]) + tone[..., None]
    rough = .66 + .14 * bloom + .036 * grain - .18 * wear
    height = .14 * fibre + .065 * grain - .42 * wear
    save_maps("rubber", color, rough, 0, height)


def gfx_field(size, cells, rng):
    """Continuous, periodic random field; anisotropic cells produce water runs."""
    w, h = size
    nx, ny = cells
    values = rng.uniform(0, 1, (ny, nx)).astype(np.float32)
    padded = Image.fromarray(np.pad(values, 2, mode="wrap"))
    return np.asarray(padded.resize((w, h), Image.Resampling.BICUBIC,
                                    box=(2, 2, 2 + nx, 2 + ny))).clip(0, 1)


def gfx_rgb(value):
    return np.ascontiguousarray(np.clip(value, 0, 255).astype(np.uint8))


def gfx_scratches(size, rng, count, max_length):
    w, h = size
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    for _ in range(count):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        angle = rng.normal(-0.28, 0.40) if rng.random() < .74 else rng.uniform(0, np.pi)
        length = 2 + rng.random() ** 2 * max_length
        dx, dy = length * np.cos(angle), length * np.sin(angle)
        opacity = int(rng.uniform(46, 224))
        # Wrap the fine scoring too, so the striped stock can repeat on long rails.
        shifts_x = [0] + ([w] if min(x, x + dx) < 0 else [-w] if max(x, x + dx) >= w else [])
        shifts_y = [0] + ([h] if min(y, y + dy) < 0 else [-h] if max(y, y + dy) >= h else [])
        for sx in shifts_x:
            for sy in shifts_y:
                draw.line((x + sx, y + sy, x + dx + sx, y + dy + sy), fill=opacity)
    return np.asarray(mask, np.float32) / 255


def gfx_fractures(size, rng):
    """Connected radial breaks, interrupted cross fractures and pulverized impact glass."""
    s = 3
    w, h = size
    ink = Image.new("L", (w * s, h * s))
    draw = ImageDraw.Draw(ink)

    def stroke(a, b, width, value, wander):
        delta = b - a
        length = np.linalg.norm(delta)
        across = np.array([-delta[1], delta[0]]) / max(length, 1)
        # The slight change of direction is shared by the walls of each shard.
        m = a + delta * rng.uniform(.28, .72) + across * rng.normal(0, wander)
        points = [tuple(np.rint(p * s).astype(int)) for p in (a, m, b)]
        draw.line(points, fill=int(value), width=max(1, round(width * s)), joint="curve")
        if length > 8 and rng.random() < .68:
            offset = across * rng.uniform(.70, 1.75)
            p = m + offset
            q = m + (b - m) * rng.uniform(.28, .84) + offset * .68
            draw.line((tuple(p * s), tuple(q * s)), fill=int(value * .67), width=2)

    def impact(origin, count, radii, intensity, sparse=False):
        origin = np.array(origin, dtype=float)
        angles = (np.arange(count) + rng.uniform(-.29, .29, count)) * 2 * np.pi / count
        drift = rng.uniform(-.07, .07, count)
        paths = []
        for angle, bend in zip(angles, drift):
            points = [origin]
            cumulative = 0
            for radius in radii:
                cumulative = .60 * cumulative + rng.normal(0, .016)
                a = angle + bend * min(1, radius / 340) + cumulative
                distance = radius * rng.uniform(.88, 1.13)
                points.append(origin + distance * np.array([np.cos(a), np.sin(a)]))
            paths.append(points)
        for i, ray in enumerate(paths):
            stop = len(ray) - 1
            if sparse or rng.random() < .26:
                stop = int(rng.integers(max(4, len(ray) // 2), len(ray)))
            for j in range(1, stop + 1):
                a, b = ray[j - 1], ray[j]
                width = rng.uniform(.8, 1.7) * (.72 if sparse else 1)
                stroke(a, b, width, intensity * rng.uniform(.61, 1.0), min(2.7, radii[j - 1] * .017))
                if not sparse and j > 5 and rng.random() < .095:
                    # Short fork arrested by a neighbouring radial.
                    neighbour = paths[(i + 1) % count][j]
                    foot = a * .4 + b * .6
                    stroke(foot, b * .7 + neighbour * .3, .72, intensity * .57, .9)
            for ring in range(1, min(stop, len(radii) - 1)):
                probability = (1, .98, .91, .88, .84, .78, .59, .40, .23, .11)[min(ring-1, 9)]
                if rng.random() < probability:
                    a, b = ray[ring], paths[(i + 1) % count][ring]
                    stroke(a, b, rng.uniform(.67, 1.35), intensity * rng.uniform(.45, .98),
                           min(4.5, radii[ring - 1] * .041))
        for _ in range(int(280 * intensity / 255)):
            angle = rng.uniform(0, 2 * np.pi)
            radius = rng.exponential(9 if not sparse else 5)
            p = origin + radius * np.array([np.cos(angle), np.sin(angle)])
            d = rng.uniform(.45, 2.2)
            box = (p[0] * s, p[1] * s, (p[0] + d) * s, (p[1] + d * .72) * s)
            draw.ellipse(box, fill=int(intensity * rng.uniform(.35, .97)))

    impact((.268*w, .548*h), 19, (5, 12, 23, 38, 58, 84, 123, 182, 267, 383, 585, 880, 1200), 255)
    impact((.014*w, .967*h), 13, (4, 10, 18, 31, 50, 86, 140, 240), 149, True)
    return np.asarray(ink.resize(size, Image.Resampling.LANCZOS), np.float32) / 255


def gfx_glazing():
    size = (1024, 1024)
    w, h = size
    rng = np.random.default_rng(540118)
    v, u = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = u / w, 1 - v / h
    cloud = gfx_field(size, (10, 8), rng)
    grain = gfx_field(size, (260, 315), rng)
    fine = rng.uniform(0, 1, (h, w)).astype(np.float32)
    runs = gfx_field(size, (270, 6), rng)**3 * gfx_field(size, (34, 11), rng)
    edge = np.exp(-np.minimum.reduce((u, v, 1-u, 1-v)) * 22)
    dust = (.18 + .82 * edge) * (cloud * .45 + grain * .29 + runs * .6)
    # Several overlapping elliptical hand/wipe marks disturb the polishing pattern.
    wipe = np.zeros((h, w), np.float32)
    for cx, cy, rx, ry, tilt in ((.87, .43, .07, .16, -.20), (.78, .52, .09, .065, .27),
                                 (.59, .35, .20, .34, .37), (.17, .83, .32, .28, -.25)):
        x, y = u-cx, v-cy
        r = np.sqrt(((x + tilt*y)/rx)**2 + ((y - tilt*x)/ry)**2)
        wipe += np.exp(-((r - 1) / .27)**2) * (0.45 + .55 * np.sin(33*r + 6*cloud)**2)
    cracks = gfx_fractures(size, rng)
    scratches = gfx_scratches(size, rng, 440, 31)
    veil = (cloud - .5)*10 + (grain - .5)*6 + runs*14 + dust*20
    glass = np.array([96, 121, 118], np.float32) + veil[..., None]
    glass += (scratches * 28)[..., None]
    # More white microfacets appear at the fresh edge of a break than in old scratches.
    fissure = np.minimum(1, 1.25 * cracks**.72)
    glass = glass * (1-fissure[..., None]) + np.array([226, 236, 230]) * fissure[..., None]
    alpha = .105 + .055 * cloud + dust * .14 + runs * .30 + scratches * .07 + wipe * .038
    alpha = alpha * (1 - fissure) + (.80 + .17 * fine) * fissure
    rough = .084 + .032*cloud + .045*dust + .047*runs + wipe*.055 + .43*cracks
    height = .04*grain + .11*runs - 1.7*cracks + scratches*.12

    # Torn strip printed onto the platform-side ply. Positive V is up in Blender.
    ax, ay, bx, by = .50, .145, 1.045, .49
    dx, dy = bx-ax, by-ay
    length = np.hypot(dx, dy)
    along = ((u-ax)*dx + (v-ay)*dy)/length
    across = (-(u-ax)*dy + (v-ay)*dx)/length
    ragged = .0015*(2*grain-1) + .0013*np.sin(88*along) + .0008*(2*fine-1)
    left_tear = .009*np.sin(190*across) + .004*np.sin(451*across) + .0028*grain
    tape = (np.minimum(.020 + ragged - np.abs(across), along - left_tear)*w + .5).clip(0, 1)
    # Groups of pin-prick holes and scrape-throughs really expose transparent glass.
    wear = (gfx_field(size, (125, 100), rng)*.50 + grain*.29 + fine*.21)
    loss = np.clip((wear - .72)*8, 0, 1) + scratches * .62 + (np.abs(across) > .017) * .23 * grain
    coverage = tape * (1 - np.clip(loss, 0, 1))
    stripe_phase = (along - .65*across)/.108
    gold = (.5 + np.sin(2*np.pi*stripe_phase)*12).clip(0, 1)
    tint = (grain-.5)*23 + (fine-.5)*18 + (cloud-.5)*35 - 30*runs
    pigment = np.array([44, 41, 33]) + gold[..., None]*np.array([130, 85, 18]) + tint[..., None]
    glass = glass * (1-coverage[..., None]) + pigment * coverage[..., None]
    alpha = alpha * (1-coverage) + .975 * coverage
    rough = rough * (1-coverage) + (.43 + .23*grain + .16*wear)*coverage
    height += .88*coverage + .12*coverage*fine
    save_maps("glass", gfx_rgb(glass), np.clip(rough, 0, 1), 0., height, .76)
    Image.fromarray(gfx_rgb(alpha*255)).save(OUT / "glass_alpha.png")


def gfx_hazard_stock():
    size = (1024, 1024)
    w, h = size
    rng = np.random.default_rng(195280)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, 1-y / h
    mottling = gfx_field(size, (16, 18), rng)
    speck = gfx_field(size, (275, 285), rng)
    grit = rng.uniform(0, 1, (h,w)).astype(np.float32)
    scratches = gfx_scratches(size, rng, 1100, 48)
    grime = np.clip((gfx_field(size, (31, 25), rng) * .6 + mottling*.4 - .41) * 2.2, 0, 1)
    weather = gfx_field(size, (85, 91), rng)*.47 + speck*.34 + grit*.19
    scuffs = np.clip((weather-.69)*8, 0, 1)
    exposed = np.clip(scuffs + scratches*.84, 0, 1)
    gold = np.clip(np.sin(2*np.pi*2*(u-v))*42 + .5 + (speck-.5)*.8, 0, 1)
    toner = np.array([38, 39, 34]) + gold[..., None] * np.array([142, 89, 16])
    toner = toner + ((speck-.5)*22 + (grit-.5)*16 + (mottling-.5)*19 - grime*32)[...,None]
    steel = np.array([97, 95, 86]) + ((grit-.5)*44)[..., None]
    albedo = toner*(1-exposed[...,None]) + steel*exposed[..., None]
    rough = (.43 + .18*mottling + .19*grime)*(1-exposed) + (.27 + .22*grit)*exposed
    metallic = .06 * (1-exposed) + .82*exposed
    height = .3*speck + .13*grit + .18*gold + .32*grime - .8*exposed
    save_maps("hazard", gfx_rgb(albedo), rough, metallic, height, .70)


def gfx_stencil():
    # A real glyph outline keeps the curves clean. Cut paint bridges into closed counters.
    candidates = ("/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                  "/System/Library/Fonts/STHeiti Medium.ttc", "DejaVuSans-Bold.ttf")
    for path in candidates:
        try:
            font = ImageFont.truetype(path, 490)
            break
        except OSError:
            continue
    else:
        raise RuntimeError("C01 plaque needs Arial Bold, STHeiti Medium, or DejaVu Sans Bold")
    glyphs = []
    for ch in "B2-0":
        bounds = font.getbbox(ch)
        mask = Image.new("L", (bounds[2]-bounds[0], bounds[3]-bounds[1]))
        ImageDraw.Draw(mask).text((-bounds[0], -bounds[1]), ch, font=font, fill=255)
        gw, gh = mask.size
        cutter = ImageDraw.Draw(mask)
        if ch == "B":
            for level in (.27, .72):
                cutter.rectangle((gw*.65, gh*level - 2, gw, gh*level + 3), fill=0)
        elif ch == "0":
            for level in (.06, .94):
                cutter.rectangle((gw*.49-4, max(0, gh*level-26), gw*.49+4, min(gh, gh*level+26)), fill=0)
        glyphs.append((mask, bounds))
    ymin = min(box[1] for mask, box in glyphs)
    ymax = max(box[3] for mask, box in glyphs)
    gap = 19
    line = Image.new("L", (sum(mask.width for mask, _ in glyphs) + gap*(len(glyphs)-1), ymax-ymin))
    x = 0
    for mask, box in glyphs:
        line.paste(mask, (x, box[1]-ymin))
        x += mask.width + gap
    return line.resize((1480, 391), Image.Resampling.LANCZOS)


def gfx_plaque():
    size = (2048, 1024)
    w, h = size
    rng = np.random.default_rng(426030)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    # Visible artwork is V=.18..82. The padded margins preserve the texture aspect ratio.
    u, v = x/w, (y/h - .18)/.64
    stock = gfx_field(size, (36, 24), rng)
    rolling = gfx_field(size, (9, 600), rng)
    pit = gfx_field(size, (350, 210), rng)
    grain = rng.uniform(0, 1, (h,w)).astype(np.float32)
    scratches = gfx_scratches(size, rng, 2800, 54)
    side = np.minimum(np.abs(x - .018*w), np.abs(x - .982*w))
    top = np.minimum(np.abs(y - .202*h), np.abs(y - .798*h))
    border = np.maximum(0, np.minimum(side, top))
    inside = (u>=.018)&(u<=.982)&(v>=.034)&(v<=.966)
    rim = np.exp(-border**2/6.5)*inside
    oxide = np.clip((stock*.48 + pit*.36 + grain*.16 - .61) * 2.6, 0, 1)
    margin = np.minimum.reduce((u*3.125, (1-u)*3.125, v, 1-v)).clip(0, 1)
    oxide = np.clip(oxide + np.exp(-margin*23)*(.28 + .53*pit), 0, 1)
    halo, rust = np.zeros_like(x), np.zeros_like(x)
    for cx in (.05, .95):
        for cy in (.11, .89):
            offx, offy = (u-cx)*w, (v-cy)*h*.64
            radius = np.hypot(offx, offy)
            halo += np.exp(-((radius-20)/13)**2)*.57
            rust += np.exp(-np.abs(offx)/7.5 - np.abs(offy-22)/40)*(offy>0)
    oxide = np.clip(oxide + rust * (.45 + .40*pit), 0, 1)
    metal = (np.array([42, 43, 40]) + ((stock-.5)*18+(rolling-.5)*12 + (grain-.5)*14)[...,None]
             + rim[...,None] * np.array([42, 35, 23]) + scratches[...,None] * np.array([43, 39, 30]))
    metal = metal * (1 - .42*halo[...,None])
    metal = metal * (1-oxide[...,None]) + np.array([83, 62, 42])*oxide[...,None]
    letters = Image.new("L", size)
    line = gfx_stencil()
    letters.paste(line, ((w-line.width)//2, (h-line.height)//2))
    ink = np.asarray(letters, np.float32)/255
    chips = np.clip((.45*pit + .29*grain + .26*stock - .72)*7, 0, 1)
    pigment = ink * (1-np.clip(chips + .84*scratches, 0, 1))
    enamel = np.array([207, 199, 174]) + ((pit-.5)*12 + (grain-.5)*12 - 21*oxide)[...,None]
    albedo = metal*(1-pigment[...,None]) + enamel*pigment[...,None]
    rough = (.48 + .20*oxide + .10*stock - .15*scratches)*(1-pigment) + (.59+.10*pit)*pigment
    metallic = (.57 - .50*oxide + .21*scratches)*(1-pigment) + .035*pigment
    height = .73*pigment+.85*rim-.38*scratches-.18*oxide+.07*rolling+.10*grain
    save_maps("plaque", gfx_rgb(albedo), rough, metallic, height, .82)


def generate_graphics():
    gfx_glazing()
    gfx_hazard_stock()
    gfx_plaque()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for kind, seed in [("gunmetal", 2011), ("brushed", 2012), ("fascia", 2013)]:
        steel(kind, seed)
    glazed_tile()
    concrete()
    gasket()
    generate_graphics()

    count = 0
    for material in ("gunmetal", "brushed", "fascia", "tile", "concrete", "rubber",
                     "glass", "hazard", "plaque"):
        channels = ["albedo", "roughness", "metallic", "normal"]
        if material == "glass":
            channels.append("alpha")
        dimensions = (2048 if material in ("plaque", "fascia") else 1024, 1024)
        for channel in channels:
            path = OUT / f"{material}_{channel}.png"
            with Image.open(path) as image:
                if image.format != "PNG" or image.size != dimensions:
                    raise ValueError(f"Unexpected image format or dimensions: {path}")
                image.verify()
            count += 1
    print(f"Verified {count} C01 PNGs in {OUT}")


if __name__ == "__main__":
    main()
