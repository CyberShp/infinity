"""Pack the painted B2 character turnarounds, grip mattes, armaments and animation poses.

Source landmarks are measured on the untrimmed ImageGen PNGs. Keeping those coordinates
beside the mattes lets re-packing change resolution without shifting a wrist or a barrel.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SOURCE = Path(__file__).resolve().parents[2] / "design/pixel_2d/sources"
DIRECTIONS = ("down", "right", "up", "left")
ANIMATIONS = {"idle": [0, 3], "walk": [4, 7], "attack": [8, 9], "parry": [10, 10], "hurt": [11, 11]}
CELL = (112, 110)
ORIGIN = (56, 102)
WEAPON_CELL = (64, 52)


@dataclass
class View:
    file: str
    feet: tuple
    source_height: int
    native_height: int
    right: tuple
    left: tuple
    head: tuple
    boots: tuple
    light: tuple = None
    muzzle: tuple = None
    # Mattes trace existing pixels, including fingers that occlude the generated weapon.
    fingers: tuple = ()
    weapon: tuple = ()
    cloth: tuple = ()

    def point(self, xy):
        scale = self.native_height / self.source_height
        return tuple(round(o + (u - f) * scale) for o, u, f in zip(ORIGIN, xy, self.feet))


MELEE_FRONT = View("linche_melee", (452, 811), 701, 74, (638, 477), (345, 556),
                   (435, 224), ((362, 789), (512, 763)),
                   fingers=(((609, 452), (639, 450), (667, 465), (665, 488),
                             (645, 505), (623, 503), (608, 490)),))
MELEE_BACK = View("linche_melee", (1305, 802), 688, 74, (1514, 477), (1203, 520),
                  (1310, 220), ((1226, 772), (1397, 783)),
                  fingers=(((1489, 457), (1525, 456), (1543, 473), (1532, 493),
                            (1510, 507), (1489, 495)),))

CARBINE_SIDE = View(
    "linche_carbine", (421, 812), 704, 74, (508, 333), (626, 334), (422, 219),
    ((276, 791), (547, 767)), (640, 294), (725, 297),
    fingers=(((474, 323), (492, 315), (532, 315), (539, 326), (522, 331),
              (524, 349), (509, 366), (488, 367), (477, 351)),
             ((589, 344), (596, 330), (603, 318), (612, 319), (618, 312),
              (629, 315), (636, 312), (648, 319), (655, 331), (648, 345), (621, 355))),
    weapon=((405, 281), (501, 280), (508, 265), (531, 260), (536, 245), (576, 245),
            (582, 261), (656, 260), (680, 271), (687, 282), (727, 282), (727, 307),
            (689, 309), (685, 325), (658, 332), (612, 339), (557, 343), (553, 354),
            (512, 354), (509, 363), (493, 363), (500, 335), (463, 325), (418, 350), (404, 346)),
    cloth=((405, 280), (487, 279), (510, 302), (504, 343), (409, 349)),
)
CARBINE_DOWN = View(
    "linche_carbine_depth", (447, 818), 701, 74, (414, 385), (466, 394), (443, 229),
    ((333, 795), (547, 794)), (464, 357), (500, 372),
    fingers=(((391, 372), (407, 365), (429, 373), (429, 384), (421, 391),
              (431, 404), (416, 415), (397, 413), (389, 401)),
             ((441, 380), (456, 377), (468, 391), (485, 399), (503, 391),
              (502, 407), (488, 419), (466, 419), (448, 410))),
    weapon=((399, 321), (417, 320), (421, 297), (468, 297), (473, 317), (488, 329),
            (504, 348), (518, 355), (521, 377), (511, 390), (491, 399), (462, 392),
            (442, 388), (435, 403), (413, 407), (411, 373), (400, 365)),
    cloth=((397, 301), (522, 300), (523, 419), (396, 422)),
)
CARBINE_UP = View(
    "linche_carbine_depth", (1312, 818), 701, 74, (1425, 343), (1419, 338), (1310, 219),
    ((1222, 797), (1395, 796)), (1419, 314), (1403, 298),
    fingers=(((1418, 334), (1428, 335), (1439, 350), (1439, 354), (1424, 348)),),
    weapon=((1368, 279), (1382, 274), (1405, 276), (1410, 291), (1428, 297),
            (1439, 309), (1441, 328), (1430, 338), (1418, 344), (1410, 332),
            (1396, 328), (1395, 311), (1367, 299)),
    cloth=((1368, 292), (1394, 296), (1420, 330), (1419, 345), (1382, 326)),
)
LU_FRONT = View("lujin", (540, 745), 694, 68, (680, 444), (440, 485),
                (538, 170), ((452, 718), (606, 699)), (790, 506))
LU_BACK = View("lujin", (1331, 742), 691, 68, (1464, 459), (1249, 473),
               (1341, 172), ((1252, 703), (1381, 721)), (1588, 518))
BOSS_FRONT = View("inspector", (452, 828), 760, 94, (242, 365), (583, 483),
                  (442, 159), ((367, 785), (558, 801)), (238, 508))
BOSS_BACK = View("inspector", (1329, 827), 759, 94, (1543, 367), (1144, 476),
                 (1328, 156), ((1226, 787), (1415, 802)), (1540, 505))

# side/left use the turned front view. The conductor's authored front faces left.
STANCES = {
    "melee_1h": ((MELEE_FRONT, False), (MELEE_FRONT, False), (MELEE_BACK, False), (MELEE_FRONT, True)),
    "carbine_2h": ((CARBINE_DOWN, False), (CARBINE_SIDE, False), (CARBINE_UP, False), (CARBINE_SIDE, True)),
    "lujin": ((LU_FRONT, False), (LU_FRONT, False), (LU_BACK, False), (LU_FRONT, True)),
    "inspector": ((BOSS_FRONT, False), (BOSS_FRONT, True), (BOSS_BACK, False), (BOSS_FRONT, False)),
}


def matte(size, polygons):
    layer = Image.new("L", size)
    pen = ImageDraw.Draw(layer)
    for polygon in polygons:
        if polygon:
            pen.polygon(polygon, fill=255)
    return np.asarray(layer) > 0


def clean_native(image, view):
    # Sample on the destination pixel centres. A small box prefilter prevents subpixel
    # outlines from becoming isolated flecks when the roughly 700px source is reduced.
    shrink = 3
    small = image.reduce(shrink)
    step = view.source_height / view.native_height / shrink
    ox, oy = ORIGIN
    sx, sy = view.feet
    raw = small.transform(CELL, Image.Transform.AFFINE,
                          (step, 0, sx / shrink - (ox + .5) * step,
                           0, step, sy / shrink - (oy + .5) * step),
                          Image.Resampling.NEAREST)
    rgba = np.array(raw)
    source_x = sx + (np.arange(CELL[0]) - ox) * step * shrink
    in_view = (source_x < image.width // 2) == (sx < image.width // 2)
    solid = (rgba[:, :, 3] >= 140) & in_view[None, :]
    rgba[~solid] = 0
    rgba[solid, 3] = 255
    # Quantize only covered pixels, so blank atlas padding never consumes the palette.
    pixels = rgba[solid, :3].copy()
    palette = Image.fromarray(pixels[None]).quantize(colors=92, method=Image.Quantize.MEDIANCUT,
                                                     dither=Image.Dither.NONE)
    muted = np.asarray(palette.convert("RGB"))[0].copy()
    # Keep sparse painted accents (vent LEDs, warm edges, and jade) out of the
    # cloth-dominated median cut; these sometimes occupy only three texels.
    chroma = np.ptp(pixels.astype(int), axis=1)
    vivid = chroma > 46
    muted[vivid] = pixels[vivid]
    rgba[solid, :3] = muted
    return rgba


def skin_pixels(rgba):
    rgb = rgba[:, :, :3].astype(int)
    return (rgb[:, :, 0] > 93) & (rgb[:, :, 0] > rgb[:, :, 1] * 1.13) & (rgb[:, :, 1] > rgb[:, :, 2] * 1.07)


def nearest_patch(rgba, hole, samples):
    """Extend only pigment hidden underneath hands/stock from neighbouring painted texels."""
    ys, xs = np.nonzero(samples)
    if len(ys) == 0:
        return
    for y, x in zip(*np.nonzero(hole)):
        pick = np.argmin((ys - y) ** 2 + (xs - x) ** 2)
        rgba[y, x] = rgba[ys[pick], xs[pick]]


def separate(view, sources):
    art = clean_native(sources[view.file], view)
    hand = np.zeros_like(art)
    held = np.zeros_like(art)
    to_native = lambda poly: [view.point(point) for point in poly]
    hand_mask = matte(CELL, [to_native(p) for p in view.fingers]) & skin_pixels(art)
    hand[hand_mask] = art[hand_mask]
    if view.weapon:
        # A rail vent is smaller than one output pixel in the end-on views.
        # Integrate cyan coverage from the original painted chip, then snap its
        # brightest source texel to the destination grid without diffusing a halo.
        lx, ly = view.point(view.light)
        scale = view.source_height / view.native_height
        raw = np.asarray(sources[view.file])
        for yy in range(ly-2, ly+3):
            for xx in range(lx-3, lx+4):
                sx = view.feet[0] + (xx - ORIGIN[0]) * scale
                sy = view.feet[1] + (yy - ORIGIN[1]) * scale
                patch = raw[round(sy-scale/2):round(sy+scale/2), round(sx-scale/2):round(sx+scale/2)]
                rgb = patch[:,:,:3].astype(int)
                luminous = (rgb[:,:,1] > 145) & (rgb[:,:,2] > 138) & (rgb[:,:,1] - rgb[:,:,0] > 80)
                if luminous.mean() >= 0.12 and art[yy,xx,3]:
                    art[yy,xx,:3] = np.max(patch[luminous,:3], axis=0)
        item_mask = matte(CELL, [to_native(view.weapon)]) & (art[:, :, 3] != 0)
        held[item_mask] = art[item_mask]
        hidden_grip = np.zeros_like(item_mask)
        gx, gy = view.point(view.right)
        hidden_grip[gy, gx] = hand_mask[gy, gx]
        nearest_patch(held, (item_mask & hand_mask) | hidden_grip, item_mask & ~hand_mask & ~skin_pixels(held))
        garment = matte(CELL, [to_native(view.cloth)])
        art[item_mask & ~hand_mask] = 0
        nearest_patch(art, garment & item_mask & ~hand_mask, (art[:, :, 3] != 0) & ~skin_pixels(art) & garment)
    if view.file == "lujin":
        grade_amber(art, view.point(view.right), view.point(view.light))
    return art, hand, held


def grade_amber(pixels, grip, tip):
    """Recover the hot enamel and black spine at the small, in-game display size."""
    rgb = pixels[:, :, :3].astype(float)
    y, x = np.indices(pixels.shape[:2])
    r, g, b = rgb.transpose(2, 0, 1)
    # Restrict grading to the blade, leaving face, hand wraps, and piping untouched.
    bounds = (x > grip[0]+2) & (x <= tip[0]+6) & (y >= grip[1]-3) & (y <= tip[1]+5)
    lit = bounds & (r > 143) & (r > b * 2.0) & (r > g * 1.3) & (pixels[:,:,3] != 0)
    heat = np.clip((r[lit]-143)/102, 0, 1)
    pixels[lit,0] = np.rint(225 + 30*heat)
    pixels[lit,1] = np.clip(g[lit]*1.20 + 16*heat, 0, 243)
    pixels[lit,2] = np.clip(b[lit] + 13*heat, 0, 110)


# Four breathing keys, a contact/passing walk cycle, anticipation/follow-through,
# raised guard, and recoil. Translation is in native pixels at the measured landmarks.
# head, chest, dominant wrist, near boot, far boot, coat hem
KEYS = (
    ((0, 0), (0, 0), (0, 0), (0, 0), (0, 0), (0, 0)),
    ((0, -1), (0, 0), (0, -1), (0, 0), (0, 0), (1, 0)),
    ((0, -1), (0, -1), (1, -1), (0, 0), (0, 0), (0, 0)),
    ((0, 0), (0, 0), (1, 0), (0, 0), (0, 0), (-1, 0)),
    ((1, 1), (1, 1), (2, 0), (3, -2), (-3, 0), (-2, -1)),
    ((1, -1), (1, -1), (0, -2), (1, -1), (-1, 0), (-1, 0)),
    ((1, 1), (1, 1), (-2, 1), (-3, 0), (3, -2), (2, -1)),
    ((1, -1), (1, -1), (0, -1), (-1, 0), (1, -1), (1, 0)),
    ((-2, 1), (-2, 1), (-4, -5), (0, 0), (-2, 0), (1, -2)),
    ((4, 2), (3, 1), (6, -3), (-2, -1), (4, 0), (-3, -2)),
    ((-1, 1), (-1, 1), (-3, -7), (0, 0), (2, 0), (-1, 0)),
    ((-4, 2), (-3, 2), (-3, 1), (0, 0), (-1, -1), (2, -1)),
)


def displacement(view, col, stance):
    head, chest, wrist, boot_a, boot_b, hem = KEYS[col]
    if stance == "carbine_2h":
        # The entire two-hand assembly shares a translation, including the barrel.
        wrist = (-2, 1) if col == 9 else chest
    points = [view.point(view.head), (56, 60), view.point(view.right),
              *[view.point(b) for b in view.boots], (47, 86), view.point(view.left)]
    deltas = [head, chest, wrist, boot_a, boot_b, hem, wrist if stance == "carbine_2h" else chest]
    if view.light and stance != "carbine_2h":
        points.append(view.point(view.light))
        deltas.append(wrist)
    if view.muzzle:
        points.append(view.point(view.muzzle))
        deltas.append(wrist)
    points = np.asarray(points, np.float32)
    deltas = np.asarray(deltas, np.float32)
    # Inverse, distance-weighted skinning on the artist's pixels avoids cracks
    # between the generated cuff and wrist when a boot lifts or a shoulder turns.
    y, x = np.indices((CELL[1], CELL[0]), dtype=np.float32)
    destination = points + deltas
    weights = 1.0 / (1.0 + (x[:, :, None] - destination[:, 0])**2
                     + (y[:, :, None] - destination[:, 1])**2)**2
    movement = weights @ deltas / weights.sum(axis=2)[:, :, None]
    ix = np.rint(x - movement[:, :, 0]).astype(int).clip(0, CELL[0]-1)
    iy = np.rint(y - movement[:, :, 1]).astype(int).clip(0, CELL[1]-1)
    def moved(point):
        u, v = view.point(point)
        score = 1.0 / (1.0 + np.sum((points - (u, v))**2, axis=1))**2
        return list(np.rint((u, v) + score @ deltas / score.sum()).astype(int).tolist())
    return iy, ix, moved


def material(images, filename, sheet, emit):
    from build_b2_pixel_assets import normal_map
    rgba = np.asarray(sheet)
    lightness = np.asarray(sheet.convert("L"), float)
    relief = np.where(rgba[:, :, 3], 24 + lightness * .54, 0).astype(np.uint8)
    normal = filename.replace(".png", "_n.png")
    emission = filename.replace(".png", "_e.png")
    images[filename] = sheet
    images[normal] = normal_map(Image.fromarray(relief))
    images[emission] = emit
    return {"albedo": filename, "normal": normal, "emission": emission, "size_px": list(sheet.size)}


def glow_mask(rgba, color, centre=None):
    rgb = rgba[:, :, :3].astype(int)
    r, g, b = rgb.transpose(2, 0, 1)
    if color == "amber":
        lit = (r > 198) & (g > 93) & (r > b * 2.4)
    elif color == "crimson":
        lit = (r > 182) & (r > g * 1.3) & (r > b * 1.5)
    elif color == "cyan":
        lit = (g > 135) & (b > 118) & (g > r * 1.13)
    else:
        lit = np.zeros(r.shape, bool)
    if centre is not None:
        y, x = np.indices(lit.shape)
        lit &= ((x-centre[0])**2 + (y-centre[1])**2 < 11**2)
    lit &= rgba[:, :, 3] == 255
    result = np.zeros_like(rgba)
    result[lit] = rgba[lit]
    return Image.fromarray(result)


def pack_stance(images, key, filename, pieces):
    size = CELL[0] * 12, CELL[1] * 4
    sheet = Image.new("RGBA", size)
    hands = Image.new("RGBA", size)
    emission = Image.new("RGBA", size)
    sockets = {}
    for row, (direction, (view, mirror)) in enumerate(zip(DIRECTIONS, STANCES[key])):
        art, front, _ = pieces[id(view)]
        sockets[direction] = []
        for col in range(12):
            iy, ix, moved = displacement(view, col, key)
            body_pixels, fingers = art[iy, ix], front[iy, ix]
            def point(xy):
                x, y = moved(xy)
                return [CELL[0]-1-x if mirror else x, y]
            markers = {"right": point(view.right), "left": point(view.left)}
            if view.light:
                markers["light"] = point(view.light)
            if mirror:
                body_pixels, fingers = body_pixels[:, ::-1], fingers[:, ::-1]
            at = col * CELL[0], row * CELL[1]
            sheet.paste(Image.fromarray(body_pixels), at)
            hands.paste(Image.fromarray(fingers), at)
            color = {"lujin": "amber", "inspector": "crimson"}.get(key, "")
            emission.paste(glow_mask(body_pixels, color, markers.get("light")), at)
            sockets[direction].append(markers)
    record = material(images, filename, sheet, emission)
    record.update({"cell_size_px": list(CELL), "grid_size_cells": [12,4], "origin_px": list(ORIGIN),
                   "animation_columns": ANIMATIONS.copy(), "direction_rows": dict(zip(DIRECTIONS, range(4))),
                   "frame_hand_sockets_px": sockets, "torso_offset_px": [0, -51 if key == "inspector" else -41]})
    if key in ("melee_1h", "carbine_2h"):
        name = filename.replace("_sheet", "_hand_front")
        record["hand_front"] = material(images, name, hands, Image.new("RGBA", size))
    return record


def extract_blade(sources, view, polygon, grip, hidden, clone, tip):
    art = clean_native(sources[view.file], view)
    mask = matte(CELL, [[view.point(p) for p in polygon]])
    fragment = np.zeros_like(art)
    fragment[mask] = art[mask]
    # The hilt under the painted fingers is hidden in the turnaround. Continue
    # the visible wrap only across that small occluded interval of the grip.
    conceal = matte(CELL, [[view.point(p) for p in hidden]]) & mask
    cx, cy = view.point(clone)
    fragment[conceal] = art[cy, cx]
    return fragment, {"grip_pivot_px": view.point(grip), "light_offset_px": view.point(tip)}


def pack_weapons(images, sources, pieces):
    jade = View("linche_jade",(450, 813), 700, 74, (409,505), (0,0), (0,0), ())
    sword = extract_blade(sources, jade,
        [(347,489),(355,480),(371,482),(380,493),(431,515),(451,510),(466,498),(477,502),
         (473,515),(469,525),(717,669),(725,679),(709,677),(457,548),(451,555),(441,559),
         (430,558),(439,538),(436,526),(374,506),(365,511),(350,505),(346,497)],
        (409,507), [(375,490),(439,512),(436,527),(371,507)], (374,499), (681,650))
    # Retain the sword artist's tapered silhouette and fuller at the concept's
    # 3–4 px body width. Enlarge across its axis only, leaving hilt and length intact.
    blade, _ = sword
    start = np.array(jade.point((466, 534)))
    unit = np.array((.89, .455))
    unit /= np.linalg.norm(unit)
    normal = np.array((-unit[1], unit[0]))
    yy, xx = np.indices(blade.shape[:2])
    coords = np.stack((xx, yy), axis=-1) - start
    along, across = coords @ unit, coords @ normal
    area = (along >= 0) & (np.abs(across) <= 5)
    lookup = np.rint(start + along[:,:,None]*unit + across[:,:,None]*normal/1.65).astype(int)
    blade[area] = blade[lookup[:,:,1].clip(0,CELL[1]-1)[area],lookup[:,:,0].clip(0,CELL[0]-1)[area]]
    knife = extract_blade(sources, LU_FRONT,
        [(631,435),(645,427),(687,443),(699,438),(699,419),(710,413),(723,419),
         (734,428),(739,442),(813,480),(831,517),(831,525),(809,523),(723,482),
         (710,487),(695,482),(692,470),(633,450)],
        (672,447), [(642,429),(697,447),(692,464),(639,450)], (638,446), (801,501))
    grade_amber(knife[0], knife[1]["grip_pivot_px"], knife[1]["light_offset_px"])
    sprites = [("weapon_sword", "melee_1h", "cyan", sword),
               ("weapon_tactical", "melee_1h", "amber", knife)]
    for id_, view in (("weapon_cyber", CARBINE_SIDE), ("weapon_cyber_down", CARBINE_DOWN),
                      ("weapon_cyber_up", CARBINE_UP)):
        sprites.append((id_, "carbine_2h", "cyan", (pieces[id(view)][2],
                        {"grip_pivot_px": view.point(view.right), "support_pivot_px": view.point(view.left),
                         "light_offset_px": view.point(view.light), "muzzle_px": view.point(view.muzzle)})))
    sheet = Image.new("RGBA", (len(sprites)*WEAPON_CELL[0], WEAPON_CELL[1]))
    emission = Image.new("RGBA", sheet.size)
    cells = []
    for i, (id_, stance, color, (rgba, marks)) in enumerate(sprites):
        art = Image.fromarray(rgba)
        bounds = art.getbbox()
        # Keep the anatomical pivots inside the atlas even in a foreshortened rear view.
        x = min(bounds[0], *(p[0] for p in marks.values())) - 1
        y = min(bounds[1], *(p[1] for p in marks.values())) - 1
        fragment = art.crop((x, y, x + WEAPON_CELL[0], y + WEAPON_CELL[1]))
        sheet.paste(fragment, (i*WEAPON_CELL[0], 0))
        emission.paste(glow_mask(np.asarray(fragment), color), (i*WEAPON_CELL[0], 0))
        entry = {key: [pos[0]-x, pos[1]-y] for key, pos in marks.items()}
        entry.update({"id": id_, "stance": stance, "light_color": color, "cell": [i, 0],
                      "rect_px": [i*WEAPON_CELL[0], 0, *WEAPON_CELL]})
        cells.append(entry)
    for cell, (catalog, name, style) in zip(cells, (
        ("eq_bronze_sword", "宵练古铜法剑", "jian"),
        ("eq_heavy_blade", "裂脊 HF-09 破甲短枪刃", "thermal"),
        ("eq_cyber_disruptor", "T017-C 电磁卡宾", "rail"),
    )):
        cell.update({"catalog_id": catalog, "display_name": name, "combat_style": style})
    cells[0]["motes"] = True
    cells[2]["direction_cells"] = {"down":"weapon_cyber_down", "up":"weapon_cyber_up"}
    record = material(images, "weapons_pixel.png", sheet, emission)
    record.update({"cell_size_px": list(WEAPON_CELL), "grid_size_cells": [len(cells),1], "cells": cells})
    return record


def build_actors(images, manifest):
    """In-memory builder; only the coordinator's normal asset-build command publishes files."""
    views = {id(view): view for configs in STANCES.values() for view, _ in configs}
    names = {v.file for v in views.values()} | {"linche_jade"}
    sources = {}
    for name in names:
        with Image.open(SOURCE / (name + ".png")) as image:
            sources[name] = image.convert("RGBA")
    pieces = {identifier: separate(view, sources) for identifier, view in views.items()}
    characters = manifest["characters"]
    melee = pack_stance(images, "melee_1h", "linche_sheet.png", pieces)
    ranged = pack_stance(images, "carbine_2h", "linche_carbine_sheet.png", pieces)
    characters["linche"] = {**melee, "stances": {"melee_1h": melee, "carbine_2h": ranged}}
    for actor in ("lujin", "inspector"):
        record = pack_stance(images, actor, actor+"_sheet.png", pieces)
        record["integrated_equipment"] = ({"right":"weapon_tactical"} if actor == "lujin" else
                                          {"right":"boss_lantern","left":"boss_shears"})
        characters[actor] = record
    manifest["weapons"] = pack_weapons(images, sources, pieces)
