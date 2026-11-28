// ============================================================================
// 《全球死考 · 第二场：黑水船坞》v2.1 — Three.js 30° 正交剖面圆柱体占位舞台 + 黑曜深红腕表 HUD
// 默认全部场景角色/机关/掩体采用 Three.js CylinderGeometry 重墨描边圆柱体占位，支持 WASD/点击走位与一键热替换
// ============================================================================
(function (global) {
  'use strict';

  const E = () => global.EXAM2_ENGINE;
  const SRef = () => global.EXAM2_ENGINE.S;
  const DATA = () => global.EXAM2_DATA;
  const DOCS = () => global.EXAM2_DOCS;
  const WBS = () => global.EXAM2_WORKBENCHES;

  const uiLocal = {
    hudReceded: false,
    logExpanded: false
  };

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function resolvePortrait(npcId, emotion) {
    const m = global.EXAM2_ART_MANIFEST && global.EXAM2_ART_MANIFEST.portraits;
    const pack = m && m[npcId];
    if (!pack) return '';
    if (typeof pack === 'string') return pack;
    return pack[emotion] || pack.calm || '';
  }

  function resolveCutinImg(crisisId) {
    const m = global.EXAM2_ART_MANIFEST && global.EXAM2_ART_MANIFEST.cutins;
    return (m && m[crisisId]) || '';
  }

  function resolveHallImg(edition) {
    return edition === 'judgment'
      ? '../assets/hall-judgment.webp'
      : '../assets/hall-vortex.webp';
  }

  function getRoomWorkbenchId(roomId) {
    const map = {
      pump_room: 'wb_pump_station',
      drydock_3: 'wb_lifeboat',
      sluice_tower: 'wb_sluice_rig',
      corridor_bridge: 'wb_corridor_gate'
    };
    return map[roomId] || null;
  }

  // 构建船坞六区 Three.js 30° 正交剖面灰盒 + 圆柱体占位布局
  function buildRoom3DSpec(S) {
    const r = S.room;
    const entities = [];
    const addNpcCyl = (id, x, z, kind) => {
      const n = S.npcs[id];
      if (!n || !n.alive) return;
      if (S.phase !== 'protect' && n.room !== r && id === 'fang') return;
      entities.push({
        id: 'npc_' + id,
        slotKey: id,
        kind: id === 'fang' && n.parasitized ? 'danger' : kind,
        x,
        z,
        keyHint: '💬',
        label: n.name,
        act: 'talk:' + id
      });
    };

    if (r === 'pier_east') {
      addNpcCyl('zhou', 1.2, -1.6, 'leader');
      addNpcCyl('chen', 2.8, 0.2, 'ally');
      addNpcCyl('fang', -2.6, 2.2, 'tech');
      if (S.phase === 'protect' && !S.flags.fang_intercepted_early && !S.flags.fang_puddle_triggered) {
        entities.push({ id: 'act_fang', kind: 'danger', x: -1.6, z: 1.5, r: 0.45, h: 1.1, keyHint: '⚡', label: '拉方锐远离黑水洼', act: 'intercept_fang' });
      }
      entities.push(
        { id: 'hs_search', kind: 'clue', x: -0.6, z: -2.2, keyHint: 'Q', label: '勘查栈桥黑水', act: 'search' },
        { id: 'door_dock', kind: 'door', x: 4.8, z: 1.8, keyHint: '→', label: '三号干船坞', act: 'move:drydock_3' },
        { id: 'door_pump', kind: 'door', x: -4.8, z: -2.0, keyHint: '→', label: '排干水泵房', act: 'move:pump_room' },
        { id: 'door_corr', kind: 'door', x: 2.2, z: -3.4, keyHint: '→', label: '防爆连通廊桥', act: 'move:corridor_bridge' }
      );
      return {
        code: 'DOCK-01',
        width: 13.5,
        depth: 9.4,
        floorHex: '#131c26',
        wallColor: 0x1a2532,
        playerSpawn: { x: 0.4, z: 0.8 },
        lights: [
          { x: -2, y: 3.0, z: -1, color: 0x6fd8ea, intensity: 1.35, dist: 12 },
          { x: 4.5, y: 2.2, z: 2.0, color: 0xd6b274, intensity: 1.15, dist: 9 }
        ],
        decorCylinders: [
          { x: 3.6, z: 3.2, r: 0.24, h: 0.85, color: 0x2c3947 },
          { x: 0.8, z: 3.2, r: 0.24, h: 0.85, color: 0x2c3947 },
          { x: -3.2, z: 2.8, r: 0.65, h: 0.12, color: 0x090c12, emissive: 0x220810 }
        ],
        entities
      };
    }

    if (r === 'drydock_3') {
      addNpcCyl('chen', 2.4, -0.8, 'ally');
      addNpcCyl('zhou', -1.4, -1.2, 'leader');
      entities.push(
        { id: 'wb_boat', slotKey: 'wb_lifeboat', kind: 'workbench', x: 3.4, z: 1.2, keyHint: 'E', label: '救生快艇检修台', act: 'wb:wb_lifeboat' },
        { id: 'hs_search', kind: 'clue', x: -0.5, z: 1.8, keyHint: 'Q', label: '搜查泊位与潮汐表', act: 'search' },
        { id: 'door_sluice', kind: 'door', x: 4.8, z: -2.4, keyHint: '→', label: '海闸绞盘高台', act: 'move:sluice_tower' },
        { id: 'door_corr', kind: 'door', x: -1.8, z: -3.4, keyHint: '→', label: '防爆廊桥', act: 'move:corridor_bridge' },
        { id: 'door_pier', kind: 'door', x: -4.8, z: 1.6, keyHint: '→', label: '东侧登船栈桥', act: 'move:pier_east' }
      );
      if (S.flags.act2_resolved && S.tideMeters >= S.reefThreshold) {
        entities.push({ id: 'launch_now', kind: 'danger', x: 4.2, z: 2.6, keyHint: '🚤', label: '满潮越礁 · 点火冲海！', act: 'launch_escape' });
      }
      return {
        code: 'DOCK-03',
        width: 14.0,
        depth: 9.6,
        floorHex: '#121b24',
        wallColor: 0x192430,
        playerSpawn: { x: 0.8, z: 0.6 },
        lights: [
          { x: 3.5, y: 2.6, z: 1.2, color: 0xd6b274, intensity: 1.45, dist: 11 },
          { x: -3.0, y: 3.2, z: -1.5, color: 0x6fd8ea, intensity: 1.2, dist: 12 }
        ],
        decorCylinders: [
          { x: 4.4, z: 1.2, r: 0.78, h: 1.35, color: 0x5c361e, emissive: 0x3b1e0c },
          { x: 1.8, z: 3.1, r: 0.22, h: 0.82, color: 0x2a3746 }
        ],
        entities
      };
    }

    if (r === 'pump_room') {
      addNpcCyl('zhou', 1.4, -1.0, 'leader');
      entities.push(
        { id: 'wb_pump', slotKey: 'wb_pump_station', kind: 'workbench', x: 0.4, z: -2.4, keyHint: 'E', label: '水泵滤网与三相铜栓台', act: 'wb:wb_pump_station' },
        { id: 'hs_search', kind: 'clue', x: -2.2, z: 1.6, keyHint: 'Q', label: '勘查滤网黑丝与拔栓钳', act: 'search' },
        { id: 'door_corr', kind: 'door', x: 4.5, z: -0.6, keyHint: '→', label: '防爆连通廊桥', act: 'move:corridor_bridge' },
        { id: 'door_pier', kind: 'door', x: -4.5, z: 2.4, keyHint: '→', label: '东侧登船栈桥', act: 'move:pier_east' }
      );
      return {
        code: 'PUMP-02',
        width: 12.6,
        depth: 8.8,
        floorHex: '#111820',
        wallColor: 0x18222d,
        playerSpawn: { x: -0.4, z: 0.8 },
        lights: [
          { x: 0.4, y: 2.5, z: -2.2, color: 0xd6b274, intensity: 1.35, dist: 10 },
          { x: -2.5, y: 2.8, z: 0.5, color: 0x6fd8ea, intensity: 1.15, dist: 11 }
        ],
        decorCylinders: [
          { x: -2.8, z: -1.6, r: 0.92, h: 1.85, color: 0x222e3c },
          { x: -1.4, z: -1.6, r: 0.55, h: 1.4, color: 0x2c3b4d }
        ],
        entities
      };
    }

    if (r === 'infirmary') {
      addNpcCyl('chen', -1.2, -0.6, 'ally');
      entities.push(
        { id: 'hs_search', kind: 'workbench', x: 1.8, z: -1.4, keyHint: 'Q', label: '搜查检疫手札与耐油胶带', act: 'search' },
        { id: 'door_corr', kind: 'door', x: -4.2, z: 0.6, keyHint: '→', label: '防爆连通廊桥', act: 'move:corridor_bridge' },
        { id: 'door_sluice', kind: 'door', x: 4.2, z: 1.4, keyHint: '→', label: '海闸绞盘高台', act: 'move:sluice_tower' }
      );
      return {
        code: 'MED-05',
        width: 11.6,
        depth: 8.4,
        floorHex: '#151e27',
        wallColor: 0x1e2936,
        playerSpawn: { x: 0, z: 1.2 },
        lights: [
          { x: 1.8, y: 2.4, z: -1.4, color: 0xffd28a, intensity: 1.4, dist: 10 },
          { x: -2.0, y: 2.6, z: 1.0, color: 0x6fd8ea, intensity: 1.0, dist: 10 }
        ],
        decorCylinders: [
          { x: 2.8, z: -2.2, r: 0.48, h: 1.9, color: 0x2a3948 }
        ],
        entities
      };
    }

    if (r === 'corridor_bridge') {
      addNpcCyl('zhou', -1.6, -0.8, 'leader');
      addNpcCyl('chen', 1.5, -0.6, 'ally');
      entities.push(
        { id: 'wb_gate', slotKey: 'wb_corridor_gate', kind: 'workbench', x: -3.2, z: -1.6, keyHint: 'E', label: '防爆铁门加固台', act: 'wb:wb_corridor_gate' },
        { id: 'hs_search', kind: 'clue', x: 0.2, z: -2.0, keyHint: 'Q', label: '勘查廊桥门槽', act: 'search' },
        { id: 'door_inf', kind: 'door', x: 0.8, z: -3.4, keyHint: '→', label: '船坞医务室', act: 'move:infirmary' },
        { id: 'door_pump', kind: 'door', x: -4.8, z: 1.2, keyHint: '→', label: '排干水泵房', act: 'move:pump_room' },
        { id: 'door_dock', kind: 'door', x: 1.8, z: 3.2, keyHint: '→', label: '三号干船坞', act: 'move:drydock_3' },
        { id: 'door_sluice', kind: 'door', x: 4.8, z: -0.4, keyHint: '→', label: '海闸绞盘高台', act: 'move:sluice_tower' }
      );
      if (S.round >= 2 && !S.flags.act2_resolved) {
        entities.push({ id: 'act2_fight', kind: 'danger', x: -0.4, z: 0.2, keyHint: '⚔', label: '迎击廊桥黑潮异动', act: 'trigger_act2' });
      }
      return {
        code: 'GATE-04',
        width: 13.4,
        depth: 8.8,
        floorHex: '#131a23',
        wallColor: 0x1b2430,
        playerSpawn: { x: 0, z: 1.4 },
        lights: [
          { x: -3.0, y: 2.5, z: -1.4, color: 0xe85d4a, intensity: 1.25, dist: 10 },
          { x: 2.5, y: 2.8, z: 0.5, color: 0x6fd8ea, intensity: 1.2, dist: 11 }
        ],
        decorCylinders: [
          { x: -3.8, z: -2.4, r: 0.32, h: 2.4, color: 0x2c3948 },
          { x: 3.2, z: -2.4, r: 0.32, h: 2.4, color: 0x2c3948 }
        ],
        entities
      };
    }

    // sluice_tower
    addNpcCyl('zhou', -1.4, -0.8, 'leader');
    addNpcCyl('chen', 2.0, 0.8, 'ally');
    entities.push(
      { id: 'wb_sluice', slotKey: 'wb_sluice_rig', kind: 'workbench', x: 1.8, z: -1.6, keyHint: 'E', label: '80kg锚链吊耳与海闸阀台', act: 'wb:wb_sluice_rig' },
      { id: 'hs_search', kind: 'clue', x: 3.4, z: 0.4, keyHint: 'Q', label: '查验报修单与外海暗礁', act: 'search' },
      { id: 'door_dock', kind: 'door', x: -1.2, z: 3.2, keyHint: '→', label: '滑降三号干船坞', act: 'move:drydock_3' },
      { id: 'door_corr', kind: 'door', x: -4.6, z: -0.4, keyHint: '→', label: '返回防爆廊桥', act: 'move:corridor_bridge' }
    );
    return {
      code: 'SLUICE-06',
      width: 13.0,
      depth: 9.0,
      floorHex: '#141d27',
      wallColor: 0x1c2836,
      playerSpawn: { x: -0.4, z: 1.0 },
      lights: [
        { x: 1.8, y: 2.8, z: -1.6, color: 0xd6b274, intensity: 1.45, dist: 11 },
        { x: -2.5, y: 3.0, z: 0.8, color: 0x6fd8ea, intensity: 1.2, dist: 11 }
      ],
      decorCylinders: [
        { x: 0.6, z: -2.6, r: 0.22, h: 2.55, color: 0x334354 },
        { x: 3.0, z: -2.6, r: 0.22, h: 2.55, color: 0x334354 },
        { x: 1.8, z: -2.4, r: 0.62, h: 0.34, color: 0x4d3826 }
      ],
      entities
    };
  }

  function mount3DStageIfPlay(S) {
    if (typeof document === 'undefined' || !global.DioramaEngine3D) return;
    const wrap = document.getElementById('diorama-webgl-wrap');
    const labels = document.getElementById('diorama-3d-labels');
    const nearBtn = document.getElementById('diorama-near-prompt');
    if (!wrap) return;

    const spec = buildRoom3DSpec(S);
    spec.playerLabel = `${S.playerName || '陆寻'} · 圆柱占位`;

    global.DioramaEngine3D.mount(wrap, labels, nearBtn, {
      roomKey: S.room,
      roomSpec: spec,
      manifest: global.EXAM2_ART_MANIFEST || {},
      onInteract: (act) => global.UI.execStageAct(act)
    });
  }

  // ================= 主渲染调度 =================
  function render() {
    if (typeof document === 'undefined') return;
    const root = document.getElementById('root');
    if (!root) return;
    const S = SRef();
    if (!S) return;

    if (S.stage === 'loadout_select') {
      root.innerHTML = renderLoadoutSelect(S);
    } else if (S.stage === 'space') {
      root.innerHTML = renderSpaceHall(S);
    } else if (S.stage === 'gameover') {
      root.innerHTML = renderGameOver(S);
    } else {
      root.innerHTML = renderPlayScreen(S);
      mount3DStageIfPlay(S);
      const feed = document.getElementById('story-feed');
      if (feed && !S.activeCrisis) feed.scrollTop = feed.scrollHeight;
    }
  }

  // ================= 1. 入场构筑选择 & 首考跨场继承页 =================
  function renderLoadoutSelect(S) {
    const presets = DATA().LOADOUT_PRESETS;
    const supplies = DATA().PRE_EXAM_SUPPLIES;

    return `
    <div class="ds-root">
      <header class="ds-hud-bar">
        <div class="ds-hud-left">
          <a href="../legacy.html" class="ds-hud-back">◈ 旧版大厅</a>
          <span class="ds-hud-div"></span>
          <span class="ds-mono ds-muted">SEASON 01 · EXAM 02 // 3D CYLINDER BLOCKOUT STAGE</span>
        </div>
        <div class="ds-hud-right">
          <a href="../index.html" class="ds-btn ds-btn-sm">深红漩涡主终端 ↗</a>
        </div>
      </header>

      <div class="ds-page-scroll ds-scroll">
        <img src="../assets/hall-vortex.webp" onerror="this.style.display='none'" alt="" class="ds-page-bg" />
        <div class="ds-page-scrim"></div>

        <div class="ds-container">
          <div class="ds-monolith" style="padding:24px;">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-start;gap:14px;padding-bottom:16px;border-bottom:1px solid var(--ds-border-subtle);">
              <div>
                <div class="ds-mono ds-crimson" style="font-size:10.5px;letter-spacing:0.18em;">GLOBAL DEATH EXAM // THREE.JS 30° ORTHO CYLINDER PLACEHOLDER</div>
                <h1 class="ds-serif" style="font-size:26px;margin:4px 0 6px;">黑水船坞 · 暗礁黑潮</h1>
                <p class="ds-muted" style="font-size:12.5px;">合作模式 · 初始难度 D+（异变 C+）· 当前启用 Three.js 30° 正交圆柱体占位舞台（预留 EXAM2_ART_MANIFEST 一键替换正式素材）</p>
              </div>
            </div>

            ${S.bridgeSnapshot ? `
            <div class="ds-monolith" style="margin-top:16px;padding:15px;outline-color:rgba(111,216,234,0.45);">
              <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;">
                <div>
                  <span class="ds-badge cyan">已检测到第 1 场《白雾古宅》通关跨场档案</span>
                  <h2 class="ds-serif" style="font-size:17px;margin:6px 0 4px;">继承首考存档直接入场（净余 ${S.carryPoints} 分）</h2>
                  <div class="ds-muted">首考路线：${esc(S.bridgeSnapshot.route_id || '标准通关')} ｜ 已兑武装：${S.shopOwned.length ? S.shopOwned.map(esc).join('、') : '入场自动配发磨损青铜短剑'}</div>
                </div>
                <button type="button" onclick="window.UI.chooseLoadout('inherit')" class="ds-cta-chamfer">携继承档案踏入船坞 →</button>
              </div>
              <div style="margin-top:12px;padding-top:10px;border-top:1px dashed rgba(111,216,234,0.22);display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
                <span class="ds-mono ds-muted">入场前紧急补兑（使用首考余分）：</span>
                ${supplies.map(sp => {
                  const owned = S.shopOwned.includes(sp.shopId);
                  const can = !owned && S.carryPoints >= sp.price;
                  return `<button type="button" onclick="window.UI.buySupply('${sp.id}')" ${can ? '' : 'disabled'} class="ds-btn ds-btn-sm ${owned ? 'ds-btn-cyan' : ''}" title="${esc(sp.desc)}">
                    ${owned ? '✓ ' : '+ '}${esc(sp.name)} (${sp.price}分)
                  </button>`;
                }).join('')}
              </div>
            </div>` : ''}

            <div class="ds-mono ds-gold" style="margin:18px 0 10px;font-size:11.5px;font-weight:700;">选择入场构筑开始本场考核：</div>
            <div class="ds-preset-grid">
              ${presets.map(p => `
                <button type="button" onclick="window.UI.chooseLoadout('${p.id}')" class="ds-monolith ds-preset-card">
                  <div style="flex:1;min-width:0;">
                    <div class="ds-mono ds-cyan" style="font-size:10px;font-weight:700;">${esc(p.tag)}</div>
                    <div class="ds-serif" style="font-size:15px;font-weight:700;margin:2px 0 5px;">${esc(p.name)}</div>
                    <div class="ds-muted" style="line-height:1.5;margin-bottom:6px;">${esc(p.summary)}</div>
                    <div class="ds-emerald" style="font-size:11px;font-weight:600;">随身：${p.items.map(id => esc(DATA().ITEMS[id]?.name || id)).join(' · ')}</div>
                  </div>
                </button>`).join('')}
            </div>
          </div>
        </div>

        ${S.toast ? `<div class="ds-toast"><span>${esc(S.toast)}</span><button type="button" onclick="window.UI.clearToast()" class="ds-btn ds-btn-sm">✕</button></div>` : ''}
      </div>
    </div>`;
  }

  // ================= 2. Three.js 30° 正交圆柱体占位主舞台 =================
  function renderPlayScreen(S) {
    const eng = E();
    const spec = buildRoom3DSpec(S);
    const wbId = getRoomWorkbenchId(S.room);
    const visibleItems = eng.getVisibleSceneItems();
    const totalSceneItems = eng.getCurrentSceneItems().length;
    const hasMoreBeats = eng.hasUnrevealedBeats();
    const remainingBeats = Math.max(0, totalSceneItems - visibleItems.length);
    const hasChoices = !hasMoreBeats && S.pendingChoices && S.pendingChoices.length > 0;
    const hpPct = Math.max(0, Math.min(100, Math.round((S.hp / S.maxHp) * 100)));
    const tideCleared = S.tideMeters >= S.reefThreshold;

    const latestDialog = [...visibleItems].reverse().find(x => x.type === 'dialog');
    const activeSpeakerName = latestDialog ? latestDialog.speaker : '死考腕表 · 船坞遥测信道';
    const activeSpeakerPortrait = latestDialog && latestDialog.portrait
      ? resolvePortrait(latestDialog.portrait, latestDialog.emotion || 'calm')
      : '';

    const c1 = S.npcs.fang.savedClean && !S.npcs.fang.parasitized;
    const c2 = S.wb.pumpDisabled;
    const c3 = S.wb.hoseRepaired;
    const c4 = S.wb.pulleyRigged && S.wb.slipknotTiedToBoat;

    return `
    <div class="ds-root">
      <header class="ds-hud-bar">
        <div class="ds-hud-left">
          <a href="../index.html" class="ds-hud-back" title="返回深红漩涡主终端">◈ 深红漩涡</a>
          <span class="ds-hud-div"></span>
          <div class="ds-callsign">
            <span class="ds-dot"></span>
            <span>${esc(S.playerName || '陆寻')}</span>
            <code class="ds-mono ds-muted">${esc(S.playerCode || 'CN-09471')}</code>
          </div>
          <span class="ds-badge ${S.difficulty === 'C+' ? 'crimson' : 'cyan'}">难度 ${esc(S.difficulty)}</span>
          <span class="ds-badge">圆柱体灰盒占位</span>
        </div>

        <div class="ds-hud-vitals">
          <div class="ds-vital">
            <span class="ds-vital-tag">HP</span>
            <div class="ds-vital-track"><div class="ds-vital-fill hp" style="width:${hpPct}%;"></div></div>
            <span class="ds-mono" style="font-size:11.5px;">${S.hp}${S.bleeding ? '🩸' : ''}</span>
          </div>
          <div class="ds-vital">
            <span class="ds-vital-tag">潮位</span>
            <div class="ds-vital-track"><div class="ds-vital-fill qi" style="width:${Math.min(100, Math.round((S.tideMeters / 3.8) * 100))}%;"></div></div>
            <span class="ds-mono ${tideCleared ? 'ds-emerald' : 'ds-gold'}" style="font-size:11.5px;">${S.tideMeters.toFixed(2)}m</span>
          </div>
        </div>

        <div class="ds-hud-right">
          <button type="button" onclick="window.UI.toggleHudRecede()" class="ds-btn ds-btn-sm ${uiLocal.hudReceded ? 'ds-btn-cyan' : ''}" title="切换纯净视野 (H)">视野 [H]</button>
          <button type="button" onclick="window.UI.openDossier()" class="ds-btn ds-btn-sm ds-btn-gold">卷宗·背囊 (${S.docs.length})</button>
          <button type="button" onclick="window.UI.togglePace()" class="ds-btn ds-btn-sm">${!global.AudioEngine || global.AudioEngine.paceEnabled ? '逐段' : '全显'}</button>
          <button type="button" onclick="window.UI.toggleAudio()" class="ds-btn ds-btn-sm">${global.AudioEngine && global.AudioEngine.sfxEnabled ? '♪ 开' : '静音'}</button>
        </div>
      </header>

      <main class="ds-stage-viewport ${uiLocal.hudReceded ? 'hud-receded' : ''}">
        <!-- Three.js 30° 等轴正交剖面 + 圆柱体占位实时视口（支持 WASD 走位与点击地面移动） -->
        <div id="diorama-webgl-wrap" class="ds-webgl-canvas-wrap"></div>
        <div id="diorama-3d-labels" class="ds-3d-labels"></div>

        <!-- 左上角浮层：考场分区、潮位礁线时钟与四步闭环核查 -->
        <aside class="ds-monolith ds-hud-tl">
          <div class="ds-tl-head">
            <div style="display:flex;align-items:center;gap:7px;">
              <span class="ds-zone-pill ds-mono">${esc(spec.code)}</span>
              <strong class="ds-zone-name">${esc(eng.getRoomName(S.room))}</strong>
            </div>
            <button type="button" onclick="window.UI.openHistory()" class="ds-btn ds-btn-sm">日志</button>
          </div>

          <div class="ds-clock-grid">
            <div class="ds-clock-cell">
              <span class="ds-clock-k">腕表计时</span>
              <strong class="ds-clock-v ds-gold">${esc(eng.formatWatchTime().replace(/^(保护期|船坞计时)\s*/, ''))}</strong>
            </div>
            <div class="ds-clock-cell">
              <span class="ds-clock-k">潮位 / 3.2m礁</span>
              <strong class="ds-clock-v ${tideCleared ? 'ds-emerald' : 'ds-cyan'}">${S.tideMeters.toFixed(2)}m ${tideCleared ? '▲' : '▼'}</strong>
            </div>
            <div class="ds-clock-cell">
              <span class="ds-clock-k">当前轮次</span>
              <strong class="ds-clock-v ds-crimson">${S.round === 0 ? '保护期' : `第 ${S.round}/3 轮`}</strong>
            </div>
          </div>

          <div class="ds-obj-grid">
            <div class="ds-obj-chip ${c1 ? 'done' : (S.npcs.fang.parasitized ? 'fail' : '')}">
              <span>① 内部隐患</span><b>${c1 ? '方锐已救净' : (S.npcs.fang.parasitized ? '腕伤潜伏中' : '04:20前可拦')}</b>
            </div>
            <div class="ds-obj-chip ${c2 ? 'done' : (S.wb.pumpStarted ? 'fail' : '')}">
              <span>② 泵房震源</span><b>${c2 ? '铜栓已拔断' : '待拔除铜栓'}</b>
            </div>
            <div class="ds-obj-chip ${c3 ? 'done' : ''}">
              <span>③ 救生快艇</span><b>${c3 ? '油管已封牢' : '输油管待补'}</b>
            </div>
            <div class="ds-obj-chip ${c4 ? 'done' : ''}">
              <span>④ 20秒外闸</span><b>${c4 ? '80kg滑轮就绪' : '需活人/配重'}</b>
            </div>
          </div>
        </aside>

        <!-- 右上角浮层：六区微缩拓扑雷达 + 小队实时体征条 -->
        <aside class="ds-monolith ds-hud-tr">
          <div class="ds-tr-head">
            <span class="ds-mono ds-gold">BLACKWATER MAP</span>
            <span class="ds-badge ${eng.isMiracleReady() ? 'emerald' : 'cyan'}">${eng.isMiracleReady() ? '零牺牲就绪' : '点击切区'}</span>
          </div>
          <div class="ds-minimap-box">
            ${renderMinimapSvg(S)}
          </div>
          <div class="ds-squad-strip">
            ${Object.values(S.npcs).map(n => {
              const pSrc = resolvePortrait(n.id, n.alive ? n.emotion : 'injured');
              const loc = DATA().ROOMS[n.room]?.short || n.room;
              return `
              <div class="ds-sq-row ${n.alive ? '' : 'dead'}" onclick="${n.alive ? `window.UI.talkNpc('${n.id}')` : ''}" title="${n.alive ? '点击联络交谈' : '已阵亡'}">
                ${pSrc ? `<img src="${pSrc}" onerror="this.style.display='none'" alt="" class="ds-sq-ava" />` : `<div class="ds-sq-ava" style="display:flex;align-items:center;justify-content:center;font-weight:700;color:var(--ds-gold);">${esc(n.name[0])}</div>`}
                <div style="flex:1;min-width:0;display:flex;justify-content:space-between;align-items:center;">
                  <strong>${esc(n.name)}</strong>
                  <span class="ds-mono ${n.alive ? 'ds-cyan' : 'ds-crimson'}" style="font-size:10px;">${n.alive ? loc : '阵亡'}</span>
                </div>
              </div>`;
            }).join('')}
          </div>
        </aside>

        <!-- 左下角浮层：CRT 无线电与分幕叙事面板 -->
        <section class="ds-monolith ds-hud-bl ${uiLocal.logExpanded || hasChoices ? 'is-expanded' : ''} ${hasChoices || hasMoreBeats ? 'has-choices' : ''}">
          <div class="ds-radio-head">
            <span class="ds-radio-title"><span class="ds-radio-led"></span>◈ ${esc(S.sceneTitle || '船坞实景行动记录')}</span>
            <div style="display:flex;gap:5px;">
              ${S.round >= 1 && !S.roundDone[1] ? `<button type="button" onclick="window.UI.openRound1Modal()" class="ds-btn ds-btn-sm ds-btn-cyan">答第一轮</button>` : ''}
              <button type="button" onclick="window.UI.toggleLogExpand()" class="ds-btn ds-btn-sm">${uiLocal.logExpanded ? '收窄' : '展开'}</button>
            </div>
          </div>

          <div class="ds-speaker-bar">
            ${activeSpeakerPortrait ? `<img src="${activeSpeakerPortrait}" onerror="this.style.display='none'" alt="" class="ds-speaker-ava" />` : ''}
            <div style="flex:1;min-width:0;">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong class="ds-serif" style="font-size:12.5px;">${esc(activeSpeakerName)}</strong>
                <span class="ds-mono ds-muted" style="font-size:10px;">${visibleItems.length}/${totalSceneItems}</span>
              </div>
              <div class="ds-muted" style="font-size:10.5px;">支持 WASD 自由走位、点击地面移动、靠近圆柱体按 [F] 或直接点击标签交互</div>
            </div>
          </div>

          <div id="story-feed" ${hasMoreBeats ? 'onclick="window.UI.nextBeat()"' : ''} class="ds-feed ds-scroll ${hasMoreBeats ? 'clickable' : ''}">
            ${visibleItems.map(item => renderFeedEntry(item)).join('')}
          </div>

          ${hasMoreBeats || hasChoices ? `
          <div class="ds-radio-foot">
            ${hasMoreBeats
              ? `<div style="display:flex;gap:6px;">
                  <button type="button" onclick="window.UI.nextBeat()" class="ds-btn ds-btn-gold" style="flex:1;justify-content:space-between;">
                    <span>继续推进叙事 [Space]</span>
                    <span class="ds-mono">余 ${remainingBeats} 段 ▾</span>
                  </button>
                  <button type="button" onclick="window.UI.revealAll()" class="ds-btn">全显</button>
                </div>`
              : S.pendingChoices.map(c => `
                  <button type="button" onclick="window.UI.dispatchStory('${esc(c.action)}')" class="ds-choice-btn">▸ ${esc(c.label)}</button>
                `).join('')}
          </div>` : ''}
        </section>

        <!-- 右下角浮层：近距 [F] 圆柱交互提示 + 快捷按钮 + 四槽战术装备栏 -->
        <section class="ds-hud-bc">
          <div class="ds-prompts-row">
            <button id="diorama-near-prompt" type="button" class="ds-interact-pill" style="display:none;"></button>
            ${wbId ? `<button type="button" onclick="window.UI.openWorkbench('${wbId}')" class="ds-interact-pill"><span class="ds-keycap">E</span>${esc(WBS()[wbId].title.split('·')[1] || '现场机关台')}</button>` : ''}
            <button type="button" onclick="window.UI.searchRoom()" class="ds-interact-pill cyan"><span class="ds-keycap cyan">Q</span>勘查本区</button>
            <button type="button" onclick="window.UI.waitTide()" class="ds-interact-pill"><span class="ds-keycap">T</span>${S.phase === 'protect' ? '警戒+70s' : '候潮+12m'}</button>
            ${S.flags.act2_resolved && tideCleared ? `<button type="button" onclick="window.UI.launchEscape()" class="ds-interact-pill crimson">🚤 满潮冲海</button>` : ''}
          </div>
          ${renderHotbar(S)}
        </section>

        ${S.toast ? `<div class="ds-toast"><span>${esc(S.toast)}</span><button type="button" onclick="window.UI.clearToast()" class="ds-btn ds-btn-sm">✕</button></div>` : ''}
      </main>

      ${S.activeCrisis ? renderCrisisOverlay(S) : ''}
      ${S.modal ? renderModal(S) : ''}
    </div>`;
  }

  function renderMinimapSvg(S) {
    const rooms = DATA().ROOMS;
    const edges = [
      ['pier_east', 'pump_room'],
      ['pier_east', 'drydock_3'],
      ['pier_east', 'corridor_bridge'],
      ['pump_room', 'corridor_bridge'],
      ['corridor_bridge', 'infirmary'],
      ['corridor_bridge', 'drydock_3'],
      ['corridor_bridge', 'sluice_tower'],
      ['infirmary', 'sluice_tower'],
      ['drydock_3', 'sluice_tower']
    ];
    return `
    <svg viewBox="0 0 100 100" class="ds-minimap-svg">
      ${edges.map(([a, b]) => {
        const ra = rooms[a], rb = rooms[b];
        return `<line x1="${ra.x}" y1="${ra.y}" x2="${rb.x}" y2="${rb.y}" stroke="rgba(111,216,234,0.28)" stroke-width="0.9" />`;
      }).join('')}
      ${Object.values(rooms).map(r => {
        const isHere = S.room === r.id;
        const isNeighbor = rooms[S.room]?.neighbors.includes(r.id);
        const fill = isHere ? '#c83737' : (isNeighbor ? '#15232d' : '#0b0e14');
        const stroke = isHere ? '#d6b274' : (isNeighbor ? '#6fd8ea' : 'rgba(226,212,188,0.22)');
        return `
        <g class="ds-map-node" onclick="window.UI.moveTo('${r.id}')">
          <rect x="${r.x - 14}" y="${r.y - 5.8}" width="28" height="11.6" rx="1" fill="${fill}" stroke="${stroke}" stroke-width="${isHere ? '1.1' : '0.65'}" />
          <text x="${r.x}" y="${r.y + 1.5}" text-anchor="middle" fill="${isHere ? '#fff' : '#d8e4ec'}" font-size="3.6" font-weight="${isHere ? '700' : '500'}">${esc(r.short)}</text>
        </g>`;
      }).join('')}
    </svg>`;
  }

  function renderHotbar(S) {
    const items = DATA().ITEMS;
    const bagPreview = S.bag.slice(0, 4);
    const slots = [];
    for (let i = 0; i < 4; i++) {
      const id = bagPreview[i];
      const it = id ? items[id] : null;
      const isHeal = id === 'med_spray';
      slots.push(`
        <button type="button" class="ds-slot" ${it ? (isHeal ? `onclick="window.UI.useConsumable('med_spray')"` : `onclick="window.UI.openDossier()"`) : 'disabled'} title="${esc(it ? it.desc : '空装备槽')}">
          <div class="ds-slot-top"><span>[${i + 1}]</span><span>${isHeal ? '可用' : (it ? '随身' : '--')}</span></div>
          <div class="ds-slot-name">${esc(it ? it.name : '空槽位')}</div>
          <div class="ds-slot-bar" style="--slot-accent:${isHeal ? '#58c4a6' : (it ? '#d6b274' : 'rgba(255,255,255,0.1)')};"></div>
        </button>
      `);
    }
    slots.push(`
      <button type="button" class="ds-slot" onclick="window.UI.openDossier()" title="打开原件档案夹与完整背囊 [B]">
        <div class="ds-slot-top"><span>[B]</span><span class="ds-gold">${S.docs.length}卷</span></div>
        <div class="ds-slot-name">原件与背囊 (${S.bag.length}/${S.bagCap})</div>
        <div class="ds-slot-bar" style="--slot-accent:#6fd8ea;"></div>
      </button>
    `);
    return `<div class="ds-monolith ds-hotbar">${slots.join('')}</div>`;
  }

  function renderFeedEntry(item) {
    if (item.type === 'broadcast') {
      return `<div class="ds-entry broadcast"><div class="ds-mono ds-gold" style="font-size:10px;margin-bottom:2px;">[${esc(item.time)}] TERMINAL BROADCAST</div>${esc(item.text)}</div>`;
    }
    if (item.type === 'dialog') {
      return `<div class="ds-entry dialog"><div style="display:flex;justify-content:space-between;font-size:11px;margin-bottom:2px;"><strong class="ds-cyan">${esc(item.speaker || '')}</strong><span class="ds-mono ds-muted">${esc(item.time)}</span></div>${esc(item.text)}</div>`;
    }
    if (item.type === 'danger') {
      return `<div class="ds-entry danger"><span class="ds-mono">[${esc(item.time)}]</span> ${esc(item.text)}</div>`;
    }
    if (item.type === 'evidence') {
      return `<div class="ds-entry evidence"><span class="ds-mono">[${esc(item.time)}]</span> ${esc(item.text)}</div>`;
    }
    return `<div class="ds-entry"><span class="ds-mono ds-muted">[${esc(item.time)}]</span> ${esc(item.text)}</div>`;
  }

  function renderCrisisOverlay(S) {
    const c = S.activeCrisis;
    if (!c) return '';
    const cutinSrc = resolveCutinImg(c.id);
    const circum = 201.06;
    const ratio = Math.max(0, Math.min(1, c.secondsLeft / (c.maxSeconds || 10)));
    const dashOffset = ((1 - ratio) * circum).toFixed(1);

    return `
    <div class="ds-overlay is-crisis">
      <div class="ds-cutin-banner">
        ${cutinSrc ? `<div class="ds-cutin-art"><img src="${cutinSrc}" onerror="this.parentElement.style.display='none'" alt="" /></div>` : ''}
        <div class="ds-cutin-label">
          <span class="ds-mono ds-crimson" style="font-size:10.5px;letter-spacing:0.16em;">⚡ CRITICAL REACTION WINDOW</span>
          <strong class="ds-serif" style="font-size:18px;margin-top:2px;">${esc(c.title)}</strong>
        </div>
      </div>

      <div class="ds-crisis-card">
        <div class="ds-crisis-top">
          <div class="ds-ring-wrap">
            <svg viewBox="0 0 74 74" class="ds-ring-svg">
              <circle cx="37" cy="37" r="32" class="ds-ring-bg" />
              <circle cx="37" cy="37" r="32" class="ds-ring-fg" stroke-dasharray="${circum}" stroke-dashoffset="${dashOffset}" />
            </svg>
            <div class="ds-ring-sec">${c.secondsLeft}s</div>
          </div>
          <p style="margin:0;font-size:13px;line-height:1.65;color:var(--ds-text-sec);">${esc(c.desc)}</p>
        </div>

        <div style="display:flex;flex-direction:column;gap:8px;">
          ${c.options.map(opt => `
            <button type="button" ${opt.enabled ? `onclick="window.UI.resolveCrisis('${opt.id}')"` : 'disabled'} class="ds-choice-btn" style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
              <div>
                <div>${esc(opt.label)}</div>
                ${opt.reason ? `<div class="ds-muted" style="margin-top:2px;">${esc(opt.reason)}</div>` : ''}
              </div>
              <span class="ds-badge crimson">${esc(opt.badge || '')}</span>
            </button>
          `).join('')}
        </div>
      </div>
    </div>`;
  }

  function renderModal(S) {
    const m = S.modal;
    if (!m) return '';

    if (m.type === 'dossier') {
      const items = DATA().ITEMS;
      const docs = DOCS();
      const drops = S.roomDrops[S.room] || [];
      return `
      <div class="ds-overlay" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="ds-monolith ds-modal-card ds-scroll">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <div>
              <div class="ds-mono ds-gold" style="font-size:10px;letter-spacing:0.15em;">TACTICAL DOSSIER &amp; INVENTORY</div>
              <h3 class="ds-serif" style="font-size:18px;">零高亮水文/检疫原件夹与战术背囊</h3>
            </div>
            <button type="button" onclick="window.UI.closeModal()" class="ds-btn ds-btn-sm">关闭 ✕</button>
          </div>

          <div class="ds-mono ds-cyan" style="font-size:11px;font-weight:700;">📜 已搜获原件档案：</div>
          <div style="display:flex;flex-direction:column;gap:6px;">
            ${S.docs.length === 0
              ? '<div class="ds-muted">尚未搜获船坞水文/医疗原件（可在干船坞、医务室、海闸高台勘查）</div>'
              : S.docs.map(docId => `<button type="button" onclick="window.UI.openDoc('${docId}')" class="ds-choice-btn" style="display:flex;justify-content:space-between;"><span>📜 ${esc(docs[docId].title)}</span><span class="ds-mono ds-gold">翻验 →</span></button>`).join('')}
          </div>

          ${S.evidence.length ? `
          <div class="ds-mono ds-emerald" style="font-size:11px;font-weight:700;margin-top:4px;">◈ 关键物证与奇物（不占格）：</div>
          <div style="display:flex;flex-wrap:wrap;gap:6px;">
            ${S.evidence.map(id => `<span class="ds-badge emerald" title="${esc(items[id]?.desc || '')}">${esc(items[id]?.name || id)}</span>`).join('')}
          </div>` : ''}

          <div class="ds-mono ds-gold" style="font-size:11px;font-weight:700;margin-top:4px;">🎒 随身战术背囊 (${S.bag.length}/${S.bagCap})：</div>
          <div style="display:flex;flex-wrap:wrap;gap:6px;">
            ${S.bag.length === 0 ? '<span class="ds-muted">空</span>' : S.bag.map(id => `
              <span class="ds-btn ds-btn-sm" title="${esc(items[id]?.desc || '')}">
                ${esc(items[id]?.name || id)}
                <button type="button" onclick="window.UI.dropItem('${id}')" style="background:none;border:none;color:var(--ds-crimson-bright);padding:0 3px;">×</button>
              </span>
            `).join('')}
          </div>

          ${drops.length ? `
          <div class="ds-mono ds-muted" style="font-size:11px;margin-top:4px;">本区地面暂放物资：</div>
          <div style="display:flex;flex-wrap:wrap;gap:6px;">
            ${drops.map(id => `<button type="button" onclick="window.UI.pickupDrop('${id}')" class="ds-btn ds-btn-sm ds-btn-cyan">+ 拾回 ${esc(items[id]?.name || id)}</button>`).join('')}
          </div>` : ''}
        </div>
      </div>`;
    }

    if (m.type === 'doc') {
      const d = DOCS()[m.id];
      if (!d) return '';
      const pageIdx = m.pageIdx || 0;
      const page = d.pages[pageIdx] || d.pages[0];
      const locked = page.hiddenUntilFlag && !S.flags[page.hiddenUntilFlag];

      return `
      <div class="ds-overlay" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="ds-monolith ds-modal-card ds-scroll">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;">
            <div>
              <div class="ds-mono ds-gold" style="font-size:10px;letter-spacing:0.16em;">ORIGINAL DOCUMENT INSPECTOR</div>
              <h3 class="ds-serif" style="font-size:18px;">${esc(d.title)}</h3>
              <div class="ds-muted">${esc(d.subtitle)}</div>
            </div>
            <div style="display:flex;gap:6px;">
              <button type="button" onclick="window.UI.openDossier()" class="ds-btn ds-btn-sm">← 卷宗夹</button>
              <button type="button" onclick="window.UI.closeModal()" class="ds-btn ds-btn-sm">✕</button>
            </div>
          </div>

          <div style="display:flex;flex-wrap:wrap;gap:6px;">
            ${d.pages.map((p, idx) => `
              <button type="button" onclick="window.UI.setDocPage(${idx})" class="ds-btn ds-btn-sm ${idx === pageIdx ? 'ds-btn-gold' : ''}">${esc(p.label)}</button>
            `).join('')}
          </div>

          <div class="ds-paper">
            ${locked
              ? `<p class="ds-gold">🔒 ${esc(page.lockedHint)}</p>`
              : page.body.map(line => `<p>${esc(line)}</p>`).join('')}
          </div>

          ${d.inspectActions && d.inspectActions.length ? `
          <div style="display:flex;flex-wrap:wrap;gap:8px;">
            ${d.inspectActions.map(ia => `
              <button type="button" onclick="window.UI.runDocAction('${ia.action}')" class="ds-btn ds-btn-gold">🔎 ${esc(ia.label)}</button>
            `).join('')}
          </div>` : ''}
        </div>
      </div>`;
    }

    if (m.type === 'wb') {
      const wb = WBS()[m.id];
      if (!wb) return '';
      const partId = m.partId || wb.parts[0].id;
      const part = wb.parts.find(x => x.id === partId) || wb.parts[0];
      const actions = getWorkbenchPartActions(S, wb.id, part.id);

      return `
      <div class="ds-overlay" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="ds-monolith ds-modal-card ds-scroll">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;">
            <div>
              <div class="ds-mono ds-cyan" style="font-size:10px;letter-spacing:0.16em;">PHYSICAL WORKBENCH // 零空气墙现场机关拆解</div>
              <h3 class="ds-serif" style="font-size:18px;">${esc(wb.title)}</h3>
              <div class="ds-muted">${esc(wb.subtitle)}</div>
            </div>
            <button type="button" onclick="window.UI.closeModal()" class="ds-btn ds-btn-sm">收起 ✕</button>
          </div>

          <div style="display:flex;flex-wrap:wrap;gap:6px;">
            ${wb.parts.map(p => `
              <button type="button" onclick="window.UI.setWbPart('${p.id}')" class="ds-btn ds-btn-sm ${p.id === part.id ? 'ds-btn-gold' : ''}">${esc(p.name)}</button>
            `).join('')}
          </div>

          <div class="ds-paper"><p>${esc(part.desc)}</p></div>

          <div style="display:flex;flex-direction:column;gap:7px;">
            ${actions.map(a => `
              <button type="button" onclick="window.UI.execWb('${wb.id}', '${part.id}', '${a.id}')" class="ds-choice-btn ${a.danger ? 'danger' : ''}">▸ ${esc(a.label)}</button>
            `).join('')}
          </div>
        </div>
      </div>`;
    }

    if (m.type === 'r1_answer') {
      return `
      <div class="ds-overlay" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="ds-monolith ds-modal-card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <h3 class="ds-serif" style="font-size:18px;">第一轮考题：船坞黑水与船员失踪的真正源头</h3>
            <button type="button" onclick="window.UI.closeModal()" class="ds-btn ds-btn-sm">取消</button>
          </div>
          <div style="display:flex;flex-direction:column;gap:8px;">
            <button type="button" onclick="window.UI.submitR1('oil_toxin')" class="ds-choice-btn">▸ 远洋油轮重油泄漏引发的有毒硫化氢毒雾</button>
            <button type="button" onclick="window.UI.submitR1('deep_leviathan')" class="ds-choice-btn">▸ 潜伏于三号干船坞水下的深海巨型触手海怪</button>
            <button type="button" onclick="window.UI.submitR1('parasite_filament')" class="ds-choice-btn">▸ 深海血管拟态黑丝共生体（经开放伤口侵入静脉潜伏，惧火畏震）</button>
          </div>
        </div>
      </div>`;
    }

    if (m.type === 'history') {
      return `
      <div class="ds-overlay" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="ds-monolith ds-modal-card ds-scroll">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <h3 class="ds-serif" style="font-size:18px;">📜 船坞行动完整日志</h3>
            <button type="button" onclick="window.UI.closeModal()" class="ds-btn ds-btn-sm">关闭 ✕</button>
          </div>
          <div class="ds-feed ds-scroll" style="max-height:60vh;">
            ${S.history.map(item => renderFeedEntry(item)).join('')}
          </div>
        </div>
      </div>`;
    }

    return '';
  }

  function getWorkbenchPartActions(S, wbId, partId) {
    if (wbId === 'wb_pump_station') {
      if (partId === 'filter_mesh') {
        return [
          { id: 'burn_sample', label: '🔥 以高温明火（打火机/喷灯/雷击木剑）灼烧滤网黑丝取样' },
          { id: 'poke_bare', label: '🗡 用短刃或手指直接挑开粘稠黑丝查看', danger: true }
        ];
      }
      return [
        { id: 'pull_fuse', label: '🔧 用【万伏绝缘拔栓钳】彻底拔除三相主铜保险栓（物理断绝水泵震源！）' },
        { id: 'start_pump_trap', label: '⚠️ 合下总闸启动大功率排干抽水泵排空船坞', danger: true }
      ];
    }

    if (wbId === 'wb_lifeboat') {
      if (partId === 'fuel_hose') {
        return [
          { id: 'seal_hose', label: S.wb.hoseRepaired ? '✓ 高压输油软管已用耐油氟胶带与钢箍彻底封牢' : '🛠 用【耐油氟胶密封带与喉箍】协同陈默缠死输油管割口' }
        ];
      }
      if (partId === 'engine_preheat') {
        return [
          { id: 'preheat_on', label: S.wb.enginePreheated ? '✓ 柴油机低压电热塞已预热待命' : '⚡ 接通驾驶台电热塞提前预热救生艇引擎' }
        ];
      }
      return [
        { id: 'tie_stern_slipknot', label: S.wb.slipknotTiedToBoat ? '✓ 高台 80kg 锚链活结副索已牢牢系在船尾绞桩' : '🪢 将高台垂下的 35 米芳纶活结副索系紧在船尾绞桩上' }
      ];
    }

    if (wbId === 'wb_sluice_rig') {
      if (partId === 'anchor_weight') {
        return [
          { id: 'team_stage_anchor', label: S.wb.anchorStaged ? '✓ 80.4kg 船用锚链已由三人协力挪至吊耳正下方' : '🤝 趁涨潮前安全窗召集周衡、陈默三人合力将 80kg 锚链拖至阀台下方' },
          { id: 'solo_lift', label: '💪 尝试单人硬抱起 80.4 公斤生锈锚链', danger: true }
        ];
      }
      return [
        { id: 'rig_pulley', label: S.wb.pulleyRigged ? '✓ T009 碳纤维滑轮与 80kg 悬吊活结已架妥（记得回船尾系副索！）' : '⚙️ 架设【T009 碳纤维索降滑轮】将 80kg 锚链悬吊于手动升降阀正上方并抛下活结索' }
      ];
    }

    return [
      { id: 'fortify_corridor', label: S.wb.corridorFortified ? '✓ 廊桥防爆铁门已预置高温阻截槽' : '🔥 用焊炬/火源炙烤廊桥防爆门底槽并加固重型门闩' }
    ];
  }

  function renderSpaceHall(S) {
    const st = S.settlement;
    const isMiracle = st.worldline === 'old_squad_survives';
    const ed = S.hallEdition || 'numinous';
    const items = DATA().SPACE_SHOP_ITEMS;

    return `
    <div class="ds-root">
      <header class="ds-hud-bar">
        <div class="ds-hud-left">
          <span class="ds-dot"></span>
          <strong class="ds-serif">深红漩涡大厅 · 第二场清算完毕</strong>
          <span class="ds-badge cyan">C级查看权限已解锁</span>
        </div>
        <div class="ds-hud-right">
          <button type="button" onclick="window.UI.setHallEdition('judgment')" class="ds-btn ds-btn-sm ${ed === 'judgment' ? 'ds-btn-gold' : ''}">A 即梦</button>
          <button type="button" onclick="window.UI.setHallEdition('numinous')" class="ds-btn ds-btn-sm ${ed === 'numinous' ? 'ds-btn-gold' : ''}">B MJ</button>
          <button type="button" onclick="window.UI.restartExam()" class="ds-btn ds-btn-sm">${isMiracle ? '重开体验独活线' : '挑战救下老队隐藏线'}</button>
        </div>
      </header>

      <div class="ds-page-scroll ds-scroll">
        <img src="${resolveHallImg(ed)}" onerror="this.style.display='none'" alt="" class="ds-page-bg" style="opacity:0.48;" />
        <div class="ds-page-scrim"></div>

        <div class="ds-space-grid">
          <div style="display:flex;flex-direction:column;gap:14px;">
            <div class="ds-monolith" style="padding:20px;">
              <div class="ds-mono ds-crimson" style="font-size:10px;letter-spacing:0.16em;">CRIMSON VORTEX SETTLEMENT</div>
              <h2 class="ds-serif" style="font-size:21px;margin:4px 0 6px;">${esc(st.rank)}</h2>
              <p class="ds-muted" style="line-height:1.6;">${esc(st.rankDesc)}</p>

              <div style="margin-top:12px;padding-top:10px;border-top:1px solid var(--ds-border-subtle);display:grid;grid-template-columns:1fr auto;row-gap:6px;font-size:12.5px;">
                <span>三轮考核基础分</span><b class="ds-mono">+${st.base}</b>
                <span>侦察、机关与破局贡献</span><b class="ds-mono ds-emerald">+${st.bonus}</b>
                <span>首考结余带入</span><b class="ds-mono">+${st.carry}</b>
                <span>强制基础扣费</span><b class="ds-mono ds-crimson">-${st.fee}</b>
                <span>躯体修复清算</span><b class="ds-mono ds-crimson">-${st.repair}</b>
                <div style="grid-column:1/-1;margin-top:6px;padding-top:8px;border-top:1px solid var(--ds-border-gold);display:flex;justify-content:space-between;align-items:center;">
                  <span>当前可用积分</span>
                  <strong class="ds-mono ds-gold" style="font-size:22px;">${S.points} 分</strong>
                </div>
              </div>
            </div>

            <div class="ds-monolith" style="padding:20px;display:flex;flex-direction:column;gap:8px;">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong class="ds-serif">72 小时休整 · 守御立誓与下场部署</strong>
                <span class="ds-badge">AP ${S.restAP}/4</span>
              </div>
              ${S.spaceNote ? `<div class="ds-paper"><p>${esc(S.spaceNote)}</p></div>` : ''}

              <button type="button" onclick="window.UI.takeVow()" ${S.flags.vow_taken ? 'disabled' : ''} class="ds-choice-btn">
                ${S.flags.vow_taken ? '✓ 已立誓【古典不杀守御剑道】（WIL +2）' : '⚔️ 擦净缺口旧剑黑血 · 立下《列子·宵练》“不杀守御剑道”之誓'}
              </button>
              <button type="button" onclick="window.UI.spaceRest('doors')" ${S.restAP <= 0 ? 'disabled' : ''} class="ds-choice-btn">🚪 查看半圆弧廊周衡与陈默的房门 (-1 AP)</button>
              <button type="button" onclick="window.UI.spaceRest('practice')" ${S.restAP <= 0 ? 'disabled' : ''} class="ds-choice-btn">🧘 训练室演练守御剑幕与收剑步法 (-1 AP)</button>
              <button type="button" onclick="window.UI.spaceRest('arrival')" ${S.restAP <= 0 ? 'disabled' : ''} class="ds-choice-btn">✨ 见证五道白光降临（严辞、陆烬、许檀入驻）(-1 AP)</button>

              <button type="button" onclick="window.UI.enterExam3()" class="ds-cta-chamfer" style="margin-top:4px;text-align:center;">
                🚄 携本场世界线与剑修构筑 · 直入第三场《坠星列车》→
              </button>
              <button type="button" onclick="window.UI.syncAndEnterMainHall()" class="ds-btn ds-btn-cyan" style="padding:10px;justify-content:center;">
                🌀 同步剑修构筑至深红漩涡主终端 (2.5D 零号回廊) →
              </button>
            </div>
          </div>

          <div class="ds-monolith" style="padding:20px;display:flex;flex-direction:column;gap:10px;">
            <div>
              <div class="ds-mono ds-cyan" style="font-size:10px;letter-spacing:0.16em;">CRIMSON VORTEX EXCHANGE</div>
              <h3 class="ds-serif" style="font-size:18px;margin-top:3px;">深红旋涡兑换光幕（守御剑修成型期）</h3>
              <p class="ds-muted">此处兑出的《宵练剑意 (C001)》《闭以金关·画地界 (C005)》可直接带入《坠星列车》与主终端！</p>
            </div>

            <div class="ds-shop-grid">
              ${items.map(it => {
                const owned = S.shopOwned.includes(it.id);
                const canBuy = !owned && S.points >= it.price;
                return `
                <div class="ds-monolith ds-shop-card ${owned ? 'owned' : ''}">
                  <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;">
                    <div>
                      <span class="ds-badge ${it.tier === 'C' ? 'cyan' : ''}">${it.tier}级</span>
                      <strong style="margin-left:4px;">${esc(it.name)}</strong>
                    </div>
                    <span class="ds-mono ds-gold">${it.price}分</span>
                  </div>
                  <div class="ds-muted" style="line-height:1.5;">${esc(it.desc)}</div>
                  <div style="display:flex;justify-content:space-between;align-items:center;">
                    <span class="ds-mono ds-muted">${esc(it.cat)} · ${it.id}</span>
                    ${owned
                      ? '<span class="ds-mono ds-emerald">✓ 已纳入构筑</span>'
                      : `<button type="button" onclick="window.UI.buySpaceItem('${it.id}')" ${canBuy ? '' : 'disabled'} class="ds-btn ds-btn-sm ds-btn-crimson">兑换</button>`}
                  </div>
                </div>`;
              }).join('')}
            </div>
          </div>
        </div>
      </div>
    </div>`;
  }

  function renderGameOver(S) {
    return `
    <div class="ds-root" style="align-items:center;justify-content:center;padding:24px;">
      <div class="ds-monolith" style="max-width:540px;padding:28px;text-align:center;">
        <div class="ds-mono ds-crimson" style="font-size:11px;letter-spacing:0.18em;">CANDIDATE TERMINATED</div>
        <h2 class="ds-serif" style="font-size:24px;margin:8px 0 12px;">考生 CN-09471 已葬身黑潮</h2>
        <p class="ds-muted" style="font-size:13px;line-height:1.72;margin-bottom:20px;">${esc(S.gameOverReason || '冰冷粘稠的黑色潮水吞没了三号干船坞。')}</p>
        <div style="display:flex;justify-content:center;gap:10px;">
          <button type="button" onclick="window.UI.restartExam()" class="ds-cta-chamfer">重新挑战《黑水船坞》</button>
          <a href="../index.html" class="ds-btn">返回主终端</a>
        </div>
      </div>
    </div>`;
  }

  global.UI = {
    render,
    execStageAct(act) {
      if (E().hasUnrevealedBeats()) E().revealAllBeats();
      if (act === 'search') global.EXAM2_STORY.searchCurrentRoom();
      else if (act === 'intercept_fang') global.EXAM2_STORY.interceptFangEarly();
      else if (act === 'trigger_act2') global.EXAM2_STORY.triggerAct2TurningPoint();
      else if (act === 'launch_escape') global.EXAM2_STORY.triggerRound3LaunchReady();
      else if (act.startsWith('move:')) global.EXAM2_STORY.moveToRoom(act.slice(5));
      else if (act.startsWith('wb:')) this.openWorkbench(act.slice(3));
      else if (act.startsWith('talk:')) global.EXAM2_STORY.talkToNpc(act.slice(5));
    },
    toggleHudRecede() {
      uiLocal.hudReceded = !uiLocal.hudReceded;
      render();
    },
    toggleLogExpand() {
      uiLocal.logExpanded = !uiLocal.logExpanded;
      render();
    },
    openDossier() {
      SRef().modal = { type: 'dossier' };
      render();
    },
    chooseLoadout(modeId) { E().applyLoadoutAndStart(modeId); },
    buySupply(supplyId) { E().buyPreExamSupply(supplyId); },
    nextBeat() { E().advanceBeat(); },
    revealAll() { E().revealAllBeats(); },
    dispatchStory(act) { global.EXAM2_STORY.dispatch(act); },
    moveTo(roomId) { global.EXAM2_STORY.moveToRoom(roomId); },
    searchRoom() { global.EXAM2_STORY.searchCurrentRoom(); },
    talkNpc(npcId) { global.EXAM2_STORY.talkToNpc(npcId); },
    interceptFang() { global.EXAM2_STORY.interceptFangEarly(); },
    waitTide() { global.EXAM2_STORY.waitTideStep(); },
    triggerAct2() { global.EXAM2_STORY.triggerAct2TurningPoint(); },
    launchEscape() { global.EXAM2_STORY.triggerRound3LaunchReady(); },
    resolveCrisis(optId) { E().resolveCrisis(optId); },
    openDoc(docId) {
      SRef().modal = { type: 'doc', id: docId, pageIdx: 0 };
      if (global.AudioEngine) global.AudioEngine.playSfx('paper_flip');
      render();
    },
    setDocPage(idx) {
      if (SRef().modal && SRef().modal.type === 'doc') {
        SRef().modal.pageIdx = idx;
        render();
      }
    },
    runDocAction(act) { E().runDocAction(act); },
    openWorkbench(wbId) {
      const wb = WBS()[wbId];
      if (!wb) return;
      SRef().modal = { type: 'wb', id: wbId, partId: wb.parts[0].id };
      render();
    },
    setWbPart(partId) {
      if (SRef().modal && SRef().modal.type === 'wb') {
        SRef().modal.partId = partId;
        render();
      }
    },
    execWb(wbId, partId, actionId) {
      SRef().modal = null;
      E().runWorkbenchAction(wbId, partId, actionId);
    },
    openRound1Modal() {
      SRef().modal = { type: 'r1_answer' };
      render();
    },
    submitR1(key) { global.EXAM2_STORY.submitRound1Answer(key); },
    openHistory() {
      SRef().modal = { type: 'history' };
      render();
    },
    closeModal() {
      SRef().modal = null;
      render();
    },
    clearToast() {
      SRef().toast = null;
      render();
    },
    dropItem(id) {
      E().removeItem(id, true);
      E().emit();
    },
    pickupDrop(id) { E().pickupRoomDrop(id); },
    useConsumable(id) { E().useConsumable(id); },
    togglePace() {
      if (global.AudioEngine) {
        const next = !global.AudioEngine.paceEnabled;
        global.AudioEngine.setPref('pace', next);
        if (!next) E().revealAllBeats();
        else render();
      }
    },
    toggleAudio() {
      if (global.AudioEngine) {
        global.AudioEngine.unlock();
        global.AudioEngine.setPref('audio', !global.AudioEngine.sfxEnabled);
        render();
      }
    },
    takeVow() { E().takeSwordVow(); },
    buySpaceItem(id) { E().buySpaceItem(id); },
    spaceRest(act) { E().spaceRestAction(act); },
    setHallEdition(ed) {
      SRef().hallEdition = ed;
      try { localStorage.setItem('death_exam_hall_edition', ed); } catch {}
      render();
    },
    enterExam3() {
      const S = SRef();
      if (S && S.settlement) {
        try {
          localStorage.setItem('DEATH_EXAM_S1E2_RESULT', JSON.stringify({
            exam2_cleared: true,
            ending_id: S.settlement.endingId,
            worldline: S.settlement.worldline,
            survivors: S.settlement.survivors,
            points_remaining: S.points,
            c_tier_unlocked: true,
            shop_owned: S.shopOwned,
            vow_taken: S.flags.vow_taken
          }));
        } catch {}
      }
      if (typeof location !== 'undefined') {
        location.assign('exam3_falling_train.html#inherit');
      }
    },
    syncAndEnterMainHall() {
      E().syncToMainSimulator();
      if (typeof location !== 'undefined') {
        location.assign('../index.html');
      }
    },
    restartExam() {
      E().init('loadout_select');
      render();
    }
  };
})(typeof window !== 'undefined' ? window : globalThis);
