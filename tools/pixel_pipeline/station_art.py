"""Pack the inspection platform, its metre-scaled furniture, and reflection cutouts."""

from pathlib import Path

import numpy as np
from PIL import Image

from compact_grid import HEIGHT_PX_PER_M, NORTH_LIP_Y0, ORIGIN, PLACEMENTS, SOUTH_LIP_Y0, TILE_SIZE, project
from compact_props import render_prop

SOURCES = Path(__file__).resolve().parents[2] / "design/pixel_2d/sources"


def _textures(images, name, paint, emission=None):
    from build_b2_pixel_assets import normal_map

    albedo, normal = f"{name}.png", f"{name}_n.png"
    relief = np.rint(np.asarray(paint.convert("L")) * 0.44 + 19).astype(np.uint8)
    relief[np.asarray(paint.getchannel("A")) == 0] = 0
    images[albedo] = paint
    images[normal] = normal_map(Image.fromarray(relief), continuous_edges=True)
    record = {"albedo": albedo, "normal": normal, "size_px": list(paint.size)}
    if emission is not None:
        record["emission"] = f"{name}_e.png"
        images[record["emission"]] = emission
    return record


def _floor_region(u0, v0, u1, v1, crop_origin=(0, 0)):
    """Describe a clipped surface with its full, possibly off-image ground anchor."""
    corners = [project(u0, v0), project(u1, v0), project(u1, v1), project(u0, v1)]
    local = [[x - crop_origin[0], y - crop_origin[1]] for x, y in corners]
    return {"footprint_tiles": [u1-u0, v1-v0], "height_m": 0, "height_px": 0,
            "footprint_polygon_px": local, "anchor_px": local[2], "at_px": list(corners[2])}


def _water_record(images, index, plate, mask):
    box = mask.getbbox()
    albedo = Image.new("RGBA", (box[2]-box[0], box[3]-box[1]))
    albedo.paste(plate.crop(box), mask=mask.crop(box))
    record = _textures(images, f"props/puddle_{index}", albedo)
    # Bound the wet pixels in grid space, including their outer pixel edges.
    ys, xs = np.nonzero(np.asarray(mask))
    # In sixteenths of a metre a pixel spans (+0.75, +0.50) in U,V,
    # with the bottom/right pixel corners adding -0.25 on the V side.
    x, y = xs - ORIGIN[0], ys - ORIGIN[1]
    u, v = (2*y + x)/4, (2*y - x)/4
    record.update(_floor_region(
        int(np.floor(u.min()))/16, int(np.floor(v.min()-.25))/16,
        int(np.ceil(u.max()+.75))/16, int(np.ceil(v.max()+.50))/16, box[:2]))
    return record


def build_station(images, manifest):
    from compact_platform import build_platform

    props = {}
    manifest["props"] = props
    with Image.open(SOURCES / "station_plate.png") as source:
        plate, windows, masks = build_platform(source)
    glow = np.asarray(plate).copy()
    glow[~np.asarray(windows, dtype=bool)] = 0
    props["station_plate"] = _textures(images, "station_plate", plate, Image.fromarray(glow))
    props["station_plate"].update(_floor_region(0, -23, 9, 4))

    layout = {
        "grid_origin_px": list(ORIGIN), "tile_size_px": list(TILE_SIZE), "tile_size_m": 1,
        "axis_u_px": [32,16], "axis_v_px": [-32,16], "height_px_per_meter": HEIGHT_PX_PER_M,
        "height_reference": {"sheet": "linche_sheet.png", "direction": "right", "idle_column": 0,
                             "crown_y_px": 29, "sole_y_px": 102, "height_m": 1.76},
        "light_from": "upper_left", "north_lip_y0": NORTH_LIP_Y0, "south_lip_y0": SOUTH_LIP_Y0,
        "actor_starts": {"linche": [267,369], "lujin": [359,310], "inspector": [432,290]},
        "placements": [], "lights": [],
    }
    manifest["station_layout"] = layout
    positions = {name: project(*uv) for name, uv, _ in PLACEMENTS}
    for name, uv, support in PLACEMENTS:
        obj, emission, meta = render_prop(name, textured=True)
        props[name] = _textures(images, f"props/{name}", obj, emission)
        props[name].update(meta)
        placement = {"id": name, "near_corner_uv": list(uv), "at_px": list(positions[name])}
        if support:
            placement["sort_y_px"] = positions[support][1] + 1
        layout["placements"].append(placement)

    for name, socket, diameter, energy in (("pillar_left", "sconce_px", 114, .46),
                                           ("gantry_sign", "light_px", 154, .36)):
        prop = props[name]
        at = [world + local - anchor for world, local, anchor in
              zip(positions[name], prop[socket], prop["anchor_px"])]
        layout["lights"].append({"source": name, "at_px": at, "diameter_px": diameter, "energy": energy})
    ys, xs = np.nonzero(windows)
    for (x, y), diameter in (((278, 86), 152), ((433, 15), 164)):
        lit = np.argmin((xs-x)**2 + (ys-y)**2)
        layout["lights"].append({"source": "train_windows", "at_px": [int(xs[lit]), int(ys[lit])],
                                 "diameter_px": diameter, "energy": .34})
    for index, mask in enumerate(masks):
        props[f"puddle_{index}"] = _water_record(images, index, plate, mask)
