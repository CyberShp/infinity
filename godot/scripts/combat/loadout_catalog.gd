class_name LoadoutCatalog
extends RefCounted

const SKILL_ORDER: Array[StringName] = [
	&"seal_break", &"sword_arc_wave", &"golden_lock_aegis", &"bagua_ward", &"nine_swords_ult",
	&"star_blink", &"huangzhong_chime", &"dayan_pulse", &"immortal_silk", &"wuyan_veil",
]
const SKILLS: Dictionary = {
	&"seal_break": {
		"id": &"seal_break", "name": "断锋剑印", "short": "剑印", "hotkey_hint": "1", "role": "rescue",
		"cooldown": 6.5, "stamina_cost": 18.0, "noise": 22.0, "radius": 4.6, "range": 4.6,
		"duration": 0.34, "damage": 26.0, "posture": 30.0, "color": Color(0.30, 0.92, 1.0),
		"desc": "3灵剑贯地打断处决与假播报，瞬拉濒死队友。",
	},
	&"sword_arc_wave": {
		"id": &"sword_arc_wave", "name": "宵练·截脉剑弧", "short": "截脉", "hotkey_hint": "2", "role": "offense",
		"cooldown": 4.2, "stamina_cost": 14.0, "noise": 20.0, "radius": 1.2, "range": 9.8,
		"duration": 0.30, "damage": 32.0, "posture": 24.0, "color": Color(0.36, 0.88, 0.78),
		"desc": "远程青锋剑弧，命中假播报中的检票员直接截断43.2Hz对讲机并斩灭回环空壳。",
	},
	&"golden_lock_aegis": {
		"id": &"golden_lock_aegis", "name": "闭以金关·敛息盾", "short": "金关", "hotkey_hint": "3", "role": "defense",
		"cooldown": 9.0, "stamina_cost": 16.0, "noise": 0.0, "radius": 2.4, "range": 2.4,
		"duration": 4.5, "damage": 0.0, "posture": 0.0, "color": Color(0.98, 0.78, 0.34),
		"desc": "环身玄金护盾吸收45点伤害，持续期内强制清零自身声纹噪点。",
	},
	&"bagua_ward": {
		"id": &"bagua_ward", "name": "画地为牢·拒止阵", "short": "八卦", "hotkey_hint": "4", "role": "control",
		"cooldown": 11.0, "stamina_cost": 20.0, "noise": 10.0, "radius": 3.8, "range": 3.8,
		"duration": 5.5, "damage": 14.0, "posture": 26.0, "color": Color(0.96, 0.76, 0.36),
		"desc": "展开八卦镇守阵圈，圈内免疫逃票打孔、抵消85%黄线吸扯并销毁逆转表盘。",
	},
	&"nine_swords_ult": {
		"id": &"nine_swords_ult", "name": "宵练·九锋镇界", "short": "九锋", "hotkey_hint": "5", "role": "ultimate",
		"cooldown": 16.0, "stamina_cost": 20.0, "noise": 35.0, "radius": 6.2, "range": 6.8,
		"duration": 0.52, "damage": 68.0, "posture": 58.0, "color": Color(0.35, 0.96, 1.0),
		"desc": "九剑齐指轰碎处决与规则护壳、瞬拉濒死队友并筑起3.8秒剑林护界。",
	},
	&"star_blink": {
		"id": &"star_blink", "name": "飞星折跃·剑步", "short": "飞星", "hotkey_hint": "1", "role": "mobility",
		"cooldown": 7.5, "stamina_cost": 14.0, "noise": 8.0, "radius": 2.4, "range": 5.6,
		"duration": 0.22, "damage": 18.0, "posture": 14.0, "color": Color(0.52, 0.84, 1.0),
		"desc": "原地留剑影信标向前折跃，5秒内再按瞬回信标并震退近身威胁。",
	},
	&"huangzhong_chime": {
		"id": &"huangzhong_chime", "name": "十二律吕·黄钟鸣", "short": "黄钟", "hotkey_hint": "2", "role": "support",
		"cooldown": 10.5, "stamina_cost": 18.0, "noise": 28.0, "radius": 6.5, "range": 6.5,
		"duration": 0.30, "damage": 20.0, "posture": 22.0, "color": Color(1.0, 0.82, 0.44),
		"desc": "环形正音剑鸣，震散全场回环空壳与假播报残响，治疗自身24与陆烬38并激励狂刃。",
	},
	&"dayan_pulse": {
		"id": &"dayan_pulse", "name": "大衍神识·破妄", "short": "破妄", "hotkey_hint": "3", "role": "recon",
		"cooldown": 9.5, "stamina_cost": 12.0, "noise": 4.0, "radius": 16.0, "range": 16.0,
		"duration": 4.5, "damage": 12.0, "posture": 18.0, "color": Color(0.48, 0.97, 1.0),
		"desc": "低噪神识扫描，识破伪播报并强制暴露检票员【制度悖论弱点】4.5秒。",
	},
	&"immortal_silk": {
		"id": &"immortal_silk", "name": "捆仙仿丝·缚影锁", "short": "缚影", "hotkey_hint": "4", "role": "control",
		"cooldown": 8.5, "stamina_cost": 16.0, "noise": 12.0, "radius": 1.6, "range": 8.2,
		"duration": 0.28, "damage": 22.0, "posture": 25.0, "color": Color(0.97, 0.78, 0.36),
		"desc": "射出金色捆仙丝定身检票员1.35秒，强行扯断追杀前摇。",
	},
	&"wuyan_veil": {
		"id": &"wuyan_veil", "name": "太乙五烟罗·霞衣", "short": "五烟", "hotkey_hint": "5", "role": "defense",
		"cooldown": 12.0, "stamina_cost": 15.0, "noise": 4.0, "radius": 2.2, "range": 2.2,
		"duration": 4.2, "damage": 0.0, "posture": 0.0, "color": Color(0.52, 0.82, 0.76),
		"desc": "披挂五色霞雾，4.2秒内首次受击自动化烟无伤闪避并回复35体力。",
	},
}
const PRIMARY_WEAPONS: Dictionary = {
	&"eq_bronze_sword": {
		"name": "青铜本命法剑", "short": "古铜剑", "mesh_node": "weapon_sword",
		"parry_posture_mult": 1.18, "attack_mult": 1.0, "suction_resist": 0.15,
		"desc": "弹反架势削减+18%，守御剑意流转平稳",
	},
	&"eq_heavy_blade": {
		"name": "镇岳守御重刃", "short": "镇岳刃", "mesh_node": "weapon_tactical",
		"parry_posture_mult": 1.05, "attack_mult": 1.14, "suction_resist": 0.45,
		"desc": "剑击威力+14%，抗负压拖拽+45%",
	},
}
const OFFHAND_GEARS: Dictionary = {
	&"eq_cyber_disruptor": {
		"name": "43.2Hz 逆频电磁铳", "short": "逆频铳", "mesh_node": "weapon_cyber", "socket": "RightHandDraw",
		"cooldown": 7.5, "noise_mult": 1.0, "guard_cost_mult": 1.0, "reveals_broadcast": true,
		"desc": "常驻标注伪播报；[F]瞬拔电磁铳点射12.5m，瘫痪对讲机2.4s",
	},
	&"eq_occult_tome": {
		"name": "大衍敛息阵典", "short": "敛息典", "mesh_node": "weapon_occult", "socket": "LeftHandSocket",
		"cooldown": 8.0, "noise_mult": 0.45, "guard_cost_mult": 1.0, "reveals_broadcast": false,
		"desc": "常驻技能噪点-55%；[F]展开2.8s水墨静音界清零声纹",
	},
	&"eq_aegis_gauntlet": {
		"name": "五岳镇煞护腕", "short": "镇煞腕", "mesh_node": "weapon_tactical", "socket": "LeftHandSocket",
		"cooldown": 8.5, "noise_mult": 0.90, "guard_cost_mult": 0.65, "reveals_broadcast": false,
		"desc": "常驻格挡耗体-35%；[F]震地钉桩2.8s免击退/吸扯并减伤35%",
	},
}
const ITEM_ORDER: Array[StringName] = [
	&"item_med_spray", &"item_arc_decoy", &"item_mud_seal", &"item_paradox_candle",
]
const ITEMS: Dictionary = {
	&"item_med_spray": {
		"name": "纳米急救喷雾", "short": "急救雾", "key_label": "Z", "max_charges": 2,
		"color": Color(0.42, 0.92, 0.56), "desc": "瞬回48生命与30体力，近距同步拉起濒死队友",
	},
	&"item_arc_decoy": {
		"name": "电弧声学诱饵", "short": "电诱饵", "key_label": "X", "max_charges": 2,
		"color": Color(0.32, 0.85, 1.0), "desc": "掷出4.5s高频放电诱饵，黑灯期诱骗检票员瞬移剪柱自食硬直",
	},
	&"item_mud_seal": {
		"name": "黄神越章泥封", "short": "泥封符", "key_label": "C", "max_charges": 2,
		"color": Color(0.98, 0.78, 0.36), "desc": "清零全部逃票打孔、撕除技能槽封条，5.5s内免打孔",
	},
	&"item_paradox_candle": {
		"name": "停摆时刻表·红鬼烛", "short": "红鬼烛", "key_label": "V", "max_charges": 1,
		"color": Color(1.0, 0.34, 0.32), "desc": "展开3.8m悖论烛火场4.5s，当场震碎检票员规则免伤护壳并削减45架势",
	},
}


class LoadoutState extends RefCounted:
	signal changed

	const MODULE_CAPACITY: int = 10
	const BELT_CAPACITY: int = 4

	var module_slots: Array[StringName] = []
	var slot_cooldowns: PackedFloat32Array = PackedFloat32Array()
	var slot_sealed_timers: PackedFloat32Array = PackedFloat32Array()
	var active_page: int = 0
	var primary_weapon_id: StringName = &"eq_bronze_sword"
	var offhand_gear_id: StringName = &"eq_cyber_disruptor"
	var gear_cooldown: float = 0.0
	var belt_items: Array[StringName] = []
	var item_charges: PackedInt32Array = PackedInt32Array()
	var selected_item_slot: int = 1
	var ticket_punches: int = 0
	var punch_immune_timer: float = 0.0


	func _init() -> void:
		module_slots.assign(SKILL_ORDER)
		belt_items.assign(ITEM_ORDER)
		slot_cooldowns.resize(MODULE_CAPACITY)
		slot_sealed_timers.resize(MODULE_CAPACITY)
		item_charges.resize(BELT_CAPACITY)
		reset_runtime_for_duel()


	func reset_runtime_for_duel() -> void:
		slot_cooldowns.fill(0.0)
		slot_sealed_timers.fill(0.0)
		gear_cooldown = 0.0
		ticket_punches = 0
		punch_immune_timer = 0.0
		for index: int in range(BELT_CAPACITY):
			item_charges[index] = int(ITEMS[belt_items[index]]["max_charges"])
		changed.emit()


	func step_timers(delta: float) -> void:
		if delta <= 0.0:
			return
		var unsealed: bool = false
		for index: int in range(MODULE_CAPACITY):
			slot_cooldowns[index] = maxf(0.0, slot_cooldowns[index] - delta)
			if slot_sealed_timers[index] > 0.0:
				slot_sealed_timers[index] = maxf(0.0, slot_sealed_timers[index] - delta)
				unsealed = unsealed or slot_sealed_timers[index] == 0.0
		gear_cooldown = maxf(0.0, gear_cooldown - delta)
		punch_immune_timer = maxf(0.0, punch_immune_timer - delta)
		if unsealed:
			changed.emit()


	func count_equipped_skills() -> int:
		return MODULE_CAPACITY - module_slots.count(&"")


	func set_module_slot(slot_index: int, skill_id: StringName) -> bool:
		if slot_index < 0 or slot_index >= MODULE_CAPACITY:
			return false
		if skill_id != &"" and not SKILLS.has(skill_id):
			return false
		var previous: StringName = module_slots[slot_index]
		if skill_id == &"" and previous != &"" and count_equipped_skills() <= 1:
			return false
		if previous != skill_id:
			var other: int = find_skill_slot(skill_id)
			var incoming_cd: float = 0.0
			var incoming_seal: float = 0.0
			if other >= 0:
				incoming_cd = slot_cooldowns[other]
				incoming_seal = slot_sealed_timers[other]
				module_slots[other] = previous
				slot_cooldowns[other] = slot_cooldowns[slot_index]
				slot_sealed_timers[other] = slot_sealed_timers[slot_index]
			module_slots[slot_index] = skill_id
			slot_cooldowns[slot_index] = incoming_cd
			slot_sealed_timers[slot_index] = incoming_seal
		changed.emit()
		return true


	func apply_skill_count_preset(count: int) -> void:
		var equipped: int = clampi(count, 1, MODULE_CAPACITY)
		var old_cooldowns: PackedFloat32Array = slot_cooldowns.duplicate()
		var old_seals: PackedFloat32Array = slot_sealed_timers.duplicate()
		var old_slots: Array[StringName] = module_slots.duplicate()
		for index: int in range(MODULE_CAPACITY):
			var skill_id: StringName = SKILL_ORDER[index] if index < equipped else &""
			var previous_slot: int = old_slots.find(skill_id) if skill_id != &"" else -1
			module_slots[index] = skill_id
			slot_cooldowns[index] = old_cooldowns[previous_slot] if previous_slot >= 0 else 0.0
			slot_sealed_timers[index] = old_seals[previous_slot] if previous_slot >= 0 else 0.0
		changed.emit()


	func toggle_page() -> int:
		active_page = 1 - active_page
		changed.emit()
		return active_page


	func find_skill_slot(skill_id: StringName) -> int:
		return module_slots.find(skill_id) if skill_id != &"" else -1


	func can_cast_slot(slot_index: int, current_stamina: float, free_override: bool = false) -> Dictionary:
		if slot_index < 0 or slot_index >= MODULE_CAPACITY:
			return {"ok": false, "reason": &"bounds", "skill_id": &""}
		var skill_id: StringName = module_slots[slot_index]
		var reason: StringName = &""
		if skill_id == &"":
			reason = &"empty"
		elif slot_sealed_timers[slot_index] > 0.0:
			reason = &"sealed"
		elif slot_cooldowns[slot_index] > 0.0:
			reason = &"cooldown"
		elif not free_override and current_stamina < float(SKILLS[skill_id]["stamina_cost"]):
			reason = &"stamina"
		return {"ok": reason == &"", "reason": reason, "skill_id": skill_id}


	func apply_ticket_punch(seed_hint: int = 0) -> Dictionary:
		if punch_immune_timer > 0.0:
			return {"applied": false, "punches": ticket_punches, "sealed_slot": -1, "purge_ready": false}
		ticket_punches = mini(3, ticket_punches + 1)
		var eligible: Array[int] = []
		var ultimate_slot: int = -1
		for index: int in range(MODULE_CAPACITY):
			var skill_id: StringName = module_slots[index]
			if skill_id == &"" or slot_sealed_timers[index] > 0.0:
				continue
			if SKILLS[skill_id]["role"] == "ultimate":
				ultimate_slot = index
			else:
				eligible.append(index)
		var picked: int = -1
		if not eligible.is_empty():
			var seed_index: int = posmod(seed_hint, eligible.size()) + ticket_punches
			picked = eligible[posmod(seed_index, eligible.size())]
		elif count_equipped_skills() == 1:
			picked = ultimate_slot
		if picked >= 0:
			slot_sealed_timers[picked] = 6.5
		var result: Dictionary = {
			"applied": true, "punches": ticket_punches, "sealed_slot": picked, "purge_ready": ticket_punches >= 3,
		}
		changed.emit()
		return result


	func clear_ticket_punches(grant_immunity_sec: float = 0.0) -> void:
		ticket_punches = 0
		slot_sealed_timers.fill(0.0)
		punch_immune_timer = maxf(punch_immune_timer, grant_immunity_sec)
		changed.emit()


	func consume_item(belt_index: int) -> StringName:
		if belt_index < 0 or belt_index >= BELT_CAPACITY or item_charges[belt_index] <= 0:
			return &""
		item_charges[belt_index] -= 1
		selected_item_slot = belt_index
		var item_id: StringName = belt_items[belt_index]
		changed.emit()
		return item_id


	func cycle_selected_item(step: int = 1) -> int:
		selected_item_slot = posmod(selected_item_slot + posmod(step, BELT_CAPACITY), BELT_CAPACITY)
		changed.emit()
		return selected_item_slot


	func set_primary_weapon(weapon_id: StringName) -> bool:
		if not PRIMARY_WEAPONS.has(weapon_id):
			return false
		primary_weapon_id = weapon_id
		changed.emit()
		return true


	func set_offhand_gear(gear_id: StringName) -> bool:
		if not OFFHAND_GEARS.has(gear_id):
			return false
		offhand_gear_id = gear_id
		changed.emit()
		return true
