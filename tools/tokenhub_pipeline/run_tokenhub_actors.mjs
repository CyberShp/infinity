// Node 20+. Run "node run_tokenhub_actors.mjs help" for usage.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { createHash, randomUUID } from 'node:crypto';
import { setTimeout as sleep } from 'node:timers/promises';

const root = fileURLToPath(new URL('../../', import.meta.url));
const out = path.join(root, 'assets_inbox/tokenhub');
const ledger = path.join(out, 'job_manifest.json');
const lock = path.join(out, '.run.lock');
const actors = ['player', 'inspector'];
const props = {
  inspector_shears: 'Stylized heavy-ink dark comic 3D game weapon prop, giant rusted iron ticket-punching tailor shears with twin sharp steel blades and brass pivot bolt, symmetrical clean silhouette, isolated single prop',
  inspector_lantern: 'Stylized heavy-ink dark comic 3D game prop, antique black wrought-iron railway signal lantern with glowing crimson red glass core and top metal bail handle, isolated single prop',
  weapon_sword: 'Stylized heavy-ink sci-fi fantasy 3D game weapon, sleek dark gunmetal single-edged tactical katana longsword with glowing cyan-jade energy edge and brass handguard, straight symmetrical isolated weapon prop',
  weapon_cyber: 'Stylized heavy-ink cyberpunk 3D game weapon, compact matte-black electromagnetic rail carbine rifle with glowing amber-orange plasma coil barrel, isolated weapon prop',
  weapon_occult: 'Stylized heavy-ink occult 3D game weapon, antique dark leather grimoire tome inlaid with glowing gold brass astrolabe compass rings, isolated prop',
  weapon_tactical: 'Stylized heavy-ink tactical 3D game weapon, heavy-duty black police shock baton integrated with high-lumen tactical flashlight head, isolated weapon prop',
};
let book;
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
function conceptFile(actor) {
  const filename = actor + '_apose.png';
  const override = path.join(out, 'concepts', filename);
  return fs.existsSync(override) ? override : path.join(root, 'design', 'art_bible', 'assets', filename);
}
function atomic(file, bytes) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const temp = file + '.' + randomUUID() + '.part';
  try {
    fs.writeFileSync(temp, bytes, { mode: 0o600, flag: 'wx' });
    fs.renameSync(temp, file);
  } finally { fs.rmSync(temp, { force: true }); }
}
function save() { atomic(ledger, JSON.stringify(book, null, 2) + '\n'); }
function job(key) { return book.tasks.find(t => t.key === key); }
function start(key, model) {
  const task = { key, model, task_id: null, status: 'submitting', submitted_at: new Date().toISOString() };
  book.tasks.push(task);
  save();
  return task;
}
function clientKey() {
  const validKey = key => typeof key === 'string' && /^[\x21-\x7e]+$/.test(key.trim());
  try {
    const envKey = process.env.TOKENHUB_API_KEY;
    if (envKey?.trim()) {
      if (validKey(envKey)) return envKey.trim();
      throw Error();
    }
    const file = path.join(os.homedir(), '.config/hunyuan-tokenhub/credentials.json');
    if (fs.statSync(file).mode & 0o077) throw Error();
    const key = JSON.parse(fs.readFileSync(file, 'utf8')).api_key;
    if (validKey(key)) return key.trim();
  } catch {}
  throw Error('Local TokenHub credential unavailable.');
}
class RemoteError extends Error {
  constructor(status, body, stop, rejected, billingStop = false) {
    super('HTTP ' + status + '\n' + body);
    Object.assign(this, { status, body, stop, rejected, billingStop });
  }
}
let pollIntervalMs = 10000;
async function post(route, payload, key) {
  const response = await fetch('https://tokenhub.tencentmaas.com' + route, {
    method: 'POST', redirect: 'error', signal: AbortSignal.timeout(route.endsWith('/query') ? 45000 : 300000),
    headers: { Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const raw = (await response.text()).replaceAll(key, '[REDACTED]');
  let data;
  try { data = JSON.parse(raw); } catch {}
  const errorText = typeof data === 'object' && data !== null
    ? JSON.stringify([data.error, data.errors, data.code, data.message, data.error_code, data.error_message, data.fail_reason, data.status === 'failed' ? data : null])
    : raw;
  if (response.status === 429) {
    const e = new RemoteError(429, raw, false, false);
    const retry = response.headers.get('retry-after');
    if (retry) e.retryMs = /^\d+$/.test(retry) ? Number(retry) * 1000 : Date.parse(retry) - Date.now();
    throw e;
  }
  const authStop = [401, 403].includes(response.status) ||
    /unauthori[sz]ed|authentication.?fail/i.test(errorText);
  const billingStop = response.status === 402 ||
    /quota|balance|insufficient.?credit|credit.?exhaust|payment.?required|arrears|resource.?pack.*exhaust|余额|欠费|额度|配额|积分不足/i.test(errorText);
  const stop = authStop || billingStop;
  if (stop || !response.ok || (data?.error && data.status !== 'failed')) {
    const rejected = [400, 404, 405, 415, 422].includes(response.status) ||
      (response.ok && /invalidparameter|unsupportedmodel|modelnotfound|invalidpayload/i.test(errorText));
    const e = new RemoteError(response.status, raw, stop, rejected, billingStop);
    if (data?.id) e.taskId = data.id;
    throw e;
  }
  if (!data || typeof data !== 'object') throw Error('Unrecognised success response.');
  return data;
}
// A failed POST without an explicit rejection is ambiguous. Keep the intent in the ledger.
function taskScope(key) { return Object.hasOwn(props, key) ? 'props' : 'actors'; }

async function request(task, route, payload, submission, apiKey) {
  try {
    for (let backoff = 10000; ; backoff = Math.min(120000, backoff * 2)) {
      try { return await post(route, payload, apiKey); }
      catch (e) {
        const transientQuery = !submission && (e.name === 'TimeoutError' || e.message === 'fetch failed' || e.status >= 500);
        if (e.status !== 429 && (!transientQuery || e.stop)) throw e;
        const delay = Math.max(backoff, e.retryMs || 0);
        console.error(task.key + ' ' + (e.status ? 'HTTP ' + e.status : e.name) + '. Retrying in ' + Math.ceil(delay / 1000) + 's.');
        await sleep(delay);
      }
    }
  }
  catch (e) {
    if (e.taskId) task.task_id = e.taskId;
    if (e instanceof RemoteError) {
      task.http_status = e.status;
      if (e.stop) {
        if (submission && e.billingStop) {
          book.halts[taskScope(task.key)] = { key: task.key, http_status: e.status, body: e.body };
          task.status = task.task_id ? 'accepted_halted' : 'halted';
        } else if (submission) {
          if (task.task_id) task.status = 'accepted';
          else book.tasks = book.tasks.filter(t => t !== task);
        }
      } else if (submission) {
        task.status = task.task_id ? 'accepted' : e.rejected ? 'rejected' : 'uncertain';
        if (task.status === 'rejected') task.reason = e.body.slice(0, 2000);
      }
    } else if (submission) {
      task.status = 'uncertain';
    }
    save();
    throw e;
  }
}
function definiteFailure(key) { return ['failed', 'rejected'].includes(job(key)?.status); }
function assetUrl(input) {
  const url = new URL(input);
  if (url.protocol !== 'https:' || url.username || url.password) throw Error('Invalid HTTPS artifact URL.');
  return url;
}
async function download(url) {
  const response = await fetch(assetUrl(url), { redirect: 'follow', signal: AbortSignal.timeout(300000) });
  assetUrl(response.url);
  if (!response.ok) {
    const err = Error('Artifact download returned HTTP ' + response.status);
    err.status = response.status;
    throw err;
  }
  return Buffer.from(await response.arrayBuffer());
}
function concept(actor) {
  const bytes = fs.readFileSync(conceptFile(actor));
  if (bytes.toString('hex', 0, 8) !== '89504e470d0a1a0a') throw Error('Invalid PNG for ' + actor);
  return { image_base64: bytes.toString('base64') };
}
async function meshTask(key, model, fields, apiKey) {
  let t = job(key);
  if (!t) {
    t = start(key, model);
    const reply = await request(t, '/v1/api/3d/submit', { model, ...fields }, true, apiKey);
    t.task_id = reply.id ?? null;
    t.status = reply.status ?? 'uncertain';
    t.outputs = reply.data ?? reply.output;
    save();
  }
  while (!['completed', 'failed', 'rejected'].includes(t.status)) {
    if (!t.task_id) throw Error(key + ' has no confirmed task ID. Reconcile in TokenHub before resuming.');
    await sleep(pollIntervalMs);
    const reply = await request(t, '/v1/api/3d/query', { model: t.model, id: t.task_id }, false, apiKey);
    if (!['queued', 'in_progress', 'completed', 'failed'].includes(reply.status)) throw Error('Unknown query status for ' + key);
    t.status = reply.status;
    t.outputs = reply.data ?? reply.output;
    if (reply.status === 'failed') t.reason = reply;
    save();
  }
  if (t.status !== 'completed') throw Error(key + ' is ' + t.status + ' ' + JSON.stringify(t.reason ?? null));
  return t;
}
async function files(t, dir, stem, propFiles = false, apiKey = null, refreshed = false) {
  let outputs = t.outputs;
  if (!Array.isArray(outputs)) outputs = outputs?.model_url ? [{ type: 'glb', url: outputs.model_url, preview_image_url: outputs.rendered_image_url }] : [];
  const found = new Map();
  for (const item of outputs) {
    const list = [[item.type, item.url]];
    if (item.preview_image_url) list.push(['preview', item.preview_image_url]);
    for (const [type, url] of list) {
      if (!url || (propFiles && !['glb', 'preview'].includes(type)) || found.has(url)) continue;
      const ext = path.extname(assetUrl(url).pathname).toLowerCase() || '.' + type;
      if (!/^\.[a-z0-9]{1,6}$/.test(ext)) throw Error('Invalid asset extension.');
      let file = path.join(out, dir, stem + (type === 'preview' ? '_preview' : '') + ext);
      if ([...found.values()].some(x => x.file === file)) file = file.slice(0, -ext.length) + '_' + found.size + ext;
      const rel = path.relative(out, file);
      const cached = t.files?.[rel];
      if (!cached || !fs.existsSync(file) || hash(fs.readFileSync(file)) !== cached.sha256) {
        let bytes;
        try {
          bytes = await download(url);
        } catch (e) {
          if (!refreshed && [401, 403].includes(e.status) && t.task_id && apiKey) {
            const reply = await request(t, '/v1/api/3d/query', { model: t.model, id: t.task_id }, false, apiKey);
            if (reply.status !== 'completed') throw Error(t.key + ' is ' + reply.status + ' ' + JSON.stringify(reply.reason ?? null));
            t.outputs = reply.data ?? reply.output;
            save();
            return files(t, dir, stem, propFiles, apiKey, true);
          }
          throw e;
        }
        if (!bytes.length || (ext === '.glb' && (bytes.toString('ascii', 0, 4) !== 'glTF' || bytes.readUInt32LE(8) !== bytes.length))) throw Error('Invalid file for ' + rel);
        atomic(file, bytes); (t.files ??= {})[rel] = { bytes: bytes.length, sha256: hash(bytes) }; save();
      }
      found.set(url, { url, file, ext, type });
    }
  }
  if (propFiles && (!Array.from(found.values()).some(f => f.ext === '.glb') ||
      !Array.from(found.values()).some(f => f.type === 'preview'))) throw Error(t.key + ' is missing its GLB or preview.');
  if (!found.size) throw Error(t.key + ' completed without the requested files.');
  return [...found.values()];
}
function godotExecutable() {
  const candidates = process.env.GODOT_BIN?.trim()
    ? [process.env.GODOT_BIN.trim()]
    : [
        ...String(process.env.PATH || '').split(path.delimiter).filter(Boolean).map(dir => path.join(dir, 'godot')),
        '/Applications/Godot.app/Contents/MacOS/Godot',
      ];
  for (const candidate of candidates) {
    try {
      if (!fs.existsSync(candidate)) continue;
      const st = fs.statSync(candidate);
      if (!st.isDirectory?.() && (st.mode & 0o111)) return candidate;
    } catch {}
  }
  throw Error('Godot 4 executable unavailable (set GODOT_BIN, add godot to PATH, or install /Applications/Godot.app).');
}
function prepareActorFile(task, input) {
  const source = path.relative(out, input.file);
  const digest = task.files[source].sha256;
  const previous = Object.entries(task.files).filter(([, entry]) => entry.derived_from === source);
  if (previous.length && previous.every(([rel, entry]) => entry.source_sha256 === digest &&
      fs.existsSync(path.join(out, rel)) && hash(fs.readFileSync(path.join(out, rel))) === entry.sha256)) return;
  const env = input.file.endsWith('.fbx') ? { ...process.env, GODOT_BIN: godotExecutable() } : process.env;
  const helper = fileURLToPath(new URL('prepare_actor_file.py', import.meta.url));
  const generated = JSON.parse(execFileSync('python3', [helper, input.file], { encoding: 'utf8', env }));
  for (const file of generated) {
    const bytes = fs.readFileSync(file);
    if (file.endsWith('.glb') && !inspectGlb(bytes).bone_names.length) throw Error('Converted FBX has no skin joints.');
    task.files[path.relative(out, file)] = { bytes: bytes.length, sha256: hash(bytes), derived_from: source, source_sha256: digest };
  }
  save();
}
async function runActors(apiKey) {
  const needsRemoteOrFbx = actors.some(actor => {
    const rig = job(actor + '.rig') ?? job(actor + '.rig.tripo');
    if (!rig || rig.status !== 'completed') return true;
    const entries = Object.entries(rig.files ?? {});
    return !entries.some(([rel, meta]) => rel.endsWith('.glb') && fs.existsSync(path.join(out, rel)) && hash(fs.readFileSync(path.join(out, rel))) === meta.sha256);
  });
  if (needsRemoteOrFbx) godotExecutable();
  const inputs = {};
  for (const actor of actors) inputs[actor] = concept(actor);
  for (const actor of actors) {
    const fields = { ...inputs[actor], face_count: 30000, enable_pbr: true };
    let t;
    try { t = await meshTask(actor + '.mesh.3.6', 'hy-3d-3.6', fields, apiKey); }
    catch (e) {
      if (book.halts.actors || job(actor + '.mesh.3.6')?.status !== 'rejected') throw e;
      t = await meshTask(actor + '.mesh.3.1', 'hy-3d-3.1', fields, apiKey);
    }
    const rawFiles = await files(t, actor + '/raw', actor, false, apiKey);
    for (const archive of rawFiles.filter(f => f.ext === '.zip' && f.type === 'obj')) prepareActorFile(t, archive);
    let raw = rawFiles.find(f => f.ext === '.glb');
    if (!raw) throw Error('No GLB for ' + actor);
    if (fs.statSync(raw.file).size > 45 * 2 ** 20) {
      const retopo = await meshTask(actor + '.retopo', 'hy-3d-retopology', { file_3d: { url: raw.url }, polygon_type: 'triangle', face_level: 'medium' }, apiKey);
      raw = (await files(retopo, actor + '/raw', actor + '_retopo', false, apiKey)).find(f => f.ext === '.glb');
    }
    if (!raw || fs.statSync(raw.file).size > 50 * 2 ** 20) throw Error('No eligible rigging GLB for ' + actor);
    const key = actor + '.rig';
    let rig;
    try { rig = await meshTask(key, 'hy-3d-rigging', { file_3d: { url: raw.url } }, apiKey); }
    catch (e) {
      if (book.halts.actors || !definiteFailure(key)) throw e;
      rig = await meshTask(actor + '.rig.tripo', 'tripo-3d-rigging', { input: raw.url, rig_type: 'biped', spec: 'mixamo', out_format: 'glb' }, apiKey);
    }
    const models = await files(rig, actor + '/rigged', actor + '_rigged', false, apiKey);
    if (!models.some(f => f.ext === '.glb')) {
      const fbx = models.find(f => f.ext === '.fbx');
      if (!fbx) throw Error('Missing rigged model for ' + actor);
      prepareActorFile(rig, fbx);
    }
  }
}

async function runProps(apiKey) {
  for (const [name, prompt] of Object.entries(props)) {
    const t = await meshTask(name, 'hy-3d-3.6', { prompt, face_count: 8000, enable_pbr: true }, apiKey);
    await files(t, 'props', name, true, apiKey);
  }
}
function inspectGlb(bytes) {
  if (bytes.toString('ascii', 0, 4) !== 'glTF' || bytes.readUInt32LE(4) !== 2 ||
      bytes.readUInt32LE(8) !== bytes.length || bytes.toString('ascii', 16, 20) !== 'JSON') throw Error('Invalid GLB header.');
  const gltf = JSON.parse(bytes.toString('utf8', 20, 20 + bytes.readUInt32LE(12)));
  const skins = gltf.skins ?? [];
  const joints = [...new Set(skins.flatMap(skin => skin.joints))];
  const bone_names = joints.map(i => gltf.nodes[i].name ?? '(unnamed node ' + i + ')');
  const positions = new Set();
  let triangles = 0;
  for (const mesh of gltf.meshes ?? []) {
    for (const p of mesh.primitives) {
      positions.add(p.attributes.POSITION);
      const n = gltf.accessors[p.indices ?? p.attributes.POSITION].count;
      const mode = p.mode ?? 4;
      if (mode === 4) triangles += n / 3;
      if (mode === 5 || mode === 6) triangles += Math.max(0, n - 2);
    }
  }
  const vertices = [...positions].reduce((sum, id) => sum + gltf.accessors[id].count, 0);
  return { skins: skins.length, bone_names, vertices, triangles };
}
export async function main(action = 'run', { pollMs = 10000 } = {}) {
  pollIntervalMs = pollMs;
  if (action === 'help') {
    console.log('run | run-props | resume-after-billing | prepare | receipt');
    console.log('run builds characters. run-props submits prop generation. Prepare and receipt are offline.');
    console.log('Resume after enabling postpaid billing. Once a prop halt is cleared, use run-props to submit.');
    return;
  }
  if (!['run', 'run-props', 'resume-after-billing', 'prepare', 'receipt'].includes(action)) throw Error('Unknown command.');
  const apiKey = ['prepare', 'receipt'].includes(action) ? null : clientKey();
  fs.mkdirSync(out, { recursive: true });
  if (action === 'receipt') {
    const { tasks } = JSON.parse(fs.readFileSync(ledger, 'utf8'));
    for (const { key, model, task_id, status, files } of tasks) {
      console.log(JSON.stringify({ key, model, task_id, status }));
      for (const [relative, record] of Object.entries(files ?? {})) {
        const file = path.join(out, relative);
        const bytes = fs.readFileSync(file);
        if (hash(bytes) !== record.sha256) throw Error('Checksum mismatch for ' + relative);
        const stats = (relative.includes('/rigged/') || relative.startsWith('props/')) && relative.endsWith('.glb') ? inspectGlb(bytes) : {};
        console.log(JSON.stringify({ file, bytes: bytes.length, ...stats }));
      }
    }
    return;
  }
  fs.mkdirSync(lock); // A hard crash leaves a visible lock; inspect ledger before manually clearing it.
  try {
    book = fs.existsSync(ledger) ? JSON.parse(fs.readFileSync(ledger, 'utf8')) : { version: 1, tasks: [], reviews: {} };
    if (!Array.isArray(book.tasks) || book.version !== 1) throw Error('Unexpected manifest format.');
    if (action === 'prepare') {
      for (const task of book.tasks) {
        if (task.status !== 'completed') continue;
        const original = Object.entries(task.files ?? {}).filter(([, entry]) => !entry.derived_from);
        for (const [rel, entry] of original) {
          const isObjArchive = rel.endsWith('.zip') && task.outputs?.some?.(o => o.type === 'obj');
          const isRigFbx = rel.includes('/rigged/') && rel.endsWith('.fbx') && !original.some(([p]) => p.endsWith('.glb'));
          if (!isObjArchive && !isRigFbx) continue;
          const file = path.join(out, rel);
          if (hash(fs.readFileSync(file)) !== entry.sha256) throw Error('Checksum mismatch for ' + rel);
          prepareActorFile(task, { file });
        }
      }
      return;
    }
    book.halts ??= {};
    if (book.halt) {
      book.halts[taskScope(book.halt.key)] ??= book.halt;
      delete book.halt;
    }
    let scope = action === 'run-props' ? 'props' : 'actors';
    if (action === 'resume-after-billing') {
      scope = ['actors', 'props'].find(group => {
        const halt = book.halts[group];
        const task = halt && job(halt.key);
        return halt?.http_status === 402 && task?.status === 'halted' && !task.task_id;
      });
      if (!scope) throw Error('No rejected, unaccepted billing submission to resume.');
      const halt = book.halts[scope];
      const task = job(halt.key);
      (book.billing_history ??= []).push({ ...halt, task: { ...task } });
      book.tasks = book.tasks.filter(t => t !== task);
      delete book.halts[scope];
      save();
      if (scope === 'props') return;
    }
    const halt = book.halts[scope];
    if (halt) throw Error('HTTP ' + halt.http_status + '\n' + halt.body);
    await (scope === 'props' ? runProps(apiKey) : runActors(apiKey));
  } finally { fs.rmdirSync(lock); }
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv[2]).catch(e => { console.error(e.message); process.exitCode = 1; });
}
