#!/usr/bin/env python3
"""Pack the Station Zero artist sources and combat effect cells on their native pixel grid."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "godot/assets/pixel_2d"
SOURCES = ROOT / "design/pixel_2d/sources"
TITANIUM = ("#131d26", "#26333d", "#42515f", "#6b8288", "#b0beb6")
IVORY = ("#4c5669", "#8792a2", "#c4ccd0", "#ebebe1", "#fff4d5")
BRONZE = ("#3e2c30", "#705038", "#a87943", "#d4a550", "#ffdf88")
ORANGE = ("#622f29", "#a34a2b", "#ea8228", "#ffae44", "#ffdfa1")
CYAN = ("#133445", "#216b79", "#3abec9", "#54f4ff", "#b8ffff")
CRIMSON = ("#411c30", "#842335", "#d73343", "#ff464c", "#ffad75")
WET = ("#111820", "#17272f", "#223c44", "#345660", "#598383")


# Shared by the optional station scenery baker.
GLYPHS = {'B': ('.....', '.....', '.....', '.....', '.....', '.....', '.....'),
 '2': ('.....', '.....', '.....', '....#', '.....', '.....', '.....'),
 '零': ('..........##', '............', '............', '............', '............', '............',
       '............', '............', '............', '............', '............', '............'),
 '号': ('##..........', '###...#.....', '......#..#..', '............', '............', '............',
       '............', '............', '............', '............', '............', '............'),
 '站': ('............', '............', '............', '............', '.......#.#..', '............',
       '............', '............', '............', '............', '............', '............'),
 '台': ('............', '............', '##..........', '............', '............', '##..........',
       '.####.......', '.....##.#...', '.........#..', '............', '............', '............')}


class Canvas:
    """Paint albedo, local surface relief and optional emission in the same draw order."""

    def __init__(self, width, height):
        self.albedo = Image.new("RGBA", (width, height))
        self.height = Image.new("L", (width, height))
        self.emission = Image.new("RGBA", (width, height))
        self._albedo = ImageDraw.Draw(self.albedo)
        self._height = ImageDraw.Draw(self.height)
        self._emission = ImageDraw.Draw(self.emission)

    def _paint(self, method, xy, color, height, glow, **kwargs):
        getattr(self._albedo, method)(xy, fill=color, **kwargs)
        getattr(self._height, method)(xy, fill=height, **kwargs)
        getattr(self._emission, method)(xy, fill=glow or (0, 0, 0, 0), **kwargs)

    def poly(self, points, color, height=88, glow=None):
        self._paint("polygon", points, color, height, glow)

    def rect(self, box, color, height=88, glow=None):
        self._paint("rectangle", box, color, height, glow)

    def line(self, points, color, height=88, glow=None, width=1):
        self._paint("line", points, color, height, glow, width=width)

    def dot(self, x, y, color, height=88, glow=None):
        self._paint("point", (x, y), color, height, glow)


def normal_map(height, continuous_edges=False):
    """Sobel on per-cell relief with OpenGL +Y up and neutral transparent texels."""
    relief = np.asarray(height, dtype=np.float32)
    padded = np.pad(relief, 1, mode="edge" if continuous_edges else "constant")
    tl, top, tr = padded[:-2, :-2], padded[:-2, 1:-1], padded[:-2, 2:]
    left, right = padded[1:-1, :-2], padded[1:-1, 2:]
    bl, bottom, br = padded[2:, :-2], padded[2:, 1:-1], padded[2:, 2:]
    dx = (tr + 2 * right + br) - (tl + 2 * left + bl)
    dy = (bl + 2 * bottom + br) - (tl + 2 * top + tr)
    vector = np.stack((-dx, dy, np.full_like(dx, 410)), axis=-1)
    vector /= np.linalg.norm(vector, axis=-1, keepdims=True)
    rgb = np.rint((vector + 1) * 127.5).astype(np.uint8)
    rgb[relief == 0] = (128, 128, 255)
    return Image.fromarray(rgb)


def texture_atlas(cells, columns, rows, continuous_edges=False):
    """Build normals per cell before packing, so neighboring frames never light one another."""
    width, height = cells[0].albedo.size
    size = (width * columns, height * rows)
    layers = (Image.new("RGBA", size), Image.new("RGB", size, (128, 128, 255)), Image.new("RGBA", size))
    for index, cell in enumerate(cells):
        xy = (index % columns * width, index // columns * height)
        for output, source in zip(layers, (cell.albedo, normal_map(cell.height, continuous_edges), cell.emission)):
            output.paste(source, xy)
    return layers


VFX_ROWS = (
    ("xiaolian_slash_0", "xiaolian_slash_1", "xiaolian_slash_2", "lujin_slash_0", "lujin_slash_1", "lujin_slash_2"),
    ("shear_cleave_0", "shear_cleave_1", "shear_cleave_2", "parry_starburst", "puddle_ripple", "spirit_motes"),
)


def vfx_cell(index):
    c = Canvas(32, 32)
    if index < 9:
        family, frame = divmod(index, 3)
        p = (CYAN, ORANGE, CRIMSON)[family]
        if frame == 0:
            outer = [(5, 26), (9, 16), (15, 10), (23, 6), (29, 5), (20, 11), (15, 17), (11, 24)]
            bright = [(6, 25), (10, 17), (16, 11), (23, 7), (27, 6)]
        elif frame == 1:
            outer = [(2, 25), (6, 16), (12, 9), (20, 5), (28, 3), (30, 5), (23, 9), (18, 14), (12, 17), (8, 23)]
            bright = [(3, 24), (7, 16), (13, 10), (21, 6), (28, 4)]
        else:
            outer = [(3, 23), (7, 17), (14, 13), (19, 10), (30, 7), (23, 11), (19, 13), (14, 16), (11, 16)]
            bright = [(5, 22), (8, 17), (15, 14), (21, 11), (26, 9)]
        if family == 1:
            outer = [(x, y + x // 7) for x, y in outer]
            bright = [(x, y + x // 7) for x, y in bright]
        elif family == 2:
            outer = [(31 - x, y + (31 - x) // 9) for x, y in outer]
            bright = [(31 - x, y + (31 - x) // 9) for x, y in bright]
            c.line([(14, 25), (19, 19), (23, 15), (30, 12)], p[1], 89, p[1], width=2)
        c.poly(outer, p[1], 105, p[1])
        c.line(bright, p[2], 137, p[2], width=3 if frame == 1 else 2)
        c.line(bright, p[3], 157, p[3])
        c.line(bright[1:4], p[4], 164, p[4])
        for x, y in ((8, 26 - frame), (18, 5 + frame * 2), (24, 12 - frame), (28, 15 + frame)):
            color = BRONZE[4] if family == 0 else p[3]
            c.dot(x, y, color, 130, color)
        if family == 0:
            c.line([(12, 22), (16, 18), (20, 16)], BRONZE[3], 132, BRONZE[3])
    elif index == 9:
        c.poly([(15, 2), (18, 12), (25, 7), (22, 14), (30, 16), (21, 18), (25, 25), (18, 22), (15, 30), (13, 22), (5, 25), (10, 18), (2, 16), (11, 14), (6, 8), (13, 12)], BRONZE[1], 100, BRONZE[1])
        c.poly([(15, 5), (17, 14), (27, 16), (17, 18), (15, 27), (13, 18), (5, 16), (13, 14)], BRONZE[3], 153, BRONZE[3])
        c.poly([(15, 11), (16, 15), (21, 16), (16, 17), (15, 21), (14, 17), (10, 16), (14, 15)], IVORY[4], 167, IVORY[4])
        for x, y in ((6, 6), (25, 5), (8, 27), (28, 22)):
            c.dot(x, y, CYAN[3], 129, CYAN[3])
    elif index == 10:
        c.line([(2, 17), (4, 12), (8, 10), (14, 9), (23, 10), (27, 12), (29, 16), (28, 19), (24, 22), (15, 24), (8, 22), (4, 20), (2, 17)], WET[3], 97)
        c.line([(4, 13), (8, 11), (15, 10), (20, 11)], WET[4], 110)
        c.line([(8, 17), (11, 14), (17, 13), (23, 15), (23, 18), (18, 20), (12, 19)], CYAN[1], 104)
        c.line([(8, 21), (12, 22), (16, 22)], WET[4], 104)
        c.dot(8, 11, TITANIUM[4], 114)
        c.dot(25, 19, WET[4], 106)
    else:
        for x, y, p, radius in ((7, 23, CYAN, 3), (13, 10, ORANGE, 2), (21, 17, CYAN, 2), (26, 7, BRONZE, 1), (25, 26, ORANGE, 1), (5, 12, CYAN, 1)):
            c.poly([(x, y - radius), (x + radius, y), (x, y + radius), (x - radius, y)], p[1], 92, p[1])
            c.dot(x, y, p[4], 140, p[3])
            c.dot(x, y + 1, p[2], 114, p[2])
    return c


def cell_record(name, col, row, width, height):
    return {"id": name, "cell": [col, row], "rect_px": [col * width, row * height, width, height]}


def portrait_cell(source, index):
    side = source.width // 3
    crop = source.crop((index * side, 0, (index + 1) * side, source.height))
    # The image is a square-cell atlas. Snap coverage before palette reduction so
    # translucent matte colors cannot form a fringe around the hair at 2x.
    sampled = crop.resize((128, 128), Image.Resampling.BOX).resize((64, 64), Image.Resampling.NEAREST)
    values = np.array(sampled)
    visible = values[:, :, 3] >= 128
    values[~visible] = 0
    rgb = Image.fromarray(values[:, :, :3]).quantize(56, dither=Image.Dither.NONE).convert("RGB")
    values[:, :, :3] = np.asarray(rgb)
    values[:, :, 3] = visible * 255
    values[~visible] = 0
    cell = Canvas(64, 64)
    cell.albedo = Image.fromarray(values)
    red, green, blue = values[:, :, :3].astype(int).transpose(2, 0, 1)
    relief = np.where(visible, 30 + (red + 2 * green + blue) // 5, 0).astype(np.uint8)
    cell.height = Image.fromarray(relief)
    accent = ((green > red + 12) & (blue > red + 15)) if index == 0 else (
        ((red > 90) & (green < red * 0.64) & (blue < green * 0.72)) if index == 1 else
        ((red > 64) & (red > green * 1.6) & (blue > green * 1.2)))
    cell.emission = Image.fromarray(np.where((visible & accent)[:, :, None], values, 0).astype(np.uint8))
    return cell


def pack_cells(images, filename, cells, columns, rows):
    stem = filename.removesuffix(".png")
    albedo, normal, emission = texture_atlas(cells, columns, rows)
    record = {"albedo": filename, "normal": stem + "_n.png", "emission": stem + "_e.png",
              "size_px": list(albedo.size), "cell_size_px": list(cells[0].albedo.size),
              "grid_size_cells": [columns, rows]}
    for channel, image in zip(("albedo", "normal", "emission"), (albedo, normal, emission)):
        images[record[channel]] = image
    return record


def build_assets():
    """Rebuild the shipping PNGs in memory. Only main publishes the result."""
    from actor_art import build_actors
    from station_art import build_station

    images = {}
    manifest = {
        "schema_version": 2, "logical_size_px": [720, 450], "display_scale": 2,
        "pixel_origin": "top-left", "texture_filter": "nearest", "animation_range_end": "inclusive",
        "normal_encoding": {"space": "OpenGL tangent", "flat_rgb": [128, 128, 255],
                            "positive_x": "right", "positive_y": "up"},
        "emission_encoding": {"transparent": "off", "rgb": "glow color"},
        "characters": {}, "weapons": {}, "props": {},
    }
    build_actors(images, manifest)
    build_station(images, manifest)
    ids = ("linche", "lujin", "inspector")
    with Image.open(SOURCES / "portraits.png") as source:
        cells = [portrait_cell(source, column) for column in range(3)]
    manifest["portraits"] = pack_cells(images, "portraits_pixel.png", cells, 3, 1)
    manifest["portraits"]["cells"] = [cell_record(actor, col, 0, 64, 64) for col, actor in enumerate(ids)]
    manifest["vfx"] = pack_cells(images, "vfx_pixel.png", [vfx_cell(i) for i in range(12)], 6, 2)
    manifest["vfx"]["cells"] = [cell_record(name, col, row, 32, 32)
                                for row, names in enumerate(VFX_ROWS) for col, name in enumerate(names)]
    return images, manifest


def contact_sheet(images, manifest):
    """Show the complete packed albedo textures with native integer pixels."""
    names = sorted(name for name in images if not name.endswith(("_n.png", "_e.png")))
    width = max(images[name].width for name in names) + 24
    height = sum(images[name].height + 26 for name in names)
    sheet = Image.new("RGB", (width, height), "#24343b")
    draw = ImageDraw.Draw(sheet)
    y = 0
    for name in names:
        draw.text((10, y + 2), name, fill="#ede3cd")
        im = images[name].convert("RGBA")
        sheet.paste(im, (10, y + 17), im)
        y += im.height + 26
    return sheet


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--preview", type=Path, help="write a native-pixel art contact sheet")
    parser.add_argument("--station-only", action="store_true",
                        help="update the environment in an existing release using its approved cast")
    parser.add_argument("--dry-run", action="store_true", help="render in memory and write no files, including previews")
    args = parser.parse_args(argv)
    if args.station_only:
        from station_art import build_station
        manifest_path = args.out_dir / "manifest.json"
        if not manifest_path.is_file():
            parser.error("--station-only needs an existing manifest in --out-dir")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        images = {}
        build_station(images, manifest)
    else:
        images, manifest = build_assets()
    preview = contact_sheet(images, manifest) if args.preview else None
    if args.dry_run:
        print(f"Rendered {len(images)} textures and manifest in memory.")
        return 0

    if args.preview:
        preview_path = args.preview.resolve()
        asset_paths = [args.out_dir / filename for filename in (*images, "manifest.json")]
        if preview_path in {path.resolve() for path in asset_paths}:
            parser.error("--preview must be separate from the generated assets")
    for filename, image in images.items():
        path = args.out_dir / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path, format="PNG")
    (args.out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(images)} textures and manifest to {args.out_dir}")
    if args.preview:
        try:
            args.preview.parent.mkdir(parents=True, exist_ok=True)
            preview.save(args.preview, format="PNG")
        except OSError as error:
            parser.exit(1, f"Could not write preview: {error}\n")
        print(f"Wrote {preview.width}x{preview.height} preview to {args.preview}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
