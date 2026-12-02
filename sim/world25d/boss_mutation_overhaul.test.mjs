import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';

function loadBrowserModules() {
  const sandbox = {
    window: null,
    globalThis: null,
    console,
    Math,
    Date,
    Number,
    String,
    Boolean,
    Array,
    Object,
    JSON,
    Infinity,
    NaN,
    isFinite,
    isNaN,
    parseInt,
    parseFloat,
    setTimeout,
    clearTimeout,
    localStorage: {
      getItem: () => null,
      setItem: () => {}
    }
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  const ctx = vm.createContext(sandbox);

  const files = [
    'sim/data/art_tokens.js',
    'sim/world25d/station_map.js',
    'sim/world25d/vfx_studio.js',
    'sim/world25d/combat_feel.js',
    'sim/engine/ai_director.js'
  ];
  for (const rel of files) {
    const abs = path.resolve(process.cwd(), rel);
    const code = fs.readFileSync(abs, 'utf8');
    vm.runInContext(code, ctx, { filename: rel });
  }
  return ctx.INFINITY;
}

const INF = loadBrowserModules();

test('AI Director: threat tiers map cleanly to low, high, and critical', () => {
  const AI = INF.AI;
  assert.equal(AI.getThreatTier(0), 'low');
  assert.equal(AI.getThreatTier(34), 'low');
  assert.equal(AI.getThreatTier(35), 'high');
  assert.equal(AI.getThreatTier(69), 'high');
  assert.equal(AI.getThreatTier(70), 'critical');
  assert.equal(AI.getThreatTier(100), 'critical');
});

test('AI Director: Phase-2 mutation triggers on HP <= 55% or early high-threat >= 85 with HP <= 72%', () => {
  const AI = INF.AI;

  const p1 = AI.evaluateInspectorMutation({ hp: 460, maxHp: 520, threatLevel: 20, alreadyMutated: false, currentPhase: 1 });
  assert.equal(p1.phase, 1);
  assert.equal(p1.mutated, false);
  assert.equal(p1.justMutated, false);
  assert.equal(p1.mutationTier, 'dormant');
  assert.equal(p1.radioAlert, null);

  // Early high-threat mutation at 70% HP & threat 90
  const earlyMut = AI.evaluateInspectorMutation({ hp: 364, maxHp: 520, threatLevel: 90, alreadyMutated: false, currentPhase: 1 });
  assert.equal(earlyMut.phase, 2);
  assert.equal(earlyMut.mutated, true);
  assert.equal(earlyMut.justMutated, true);
  assert.equal(earlyMut.mutationTier, 'overdrive');
  assert.ok(earlyMut.speedMult > 1.3);
  assert.ok(earlyMut.damageMult > 1.3);
  assert.ok(earlyMut.cooldownMult < 0.7);
  assert.ok(earlyMut.radioAlert && earlyMut.radioAlert.includes('提前变异'));

  // Standard HP threshold mutation at 50% HP & moderate threat
  const hpMut = AI.evaluateInspectorMutation({ hp: 260, maxHp: 520, threatLevel: 45, alreadyMutated: false, currentPhase: 1 });
  assert.equal(hpMut.phase, 2);
  assert.equal(hpMut.mutated, true);
  assert.equal(hpMut.justMutated, true);
  assert.equal(hpMut.mutationTier, 'mutated');
  assert.ok(hpMut.radioAlert && hpMut.radioAlert.includes('二阶段变异'));

  // Idempotent once already mutated
  const repeat = AI.evaluateInspectorMutation({ hp: 200, maxHp: 520, threatLevel: 80, alreadyMutated: true, currentPhase: 2 });
  assert.equal(repeat.mutated, true);
  assert.equal(repeat.justMutated, false);
  assert.equal(repeat.radioAlert, null);
});

test('AI Director: threat-level skill cycle unlocks blink_ambush in Phase 2 and advances cycleIndex', () => {
  const AI = INF.AI;

  // Phase 1 never triggers blink_ambush even at 12m
  const p1Mid = AI.selectInspectorSkillCycle({
    phase: 1,
    mutated: false,
    threatLevel: 20,
    distToTarget: 12,
    hasLos: true,
    cycleIndex: 0,
    cooldowns: { blink_ambush: 0, slam: 0, lunge: 0, cleave: 0, gaze: 0 }
  });
  assert.equal(p1Mid.skill, 'gaze');
  assert.equal(p1Mid.exposeWeakpointAfter, false);

  // Phase 2 critical threat at 10m prioritizes blink_ambush and flags weakpoint exposure after
  const p2Crit = AI.selectInspectorSkillCycle({
    phase: 2,
    mutated: true,
    threatLevel: 82,
    distToTarget: 10,
    hasLos: true,
    cycleIndex: 0,
    cooldowns: { blink_ambush: 0, slam: 0, lunge: 0, cleave: 0, gaze: 0 }
  });
  assert.equal(p2Crit.skill, 'blink_ambush');
  assert.equal(p2Crit.threatTier, 'critical');
  assert.equal(p2Crit.exposeWeakpointAfter, true);
  assert.equal(p2Crit.weakpointReason, 'blink_overheat');
  assert.equal(p2Crit.nextCycleIndex, 1);

  // Next cycle step at close range (5m) selects slam and flags slam_recovery weakpoint
  const p2Next = AI.selectInspectorSkillCycle({
    phase: 2,
    mutated: true,
    threatLevel: 82,
    distToTarget: 5.0,
    hasLos: true,
    cycleIndex: p2Crit.nextCycleIndex,
    cooldowns: { blink_ambush: 4.2, slam: 0, lunge: 0, cleave: 0, gaze: 0 }
  });
  assert.equal(p2Next.skill, 'slam');
  assert.equal(p2Next.exposeWeakpointAfter, true);
  assert.equal(p2Next.weakpointReason, 'slam_recovery');
  assert.equal(p2Next.nextCycleIndex, 2);

  // Stunned returns stunned without advancing cycle
  const stunned = AI.selectInspectorSkillCycle({
    phase: 2,
    mutated: true,
    threatLevel: 82,
    distToTarget: 4.0,
    hasLos: true,
    cycleIndex: 2,
    isStunned: true,
    cooldowns: {}
  });
  assert.equal(stunned.skill, 'stunned');
  assert.equal(stunned.nextCycleIndex, 2);
});

test('AI Director: weakpoint trigger & damage amplification reward exposed windows', () => {
  const AI = INF.AI;

  const normalWin = AI.computeWeakpointTrigger('blink_overheat', { threatLevel: 40 });
  const critWin = AI.computeWeakpointTrigger('blink_overheat', { threatLevel: 85 });
  assert.ok(normalWin && critWin);
  assert.ok(critWin.duration < normalWin.duration, 'Critical threat tightens weakpoint window slightly');

  const closed = AI.evaluateWeakpointExposure({ weakpointTimer: 0, baseDamage: 40, isCrit: false, isFlank: false });
  assert.equal(closed.exposed, false);
  assert.equal(closed.finalDamage, 40);
  assert.equal(closed.energyRefund, 0);

  const exposed = AI.evaluateWeakpointExposure({ weakpointTimer: 2.5, baseDamage: 40, isCrit: false, isFlank: false });
  assert.equal(exposed.exposed, true);
  assert.equal(exposed.damageMult, 1.75);
  assert.equal(exposed.finalDamage, 70);
  assert.equal(exposed.bonusSealPct, 5);
  assert.equal(exposed.energyRefund, 10);

  const exposedFlank = AI.evaluateWeakpointExposure({ weakpointTimer: 2.5, baseDamage: 40, isCrit: false, isFlank: true });
  assert.equal(exposedFlank.damageMult, 2.0);
  assert.equal(exposedFlank.finalDamage, 80);

  // Stateful director factory
  const dir = AI.createInspectorDirector();
  assert.equal(dir.getState().mutated, false);
  const m = dir.evaluateMutation({ hp: 250, maxHp: 520, threatLevel: 75 });
  assert.equal(m.justMutated, true);
  assert.equal(dir.getState().mutated, true);
  const s = dir.selectSkill({ threatLevel: 75, distToTarget: 9, hasLos: true, cooldowns: {} });
  assert.equal(s.skill, 'blink_ambush');
  assert.equal(dir.getState().cycleIndex, 1);
  dir.reset();
  assert.deepEqual({ ...dir.getState() }, { mutated: false, cycleIndex: 0 });
});

test('CombatFeel: weakpoint/mutation typography, teleport VFX, and 3D weakpoint reticle updater', () => {
  const CF = INF.CombatFeel;

  const wpStyle = CF.getFloatingTextStyle('weakpoint');
  assert.equal(wpStyle.tier, 'weakpoint');
  assert.equal(wpStyle.fontSize, '18px');

  const mutStyle = CF.getFloatingTextStyle('mutation');
  assert.equal(mutStyle.tier, 'mutation');
  assert.equal(mutStyle.fontSize, '18px');

  // Mock session for spawnBossTeleportVfx & awakening/weakpoint hit feel
  const calls = {
    afterimages: 0,
    shockRings: 0,
    sparks: 0,
    bolts: 0,
    lasers: 0,
    stars: 0,
    shakes: 0,
    floating: [],
    impactFrames: 0
  };
  const mockSession = {
    glitchAmount: 0,
    camFovPunch: 0,
    hitStopTimer: 0,
    spawnAfterimage: () => { calls.afterimages++; },
    spawnShockRing: () => { calls.shockRings++; },
    spawnSparkBurst: () => { calls.sparks++; },
    spawnLightningBolt: () => { calls.bolts++; },
    spawnLaserBeam: () => { calls.lasers++; },
    spawnImpactStar: () => { calls.stars++; },
    addCameraShake: () => { calls.shakes++; },
    triggerImpactFrame: () => { calls.impactFrames++; },
    spawnFloatingText: (_x, _y, _z, txt, _c, tier) => { calls.floating.push({ txt, tier }); }
  };

  const blinkRes = CF.spawnBossTeleportVfx(mockSession, 0, 0, 8, 4, { facingLeft: true });
  assert.equal(blinkRes.triggered, true);
  assert.ok(calls.afterimages >= 4, 'Departure + intermediate glitch ghosts rendered');
  assert.ok(calls.bolts >= 2, 'Spatial rift lightning rendered');
  assert.equal(calls.lasers, 1, 'Spatial rift beam rendered');
  assert.ok(calls.shockRings >= 3, 'Departure + arrival shockwaves rendered');
  assert.equal(calls.stars, 1);
  assert.equal(calls.shakes, 1);
  assert.ok(mockSession.glitchAmount >= 0.4);
  assert.ok(mockSession.camFovPunch < 0);
  assert.ok(mockSession.hitStopTimer > 0);

  const mutRes = CF.triggerBossMutationAwakeningFeel(mockSession, 4, 2);
  assert.equal(mutRes.triggered, true);
  assert.equal(calls.impactFrames, 1);
  assert.equal(calls.floating[0].tier, 'mutation');

  const wpHitRes = CF.triggerBossWeakpointHitFeel(mockSession, 4, 2, 95, { callout: '✦ 弱点贯通 -95' });
  assert.equal(wpHitRes.triggered, true);
  assert.equal(calls.impactFrames, 2);
  assert.equal(calls.floating[1].tier, 'weakpoint');

  // Mock Three.js primitives for buildBossWeakpointVisual + updateBossWeakpointVisual
  class MockVec {
    constructor() { this.x = 0; this.y = 0; this.z = 0; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; }
  }
  class MockObj {
    constructor() {
      this.position = new MockVec();
      this.rotation = new MockVec();
      this.scale = new MockVec();
      this.visible = true;
      this.children = [];
    }
    add(child) { this.children.push(child); }
  }
  const MockTHREE = {
    AdditiveBlending: 2,
    DoubleSide: 2,
    Group: MockObj,
    OctahedronGeometry: class { constructor() {} },
    RingGeometry: class { constructor() {} rotateX() {} },
    MeshBasicMaterial: class { constructor(o) { Object.assign(this, o); } },
    Mesh: class extends MockObj {
      constructor(g, m) { super(); this.geometry = g; this.material = m; }
    }
  };
  const parent = new MockObj();
  const wpVis = CF.buildBossWeakpointVisual(MockTHREE, parent);
  assert.ok(wpVis && wpVis.group);
  assert.equal(wpVis.group.visible, false);
  assert.equal(parent.children.length, 1);

  CF.updateBossWeakpointVisual(wpVis, { alive: true, weakpointTimer: 2.4, weakpointMaxTimer: 3.2 }, 1.25);
  assert.equal(wpVis.group.visible, true);
  assert.ok(wpVis.coreMesh.rotation.y > 0);
  assert.ok(wpVis.outerRing.rotation.z > 0);

  CF.updateBossWeakpointVisual(wpVis, { alive: true, weakpointTimer: 0, weakpointMaxTimer: 3.2 }, 1.5);
  assert.equal(wpVis.group.visible, false);
});

test('VfxStudio: BOSS_PHASE2_MUTATION_SPEC & deterministic timeline evaluator progress cleanly across 4 beats', () => {
  const Vfx = INF.VfxStudio;
  assert.ok(Vfx.BOSS_PHASE2_MUTATION_SPEC, 'BOSS_PHASE2_MUTATION_SPEC exported');
  const spec = Vfx.BOSS_PHASE2_MUTATION_SPEC;
  assert.equal(spec.beats.length, 4);
  assert.equal(spec.beats[0].start, 0);
  assert.equal(spec.beats[3].end, 1);
  for (let i = 0; i < spec.beats.length; i++) {
    const b = spec.beats[i];
    assert.ok(b.shakeAmp > 0 && b.shakeDur > 0 && b.shakeFreq > 0, `beat ${b.id} defines shake parameters`);
    if (i > 0) {
      assert.equal(b.start, spec.beats[i - 1].end, 'beats are contiguous');
    }
  }

  const samples = [0.0, 0.12, 0.28, 0.55, 0.88, 1.0].map((p) => Vfx.evaluateBossPhase2MutationState(p));
  assert.equal(samples[0].beatId, 'collapse');
  assert.equal(samples[1].beatId, 'collapse');
  assert.equal(samples[2].beatId, 'rupture');
  assert.equal(samples[3].beatId, 'eruption');
  assert.equal(samples[4].beatId, 'aftershock');
  assert.equal(samples[5].beatId, 'aftershock');

  // Crimson shift ramps from 0 -> peak near rupture (>= 0.90) -> settles to residual
  assert.equal(samples[0].crimsonShift, 0);
  assert.ok(samples[1].crimsonShift > 0.15 && samples[1].crimsonShift < 0.50);
  assert.ok(samples[2].crimsonShift >= 0.90, `rupture crimsonShift should peak >= 0.90, got ${samples[2].crimsonShift}`);
  assert.ok(samples[3].crimsonShift >= 0.72, `eruption sustains crimson shift, got ${samples[3].crimsonShift}`);
  assert.ok(Math.abs(samples[5].crimsonShift - spec.residualCrimson) < 1e-6);

  // Pillar rises after Beat 1 and fades out at end
  assert.equal(samples[0].pillarOpacity, 0);
  assert.ok(samples[3].pillarOpacity > 0.85);
  assert.equal(samples[5].pillarOpacity, 0);

  // Standalone gallery mode (settleToResidual: false) settles back to 0
  const endReset = Vfx.evaluateBossPhase2MutationState(1.0, { settleToResidual: false });
  assert.equal(endReset.crimsonShift, 0);
  assert.equal(endReset.residualCrimson, 0);

  // Overdrive tier boosts residual crimson
  const overdriveEnd = Vfx.evaluateBossPhase2MutationState(1.0, { mutationTier: 'overdrive', settleToResidual: true });
  assert.ok(overdriveEnd.residualCrimson > spec.residualCrimson);
  assert.ok(overdriveEnd.crimsonShift >= overdriveEnd.residualCrimson);

  for (const s of samples) {
    for (const key of ['crimsonShift', 'implosionScale', 'implosionOpacity', 'pillarOpacity', 'pillarRadiusScale', 'sigilOpacity', 'bossEmissiveBoost']) {
      assert.ok(Number.isFinite(s[key]), `${key} is finite`);
    }
  }
});

test('VfxStudio: spawnBossPhase2MutationSequence executes 4 beats, screen shake, crimson shift, hitstop immunity & leak-free dispose', () => {
  const Vfx = INF.VfxStudio;
  const MapApi = INF.StationMap;

  class MockVec3 {
    constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
    setScalar(s) { this.x = s; this.y = s; this.z = s; return this; }
    clone() { return new MockVec3(this.x, this.y, this.z); }
    copy(v) { this.x = v.x; this.y = v.y; this.z = v.z; return this; }
    subVectors(a, b) { this.x = a.x - b.x; this.y = a.y - b.y; this.z = a.z - b.z; return this; }
    lerpVectors(a, b, t) {
      this.x = a.x + (b.x - a.x) * t;
      this.y = a.y + (b.y - a.y) * t;
      this.z = a.z + (b.z - a.z) * t;
      return this;
    }
    length() { return Math.hypot(this.x, this.y, this.z); }
    normalize() {
      const l = this.length() || 1;
      this.x /= l; this.y /= l; this.z /= l;
      return this;
    }
    cross(v) {
      const x = this.y * v.z - this.z * v.y;
      const y = this.z * v.x - this.x * v.z;
      const z = this.x * v.y - this.y * v.x;
      this.x = x; this.y = y; this.z = z;
      return this;
    }
    crossVectors(a, b) {
      this.x = a.y * b.z - a.z * b.y;
      this.y = a.z * b.x - a.x * b.z;
      this.z = a.x * b.y - a.y * b.x;
      return this;
    }
    add(v) { this.x += v.x; this.y += v.y; this.z += v.z; return this; }
    addScaledVector(v, s) { this.x += v.x * s; this.y += v.y * s; this.z += v.z * s; return this; }
    multiplyScalar(s) { this.x *= s; this.y *= s; this.z *= s; return this; }
  }
  class MockColor {
    constructor(hex = 0xffffff) {
      this.r = ((hex >> 16) & 255) / 255;
      this.g = ((hex >> 8) & 255) / 255;
      this.b = (hex & 255) / 255;
    }
    clone() {
      const c = new MockColor(0);
      c.r = this.r; c.g = this.g; c.b = this.b;
      return c;
    }
    copy(other) {
      this.r = other.r; this.g = other.g; this.b = other.b;
      return this;
    }
    lerp(target, t) {
      this.r += (target.r - this.r) * t;
      this.g += (target.g - this.g) * t;
      this.b += (target.b - this.b) * t;
      return this;
    }
    convertSRGBToLinear() { return this; }
  }
  class MockGeo {
    constructor() { this.userData = {}; this.disposed = false; }
    rotateX() { return this; }
    translate() { return this; }
    setAttribute() { return this; }
    setIndex() { return this; }
    setFromPoints() { return this; }
    computeBoundingSphere() {}
    dispose() { this.disposed = true; }
  }
  class MockMat {
    constructor(opts) {
      Object.assign(this, opts || {});
      this.userData = {};
      this.disposed = false;
    }
    dispose() { this.disposed = true; }
  }
  class MockQuat {
    constructor() { this.x = 0; this.y = 0; this.z = 0; this.w = 1; }
    setFromUnitVectors() { return this; }
    copy(q) { this.x = q.x; this.y = q.y; this.z = q.z; this.w = q.w; return this; }
  }
  class MockObj {
    constructor() {
      this.position = new MockVec3();
      this.rotation = new MockVec3();
      this.quaternion = new MockQuat();
      this.scale = new MockVec3(1, 1, 1);
      this.visible = true;
      this.children = [];
      this.renderOrder = 0;
    }
    add(...items) { this.children.push(...items); }
    remove(item) {
      const i = this.children.indexOf(item);
      if (i >= 0) this.children.splice(i, 1);
    }
    lookAt() {}
  }
  const MockTHREE = {
    AdditiveBlending: 2,
    NormalBlending: 1,
    DoubleSide: 2,
    Color: MockColor,
    Vector2: class { constructor(x = 0, y = 0) { this.x = x; this.y = y; } set(x, y) { this.x = x; this.y = y; return this; } },
    Vector3: MockVec3,
    Quaternion: MockQuat,
    Group: MockObj,
    BufferGeometry: MockGeo,
    BufferAttribute: class { constructor(arr, size) { this.arr = arr; this.size = size; } },
    PlaneGeometry: MockGeo,
    SphereGeometry: MockGeo,
    CylinderGeometry: MockGeo,
    TorusGeometry: MockGeo,
    ConeGeometry: MockGeo,
    PointsGeometry: MockGeo,
    MeshBasicMaterial: MockMat,
    ShaderMaterial: MockMat,
    LineBasicMaterial: MockMat,
    PointsMaterial: MockMat,
    Mesh: class extends MockObj {
      constructor(g, m) { super(); this.geometry = g; this.material = m; }
    },
    Line: class extends MockObj {
      constructor(g, m) { super(); this.geometry = g; this.material = m; }
    },
    Points: class extends MockObj {
      constructor(g, m) { super(); this.geometry = g; this.material = m; }
    },
    PointLight: class extends MockObj {
      constructor(hex, intensity, dist, decay) {
        super();
        this.color = new MockColor(hex);
        this.intensity = intensity;
        this.distance = dist;
        this.decay = decay;
      }
    }
  };

  const shakes = [];
  const impactFrames = [];
  const directorBeats = [];
  const baseFog = new MockColor(0x0a1420);
  const keyLight = { color: new MockColor(0xd8f0ff), intensity: 0.5 };
  const targetMesh = { material: { emissive: new MockColor(0xffffff), emissiveIntensity: 0.5 } };
  const scene = new MockObj();
  scene.fog = { color: baseFog.clone() };

  const session = {
    THREE: MockTHREE,
    scene,
    mapApi: MapApi,
    vfxList: [],
    crimsonShiftAmount: 0,
    glitchAmount: 0,
    camFovPunch: 0,
    addCameraShake: (amp, dur, freq) => shakes.push({ amp, dur, freq }),
    triggerImpactFrame: (dur) => impactFrames.push(dur),
    directorTimeline: { triggerBeat: (cfg) => directorBeats.push(cfg) },
    getPropTex: () => ({ isTexture: true })
  };

  // Spawn near the rail trench edge to verify ground sigil clamping works too
  const handle = Vfx.spawnBossPhase2MutationSequence(session, 16, 4, {
    mutationTier: 'mutated',
    targetMesh,
    lights: [keyLight],
    directColorShift: true,
    settleToResidual: true
  });

  assert.ok(handle && handle.entry, 'returns sequence handle');
  assert.equal(handle.entry.persistent, true, 'marked persistent to survive VFX budget eviction');
  assert.equal(handle.entry.firedBeats[0], true, 'Beat 0 fires immediately on spawn');
  assert.equal(handle.shardGroup.visible, false, 'shards stay hidden until Beat 1 rupture');
  assert.equal(shakes.length, 1, 'Beat 0 triggers initial tremor shake');

  // Step through entire duration with simDt = 0 (simulating hitstop!) and realDt = 0.05
  let peakCrimson = 0;
  let peakLightIntensity = 0;
  let minFovPunch = 0;
  let steps = 0;
  while (handle.entry.ttl > 0 && steps < 100) {
    handle.entry.update(0, 0.05);
    peakCrimson = Math.max(peakCrimson, session.crimsonShiftAmount);
    minFovPunch = Math.min(minFovPunch, session.camFovPunch);
    if (handle.surgeLight) peakLightIntensity = Math.max(peakLightIntensity, handle.surgeLight.intensity);
    steps++;
  }

  assert.ok(steps > 10 && steps < 60, `advances via realDt even during hitstop (steps=${steps})`);
  assert.deepEqual([...handle.entry.firedBeats], [true, true, true, true], 'all 4 beats fired in order');
  assert.equal(shakes.length, 4, 'staged camera shake fired on all 4 beats');
  assert.ok(shakes[1].amp > shakes[0].amp, 'Beat 1 rupture shake is stronger than Beat 0 buildup');
  assert.equal(impactFrames.length, 1, 'Beat 1 triggers comic Impact Frame');
  assert.equal(directorBeats.length, 4, 'director beats triggered across sequence');
  assert.equal(handle.shardGroup.visible, true, 'Beat 1 reveals fracturing crimson shards');
  assert.ok(peakCrimson >= 0.90, `crimsonShiftAmount reached peak >= 0.90 (got ${peakCrimson})`);
  assert.ok(peakLightIntensity > 4.0, 'crimson PointLight pulsed brightly');
  assert.ok(session.glitchAmount > 0.5, 'glitch amount spiked');
  assert.ok(minFovPunch <= -4.0, `rupture FOV punch tightened camera (got ${minFovPunch})`);
  assert.ok(session.camFovPunch > 0, 'aftershock FOV punch rebounded outward');

  // Dispose cleans up scene, owned materials, and restores standalone fog/light/target colors
  handle.entry.dispose();
  assert.equal(scene.children.includes(handle.group), false, 'rootGroup removed from scene');
  assert.equal(handle.pillarMesh.material.disposed, true, 'owned pillar ShaderMaterial disposed');
  assert.equal(handle.pillarMesh.geometry.disposed, false, 'shared cached pillar geometry preserved');
  assert.ok(Math.abs(session.crimsonShiftAmount - Vfx.BOSS_PHASE2_MUTATION_SPEC.residualCrimson) < 1e-6);
  assert.ok(Math.abs(scene.fog.color.r - baseFog.r) < 1e-5, 'standalone fog color restored');
  assert.ok(Math.abs(keyLight.intensity - 0.5) < 1e-5, 'standalone light intensity restored');
  assert.ok(Math.abs(targetMesh.material.emissiveIntensity - 0.5) < 1e-5, 'standalone target emissive restored');
});

test('Engine & Shader contract: mutation pillar GLSL varyings + engine_25d PostFX uCrimsonShift integration', () => {
  const vfxSrc = fs.readFileSync(path.resolve(process.cwd(), 'sim/world25d/vfx_studio.js'), 'utf8');
  const engineSrc = fs.readFileSync(path.resolve(process.cwd(), 'sim/world25d/engine_25d.js'), 'utf8');

  const pillarIdx = vfxSrc.indexOf('function createMutationPillarShaderMaterial');
  const pillarEnd = vfxSrc.indexOf('function applySessionShake', pillarIdx);
  assert.ok(pillarIdx > 0 && pillarEnd > pillarIdx, 'createMutationPillarShaderMaterial exists in vfx_studio.js');
  const pillarBlock = vfxSrc.slice(pillarIdx, pillarEnd);
  assert.ok(pillarBlock.includes('varying vec3 vNormalW;'), 'pillar shader declares vNormalW');
  assert.ok(pillarBlock.includes('varying vec3 vViewDir;'), 'pillar shader declares vViewDir');
  assert.ok(pillarBlock.includes('linearToOutputTexel(gl_FragColor)'), 'pillar shader converts linear to output texel');

  // Engine PostFX ordering: linearToSRGB -> uCrimsonShift -> uImpactInvert
  const srgbIdx = engineSrc.indexOf('col = linearToSRGB(col);');
  const crimIdx = engineSrc.indexOf('if (uCrimsonShift > 0.005)');
  const invIdx = engineSrc.indexOf('if (uImpactInvert > 0.01)');
  assert.ok(srgbIdx > 0 && crimIdx > srgbIdx && invIdx > crimIdx, 'uCrimsonShift runs after linearToSRGB and before uImpactInvert');
  assert.ok(engineSrc.includes('spawnBossPhase2MutationSequence(this, ins.x, ins.z'), 'engine_25d invokes spawnBossPhase2MutationSequence on Phase-2 mutation');
});
