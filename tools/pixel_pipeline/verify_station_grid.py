#!/usr/bin/env python3
"""Check the live station against a pixel-2to1 reference kit; export two native-pixel QA plates."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "godot/assets/pixel_2d"
STATION = ASSETS / "station"
TEAL = "#64daca"
GOLD = "#ffd480"
INK = "#112125"
PAPER = "#e9e4d6"
MUTED = "#adbcb8"
NEAREST = Image.Resampling.NEAREST


def read(path):
    return json.loads(path.read_text())


def xy(values):
    return np.asarray(values, dtype=float)


def point(values):
    return tuple(int(round(v)) for v in values)


def crop(im, rect):
    x, y, w, h = map(int, rect)
    return im.crop((x, y, x + w, y + h))


def probe(binary):
    cmd = [binary, "--headless", "--path", str(ROOT / "godot"), "--script",
           str(Path(__file__).with_name("inspect_station_grid.gd").resolve())]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
    if "ERROR:" in result.stderr:
        raise RuntimeError(result.stderr)
    line = next(line for line in result.stdout.splitlines() if line.startswith("STATION_GRID "))
    return json.loads(line.removeprefix("STATION_GRID "))


def tile_mask(record):
    # Pixel centres inside the half-open footprint, calculated from the two
    # published kit axes (length goes down-right, width goes down-left).
    length, width = record["footprint_tiles"]
    size = tuple(record["size_px"])
    y, x = np.indices(size[::-1], dtype=float) + .5
    x -= width * 16
    u, v = (y + .5 * x) / 16, (y - .5 * x) / 16
    return (u >= 0) & (u < length) & (v >= 0) & (v < width)


def audit_tiles(entries, reference, check):
    check(entries["ground_axis_x_px"] == reference["ground_axis_x_px"] == [16, 8] and
          entries["ground_axis_y_px"] == reference["ground_axis_y_px"] == [-16, 8] and
          entries["height_px_per_meter"] == reference["height_px_per_meter"] == 20,
          "地砖与参考包共享两条 2:1 地轴及 20 px/m 高度尺")
    for name, record in entries["assets"].items():
        im = Image.open(STATION / "tiles" / record["file"]).convert("RGBA")
        length, width = record["footprint_tiles"]
        alpha = np.asarray(im)[:, :, 3]
        check(im.size == tuple(record["size_px"]) and
              record["anchor_px"] == [16 * length, 8 * (length + width)] and
              np.array_equal(alpha, tile_mask(record).astype("uint8") * 255),
              f"{name} 的原生透明轮廓、前角和两轴像素台阶逐像素吻合")
    mask = np.asarray(Image.open(STATION / "tiles" / entries["assets"]["slate"]["file"]))[:, :, 3] > 0
    cover = np.zeros((132, 132), dtype=int)
    for i in range(-3, 4):
        for j in range(-3, 4):
            x, y = 50 + (i - j) * 16, 58 + (i + j) * 8
            if 0 <= x <= 100 and 0 <= y <= 116:
                cover[y:y + 16, x:x + 32] += mask
    check(np.all(cover[46:88, 44:88] == 1), "连续地砖接缝每像素恰好由一块砖覆盖")


def audit_scenery(live, cells, atlas, check):
    by_rect = {tuple(entry["rect"]): name for name, entry in cells.items()}
    for item in live["props"]:
        item["id"] = by_rect[tuple(item["rect"])]
    count = 0
    for item in live["props"]:
        if not item["foot"]:
            continue
        key = item["id"]
        cell = cells[key]
        c = {k: xy(v) for k, v in cell["ground_corners_px"].items()}
        u, v = xy(cell["footprint_tiles"]) * 16
        near = xy(cell["anchor_px"])
        # Station U heads up/right, i.e. the opposite of the kit's width axis.
        location = xy(item["world"]) + xy(item["offset"])
        placed = [location + p for p in c.values()]
        collision = [xy(p) for p in item["foot"]]
        equivalent = len(collision) == len(placed) and all(
            min(np.linalg.norm(f - p) for p in collision) <= 1.01 for f in placed)
        check(np.allclose(c["right"] - c["back"], [v, v / 2], atol=1) and
              np.allclose(c["left"] - c["back"], [-u, u / 2], atol=1) and
              np.allclose(c["front"], near, atol=.01) and equivalent and
              np.allclose(item["scale"], [1, 1]),
              f"{key} @ {point(item['world'])} 的占地四角与实机碰撞吻合")
        count += 1
    check(count > 0 and all(any(i["id"] == k and i["foot"] for i in live["props"])
                            for k in ["signal_box", "pillar", "service_crate"]),
          "默认场景实际放入了值班室、柱与标准检修箱")
    for key in ["signal_box", "pillar", "service_crate"]:
        cell = cells[key]
        im = crop(atlas, cell["rect"]).getchannel("A")
        x, y = cell["anchor_px"]
        check(im.size == tuple(cell["size_px"]) and
              im.crop((int(x) - 2, int(y) - 2, int(x) + 3, int(y) + 2)).getextrema()[1] >= 200,
              f"{key} 实际图像在前角落地，画布尺寸匹配")
        mask = np.asarray(im) > 127
        # Count six successive steps on both sides of the near corner. Falling
        # back to the manifest would miss protruding pixels in the actual PNG.
        observed = [int(np.where(mask[:, int(x)+dx])[0][-1]) for dx in range(-12, 12)]
        expected = [int(y) - 1 - int(abs(dx + .5) / 2 + .5) for dx in range(-12, 12)]
        check(observed == expected, f"{key} 脚底前角两侧各六级台阶符合 2:1")
    obj = cells["service_crate"]
    check(obj["footprint_tiles"] == [1, 1] and obj["height_m"] == .8 and obj["height_px"] == 16,
          "实装检修箱占 1×1 格，箱高 16 px")
    for feature in ["door", "window"]:
        part = cells["signal_box"]["facade_features"][feature]
        tl, tr, br, bl = xy(part["corners_px"])
        h = part["height_m"] * 20
        check(np.allclose(bl - tl, [0, h], atol=1) and np.allclose(br - tr, [0, h], atol=1) and
              abs(abs((tr - tl)[1]) * 2 - abs((tr - tl)[0])) <= 1,
              f"值班室 {feature} 的两条门窗竖框、上沿像素斜率与米尺吻合")


def actor_frames(live, check):
    cast = read(STATION / "cast/manifest.json")["characters"]
    result = {}
    for name, frame in live["cast"].items():
        record = cast[name]
        check(frame["source"] == record["albedo"] and frame["scale"] == [1, 1],
              f"{name} 实际加载角色图集，以原生像素显示")
        im = crop(Image.open(ASSETS / frame["source"]).convert("RGBA"), frame["rect"])
        _, top, _, bottom = im.getchannel("A").getbbox()
        height = bottom - top
        expected = round(record["height_m"] * 20)
        check(record["standing_height_px"] == expected and abs(height - expected) <= 1 and
              abs(bottom + frame["offset"][1]) <= 1, f"{name} 原生站姿高 {height} px，脚底位置误差不超过 1 px")
        result[name] = im, point(-xy(frame["offset"])), height
    door = read(STATION / "scenery.json")["signal_box"]["facade_features"]["door"]
    check(door["height_m"] * 20 > max(result["linche"][2], result["lujin"][2]), "站员与同伴可站在门框内")
    return result


def kit_boxes(kit, reference, check):
    result = {}
    for name, dims in [("crate-standard", [1, 1]), ("crate-long", [2, 1]), ("crate-wide", [1, 2])]:
        recorded = reference["assets"][name]
        im = Image.open(kit / "sprites" / recorded["file"]).convert("RGBA")
        check(recorded["footprint_tiles"] == dims and recorded["height_px"] == 16 and
              recorded["size_px"] == list(im.size) and recorded["anchor_px"] == [16*dims[0], im.height],
              f"参考 {name} 的格数、原生图与前角吻合")
        result[name] = im, recorded
    return result


def grid_scene(live, cells, atlas, boxes):
    # Use true section origins and packed UV rectangles reported by Godot.
    building = next(i for i in live["props"] if i["id"] == "signal_box")
    focus = xy(building["world"]) + xy(building["offset"]) + xy(cells["signal_box"]["anchor_px"])
    origin = xy(point(focus)) - [212, 123]
    size = (476, 212)
    im = Image.new("RGBA", size, INK)
    packed = Image.open(STATION / "platform.png").convert("RGBA")
    for strip in live["floor"]:
        im.alpha_composite(crop(packed, strip["rect"]), point(xy(strip["world"]) - origin))
    shadow_atlas = Image.open(STATION / "scenery_shadow.png").convert("RGBA")
    for shadow in live["shadows"]:
        at = xy(shadow["world"]) + xy(shadow["offset"]) - origin
        im.alpha_composite(crop(shadow_atlas, shadow["rect"]), point(at))
    grid = Image.new("RGBA", size)
    draw = ImageDraw.Draw(grid)
    grid_origin = xy(live["grid_origin"]) - origin
    along, across = xy(live["along"]), xy(live["across"])
    # Clip to the main island using its unrounded station coordinates.
    for i in range(0, 164):
        base = grid_origin + i * along
        draw.line([point(base - across*5), point(base + across*5)], fill=(117,224,213,88))
    for i in range(-5, 6):
        base = grid_origin + i * across
        draw.line([point(base), point(base + along*164)], fill=(117,224,213,88))
    im.alpha_composite(grid)
    items = []
    for prop in live["props"]:
        cell = cells[prop["id"]]
        pos = xy(prop["world"]) + xy(prop["offset"]) - origin
        near = pos + cell["anchor_px"]
        corners = [pos + v for v in cell["footprint_polygon_px"]] if prop["foot"] else []
        items.append((near[1], crop(atlas, cell["rect"]), pos, corners, False))
    for key, tile in [("crate-standard", [85, 3]), ("crate-long", [88, 4]), ("crate-wide", [93, 3])]:
        sprite, cell = boxes[key]
        front = grid_origin + tile[0]*along + tile[1]*across
        w, d = cell["footprint_tiles"]
        corners = [front, front - [16*w,8*w], front - [16*w-16*d,8*w+8*d], front + [16*d,-8*d]]
        items.append((front[1], sprite, front - cell["anchor_px"], corners, True))
    for _, sprite, pos, _, _ in sorted(items, key=lambda item: item[0]):
        im.alpha_composite(sprite, point(pos))
    overlay = Image.new("RGBA", size)
    pen = ImageDraw.Draw(overlay)
    for _, _, _, corners, kit in items:
        if not corners:
            continue
        pts = [point(c) for c in corners]
        pen.line([*pts, pts[0]], fill=(255,205,109,225) if kit else (106,229,207,175))
        fx, fy = max(pts, key=lambda p:p[1])
        pen.rectangle((fx-1,fy-1,fx+1,fy+1), fill=GOLD if kit else TEAL)
    im.alpha_composite(overlay)
    return im


def font(path, size):
    return ImageFont.truetype(str(path), size)


def caption(im, pos, words, typeface, size=23, color=PAPER):
    ImageDraw.Draw(im).text(pos, words, font=font(typeface, size), fill=color)


def grid_plate(live, cells, atlas, boxes, cast, typeface):
    out = Image.new("RGB", (1488, 1370), INK)
    caption(out, (30, 20), "零号站台  /  落地与尺度", typeface, 38)
    caption(out, (32, 74), "中央信号所 · 实际图集与场景坐标   /   青色为场景脚底，琥珀色为叠加的参考箱", typeface, 20, MUTED)
    scene = grid_scene(live, cells, atlas, boxes)
    out.paste(scene.convert("RGB").resize((1428, 636), NEAREST), (30, 118))
    caption(out, (32, 779), "同一米尺", typeface, 28)
    caption(out, (200, 784), "1 格 = 1 m    /    高 1 m = 20 px    /    下列原生素材统一放大 3 倍", typeface, 19, MUTED)
    baseline = 1270
    pen = ImageDraw.Draw(out)
    pen.line((34, baseline, 1454, baseline), fill="#627773", width=1)
    samples = []
    for key, label in [("crate-standard","1×1 标准箱"), ("crate-long","2×1 长箱"), ("crate-wide","1×2 宽箱")]:
        img, record = boxes[key]
        samples.append((label, img, record["anchor_px"], "0.8 m"))
    for key, label in [("linche","林彻"),("lujin","陆烬"),("inspector","零号检票员")]:
        img, anchor, height = cast[key]
        samples.append((label,img,anchor,f"{height} px"))
    cell = cells["signal_box"]
    samples.append(("值班室", crop(atlas, cell["rect"]), cell["anchor_px"],
                    f"门高 {cell['facade_features']['door']['height_m']:g} m"))
    centers = [100,255,409,559,675,840,1112]
    for center, (label, img, anchor, value) in zip(centers, samples):
        scaled = img.resize((img.width*3, img.height*3), NEAREST)
        pos = (round(center - anchor[0]*3), round(baseline - anchor[1]*3))
        out.paste(scaled, pos, scaled)
        if label == "值班室":
            for feature, color in [("door", GOLD), ("window", TEAL)]:
                data = cell["facade_features"][feature]
                tl, tr, br, bl = xy(data["corners_px"]) * 3 + pos
                mark = ImageDraw.Draw(out)
                mark.line([point(tr), point(br)], fill=color, width=2)
                for end in (tr, br):
                    mark.line([point(end-[5,0]),point(end+[5,0])], fill=color, width=2)
                caption(out, point(tr + [10,5]), f"{data['height_m']:g} m", typeface, 16, color)
        ImageDraw.Draw(out).text((center, baseline+12), label, font=font(typeface,20), fill=PAPER, anchor="mt")
        ImageDraw.Draw(out).text((center, baseline+46), value, font=font(typeface,17), fill=GOLD, anchor="mt")
    return out


def zoom_with_grid(image, factor):
    matte = Image.new("RGBA", image.size, "#293b3b")
    matte.alpha_composite(image)
    result = matte.resize((matte.width*factor, matte.height*factor), NEAREST)
    grid = Image.new("RGBA", result.size)
    draw = ImageDraw.Draw(grid)
    for x in range(0,result.width,factor):
        draw.line((x,0,x,result.height), fill=(0,0,0,43))
    for y in range(0,result.height,factor):
        draw.line((0,y,result.width,y), fill=(0,0,0,43))
    result.alpha_composite(grid)
    return result


def edge_plate(cells, atlas, tile, typeface):
    out = Image.new("RGB",(1440,670),INK)
    caption(out,(32,20),"原生像素  /  两条地面轴与竖直立边",typeface,37)
    caption(out,(33,80),"细线间隔为一个原生像素。三个局部都由源图直接最近邻放大 12 倍。",typeface,21,MUTED)
    references = [("单格地砖",tile,"左右边每横走 2 px，升降 1 px。")]
    refs = [("service_crate","检修箱前角",24,"对照左右箱沿与竖直转角。"),("signal_box","值班室墙脚",25,"前角沿用地基，屋檐可以伸出。")]
    for key,label,height,note in refs:
        record = cells[key]
        art = crop(atlas, record["rect"])
        fx,fy = point(record["anchor_px"])
        references.append((label, art.crop((fx-16,fy-height,fx+16,fy+5)),note))
    for index, (name, native, note) in enumerate(references):
        x=38+index*476
        caption(out,(x,148),name,typeface,27,GOLD)
        zoom=zoom_with_grid(native,12)
        out.paste(zoom,(x,206))
        caption(out,(x,604),note,typeface,19,MUTED)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-kit", required=True, type=Path, help="directory containing sprites/manifest.json")
    parser.add_argument("--out", type=Path, required=True, help="fresh directory for both plates and inspection JSON")
    parser.add_argument("--godot", type=Path, default=shutil.which("godot") or "/Applications/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--font", type=Path, help="Chinese TrueType/OpenType font for report captions")
    args = parser.parse_args()
    typeface = args.font or next((p for p in (Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("C:/Windows/Fonts/msyh.ttc")) if p.is_file()), None)
    if not typeface:
        parser.error("provide a Chinese report font with --font")
    failures = []
    passed = []
    def check(ok, description):
        (passed if ok else failures).append(description)

    live = probe(str(args.godot))
    check(live["along"] == [16,-8] and live["across"] == [16,8] and bool(live["floor"]),
          "运行时以每米 32×16 的菱形绘制主站地面")
    reference = read(args.reference_kit / "sprites/manifest.json")
    tiles = read(STATION / "tiles/manifest.json")
    cells = read(STATION / "scenery.json")
    atlas = Image.open(STATION / "scenery.png").convert("RGBA")
    boxes = kit_boxes(args.reference_kit, reference, check)
    audit_tiles(tiles, reference, check)
    audit_scenery(live, cells, atlas, check)
    cast = actor_frames(live, check)
    floor = Image.open(STATION / "tiles" / tiles["assets"]["slate"]["file"]).convert("RGBA")
    outputs = {"01_footprints_and_scale.png":grid_plate(live,cells,atlas,boxes,cast,typeface),
               "02_native_pixel_edges.png":edge_plate(cells,atlas,floor,typeface)}
    args.out.mkdir(parents=True,exist_ok=True)
    for filename in [*outputs, "inspection.json"]:
        if (args.out / filename).exists():
            parser.error(f"choose a fresh --out; {filename} already exists")
    for filename, img in outputs.items():
        with (args.out/filename).open("xb") as stream:
            img.save(stream, format="PNG")
    with (args.out/"inspection.json").open("x") as stream:
        json.dump({"checks_passed":passed, "checks_failed":failures, "live_scene":live},
                  stream, ensure_ascii=False, indent=2)
    print(f"{len(passed)} passed; {len(failures)} failed. Output: {args.out}")
    for message in failures:
        print(f"FAIL {message}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
