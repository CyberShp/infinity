"""Rectify the painted tunnel and light pools onto the inspection platform's native grid."""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from compact_grid import NORTH_LIP_Y0, ORIGIN, SOUTH_LIP_Y0, TILE_SIZE, WORLD_SIZE

# Native (720 x 450) coordinates traced from the original painted plate.
# Sample these cutouts with precisely the same coordinates as the wet stone.


SHORELINES = [
    [(109,378),(120,375),(132,374),(137,370),(159,367),(168,367),(177,360),
     (183,361),(189,355),(210,353),(216,355),(241,355),(246,358),(255,360),
     (261,364),(252,367),(247,366),(240,372),(231,372),(229,376),(216,379),
     (224,382),(215,385),(210,389),(202,389),(193,393),(176,397),(171,402),
     (152,405),(147,403),(138,405),(129,401),(142,396),(136,393),(129,392),
     (124,388),(115,386)],
    [(297,330),(303,325),(316,322),(311,319),(314,315),(305,315),(313,311),
     (326,307),(337,307),(341,302),(348,302),(349,298),(361,298),(367,301),
     (380,301),(385,304),(390,305),(406,309),(402,312),(389,315),(387,318),
     (396,321),(389,325),(379,326),(369,333),(353,334),(350,340),(339,340),
     (333,337),(319,337),(318,334),(304,334)],
    [(395,293),(402,289),(411,289),(419,282),(431,279),(428,277),(444,269),
     (452,271),(460,268),(467,268),(465,263),(483,261),(496,265),(506,265),
     (515,269),(519,274),(513,275),(503,281),(497,280),(491,285),(479,288),
     (475,293),(465,295),(461,300),(445,307),(434,306),(423,312),(413,309),
     (410,306),(400,305),(403,300),(397,299)],
    [(557,241),(559,234),(565,232),(566,225),(577,220),(585,219),(592,214),
     (584,212),(590,207),(604,205),(613,208),(621,206),(626,211),(640,214),
     (633,219),(627,223),(622,222),(615,226),(620,229),(617,237),(625,240),
     (621,246),(613,248),(613,254),(605,257),(598,265),(588,268),(585,262),
     (588,257),(580,255),(580,248),(568,247)],
]

WET_STREAKS = {
    0: [
        [(273,345),(279,346),(284,350),(283,357),(291,361),(286,369),
         (284,376),(280,378),(284,382),(278,391),(269,391),(268,383),
         (262,379),(265,373),(263,366),(260,362),(265,352)],
        [(260,397),(272,394),(282,397),(286,402),(301,404),(296,413),
         (286,419),(278,428),(269,435),(256,431),(255,424),(247,422),
         (250,414),(253,410)],
    ],
    2: [
        [(404,301),(417,299),(425,304),(423,310),(418,314),(418,321),
         (427,327),(430,337),(424,341),(427,348),(417,351),(410,350),
         (404,345),(395,344),(392,336),(390,330),(395,325),(398,324),
         (396,319),(399,311)],
    ],
}


def _source_coordinates(x, depth):
    """Use separate surveyed boundaries for the tunnel, stone and the near rail bed."""
    # In the perspective painting the two lips converge. The door at the far
    # right meets the stone a little beyond the end of the painted north curb.
    far = 350.0 - 0.437 * x
    near = 683.0 - 0.625 * x
    doorway_sill = 80 + 0.23 * (x - 600)
    deck_start = np.where(x > 600, np.maximum(far, doorway_sill), far)
    deck_end = near - 22.0  # sample bare stone inside the old southern tactile strip
    span = SOUTH_LIP_Y0 - NORTH_LIP_Y0
    deck_y = deck_start + 6.0 + (deck_end - deck_start - 6.0) * depth / span
    # At the lower left, part of the new orthographic deck is just outside
    # the art crop. Reflect its wet stone across the crop instead of stretching it.
    deck_y = np.minimum(deck_y, 2 * (WORLD_SIZE[1] - 1) - deck_y)
    # The measured running rails do not share a vanishing point at infinity
    # in the original painting. Place each steel head on its own constant-
    # depth line; keep the actual rail, sleepers, rust, glints and the bogies.
    north_edge = 338 - .437 * x
    north_near_rail = 318 - .428 * x
    north_far_rail = 278 - .411 * x
    opposite_fascia = 249 - .398 * x
    tunnel_y = np.where(
        depth > -20, north_edge + (north_near_rail - north_edge) * (-depth / 20),
        np.where(depth > -60,
                 north_near_rail + (north_far_rail - north_near_rail) * ((-depth - 20) / 40),
                 np.where(depth > -89,
                          north_far_rail + (opposite_fascia - north_far_rail) * ((-depth - 60) / 29),
                          opposite_fascia + depth + 89)))
    trench = depth - span
    fascia = 714 - .653 * x
    inner_rail = 822 - .733 * x
    outer_rail = 942 - .817 * x
    south_y = np.where(trench < 52, fascia + (inner_rail - fascia) * (trench / 52),
                       inner_rail + (outer_rail - inner_rail) * ((trench - 52) / 48))
    # The very bottom crop does not expose the next sleeper in the painting.
    # Borrow stone further along *that rail*, preserving its transverse position.
    pitch = np.interp(trench, [0, 52, 100], [.653, .733, .817])
    # The visible original timber ends advance 26 px along the line. Reproject
    # their painted cross ties with the bed before borrowing a full sleeper.
    sleeper = 26
    dx = np.rint(.22 * np.maximum(0, trench - 24)).astype(int)
    dx -= sleeper * np.maximum(0, np.ceil((x + dx - WORLD_SIZE[0] + 1) / sleeper)).astype(int)
    continuation = sleeper * np.maximum(0, np.ceil((south_y - dx * pitch - 448) / (sleeper * pitch))).astype(int)
    dx = np.where(trench > 0, np.minimum(WORLD_SIZE[0] - 1 - x, dx + continuation), 0)
    source_y = np.where(depth < 0, tunnel_y, np.where(depth < span, deck_y, south_y - dx * pitch))
    return x + dx, np.clip(np.rint(abs(source_y)).astype(int), 0, WORLD_SIZE[1] - 1)


def _water_masks(x, source_y, depth):
    masks = []
    occupied = np.zeros(depth.shape, dtype=bool)
    for i, shoreline in enumerate(SHORELINES):
        traced = Image.new("L", WORLD_SIZE)
        draw = ImageDraw.Draw(traced)
        draw.polygon(shoreline, fill=255)
        for streak in WET_STREAKS.get(i, []):
            draw.polygon(streak, fill=255)
        wet = np.asarray(traced)[source_y, x] > 0
        if i == 0:
            # A thin tongue joins the old casting seam where the ceiling leaks.
            local = Image.new("L", WORLD_SIZE)
            ImageDraw.Draw(local).polygon(
                [(264,374),(259,367),(262,357),(269,354),(271,348),(278,346),
                 (279,340),(285,336),(291,337),(292,340),(289,343),(287,349),
                 (282,352),(284,358),(276,361),(275,369),(270,371)], fill=255)
            wet |= np.asarray(local) > 0
        wet &= (depth >= 17) & (depth < SOUTH_LIP_Y0 - NORTH_LIP_Y0 - 17) & ~occupied
        occupied |= wet
        masks.append(Image.fromarray(np.where(wet, 255, 0).astype(np.uint8)))
    return masks


def _stone(source, sx, sy, along, depth, masks):
    # A low-pass of the perspective painting keeps the actual light from the
    # train and the wet concrete. It removes the obsolete angled tile joins.
    polished = source.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(2.5))
    stone = np.asarray(polished, dtype=np.float32)[sy, sx].copy()
    # Compress the brightest painted amber spill before it meets the stone,
    # keeping the attention on the active figures, train windows and signage.
    warm_spill = np.clip((stone[:,:,0] - stone[:,:,2] - 15) / 90, 0, 1)
    stone *= (1 - .14 * warm_spill[:,:,None])
    rng = np.random.default_rng(948)
    shape = depth.shape
    pixels = rng.normal(0, 1.5, shape).astype(np.float32)

    def grain(cell):
        noise = rng.integers(0, 255, size=(WORLD_SIZE[1] // cell + 1, WORLD_SIZE[0] // cell + 1),
                             dtype=np.uint8)
        return np.asarray(Image.fromarray(noise).resize(WORLD_SIZE, Image.Resampling.BILINEAR),
                          dtype=np.float32) / 127.5 - 1

    # Per-slab patina is independent of the broad illumination. Finer clusters
    # catch the light only on raised grains, the two high-facing mortar shoulders.
    unit = TILE_SIZE[1]
    u, v = depth // unit, along // unit
    slab = ((u * 167 + v * 71 + u * v * 19) % 12 - 5.5) * .45
    patina = 3.1 * grain(11) + 5.9 * grain(4) + 4.0 * grain(2) + pixels
    flecks = (pixels > 2.7) & (patina > 4)
    patina[flecks] += 8.5
    # Re-sample short strokes of real aggregate inside the original tile
    # faces. A different registration per slab breaks up the broad light pools.
    original = np.asarray(source, dtype=np.float32)
    soft = np.asarray(polished, dtype=np.float32)
    material_x = 310 + (sx + u * 29 + v * 31) % 110
    material_y = 308 + (sy + u * 7 - v * 13) % 72
    detail = (original[material_y, material_x] - soft[material_y, material_x]).mean(axis=2)
    patina += np.clip(detail, -16, 16) * .57
    # Chipped arrises and short hairline fissures stay attached to their slab.
    cross, length = depth % unit, along % unit
    tile_seed = u * 29 + v * 17
    chipped = (tile_seed % 5 == 0) & (cross + length < 5 + tile_seed % 4)
    patina[chipped] -= 7
    crack = ((tile_seed % 8 == 1) & (cross > unit // 2) &
             (length == (cross // 3 + (cross // 7) % 2 + tile_seed) % 22))
    patina[crack] -= 12
    shadow = (depth % unit == 0) | (along % unit == 0)
    bevel = (depth % unit == 1) | (along % unit == unit - 1)
    weather = .65 + .35 * grain(5)
    wear = slab + patina - shadow * (14 + 5 * weather) + (~shadow & bevel) * (5 * weather)
    stone += wear[:, :, None]
    # The pigment under a puddle stays visible through the transparent sheet
    # of water, including the actual tile joint directly beneath it.
    wet = np.logical_or.reduce([np.asarray(mask) > 0 for mask in masks])
    mirror = np.asarray(source, dtype=np.float32)[sy, sx]
    spec = np.clip(mirror - soft[sy, sx], -13, 20)
    stone[wet] = stone[wet] * np.array([.83,.88,.89]) + np.array([0,3,5]) + spec[wet] * .67
    rim = wet & ~np.roll(wet, 1, axis=0) & (patina > 0)
    stone[rim] += np.array([7,12,12])
    return stone


def _paint_safety_edge(plate, across, along, far, x):
    """600 mm tactile sections, checker curbs and drainage laid in station coordinates."""
    pad = along % 16
    # Broken paint and joint wear follow each physical section rather than
    # making a uniform bright yellow line across the entire illustration.
    grain = (((along * 17 + across * 29 + x * 11) % 19) - 9) * .75
    wear = ((along // 16 * 17) % 13) - 6 + grain
    light = 7 * np.sin((along + 41) / 61)
    shade = np.array([143,112,61]) if far else np.array([166,127,67])
    stone_lip = (across >= 0) & (across < 4)
    hazard = (along // 9 % 2) == 0
    cap = np.where(hazard[:,:,None], [142,110,61], [42,49,46]).astype(np.float32)
    cap += (grain + (across == 0) * 16 - (across == 3) * 11)[:,:,None]
    plate[stone_lip] = cap[stone_lip]
    panel = (across >= 4) & (across <= 15)
    # Buried edge and shallow interruptions between individual cast plates.
    grout = (pad == 0) | (across == 4) | (across == 15)
    bevel = (pad == 1) | (across == 5)
    backing = shade + (wear + light - 26 * grout + 7 * (~grout & bevel))[:,:,None]
    plate[panel] = backing[panel]
    # Directional ribs on the boarding side, raised anti-slip studs on the other.
    interior = panel & (pad > 1) & (pad < 15) & (across > 5) & (across < 15)
    if far:
        raised = interior & (along % 5 < 2) & ((across - 6) % 4 == 0)
        shadow = interior & (along % 5 < 2) & ((across - 7) % 4 == 0)
    else:
        raised = interior & ((across - 7) % 3 == 0)
        shadow = interior & ((across - 8) % 3 == 0)
    plate[raised] += [28,22,12]
    plate[shadow] -= [21,19,12]


def _drains(plate, along, depth):
    # Cast-iron trench inlets sit on the inside of the tactile paving. Each
    # set of slats is parallel to an actual floor axis, with four countersunk bolts.
    for station, cross in ((174, 22), (510, 22), (192, 262)):
        u, v = along - station, depth - cross
        frame = (u >= 0) & (u < 25) & (v >= 0) & (v < 10)
        edge = (u == 0) | (v == 0)
        panel = (u >= 2) & (u < 23) & (v >= 2) & (v < 8)
        slots = panel & (u % 4 < 2)
        bolts = ((u == 2) | (u == 22)) & ((v == 1) | (v == 8))
        plate[frame] = .38 * plate[frame] + [25,37,38]
        plate[frame & edge] += [18,19,16]
        plate[slots] = .30 * plate[slots] + [6,10,12]
        plate[bolts] += [24,23,17]


def build_platform(source):
    """Return native RGBA plate, train-window emission mask and four reflection masks."""
    # Downsample the existing hand-painted architecture once. All subsequent
    # compositing and all geometry run on the actual 720 x 450 pixel grid.
    src = source.convert("RGB").resize(WORLD_SIZE, Image.Resampling.BOX)
    src = src.filter(ImageFilter.UnsharpMask(radius=.8, percent=70, threshold=2))
    y, x = np.indices((WORLD_SIZE[1], WORLD_SIZE[0]))
    depth = y - ORIGIN[1] + (x - ORIGIN[0]) // 2
    along = (x - ORIGIN[0]) // 2 - (y - ORIGIN[1])
    span = SOUTH_LIP_Y0 - NORTH_LIP_Y0
    sx, sy = _source_coordinates(x, depth)
    masks = _water_masks(x, sy, depth)
    plate = np.asarray(src, dtype=np.float32)[sy, sx].copy()
    paving = _stone(src, sx, sy, along, depth, masks)
    deck = (depth >= 0) & (depth <= span)
    plate[deck] = paving[deck]
    _paint_safety_edge(plate, depth, along, True, x)
    _paint_safety_edge(plate, span - depth, along, False, x)
    _drains(plate, along, depth)
    out = Image.fromarray(np.clip(plate, 0, 255).astype(np.uint8))
    out = out.quantize(colors=248, dither=Image.Dither.NONE).convert("RGBA")
    red, green, blue = np.asarray(out, dtype=np.int16)[:,:,:3].transpose(2,0,1)
    windows = ((depth < -95) & (x > 160) & (x < 604) &
               (sy < 177 - .26 * (x - 149)) & (red > 134) & (red - blue > 54) &
               (green > blue + 22))
    return out, windows, masks
