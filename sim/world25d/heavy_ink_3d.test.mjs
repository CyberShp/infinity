import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { main as runTokenHub } from '../../tools/tokenhub_pipeline/run_tokenhub_actors.mjs';

function parseGlbJsonChunk(relPath) {
  const full = path.resolve(process.cwd(), relPath);
  assert.ok(fs.existsSync(full), `Expected GLB asset on disk: ${relPath}`);
  const buf = fs.readFileSync(full);
  assert.equal(buf.toString('ascii', 0, 4), 'glTF', `Invalid GLB magic header in ${relPath}`);
  const version = buf.readUInt32LE(4);
  assert.equal(version, 2, `Expected glTF 2.0 in ${relPath}, got ${version}`);
  const jsonLen = buf.readUInt32LE(12);
  const chunkType = buf.readUInt32LE(16);
  assert.equal(chunkType, 0x4e4f534a, `Expected JSON chunk in ${relPath}`);
  return JSON.parse(buf.subarray(20, 20 + jsonLen).toString('utf8'));
}

function loadClassicRuntime() {
  const sandbox = {
    Math, Number, String, Object, Array, Boolean, Promise, JSON,
    Float32Array, Uint8Array, Uint16Array, Uint32Array, Int32Array,
    console, Set, Map, WeakMap, RegExp, parseInt, parseFloat, isNaN, isFinite,
    setTimeout, clearTimeout
  };
  sandbox.window = sandbox;
  sandbox.self = sandbox;
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);

  const scripts = [
    'sim/vendor/three.min.js',
    'sim/vendor/GLTFLoader.js',
    'sim/vendor/SkeletonUtils.js',
    'sim/data/art_tokens.js',
    'sim/data/asset_manifest.js',
    'sim/assets/bundles/heavy_ink_embedded_assets.js',
    'sim/world25d/heavy_ink_3d.js',
    'sim/world25d/station_map.js',
    'sim/world25d/pixel_sprites.js',
    'sim/world25d/skill_archetypes.js',
    'sim/world25d/scene_architect.js',
    'sim/world25d/vfx_studio.js',
    'sim/world25d/combat_feel.js',
    'sim/world25d/engine_25d.js'
  ];
  for (const rel of scripts) {
    const code = fs.readFileSync(path.resolve(process.cwd(), rel), 'utf8');
    vm.runInContext(code, sandbox, { filename: rel });
  }
  return sandbox;
}

const runtime = loadClassicRuntime();
const { THREE } = runtime;
const { HeavyInk3D, ASSETS, StationMap, SceneArchitect, World25D } = runtime.INFINITY;

test('Three.js r147 offline GLTFLoader, SkeletonUtils & HeavyInk3D attach cleanly in classic non-module mode', () => {
  assert.equal(typeof THREE.GLTFLoader, 'function');
  assert.equal(typeof THREE.SkeletonUtils?.clone, 'function');
  assert.ok(HeavyInk3D, 'INFINITY.HeavyInk3D must be defined');
  assert.equal(HeavyInk3D.CANONICAL_ACTIONS.length, 10);
  assert.deepEqual(Array.from(HeavyInk3D.WEAPON_STYLES), ['sword', 'cyber', 'occult', 'tactical']);
});

test('GLB Binary Guard: player_male_48h, boss_inspector, weapons_pack & z01b_metro_kit meet exact rig/module contracts', () => {
  const playerGlb = parseGlbJsonChunk('sim/assets/models/player_male_48h.glb');
  const bossGlb = parseGlbJsonChunk('sim/assets/models/boss_inspector.glb');
  const weaponsGlb = parseGlbJsonChunk('sim/assets/models/weapons_pack.glb');
  const kitGlb = parseGlbJsonChunk('sim/assets/kits/z01b_metro_kit.glb');

  // 1. Both actors must be true high-res cloud-rigged SkinnedMeshes (>=20k verts) with 23 humanoid joints + RightHandSocket/LeftHandSocket & all 10 NLA clips
  for (const [label, glb] of [['player', playerGlb], ['inspector', bossGlb]]) {
    assert.equal((glb.skins || []).length, 1, `${label} GLB must contain 1 skin`);
    const nodeNames = new Set((glb.nodes || []).map((n) => n.name));
    for (const reqBone of [
      'root', 'Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head',
      'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand', 'LeftHandSocket',
      'LeftFingers1', 'LeftFingers2', 'LeftThumb1', 'LeftThumb2',
      'RightShoulder', 'RightArm', 'RightForeArm', 'RightHand', 'RightHandSocket',
      'RightFingers1', 'RightFingers2', 'RightThumb1', 'RightThumb2',
      'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase',
      'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToeBase'
    ]) {
      assert.ok(nodeNames.has(reqBone), `${label} GLB missing required humanoid/socket bone: ${reqBone}`);
    }
    const bodyNode = (glb.nodes || []).find((n) => n.name === 'SkinnedMesh' && typeof n.mesh === 'number');
    assert.ok(bodyNode, `${label} GLB must expose SkinnedMesh node`);
    const bodyMesh = glb.meshes[bodyNode.mesh];
    const totalVerts = (bodyMesh.primitives || []).reduce((acc, p) => acc + (glb.accessors[p.attributes.POSITION]?.count || 0), 0);
    assert.ok(totalVerts >= 20000, `${label} SkinnedMesh vertex count (${totalVerts}) must be >= 20,000 (forbids low-poly procedural mannequin regression)`);

    const animNames = new Set((glb.animations || []).map((a) => a.name));
    for (const reqClip of HeavyInk3D.CANONICAL_ACTIONS) {
      assert.ok(animNames.has(reqClip), `${label} GLB missing canonical animation clip: ${reqClip}`);
    }
  }

  // Boss Inspector hard-surface crimson lantern (with gravity Lantern_Pivot) & bloodied shears props bound to hand sockets
  const bossNodes = new Set((bossGlb.nodes || []).map((n) => n.name));
  assert.ok(bossNodes.has('inspector_shears') && bossNodes.has('inspector_lantern') && bossNodes.has('Lantern_Pivot'),
    'Inspector GLB must include skinned inspector_shears, inspector_lantern, and gravity-stabilized Lantern_Pivot');

  // 2. Weapons pack must expose all 4 swappable weapon meshes
  const weaponNodes = new Set((weaponsGlb.nodes || []).map((n) => n.name));
  for (const nodeName of Object.values(HeavyInk3D.WEAPON_NODE_BY_STYLE)) {
    assert.ok(weaponNodes.has(nodeName), `weapons_pack.glb missing ${nodeName}`);
  }

  // 3. Z-01B Metro Kit must expose all 12 modular architectural & prop pieces
  const layoutDisk = JSON.parse(fs.readFileSync(path.resolve(process.cwd(), 'sim/assets/kits/z01b_layout.json'), 'utf8'));
  const kitNodes = new Set((kitGlb.nodes || []).map((n) => n.name));
  assert.equal(layoutDisk.moduleNames.length, 12);
  for (const modName of layoutDisk.moduleNames) {
    assert.ok(kitNodes.has(modName), `z01b_metro_kit.glb missing module: ${modName}`);
  }

  // 4. Forbid hand-cut 2D diorama occluder residue in sim/assets/scenes
  const sceneFiles = fs.readdirSync(path.resolve(process.cwd(), 'sim/assets/scenes'));
  for (const f of sceneFiles) {
    assert.equal(/^z01b_occ_|^z01b_master_diorama/.test(f), false, `Forbidden hand-cropped 2D diorama file present: ${f}`);
  }
});

test('Two-Gear Orthographic Camera Guard: 18% explore/investigation gear <-> 13% tactical combat gear', () => {
  assert.equal(World25D.CAMERA_25D_SPEC.orthographic, true);

  const explore = HeavyInk3D.computeCameraGearState({ bossDist: 65, isAttacking: false, isInspecting: false });
  assert.equal(explore.gear, 'explore');
  assert.ok(explore.playerViewportPct >= 17.0 && explore.playerViewportPct <= 19.0,
    `Explore gear player viewport height ${explore.playerViewportPct.toFixed(1)}% outside 17%-19%`);

  const combat = HeavyInk3D.computeCameraGearState({ bossDist: 10.5, bossAlert: true });
  assert.equal(combat.gear, 'combat');
  assert.ok(combat.playerViewportPct >= 12.0 && combat.playerViewportPct <= 14.0,
    `Combat gear player viewport height ${combat.playerViewportPct.toFixed(1)}% outside 12%-14%`);
  assert.ok(combat.bossViewportPct >= 19.0 && combat.bossViewportPct <= 22.0,
    `Combat gear Boss viewport height ${combat.bossViewportPct.toFixed(1)}% outside 19%-22%`);

  const inspect = HeavyInk3D.computeCameraGearState({ isInspecting: true, bossDist: 12.0 });
  assert.equal(inspect.gear, 'inspect');
  assert.ok(inspect.targetZoom > explore.targetZoom, 'Inspect gear must zoom closer than standard explore gear');
});

test('Damaged cover does not trigger the player inspection pose or camera gear', () => {
  const { INFINITY, THREE } = loadClassicRuntime();
  INFINITY.World25D.mount(null);
  const session = INFINITY.World25D._getSession();
  const sprite = new THREE.Object3D();
  let rigAction;
  session.player = {
    id: 'player', x: 41.5, z: 37.5, animFrame: 'walk1', animTimer: 0,
    vis: {
      group: new THREE.Group(), sprite, mat: new THREE.MeshStandardMaterial(),
      statusUniforms: { uStatusTime: {}, uHpRatio: {}, uSanRatio: {} },
      rig3d: { update(dt, state) { rigAction = state.action; } }
    }
  };
  session.camera = new THREE.OrthographicCamera();
  session.nearbyInteractable = { type: 'destructible_cover', progress: 0.5 };

  function check(action, gear) {
    session.updateActorSprite(session.player, 0.016, true);
    session.updateCamera(0.016);
    assert.equal(rigAction, action);
    assert.equal(session.cameraGear, gear);
  }

  check('run', 'explore');
  session.activeChannelConsole = { done: false };
  check('interact_crouch', 'inspect');
  session.activeChannelConsole.done = true;
  check('run', 'explore');
  session.activeInteractId = 'clue_test';
  check('interact_crouch', 'inspect');
});

test('Z-01B Modular Layout Spatial Guard: JSON sync, spawn clearance, and HTML script order', () => {
  const layoutDisk = JSON.parse(fs.readFileSync(path.resolve(process.cwd(), 'sim/assets/kits/z01b_layout.json'), 'utf8'));
  assert.deepEqual(layoutDisk.moduleNames, Array.from(SceneArchitect.Z01B_MODULAR_LAYOUT.moduleNames));
  assert.equal(layoutDisk.placements.length, SceneArchitect.Z01B_MODULAR_LAYOUT.placements.length);

  const spawn = StationMap.getZoneCenter('concourse');
  for (const p of layoutDisk.placements) {
    if (p.castShadow === false) continue; // overhead signs & flat floor strips
    const dSpawn = Math.hypot(p.x - spawn.x, p.z - spawn.z);
    assert.ok(dSpawn >= 4.0, `Solid 3D module ${p.module} at (${p.x},${p.z}) encroaches on spawn (${dSpawn.toFixed(2)}m < 4.0m)`);
  }

  // Verify AssetManifest resolves all 3D models, kits, and cut-ins to existing disk files
  for (const modelKey of ['player', 'inspector', 'weapons_pack']) {
    const url = ASSETS.getModel3DUrl(modelKey);
    assert.ok(url, `Missing model URL for ${modelKey}`);
    const disk = path.resolve(process.cwd(), 'sim', url.replace(/^sim\//, ''));
    assert.ok(fs.existsSync(disk), `3D model missing on disk: ${disk}`);
  }
  const kitUrls = ASSETS.getSceneKitUrls('z01b_metro_kit');
  assert.ok(kitUrls && fs.existsSync(path.resolve(process.cwd(), 'sim', kitUrls.glb.replace(/^sim\//, ''))));
  assert.ok(fs.existsSync(path.resolve(process.cwd(), 'sim/world25d/asset_studio.html')));

  // Verify script load order in index.html & sim/index.html
  for (const htmlRel of ['index.html', 'sim/index.html']) {
    const html = fs.readFileSync(path.resolve(process.cwd(), htmlRel), 'utf8');
    const iThree = html.indexOf('three.min.js');
    const iGltf = html.indexOf('GLTFLoader.js');
    const iSkel = html.indexOf('SkeletonUtils.js');
    const iBundle = html.indexOf('heavy_ink_embedded_assets.js');
    const iHeavy = html.indexOf('heavy_ink_3d.js');
    const iEng = html.indexOf('engine_25d.js');
    assert.ok(iThree > 0 && iGltf > iThree && iSkel > iGltf && iBundle > iSkel && iHeavy > iBundle && iEng > iHeavy,
      `Broken 3D script load order in ${htmlRel}`);
  }
});

test('Mounted Z-01B modules replace fallback collision and preserve spawn clearance', async () => {
  const { INFINITY, THREE } = loadClassicRuntime();
  const { SceneArchitect, StationMap, HeavyInk3D, World25D } = INFINITY;
  const document = parseGlbJsonChunk('sim/assets/kits/z01b_metro_kit.glb');
  const kit = new THREE.Group();
  for (const node of document.nodes.filter(node => node.mesh !== undefined)) {
    const bounds = document.meshes[node.mesh].primitives.map(p => document.accessors[p.attributes.POSITION]);
    const min = [0, 1, 2].map(axis => Math.min(...bounds.map(box => box.min[axis])));
    const max = [0, 1, 2].map(axis => Math.max(...bounds.map(box => box.max[axis])));
    const box = new THREE.BoxGeometry(...max.map((value, axis) => value - min[axis]));
    box.translate(...max.map((value, axis) => (value + min[axis]) / 2));
    const mesh = new THREE.Mesh(box, new THREE.MeshStandardMaterial());
    mesh.name = node.name;
    kit.add(mesh);
  }
  let finishLoad;
  HeavyInk3D.loadGlb = () => new Promise(resolve => { finishLoad = resolve; });
  HeavyInk3D.loadSceneLayout = async () => SceneArchitect.Z01B_MODULAR_LAYOUT;
  const session = {
    THREE, mapApi: StationMap, scene: new THREE.Scene(), _dummy: new THREE.Object3D(),
    getTileTex: () => new THREE.Texture(),
    trackGeo: value => value, trackMat: value => value, trackTex: value => value
  };
  SceneArchitect.buildStation(session);
  assert.equal(session.mapApi.isWalkable(27.1, 62.5), false);
  assert.equal(session._z01bFallbackHidden, undefined);
  finishLoad({ scene: kit });
  await new Promise(setImmediate);

  const map = session.mapApi;
  assert.equal(session._z01bFallbackHidden, true);
  assert.equal(StationMap.isWalkable(27.1, 62.5), false);
  assert.equal(map.isWalkable(27.1, 62.5), true);
  assert.equal(map.isWalkable(28.5, 62.5), false);
  const aisle = World25D.resolveSweptMovement(map, 27.05, 61.5, 27.05, 63.5, 0.2);
  assert.equal(aisle.hit, false);
  const bench = World25D.resolveSweptMovement(map, 28.5, 61.5, 28.5, 63.5, 0.2);
  assert.ok(bench.hit && bench.z < 62.0);
  assert.equal(map.hasLineOfSight(28.5, 61.5, 28.5, 63.5), true);
  assert.equal(map.hasLineOfSight(41.5, 30.2, 41.5, 27), false);
  const spawn = map.getZoneCenter('concourse');
  assert.equal(map.resolveCircleWallCollision(spawn.x, spawn.z, 0.42).hit, false);
  for (const zone of Object.keys(map.ZONES)) {
    const goal = map.getZoneCenter(zone);
    assert.ok(map.findPath(spawn.x, spawn.z, goal.x, goal.z).length > 0, zone);
  }
  const path = map.findPath(28.5, 60.5, 28.5, 64.5);
  assert.ok(path.length > 1);
  let from = { x: 28.5, z: 60.5 };
  for (const next of path) {
    assert.equal(World25D.resolveSweptMovement(map, from.x, from.z, next.x, next.z, 0.34).hit, false);
    from = next;
  }
  assert.equal(from.z, 64.5);
});

test('Regression Guards: inbox stem/overwrite collision abort, server allowlist, file:// embedded GLB loader, RightHandSocket, aimYaw & shader', async () => {
  const crypto = await import('node:crypto');

  // 1. Inbox stem collision (`ticket.fbx` + `ticket.obj`) AND existing destination overwrite protection
  //    (zero temp-dir writes so this runs cleanly inside read-only sandboxes too)
  const playerGlbPath = path.resolve(process.cwd(), 'sim/assets/models/player_male_48h.glb');
  const shaBefore = crypto.createHash('sha256').update(fs.readFileSync(playerGlbPath)).digest('hex');

  const pyCheck = `
import sys
from pathlib import Path
sys.path.insert(0, ${JSON.stringify(path.resolve(process.cwd(), 'tools/blender_pipeline'))})
import ingest_inbox

models_dir = Path(${JSON.stringify(path.resolve(process.cwd(), 'sim/assets/models'))})

# (a) Intra-batch stem collision must abort before export
try:
    ingest_inbox.validate_no_output_collisions(
        [Path("inbox/ticket.fbx"), Path("inbox/ticket.obj")],
        models_dir,
        allow_overwrite=True,
    )
    raise AssertionError("Expected stem collision error")
except ValueError as exc:
    assert "collision" in str(exc).lower(), str(exc)

# (b) Existing destination GLB overwrite without --overwrite must abort before export
try:
    ingest_inbox.validate_no_output_collisions(
        [Path("inbox/player_male_48h.fbx")],
        models_dir,
        allow_overwrite=False,
    )
    raise AssertionError("Expected FileExistsError when allow_overwrite=False")
except FileExistsError as exc:
    assert "player_male_48h.glb" in str(exc), str(exc)

print("COLLISION_AND_OVERWRITE_GUARDS_OK")
`;
  const out = execFileSync('python3', ['-c', pyCheck], {
    encoding: 'utf8',
    env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }
  }).trim();
  assert.equal(out, 'COLLISION_AND_OVERWRITE_GUARDS_OK');
  const shaAfter = crypto.createHash('sha256').update(fs.readFileSync(playerGlbPath)).digest('hex');
  assert.equal(shaAfter, shaBefore, 'Existing player_male_48h.glb SHA-256 must remain untouched');

  // Tracked UAL clip catalog & stage script must exist in repo for clean-checkout reproducibility
  assert.ok(fs.existsSync(path.resolve(process.cwd(), 'tools/blender_pipeline/ual_clip_catalog.json')),
    'Tracked tools/blender_pipeline/ual_clip_catalog.json must exist');
  assert.ok(fs.existsSync(path.resolve(process.cwd(), 'tools/blender_pipeline/stage_ual_animations.py')),
    'Tracked tools/blender_pipeline/stage_ual_animations.py must exist');

  // 2. Priority bone lookup must pick child RightHandSocket over parent Hand_R
  const parentBone = new THREE.Bone();
  parentBone.name = 'Hand_R';
  const childSocket = new THREE.Bone();
  childSocket.name = 'RightHandSocket';
  parentBone.add(childSocket);
  const rigRoot = new THREE.Group();
  rigRoot.add(parentBone);
  const resolvedBone = HeavyInk3D.findBoneByPriority(rigRoot, ['RightHandSocket', 'Hand_R']);
  assert.equal(resolvedBone, childSocket, 'findBoneByPriority must select RightHandSocket before parent Hand_R');

  // 2b. Rig controller must prioritize explicit aimYaw over movement velocity AND mount occult tome on LeftHandSocket
  const dummyScene = new THREE.Group();
  const rSock = new THREE.Bone(); rSock.name = 'RightHandSocket';
  const lSock = new THREE.Bone(); lSock.name = 'LeftHandSocket';
  dummyScene.add(rSock);
  dummyScene.add(lSock);
  const wScene = new THREE.Group();
  const wSword = new THREE.Group(); wSword.name = 'weapon_sword';
  const wOccult = new THREE.Group(); wOccult.name = 'weapon_occult';
  wScene.add(wSword);
  wScene.add(wOccult);
  const rigCtrl = HeavyInk3D.createRiggedActorController(THREE, { scene: dummyScene, animations: [] }, { scene: wScene }, { id: 'player', weaponStyle: 'sword' });
  assert.equal(rigCtrl.attachedWeaponObj.parent.name, 'RightHandSocket', 'sword must mount on RightHandSocket');
  rigCtrl.equipWeapon('occult');
  assert.equal(rigCtrl.attachedWeaponObj.parent.name, 'LeftHandSocket', 'occult grimoire must mount on LeftHandSocket matching left-hand spellcast pose');
  rigCtrl.update(0.05, { vx: 4.0, vz: 0.0, aimYaw: -Math.PI / 2 });
  assert.equal(rigCtrl.targetYaw, -Math.PI / 2, 'Explicit aimYaw must override movement velocity yaw while attacking');

  // 3. Mignola cel quantization must inject before `#include <output_fragment>` so outgoingLight reaches gl_FragColor
  const stdMat = new THREE.MeshStandardMaterial({ color: 0x334455 });
  HeavyInk3D.applyMignolaMaterial(THREE, stdMat, { isActor: true });
  const fakeShader = {
    uniforms: {},
    fragmentShader: '#include <common>\nvoid main() {\n#include <output_fragment>\n#include <dithering_fragment>\n}'
  };
  stdMat.onBeforeCompile(fakeShader);
  const celIdx = fakeShader.fragmentShader.indexOf('outgoingLight = celColor + totalEmissiveRadiance;');
  const outIdx = fakeShader.fragmentShader.indexOf('#include <output_fragment>');
  assert.ok(celIdx > 0 && outIdx > celIdx, 'Mignola celColor assignment must run strictly before #include <output_fragment>');

  // 4. Offline `file://` embedded layout & GLB bundle support without fetch
  runtime.location = { protocol: 'file:' };
  const layoutOffline = await HeavyInk3D.loadSceneLayout('z01b_metro_kit', 'assets/kits/z01b_layout.json');
  assert.equal(layoutOffline.moduleNames.length, 12, 'Embedded file:// layout must resolve all 12 modules');
  assert.ok(runtime.INFINITY.EMBEDDED_GLB_B64['player_male_48h.glb']?.length > 1000, 'Embedded player GLB base64 must be populated');

  // 5. Engine 3D parry pose, Boss HUNT uppercase check, RGBA16F samples=0 guard & deferred fallback obstacle hiding
  const engSrc = fs.readFileSync(path.resolve(process.cwd(), 'sim/world25d/engine_25d.js'), 'utf8');
  assert.ok(engSrc.includes("actor.combatPoseTimer > 0 && actor.combatPose === 'parry'"),
    '3D parry animation must require actor.combatPoseTimer > 0');
  assert.ok(engSrc.includes(".toUpperCase() === 'HUNT'"),
    'Boss alert camera gear trigger must match uppercase HUNT state');
  assert.ok(engSrc.includes('!canHalfFloat') && engSrc.includes('rtOpts.samples = 4'),
    'Half-float render targets must keep samples=0 to avoid incomplete multisample RGBA16F framebuffers');
  const archSrc = fs.readFileSync(path.resolve(process.cwd(), 'sim/world25d/scene_architect.js'), 'utf8');
  assert.ok(archSrc.includes('session._hideZ01BFallbackObstacles(mounted.collisionBounds)') && archSrc.includes('mounted && mounted.spawnedCount > 0'),
    'Z-01B fallback obstacles must stay visible until GLB kit mounts');

  // 6. Clock Totem at (41.5, 28.5) blocks movement through its plinth while outer bench aisle stays walkable
  const totemSweep = World25D.resolveSweptMovement(StationMap, 41.5, 30.2, 41.5, 27.0, 0.42);
  assert.equal(totemSweep.hit, true, 'Swept movement from (41.5,30.2) to (41.5,27.0) must collide with Clock Totem plinth');
  assert.ok(totemSweep.z > 29.0, `Player tunneled through Clock Totem plinth (z=${totemSweep.z.toFixed(2)})`);
  assert.equal(StationMap.isWalkable(30.6, 62.5), true, 'Walkway outside Z-01B iron bench (30.6, 62.5) must remain walkable');

  // 7. server.js mounts ONLY explicit public sub-directories (never express.static(ROOT_DIR)), blocking raw & URL-encoded private paths
  const srvSrc = fs.readFileSync(path.resolve(process.cwd(), 'server.js'), 'utf8');
  assert.equal(/express\.static\(\s*(ROOT_DIR|__dirname)/.test(srvSrc), false,
    'server.js must never mount express.static(ROOT_DIR), preventing URL-encoded traversal into assets_inbox/ or tools/');
  assert.ok(srvSrc.includes("extensions: ['html']"),
    'server.js STATIC_OPTS must preserve extensionless .html route resolution (/sim/index, /game/exam1_white_mist)');
  assert.ok(srvSrc.includes('decodeURIComponent'),
    'server.js fallback handler must decode percent-encoded paths before prefix filtering');
  const ingestSrc = fs.readFileSync(path.resolve(process.cwd(), 'tools/blender_pipeline/ingest_inbox.py'), 'utf8');
  assert.ok(ingestSrc.includes('obj.data = obj.data.copy()'),
    'ingest_inbox.py must make multi-user meshes single-user before modifier_apply');
});

test('Concurrent inbox exports preserve the winning destination and remove temporary files', () => {
  const script = String.raw`
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Lock
from unittest.mock import patch
import re
import sys

sys.path.insert(0, "tools/blender_pipeline")
import ingest_inbox

dest = Path("/inbox-race-test/ticket.glb")
files = {}
paths = []
lock = Lock()
ready = Barrier(2, timeout=5)

def link(src, dst):
    with lock:
        if dst in files:
            raise FileExistsError(dst)
        files[dst] = files[src]

def unlink(path, *, missing_ok):
    assert missing_ok
    with lock:
        files.pop(path, None)

def replace(src, dst):
    with lock:
        files[dst] = files.pop(src)

def publish(payload, allow_overwrite=False, synchronize=True):
    def export(filepath, **options):
        path = Path(filepath)
        assert path.parent == dest.parent
        assert re.fullmatch(r"\.ticket\.\d+\.[0-9a-f]{32}\.tmp\.glb", path.name)
        with lock:
            assert path not in files
            paths.append(path)
            files[path] = payload
        if synchronize:
            ready.wait()
        return {"FINISHED"}
    try:
        ingest_inbox.export_glb_atomically(dest, export, allow_overwrite=allow_overwrite)
        return payload
    except FileExistsError:
        return None

with (patch.object(ingest_inbox.os, "link", link),
      patch.object(ingest_inbox.os, "replace", replace),
      patch.object(Path, "unlink", unlink),
      ThreadPoolExecutor(max_workers=2) as workers):
    runs = [workers.submit(publish, value) for value in (b"first", b"second")]
    results = [run.result(timeout=6) for run in runs]
    assert len(set(paths)) == 2
    assert results.count(None) == 1
    winner = next(result for result in results if result is not None)
    assert files == {dest: winner}
    assert publish(b"replacement", allow_overwrite=True, synchronize=False) == b"replacement"
    assert files == {dest: b"replacement"}
`;
  execFileSync('python3', ['-c', script], {
    env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' }
  });
});

function mockTokenHub(t, initialManifest, { stopProp, godotAvailable = true } = {}) {
  const manifestPath = path.resolve('assets_inbox/tokenhub/job_manifest.json');
  const godotBin = '/Applications/Godot.app/Contents/MacOS/Godot';
  const files = new Map();
  if (godotAvailable) files.set(godotBin, Buffer.from('#!/bin/sh\n'));
  const seed = manifest => files.set(manifestPath, Buffer.from(JSON.stringify(manifest)));
  if (initialManifest) seed(initialManifest);
  const dirs = new Set();
  const calls = [];
  const submissions = [];
  let mutations = 0;
  const pngMagic = Buffer.from('89504e470d0a1a0a', 'hex');
  const glb = Buffer.alloc(12);
  glb.write('glTF');
  glb.writeUInt32LE(glb.length, 8);
  t.mock.method(fs, 'existsSync', file => files.has(file));
  t.mock.method(fs, 'statSync', file => {
    if (!files.has(file)) throw new Error('File not found');
    return { mode: file === godotBin ? 0o755 : 0o600, size: files.get(file).length, isDirectory: () => false };
  });
  t.mock.method(fs, 'readFileSync', (file, encoding) => {
    const asset = /^\/?(?:.*\/)?(player|inspector)_apose\.png$/.exec(file);
    const bytes = files.get(file) ?? (asset && Buffer.concat([pngMagic, Buffer.from(asset[1])]));
    assert.ok(bytes, file);
    return encoding ? bytes.toString(encoding) : bytes;
  });
  t.mock.method(fs, 'mkdirSync', (dir, options) => {
    assert.ok(options?.recursive || !dirs.has(dir), dir);
    dirs.add(dir);
    mutations++;
  });
  t.mock.method(fs, 'rmdirSync', dir => {
    assert.ok(dirs.delete(dir), dir);
    mutations++;
  });
  t.mock.method(fs, 'writeFileSync', (file, data) => {
    assert.equal(files.has(file), false);
    files.set(file, Buffer.from(data));
    mutations++;
  });
  t.mock.method(fs, 'renameSync', (src, dst) => {
    assert.ok(files.has(src), src);
    files.set(dst, files.get(src));
    files.delete(src);
    mutations++;
  });
  t.mock.method(fs, 'rmSync', file => {
    files.delete(file);
    mutations++;
  });
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push(String(url));
    if (url instanceof URL) {
      assert.equal(url.hostname, 'assets.example.invalid');
      return {
        ok: true, url: url.href,
        arrayBuffer: async () => url.pathname.endsWith('.glb') ? glb : pngMagic
      };
    }
    assert.equal(url, 'https://tokenhub.tencentmaas.com/v1/api/3d/submit');
    assert.equal(options.headers.Authorization, 'Bearer test-key');
    const payload = JSON.parse(options.body);
    submissions.push(payload);
    if (payload.prompt && stopProp) return { status: 402, ok: false, text: async () => '{"error":"billing"}' };
    const id = String(submissions.length);
    return {
      status: 200, ok: true,
      text: async () => JSON.stringify({
        id, status: 'completed',
        data: [{ type: 'glb', url: 'https://assets.example.invalid/' + id + '.glb' }]
      })
    };
  });

  const original = process.env.TOKENHUB_API_KEY;
  delete process.env.TOKENHUB_API_KEY;
  t.after(() => {
    if (original === undefined) delete process.env.TOKENHUB_API_KEY;
    else process.env.TOKENHUB_API_KEY = original;
  });
  return {
    calls, submissions, seed,
    ledger: () => files.has(manifestPath) ? JSON.parse(files.get(manifestPath)) : { tasks: [] },
    mutations: () => mutations
  };
}

test('TokenHub rejects missing and malformed local credentials before recording a submission', async t => {
  const remaining = ['player.rig', 'inspector.mesh.3.6', 'inspector.rig'].map(key => ({
    key, status: 'completed',
    outputs: [{ type: 'glb', url: 'https://assets.example.invalid/' + key + '.glb' }]
  }));
  const hub = mockTokenHub(t);
  await assert.rejects(runTokenHub('run'), /Local TokenHub credential unavailable/);
  process.env.TOKENHUB_API_KEY = 'invalid\nheader';
  await assert.rejects(runTokenHub('run'), /Local TokenHub credential unavailable/);
  assert.deepEqual(hub.ledger().tasks, []);
  assert.equal(hub.calls.length, 0);
  assert.equal(hub.mutations(), 0);

  hub.seed({ version: 1, tasks: remaining });
  process.env.TOKENHUB_API_KEY = 'test-key';
  await runTokenHub('run');
  assert.equal(hub.submissions.length, 1);
  assert.equal(hub.ledger().tasks.find(task => task.key === 'player.mesh.3.6').status, 'completed');
});

test('TokenHub actor runs complete with a legacy prop halt and submit only character tasks', async t => {
  const propHalt = { key: 'inspector_shears', http_status: 402, body: 'prop billing' };
  const hub = mockTokenHub(t, { version: 1, tasks: [], halt: propHalt });
  process.env.TOKENHUB_API_KEY = 'test-key';
  await runTokenHub('run');
  assert.deepEqual(hub.ledger().tasks.map(task => [task.key, task.status]), [
    ['player.mesh.3.6', 'completed'], ['player.rig', 'completed'],
    ['inspector.mesh.3.6', 'completed'], ['inspector.rig', 'completed']
  ]);
  assert.equal(hub.submissions.length, 4);
  assert.ok(hub.submissions.every(payload => !Object.hasOwn(payload, 'prompt')));
  assert.deepEqual(hub.ledger().halts.props, propHalt);
  const callCount = hub.calls.length;
  await assert.rejects(runTokenHub('run-props'), /HTTP 402\nprop billing/);
  assert.equal(hub.calls.length, callCount);
});

test('TokenHub prop runs honor their own halt independently of actor billing', async t => {
  const actorHalt = { key: 'player.mesh.3.6', http_status: 402, body: 'actor billing' };
  const hub = mockTokenHub(t, { version: 1, tasks: [], halt: actorHalt }, { stopProp: true });
  process.env.TOKENHUB_API_KEY = 'test-key';
  await assert.rejects(runTokenHub('run'), /HTTP 402\nactor billing/);
  assert.equal(hub.calls.length, 0);
  await assert.rejects(runTokenHub('run-props'), /HTTP 402/);
  assert.equal(hub.submissions.length, 1);
  assert.equal(typeof hub.submissions[0].prompt, 'string');
  assert.deepEqual(hub.ledger().halts.actors, actorHalt);
  assert.equal(hub.ledger().halts.props.key, 'inspector_shears');
});

test('Clearing a prop billing halt requires an explicit prop run to submit again', async t => {
  const halt = { key: 'inspector_shears', http_status: 402, body: 'prop billing' };
  const task = { key: halt.key, status: 'halted', task_id: null };
  const hub = mockTokenHub(t, { version: 1, tasks: [task], halt }, { stopProp: true });
  process.env.TOKENHUB_API_KEY = 'test-key';
  await runTokenHub('resume-after-billing');
  assert.equal(hub.calls.length, 0);
  assert.deepEqual(hub.ledger().tasks, []);
  assert.deepEqual(hub.ledger().billing_history, [{ ...halt, task }]);
  await assert.rejects(runTokenHub('run-props'), /HTTP 402/);
  assert.equal(hub.submissions.length, 1);
});

test('Submitted TokenHub task resumes polling by original task ID after a 401 query error with zero new submissions', async t => {
  const doneTasks = ['player.rig', 'inspector.mesh.3.6', 'inspector.rig'].map(key => ({
    key, status: 'completed',
    outputs: [{ type: 'glb', url: 'https://assets.example.invalid/' + key + '.glb' }]
  }));
  const hub = mockTokenHub(t, {
    version: 1,
    tasks: [
      { key: 'player.mesh.3.6', model: 'hy-3d-3.6', task_id: 'task-existing-1', status: 'in_progress' },
      ...doneTasks
    ]
  });
  const queries = [];
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    if (url instanceof URL) {
      return {
        ok: true, url: url.href,
        arrayBuffer: async () => {
          const glb = Buffer.alloc(12);
          glb.write('glTF');
          glb.writeUInt32LE(glb.length, 8);
          return glb;
        }
      };
    }
    assert.equal(url, 'https://tokenhub.tencentmaas.com/v1/api/3d/query');
    const payload = JSON.parse(options.body);
    queries.push({ auth: options.headers.Authorization, payload });
    if (options.headers.Authorization === 'Bearer expired-key') {
      return { status: 401, ok: false, text: async () => '{"error":"unauthorized"}' };
    }
    assert.equal(options.headers.Authorization, 'Bearer rotated-valid-key');
    return {
      status: 200, ok: true,
      text: async () => JSON.stringify({
        id: payload.id, status: 'completed',
        data: [{ type: 'glb', url: 'https://assets.example.invalid/player_mesh.glb' }]
      })
    };
  });

  process.env.TOKENHUB_API_KEY = 'expired-key';
  await assert.rejects(runTokenHub('run', { pollMs: 0 }), /HTTP 401/);
  assert.equal(hub.ledger().halts?.actors, undefined);
  assert.equal(hub.ledger().tasks[0].task_id, 'task-existing-1');

  process.env.TOKENHUB_API_KEY = 'rotated-valid-key';
  await runTokenHub('run', { pollMs: 0 });
  assert.equal(hub.submissions.length, 0);
  assert.equal(queries.length, 2);
  assert.deepEqual(queries.map(q => q.payload.id), ['task-existing-1', 'task-existing-1']);
  assert.equal(hub.ledger().tasks[0].status, 'completed');
});

test('TokenHub actor run rejects before submitting paid tasks when Godot is unavailable', async t => {
  const hub = mockTokenHub(t, { version: 1, tasks: [] }, { godotAvailable: false });
  const prevGodot = process.env.GODOT_BIN;
  process.env.GODOT_BIN = '/nonexistent/godot';
  t.after(() => {
    if (prevGodot === undefined) delete process.env.GODOT_BIN;
    else process.env.GODOT_BIN = prevGodot;
  });
  process.env.TOKENHUB_API_KEY = 'test-key';
  await assert.rejects(runTokenHub('run', { pollMs: 0 }), /Godot 4 executable unavailable/);
  assert.equal(hub.submissions.length, 0);
  assert.equal(hub.calls.length, 0);
  assert.deepEqual(hub.ledger().tasks, []);
});

test('Completed TokenHub task refreshes expired 403 artifact URLs by task ID with zero new submissions', async t => {
  const doneTasks = ['player.rig', 'inspector.mesh.3.6', 'inspector.rig'].map(key => ({
    key, status: 'completed',
    outputs: [{ type: 'glb', url: 'https://assets.example.invalid/fresh/' + key + '.glb' }]
  }));
  const hub = mockTokenHub(t, {
    version: 1,
    tasks: [
      {
        key: 'player.mesh.3.6', model: 'hy-3d-3.6', task_id: 'task-expired-url-1', status: 'completed',
        outputs: [{ type: 'glb', url: 'https://assets.example.invalid/expired/player.glb' }]
      },
      ...doneTasks
    ]
  });
  let queryCount = 0;
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    if (url instanceof URL) {
      if (url.pathname.startsWith('/expired/')) {
        return { ok: false, status: 403, url: url.href };
      }
      const glb = Buffer.alloc(12);
      glb.write('glTF');
      glb.writeUInt32LE(glb.length, 8);
      return { ok: true, status: 200, url: url.href, arrayBuffer: async () => glb };
    }
    assert.equal(url, 'https://tokenhub.tencentmaas.com/v1/api/3d/query');
    const payload = JSON.parse(options.body);
    assert.equal(payload.id, 'task-expired-url-1');
    queryCount++;
    return {
      status: 200, ok: true,
      text: async () => JSON.stringify({
        id: payload.id, status: 'completed',
        data: [{ type: 'glb', url: 'https://assets.example.invalid/fresh/player.glb' }]
      })
    };
  });

  process.env.TOKENHUB_API_KEY = 'test-key';
  await runTokenHub('run', { pollMs: 0 });
  assert.equal(hub.submissions.length, 0);
  assert.equal(queryCount, 1);
  assert.equal(hub.ledger().tasks[0].outputs[0].url, 'https://assets.example.invalid/fresh/player.glb');
});
