"""Bake the C08 portal's seamless material swatches and front-facing enamel sign.

Run with system Python, NumPy, and Pillow. The three RGB images per material are
sRGB albedo, linear ORM (R=1, G=roughness, B=metallic), and OpenGL tangent normal.
The frosted diffuser has an additional sRGB emission map.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


OUTPUT = Path(__file__).resolve().parent / "textures" / "C08_tunnel_portal_arch"
HEITI = Path("/System/Library/Fonts/STHeiti Medium.ttc")
TAU = 2 * np.pi


def fade(field, low, high):
    t = np.clip((field - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def pigment(rgb, lightness):
    return np.array(rgb, dtype=np.float32) + lightness[..., None]


def glaze(base, coating, mask):
    return base + (coating - base) * mask[..., None]


class Swatch:
    def __init__(self, side, seed):
        self.side = side
        self.rng = np.random.default_rng(seed)
        axis = (np.arange(side, dtype=np.float32) + .5) / side
        self.u, self.down = np.meshgrid(axis, axis)
        self.grit = self.rng.standard_normal((side, side), dtype=np.float32)

    def cloud(self, columns, rows=None):
        """Periodic bicubic noise, measured in lattice cells per texture repeat."""
        rows = rows or columns
        field = self.rng.standard_normal((rows, columns), dtype=np.float32)
        lattice = Image.fromarray(np.pad(field, 2, mode="wrap"))
        sampled = np.array(lattice.resize(
            (self.side, self.side), Image.Resampling.BICUBIC,
            box=(2, 2, 2 + columns, 2 + rows),
        ))
        return (sampled - sampled.mean()) / max(sampled.std(), .001)

    def veins(self, count, max_length, branching):
        """Bent hairlines in repeating UV space. Length is a fraction of the swatch."""
        mask = Image.new("L", (self.side, self.side))
        pen = ImageDraw.Draw(mask)

        def draw_line(points, opacity):
            pixels = np.array(points) * self.side
            for dx in (-self.side, 0, self.side):
                for dy in (-self.side, 0, self.side):
                    pen.line([tuple(point) for point in pixels + (dx, dy)], fill=opacity)

        def walk(start, direction, step, count, turn):
            points = [start]
            for _ in range(count):
                direction += self.rng.normal(0, turn)
                start = start + step * np.array((np.cos(direction), np.sin(direction)))
                points.append(start)
            return points, direction

        for _ in range(count):
            direction = self.rng.uniform(0, TAU)
            step = self.rng.uniform(.13, 1.0) * max_length / 9
            points, heading = walk(self.rng.random(2), direction, step, 9,
                                   .34 if branching else .065)
            opacity = int(self.rng.integers(70, 230))
            draw_line(points, opacity)
            if branching:
                twig, _ = walk(points[4], heading + self.rng.choice((-1, 1)) * .9,
                               .65 * step, 5, .28)
                draw_line(twig, opacity // 2)
        return np.asarray(mask, dtype=np.float32) / 255

    def crystals(self, count):
        """Periodic jittered Voronoi facets, their edge distance and growth lamellae."""
        n = count
        jx, jy, tone, angle = self.rng.random((4, n, n), dtype=np.float32)
        x, y = self.u * n, self.down * n
        ix, iy = x.astype(np.int32), y.astype(np.int32)
        first = np.full_like(x, 99)
        second = first.copy()
        value = np.zeros_like(x)
        grain = np.zeros_like(x)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                cx, cy = (ix + dx) % n, (iy + dy) % n
                px = (ix + dx - x + .15 + .7 * jx[cy, cx]).astype(np.float32)
                py = (iy + dy - y + .15 + .7 * jy[cy, cx]).astype(np.float32)
                dist = px * px + py * py
                wins = dist < first
                second = np.where(wins, first, np.minimum(dist, second))
                first = np.minimum(first, dist)
                direction = angle[cy, cx] * TAU
                fan = np.cos(34 * (np.cos(direction) * px + np.sin(direction) * py))
                value = np.where(wins, tone[cy, cx], value)
                grain = np.where(wins, fan, grain)
        return value, np.sqrt(second) - np.sqrt(first), grain

    def write(self, key, color, roughness, metal, height, emission=None):
        # Convert height differences into a +V-up tangent normal. PNG rows run down.
        sx = (np.roll(height, 1, 1) - np.roll(height, -1, 1)) * .5
        sy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * .5
        normals = np.stack((sx, sy, np.ones_like(sx)), axis=-1)
        normals /= np.linalg.norm(normals, axis=2, keepdims=True)
        one = np.ones((self.side, self.side), dtype=np.float32)
        orm = np.stack((one, roughness * one, metal * one), axis=-1)
        maps = {"albedo": color, "orm": 255 * orm, "normal": (normals + 1) * 127.5}
        if emission is not None:
            maps["emission"] = emission
        for channel, layer in maps.items():
            assert np.isfinite(layer).all(), (key, channel)
            encoded = np.clip(np.rint(layer), 0, 255).astype(np.uint8)
            path = OUTPUT / f"{key}_{channel}.png"
            Image.fromarray(encoded).save(path, compress_level=6)
            with Image.open(path) as decoded:
                assert decoded.size == (self.side, self.side) and decoded.mode == "RGB", path
                assert np.array_equal(encoded, np.asarray(decoded)), path
        print(f"{key:10} {self.side} x {self.side}   verified {', '.join(maps)}", flush=True)


def runoff(s):
    """Iron leachate: concentrated bleeds with wandering, tapering oxide trails."""
    stain = np.zeros_like(s.u)
    for _ in range(28):
        x, y = s.rng.random(2)
        reach = s.rng.uniform(.055, .33)
        width = s.rng.uniform(.0009, .0042)
        phase = s.rng.uniform(0, TAU)
        t = ((s.down - y) % 1) / reach
        wander = (.0016 * np.sin(phase + t * 7) + .0028 * np.sin(phase - t * 2))
        dx = ((s.u - x - wander + .5) % 1) - .5
        radius = width * (1.35 - .82 * np.minimum(t, 1))
        cross = np.exp(-.5 * (dx / radius) ** 2)
        feather = np.exp(-.065 * (dx / radius) ** 2)
        along = fade(t, 0, .045) * (1 - fade(t, .08, 1.0))
        stain += (.7 * cross + .3 * feather) * along
    return np.clip(stain, 0, 1)


def shield_concrete():
    s = Swatch(1536, 8208)
    pour, fines, sand = s.cloud(6), s.cloud(39), s.cloud(284)
    slurry = .62 * s.cloud(12, 3) + .33 * s.cloud(17) + .17 * fines
    water = fade(slurry + .3 * s.cloud(57, 6), -.08, 1.45)
    salt_front = slurry + .12 * sand + .08 * s.grit
    salt = (.50 * fade(salt_front, .42, .74) * (1 - fade(salt_front, .85, 1.08))
            + .31 * fade(-slurry + .38 * fines, .55, 1.4))
    pores = fade(s.cloud(150) + .28 * sand + .14 * s.grit, 1.18, 1.87)
    pinholes = fade(s.cloud(430) + .25 * s.grit, 1.52, 2.25)
    # Exposed cut stone only shows where the smooth cement skin has eroded.
    stone, border, _ = s.crystals(144)
    exposed = fade(.61 * fines - .38 * pour + .16 * sand, .32, 1.27)
    grit_faces = fade(border + .08 * sand, .11, .31) * exposed
    hairlines = s.veins(26, .19, True)
    rust = runoff(s) * np.clip(.84 + .12 * fines + .09 * sand, .3, 1)
    wipe = s.cloud(233, 12)
    color = pigment((149, 146, 138), 7.0 * pour + 4.5 * fines + 3.1 * sand + 2.9 * s.grit)
    color = glaze(color, pigment((93, 96, 92), 4.5 * fines + 3 * sand), .48 * water)
    color = glaze(color, pigment((181, 176, 160), 8 * sand), salt)
    color += ((stone - .46) * 58 * grit_faces + 1.2 * wipe - 26 * pores
              - 22 * pinholes - 21 * hairlines)[..., None]
    color = glaze(color, pigment((119, 70, 41), 7 * fines + 5 * sand), .79 * rust)
    rough = .83 - .19 * water + .038 * fines + .07 * salt + .055 * pores
    height = (.48 * fines + .30 * sand + .15 * s.grit + .22 * wipe + .7 * grit_faces
              + .36 * salt - 3.3 * pores - 1.7 * pinholes - 1.25 * hairlines)
    s.write("concrete", color, rough, 0, height)


def throat_glaze():
    s = Swatch(1024, 8209)
    cloud, stipple, grit = s.cloud(7), s.cloud(112), s.cloud(279)
    ceramic, border, _ = s.crystals(24)
    # Sparse connected craze networks under the glaze, never a painted tile seam.
    crazing = (1 - fade(np.abs(border + .045 * stipple), .009, .077))
    crazing *= fade(.65 * cloud + .5 * s.cloud(15), .12, 1.31)
    worn = fade(.64 * stipple + .45 * cloud + .53 * grit, 1.66, 2.4)
    chalk = fade(.61 * s.cloud(29, 6) + .31 * grit + .24 * stipple, .83, 1.61)
    color = pigment((43, 68, 68), 3.8 * cloud + 1.65 * stipple + .75 * s.grit)
    color = glaze(color, pigment((116, 106, 85), 4.4 * grit), .74 * worn)
    color = glaze(color, pigment((114, 119, 105), 4 * stipple), .33 * chalk)
    color -= (11 * crazing)[..., None]
    rough = .245 + .035 * cloud + .03 * stipple + .32 * worn + .20 * chalk + .14 * crazing
    height = .33 * stipple + .13 * grit + .10 * ceramic - .8 * crazing - 1.65 * worn
    s.write("tile", color, rough, 0, height)


def cast_iron():
    s = Swatch(1024, 8210)
    scale, fleck, sand = s.cloud(11), s.cloud(49), s.cloud(189)
    oxide = fade(.63 * scale + .45 * fleck + .28 * sand + .13 * s.grit, .39, 1.25)
    polish = fade(-.62 * scale + .3 * s.cloud(75, 6), .21, 1.42) * (1 - oxide)
    hollow = fade(sand + .3 * s.grit + .35 * oxide, 1.35, 2.32)
    stroke = s.veins(138, .096, False)
    color = pigment((58, 59, 56), 3.5 * scale + 2.8 * fleck + 1.5 * s.grit)
    color = glaze(color, pigment((103, 69, 48), 7 * fleck + 4 * sand), oxide)
    color += (20 * polish + 27 * stroke * (1 - oxide) - 14 * hollow)[..., None]
    rough = .56 + .28 * oxide - .21 * polish + .04 * sand + .06 * hollow - .15 * stroke
    metal = .79 - .76 * oxide + .12 * polish + .07 * stroke
    height = .64 * fleck + .29 * sand + .1 * s.grit + 1.35 * oxide - 2 * hollow - 1.7 * stroke
    s.write("iron", color, rough, metal, height)


def galvanized_steel():
    s = Swatch(1024, 8211)
    facet, border, fan = s.crystals(62)
    mist, salt, grit = s.cloud(7), s.cloud(71), s.cloud(180)
    tarnish = fade(.64 * mist + .37 * salt + .19 * grit, -.08, 1.32)
    chalk = fade(.46 * mist + .57 * salt + .36 * grit, 1.06, 1.76)
    scar = s.veins(100, .16, False)
    crystal = (facet - .5) * (1 - .6 * tarnish)
    color = pigment((140, 145, 143), 29 * crystal + 2.0 * fan + 2.4 * grit + 1.3 * s.grit)
    color = glaze(color, pigment((83, 85, 80), 4.2 * salt), .65 * tarnish)
    color = glaze(color, pigment((177, 173, 153), 4 * grit), .61 * chalk)
    color += (26 * scar)[..., None]
    rough = .37 + .15 * crystal + .25 * tarnish + .19 * chalk - .19 * scar + .025 * grit
    metal = .94 - .20 * tarnish - .54 * chalk + .04 * scar
    height = .32 * crystal + .15 * fan + .19 * salt + .1 * grit + .4 * chalk - 1.5 * scar
    height -= .22 * (1 - fade(border, 0, .09))
    s.write("zinc", color, rough, metal, height)


def braided_jacket():
    s = Swatch(512, 8212)
    # Two opposed helical carriers, with alternate crossings on top. At the band
    # edges the yarn height goes to zero before the over/under index changes.
    a, b = 12 * s.u + 7 * s.down, 12 * s.u - 7 * s.down
    ia, ib = np.floor(a + .5), np.floor(b + .5)
    da, db = a - ia, b - ib
    yarn_a = 1 - fade(abs(da), .20, .46)
    yarn_b = 1 - fade(abs(db), .20, .46)
    # Sinking each continuous yarn towards the next crossover keeps the yarns
    # round between crossings, including across the top/bottom texture seam.
    relief_a = yarn_a * (2.2 + 1.0 * np.cos(np.pi * (ia + b)))
    relief_b = yarn_b * (2.2 - 1.0 * np.cos(np.pi * (ib + a)))
    crown = np.maximum(relief_a, relief_b)
    ribs_a, ribs_b = np.cos(TAU * 4 * da), np.cos(TAU * 4 * db)
    top_a = fade(relief_a - relief_b, -.15, .15)
    ribs = (top_a * ribs_a * yarn_a + (1 - top_a) * ribs_b * yarn_b)
    dust = fade(.8 * s.cloud(8, 5) + .35 * s.cloud(54), .2, 1.45)
    color = pigment((22, 24, 24), 3.6 * crown + 2.0 * ribs + 1.3 * s.grit)
    color = glaze(color, pigment((70, 64, 56), 2.8 * s.grit), dust * (.31 - .042 * crown))
    rough = .56 - .04 * crown + .04 * ribs + .17 * dust + .018 * s.grit
    height = crown + .34 * ribs + .06 * s.grit
    s.write("cable", color, rough, 0, height)


def type_mask(side, text, width, height, center_y, stroke):
    """Draw the plate's condensed enamel lettering to an explicit cap-height box."""
    font = ImageFont.truetype(str(HEITI) if HEITI.is_file() else "DejaVuSans-Bold.ttf", 500)
    l, t, r, b = font.getbbox(text, stroke_width=stroke)
    glyphs = Image.new("L", (r - l, b - t))
    ImageDraw.Draw(glyphs).text((-l, -t), text, font=font, fill=255, stroke_width=stroke)
    fitted = glyphs.resize((round(width * side), round(height * side)), Image.Resampling.LANCZOS)
    canvas = Image.new("L", (side, side))
    canvas.paste(fitted, ((side - fitted.width) // 2, round(center_y * side - fitted.height / 2)))
    return np.asarray(canvas, dtype=np.float32) / 255


def speed_plate():
    s = Swatch(1024, 8213)
    radius = np.hypot(s.u - .5, s.down - .5) * 2
    enamel, chip, grit = s.cloud(9), s.cloud(56), s.cloud(245)
    rim = fade(radius, .743, .751)
    outer_bite = fade(radius + .015 * chip + .007 * grit, .945, .973)
    oxide = fade(.55 * chip + .43 * enamel + .30 * grit, .52, 1.30)
    pits = fade(grit + .33 * s.grit, 1.40, 2.25)
    edge_rust = outer_bite * (.46 + .54 * oxide)
    bleed = runoff(s)
    nick = s.veins(79, .17, False)
    worn = fade(.54 * chip + .51 * grit + .23 * s.grit + .45 * enamel,
                1.26 - .5 * rim, 2.17 - .5 * rim)
    red = pigment((117, 54, 40), 6 * enamel + 5 * chip + 2.6 * grit)
    ivory = pigment((204, 194, 169), 5 * enamel + 3.4 * chip + 1.9 * s.grit)
    color = glaze(ivory, red, rim)
    number = type_mask(s.side, "15", .429, .410, .422, 18)
    unit = type_mask(s.side, "km/h", .399, .127, .710, 8)
    ink = np.maximum(number, unit)
    color = glaze(color, pigment((35, 34, 28), 2.5 * enamel + 1.6 * grit), ink)
    color = glaze(color, pigment((111, 76, 52), 3.5 * grit + 4 * chip), .43 * bleed)
    patina = np.maximum(edge_rust, worn)
    color = glaze(color, pigment((92, 55, 39), 10 * chip + 8 * grit), patina)
    exposed = fade(-chip - .56 * grit, .76, 1.85) * edge_rust
    color += (26 * exposed - 13 * pits + nick * (17 - 28 * (1 - ink)))[..., None]
    rough = .40 + .04 * enamel + .045 * chip + .37 * patina + .12 * bleed + .06 * pits
    metal = .04 + .57 * exposed + .17 * nick * patina
    height = .26 * chip + .12 * grit + .14 * ink - 1.65 * patina - .9 * nick - .7 * pits
    s.write("sign", color, rough, metal, height)


def diffuser():
    s = Swatch(512, 8214)
    cloudy, dimple, etch = s.cloud(9), s.cloud(78), s.cloud(175)
    # Shallow longitudinal ribs in pressed opal glass, etched on the inside.
    flute = (.5 + .5 * np.cos(TAU * 16 * s.u)) ** 2
    milk = .45 * cloudy + .37 * dimple + .18 * etch
    density = fade(milk, -.72, 1.25)
    color = pigment((214, 206, 184), 7 * milk + 4 * flute + 1.4 * s.grit)
    rough = .44 + .14 * density - .04 * flute + .04 * dimple
    height = .44 * dimple + .16 * etch + .065 * s.grit + 1.1 * flute
    emission = pigment((251, 228, 188), -9 * density + 2.1 * cloudy + 1.2 * flute)
    s.write("lens", color, rough, 0, height, emission)


if __name__ == "__main__":
    OUTPUT.mkdir(exist_ok=True, parents=True)
    for bake in (shield_concrete, throat_glaze, cast_iron, galvanized_steel,
                 braided_jacket, speed_plate, diffuser):
        bake()
