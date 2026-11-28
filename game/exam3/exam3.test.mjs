import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '../..');

function createHarness(initialStorage = {}) {
  const store = new Map(Object.entries(initialStorage));
  const localStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k)
  };

  const sandbox = {
    console,
    Math,
    Date,
    JSON,
    Number,
    String,
    Boolean,
    Array,
    Object,
    Set,
    Map,
    RegExp,
    parseInt,
    parseFloat,
    isNaN,
    setTimeout,
    clearTimeout,
    setInterval,
    clearInterval,
    localStorage
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);

  const scripts = [
    'sim/data/shop_catalog.js',
    'sim/data/world_cast.js',
    'sim/engine/rule_engine.js',
    'game/exam-save.js',
    'game/exam3/data_world.js',
    'game/exam3/data_docs.js',
    'game/exam3/data_workbenches.js',
    'game/exam3/engine_core.js',
    'game/exam3/story_acts.js',
    'game/exam3/ui_render.js'
  ];

  for (const rel of scripts) {
    const code = fs.readFileSync(path.join(ROOT, rel), 'utf8');
    vm.runInContext(code, sandbox, { filename: rel });
  }

  return { sandbox, store };
}

test('Exam 3 HTML, CSS & Three.js 30-deg Cylinder Placeholder Stage contract resolve cleanly without forbidden rules', () => {
  const html = fs.readFileSync(path.join(ROOT, 'game/exam3_falling_train.html'), 'utf8');
  const css = fs.readFileSync(path.join(ROOT, 'game/diorama_stage.css'), 'utf8');
  const eng3d = fs.readFileSync(path.join(ROOT, 'game/diorama_engine_3d.js'), 'utf8');
  const uiCode = fs.readFileSync(path.join(ROOT, 'game/exam3/ui_render.js'), 'utf8');

  assert.equal(/backdrop-filter/i.test(html), false, 'Exam 3 HTML must not mention backdrop-filter');
  assert.equal(/backdrop-filter/i.test(css), false, 'diorama_stage.css must not mention backdrop-filter');
  assert.equal(/backdrop-filter/i.test(uiCode), false, 'Exam 3 UI JS must not mention backdrop-filter');

  assert.ok(html.includes('../sim/vendor/three.min.js'), 'Must load Three.js vendor runtime');
  assert.ok(html.includes('diorama_engine_3d.js'), 'Must load 3D cylinder placeholder stage engine');
  assert.ok(html.includes('window.EXAM3_ART_MANIFEST'), 'Must expose EXAM3_ART_MANIFEST hot-swap table');
  assert.ok(eng3d.includes('CylinderGeometry'), 'Stage engine must use Three.js CylinderGeometry placeholders');
  assert.ok(eng3d.includes('isoOffsetX: -16.0'), 'Stage engine must align 1:1 with CyberShp ortho camera angle');

  assert.equal(fs.existsSync(path.join(ROOT, 'game/assets/exam3')), false, 'No unapproved self-generated AI art directory');
});

test('Exam 2 DEATH_EXAM_S1E2_RESULT inherits cleanly into Exam 3 across both worldlines', () => {
  // Case A: Lone Sword Vow worldline
  {
    const exam2Bridge = JSON.stringify({
      exam2_cleared: true,
      ending_id: 'M1_LONE_SWORD',
      worldline: 'lone_sword_vow',
      survivors: [],
      points_remaining: 12,
      c_tier_unlocked: true,
      shop_owned: ['C002', 'C001', 'C005', 'G001'],
      vow_taken: true
    });
    const { sandbox } = createHarness({ DEATH_EXAM_S1E2_RESULT: exam2Bridge });
    const eng = sandbox.EXAM3_ENGINE;
    eng.init('loadout_select');
    assert.equal(eng.S.inheritedFromExam2, true);
    assert.equal(eng.S.worldline, 'lone_sword_vow');
    assert.equal(eng.S.carryPoints, 12);

    eng.applyLoadoutAndStart('inherit');
    assert.equal(eng.S.stage, 'play');
    assert.equal(eng.hasItem('bronze_sword'), true);
    assert.equal(eng.hasItem('xiaolian_manual'), true);
    assert.equal(eng.hasItem('golden_gate_ward'), true);
  }

  // Case B: Hidden Old Squad Survives worldline
  {
    const exam2Miracle = JSON.stringify({
      exam2_cleared: true,
      ending_id: 'IF_MIRACLE',
      worldline: 'old_squad_survives',
      survivors: ['zhou', 'chen', 'fang'],
      points_remaining: 20,
      c_tier_unlocked: true,
      shop_owned: ['C002', 'C001', 'T009'],
      vow_taken: true
    });
    const { sandbox } = createHarness({ DEATH_EXAM_S1E2_RESULT: exam2Miracle });
    const eng = sandbox.EXAM3_ENGINE;
    eng.init('loadout_select');
    eng.applyLoadoutAndStart('inherit');
    assert.equal(eng.S.worldline, 'old_squad_survives');
    assert.equal(eng.hasItem('carbon_pulley'), true);
    assert.ok(eng.S.history.some(h => h.text.includes('周衡')), 'Opening scene should include Zhou Heng encrypted hail');
  }
});

test('15-minute 90° orbital pod folding physics gates Pod 4 ceiling hatch until aligned', () => {
  const { sandbox } = createHarness();
  const eng = sandbox.EXAM3_ENGINE;
  const story = sandbox.EXAM3_STORY;

  eng.init('loadout_select');
  eng.applyLoadoutAndStart('vow_standard');

  // Advance to 10 min (still < 15 min, so foldAngle === 0)
  story.dispatch('do_early_coin_test');
  story.dispatch('finish_protect_to_r1');
  story.submitRound1Choice('pod_4');
  assert.equal(eng.S.foldAngle, 0);

  // Move to pod_4 before blackbox/fold and attempt prying ceiling hatch -> blocked
  story.moveToRoom('pod_4');
  assert.equal(eng.S.elapsedMin, 13);
  assert.equal(eng.S.foldAngle, 0);
  eng.runWorkbenchAction('wb_pod4_hatch', 'ceiling_hatch', 'pry_hatch');
  assert.equal(eng.S.wb.pod4HatchPried, false);

  // Advance past 15 min -> triggers 90° rotation fold automatically!
  story.waitOrbitStep();
  assert.ok(eng.S.elapsedMin >= 15);
  assert.equal(eng.S.foldAngle, 90);
  assert.ok(eng.S.altitudeKm < 118);
});

test('Lethal trap: pulling green valve at Pod 2 releases "引路人" and triggers immediate GameOver', () => {
  const { sandbox } = createHarness();
  const eng = sandbox.EXAM3_ENGINE;
  const story = sandbox.EXAM3_STORY;

  eng.init('loadout_select');
  eng.applyLoadoutAndStart('vow_standard');
  story.dispatch('do_early_coin_test');
  story.dispatch('finish_protect_to_r1');
  story.submitRound1Choice('pod_4');

  story.moveToRoom('pod_4');
  story.moveToRoom('pod_3');
  story.moveToRoom('pod_2');
  assert.equal(eng.S.room, 'pod_2');

  // Cannot walk directly into welded pod_1
  story.moveToRoom('pod_1');
  assert.equal(eng.S.room, 'pod_2');

  // Pulling green manual valve triggers instant wipeout
  eng.runWorkbenchAction('wb_pod2_seal', 'green_valve', 'pull_green_valve');
  assert.equal(eng.S.stage, 'gameover');
  assert.match(eng.S.gameOverReason, /引路人/);
});

test('Benchmark Veteran Route: 6-min coin test -> save Xu Tan -> 90° hatch -> slash cable save Lu Jin -> B-04 -> G037 squad -> Main Hall sync', () => {
  const { sandbox } = createHarness();
  const eng = sandbox.EXAM3_ENGINE;
  const story = sandbox.EXAM3_STORY;

  eng.init('loadout_select');
  eng.applyLoadoutAndStart('vow_standard');

  // Act 1: 6-min coin test & touch porthole (70℃ + ORB-CHAIN-09)
  story.dispatch('do_early_coin_test');
  assert.equal(eng.S.flags.gravity_tested, true);
  eng.runDocAction('touch_porthole');
  assert.equal(eng.hasItem('ev_microgravity'), true);

  // Round 1: Reject broadcast, lead rookies to middle pods
  story.dispatch('finish_protect_to_r1');
  story.dispatch('r1_pick_pod4');
  assert.equal(eng.S.roundDone[1], true);
  assert.equal(eng.S.room, 'pod_5');

  // Act 2: Dump CAN bus blackbox -> 10s cyber-hound crisis -> Xiaolian + Golden Gate Ward combo!
  eng.runWorkbenchAction('wb_bus_port', 'blackbox_dump', 'dump_log');
  assert.ok(eng.S.activeCrisis);
  assert.equal(eng.S.activeCrisis.id, 'CRISIS_HOUND_XUTAN');
  eng.resolveCrisis('xiaolian_ward_combo');
  assert.equal(eng.S.flags.xutan_saved_unscathed, true);
  assert.equal(eng.hasItem('ev_blackbox_log'), true);
  assert.equal(eng.S.foldAngle, 90, 'Time reaches >=15m after blackbox battle, rotating pods by 90°');

  // Send electronic unlock pulse from Pod 5 to Pod 4 ceiling ring
  eng.runWorkbenchAction('wb_bus_port', 'unlock_pod4_ring', 'send_unlock_pulse');
  assert.equal(eng.S.wb.pod4UnlockedElectronic, true);

  // Round 2: Submit full two-layer deduction
  story.submitRound2Answer('orbital_guide_trap');
  assert.equal(eng.S.roundDone[2], true);

  // Move to Pod 4, search prybar, pry 90° ceiling hatch -> immediately triggers Act 3 Zhao Kai valve betrayal & Lu Jin airlock crisis!
  story.moveToRoom('pod_4');
  story.searchCurrentRoom();
  assert.equal(eng.hasItem('heavy_prybar'), true);
  eng.runWorkbenchAction('wb_pod4_hatch', 'ceiling_hatch', 'pry_hatch');

  assert.equal(eng.S.wb.pod4HatchPried, true);
  assert.equal(eng.S.difficulty, 'C+');
  assert.equal(eng.S.npcs.zhaokai.alive, false);
  assert.ok(eng.S.activeCrisis);
  assert.equal(eng.S.activeCrisis.id, 'CRISIS_LUJIN_AIRLOCK');

  // Act 3 Climax: Slash overhead optic cable with Xiaolian Sword Intent to save Lu Jin!
  eng.resolveCrisis('slash_overhead_cable');
  assert.equal(eng.S.flags.lujin_airlock_saved, true);
  assert.ok(eng.S.npcs.lujin.trust >= 90);

  // Optional 180s B-04 cryo-pod defense + final ejection
  story.dispatch('accept_b04_rescue');
  assert.equal(eng.S.wb.b04ResearcherExtracted, true);
  assert.equal(eng.hasItem('ev_cryo_index'), true);
  story.dispatch('final_eject_launch');

  assert.equal(eng.S.stage, 'space');
  assert.equal(eng.S.settlement.endingId, 'E3_PERFECT_VETERAN');
  assert.ok(eng.S.points >= 72);

  // Form official 4-person squad (G037, -20 share) & redeem C-tier B026 先天剑骨雏形 (-45)
  assert.equal(eng.formOfficialSquad(), true);
  assert.equal(eng.S.flags.squad_charter_formed, true);
  assert.ok(eng.S.shopOwned.includes('G037'));
  assert.equal(eng.buySpaceItem('B026'), true);
  assert.ok(eng.S.shopOwned.includes('B026'));

  // Sync into Crimson Vortex Main Terminal & verify rule_engine.js loads it cleanly!
  const synced = eng.syncToMainSimulator();
  assert.ok(synced);
  assert.equal(synced.squadFounded, true);
  assert.equal(synced.relationships.lujin.trust, 90);
  assert.equal(synced.relationships.yanci.trust, 78);
  assert.equal(synced.relationships.xutan.trust, 80);

  const loadedInMain = sandbox.INFINITY.Engine.load();
  assert.ok(loadedInMain, 'Main simulator rule_engine.js must load synced Exam 3 state');
  assert.equal(loadedInMain.player.permission, 'C');
  const loadoutIds = loadedInMain.player.loadout.map(x => x.id);
  assert.ok(loadoutIds.includes('G037'), 'Main Hall loadout must contain G037 小队正式建队凭证');
  assert.ok(loadoutIds.includes('B026'), 'Main Hall loadout must contain B026 先天剑骨雏形');
  assert.ok(loadoutIds.includes('C001'), 'Main Hall loadout must contain C001 宵练剑意');
});

test('Hidden Dual-Squad Worldline (miracle_veterans) reaches S-rank E3_DUAL_SQUAD_ALLIANCE', () => {
  const { sandbox } = createHarness();
  const eng = sandbox.EXAM3_ENGINE;
  const story = sandbox.EXAM3_STORY;

  eng.init('loadout_select');
  eng.applyLoadoutAndStart('miracle_veterans');
  assert.equal(eng.S.worldline, 'old_squad_survives');

  story.dispatch('do_early_coin_test');
  story.dispatch('finish_protect_to_r1');
  story.dispatch('r1_pick_pod4');
  eng.runWorkbenchAction('wb_bus_port', 'blackbox_dump', 'dump_log');
  eng.resolveCrisis('xiaolian_ward_combo');
  eng.runWorkbenchAction('wb_bus_port', 'unlock_pod4_ring', 'send_unlock_pulse');
  story.submitRound2Answer('orbital_guide_trap');

  story.moveToRoom('pod_4');
  eng.runWorkbenchAction('wb_pod4_hatch', 'ceiling_hatch', 'pry_hatch');
  eng.resolveCrisis('slash_overhead_cable');
  story.dispatch('accept_b04_rescue');
  story.dispatch('final_eject_launch');

  assert.equal(eng.S.stage, 'space');
  assert.equal(eng.S.settlement.endingId, 'E3_DUAL_SQUAD_ALLIANCE');
  assert.equal(eng.formOfficialSquad(), true);
  assert.match(eng.S.spaceNote, /双队正式缔结同盟/);
});
