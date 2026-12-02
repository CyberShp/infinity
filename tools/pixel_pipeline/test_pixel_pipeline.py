"""Verify the packed Station Zero production artwork entirely in memory."""

import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

import build_b2_pixel_assets as pipeline


def texture_records(value):
    if isinstance(value, dict):
        if "albedo" in value:
            yield value
        for child in value.values():
            yield from texture_records(child)
    elif isinstance(value, list):
        for child in value:
            yield from texture_records(child)


def crop_at(image, rect):
    x, y, width, height = rect
    return image.crop((x, y, x + width, y + height))


class StationArtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.images, cls.manifest = pipeline.build_assets()

    def test_packed_files_match_in_memory_build(self):
        shipped = json.loads((pipeline.DEFAULT_OUT / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(shipped, self.manifest)
        self.assertEqual(shipped["schema_version"], 2)
        self.assertEqual(shipped["logical_size_px"], [720, 450])
        self.assertEqual(shipped["display_scale"], 2)
        self.assertEqual(shipped["texture_filter"], "nearest")
        self.assertEqual(shipped["normal_encoding"]["positive_y"], "up")
        files = set()
        for record in texture_records(shipped):
            for channel in ("albedo", "normal", "emission"):
                if channel not in record:
                    continue
                name = record[channel]
                self.assertEqual(self.images[name].size, tuple(record["size_px"]), name)
                files.add(name)
        self.assertEqual(files, set(self.images))
        for name, actual in self.images.items():
            with self.subTest(file=name), Image.open(pipeline.DEFAULT_OUT / name) as saved:
                self.assertEqual((saved.mode, saved.size), (actual.mode, actual.size))
                self.assertEqual(saved.tobytes(), actual.tobytes())

    def test_hard_alpha_and_aligned_light_maps(self):
        records = {r["albedo"]: r for r in texture_records(self.manifest)}
        for filename, record in records.items():
            with self.subTest(file=filename):
                albedo = np.asarray(self.images[filename])
                covered = albedo[:, :, 3] > 0
                self.assertTrue(np.isin(albedo[:, :, 3], [0, 255]).all())
                self.assertTrue(covered.any())
                normal = np.asarray(self.images[record["normal"]])
                self.assertTrue(np.all(normal[~covered] == (128, 128, 255)))
                unit = normal.astype(np.float32) / 127.5 - 1.0
                self.assertTrue(np.all(unit[:, :, 2] > 0))
                np.testing.assert_allclose(np.linalg.norm(unit, axis=2), 1, atol=0.008)
                if "emission" in record:
                    emission = np.asarray(self.images[record["emission"]])
                    self.assertFalse(np.any(emission[~covered, 3]))
                    self.assertFalse(np.any(emission[emission[:, :, 3] == 0, :3]))

    def test_portraits_and_effects_have_integer_isolated_cells(self):
        for group, size, cols, rows in (("portraits", 64, 3, 1), ("vfx", 32, 6, 2)):
            record = self.manifest[group]
            self.assertEqual(record["size_px"], [cols * size, rows * size])
            cells = []
            for i, entry in enumerate(record["cells"]):
                self.assertEqual(entry["rect_px"], [(i % cols) * size, (i // cols) * size, size, size])
                im = crop_at(self.images[record["albedo"]], entry["rect_px"])
                self.assertGreater(len(np.unique(np.asarray(im).reshape(-1, 4), axis=0)), 4)
                self.assertIsNotNone(im.getbbox())
                cells.append(im.tobytes())
            self.assertEqual(len(set(cells)), cols * rows)
        portraits = self.manifest["portraits"]
        self.assertEqual([c["id"] for c in portraits["cells"]], ["linche", "lujin", "inspector"])

    def test_platform_covers_native_frame_and_masks_stay_on_plate(self):
        props = self.manifest["props"]
        plate = self.images[props["station_plate"]["albedo"]]
        self.assertEqual(plate.size, (720, 450))
        self.assertEqual(plate.getchannel("A").getextrema(), (255, 255))
        self.assertEqual(props["gantry_sign"]["inscription"], "B2 零号站台")
        for name in ("gantry_sign", "pillar_left", "station_plate"):
            self.assertIsNotNone(self.images[props[name]["emission"]].getbbox())
        waters = [record for name, record in props.items() if name.startswith("puddle_")]
        self.assertEqual(len(waters), 4)
        for rec in waters:
            x, y = np.subtract(rec["at_px"], rec["anchor_px"])
            w, h = rec["size_px"]
            self.assertTrue(0 <= x < x+w <= plate.width and 0 <= y < y+h <= plate.height)
            water = np.asarray(self.images[rec["albedo"]])
            wet = water[:,:,3] > 0
            self.assertTrue(wet.any() and not wet.all())
            np.testing.assert_array_equal(water[wet], np.asarray(plate)[y:y+h,x:x+w][wet])
            yy, xx = np.nonzero(wet)
            depth = yy+y+(xx+x)//2
            layout = self.manifest["station_layout"]
            self.assertGreater(depth.min(), layout["north_lip_y0"]+15)
            self.assertLess(depth.max(), layout["south_lip_y0"]-15)

    def test_furniture_ruler_footprints_and_attachments(self):
        props, layout = self.manifest["props"], self.manifest["station_layout"]
        furniture = {p["id"]: p for p in layout["placements"]}
        self.assertEqual(set(furniture), {"pillar_left", "pillar_right", "gantry_sign",
                                          "bench", "luggage", "fire_extinguisher"})
        ref = layout["height_reference"]
        lin = self.manifest["characters"]["linche"]["stances"]["melee_1h"]
        w,h = lin["cell_size_px"]
        x,y = ref["idle_column"]*w, lin["direction_rows"][ref["direction"]]*h
        box = self.images[ref["sheet"]].crop((x,y,x+w,y+h)).getchannel("A").getbbox()
        self.assertEqual((box[1],box[3]), (ref["crown_y_px"],ref["sole_y_px"]))
        ruler = (box[3]-box[1])/1.76
        self.assertAlmostEqual(layout["height_px_per_meter"], ruler)
        self.assertEqual((layout["axis_u_px"],layout["axis_v_px"]), ([32,16],[-32,16]))
        for name,rec in props.items():
            with self.subTest(prop=name):
                points = np.array(rec["footprint_polygon_px"])
                anchor = rec["anchor_px"]
                np.testing.assert_array_equal(points[points[:,1].argmax()], anchor)
                edges = np.roll(points,-1,axis=0) - points
                np.testing.assert_array_equal(abs(edges[:,0]), 2*abs(edges[:,1]))
                lengths = np.rint(16*np.array(rec["footprint_tiles"])).astype(int)
                np.testing.assert_array_equal(abs(edges[:2,1]), lengths)
                self.assertEqual(round(rec["height_m"]*ruler),rec["height_px"])
                if name in furniture:
                    u,v = furniture[name]["near_corner_uv"]
                    origin = layout["grid_origin_px"]
                    pos = [origin[0]+32*(u-v),origin[1]+16*(u+v)]
                    self.assertEqual(pos,furniture[name]["at_px"])
                    if name != "gantry_sign":
                        self.assertGreaterEqual(len(rec["shot_cover_polygon_px"]), 3)
        self.assertEqual(props["bench"]["footprint_tiles"], [.65,2])
        self.assertEqual(props["bench"]["seat_height_px"], round(.45*ruler))
        self.assertEqual(props["luggage"]["bottom_height_m"], .30)
        self.assertLess(props["luggage"]["height_px"], props["bench"]["height_px"])
        self.assertEqual(props["fire_extinguisher"]["height_px"], round(.58*ruler))
        left = furniture["pillar_left"]["near_corner_uv"]
        right = furniture["pillar_right"]["near_corner_uv"]
        self.assertEqual(left[0], right[0])
        self.assertEqual(abs(left[1]-right[1]), props["gantry_sign"]["footprint_tiles"][1])
        u,v = furniture["fire_extinguisher"]["near_corner_uv"]
        self.assertEqual(u-round(props["fire_extinguisher"]["footprint_tiles"][0]*16)/16, left[0])
        self.assertTrue(left[1]-1 < v < left[1])
        bench = furniture["bench"]["near_corner_uv"]
        bag = furniture["luggage"]["near_corner_uv"]
        self.assertLessEqual(abs(bench[0]-bag[0]), .25)
        self.assertTrue(0 <= bench[1]-props["bench"]["footprint_tiles"][1]-bag[1] <= .25)
        for key,socket in (("pillar_left","sconce_px"),("gantry_sign","light_px")):
            light = next(l for l in layout["lights"] if l["source"] == key)
            pos = np.array(furniture[key]["at_px"]) - props[key]["anchor_px"] + props[key][socket]
            np.testing.assert_array_equal(pos,light["at_px"])

    def test_painted_mortar_follows_both_surveyed_axes(self):
        props = self.manifest["props"]
        layout = self.manifest["station_layout"]
        pixels = np.asarray(self.images[props["station_plate"]["albedo"]].convert("L"), dtype=float)
        y, x = np.indices(pixels.shape)
        y = y - layout["grid_origin_px"][1]
        u, v = y + x//2, y - x//2
        pitch = layout["tile_size_px"][1]
        span = layout["south_lip_y0"] - layout["north_lip_y0"]
        deck = (u > 20) & (u < span-20)
        deck[:3] = False
        deck[-3:] = False
        shoulders = (np.roll(pixels, 3, axis=0) + np.roll(pixels, -3, axis=0)) / 2
        for axis, other in ((u,v), (v,u)):
            # The two flanking samples stay on the same tile face between intersections.
            joint = deck & (axis % pitch == 0) & (other % pitch > 6) & (other % pitch < pitch-6)
            self.assertGreater(np.median((shoulders-pixels)[joint]), 8)

    def test_body_frames_keep_their_feet_and_stay_inside_the_cell(self):
        lin = self.manifest["characters"]["linche"]
        records = dict(lin["stances"], **{n: self.manifest["characters"][n] for n in ("lujin", "inspector")})
        for name, record in records.items():
            w, h = record["cell_size_px"]
            ox, oy = record["origin_px"]
            image = self.images[record["albedo"]]
            self.assertEqual(image.size, (w * 12, h * 4))
            self.assertEqual(record["animation_columns"],
                             {"idle": [0, 3], "walk": [4, 7], "attack": [8, 9], "parry": [10, 10], "hurt": [11, 11]})
            for direction, row in record["direction_rows"].items():
                cycle = []
                for i in range(12):
                    with self.subTest(stance=name, face=direction, frame=i):
                        tile = crop_at(image, (i*w, row*h, w, h))
                        x0, y0, x1, y1 = tile.getchannel("A").getbbox()
                        self.assertTrue(0 < x0 < ox < x1 < w)
                        self.assertTrue(0 < y0 < y1 < h)
                        self.assertLessEqual(abs(oy - y1), 4)
                        self.assertGreaterEqual(y1-y0, 62)
                        cycle.append(tile.tobytes())
                self.assertEqual(len(set(cycle[4:8])), 4)
                self.assertEqual(len(set(cycle[8:])), 4)

    def test_weapon_grip_and_fingers_intersect_in_every_frame(self):
        record = self.manifest["weapons"]
        cells = {c["id"]: c for c in record["cells"]}
        stances = self.manifest["characters"]["linche"]["stances"]
        self.assertEqual(set(stances), {"melee_1h", "carbine_2h"})
        for weapon in ("weapon_sword", "weapon_tactical", "weapon_cyber"):
            entry = cells[weapon]
            ranged = weapon == "weapon_cyber"
            self.assertEqual(entry["stance"], "carbine_2h" if ranged else "melee_1h")
            stance = stances[entry["stance"]]
            w, h = stance["cell_size_px"]
            fingers = self.images[stance["hand_front"]["albedo"]]
            for direction, row in stance["direction_rows"].items():
                view = cells[entry.get("direction_cells", {}).get(direction, weapon)]
                item = crop_at(self.images[record["albedo"]], view["rect_px"]).getchannel("A")
                grip = np.array(view["grip_pivot_px"])
                # The other hand meets the fore-end in all visible rifle views.
                if ranged:
                    support = np.array(view["support_pivot_px"]) - grip
                    if direction == "left":
                        support[0] *= -1
                for i, sockets in enumerate(stance["frame_hand_sockets_px"][direction]):
                    with self.subTest(item=weapon, face=direction, frame=i):
                        hand = crop_at(fingers, (i*w, row*h, w, h)).getchannel("A")
                        palm = np.array(sockets["right"])
                        self.assertEqual(hand.getpixel(tuple(palm)), 255)
                        if ranged:
                            second = np.array(sockets["left"])
                            self.assertLessEqual(np.abs(second-palm-support).max(), 1)
                            covered = np.argwhere(np.asarray(hand) > 0)[:, ::-1]
                            self.assertLessEqual(np.abs(covered-second).max(axis=1).min(), 1)
                        gun = item.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if direction == "left" else item
                        pivot = np.array([item.width-1-grip[0], grip[1]]) if direction == "left" else grip
                        held = Image.new("L", (w, h))
                        held.paste(gun, tuple(palm-pivot))
                        self.assertTrue(np.any((np.asarray(held)>0) & (np.asarray(hand)>0)))
                        self.assertTrue(np.any((np.asarray(held)>0) & (np.asarray(hand)==0)))
        boss = self.manifest["characters"]["inspector"]
        self.assertEqual(boss["integrated_equipment"], {"right": "boss_lantern", "left": "boss_shears"})
        for poses in boss["frame_hand_sockets_px"].values():
            for pose in poses:
                self.assertGreater(abs(pose["right"][0] - pose["left"][0]), 24)

    def test_sobel_signs_and_atlas_isolation(self):
        cell = pipeline.Canvas(9, 9)
        cell.rect((2, 2, 6, 6), "#8ba1a4", 160)
        normal = pipeline.normal_map(cell.height)
        self.assertEqual(normal.getpixel((4, 4)), (128, 128, 255))
        self.assertGreater(normal.getpixel((4, 2))[1], 128)
        self.assertLess(normal.getpixel((4, 6))[1], 128)
        self.assertLess(normal.getpixel((2, 4))[0], 128)
        self.assertGreater(normal.getpixel((6, 4))[0], 128)
        other = pipeline.Canvas(9, 9)
        other.rect((0, 0, 8, 8), "#8ba1a4", 160)
        self.assertEqual(pipeline.normal_map(other.height, True).getcolors(), [(81, (128, 128, 255))])
        _, atlas, _ = pipeline.texture_atlas([other, cell], 2, 1)
        self.assertEqual(crop_at(atlas, (9, 0, 9, 9)).tobytes(), normal.tobytes())

    def test_dry_run_writes_nothing(self):
        with (
            patch.object(Path, "mkdir", side_effect=AssertionError("mkdir during dry run")),
            patch.object(Path, "write_text", side_effect=AssertionError("write during dry run")),
            patch.object(Image.Image, "save", side_effect=AssertionError("image save during dry run")),
            redirect_stdout(StringIO()) as output,
        ):
            self.assertEqual(pipeline.main(["--out-dir", "unused", "--preview", "unused.png", "--dry-run"]), 0)
        self.assertIn("in memory", output.getvalue())

    def test_station_only_uses_approved_cast_without_rebuilding_it(self):
        with (patch.object(pipeline, "build_assets", side_effect=AssertionError("full cast rebuild")),
              patch.object(Image.Image, "save", side_effect=AssertionError("dry run wrote a PNG")),
              patch.object(Path, "write_text", side_effect=AssertionError("dry run wrote a manifest")),
              redirect_stdout(StringIO())):
            self.assertEqual(pipeline.main(["--station-only", "--dry-run"]), 0)


if __name__ == "__main__":
    unittest.main()
