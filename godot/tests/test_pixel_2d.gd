extends SceneTree

const Main = preload("res://scripts/pixel_2d/pixel_main.gd")
const Assets = preload("res://scripts/pixel_2d/pixel_asset_loader.gd")
const Player = preload("res://scripts/pixel_2d/pixel_player.gd")
const Ally = preload("res://scripts/pixel_2d/pixel_ally_lujin.gd")
const Boss = preload("res://scripts/pixel_2d/pixel_boss_inspector.gd")
const Arena = preload("res://scripts/pixel_2d/pixel_station_arena.gd")
const MathRules = preload("res://scripts/combat/combat_math.gd")
const GAME_ENTRY := "res://scenes/station_journey.tscn"
const DUEL := "res://scenes/main_pixel_2d.tscn"
const ARCHIVE := "res://scenes/archive_3d/station_zero_3d.tscn"

class RuntimeErrors extends Logger:
	var count: int = 0

	func _log_error(_function: String, _file: String, _line: int, _code: String, _rationale: String,
			_editor_notify: bool, error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		if error_type in [Logger.ERROR_TYPE_SCRIPT, Logger.ERROR_TYPE_SHADER]:
			count += 1

var _checks: int = 0
var _failed: int = 0
var _runtime_errors := RuntimeErrors.new()


func _initialize() -> void:
	OS.add_logger(_runtime_errors)
	_run.call_deferred()


func _run() -> void:
	var watchdog := create_timer(20.0)
	watchdog.timeout.connect(func() -> void:
		push_error("pixel_2d suite timed out")
		quit(1)
	)
	var entry: String = ProjectSettings.get_setting("application/run/main_scene")
	_check(entry == GAME_ENTRY, "project boots the pixel scene")
	var archive: PackedScene = load(ARCHIVE) as PackedScene
	_check(archive != null and archive.can_instantiate(), "archived 3D scene still loads")
	if archive != null:
		var old_duel: Node = archive.instantiate()
		_check(old_duel is Node3D and old_duel.get_script().resource_path == "res://scripts/main.gd", "archive retains original runtime")
		old_duel.free()

	var scene: PackedScene = load(DUEL) as PackedScene
	_check(scene != null and scene.can_instantiate(), "pixel scene loads")
	if scene == null or not scene.can_instantiate():
		quit(1)
		return
	var game: Main = scene.instantiate() as Main
	root.add_child(game)
	game.boss.set_physics_process(false)
	game.ally.set_physics_process(false)
	await physics_frame
	_test_viewport_assets(game)
	_test_station_furnishings(game)
	await _test_movement(game)
	game.player.set_physics_process(false)
	await _test_weapon_swaps(game)
	_test_melee(game)
	await _test_carbine(game)
	_test_parry_dash(game)
	_test_rescue(game)
	_test_reflections(game)
	game.free()
	var capture_game := scene.instantiate() as Main
	root.add_child(capture_game)
	_test_capture(capture_game)
	capture_game.free()
	await _test_live_round(scene)
	await _test_station_journey()
	OS.remove_logger(_runtime_errors)
	_check(_runtime_errors.count == 0, "runtime GDScript and shader errors: %d" % _runtime_errors.count)
	if _failed > 0:
		printerr("FAIL pixel_2d (%d/%d checks)" % [_failed, _checks])
		quit(1)
	else:
		print("PASS pixel_2d (%d checks)" % _checks)
		quit(0)


func _test_viewport_assets(game: Main) -> void:
	_check(game.name == "PixelStationMain", "primary scene root name")
	_check(game.get_script().resource_path == "res://scripts/pixel_2d/pixel_main.gd" and game.scene_file_path == DUEL,
		"compact duel instantiates its pixel controller and scene")
	_check(game.capture_files == Main.CAPTURE_FILES and game.capture_files == [
		"01_pixel_b2_overview.png", "02_pixel_combat_clash.png", "03_pixel_weapons_and_rescue.png", "04_pixel_closeup_zoom.png"],
		"the live controller publishes the four named verification shots")
	_check(game.world.size == Vector2i(720, 450) and game.screen.size == Vector2(1440, 900), "integer-scaled world dimensions")
	_check(game.screen.stretch and game.screen.stretch_shrink == 2, "2x SubViewportContainer")
	_check(game.screen.texture_filter == CanvasItem.TEXTURE_FILTER_NEAREST and
		game.world.canvas_item_default_texture_filter == Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_NEAREST, "nearest sampling")
	_check(game.world.snap_2d_transforms_to_pixel and game.world.snap_2d_vertices_to_pixel, "pixel snapping")
	_check(game.arena.actors_layer.y_sort_enabled, "props and actors share Y sort")
	_check(game.camera.is_current(), "world Camera2D is current")
	_check(_binds_key("stealth_step", KEY_SHIFT) and _binds_key("parry", KEY_K) and _binds_key("restart", KEY_F5), "keyboard bindings use Godot keycodes")
	for slot: int in range(Main.WEAPON_ACTIONS.size()):
		_check(_binds_key(Main.WEAPON_ACTIONS[slot], KEY_1 + slot), "physical weapon key %d" % (slot + 1))

	var manifest: Dictionary = game.assets.manifest()
	_check(manifest["schema_version"] == 2 and manifest["texture_filter"] == "nearest", "pixel manifest metadata")
	_check(Assets.point(manifest["logical_size_px"]) == Vector2(game.world.size) and
		int(manifest["display_scale"]) == game.screen.stretch_shrink, "manifest canvas matches the live viewport")
	var entries: Array[Dictionary] = []
	_collect_atlases(manifest, entries)
	var files: Dictionary = {}
	for entry: Dictionary in entries:
		for channel: String in ["albedo", "normal", "emission"]:
			if not entry.has(channel):
				continue
			var file: String = entry[channel]
			if files.has(file):
				_check(files[file] == entry["size_px"], "shared PNG dimensions agree: %s" % file)
				continue
			files[file] = entry["size_px"]
			_check(FileAccess.file_exists(Assets.ROOT + file), "PNG exists: %s" % file)
			_check(game.assets.texture(file).get_size() == Assets.point(entry["size_px"]), "PNG dimensions: %s" % file)
	_check(not files.is_empty(), "loaded the production manifest textures")
	for id: String in ["linche", "lujin", "inspector"]:
		var portrait := game.assets.slice("portraits", id)
		_check(portrait != null and portrait.get_size() == Vector2(64, 64), "%s HUD portrait" % id)
	var canvas: CanvasTexture = game.player.rig.body.texture as CanvasTexture
	_check(canvas != null and canvas.normal_texture != null, "lit actor keeps its normal map")
	_check(game.assets.light_texture().get_size() == Vector2(256, 256), "procedural point light texture")


func _test_station_furnishings(game: Main) -> void:
	var layout: Dictionary = game.assets.manifest().station_layout
	var expected := ["bench", "fire_extinguisher", "gantry_sign", "luggage", "pillar_left", "pillar_right"]
	var furnishings: Array[String] = []
	for child: Node in game.arena.actors_layer.get_children():
		if child is Sprite2D:
			furnishings.append(String(child.name))
	furnishings.sort()
	_check(furnishings == expected, "only the six architectural and waiting-zone fittings are in the duel")
	for placement: Dictionary in layout.placements:
		var prop := game.arena.actors_layer.get_node_or_null(NodePath(placement.id)) as Sprite2D
		var entry := game.assets.asset("props", placement.id)
		var at := Assets.point(placement.at_px)
		_check(prop != null, "%s shares the actors' Y sort" % placement.id)
		if prop == null:
			continue
		_check(prop.to_global(prop.offset + Assets.point(entry.anchor_px)) == at and
			prop.position.y == float(placement.get("sort_y_px", at.y)), "%s maps its nearest floor corner to the surveyed grid" % placement.id)
		if placement.id == "gantry_sign":
			_check(not prop.has_node("Footprint") and not prop.has_node("ProjectileCover"), "the high sign leaves the aisle clear below")
			continue
		for layer_spec: Array in [["Footprint", 1, "footprint_polygon_px"], ["ProjectileCover", 4, "shot_cover_polygon_px"]]:
			var body := prop.get_node_or_null(NodePath(layer_spec[0])) as StaticBody2D
			var shape: CollisionPolygon2D
			if body != null and body.get_child_count() == 1:
				shape = body.get_child(0) as CollisionPolygon2D
			_check(shape != null and body.collision_layer == layer_spec[1], "%s has %s on its own physics layer" % [prop.name, layer_spec[0]])
			if shape == null:
				continue
			var vertices: Array = entry[layer_spec[2]]
			var aligned := shape.polygon.size() == vertices.size()
			for i: int in range(mini(shape.polygon.size(), vertices.size())):
				var pixel := Assets.point(vertices[i]) - Assets.point(entry.anchor_px)
				aligned = aligned and shape.to_global(shape.polygon[i]) == at + pixel
			_check(aligned, "%s %s tracks the placed art down to the pixel" % [prop.name, layer_spec[0]])
	var lights := game.arena.find_children("*", "PointLight2D", false, false)
	_check(lights.size() == layout.lights.size(), "fixed station lights match the architecture")
	for i: int in range(mini(lights.size(), layout.lights.size())):
		var light := lights[i] as PointLight2D
		var source: Dictionary = layout.lights[i]
		_check(light.position == Assets.point(source.at_px) and light.enabled,
			"station light %d is live at its painted source" % i)
		var id: String = source.source
		var fixture := game.arena.actors_layer.get_node_or_null(NodePath(id)) as Sprite2D
		if id == "train_windows":
			id = "station_plate"
			fixture = game.arena._ground.get_node("station_plate") as Sprite2D
		var atlas := game.assets.asset("props", id)
		var lit_pixel := false
		if fixture != null and atlas.has("emission"):
			var emission := game.assets.texture(atlas.emission).get_image()
			var pixel := Vector2i(fixture.to_local(light.global_position) - fixture.offset)
			for y: int in range(maxi(0, pixel.y - 3), mini(emission.get_height(), pixel.y + 4)):
				for x: int in range(maxi(0, pixel.x - 3), mini(emission.get_width(), pixel.x + 4)):
					lit_pixel = lit_pixel or emission.get_pixel(x, y).a > 0.0
		_check(lit_pixel, "%s light socket coincides with its luminous paint" % source.source)


func _collect_atlases(section: Dictionary, entries: Array[Dictionary]) -> void:
	if section.has("albedo"):
		entries.append(section)
	for value: Variant in section.values():
		if value is Dictionary:
			_collect_atlases(value, entries)


func _test_movement(game: Main) -> void:
	var player: Player = game.player
	var start := Vector2(300, 323)
	player.position = start
	Input.action_press("move_right")
	for tick: int in range(9):
		await physics_frame
	Input.action_release("move_right")
	var walked: float = player.position.x - start.x
	player.position = start
	Input.action_press("move_right")
	Input.action_press("stealth_step")
	for tick: int in range(9):
		await physics_frame
	Input.action_release("move_right")
	Input.action_release("stealth_step")
	var sneaked: float = player.position.x - start.x
	_check(walked > 10.0 and player.crouching, "movement and crouch run through normal Input actions")
	_check(is_equal_approx(sneaked / walked, 0.54), "crouch travels at 54 percent of walk speed")
	_check(is_equal_approx(Player.movement_velocity(Vector2.ONE, false).length(), 116.0), "diagonal movement is normalized")
	player.position = game.arena.restrict_feet(Vector2(590, Arena.WORLD_SIZE.y + 50))
	var edge: Vector2 = player.position
	player.step(1.0 / 60.0, Vector2.DOWN, false)
	_check(player.yellow_exposure and player.position.is_equal_approx(edge), "yellow line exposure and platform clamp")
	var layout: Dictionary = game.assets.manifest().station_layout
	for end_x: float in [400.0, 528.0]:
		var north := Vector2(end_x, float(layout.north_lip_y0) - end_x * 0.5)
		var south := Vector2(end_x, float(layout.south_lip_y0) - end_x * 0.5)
		for boundary: Vector2 in [north, south]:
			var inward := Vector2.DOWN if boundary == north else Vector2.UP
			_check(game.arena.warning_strip(boundary + inward * 10.0, 0.0) and
				not game.arena.warning_strip(boundary + inward * 20.0, 0.0),
				"tactile dots follow the projected rail edge at %s" % boundary)
			_check(game.arena.restrict_feet(boundary - inward * 12.0) == boundary + inward * 3.0,
				"the hazard curb stops a foot before the rail at %s" % boundary)


func _test_weapon_swaps(game: Main) -> void:
	var player: Player = game.player
	var melee_texture: Texture2D = player.rig.body.texture
	var expected_weapons: Array[String] = ["weapon_sword", "weapon_tactical", "weapon_cyber"]
	for slot: int in [1, 2, 0]:
		var action: StringName = Main.WEAPON_ACTIONS[slot]
		Input.action_press(action)
		await physics_frame
		await physics_frame
		Input.action_release(action)
		_check(player.weapon_slot == slot, "input selects weapon %d" % slot)
		_check(player.rig.right_weapon == expected_weapons[slot], "weapon texture selection %d" % slot)
		_check(player.rig.stance_id == ("carbine_2h" if slot == 2 else "melee_1h"), "weapon class selects its painted stance")
		if slot == 2:
			_check(player.rig.body.texture != melee_texture, "carbine equips its two-handed body art")
		var layers: Array[Sprite2D] = player.rig.reflection_sources()
		var weapon_layer: int = layers.find(player.rig.weapon_sprite)
		_check(layers.find(player.rig.body) >= 0 and weapon_layer > layers.find(player.rig.body)
			and layers.find(player.rig.front_hand) > weapon_layer, "grip is sandwiched under the front fingers")
		_check(player.rig.body.is_greater_than(player.rig.weapon_sprite) == false and
			player.rig.front_hand.is_greater_than(player.rig.weapon_sprite), "actual CanvasItems draw body, weapon then front fingers")
		var art: Dictionary = game.assets.cell("weapons", player.rig.right_weapon)
		var stance: Dictionary = game.assets.asset("characters", "linche")["stances"][player.rig.stance_id]
		for direction: Vector2 in [Vector2.RIGHT, Vector2.LEFT, Vector2.DOWN, Vector2.UP]:
			for swing: float in [0.0, 0.75]:
				var rig := player.rig
				rig.pose(direction, "attack", 0.0, swing)
				var cell: Dictionary = game.assets.cell("weapons", art.get("direction_cells", {}).get(rig.facing, art["id"]))
				var sockets: Dictionary = stance["frame_hand_sockets_px"][rig.facing][rig.column]
				var palm := rig.to_global(Assets.point(sockets["right"]) - Assets.point(stance["origin_px"]))
				var grip := rig.weapon_sprite.to_global(Assets.point(cell["grip_pivot_px"]) + rig.weapon_sprite.offset)
				_check(grip.is_equal_approx(palm) and rig.front_hand.region_rect == rig.body.region_rect,
					"painted grip tracks the correct palm and finger frame throughout the swing")
				if slot == 2:
					var support := rig.weapon_sprite.to_global(Assets.point(cell["support_pivot_px"]) + rig.weapon_sprite.offset)
					_check(support.distance_to(rig.hand_position("left")) <= 1.5, "carbine support hand holds its fore-end")
	_check(player.rig.weapon_light.color == player.rig.CYAN, "Xiaolian emits cyan light")
	_check(not player.switch_weapon(3), "out-of-range weapon choice cannot change loadout")
	_check(not player.equip_catalog_weapon(&"eq_unknown", 0) and not player.equip_catalog_weapon(&"eq_aegis_gauntlet", 0) and
		player.rig.right_weapon == "weapon_sword", "unsupported catalog items preserve the active sword even with a reused mesh name")
	# Fire the remapped slot across the open passenger aisle.
	player.position = Vector2(400, 358)
	_check(player.equip_catalog_weapon(&"eq_cyber_disruptor", 0) and player.uses_carbine() and
		player.weapon_slot == 0 and player.rig.stance_id == "carbine_2h", "catalog carbine can replace the first quick slot")
	_check(player.slot_weapon_name(0) == "T017-C 电磁卡宾", "equipped slot exposes its actual HUD name")
	player.rig.pose(Vector2.LEFT, "attack", 0.0, 0.25)
	var hand := player.rig.hand_position()
	var muzzle := player.rig.carbine_muzzle()
	_check(game.effects.clear_shot_fraction(player.position, hand) == 1.0 and
		game.effects.clear_shot_fraction(hand, muzzle) == 1.0 and game.effects.clear_shot_fraction(player.position, muzzle) == 1.0,
		"the remapped carbine has a clear body, hand and muzzle in the passenger aisle")
	_check(player.attack(Vector2.LEFT), "remapped carbine attack starts")
	_check(not player.equip_catalog_weapon(&"eq_heavy_blade", 0), "an in-progress shot keeps its original weapon")
	_step_attack(player, 7)
	_check(game.effects._bolts.size() == 1, "first quick slot fires a projectile after catalog re-equipping")
	game.effects.clear_effects()
	_step_attack(player, 28)
	_check(player.equip_catalog_weapon(&"eq_bronze_sword", 0) and not player.uses_carbine(), "replacing the same slot restores melee")


func _test_melee(game: Main) -> void:
	var player: Player = game.player
	var boss: Boss = game.boss
	player.position = Vector2(300, 320)
	boss.position = player.position + Vector2(32, 0)
	var hp_before: int = boss.hp
	_check(player.attack(Vector2.RIGHT), "first combo step starts")
	_check(player.attack(), "second combo step buffers")
	for tick: int in range(17):
		player.step(1.0 / 60.0, Vector2.ZERO, false)
	_check(player.attack(), "third combo step buffers during second strike")
	for tick: int in range(55):
		player.step(1.0 / 60.0, Vector2.ZERO, false)
	var expected_damage: int = 0
	var expected_posture: float = 0.0
	for spec: Dictionary in MathRules.COMBO_STEPS:
		expected_damage += MathRules.compute_damage(spec["damage"], false, false)
		expected_posture += float(spec["posture"])
	_check(hp_before - boss.hp == expected_damage, "all three combo steps use CombatMath damage")
	_check(is_equal_approx(boss.posture, expected_posture), "all three steps apply CombatMath posture")
	_check(not boss.broken, "combo leaves room for a posture-breaking parry")


func _test_carbine(game: Main) -> void:
	var player := game.player
	var boss := game.boss
	player.position = Vector2(290, 325)
	boss.position = player.position + Vector2(105, 0)
	var hp_before: int = boss.hp
	_check(player.switch_weapon(2) and player.attack(Vector2.RIGHT), "carbine attack starts")
	_step_attack(player, 7)
	_check(boss.hp == hp_before and game.effects._bolts.size() == 1, "clear lane releases a projectile before damage")
	for tick: int in range(28):
		await physics_frame
	_check(boss.hp < hp_before, "swept rail bolt damages its target in the open lane")
	_step_attack(player, 28)

	# Approach the mounted cylinder from the aisle. From the opposite side
	# the column itself is the first cover. Test both a barrel crossing its
	# surface and a fast bolt that crosses the entire target in a single tick.
	for fixture: Array in [["fire_extinguisher", Vector2.LEFT], ["pillar_left", Vector2.RIGHT]]:
		var fixture_id: String = fixture[0]
		var axis: Vector2 = fixture[1]
		var cover := game.arena.actors_layer.get_node(NodePath(fixture_id + "/ProjectileCover")) as StaticBody2D
		var polygon := cover.get_child(0) as CollisionPolygon2D
		var bounds := Rect2(polygon.to_global(polygon.polygon[0]), Vector2.ZERO)
		for vertex: Vector2 in polygon.polygon:
			bounds = bounds.expand(polygon.to_global(vertex))
		var center := bounds.get_center()
		center.y = maxf(center.y, bounds.end.y - 15.0)
		var half_width := bounds.size.x * 0.5
		var query := PhysicsRayQueryParameters2D.create(center - axis * (half_width + 4.0), center, 4)
		var hit := game.arena.get_world_2d().direct_space_state.intersect_ray(query)
		_check(hit.get("collider") == cover, "%s presents an exposed ballistic face" % fixture_id)
		for close: bool in [true, false]:
			player.rig.pose(axis, "attack", 0.0, 0.25)
			var muzzle_offset := player.rig.carbine_muzzle() - player.global_position
			var gap: float = half_width + Player.BODY_RADIUS + 2.0 if close else absf(muzzle_offset.x) + half_width + 12.0
			player.global_position = Vector2(center.x - axis.x * gap, center.y - muzzle_offset.y)
			var chest := Vector2(center.x + axis.x * (half_width + 19.0), center.y)
			boss.global_position += chest - boss.rig.torso_position()
			hp_before = boss.hp
			_check(player.attack(axis), "fire toward %s at gap %.1f" % [fixture_id, gap])
			_step_attack(player, 7)
			_check(game.effects._bolts.size() == (0 if close else 1), "only a barrel clear of %s can release its bolt" % fixture_id)
			game.effects._physics_process(0.5)
			_check(boss.hp == hp_before and game.effects._bolts.is_empty(),
				"carbine shot blocked by %s leaves boss HP unchanged" % fixture_id)
			_step_attack(player, 28)
		_check(game.effects.clear_shot_fraction(center, center - axis * 40.0) == 0.0, "starting a bolt inside %s is blocked" % fixture_id)
	_check(player.switch_weapon(0), "sword can be re-equipped after the shot")


func _step_attack(player: Player, ticks: int) -> void:
	for tick: int in range(ticks):
		player.step(1.0 / 60.0, Vector2.ZERO, false)


func _test_parry_dash(game: Main) -> void:
	var player: Player = game.player
	var boss: Boss = game.boss
	var ally: Ally = game.ally
	player.position = Vector2(300, 320)
	ally.position = Vector2(304, 324)
	boss.position = Vector2(330, 320)
	var hp_before: int = player.hp
	var ally_hp_before: int = ally.hp
	_check(MathRules.classify_parry(0.24) == "perfect" and MathRules.classify_parry(0.42) == "guard", "parry window boundaries")
	_check(player.parry(), "parry starts")
	for tick: int in range(9):
		player.step(1.0 / 60.0, Vector2.ZERO, false)
	boss.strike_requested.emit(boss.global_position, Vector2.LEFT, false, Boss.CLEAVE_REACH)
	_check(player.hp == hp_before and boss.stagger_left > 0.0 and game._shake >= 4.0, "perfect parry saves HP and triggers boss recoil")
	_check(ally.hp == ally_hp_before, "perfect parry cancels the swing before it can cleave Lu Jin")
	_check(boss.broken and is_equal_approx(boss.posture, Boss.MAX_POSTURE), "parry can break accumulated posture")
	var boss_hp: int = boss.hp
	_check(player.attack(Vector2.RIGHT), "counterattack starts")
	for tick: int in range(7):
		player.step(1.0 / 60.0, Vector2.ZERO, false)
	var bonus: int = MathRules.compute_damage(MathRules.COMBO_STEPS[0]["damage"], true, true)
	_check(boss_hp - boss.hp == bonus, "counter uses CombatMath posture and parry bonuses")

	var children_before: int = game.arena.actors_layer.get_child_count()
	_check(player.dash(Vector2.RIGHT), "dash starts")
	_check(player.dash_left > 0.0 and player.dash_cooldown > player.dash_left, "dash has a cooldown")
	_check(game.arena.actors_layer.get_child_count() == children_before + 1, "dash immediately adds an afterimage")
	_check(not player.dash(Vector2.RIGHT), "a second dash is blocked by cooldown")
	var at: Vector2 = player.position
	player.step(1.0 / 60.0, Vector2.ZERO, false)
	_check(player.position.x > at.x, "dash displaces the character in the requested direction")


func _test_rescue(game: Main) -> void:
	var ally: Ally = game.ally
	ally.receive_strike(Ally.MAX_HP, Vector2.RIGHT)
	_check(ally.downed and ally.bleedout == Ally.BLEEDOUT_TIME, "fatal ally damage starts bleedout")
	ally.position = Vector2(370, 332)
	game.player.position = Vector2(300, 324)
	_check(not game.use_rescue_or_seal() and ally.downed, "E cannot rescue from outside range")
	game.player.position = Vector2(350, 327)
	_check(game.use_rescue_or_seal() and not ally.downed and ally.hp > 0, "E rescues a nearby ally")
	ally.receive_strike(Ally.MAX_HP, Vector2.RIGHT)
	ally._physics_process(Ally.BLEEDOUT_TIME)
	_check(ally.lost and not ally.try_rescue(game.player.global_position), "expired bleedout locks out rescue")
	_check(game.use_rescue_or_seal() and game.player.seal_cooldown > 0.0, "E casts the Sword Seal without a downed ally")


func _test_reflections(game: Main) -> void:
	_check(game.arena.puddles.size() == 4, "four puddle masks")
	for puddle: Sprite2D in game.arena.puddles:
		_check(puddle.clip_children == CanvasItem.CLIP_CHILDREN_AND_DRAW, "mask clips reflection pixels")
		_check(puddle.get_child_count() == 6, "one mirror and glow per actor")
	# The overview puts Lu Jin on a wet tile. Use the same painted spot when
	# checking both the footstep mask and the live reflection.
	var puddle: Sprite2D
	for index: int in range(game.arena.puddles.size()):
		var patch: Sprite2D = game.arena.puddles[index]
		var pixel := Vector2i((patch.to_local(game.ally_start) - patch.offset).floor())
		var mask: BitMap = game.arena._wet_masks[index]
		if Rect2i(Vector2i.ZERO, mask.get_size()).has_point(pixel) and mask.get_bitv(pixel):
			puddle = patch
			break
	_check(puddle != null, "the surveyed waiting-zone puddle is wet on the rendered tile")
	if puddle == null:
		return
	var feet := puddle.to_local(game.ally_start)
	game.player.position = game.ally_start
	var effect_count := game.effects._effects.size()
	game.arena.spawn_puddle_ripple(game.player.position)
	_check(game.effects._effects.size() == effect_count + 1, "a step on the visible shoreline creates a ripple")
	game.player.rig.pose(Vector2.DOWN, "parry", 0.0)
	game.sync_reflections()
	var mirror: Node2D
	for node: Node2D in puddle.get_children():
		if node.name.begins_with("Mirror") and node.position.is_equal_approx(feet + Vector2(0, 2)):
			mirror = node
			break
	_check(mirror != null and mirror.visible and is_equal_approx(mirror.scale.y, -0.80), "puddle mirrors the live actor around its feet")
	if mirror != null:
		var sources := game.player.rig.reflection_sources()
		_check(mirror.get_child_count() >= sources.size(), "puddle has a reflection for every active grip layer")
		for index: int in range(sources.size()):
			var copy := mirror.get_child(index) as Sprite2D
			var source := sources[index]
			var local := game.player.rig.global_transform.affine_inverse() * source.global_transform
			_check(copy.visible and copy.texture == source.texture and copy.region_rect == source.region_rect and
				copy.transform.is_equal_approx(local), "mirrored body, weapon and fingers share the active frame and socket")


func _test_capture(game: Main) -> void:
	# A headless capture also exits 2. Check the usage diagnostic to prove the
	# command rejected the path before scheduling the capture.
	for blank: String in ["", " \t "]:
		var output: Array = []
		var status := OS.execute(OS.get_executable_path(), PackedStringArray([
			"--headless", "--path", ProjectSettings.globalize_path("res://"),
			"--quit-after", "4", "--", Main.CAPTURE_FLAG, blank,
		]), output, true)
		_check(status == 2 and "\n".join(output).contains("Usage: --verify-capture <output_dir>"),
			"capture rejects blank directory at argument validation (%s)" % blank.c_escape())
	_check(not game.stage_capture(-1) and not game.stage_capture(4), "invalid capture stages are rejected")
	for index: int in range(Main.CAPTURE_FILES.size()):
		_check(game.stage_capture(index), "camera/effect staging %s" % Main.CAPTURE_FILES[index])
		_check(game.camera.zoom == (Vector2(2, 2) if index == 3 else Vector2.ONE), "shot %d camera zoom" % index)
		if index == 0:
			var starts: Dictionary = game.assets.manifest().station_layout.actor_starts
			_check(game.player.position == Assets.point(starts.linche) and game.ally.position == Assets.point(starts.lujin)
				and game.boss.position == Assets.point(starts.inspector), "overview stages the surveyed station composition")
		if index == 1:
			_check(game.player.weapon_slot == 1, "clash stages the HF-09")
			_check(game.effects.telegraph_progress > 0.0, "clash stages a boss telegraph")
		if index == 2:
			_check(game.player.weapon_slot == 2 and game.effects._bolts.size() == 1, "carbine shot stages a visible bolt")
			_check(not game.ally.lost and not game.ally.downed and game.ally.hp == 42, "rescue shot stages a successful in-game E rescue")
	_check(game.player.rig.facing == "right" and game.ally.rig.facing == "right" and game.boss.rig.facing == "left" and game.player.weapon_slot == 0,
		"closeup stages the requested actor directions and sword")


func _test_live_round(scene: PackedScene) -> void:
	var result: Error = change_scene_to_packed(scene)
	_check(result == OK, "live round starts through SceneTree")
	if result != OK:
		return
	await scene_changed
	var game: Main = current_scene as Main
	game.player.position = Vector2(302, 320)
	game.boss.position = Vector2(336, 320)
	game.ally.position = Vector2(367, 348)
	var telegraphed: bool = false
	for tick: int in range(125):
		await physics_frame
		if game.effects.telegraph_progress >= 0.73:
			telegraphed = true
			game.player.parry()
			break
	_check(telegraphed, "active boss AI telegraphs its first attack")
	for tick: int in range(24):
		await physics_frame
	_check(game.player.hp == Player.MAX_HP and game.boss.stagger_left > 0.0,
		"timed parry recoils the real AI strike")
	for tick: int in range(95):
		await physics_frame
		if game.boss.hp < Boss.MAX_HP:
			break
	_check(game.boss.hp < Boss.MAX_HP, "autonomous ally closes the flank and lands a slash")
	game.boss.receive_hit(float(Boss.MAX_HP), 0.0, Vector2.ZERO)
	_check(game._finished and game.hud._summary.visible, "victory opens the round summary")

	var enter := InputEventKey.new()
	enter.keycode = KEY_ENTER
	enter.physical_keycode = KEY_ENTER
	enter.pressed = true
	Input.parse_input_event(enter)
	await scene_changed
	enter.pressed = false
	Input.parse_input_event(enter)
	game = current_scene as Main
	_check(not game._finished and game.player.hp == Player.MAX_HP and game.boss.hp == Boss.MAX_HP,
		"Enter restarts the round with fresh actors")
	game.player.receive_strike(Player.MAX_HP, Vector2.RIGHT)
	_check(game._finished and game.hud._summary.visible, "defeat opens the round summary")


func _test_station_journey() -> void:
	var journey_path := "res://scenes/station_journey.tscn"
	var errors_before := _runtime_errors.count
	var result := change_scene_to_file(journey_path)
	_check(result == OK, "journey scene loads through SceneTree")
	if result != OK:
		return
	await scene_changed
	var game := current_scene as Main
	_check(game != null and game.scene_file_path == journey_path and
		game.get_script().resource_path == "res://scripts/pixel_2d/station_journey.gd", "journey starts its own controller")
	if game == null or game.arena == null or game.ally == null or game.boss == null:
		_check(false, "journey created its arena, companion and inspector")
		return
	_check(game.arena.is_in_group(&"station_journey") and game.player != null and game.camera.is_current(), "playable journey arena is active")
	var layout := load("res://scripts/pixel_2d/station_layout.gd") as GDScript
	_check(layout != null and layout.can_instantiate() and layout.has_method("route_waypoint"), "journey layout implements route_waypoint")
	if layout == null or not layout.can_instantiate() or not layout.has_method("route_waypoint"):
		return

	var platform: Vector2 = layout.project(1910, 242)
	var walkway: Vector2 = layout.project(1910, 355)
	for endpoints: Array in [[platform, walkway], [walkway, platform]]:
		var waypoint: Vector2 = layout.route_waypoint(endpoints[0], endpoints[1])
		_check(not waypoint.is_equal_approx(endpoints[1]) and
			layout.route_waypoint(endpoints[0], waypoint).is_equal_approx(waypoint), "a route across the void starts on a reachable bridge approach")
	var right_bridge: Vector2 = layout.project(2051, 369)
	_check(layout.route_waypoint(layout.project(2041, 221), right_bridge).is_equal_approx(right_bridge),
		"a straight line over the second bridge can reach the opposite deck directly")
	var walkway_corner: Vector2 = layout.project(layout.WALKWAY.end.x, layout.WALKWAY.position.y)
	_check(layout.route_waypoint(walkway, walkway_corner).is_equal_approx(walkway_corner),
		"the far corner on the walkway boundary remains directly reachable")

	# The companion follows from the platform onto the walkway. At the same
	# time the inspector returns from the walkway to his platform guard post.
	game.player.global_position = walkway
	game.ally.global_position = platform
	game.boss.global_position = walkway
	var ally_crossed := false
	var boss_crossed := false
	var ally_on_bridge := false
	var boss_on_bridge := false
	var stayed_on_deck := true
	var gap_start: float = layout.PLATFORM.end.y + 1.0
	var gap_end: float = layout.WALKWAY.position.y - 1.0
	for tick: int in range(260):
		await physics_frame
		var ally_uv: Vector2 = layout.unproject(game.ally.global_position)
		var boss_uv: Vector2 = layout.unproject(game.boss.global_position)
		for uv: Vector2 in [ally_uv, boss_uv]:
			if uv.y > gap_start and uv.y < gap_end:
				var inside_bridge := false
				for bridge: Rect2 in layout.GANTRIES:
					inside_bridge = inside_bridge or bridge.grow(0.1).has_point(uv)
				stayed_on_deck = stayed_on_deck and inside_bridge
		ally_on_bridge = ally_on_bridge or (ally_uv.y > gap_start and ally_uv.y < gap_end)
		boss_on_bridge = boss_on_bridge or (boss_uv.y > gap_start and boss_uv.y < gap_end)
		ally_crossed = ally_crossed or ally_uv.y > layout.WALKWAY.position.y
		boss_crossed = boss_crossed or boss_uv.y < layout.PLATFORM.end.y
		if ally_crossed and boss_crossed:
			break
	_check(ally_on_bridge and ally_crossed and not game.boss.engaged, "autonomous companion crosses a bridge to follow the player")
	_check(boss_on_bridge and boss_crossed, "autonomous inspector crosses a bridge to return to his post")
	_check(stayed_on_deck, "neither steering caller cuts across the open rail trench")
	_check(_runtime_errors.count == errors_before, "journey load and both steering callers run without script errors")


func _binds_key(action: StringName, key: int) -> bool:
	for event: InputEvent in InputMap.action_get_events(action):
		if event is InputEventKey and event.physical_keycode == key:
			return true
	return false


func _check(condition: bool, detail: String) -> void:
	_checks += 1
	if not condition:
		_failed += 1
		push_error(detail)
