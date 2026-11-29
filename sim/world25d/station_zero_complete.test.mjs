import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const read = path => readFileSync(new URL('../../' + path, import.meta.url), 'utf8');
const storage = new Map();
const sandbox = vm.createContext({
  console, setTimeout, clearTimeout, document: { activeElement: null },
  localStorage: {
    getItem: key => storage.get(key) ?? null,
    setItem: (key, value) => storage.set(key, value)
  }
});
for (const script of [
  'sim/vendor/three.min.js', 'sim/data/art_tokens.js', 'sim/data/shop_catalog.js',
  'sim/data/world_cast.js', 'sim/data/scenario_station_zero.js',
  'sim/engine/rule_engine.js', 'sim/engine/ai_director.js', 'sim/world25d/station_map.js',
  'sim/world25d/scene_architect.js', 'sim/world25d/skill_archetypes.js',
  'sim/world25d/engine_25d.js'
]) {
  let code = read(script);
  if (script.endsWith('/engine_25d.js')) {
    const marker = '  INFINITY.World25D = {';
    assert.ok(code.includes(marker));
    code = code.replace(marker, '  global.TestSession = EngineSession;\n' +
      '  global.attachTestSession = function (session) { activeSession = session; };\n' + marker);
  }
  vm.runInContext(code, sandbox, { filename: script });
}
const { Engine, AI, SCENARIOS, StationMap, SceneArchitect, World25D } = sandbox.INFINITY;
const { THREE, TestSession } = sandbox;

function headlessSession(player = {}, callbacks = {}) {
  const session = new TestSession({}, { player }, callbacks);
  session.scene = new THREE.Scene();
  for (const key of ['getCharTex', 'getCharNormalTex', 'getCharEmissiveTex', 'getPropTex', 'getCastShadowTex', 'getContactShadowTex']) {
    session[key] = () => new THREE.Texture();
  }
  session.initLoadout();
  session.buildInteractables();
  session.buildActors();
  session.buildGhostTrain();
  session.mounted = true;
  return session;
}

function moveTo(actor, location) {
  actor.x = location.x;
  actor.z = location.z;
}

test('all four rounds publish in order and only the first three award round points', () => {
  const progress = World25D.evaluateExamRoundProgression;
  const initial = Object.freeze({
    publishedRounds: Object.freeze([1]), roundsCompleted: Object.freeze([]),
    afcGateCleared: true, discoveredClueIds: ['clue_broadcast_echo'], elapsedSec: 40
  });
  assert.equal(progress(initial, { zoneId: 'concourse' }).currentRound, 1);
  const r2 = progress(initial, { previousZoneId: 'concourse', zoneId: 'corridor' });
  assert.deepEqual(Array.from(r2.publishedRounds), [1, 2]);
  assert.deepEqual(Array.from(r2.roundsCompleted), [1]);
  assert.equal(r2.roundPoints, 25);
  const clear = progress({ ...r2, hasRedStampPass: true }, { zoneId: 'platform0' });
  assert.equal(clear.currentRound, 2);
  assert.deepEqual(Array.from(clear.roundsCompleted), [1, 2]);
  assert.equal(clear.roundPoints, 65);
  const r3 = progress(clear, { type: 'whistle2_departed' });
  assert.deepEqual(Array.from(r3.publishedRounds), [1, 2, 3]);
  const r4 = progress({ ...r3, overridePct: 100 });
  assert.equal(r4.currentRound, 4);
  assert.deepEqual(Array.from(r4.publishedRounds), [1, 2, 3, 4]);
  assert.deepEqual(Array.from(r4.roundsCompleted), [1, 2, 3]);
  assert.equal(r4.roundPoints, 120);
  assert.equal(r4.returnVortexOpen, true);
  assert.equal(r4.returnVortexTimer, 15);
  assert.equal(progress({ ...r4, overridePct: 100, returnVortexTimer: 7 }).returnVortexTimer, 7);
});

test('all 8 main clues and 19 interactables are walkable and clear of ground props', () => {
  const items = StationMap.getInteractables();
  const clues = Array.from(items.filter(item => item.type === 'clue'), item => item.clueId).sort();
  const declared = Array.from(SCENARIOS.station_zero.clues, clue => clue.id).sort();
  assert.equal(items.length, 19);
  assert.equal(clues.length, 8);
  assert.deepEqual(clues, declared);
  const { turnstiles, benches, serverRacks, cratesAndBarricades } = SceneArchitect.getZonePropSpecs();
  const props = [...turnstiles, ...benches, ...serverRacks, ...cratesAndBarricades];
  for (const item of items) {
    assert.ok(StationMap.isWalkable(item.x, item.z), item.id);
    for (const prop of props) assert.ok(Math.hypot(item.x - prop.x, item.z - prop.z) >= 2, item.id);
  }
});

test('equipped loadout drives passive recon and the rendered aura orbiters', () => {
  const loadout = [{ id: 'recon', name: '声呐仪', tags: ['侦察'] }];
  const ownedItems = [{ id: 'inactive', name: '铁剑' }];
  const session = headlessSession({ loadout, ownedItems });
  assert.equal(World25D.getPlayerEquippedItems(session.state.player), loadout);
  assert.equal(World25D.getPlayerEquippedItems({ loadout: [], ownedItems }), ownedItems);
  assert.equal(session.hasPassiveReconCapability(), true);
  const aura = session.buildPlayerBuildAura(new THREE.Group(), { orbiterCount: 3 });
  assert.equal(aura.orbiters.length, 3);
});

test('parry sweet spot is confined to the final quarter second', () => {
  assert.equal(World25D.evaluateParryTiming(0.25, 1.2), 'sweet_spot');
  assert.equal(World25D.evaluateParryTiming(0.255, 1.2), 'sweet_spot');
  assert.equal(World25D.evaluateParryTiming(0.256, 1.2), 'early_guard');
  assert.equal(World25D.evaluateParryTiming(0, 1.2), 'miss');
  assert.equal(World25D.evaluateParryTiming(-0.1, 1.2), 'miss');
});

test('Inspector perception distinguishes silent blindspots, shadows, flashlight and forged tickets', () => {
  const evaluate = World25D.evaluateInspectorPerception;
  const params = { phase: 1, currentRound: 1, flashlightOn: false, moving: false, hasLos: true, dist: 3 };
  const blindspot = evaluate(params);
  assert.equal(blindspot.blindspotActive, true);
  assert.equal(blindspot.detected, true);
  assert.equal(blindspot.effectiveSightRange, 3.2);
  assert.equal(blindspot.suspicionRate, -20);
  const clue = evaluate({ ...params, hasSightClue: true });
  assert.equal(clue.effectiveSightRange, 2);
  assert.equal(clue.detected, false);
  const shadow = evaluate({ ...params, moving: true });
  assert.equal(shadow.effectiveSightRange, 11.83);
  assert.equal(shadow.blindspotActive, false);
  assert.equal(evaluate({ ...params, currentRound: 3 }).effectiveSightRange, 11.83);
  assert.equal(evaluate({ ...params, moving: true, stealthActive: true }).effectiveSightRange, 5.2);
  const lit = evaluate({ ...params, flashlightOn: true });
  assert.equal(lit.effectiveSightRange, 26);
  assert.equal(evaluate({ ...params, flashlightOn: true, hasForgedTicket: true }).suspicionRate, lit.suspicionRate * 2.2);
  assert.equal(evaluate({ ...params, flashlightOn: true, hasLos: false }).detected, false);
});

test('live console interlock enforces Shen Yan’s 75% betrayal and Xu Tan’s 80% manual latch', () => {
  const session = headlessSession();
  const sub = session.interactables.find(item => item.id === 'int_console_substation');
  const dispatch = session.interactables.find(item => item.id === 'int_console_dispatch');
  const { xutan, shenyan } = session.squadById;
  moveTo(session.player, sub);
  moveTo(xutan, sub);
  assert.equal(session.advanceConsole(dispatch, 100, 'player'), false);
  assert.equal(dispatch.progress, 0);
  assert.equal(session.advanceConsole(sub, 100, 'player'), true);
  assert.equal(sub.progress, 75);
  assert.equal(session.substationDoorLocked, true);
  assert.equal(session.confirmRemoteConsoleLatch('xutan'), false);
  assert.equal(session.exposeShenYanToInspector(), false);

  session.discoveredClueIds.push('clue_shenyan_ledger', 'clue_relay_polarity');
  assert.equal(session.exposeShenYanToInspector(), true);
  assert.equal(session.inspector.huntTargetId, 'shenyan');
  session.updateSubstationIntervention(0.85);
  assert.equal(shenyan.alive, false);
  assert.equal(shenyan.neutralized, true);
  assert.equal(session.stats.shenyanCountered, true);
  assert.equal(session.salvageParts, 2);
  assert.equal(session.substationDoorLocked, false);

  session.advanceConsole(sub, 100, 'xutan');
  assert.equal(sub.progress, 80);
  assert.equal(sub.done, false);
  assert.equal(session.advanceConsole(sub, 20, 'xutan'), false);
  assert.equal(session.advanceConsole(dispatch, 100, 'player'), false);
  assert.equal(session.confirmRemoteConsoleLatch('xutan'), true);
  assert.equal(sub.progress, 100);
  assert.equal(sub.done, true);
  assert.equal(session.stationBlackoutTimer, 6);
  assert.equal(session.mimicRelayCut, true);
  assert.equal(session.player.shieldHp, 30);
  assert.equal(session.advanceConsole(dispatch, 20, 'player'), true);
  assert.equal(dispatch.progress, 20);
});

test('a live squadmate can be rescued by E before the 35-second bleedout', () => {
  const session = headlessSession();
  const { yanci, xutan } = session.squadById;
  session.damageAlly(yanci, 999);
  assert.equal(yanci.hp, 0);
  assert.equal(yanci.alive, true);
  assert.equal(yanci.downed, true);
  assert.equal(yanci.bleedoutTimer, 35);
  assert.equal(session.stats.squadDeaths, 0);
  assert.equal(session.getSnapshot().presentNpcs.includes('yanci'), false);
  session.updateDownedAlly(yanci, 34.9);
  moveTo(session.player, yanci);
  session.triggerInteract();
  assert.equal(yanci.downed, false);
  assert.equal(yanci.hp, Math.round(yanci.maxHp * 0.45));
  assert.equal(yanci.invulnTimer, 2);
  assert.equal(session.player.limitGauge, 35);
  assert.equal(session.stats.alliesRevived, 1);
  session.damageAlly(xutan, 999);
  session.updateDownedAlly(xutan, 35);
  assert.equal(xutan.alive, false);
  assert.equal(session.stats.squadDeaths, 1);
});

test('Round 4 immunity survives attacks and the star cleave bypasses all wards at 5.5s', () => {
  const results = [];
  const session = headlessSession({}, { onExamEnd: (ending, stats) => results.push({ ending, stats }) });
  session.returnVortexOpen = true;
  session.slowMo = true;
  assert.equal(session.startRound4AlienPurge(), true);
  assert.equal(session.returnVortexOpen, false);
  assert.equal(session.round4Active, true);
  assert.equal(session.slowMo, false);
  const alien = session.alienExecutioner;
  session.damageEncounterTarget(alien, 5000, 0, 0);
  assert.equal(alien.hp, alien.maxHp);
  assert.equal(alien.immune, true);
  session.player.invulnTimer = session.player.shieldTimer = session.player.limitActiveTimer = 10;
  session.player.shieldHp = 500;
  session.updateAlienPurge(5.49);
  assert.equal(results.length, 0);
  session.updateAlienPurge(0.02);
  assert.equal(session.player.hp, 0);
  assert.equal(results[0]?.ending, 'fourth_round_annihilation');
  assert.equal(results[0].stats.round4Active, true);
  assert.equal(results.length, 1);
});

const fullVitals = Object.freeze({ hp: 100, maxHp: 100, sanity: 100, maxSanity: 100 });
const ledger = (ending, stats = {}, player = {}) => Engine.computeExamLedger(ending, stats, { ...fullVitals, points: 150, ...player });

test('ledger itemizes capped rewards and mandatory deductions with end-of-exam vitals', () => {
  const settled = ledger('perfect_override', {
    roundPoints: '120', cluesFoundCount: 8, envCluesFoundCount: 22, elapsedSec: 240,
    limitBreakUsed: true, sweetSpotParries: 9, shenyanCountered: true,
    paradoxShattered: true, trainCrushedBoss: true, weaponDamaged: true,
    hp: 50, sanity: 25, ruleFines: 4.7, squadDeaths: 1
  });
  assert.equal(settled.grade, 'S');
  assert.deepEqual(
    [settled.roundPool, settled.endingBonus, settled.clueBonus, settled.envClueBonus, settled.breakthroughBonus],
    [120, 60, 60, 30, 85]
  );
  assert.equal(settled.grossReward, 355);
  assert.equal(settled.speedBonus, 25);
  assert.equal(settled.ruleFines, 5);
  assert.equal(settled.casualtyPenalty, 25);
  assert.equal(settled.injuryRepairFee, 38);
  assert.equal(settled.totalDeductions, 128);
  assert.equal(settled.netDelta, 227);
  assert.equal(settled.pointsAfter, 377);
  for (const [ending, grade, roundPool, endingBonus] of [
    ['sealed_inspector', 'S-', 120, 45], ['kill_inspector', 'A', 120, 30],
    ['round2_rule_clear', 'B', 65, 25], ['forced_board_survive', 'C', 45, 10]
  ]) {
    const result = ledger(ending);
    assert.deepEqual([result.grade, result.roundPool, result.endingBonus], [grade, roundPool, endingBonus]);
    assert.equal(result.netDelta, roundPool + endingBonus - 60);
  }
  assert.equal(ledger('round2_rule_clear', { elapsedSec: 360 }).speedBonus, 15);
  assert.equal(ledger('round2_rule_clear', { elapsedSec: 361 }).speedBonus, 0);
  assert.equal(ledger('forced_board_survive', { roundPoints: 25 }).roundPool, 25);
  assert.equal(ledger('forced_board_survive', { roundPoints: 0 }).roundPool, 0);
  assert.equal(ledger('forced_board_survive', { roundPoints: 0 }).netDelta, -50);
});

test('all defeat endings zero rewards and charge their own emergency drag fee', () => {
  for (const ending of ['wipeout', 'abandoned_wipeout', 'fallen', 'fourth_round_annihilation']) {
    const alien = ending === 'fourth_round_annihilation';
    const result = ledger(ending, {
      cluesFoundCount: 8, roundPoints: 120, limitBreakUsed: true, elapsedSec: 200, envCluesFoundCount: 22
    });
    assert.deepEqual(
      [result.grossReward, result.roundPool, result.endingBonus, result.clueBonus, result.envClueBonus, result.breakthroughBonus],
      [0, 0, 0, 0, 0, 0]
    );
    assert.equal(result.emergencyDragFee, alien ? 45 : 25);
    assert.equal(result.grade, alien ? 'D-' : 'D');
    assert.equal(result.netDelta, alien ? -105 : -85);
  }
});

test('stateful settlements award one clear, preserve the permission ceiling, and settle trust', () => {
  for (const [permission, ending, newPermission, trustDelta, stats] of [
    ['C', 'perfect_override', 'B', 10, { alliesRevived: 1 }],
    ['B', 'perfect_override', 'B', 6, {}],
    ['D', 'round2_rule_clear', 'C', 6, {}],
    ['C', 'round2_rule_clear', 'C', 6, {}],
    ['C', 'kill_inspector', 'B', -12, { squadDeaths: 1 }],
    ['D', 'sealed_inspector', 'B', 6, {}]
  ]) {
    const state = Engine.reset({ permission });
    const trustBefore = state.relationships.yanci.trust;
    const clearsBefore = state.player.examsCleared;
    Engine.enterScenario('station_zero');
    const result = Engine.settle25DExam(ending, stats);
    assert.equal(result.ok, true);
    assert.equal(state.player.permission, newPermission);
    assert.equal(state.player.examsCleared, clearsBefore + 1);
    assert.equal(state.relationships.yanci.trust, trustBefore + trustDelta);
    assert.equal(Engine.settle25DExam(ending, stats).ok, false);
    assert.equal(state.player.examsCleared, clearsBefore + 1);
  }
});

test('wipeout and legacy fallen paths never increment clears or grant positive points', () => {
  for (const ending of ['wipeout', 'fallen']) {
    const state = Engine.reset({ startPoints: 150 });
    const clears = state.player.examsCleared;
    Engine.enterScenario('station_zero');
    const result = ending === 'fallen' ? Engine.extractFromScenario(ending) : Engine.settle25DExam(ending, {});
    assert.equal(result.ok, true);
    assert.equal(result.settlement.grossReward, 0);
    assert.equal(result.settlement.netDelta, -85);
    assert.equal(state.player.points, 65);
    assert.equal(state.player.examsCleared, clears);
  }
});

test('forced pawn uses paid price at 80% in descending order and preserves unsold gear', () => {
  const state = Engine.reset({ startPoints: 5 });
  const cheap = Object.freeze({ id: 'cheap', name: '护符', price: 15, paidPrice: 10 });
  const pricey = Object.freeze({ id: 'pricey', name: '剑', price: 230, paidPrice: 110 });
  const frozenLoadout = Object.freeze([cheap, pricey]);
  const preview = ledger('wipeout', {}, { ...state.player, loadout: frozenLoadout });
  assert.equal(preview.pawnedItems[0].id, 'pricey');
  assert.equal(preview.pawnedItems[0].pawnValue, 88);
  assert.equal(frozenLoadout.length, 2);
  state.player.loadout = [{ ...cheap }, { ...pricey }];
  Engine.enterScenario('station_zero');
  const { settlement } = Engine.settle25DExam('wipeout', {});
  assert.equal(settlement.erased, false);
  assert.equal(state.player.points, 8);
  assert.deepEqual(Array.from(state.player.loadout, item => item.id), ['cheap']);
  assert.equal(Engine.returnToHall().ok, true);
});

test('unpaid deficits remain ERASED after reload and bar Hall return and entry until reset', () => {
  const state = Engine.reset({ startPoints: 0 });
  state.player.loadout = [{ id: 'cheap', name: '护符', price: 10 }];
  const clears = state.player.examsCleared;
  Engine.enterScenario('station_zero');
  const { settlement } = Engine.settle25DExam('fourth_round_annihilation', { hp: 0, sanity: 0 });
  assert.equal(settlement.erased, true);
  assert.equal(settlement.pawnedItems[0].pawnValue, 8);
  assert.equal(settlement.emergencyDragFee, 45);
  assert.equal(state.player.points, -141);
  assert.equal(state.player.loadout.length, 0);
  assert.equal(state.player.examsCleared, clears);
  assert.equal(Engine.load().player.erased, true);
  const locked = Engine.returnToHall();
  assert.equal(locked.erased, true);
  assert.equal(locked.ok, false);
  assert.match(locked.error, /积分穿仓已被死考空间抹杀/);
  assert.equal(Engine.enterScenario('station_zero').erased, true);
  assert.equal(Engine.getState().mode, 'settlement');
  Engine.reset();
  assert.equal(Engine.returnToHall().ok, true);
  assert.equal(Engine.enterScenario('station_zero').ok, true);
});

test('tactical radio recognizes aliases and assigns rescue only to active friendly squadmates', () => {
  const calls = [];
  const world = Object.fromEntries([
    'triggerLieOrNameLock', 'triggerInstitutionalParadox', 'exposeShenYanToInspector', 'confirmRemoteConsoleLatch'
  ].map(name => [name, () => { calls.push(name); return true; }]));
  const snapshot = {
    activeFakeBroadcastTimer: 0, fakeBroadcastAgeSec: 5.9, canTriggerParadox: true, downedAlliesCount: 1,
    squad: [
      { id: 'yanci', alive: true },
      { id: 'xutan', alive: true, downed: true },
      { id: 'lujin', alive: false },
      { id: 'shenyan', alive: true, isExternal: true }
    ]
  };
  const action = AI.applyStationZeroRadioTactics(
    '林彻呼叫：确认反转，举报沈砚，质询检票，救援！', snapshot, { name: '林彻' }, world
  );
  assert.deepEqual(calls, [
    'triggerLieOrNameLock', 'triggerInstitutionalParadox', 'exposeShenYanToInspector', 'confirmRemoteConsoleLatch'
  ]);
  assert.match(action.narration, /无线电警告/);
  assert.deepEqual(Array.from(action.squadOrders, order => [order.npcId, order.order]), [['yanci', 'regroup']]);
  assert.equal(AI.applyStationZeroRadioTactics('报出真名', { fakeBroadcastAgeSec: 6.1 }, {}, world), null);
});

test('simulator entry points keep matching HUD markup and script order', () => {
  const root = read('index.html');
  const sim = read('sim/index.html');
  const scripts = html => [...html.matchAll(/<script defer src="(?:sim\/)?([^"]+)">/g)].map(match => match[1]);
  const body = html => html.slice(html.indexOf('<body')).replace('href="../legacy.html"', 'href="legacy.html"').replace('href="sim/world25d/', 'href="world25d/');
  assert.deepEqual(scripts(root), scripts(sim));
  assert.equal(body(root), body(sim));
  assert.match(sim, /id="hud25d-round-bar"[\s\S]*?class="hud25d-objectives"/);
  assert.match(sim, /id="hud25d-clues-val"[^>]*>0\/8</);
});

test('live fake broadcast exposes the verification timer and holds the name trap for six real seconds', () => {
  const session = headlessSession();
  assert.equal(session.getSnapshot().fakeBroadcastAgeSec, null);
  assert.equal(session.triggerLieOrNameLock(), false);
  session.elapsedReal = 30;
  session.triggerFakeBroadcast('请报出真名。');
  const fake = session.getSnapshot();
  assert.equal(fake.watchVibrating, false);
  assert.equal(fake.activeFakeBroadcastTimer, 5.5);
  assert.equal(fake.fakeBroadcastAgeSec, 0);
  session.activeFakeBroadcastTimer = 0;
  session.elapsedReal = 36;
  assert.equal(session.triggerLieOrNameLock(), true);
  assert.equal(session.inspector.state, 'HUNT');
  session.elapsedReal = 36.01;
  assert.equal(session.triggerLieOrNameLock(), false);
});

function withHeadlessUi(run) {
  const elements = new Map();
  const buttons = new Map();
  const fakeButton = id => ({ addEventListener: (type, fn) => { buttons.set(id + ':' + type, fn); } });
  elements.set('btn-extract-exam', fakeButton('btn-extract-exam'));
  const settlement = {
    set innerHTML(value) {
      this.markup = value;
      for (const id of ['btn-reset-erased', 'btn-return-hall']) {
        if (value.includes('id="' + id + '"')) elements.set(id, fakeButton(id));
        else elements.delete(id);
      }
    }
  };
  elements.set('settlement-container', settlement);
  const previousDocument = sandbox.document;
  const domState = {};
  const confirmations = [];
  const prompts = { accepted: true };
  sandbox.window = sandbox;
  sandbox.document = {
    readyState: 'loading', addEventListener() {}, querySelectorAll: () => [],
    getElementById: id => elements.get(id) || null,
    body: { setAttribute(key, value) { domState[key] = value; } }
  };
  sandbox.requestAnimationFrame = () => {};
  sandbox.confirm = text => { confirmations.push(text); return prompts.accepted; };
  try {
    const marker = '  INFINITY.UI = {';
    const source = read('sim/ui/app_ui.js').replace(marker,
      '  global.bindTestEvents = bindGlobalEvents; global.testUiState = uiState;\n' +
      '  global.testExamEnd = handleExam25DEnd;\n' + marker);
    vm.runInContext(source, sandbox, { filename: 'sim/ui/app_ui.js' });
    sandbox.bindTestEvents();
    const begin = (points = 150) => {
      Engine.reset({ startPoints: points });
      Engine.enterScenario('station_zero');
      prompts.accepted = true;
      sandbox.testUiState.currentScene = 'exam';
      sandbox.testUiState.examEnded = false;
      sandbox.testUiState.lastSnapshot = null;
    };
    run({ elements, buttons, settlement, confirmations, prompts, domState, begin,
      clickExtract: buttons.get('btn-extract-exam:click') });
  } finally {
    sandbox.attachTestSession(null);
    sandbox.document = previousDocument;
    delete sandbox.window;
    delete sandbox.requestAnimationFrame;
    delete sandbox.confirm;
  }
}

test('HUD and E share legal door and vortex distance, LOS, deadline and ledger checks', () => {
  withHeadlessUi(({ clickExtract, begin, prompts, confirmations }) => {
    const configureTrain = (session, { whistle = 2, stay = false, far = false, trench = false, blocked = false } = {}) => {
      const door = session.interactablesById.int_train_door_2;
      moveTo(session.player, far ? { x: door.x - 3, z: door.z } : door);
      session.whistleCount = whistle;
      session.round3StayChosen = stay;
      session.player.inRailTrench = trench;
      session.trainPhase = 'docked';
      session.trainInStation = true;
      session.trainTimer = 18;
      session.currentRound = stay ? 3 : 2;
      session.hasRedStampPass = true;
      session.roundsCompleted = [1, 2];
      session.roundPoints = 65;
      if (blocked) session.mapApi = { ...session.mapApi, hasLineOfSight: () => false };
      session.updateInteractables(0);
    };
    const configureVortex = (session, opts) => {
      const door = session.interactablesById[opts.atDoor ? 'int_train_door_1' : 'int_exit_platform0'];
      moveTo(session.player, opts.far ? { x: door.x - 3, z: door.z } : door);
      session.returnVortexOpen = true;
      session.returnVortexTimer = opts.expired ? 0 : 12;
      session.overridePct = opts.override ? 100 : 50;
      session.inspector.sealedPct = opts.sealed ? 100 : 0;
      session.inspector.alive = false;
      session.currentRound = 4;
      session.roundsCompleted = [1, 2, 3];
      session.roundPoints = 120;
      if (opts.blocked) session.mapApi = { ...session.mapApi, hasLineOfSight: () => false };
      session.updateInteractables(0);
    };
    const start = (configure, opts) => {
      begin();
      const session = headlessSession({}, { onExamEnd: sandbox.testExamEnd });
      sandbox.attachTestSession(session);
      configure(session, opts);
      return session;
    };
    for (const [configure, opts] of [
      [configureTrain, { whistle: 1 }], [configureTrain, { whistle: 3 }], [configureTrain, { stay: true }],
      [configureTrain, { far: true }], [configureTrain, { trench: true }], [configureTrain, { blocked: true }],
      [configureVortex, { far: true }], [configureVortex, { expired: true }],
      [configureVortex, { blocked: true }], [configureVortex, { atDoor: true }]
    ]) {
      const session = start(configure, opts);
      assert.equal(World25D.getSnapshot().legalExtraction, null);
      assert.equal(World25D.getLegalExtractionOption(), null);
      assert.equal(World25D.confirmExtraction(false).ok, false);
      session.triggerInteract();
      assert.equal(Engine.getState().mode, 'exam');
      prompts.accepted = false;
      clickExtract();
      assert.match(confirmations.at(-1), /中途溃逃.*积分不足将被抹杀/);
      assert.equal(session.inputPaused, false);
      assert.equal(Engine.getState().mode, 'exam');
    }

    for (const [configure, opts, ending, targetId, netDelta] of [
      [configureTrain, {}, 'round2_rule_clear', 'int_train_door_2', 30],
      [configureVortex, { atDoor: true, override: true }, 'perfect_override', 'int_train_door_1', 120],
      [configureVortex, { sealed: true }, 'sealed_inspector', 'int_exit_platform0', 105],
      [configureVortex, {}, 'kill_inspector', 'int_exit_platform0', 90]
    ]) {
      for (const extract of [clickExtract, () => World25D.triggerInteract()]) {
        const session = start(configure, opts);
        const legal = World25D.getSnapshot().legalExtraction;
        assert.equal(legal.targetId, targetId);
        assert.equal(legal.ending, ending);
        extract();
        const settled = Engine.getState().lastSettlement;
        assert.equal(settled.endingType, ending);
        assert.equal(settled.netDelta, netDelta);
        assert.equal(settled.witnessedAlienSilhouette, legal.mode === 'return_vortex');
        assert.equal(session.returnVortexOpen, false);
        assert.equal(session.returnVortexTimer, 0);
      }
    }

    const session = start(configureTrain, {});
    sandbox.confirm = () => {
      session.trainInStation = false;
      return true;
    };
    clickExtract();
    assert.equal(Engine.getState().mode, 'exam');
    assert.equal(session.inputPaused, false);

    const execution = start(configureTrain, {});
    execution.round4Active = true;
    assert.equal(World25D.confirmExtraction(true).ok, false);
    assert.equal(World25D.triggerInteract(), false);
    const promptCount = confirmations.length;
    sandbox.confirm = () => { confirmations.push('unexpected'); return true; };
    clickExtract();
    assert.equal(confirmations.length, promptCount);
  });
});

test('minimal HUD fallback trusts only legalExtraction and shows the ERASED reset for abandonment', () => {
  withHeadlessUi(({ begin, clickExtract, settlement, buttons }) => {
    const world = sandbox.INFINITY.World25D;
    let snapshot;
    sandbox.INFINITY.World25D = { getSnapshot: () => snapshot };
    try {
      begin(0);
      snapshot = { returnVortexOpen: true, overridePct: 100, whistleCount: 1, trainInStation: true,
        zoneId: 'platform0', hasRedStampPass: true, legalExtraction: null };
      clickExtract();
      assert.equal(Engine.getState().lastSettlement.endingType, 'abandoned_wipeout');
      assert.equal(Engine.getState().player.points, -85);
      assert.match(settlement.markup, /铁血收支清算单/);
      assert.match(settlement.markup, /ERASED/);
      assert.match(settlement.markup, /id="btn-reset-erased"/);
      assert.doesNotMatch(settlement.markup, /id="btn-return-hall"/);
      buttons.get('btn-reset-erased:click')();
      assert.equal(Engine.getState().mode, 'hall');

      begin();
      snapshot = { legalExtraction: { mode: 'round2_train', ending: 'round2_rule_clear', prompt: '确认登车？' } };
      clickExtract();
      assert.equal(Engine.getState().lastSettlement.endingType, 'round2_rule_clear');
    } finally {
      sandbox.INFINITY.World25D = world;
    }
  });
});

test('Whistle 1 departure closes the first round and prevents publishing Round 2 late', () => {
  const session = headlessSession();
  session.stats.elapsedSec = 200;
  session.whistleCount = 1;
  session.trainPhase = 'docked';
  session.trainInStation = true;
  session.trainTimer = 0.05;
  session.updateGhostTrain(0.05);
  assert.equal(session.whistle1Departed, true);
  assert.equal(session.getSnapshot().whistle1Departed, true);
  assert.equal(session.trainPhase, 'departing');
  assert.deepEqual(Array.from(session.roundsCompleted), []);

  moveTo(session.player, { x: 90.5, z: 60.5 });
  session.hasRedStampPass = true;
  session.afcGateCleared = true;
  session.discoveredClueIds.push('clue_ticket_stub');
  session.advanceExamRounds({ type: 'zone_transition', previousZoneId: 'concourse', zoneId: 'corridor' });
  assert.deepEqual(Array.from(session.publishedRounds), [1]);
  assert.equal(session.roundPoints, 0);
  const departure = World25D.evaluateExamRoundProgression({ elapsedSec: 188, zoneId: 'corridor' }, { type: 'whistle1_departed' });
  assert.equal(departure.roundPoints, 0);
});

test('late stamp and console clear still allow passage, with only emergency Whistle 3 boarding', () => {
  const endings = [];
  const radio = [];
  const session = headlessSession({}, {
    onExamEnd: ending => endings.push(ending),
    onRadioEvent: event => radio.push(event)
  });
  session.publishedRounds = [1, 2];
  session.roundsCompleted = [1];
  session.currentRound = 2;
  session.stats.elapsedSec = 380;
  session.whistleCount = 2;
  session.trainPhase = 'docked';
  session.trainInStation = true;
  session.trainTimer = 0.05;
  session.updateGhostTrain(0.05);
  assert.equal(session.whistle2Departed, true);
  assert.deepEqual(Array.from(session.publishedRounds), [1, 2, 3]);

  session.ticketFragments = 3;
  moveTo(session.player, session.interactablesById.int_stamp_issuer);
  session.updateInteractables(0);
  assert.equal(session.triggerInteract(), true);
  assert.equal(session.hasRedStampPass, true);
  assert.ok(radio.some(event => event.text.includes('第二轮积分与登车期限已过')));

  session.shenyanBetrayalTriggered = true;
  const substation = session.interactablesById.int_console_substation;
  assert.equal(session.advanceConsole(substation, 100, 'player'), true);
  session.defeatInspector(false);
  assert.deepEqual(Array.from(session.roundsCompleted), [1]);
  assert.equal(session.roundPoints, 25);
  assert.equal(session.returnVortexOpen, false);

  const invalid = World25D.evaluateExamRoundProgression({
    publishedRounds: [1, 2, 3], roundsCompleted: [1, 3], hasRedStampPass: true, overridePct: 100
  });
  assert.deepEqual(Array.from(invalid.roundsCompleted), [1, 3]);
  assert.equal(invalid.returnVortexOpen, false);

  session.whistleCount = 3;
  session.trainPhase = 'docked';
  session.trainInStation = true;
  session.round3StayChosen = true;
  moveTo(session.player, session.interactablesById.int_train_door_3);
  session.updateInteractables(0);
  assert.equal(session.getSnapshot().legalExtraction, null);
  assert.equal(session.triggerInteract(), true);
  assert.deepEqual(endings, []);
  assert.equal(session.triggerInteract(), true);
  assert.deepEqual(endings, ['forced_board_survive']);
});

test('Round 4 commits before the execution and a reload settles the same defeat exactly once', () => {
  const snapshots = [];
  for (const reload of [true, false]) {
    const initial = Engine.reset({ startPoints: 140 });
    const cleared = initial.player.examsCleared;
    Engine.enterScenario('station_zero');
    const session = headlessSession(initial.player, { onExamEnd: (ending, stats) => Engine.settle25DExam(ending, stats) });
    session.currentRound = 4;
    session.returnVortexOpen = true;
    session.returnVortexTimer = 15;
    session.player.sanity = 50;
    session.ruleFines = 5;
    session.stats.elapsedSec = 300.2;
    session.damageAlly(session.squadById.yanci, 999);
    session.squadById.yanci.bleedoutTimer = 2.0;
    assert.equal(session.startRound4AlienPurge(), true);
    const saved = JSON.parse(storage.get(Engine.STORAGE_KEY));
    assert.equal(saved.mode, 'exam');
    assert.equal(saved.exam.pendingSettlement.endingType, 'fourth_round_annihilation');
    assert.equal(saved.exam.pendingSettlement.examStats.hp, 0);
    assert.equal(saved.exam.pendingSettlement.examStats.sanity, 50);
    assert.equal(saved.exam.pendingSettlement.examStats.squadDeaths, 0);
    assert.equal(saved.player.points, 140);
    assert.equal(Engine.abortUnmountedExam('renderer failed').ok, false);
    assert.equal(Engine.returnToHall().ok, false);
    assert.equal(Engine.enterScenario('station_zero').ok, false);
    if (reload) {
      Engine.init();
    } else {
      session.renderer = { setRenderTarget() {}, render() {} };
      for (const name of ['updateCamera', 'updateHtmlOverlays', 'updateZoneEnvironment', 'updateLights', 'updateSpatialAudio', 'updateDust']) {
        session[name] = () => {};
      }
      session.lastFrameTs = 0;
      for (let t = 50; t <= 5550; t += 50) {
        if (session.ended) break;
        session.frame(t);
      }
      assert.equal(session.squadById.yanci.bleedoutTimer, 2.0);
    }
    const ended = Engine.getState();
    assert.equal(ended.mode, 'settlement');
    assert.equal(ended.exam.pendingSettlement, null);
    assert.equal(ended.player.points, -6);
    assert.equal(ended.player.examsCleared, cleared);
    assert.equal(ended.lastSettlement.endingType, 'fourth_round_annihilation');
    assert.equal(ended.lastSettlement.emergencyDragFee, 45);
    assert.equal(ended.lastSettlement.squadDeaths, 0);
    assert.equal(ended.player.erased, true);
    assert.equal(ended.player.history.length, 1);
    snapshots.push({
      totalDeductions: ended.lastSettlement.totalDeductions,
      points: ended.player.points,
      erased: ended.player.erased
    });
    if (reload) session.updateAlienPurge(5.5);
    assert.equal(Engine.load().player.points, -6);
    assert.equal(Engine.init().player.history.length, 1);
  }
  assert.deepEqual(snapshots[0], snapshots[1]);
});

test('World25D cleans up partial WebGL mount and the UI rolls back the saved exam', () => {
  withHeadlessUi(({ elements, clickExtract, begin, domState }) => {
    const Renderer = THREE.WebGLRenderer;
    const world = sandbox.INFINITY.World25D;
    let disposed = 0;
    THREE.WebGLRenderer = class {
      domElement = { style: {} };
      getContext() { return {}; }
      setPixelRatio() {}
      setSize() {}
      setClearColor() {}
      dispose() { disposed++; }
    };
    elements.set('exam-25d-viewport', { style: {}, appendChild() { throw new Error('DOM unavailable'); } });
    const assertHall = () => {
      assert.equal(World25D._getSession(), null);
      assert.equal(sandbox.testUiState.world25dMounted, false);
      assert.equal(domState['data-scene'], 'hall');
      const saved = Engine.load();
      assert.equal(saved.mode, 'hall');
      assert.equal(saved.exam, null);
      assert.equal(saved.lastSettlement, null);
      assert.equal(saved.player.points, 150);
    };
    try {
      begin();
      sandbox.INFINITY.UI.render(Engine.getState());
      assert.equal(disposed, 1);
      assertHall();

      begin();
      clickExtract();
      assertHall();

      begin();
      THREE.WebGLRenderer = class {
        constructor() { throw new Error('WebGL context creation rejected'); }
      };
      sandbox.INFINITY.UI.render(Engine.getState());
      assertHall();

      begin();
      sandbox.INFINITY.World25D = undefined;
      sandbox.INFINITY.UI.render(Engine.getState());
      assertHall();
    } finally {
      THREE.WebGLRenderer = Renderer;
      sandbox.INFINITY.World25D = world;
    }
  });
});

test('frame keeps real exam and dwell clocks independent of slow motion and freezes them for input pause', () => {
  const session = headlessSession();
  const tickDeltas = [];
  session.updatePlayer = (simDt, realDt) => tickDeltas.push([simDt, realDt]);
  session.renderer = { setRenderTarget() {}, render() {} };
  for (const name of ['updateCamera', 'updateHtmlOverlays', 'updateZoneEnvironment', 'updateLights',
    'updateSpatialAudio', 'updateDust', 'updateSquad', 'updateHollows', 'updateInspector']) {
    session[name] = () => {};
  }
  const closeTo = (value, expected) => assert.ok(Math.abs(value - expected) < 1e-8, `${value} != ${expected}`);
  session.lastFrameTs = 1000;
  session.stats.elapsedSec = 179.98;
  session.slowMo = true;
  session.frame(1050);
  closeTo(tickDeltas[0][0], 0.009);
  closeTo(tickDeltas[0][1], 0.05);
  closeTo(session.stats.elapsedSec, 180.03);
  closeTo(session.timeRemainingSec, 359.97);
  assert.equal(session.whistleCount, 1);
  assert.equal(session.trainPhase, 'arriving');

  session.trainPhase = 'docked';
  session.trainInStation = true;
  session.trainTimer = 18;
  session.returnVortexOpen = true;
  session.returnVortexTimer = 15;
  session.frame(1100);
  closeTo(session.trainTimer, 17.95);
  closeTo(session.returnVortexTimer, 14.95);
  session.inputPaused = true;
  session.frame(1150);
  closeTo(session.stats.elapsedSec, 180.08);
  closeTo(session.trainTimer, 17.95);
  closeTo(session.returnVortexTimer, 14.95);
  closeTo(session.getSnapshot().elapsedSec, 180.08);
});

test('radio paradox needs live engagement while close E still has its own range and LOS', () => {
  const session = headlessSession();
  sandbox.attachTestSession(session);
  const player = { name: '林彻' };
  const p = session.player;
  const boss = session.inspector;
  const hp = boss.hp;
  session.discoveredClueIds.push('clue_loop_timetable', 'clue_ticket_stub');
  try {
    assert.ok(Math.hypot(p.x - boss.x, p.z - boss.z) > 100);
    assert.equal(session.getSnapshot().canTriggerParadox, true);
    assert.equal(session.getSnapshot().canRadioParadox, false);
    assert.equal(World25D.triggerInstitutionalParadox(), false);
    assert.equal(AI.applyStationZeroRadioTactics('质询检票', session.getSnapshot(), player, World25D), null);
    assert.equal(boss.hp, hp);

    moveTo(p, { x: boss.x - 10, z: boss.z });
    const realMap = session.mapApi;
    session.mapApi = { ...realMap, hasLineOfSight: () => false };
    assert.equal(World25D.triggerInstitutionalParadox(), false);
    assert.equal(session.canQuestionInspector(), false);
    session.mapApi = { ...realMap, hasLineOfSight: () => true };
    assert.equal(session.getSnapshot().canRadioParadox, true);
    assert.equal(session.canQuestionInspector(), false);
    moveTo(p, { x: boss.x - 5, z: boss.z });
    assert.equal(session.canQuestionInspector(), true);

    moveTo(p, { x: 41.5, z: 37.5 });
    boss.state = 'HUNT';
    p.inRailTrench = true;
    assert.equal(World25D.triggerInstitutionalParadox(), false);
    p.inRailTrench = false;
    assert.equal(session.getSnapshot().canRadioParadox, true);
    assert.match(AI.applyStationZeroRadioTactics('质询检票', session.getSnapshot(), player, World25D).narration, /已发出制度悖论质询/);
    assert.equal(boss.hp, hp - 78);
    assert.equal(World25D.triggerInstitutionalParadox(), false);
  } finally {
    sandbox.attachTestSession(null);
  }
});
