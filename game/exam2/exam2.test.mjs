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
    'game/exam2/data_world.js',
    'game/exam2/data_docs.js',
    'game/exam2/data_workbenches.js',
    'game/exam2/engine_core.js',
    'game/exam2/story_acts.js'
  ];

  for (const rel of scripts) {
    const code = fs.readFileSync(path.join(ROOT, rel), 'utf8');
    vm.runInContext(code, sandbox, { filename: rel });
  }

  return { sandbox, store };
}

test('Exam 2 HTML, CSS & Three.js 30-deg Cylinder Placeholder Stage contract resolve cleanly without forbidden rules', () => {
  const html = fs.readFileSync(path.join(ROOT, 'game/exam2_blackwater_dock.html'), 'utf8');
  const css = fs.readFileSync(path.join(ROOT, 'game/diorama_stage.css'), 'utf8');
  const eng3d = fs.readFileSync(path.join(ROOT, 'game/diorama_engine_3d.js'), 'utf8');
  const uiCode = fs.readFileSync(path.join(ROOT, 'game/exam2/ui_render.js'), 'utf8');

  assert.equal(/backdrop-filter/i.test(html), false, 'Exam 2 HTML must not use backdrop-filter');
  assert.equal(/backdrop-filter/i.test(css), false, 'diorama_stage.css must not use backdrop-filter');
  assert.equal(/backdrop-filter/i.test(uiCode), false, 'Exam 2 UI JS must not use backdrop-filter');

  assert.ok(html.includes('../sim/vendor/three.min.js'), 'Must load Three.js vendor runtime');
  assert.ok(html.includes('diorama_engine_3d.js'), 'Must load 3D cylinder placeholder stage engine');
  assert.ok(html.includes('window.EXAM2_ART_MANIFEST'), 'Must expose EXAM2_ART_MANIFEST hot-swap table');
  assert.ok(eng3d.includes('CylinderGeometry'), 'Stage engine must use Three.js CylinderGeometry placeholders');
  assert.ok(eng3d.includes('OrthographicCamera'), 'Stage engine must use true 2.5D OrthographicCamera');

  assert.equal(fs.existsSync(path.join(ROOT, 'game/assets/exam2')), false, 'No unapproved self-generated AI art directory');
});

test('Exam 1 DEATH_EXAM_S1_SAVE seamlessly inherits into Exam 2 and supports emergency T009 supply', () => {
  const exam1Save = JSON.stringify({
    exam1_cleared: true,
    player_origin: 'arch',
    route_id: 'M1_gate_break',
    team_alignment: 'zhou_squad',
    survivors: ['zhou', 'chen', 'su'],
    unique_relic: 'bone_clapper',
    net_points_remaining: 22,
    c_tier_unlocked: false,
    redeemed_loadout: ['C002', 'G001']
  });

  const { sandbox } = createHarness({ DEATH_EXAM_S1_SAVE: exam1Save });
  const eng = sandbox.EXAM2_ENGINE;
  eng.init('loadout_select');

  assert.equal(eng.S.inheritedFromExam1, true);
  assert.equal(eng.S.carryPoints, 22);
  assert.equal(eng.buyPreExamSupply('carbon_pulley'), true);
  assert.equal(eng.S.carryPoints, 7);

  eng.applyLoadoutAndStart('inherit');
  assert.equal(eng.S.stage, 'play');
  assert.equal(eng.hasItem('bronze_sword'), true);
  assert.equal(eng.hasItem('carbon_pulley'), true);
  assert.equal(eng.hasItem('bone_clapper'), true);
});

test('04:20 Fang Rui puddle crisis: 10s flame cauterization saves Fang, timeout causes parasitism', () => {
  // Case A: Flame cauterization within 10s window
  {
    const { sandbox } = createHarness();
    const eng = sandbox.EXAM2_ENGINE;
    eng.init('loadout_select');
    eng.applyLoadoutAndStart('std_sword');

    eng.advanceTime({ sec: 265 }); // 04:25 >= 04:20
    assert.ok(eng.S.activeCrisis, '04:20 puddle crisis should open');
    assert.equal(eng.S.activeCrisis.id, 'CRISIS_FANG_WRIST');

    eng.resolveCrisis('cauterize_flame');
    assert.equal(eng.S.npcs.fang.savedClean, true);
    assert.equal(eng.S.npcs.fang.parasitized, false);
    assert.equal(eng.hasItem('ev_charred_filament'), true);
    assert.equal(eng.S.round, 1);
  }

  // Case B: Timeout leads to silent deep-vein parasitism
  {
    const { sandbox } = createHarness();
    const eng = sandbox.EXAM2_ENGINE;
    eng.init('loadout_select');
    eng.applyLoadoutAndStart('std_sword');
    eng.advanceTime({ sec: 265 });
    eng.timeoutCrisis();
    assert.equal(eng.S.npcs.fang.parasitized, true);
    assert.equal(eng.S.npcs.fang.savedClean, false);
  }
});

test('Round 2 wording traps (pumping dry or sealing dry gate) lead to reef/trap wipeout', () => {
  const { sandbox } = createHarness();
  const eng = sandbox.EXAM2_ENGINE;
  const story = sandbox.EXAM2_STORY;
  eng.init('loadout_select');
  eng.applyLoadoutAndStart('std_sword');

  story.interceptFangEarly();
  eng.advanceTime({ sec: 300 });
  story.submitRound2Choice('seal_gate');
  assert.equal(eng.S.wb.gateSealedShut, true);

  story.triggerAct2TurningPoint();
  story.executeAct3Finale();
  assert.equal(eng.S.stage, 'gameover');
  assert.match(eng.S.gameOverReason, /封死防波干闸/);
});

test('Benchmark Route M1 (独活 · 不杀之剑): unlocks C-tier, buys C001+C005, and syncs cleanly to main simulator', () => {
  const { sandbox } = createHarness();
  const eng = sandbox.EXAM2_ENGINE;
  const story = sandbox.EXAM2_STORY;

  eng.init('loadout_select');
  eng.applyLoadoutAndStart('std_sword');

  // Miss 04:20 interception -> Fang Rui gets parasitized
  eng.advanceTime({ sec: 270 });
  eng.resolveCrisis('wrap_bandage_ignore');
  assert.equal(eng.S.npcs.fang.parasitized, true);

  // Explore infirmary & drydock to repair lifeboat hose and read docs
  story.moveToRoom('corridor_bridge');
  story.moveToRoom('infirmary');
  story.searchCurrentRoom();
  story.submitRound1Answer('parasite_filament');
  assert.equal(eng.S.roundDone[1], true);

  story.moveToRoom('corridor_bridge');
  story.moveToRoom('drydock_3');
  story.searchCurrentRoom();
  eng.runWorkbenchAction('wb_lifeboat', 'fuel_hose', 'seal_hose');
  assert.equal(eng.S.wb.hoseRepaired, true);

  // See through Round 2 wording trap
  story.submitRound2Choice('hold_for_tide');
  assert.equal(eng.S.roundDone[2], true);

  // Act 2: Fang Rui betrays -> Zhou Heng sacrifices himself at corridor blast door
  story.triggerAct2TurningPoint();
  assert.equal(eng.S.activeCrisis.id, 'CRISIS_FANG_BETRAYAL');
  eng.resolveCrisis('parry_with_sword');
  assert.equal(eng.S.npcs.zhou.alive, false);
  assert.equal(eng.S.npcs.chen.alive, true);

  // Wait for full tide >= 3.2m and launch Act 3 -> Chen Mo sacrifices at 20s valve
  story.triggerRound3LaunchReady();
  assert.ok(eng.S.tideMeters >= 3.2);
  story.executeAct3Finale();

  assert.equal(eng.S.stage, 'space');
  assert.equal(eng.S.settlement.endingId, 'M1_LONE_SWORD');
  assert.equal(eng.S.settlement.worldline, 'lone_sword_vow');
  assert.equal(eng.S.npcs.chen.alive, false);
  assert.ok(eng.S.points >= 60, 'Player should have >= 60 pts to afford C001 (35) + C005 (25)');

  // Take non-killing defensive sword vow & buy C001 + C005
  eng.takeSwordVow();
  assert.equal(eng.S.flags.vow_taken, true);
  assert.equal(eng.buySpaceItem('C001'), true);
  assert.equal(eng.buySpaceItem('C005'), true);

  // Sync into main simulator state and verify sim/engine/rule_engine.js loads it cleanly!
  const synced = eng.syncToMainSimulator();
  assert.ok(synced);
  const loadedInMain = sandbox.INFINITY.Engine.load();
  assert.ok(loadedInMain, 'rule_engine.js must load synced Exam 2 state');
  assert.equal(loadedInMain.player.permission, 'C');
  const loadoutIds = loadedInMain.player.loadout.map(x => x.id);
  assert.ok(loadoutIds.includes('C001'), 'Main Hall loadout must contain C001 宵练剑意');
  assert.ok(loadoutIds.includes('C005'), 'Main Hall loadout must contain C005 闭以金关·画地界');
});

test('True Hidden 4-Condition Route IF_MIRACLE (逆转黑潮 · 老队存续线): all 4 survive with 0 casualties', () => {
  const { sandbox } = createHarness();
  const eng = sandbox.EXAM2_ENGINE;
  const story = sandbox.EXAM2_STORY;

  eng.init('loadout_select');
  eng.applyLoadoutAndStart('rig_breaker'); // Carries T009 carbon_pulley + storm_lighter + C002

  // Condition 1: Intercept Fang Rui before 04:20
  story.interceptFangEarly();
  assert.equal(eng.S.npcs.fang.savedClean, true);
  eng.advanceTime({ sec: 300 }); // Enter Round 1 at 05:00

  // Condition 2: Search pump_room and pull 3-phase copper fuse with insulated_plier
  story.moveToRoom('pump_room');
  story.searchCurrentRoom();
  eng.runWorkbenchAction('wb_pump_station', 'main_breaker', 'pull_fuse');
  assert.equal(eng.S.wb.pumpDisabled, true);

  // Repair lifeboat hose using tape from infirmary
  story.moveToRoom('corridor_bridge');
  story.moveToRoom('infirmary');
  story.searchCurrentRoom();
  story.submitRound1Answer('parasite_filament');

  // Answer Round 2 if prompted or hold for tide
  if (eng.S.round >= 2 && !eng.S.round2Choice) {
    story.submitRound2Choice('hold_for_tide');
  }

  // Condition 3: Before 70 min, rally Zhou & Chen at sluice_tower to stage 80kg anchor & rig T009 pulley
  story.moveToRoom('sluice_tower');
  story.searchCurrentRoom();
  eng.runWorkbenchAction('wb_sluice_rig', 'anchor_weight', 'team_stage_anchor');
  assert.equal(eng.S.wb.anchorStaged, true);
  eng.runWorkbenchAction('wb_sluice_rig', 'pulley_valve_rig', 'rig_pulley');
  assert.equal(eng.S.wb.pulleyRigged, true);

  // Condition 4: Seal fuel hose & tie 35m slipknot line to lifeboat stern cleat at drydock_3
  story.moveToRoom('drydock_3');
  if (eng.S.round >= 2 && !eng.S.round2Choice) {
    story.submitRound2Choice('hold_for_tide');
  }
  eng.runWorkbenchAction('wb_lifeboat', 'fuel_hose', 'seal_hose');
  eng.runWorkbenchAction('wb_lifeboat', 'stern_cleat', 'tie_stern_slipknot');
  assert.equal(eng.isMiracleReady(), true);

  // Resolve Act 2 & launch full-tide Act 3 escape
  if (!eng.S.flags.act2_resolved) story.triggerAct2TurningPoint();
  story.triggerRound3LaunchReady();
  story.executeAct3Finale();

  assert.equal(eng.S.stage, 'space');
  assert.equal(eng.S.settlement.endingId, 'IF_MIRACLE');
  assert.equal(eng.S.settlement.worldline, 'old_squad_survives');
  assert.deepEqual(eng.S.settlement.survivors.sort(), ['chen', 'fang', 'zhou']);
  assert.ok(eng.S.points >= 78);
});
