"""Bake C04's punched seat, blackened cast iron and rubbed steel with Pillow/NumPy."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


OUTPUT = Path(__file__).resolve().parent / "textures" / "C04_iron_bench"
PANEL_SIZE = (2048, 1024)
TILE_SIZE = (1024, 1024)
PANEL_WIDTH_MM = 762.0
PANEL_LENGTH_MM = 1045.87


def noise(rng, size, cells_x, cells_y):
    """Seamless bicubic value noise, sampled at pixel centers."""
    grid = rng.random((cells_y, cells_x), dtype=np.float32)
    padded = Image.fromarray(np.pad(grid, 2, mode="wrap"))
    sampled = padded.resize(size, Image.Resampling.BICUBIC, box=(2, 2, cells_x + 2, cells_y + 2))
    return np.asarray(sampled)


def ramp(low, high, value):
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def mix(first, second, amount):
    return first + (second - first) * amount


def rgb(values):
    return np.array(values, dtype=np.float32)


def pigment(base, variation):
    return rgb(base) + variation[..., None]


def scratches(rng, size, count):
    """Sparse interrupted curved tool marks; periodically continue strokes over tile borders."""
    width, height = size
    plate = Image.new("L", size)
    pen = ImageDraw.Draw(plate)
    for _ in range(count):
        x, y = rng.uniform(0, size)
        length = rng.uniform(.005, .07) * width
        angle = rng.normal(0, .32) if rng.random() < .78 else rng.uniform(0, np.pi)
        dx, dy = length * np.cos(angle), length * np.sin(angle) * height / width
        bend = rng.uniform(-.08, .08)
        points = [(x, y), (x + .45 * dx - dy * bend, y + .45 * dy + dx * bend), (x + dx, y + dy)]
        level = int(rng.uniform(45, 205))
        x_offsets = [0]
        y_offsets = [0]
        if min(p[0] for p in points) < 0:
            x_offsets.append(width)
        if max(p[0] for p in points) >= width:
            x_offsets.append(-width)
        if min(p[1] for p in points) < 0:
            y_offsets.append(height)
        if max(p[1] for p in points) >= height:
            y_offsets.append(-height)
        for sx in x_offsets:
            for sy in y_offsets:
                pen.line([(round(px + sx), round(py + sy)) for px, py in points], fill=level)
    return np.asarray(plate, dtype=np.float32) / 255


def tangent_normals(height_mm, extent_mm):
    """Sobel slope in physical millimetres. Image rows increase in the -V direction."""
    def sobel(axis, pixel_mm):
        smooth_axis = 1 - axis
        smoothed = 2 * height_mm + np.roll(height_mm, 1, smooth_axis) + np.roll(height_mm, -1, smooth_axis)
        return (np.roll(smoothed, -1, axis) - np.roll(smoothed, 1, axis)) / (8 * pixel_mm)

    rows, cols = height_mm.shape
    nx = -sobel(1, extent_mm[0] / cols)
    ny = sobel(0, extent_mm[1] / rows)
    length = np.sqrt(1 + nx * nx + ny * ny)
    vectors = np.stack((nx / length, ny / length, 1 / length), axis=-1)
    return (vectors + 1) * 127.5


def to_byte(pixels):
    return np.rint(np.clip(pixels, 0, 255)).astype(np.uint8)


def write_material(prefix, color, rough, metal, height, extent_mm, opacity=None):
    albedo = to_byte(color)
    if opacity is not None:
        alpha = to_byte(255 * opacity)
        albedo = np.dstack((albedo, alpha))
    maps = {
        "albedo": albedo,
        "roughness": to_byte(255 * rough),
        "metallic": to_byte(255 * metal),
        "normal": to_byte(tangent_normals(height, extent_mm)),
    }
    if opacity is not None:
        maps["alpha"] = alpha
    for channel, pixels in maps.items():
        path = OUTPUT / f"{prefix}_{channel}.png"
        Image.fromarray(pixels).save(path, compress_level=6)
        with Image.open(path) as decoded:
            if decoded.format != "PNG" or not np.array_equal(np.asarray(decoded), pixels):
                raise ValueError(f"PNG round-trip failed: {path}")
        print(f"{path.name:20} {pixels.shape[1]} x {pixels.shape[0]}   {path.stat().st_size:,} bytes")


def punched_sheet(x, v):
    """Signed distance to a staggered, round-ended field of complete 12.6 mm punches."""
    pitch = 24.6
    row_pitch = pitch * .895
    first_row = 68.0
    row = np.rint((v - first_row) / row_pitch)
    center_v = first_row + row * row_pitch
    stagger = (row % 2) * pitch / 2
    column = np.rint((x - PANEL_WIDTH_MM / 2 - stagger) / pitch)
    center_x = PANEL_WIDTH_MM / 2 + column * pitch + stagger
    dx, dv = x - center_x, v - center_v
    radius = np.sqrt(dx * dx + dv * dv)

    # The outer seat bays crop 16 mm from each side. The front roll covers 47 mm,
    # the upper rail covers 20 mm. Keep an opaque land between cuts and hardware.
    side_center, front_center, upper_center = 32.5, 67.0, 31.0
    corner_radius = 19.0
    qx = np.maximum(abs(center_x - PANEL_WIDTH_MM / 2)
                    - (PANEL_WIDTH_MM / 2 - side_center - corner_radius), 0)
    qv = np.maximum(np.maximum(front_center + corner_radius - center_v,
                               center_v - (PANEL_LENGTH_MM - upper_center - corner_radius)), 0)
    accepted = qx * qx + qv * qv < corner_radius ** 2
    distance = np.where(accepted, radius - 6.3, 30)
    # The atlas has different millimetres/pixel in U and V. Filter across the local normal.
    aa = .5 * np.sqrt((dx * PANEL_WIDTH_MM / PANEL_SIZE[0]) ** 2
                       + (dv * PANEL_LENGTH_MM / PANEL_SIZE[1]) ** 2) / np.maximum(radius, .01)
    aa = np.maximum(aa, .1)
    return distance, ramp(-aa, aa, distance)


def bake_seat():
    rng = np.random.default_rng(4204)
    width, height = PANEL_SIZE
    x = (np.arange(width, dtype=np.float32)[None, :] + .5) * PANEL_WIDTH_MM / width
    v = (height - np.arange(height, dtype=np.float32)[:, None] - .5) * PANEL_LENGTH_MM / height
    distance, opacity = punched_sheet(x, v)
    rim = np.exp(-((distance - .95) / .86) ** 2)
    bore = 1 - ramp(-.8, 1.0, distance)

    broad = noise(rng, PANEL_SIZE, 14, 18)
    scale = noise(rng, PANEL_SIZE, 103, 140)
    fleck = noise(rng, PANEL_SIZE, 365, 448)
    grain = rng.normal(0, 1, (height, width)).astype(np.float32)
    brush = noise(rng, PANEL_SIZE, 32, 899) - .5
    groove = scratches(rng, PANEL_SIZE, 740) * ramp(.17, .6, fleck)
    side = np.minimum(x, PANEL_WIDTH_MM - x)
    end = np.minimum(v, PANEL_LENGTH_MM - v)

    # Passengers burnish the front waterfall, seat pan, and the middle of the lower back.
    contact_x = np.exp(-((x - .495 * PANEL_WIDTH_MM) / 232) ** 4)
    contact = contact_x * (.67 * np.exp(-((v - 201) / 229) ** 2)
                           + .28 * np.exp(-((v - 660) / 135) ** 2))
    lip = np.exp(-((v - 27) / 29) ** 2) * (.45 + .55 * contact_x)
    pooling = np.exp(-((v - 530) / 45) ** 2)
    corner = np.exp(-side / 56) * (.62 + 1.2 * np.exp(-end / 91) + .55 * pooling)
    scale_mix = .42 * broad + .35 * scale + .23 * fleck
    patina = ramp(.66, .89, scale_mix + .24 * corner + .065 * pooling - .17 * contact)
    # Interrupted runoff below the upper return; the protected sides keep more iron oxide.
    drip = ramp(.65, .89, noise(rng, PANEL_SIZE, 125, 9)) * ramp(430, 838, v)
    drip *= .35 + .65 * np.exp(-side / 90)
    patina = np.maximum(patina, .25 * drip * ramp(.42, .8, scale))
    rubbed = np.clip(.19 + .58 * contact + .34 * lip + .59 * rim + .22 * groove, 0, 1)
    scraped = ramp(.56, .84, .39 * scale + .4 * fleck + .21 * broad + .13 * contact)
    rubbed = np.maximum(rubbed, scraped * .8)
    dirt = ramp(.48, .92, .56 * broad + .44 * scale + .11 * pooling) * (1 - .8 * contact)

    variation = 11 * (broad - .5) + 14 * (scale - .5) + 10 * (fleck - .5) + 2.4 * grain
    oxide_metal = pigment((68, 71, 74), variation)
    bright_metal = pigment((141, 143, 144), 1.15 * variation + 13 * brush)
    color = mix(oxide_metal, bright_metal, rubbed[..., None])
    color = mix(color, rgb((49, 47, 44)), (.22 * dirt + .1 * drip)[..., None])
    oxide = pigment((84, 57, 40), 39 * (scale - .5) + 24 * (fleck - .5))
    color = mix(color, oxide, patina[..., None])
    color = mix(color, rgb((41, 39, 39)), (.87 * bore)[..., None])
    rough = .61 - .34 * rubbed + .10 * (broad - .5) + .085 * (fleck - .5) + .08 * dirt
    rough = mix(rough, .84 + .06 * (scale - .5), patina)
    metal = mix(.67 + .29 * rubbed - .13 * dirt, .055, patina)
    metal = mix(metal, .37, .75 * bore)
    relief = .078 * fleck + .026 * grain + .033 * brush - .105 * groove
    relief += patina * (.16 + .20 * fleck) + .155 * rim - 1.55 * (1 - ramp(-1.5, 1.0, distance))
    write_material("seat", color, rough, metal, relief, (PANEL_WIDTH_MM, PANEL_LENGTH_MM), opacity)


def bake_tile(prefix, seed, tile_mm):
    rng = np.random.default_rng(seed)
    width, height = TILE_SIZE
    broad = noise(rng, TILE_SIZE, 9, 11)
    medium = noise(rng, TILE_SIZE, 47, 52)
    fine = noise(rng, TILE_SIZE, 238, 209)
    grain = rng.normal(0, 1, (height, width)).astype(np.float32)
    brush = noise(rng, TILE_SIZE, 26, 711) - .5
    score = .43 * broad + .34 * medium + .23 * fine
    groove = scratches(rng, TILE_SIZE, 270) * ramp(.18, .63, fine)
    pits = ramp(.74, .98, .64 * fine + .36 * medium)
    if prefix == "iron":
        # Blackened cast skin with light chipped crowns and islands of granular red scale.
        patina = ramp(.64, .84, score)
        chipped = ramp(.70, .87, .24 * (1 - broad) + .45 * fine + .31 * medium)
        rubbed = np.maximum(.09 + .72 * chipped, .74 * groove)
        variation = 13 * (broad - .5) + 11 * (medium - .5) + 13 * (fine - .5) + 2.8 * grain
        color = mix(pigment((52, 53, 56), variation), pigment((122, 124, 124), variation), rubbed[..., None])
        rough = .64 - .26 * rubbed + .13 * (medium - .5) + .08 * (fine - .5)
        metal = .52 + .41 * rubbed
        relief = .22 * fine + .043 * grain + .095 * medium - .3 * pits - .105 * groove
    else:
        # Roll-formed tube and machined hardware keep a brighter, directionally scuffed finish.
        patina = .82 * ramp(.69, .88, score)
        rubbed = ramp(.29, .72, .49 * broad + .29 * fine + .22 * medium)
        variation = 12 * (medium - .5) + 10 * (fine - .5) + 14 * brush + 2.2 * grain
        color = mix(pigment((104, 106, 107), variation), pigment((164, 164, 162), variation),
                    (.77 * rubbed + .16 * groove)[..., None])
        rough = .46 - .18 * rubbed + .12 * (medium - .5) + .065 * brush + .13 * groove
        metal = .85 + .13 * rubbed
        relief = .075 * fine + .025 * grain + .055 * brush - .18 * pits - .08 * groove
    oxide = pigment((82, 56, 41), 27 * (medium - .5) + 28 * (fine - .5))
    color = mix(color, oxide, patina[..., None])
    rough = mix(rough, .85 + .08 * (fine - .5), patina)
    metal = mix(metal, .044 + .04 * fine, patina)
    relief += .28 * patina * (.54 + fine)
    write_material(prefix, color, rough, metal, relief, (tile_mm, tile_mm))


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    bake_seat()
    bake_tile("iron", 4293, 400)
    bake_tile("steel", 4312, 200)
