"""Deterministic, seamless PBR surfaces for the C03 track. Run with system Python."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


OUTPUT = Path(__file__).resolve().parent / "textures" / "C03_subway_track"


def clamp(value):
    return np.clip(value, 0, 1)


def ramp(value, low, high):
    t = clamp((value - low) / (high - low))
    return t * t * (3 - 2 * t)


def color(rgb, variation):
    """sRGB in byte units. Metallic and roughness are authored separately in linear units."""
    return np.float32(rgb) + variation[..., None]


def pigment(a, b, mask):
    return a + (b - a) * mask[..., None]


class Swatch:
    def __init__(self, width, height, seed):
        self.width = width
        self.height = height
        self.shape = (height, width)
        self.rng = np.random.default_rng(seed)
        self.u = (np.arange(width, dtype='f4')[None, :] + .5) / width
        self.row = (np.arange(height, dtype='f4')[:, None] + .5) / height

    def noise(self, columns, rows=None):
        """Periodic cubic noise indexed at pixel centres, including across UV borders."""
        knots = self.rng.uniform(-1, 1, (rows or columns, columns)).astype('f4')
        padded = Image.fromarray(np.pad(knots, 2, mode='wrap'))
        return np.asarray(padded.resize((self.width, self.height), Image.Resampling.BICUBIC,
                                        box=(2, 2, 2 + knots.shape[1], 2 + knots.shape[0])))

    def grit(self):
        return self.rng.normal(0, .55, self.shape).astype('f4')

    def striae(self, count, span, width, wander):
        """Short, tapering longitudinal abrasions. Lengths and widths are in UV units."""
        result = np.zeros(self.shape, dtype='f4')
        for _ in range(count):
            cx, cy = self.rng.random(2)
            length = self.rng.uniform(span * .18, span)
            radius = self.rng.uniform(width * .3, width)
            dx = np.arange(-int((radius + wander) * self.width + 2),
                           int((radius + wander) * self.width + 2) + 1)
            dy = np.arange(-int(length * self.height + 1), int(length * self.height + 1) + 1)
            axis = dy[:, None] / (length * self.height)
            wavy = (np.sin(axis * 3.1 + cx * 30) + axis) * wander * .45 * self.width
            stroke = clamp(1 - np.abs(dx[None, :] - wavy) / max(.8, radius * self.width))
            stroke *= clamp(1 - axis ** 2)
            section = np.ix_((int(cy * self.height) + dy) % self.height,
                             (int(cx * self.width) + dx) % self.width)
            result[section] = np.maximum(result[section], stroke)
        return result

    def hairlines(self, count):
        """Interrupted, branching shrinkage cracks or glaze crazing, wrapped as line art."""
        lines = Image.new('L', (self.width, self.height))
        draw = ImageDraw.Draw(lines)
        for _ in range(count):
            where = self.rng.uniform([0, 0], [self.width, self.height])
            angle = self.rng.uniform(0, 2 * np.pi)
            steps = self.rng.integers(7, 25)
            tone = int(self.rng.integers(100, 245))
            for step in range(steps):
                angle += self.rng.uniform(-.61, .61)
                end = where + self.rng.uniform(3, 11) * np.array([np.cos(angle), np.sin(angle)])
                segments = [(where, end)]
                if step == steps // 2:
                    twig = end + 8 * np.array([np.cos(angle + 1), np.sin(angle + 1)])
                    segments.append((end, twig))
                for start, finish in segments:
                    for offx in (-self.width, 0, self.width):
                        for offy in (-self.height, 0, self.height):
                            draw.line((start[0] + offx, start[1] + offy,
                                       finish[0] + offx, finish[1] + offy), fill=tone)
                where = end
        return np.asarray(lines).astype('f4') / 255


def sobel_normal(height, metres):
    # Image rows increase down, tangent +V increases up. The normal is (-dh/du,-dh/dv,1).
    def derivative(axis):
        across = 1 - axis
        smooth = (np.roll(height, 1, across) + 2 * height + np.roll(height, -1, across))
        return (np.roll(smooth, -1, axis) - np.roll(smooth, 1, axis)) / 8

    nx = -derivative(1) * height.shape[1] / metres[0]
    ny = derivative(0) * height.shape[0] / metres[1]
    nz = 1 / np.sqrt(1 + nx * nx + ny * ny)
    return np.stack((nx * nz, ny * nz, nz), axis=-1)


def write_maps(name, rgb, roughness, metallic, height, metres):
    maps = {
        'albedo': rgb,
        'roughness': clamp(roughness) * 255,
        'metallic': np.broadcast_to(clamp(metallic), height.shape) * 255,
        'normal': (sobel_normal(height, metres) + 1) * 127.5,
    }
    for kind, values in maps.items():
        pixels = np.clip(np.rint(values), 0, 255).astype('u1')
        Image.fromarray(pixels).save(OUTPUT / f'{name}_{kind}.png', compress_level=6)
    print(f'{name:12}  {height.shape[1]} x {height.shape[0]}   four PBR maps', flush=True)


def concrete():
    s = Swatch(1024, 1024, 301)
    cast = .65 * s.noise(6) + .35 * s.noise(18)
    aggregate, sand, grain = s.noise(96), s.noise(310), s.grit()
    pores = ramp(s.noise(125) + .28 * sand, .57, 1.02)
    stones = ramp(aggregate + .23 * sand, .48, .79)
    moist = ramp(s.noise(11, 4) + .35 * s.noise(38, 8), -.19, .60)
    lime = ramp(s.noise(22, 6) + .55 * s.noise(84), .60, 1.)
    cracks = s.hairlines(18) * ramp(cast + sand * .25, -.83, -.11)
    variation = 17 * cast + 9 * aggregate + 9 * sand + 6 * grain
    rgb = color([143, 137, 127], variation - 23 * moist + 20 * lime - 41 * pores - 34 * cracks)
    rgb = pigment(rgb, color([111, 112, 108], 12 * sand + 9 * grain), stones * .73)
    rough = .83 - .19 * moist - .13 * stones + .07 * sand + .04 * grain + .1 * pores
    height = (.00094 * aggregate + .00043 * sand + .00014 * grain - .0029 * pores
              - .0014 * cracks + .0006 * stones + .0017 * cast)
    write_maps('concrete', rgb, rough, 0, height, (1., 1.))


def ballast():
    s = Swatch(2048, 1024, 302)
    width_m, length_m = 2.76, 3.
    fine, dust, grain = s.noise(310, 250), s.noise(107, 111), s.grit()
    bed = (.0015 + .0010 * dust + .0005 * fine).astype('f4')
    value = (39 + 6 * dust + 8 * fine).astype('f4')
    tint = np.zeros(s.shape, dtype='f4')
    # Two sieves of crushed stone. Each stone has its own irregular clipped outline,
    # inclined fracture planes, mineral tint, and elevation. Higher fragments occlude lower.
    for count, size_lo, size_hi in ((14500, .004, .016), (6000, .012, .032), (590, .021, .038)):
        for _ in range(count):
            cx, cy = s.rng.integers([s.width, s.height])
            radius = s.rng.uniform(size_lo, size_hi)
            extent = radius * 1.14
            ix = np.arange(-np.ceil(extent * s.width / width_m),
                           np.ceil(extent * s.width / width_m) + 1, dtype='i4')
            iy = np.arange(-np.ceil(extent * s.height / length_m),
                           np.ceil(extent * s.height / length_m) + 1, dtype='i4')
            x = (ix * (width_m / s.width))[None, :]
            y = (iy * (length_m / s.height))[:, None]
            section = np.ix_((cy + iy) % s.height, (cx + ix) % s.width)
            count_faces = s.rng.integers(4, 8)
            angles = (np.arange(count_faces) + s.rng.uniform(-.23, .23, count_faces))
            angles = angles * 2 * np.pi / count_faces + s.rng.uniform(0, 2 * np.pi)
            inset = s.rng.uniform(.48, .85, count_faces) * radius
            slopes = s.rng.uniform(.72, 1.6, count_faces)
            z = np.full((len(iy), len(ix)), radius * s.rng.uniform(.2, .52))
            z += x * s.rng.uniform(-.32, .32) + y * s.rng.uniform(-.32, .32)
            border = np.full_like(z, radius)
            for angle, offset, slope in zip(angles, inset, slopes):
                plane = offset - np.cos(angle) * x - np.sin(angle) * y
                border = np.minimum(border, plane)
                z = np.minimum(z, plane * slope)
            z += radius * s.rng.uniform(.14, .33)
            visible = (border > 0) & (z > bed[section])
            bed[section] = np.where(visible, z, bed[section])
            stone_value = np.clip(s.rng.normal(68, 16), 36, 119)
            value[section] = np.where(visible, stone_value, value[section])
            tint[section] = np.where(visible, s.rng.uniform(-4., 4.), tint[section])

    ridge = ramp(dust + .45 * fine + .24 * grain, .66, 1.17)
    oil_axis = .5 + .037 * s.noise(1, 5) + .014 * s.noise(1, 13)
    oil_dist = np.abs(s.u - oil_axis) + .035 * s.noise(31, 14)
    film = (1 - ramp(oil_dist, .025, .16)) * (.45 + .55 * ramp(dust + s.noise(7), -.9, .6))
    rgb = color([0, 1, 3], (value + 7 * dust + 6 * fine + 5 * grain + 20 * ridge) * (1 - .36 * film))
    rgb[..., 0] += tint
    rgb[..., 2] -= tint
    rough = .83 + .085 * fine + .045 * grain - .10 * ridge - .52 * film
    height = bed + .00088 * fine + .00033 * grain + .00065 * ridge
    write_maps('ballast', rgb, rough, 0, height, (width_m, length_m))


def basalt():
    # A rotating mesh chip needs to show a single fracture, independently of the bed below.
    s = Swatch(1024, 1024, 303)
    crystal, fines, grain = s.noise(35), s.noise(195), s.grit()
    vein = ramp(1 - np.abs(s.noise(12) + .14 * crystal), .92, .99)
    mica = ramp(fines + .37 * grain + .26 * crystal, .69, 1.14)
    rgb = color([70, 71, 74], 14 * crystal + 9 * fines + 5 * grain + 34 * mica + 10 * vein)
    rough = .80 - .22 * mica - .08 * vein + .06 * fines
    height = .00035 * crystal + .00012 * fines + .00006 * grain + .00011 * mica
    write_maps('basalt', rgb, rough, 0, height, (.18, .18))


def drain():
    s = Swatch(1024, 1024, 304)
    var, glaze, grain = s.noise(8, 19), s.noise(57, 163), s.grit()
    # Four tile ends per 1.20 m. Grout lies below a slightly rounded, chipped glaze lip.
    course = s.row * 4
    wobble = .0029 * s.noise(9, 21) + .0010 * grain
    joint_dist = np.abs((course + .5 + wobble) % 1 - .5) * .30
    tessera = ramp(joint_dist, .0013, .0042)
    salting = ramp(s.noise(17, 38) + .5 * glaze, .40, 1.)
    lip = (1 - ramp(joint_dist, .0035, .010)) * tessera
    weather = .7 * lip * salting + .19 * salting
    cracks = s.hairlines(19) * (.3 + .55 * salting) * tessera
    patina = s.noise(31, 3) * .5 + .5
    tile = color([34, 62, 62], 10 * var + 5 * glaze + 2 * grain - 6 * patina)
    tile = pigment(tile, color([128, 133, 119], 6 * grain), weather)
    rgb = pigment(color([71, 68, 61], 13 * grain + 8 * glaze), tile, tessera)
    rgb -= cracks[..., None] * 20
    rough = (.82 + .06 * grain) * (1 - tessera) + (.19 + .09 * var + .37 * weather
                                                    + .07 * patina + .04 * glaze) * tessera
    height = (.0020 * tessera + .00063 * ramp(joint_dist, .001, .009)
              + .00015 * var + .000055 * glaze - .00016 * cracks + (1 - tessera) * .00027 * grain)
    write_maps('drain', rgb, rough, 0, height, (.20, 1.20))


def rail_oxide():
    s = Swatch(1024, 1024, 305)
    roll, crust, grain = s.noise(7, 17), s.noise(90, 127), s.grit()
    mill_lines = s.noise(165, 5)
    oxidation = ramp(.66 * s.noise(15, 26) + .40 * crust + .29 * roll, -.28, .45)
    scale = ramp(s.noise(49, 83) + .38 * crust + .18 * grain, .26, .89)
    red = ramp(crust + .55 * s.noise(23, 38), .26, 1.) * oxidation
    raw = color([76, 73, 71], 10 * roll + 10 * mill_lines + 4 * grain)
    oxide = color([78, 59, 48], 9 * roll + 11 * crust + 7 * grain)
    rgb = pigment(raw, oxide, oxidation)
    rgb += red[..., None] * np.float32([22, 9, -2])
    rgb -= scale[..., None] * 14
    rough = .44 + .34 * oxidation + .07 * scale + .05 * crust
    metal = .85 - .79 * oxidation - .09 * scale
    height = .00035 * oxidation + .00029 * scale + .00009 * mill_lines + .00006 * grain
    write_maps('rail_oxide', rgb, rough, metal, height, (.25, .90))


def rail_crown():
    s = Swatch(1024, 1024, 306)
    roll, abrasion, grain = s.noise(8, 6), s.noise(330, 11), s.grit()
    score = s.striae(102, .19, .0018, .0023)
    burnish = 1 - ramp(np.abs(s.u - .50) + .09 * s.noise(4, 5), .24, .49)
    rgb = color([180, 181, 183], 12 * burnish + 9 * roll + 7 * abrasion - 15 * score + 2 * grain)
    rough = .255 - .043 * burnish + .035 * abrasion + .017 * roll + .067 * score
    metal = .947 + .009 * burnish + .009 * abrasion - .025 * score
    height = .000014 * abrasion - .000031 * score + .0000030 * grain
    write_maps('rail_crown', rgb, rough, metal, height, (.070, 1.))


def shroud():
    s = Swatch(1024, 1024, 307)
    blot, rub, grit = s.noise(5, 56), s.noise(43, 231), s.grit()
    longitudinal = s.noise(138, 13)
    # Occasional narrow black witness bands, with chipped gelcoat concentrated at the lips.
    edge = 1 - ramp(np.minimum(s.u, 1 - s.u), .012, .22)
    wear_field = (.65 * s.noise(5, 51) + .38 * s.noise(12, 116) + .2 * rub
                  + .11 * grit + .41 * edge)
    chips = ramp(wear_field, .55, .67)
    rim = ramp(wear_field, .48, .56) - chips
    skew = np.sin(2 * np.pi * s.u)
    d1 = np.abs(s.row - .21 + .0015 * skew + .00055 * rub)
    d2 = np.abs(s.row - .76 - .0010 * skew + .00045 * rub)
    bands = np.maximum(1 - ramp(d1, .012, .013), 1 - ramp(d2, .006, .007))
    stain = ramp(s.noise(9, 27) + .45 * rub, -.12, .87)
    scratches = s.striae(55, .036, .0028, .008)
    paint = color([187, 148, 65], 10 * blot + 6 * rub + 3 * grit - 16 * stain)
    paint = pigment(paint, color([48, 47, 41], 8 * rub + 4 * grit), bands * (1 - .48 * chips))
    rgb = pigment(paint, color([124, 108, 80], 7 * rub + 6 * longitudinal), clamp(rim + .5 * scratches))
    rgb = pigment(rgb, color([64, 61, 54], 10 * rub + 9 * longitudinal + 4 * grit), chips)
    rough = .43 + .08 * stain + .04 * rub + .27 * chips + .14 * rim + .08 * scratches
    height = (.000053 * rub + .000015 * grit - .00039 * chips - .00020 * rim
              - .00010 * scratches + longitudinal * (.000014 + .000040 * chips))
    write_maps('shroud', rgb, rough, 0, height, (.155, 3.))


def hardware():
    s = Swatch(1024, 1024, 308)
    scale, grain, flecks = s.noise(41), s.grit(), s.noise(173)
    rust = ramp(.69 * s.noise(10) + .47 * scale + .22 * flecks, -.24, .64)
    rub = s.striae(80, .081, .0021, .006)
    # A local, reusable seat-plate UV swatch. Rings include rust migration and oily bolt seats.
    ring = np.zeros(s.shape, dtype='f4')
    for cx, cy in ((.20, .5), (.80, .5)):
        r = np.hypot((s.u - cx) * .32, (s.row - cy) * .16) + .0012 * scale
        ring += np.exp(-((r - .019) / .0052) ** 2)
    ring = clamp(ring)
    body = color([76, 73, 68], 11 * scale + 7 * flecks + 4 * grain)
    red = color([77, 56, 45], 10 * scale + 6 * flecks)
    rgb = pigment(body, red, rust)
    rgb = pigment(rgb, color([44, 38, 32], 6 * scale), ring * .62)
    rgb += rub[..., None] * 21
    rough = .45 + .31 * rust + .075 * scale - .19 * rub - .21 * ring
    metal = .87 - .74 * rust + .10 * rub - .13 * ring
    height = .00016 * scale + .00010 * flecks + .000046 * grain - .00012 * rub
    write_maps('hardware', rgb, rough, metal, height, (.32, .16))


def insulator():
    s = Swatch(1024, 1024, 309)
    sand, speck, grain = s.noise(30), s.noise(157), s.grit()
    wet = ramp(s.noise(23, 5) + .28 * s.noise(11, 23), -.40, .56)
    soot = ramp(s.noise(7, 13) + .47 * sand, -.07, .83)
    blisters = ramp(sand + .52 * speck, .62, 1.11)
    glaze = color([68, 48, 38], 7 * sand + 3 * speck + 2 * grain - 10 * soot)
    rgb = pigment(glaze, color([109, 82, 61], 7 * speck), blisters * .62)
    rough = .30 - .13 * wet + .15 * soot + .17 * blisters + .035 * speck
    height = .00018 * sand + .000035 * speck - .00017 * blisters
    write_maps('insulator', rgb, rough, 0, height, (.28, .28))


if __name__ == '__main__':
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for generate in (concrete, ballast, basalt, drain, rail_oxide, rail_crown, shroud, hardware, insulator):
        generate()
