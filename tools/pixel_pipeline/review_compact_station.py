"""Export three nearest-neighbour inspection views from the shipping compact assets."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

from build_b2_pixel_assets import DEFAULT_OUT, ROOT

NAMES = {"pillar_left": "Column A / bulkhead light", "pillar_right": "Column B",
         "bench": "Platform bench", "luggage": "Stacked cases",
         "fire_extinguisher": "Pillar fire point", "gantry_sign": "Suspended station sign"}
INK, MUTED, PAPER = "#f0e5cb", "#a8b6b0", "#172629"
GRID_COLORS = ("#88ded0", "#88ded0", "#d4cb87", "#d5a773", "#ffa484", "#a2c0ec")


def _scale(image, factor):
    return image.resize((image.width*factor, image.height*factor), Image.Resampling.NEAREST)


def _label(draw, xy, message, size=18, color=INK):
    draw.text(xy, message, font=ImageFont.load_default(size), fill=color)


def _load(folder, record):
    with Image.open(folder / record["albedo"]) as image:
        return image.convert("RGBA")


def _world_polygon(placement, record, polygon):
    x, y = placement["at_px"]
    ax, ay = record["anchor_px"]
    return [(x+u-ax, y+v-ay) for u, v in polygon]


def _actor(folder, manifest, name, face):
    actor = manifest["characters"][name]
    pose = actor["stances"]["melee_1h"] if name == "linche" else actor
    w, h = pose["cell_size_px"]
    row = pose["direction_rows"][face]
    rect = (0, h*row, w, h*(row+1))
    body = _load(folder, pose).crop(rect)
    if name == "linche":
        weapons = manifest["weapons"]
        sword = next(c for c in weapons["cells"] if c["id"] == "weapon_sword")
        x, y, w, h = sword["rect_px"]
        blade = _load(folder, weapons).crop((x, y, x+w, y+h))
        sx, sy = pose["frame_hand_sockets_px"][face][0]["right"]
        px, py = sword["grip_pivot_px"]
        body.alpha_composite(blade, (sx-px, sy-py))
        body.alpha_composite(_load(folder, pose["hand_front"]).crop(rect))
    return body, pose["origin_px"]


def _compose(folder, manifest, grid=False):
    props, layout = manifest["props"], manifest["station_layout"]
    base = _load(folder, props["station_plate"])
    wet = Image.new("L", base.size)
    for name, rec in props.items():
        if name.startswith("puddle_"):
            water = _load(folder, rec)
            pos = tuple(a-b for a,b in zip(rec["at_px"], rec["anchor_px"]))
            base.alpha_composite(water, pos)
            layer = Image.new("L", base.size)
            layer.paste(water.getchannel("A"), pos)
            wet = ImageChops.lighter(wet, layer)

    if grid:
        # Use the floor raster's tread phase, including the odd pixels between
        # projected vertices, so the overlay lands directly in the mortar.
        y, x = np.indices((base.height, base.width))
        ox, oy = layout["grid_origin_px"]
        pitch = layout["tile_size_px"][1]
        u, v = y-oy+(x-ox)//2, y-oy-(x-ox)//2
        deck = (u >= layout["north_lip_y0"]-oy) & (u <= layout["south_lip_y0"]-oy)
        lines = deck & ((u % pitch == 0) | (v % pitch == 0))
        overlay = Image.new("RGBA", base.size, (159,245,222))
        overlay.putalpha(Image.fromarray(np.where(lines,145,0).astype(np.uint8)))
        base.alpha_composite(overlay)

    layers = []
    contact = Image.new("RGBA", base.size)
    pen = ImageDraw.Draw(contact)
    for placement in layout["placements"]:
        name = placement["id"]
        rec = props[name]
        at, anchor = placement["at_px"], rec["anchor_px"]
        pos = (at[0]-anchor[0], at[1]-anchor[1])
        layers.append((placement.get("sort_y_px", at[1]), _load(folder, rec), pos))
        if rec.get("shot_cover_polygon_px"):
            for polygon in rec.get("contact_polygons_px", [rec["footprint_polygon_px"]]):
                points = _world_polygon(placement, rec, polygon)
                pen.polygon([(x+2,y+1) for x,y in points], fill=(16,31,37,107))
    base.alpha_composite(contact)

    if not grid:
        mirrored = Image.new("RGBA", base.size)
        for name, face in (("linche", "up"), ("lujin", "right"), ("inspector", "left")):
            x, y = layout["actor_starts"][name]
            actor, (ox, oy) = _actor(folder, manifest, name, face)
            layers.append((y, actor, (x-ox, y-oy)))
            reflected = actor.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            reflected = reflected.resize((actor.width, round(actor.height*.8)), Image.Resampling.NEAREST)
            pixels = np.array(reflected)
            pixels[:] = np.rint(pixels * [0.41,0.69,0.75,0.56]).astype(np.uint8)
            mirrored.alpha_composite(Image.fromarray(pixels), (x-ox, y+2-round((actor.height-oy)*.8)))
        mirrored.putalpha(ImageChops.multiply(mirrored.getchannel("A"), wet))
        base.alpha_composite(mirrored)
    for _, image, pos in sorted(layers, key=lambda item: item[0]):
        base.alpha_composite(image, pos)
    return base


def grid_view(folder, manifest):
    base = _compose(folder, manifest, grid=True)
    layout = manifest["station_layout"]
    draw = ImageDraw.Draw(base)
    placements = layout["placements"]
    for p, color in zip(placements, GRID_COLORS):
        rec = manifest["props"][p["id"]]
        points = _world_polygon(p, rec, rec["footprint_polygon_px"])
        draw.line(points + [points[0]], fill=color)
        x, y = p["at_px"]
        draw.line((x-3,y,x+3,y), fill="#122421", width=3)
        draw.line((x,y-3,x,y+3), fill="#122421", width=3)
        draw.line((x-2,y,x+2,y), fill=color)
        draw.line((x,y-2,x,y+2), fill=color)
    sheet = Image.new("RGB", (1440,1042), PAPER)
    sheet.paste(_scale(base, 2), (0,0))
    pen = ImageDraw.Draw(sheet)
    _label(pen, (24,911), "Ground registration", 25)
    _label(pen, (296,916), "1 m tile  /  64 x 32 px      + marks the nearest ground corner      Coordinates in native pixels", 17, MUTED)
    for i, (p, color) in enumerate(zip(placements, GRID_COLORS)):
        x, y = 26+466*(i%3), 962+35*(i//3)
        pen.rectangle((x,y+5,x+9,y+14), fill=color)
        _label(pen, (x+19,y), f"{NAMES[p['id']]}  ({p['at_px'][0]}, {p['at_px'][1]})", 17)
    return sheet


def zoom_view(folder, manifest):
    sheet = Image.new("RGB", (1440,1094), PAPER)
    pen = ImageDraw.Draw(sheet)
    _label(pen, (22,15), "B2 / Native pixel inspection", 23)
    _label(pen, (800,20), "Top-left key light     U (+2,+1)     V (-2,+1)", 17, MUTED)
    panels = [("pillar_left",  (16,55,336,683), 3), ("pillar_right",(346,55,666,683), 3),
              ("gantry_sign", (676,55,1424,683), 3), ("bench",(16,693,533,1078), 4),
              ("luggage",(543,693,972,1078), 6), ("fire_extinguisher",(982,693,1424,1078), 6)]
    for name,(x,y,right,bottom),factor in panels:
        rec = manifest["props"][name]
        pen.rectangle((x,y,right,bottom), fill="#27373a")
        _label(pen,(x+15,y+11),NAMES[name],20)
        footprint = " x ".join(f"{v:g}" for v in rec["footprint_tiles"])
        _label(pen,(x+15,y+40),f"{footprint} m   /   {rec['height_m']:g} m high   /   {factor}x",15,MUTED)
        obj = _load(folder, rec)
        obj = _scale(obj.crop(obj.getchannel("A").getbbox()), factor)
        px = (x+right-obj.width)//2
        py = y+64+(bottom-y-64-obj.height)//2
        sheet.paste(obj, (px,py), obj)
    return sheet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--out-dir", type=Path, default=ROOT/"design/pixel_2d")
    args = parser.parse_args()
    manifest = json.loads((args.assets/"manifest.json").read_text(encoding="utf-8"))
    stages = {"b2_grid_footprint_check.png": grid_view(args.assets, manifest),
              "b2_props_pixel_zoom.png": zoom_view(args.assets, manifest),
              "b2_stage_art_review.png": _scale(_compose(args.assets, manifest), 2)}
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for filename, view in stages.items():
        view.convert("RGB").save(args.out_dir/filename)
        print(f"{view.width}x{view.height}  {filename}")


if __name__ == "__main__":
    main()
