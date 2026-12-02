#!/usr/bin/env python3
"""Bake the playable cast and grip sockets at the full station's 20 px/m ruler."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2] / "godot/assets/pixel_2d"
OUT = ROOT / "station/cast"
# Design and rig heights of the three characters, in metres.
ACTORS = {"linche": 1.76, "lujin": 1.80, "inspector": 2.75}
PX_PER_METRE = 20


def scaled_point(values, scale):
    return [round(n * factor) for n, factor in zip(values, scale)]


def resize_cell(cell, size, channel):
    if channel == "normal":
        # Sampling complete encoded normals keeps uncovered atlas pixels neutral.
        return cell.resize(size, Image.Resampling.NEAREST)
    small = cell.convert("RGBA").resize(size, Image.Resampling.BOX)
    rgba = np.asarray(small).copy()
    # Preserve small painted highlights without a semi-transparent fringe.
    rgba[..., 3] = np.where(rgba[..., 3] >= (32 if channel == "emission" else 105), 255, 0)
    rgba[rgba[..., 3] == 0] = 0
    return Image.fromarray(rgba)


def pack_channels(record, grid, old_cell, new_cell, cache):
    if record["albedo"] in cache:
        return cache[record["albedo"]]
    channels = {"size_px": [grid[0] * new_cell[0], grid[1] * new_cell[1]]}
    for channel in ("albedo", "normal", "emission"):
        if channel not in record:
            continue
        path = Path(record[channel])
        with Image.open(ROOT / path) as source:
            sheet = Image.new(source.convert("RGBA").mode, tuple(channels["size_px"]))
            for y in range(grid[1]):
                for x in range(grid[0]):
                    left, top = x * old_cell[0], y * old_cell[1]
                    cell = source.crop((left, top, left + old_cell[0], top + old_cell[1]))
                    sheet.paste(resize_cell(cell, new_cell, channel), (x * new_cell[0], y * new_cell[1]))
            sheet.save(OUT / path.name)
        channels[channel] = (OUT / path.name).relative_to(ROOT).as_posix()
    cache[record["albedo"]] = channels
    return channels


def convert_record(record, ratio, cache):
    old_cell = record["cell_size_px"]
    new_cell = [round(n * ratio) for n in old_cell]
    scale = [new / old for new, old in zip(new_cell, old_cell)]
    grid = record["grid_size_cells"]
    result = {**record, **pack_channels(record, grid, old_cell, new_cell, cache), "cell_size_px": new_cell}
    for key in ("origin_px", "torso_offset_px"):
        if key in result:
            result[key] = scaled_point(record[key], scale)
    if "frame_hand_sockets_px" in record:
        result["frame_hand_sockets_px"] = {
            direction: [{k: scaled_point(p, scale) for k, p in frame.items()} for frame in frames]
            for direction, frames in record["frame_hand_sockets_px"].items()
        }
    if "hand_front" in record:
        result["hand_front"] = pack_channels(record["hand_front"], grid, old_cell, new_cell, cache)
    if "stances" in record:
        result["stances"] = {k: convert_record(v, ratio, cache) for k, v in record["stances"].items()}
    if "cells" in record:
        result["cells"] = []
        for entry in record["cells"]:
            x, y = entry["cell"]
            part = {**entry, "rect_px": [x * new_cell[0], y * new_cell[1], *new_cell]}
            for key in ("grip_pivot_px", "light_offset_px", "support_pivot_px", "muzzle_px"):
                if key in entry:
                    part[key] = scaled_point(entry[key], scale)
            result["cells"].append(part)
    return result


def main():
    data = json.loads((ROOT / "manifest.json").read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    cache = {}
    characters = {}
    for name, height_m in ACTORS.items():
        source = data["characters"][name]
        with Image.open(ROOT / source["albedo"]) as textured:
            idle = textured.crop((0, 0, *source["cell_size_px"]))
            _, top, _, bottom = idle.getchannel("A").getbbox()
            original_px = bottom - top
        height = round(height_m * PX_PER_METRE)
        actor = convert_record(source, height / original_px, cache)
        characters[name] = {**actor, "height_m": height_m, "standing_height_px": height,
                            "effect_scale": height / original_px}
    # Independent equipment is mounted by the player's hand/grip coordinates.
    weapons = convert_record(data["weapons"], characters["linche"]["effect_scale"], cache)
    with (OUT / "manifest.json").open("w") as f:
        json.dump({"characters": characters, "weapons": weapons}, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    main()
