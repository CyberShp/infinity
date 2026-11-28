// ============================================================================
// 《全球死考 · 第三场：坠星列车》v2.1 — Three.js 30° 正交剖面圆柱体占位舞台 + 黑曜深红腕表 HUD
// 默认全部新锐角色、机械犬、引路人、轨道机关均采用 Three.js CylinderGeometry 重墨描边圆柱体占位，支持一键热替换
// ============================================================================
(function (global) {
  'use strict';

  const E = () => global.EXAM3_ENGINE;
  const SRef = () => global.EXAM3_ENGINE.S;
  const DATA = () => global.EXAM3_DATA;
  const DOCS = () => global.EXAM3_DOCS;
  const WBS = () => global.EXAM3_WORKBENCHES;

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

  function resolvePortrait(npcId) {
    const m = global.EXAM3_ART_MANIFEST && global.EXAM3_ART_MANIFEST.portraits;
    const p = m && m[npcId];
    return typeof p === 'string' ? p : '';
  }

  function resolveCutinImg(crisisId) {
    const m = global.EXAM3_ART_MANIFEST && global.EXAM3_ART_MANIFEST.cutins;
    return (m && m[crisisId]) || '';
  }

  function resolveHallImg(edition) {
    return edition === 'judgment'
      ? '../assets/hall-judgment.webp'
      : '../assets/hall-vortex.webp';
  }

  function getRoomWorkbenchId(roomId) {
    const map = {
      pod_6: 'wb_porthole_physics',
      pod_5: 'wb_bus_port',
      pod_4: 'wb_pod4_hatch',
      pod_2: 'wb_pod2_seal'
    };
    return map[roomId] || null;
  }

  // 构建八节环形密封轨道舱的 Three.js 30° 正交剖面灰盒 + 圆柱体占位布局
  function buildRoom3DSpec(S) {
    const r = S.room;
    const entities = [];
    const addRookieCyl = (id, x, z, kind) => {
      const n = S.npcs[id];
      if (!n || !n.alive || n.room !== r) return;
      entities.push({
        id: 'npc_' + id,
        slotKey: id,
        kind,
        x,
        z,
        keyHint: '💬',
        label: n.name,
        act: 'talk:' + id
      });
    };

    if (r === 'pod_6') {
      addRookieCyl('yanci', -1.8, -1.2, 'leader');
      addRookieCyl('lujin', 1.4, -1.0, 'striker');
      addRookieCyl('xutan', 2.2, 1.0, 'tech');
      addRookieCyl('zhaokai', -2.8, 1.8, 'ally');
      entities.push(
        { id: 'wb_win', slotKey: 'wb_porthole_physics', kind: 'workbench', x: -3.4, z: -2.4, keyHint: 'E', label: '双层石英舷窗与微重力实测台', act: 'wb:wb_porthole_physics' },
        { id: 'hs_search', kind: 'clue', x: 0.2, z: 2.0, keyHint: 'Q', label: '勘查6号醒觉舱细节', act: 'search' },
        { id: 'door_p5', kind: 'door', x: 4.8, z: -0.6, keyHint: '→', label: '5号 CAN 总线检修舱', act: 'move:pod_5' },
        { id: 'door_p7', kind: 'door', x: -4.8, z: 0.8, keyHint: '→', label: '7号环轨配电舱', act: 'move:pod_7' }
      );
      return {
        code: 'POD-06',
        width: 13.4,
        depth: 8.6,
        floorHex: '#151d28',
        wallColor: 0x1e2938,
        playerSpawn: { x: -0.2, z: 0.6 },
        lights: [
          { x: -3.5, y: 2.4, z: -2.4, color: 0x6fd8ea, intensity: 1.55, dist: 12 },
          { x: 2.8, y: 2.6, z: 0.5, color: 0xd6b274, intensity: 1.1, dist: 10 }
        ],
        decorCylinders: [
          { x: -1.8, z: -3.2, r: 0.12, h: 2.4, color: 0x3b4d61 },
          { x: 1.8, z: -3.2, r: 0.12, h: 2.4, color: 0x3b4d61 }
        ],
        entities
      };
    }

    if (r === 'pod_5') {
      addRookieCyl('xutan', 2.4, -1.4, 'tech');
      addRookieCyl('lujin', 3.2, 0.8, 'striker');
      addRookieCyl('yanci', -1.4, -0.8, 'leader');
      entities.push(
        { id: 'wb_bus', slotKey: 'wb_bus_port', kind: 'workbench', x: 2.6, z: -2.5, keyHint: 'E', label: '5号舱 CAN 黑匣与4号顶环电锁台', act: 'wb:wb_bus_port' },
        { id: 'hs_search', kind: 'clue', x: -0.6, z: 1.8, keyHint: 'Q', label: '搜查防拆铅封与爪痕', act: 'search' },
        { id: 'door_p4', kind: 'door', x: 4.8, z: 0.2, keyHint: '→', label: '4号中段折叠接驳舱', act: 'move:pod_4' },
        { id: 'door_p6', kind: 'door', x: -4.8, z: 0.2, keyHint: '→', label: '返回6号醒觉舱', act: 'move:pod_6' }
      );
      return {
        code: 'POD-05',
        width: 13.0,
        depth: 8.4,
        floorHex: '#131b25',
        wallColor: 0x1b2634,
        playerSpawn: { x: 0.4, z: 0.6 },
        lights: [
          { x: 2.6, y: 2.5, z: -2.4, color: 0xd6b274, intensity: 1.45, dist: 11 },
          { x: -2.5, y: 2.6, z: 0.6, color: 0x6fd8ea, intensity: 1.15, dist: 11 }
        ],
        decorCylinders: [
          { x: 3.6, z: -2.8, r: 0.42, h: 1.85, color: 0x2b394a }
        ],
        entities
      };
    }

    if (r === 'pod_4') {
      addRookieCyl('lujin', 2.6, -0.8, 'striker');
      addRookieCyl('yanci', -1.8, 0.6, 'leader');
      addRookieCyl('xutan', -1.2, -1.8, 'tech');
      entities.push(
        { id: 'wb_hatch', slotKey: 'wb_pod4_hatch', kind: 'workbench', x: 0.4, z: -0.6, r: 0.72, h: 0.65, keyHint: 'E', label: '4号圆形折叠接驳环与防线台', act: 'wb:wb_pod4_hatch' },
        { id: 'hs_search', kind: 'clue', x: -2.6, z: 2.0, keyHint: 'Q', label: '搜查应急规程与钛合金撬杆', act: 'search' },
        { id: 'door_p3', kind: 'door', x: 4.8, z: -0.4, keyHint: '→', label: '3号安保机械犬笼廊', act: 'move:pod_3' },
        { id: 'door_p5', kind: 'door', x: -4.8, z: 0.4, keyHint: '→', label: '返回5号总线舱', act: 'move:pod_5' }
      );
      if (S.wb.pod4HatchPried && S.roundDone[2] && !S.flags.guide_released) {
        entities.push({ id: 'act3_go', kind: 'danger', x: 0.4, z: 1.4, keyHint: '🚀', label: '顶环已开 · 召集全员登环脱离！', act: 'trigger_act3' });
      }
      return {
        code: 'POD-04',
        width: 13.8,
        depth: 9.2,
        floorHex: '#141e29',
        wallColor: 0x1d2938,
        playerSpawn: { x: -0.8, z: 1.6 },
        wardRing: S.wb.pod4WardPlaced ? { x: 3.2, z: -0.4, r: 1.65 } : null,
        lights: [
          { x: 0.4, y: 2.8, z: -0.6, color: S.foldAngle === 90 ? 0x58c4a6 : 0xd6b274, intensity: 1.5, dist: 12 },
          { x: 4.2, y: 2.6, z: -0.4, color: 0xe85d4a, intensity: 1.25, dist: 9 }
        ],
        decorCylinders: [
          // 4号舱圆形接驳环外圈底座 + 前段液压气闸立柱
          { x: 0.4, z: -0.6, r: 1.35, h: 0.16, color: S.foldAngle === 90 ? 0x26483e : 0x283545 },
          { x: 4.2, z: -2.4, r: 0.34, h: 2.5, color: 0x3b2626, emissive: 0x5a1818 },
          { x: 4.2, z: 1.8, r: 0.34, h: 2.5, color: 0x3b2626, emissive: 0x5a1818 }
        ],
        entities
      };
    }

    if (r === 'pod_3') {
      entities.push(
        { id: 'hs_search', kind: 'clue', x: 0.2, z: -1.6, keyHint: 'Q', label: '勘查撞弯的安保机械犬笼', act: 'search' },
        { id: 'door_p2', kind: 'door', x: 4.6, z: -0.2, keyHint: '→', label: '2号焊死一级隔离气闸厅', act: 'move:pod_2' },
        { id: 'door_p4', kind: 'door', x: -4.6, z: 0.2, keyHint: '→', label: '退回4号中段接驳舱', act: 'move:pod_4' }
      );
      return {
        code: 'POD-03',
        width: 12.8,
        depth: 8.2,
        floorHex: '#121922',
        wallColor: 0x1a2330,
        playerSpawn: { x: -1.8, z: 0.8 },
        lights: [
          { x: 1.5, y: 2.5, z: -1.0, color: 0xe85d4a, intensity: 1.25, dist: 10 },
          { x: -2.5, y: 2.6, z: 0.5, color: 0x6fd8ea, intensity: 1.1, dist: 10 }
        ],
        decorCylinders: S.flags.hounds_defeated
          ? [{ x: 1.8, z: -2.2, r: 0.48, h: 0.45, color: 0x242c36 }]
          : [
              { x: 1.6, z: -1.8, r: 0.42, h: 0.96, color: 0x3d141c, emissive: 0x7a1224 },
              { x: 2.8, z: 0.8, r: 0.42, h: 0.96, color: 0x3d141c, emissive: 0x7a1224 }
            ],
        entities
      };
    }

    if (r === 'pod_2' || r === 'pod_1') {
      entities.push(
        { id: 'wb_seal', slotKey: 'wb_pod2_seal', kind: 'danger', x: 2.8, z: -2.0, r: 0.46, h: 1.35, keyHint: 'E', label: '焊死隔离门与绿色诱饵泄压阀', act: 'wb:wb_pod2_seal' },
        { id: 'hs_search', kind: 'clue', x: 0.4, z: -1.2, keyHint: 'Q', label: '隔防弹窗窥视1号主控收容舱', act: 'search' },
        { id: 'door_p3', kind: 'door', x: -4.6, z: 0.6, keyHint: '→', label: '退回3号安保通道', act: 'move:pod_3' }
      );
      return {
        code: r === 'pod_1' ? 'POD-01' : 'POD-02',
        width: 12.6,
        depth: 8.6,
        floorHex: '#131821',
        wallColor: 0x211b26,
        playerSpawn: { x: -1.4, z: 1.2 },
        lights: [
          { x: 2.8, y: 2.4, z: -2.0, color: 0x4ac99b, intensity: 1.35, dist: 9 },
          { x: 4.5, y: 2.6, z: 0.2, color: 0xff1e36, intensity: 1.4, dist: 10 }
        ],
        decorCylinders: [
          // 隔窗可见 2.68m 高智实验体“引路人”高大深红圆柱占位（Art Bible 黄金 Boss 比例！）
          { x: 4.6, z: -0.4, r: 0.48, h: 2.68, color: 0x3b0d16, emissive: 0x9e1428 }
        ],
        entities
      };
    }

    if (r === 'pod_7') {
      if (S.worldline === 'old_squad_survives') {
        entities.push({ id: 'ally_zhou', slotKey: 'zhou', kind: 'ally', x: 1.8, z: -1.4, keyHint: '💬', label: '周衡 · 尾舱协战', act: 'search' });
      }
      entities.push(
        { id: 'hs_search', kind: 'clue', x: 0, z: -1.6, keyHint: 'Q', label: '查验15分钟环轨陀螺配电节', act: 'search' },
        { id: 'door_p8', kind: 'door', x: -4.6, z: 0.2, keyHint: '→', label: '8号 B-04 冷休眠尾舱', act: 'move:pod_8' },
        { id: 'door_p6', kind: 'door', x: 4.6, z: 0.2, keyHint: '→', label: '返回6号醒觉舱', act: 'move:pod_6' }
      );
      return {
        code: 'POD-07',
        width: 12.4,
        depth: 8.4,
        floorHex: '#131c25',
        wallColor: 0x1b2735,
        playerSpawn: { x: 0.6, z: 1.2 },
        lights: [{ x: 0, y: 2.8, z: -1.2, color: 0x6fd8ea, intensity: 1.4, dist: 12 }],
        decorCylinders: [{ x: 0, z: -2.6, r: 0.95, h: 2.1, color: 0x26384a, emissive: 0x14384a }],
        entities
      };
    }

    // pod_8 (B-04 Cryo Pod)
    entities.push(
      { id: 'hs_b04', kind: 'workbench', x: 1.6, z: -1.6, r: 0.62, h: 1.55, keyHint: 'Q', label: 'B-04 低温维生柜与星轨手札', act: 'search' },
      { id: 'door_p7', kind: 'door', x: 4.6, z: 0.4, keyHint: '→', label: '返回7号配电舱', act: 'move:pod_7' }
    );
    return {
      code: 'POD-08',
      width: 12.2,
      depth: 8.4,
      floorHex: '#111b26',
      wallColor: 0x182838,
      playerSpawn: { x: -0.8, z: 1.0 },
      lights: [{ x: 1.6, y: 2.6, z: -1.6, color: 0x6fd8ea, intensity: 1.55, dist: 12 }],
      decorCylinders: [{ x: 2.8, z: -2.2, r: 0.55, h: 1.95, color: 0x1d3b4d, emissive: 0x1e5c78 }],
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
      manifest: global.EXAM3_ART_MANIFEST || {},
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

  // ================= 1. 入场构筑选择 & 黑水船坞跨场继承页 =================
  function renderLoadoutSelect(S) {
    const presets = DATA().LOADOUT_PRESETS;
    const isMiracleBridge = S.bridgeSnapshot && S.bridgeSnapshot.worldline === 'old_squad_survives';

    return `
    <div class="ds-root">
      <header class="ds-hud-bar">
        <div class="ds-hud-left">
          <a href="exam2_blackwater_dock.html" class="ds-hud-back">← 上一场·黑水船坞</a>
          <span class="ds-hud-div"></span>
          <a href="../legacy.html" class="ds-hud-back">◈ 旧版大厅</a>
          <span class="ds-hud-div"></span>
          <span class="ds-mono ds-muted">SEASON 01 · EXAM 03 // 3D CYLINDER BLOCKOUT STAGE</span>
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
            <div style="padding-bottom:16px;border-bottom:1px solid var(--ds-border-subtle);">
              <div class="ds-mono ds-crimson" style="font-size:10.5px;letter-spacing:0.18em;">GLOBAL DEATH EXAM // THREE.JS 30° ORTHO CYLINDER PLACEHOLDER</div>
              <h1 class="ds-serif" style="font-size:26px;margin:4px 0 6px;">坠星列车 · 轨道折环</h1>
              <p class="ds-muted" style="font-size:12.5px;">老带新匹配场（你的第 3 场 ＝ 严辞、陆烬、许檀的第 1 场）· 当前启用 Three.js 30° 正交圆柱体占位舞台（预留 EXAM3_ART_MANIFEST 一键替换正式素材）</p>
            </div>

            ${S.bridgeSnapshot ? `
            <div class="ds-monolith" style="margin-top:16px;padding:15px;outline-color:${isMiracleBridge ? 'rgba(214,178,116,0.55)' : 'rgba(111,216,234,0.48)'};">
              <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;">
                <div>
                  <span class="ds-badge ${isMiracleBridge ? '' : 'cyan'}">
                    ${isMiracleBridge ? '✨ 已检测到《黑水船坞》隐藏世界线：逆转黑潮·老队存续' : '⚔️ 已检测到《黑水船坞》通关档案：独活立誓·守御剑修'}
                  </span>
                  <h2 class="ds-serif" style="font-size:17px;margin:6px 0 4px;">继承第 2 场存档直接入场（带入结余 ${S.carryPoints} 分）</h2>
                  <div class="ds-muted">
                    世界线：${isMiracleBridge ? '周衡与陈默全员生还，将在 7～8 号尾舱与你隔空协战' : '老队覆灭后独自立誓不杀守御剑道，单枪匹马迎接五名零分新人'} ｜ 已兑武装：${S.shopOwned.length ? S.shopOwned.map(esc).join('、') : '入场自动补配 C002 旧青铜法剑与 C001 宵练剑意'}
                  </div>
                </div>
                <button type="button" onclick="window.UI.chooseLoadout('inherit')" class="ds-cta-chamfer">携船坞档案踏入列车 →</button>
              </div>
            </div>` : ''}

            <div class="ds-mono ds-gold" style="margin:18px 0 10px;font-size:11.5px;font-weight:700;">或直接选择三场老兵预设构筑（含双世界线体验）：</div>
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
    const altPct = Math.max(5, Math.min(100, Math.round(((S.altitudeKm - 38) / 80) * 100)));
    const foldReady = S.foldAngle === 90;

    const latestDialog = [...visibleItems].reverse().find(x => x.type === 'dialog');
    const activeSpeakerName = latestDialog ? latestDialog.speaker : 'ORB-CHAIN-09 · 近地轨道遥测信道';
    const activeSpeakerPortrait = latestDialog && latestDialog.portrait ? resolvePortrait(latestDialog.portrait) : '';

    const c1 = S.flags.gravity_tested;
    const c2 = S.wb.blackboxDumped && S.wb.pod4UnlockedElectronic;
    const c3 = S.wb.pod4HatchPried;
    const c4 = S.flags.lujin_airlock_saved;
    const remainMin = Math.max(0, S.breakupMin - S.elapsedMin);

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
          <span class="ds-badge ${foldReady ? 'emerald' : ''}">折舱 ${S.foldAngle}° ${foldReady ? '▲顶环对齐' : ''}</span>
          <span class="ds-badge">圆柱体灰盒占位</span>
        </div>

        <div class="ds-hud-vitals">
          <div class="ds-vital">
            <span class="ds-vital-tag">HP</span>
            <div class="ds-vital-track"><div class="ds-vital-fill hp" style="width:${hpPct}%;"></div></div>
            <span class="ds-mono" style="font-size:11.5px;">${S.hp}</span>
          </div>
          <div class="ds-vital">
            <span class="ds-vital-tag">轨高</span>
            <div class="ds-vital-track"><div class="ds-vital-fill qi" style="width:${altPct}%;"></div></div>
            <span class="ds-mono ${S.altitudeKm <= 55 ? 'ds-crimson' : 'ds-cyan'}" style="font-size:11.5px;">${S.altitudeKm}km</span>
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

        <!-- 左上角浮层：舱段编号、解体倒计时与四步破局核查 -->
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
              <span class="ds-clock-k">${S.phase === 'protect' ? '新人保护期' : '解体倒计时'}</span>
              <strong class="ds-clock-v ds-gold">${S.phase === 'protect' ? `${String(S.elapsedMin).padStart(2, '0')}:00/10m` : `${String(remainMin).padStart(2, '0')}:00`}</strong>
            </div>
            <div class="ds-clock-cell">
              <span class="ds-clock-k">轨道高度</span>
              <strong class="ds-clock-v ${S.altitudeKm <= 55 ? 'ds-crimson' : 'ds-cyan'}">${S.altitudeKm}km</strong>
            </div>
            <div class="ds-clock-cell">
              <span class="ds-clock-k">旋转折舱</span>
              <strong class="ds-clock-v ${foldReady ? 'ds-emerald' : 'ds-gold'}">${S.foldAngle}° ${foldReady ? '对齐' : '初始'}</strong>
            </div>
          </div>

          <div class="ds-obj-grid">
            <div class="ds-obj-chip ${c1 ? 'done' : ''}">
              <span>① 伪装识破</span><b>${c1 ? (S.flags.porthole_touched ? '失重+70℃舷窗' : '硬币失重已验') : '待测重力异常'}</b>
            </div>
            <div class="ds-obj-chip ${c2 ? 'done' : ''}">
              <span>② 5号总线</span><b>${c2 ? '黑匣+电锁已解' : (S.wb.blackboxDumped ? '待发解锁脉冲' : '待许檀撬总线')}</b>
            </div>
            <div class="ds-obj-chip ${c3 ? 'done' : ''}">
              <span>③ 4号真出口</span><b>${c3 ? '顶环已撬开' : (foldReady ? '90°就绪·可撬' : '待15m旋转折舱')}</b>
            </div>
            <div class="ds-obj-chip ${c4 ? 'done' : ''}">
              <span>④ 核心羁绊</span><b>${c4 ? '一剑断缆救陆烬' : (S.worldline === 'old_squad_survives' ? '双队隔舱呼应' : '严辞/陆烬/许檀')}</b>
            </div>
          </div>
        </aside>

        <!-- 右上角浮层：八舱圆环微缩雷达 + 新人小队实时信赖条 -->
        <aside class="ds-monolith ds-hud-tr">
          <div class="ds-tr-head">
            <span class="ds-mono ds-gold">ORB-CHAIN-09 RING</span>
            <span class="ds-badge ${foldReady ? 'emerald' : 'cyan'}">${foldReady ? '90°顶环就绪' : '点击切舱'}</span>
          </div>
          <div class="ds-minimap-box">
            ${renderOrbitalMinimapSvg(S)}
          </div>
          ${S.worldline === 'old_squad_survives' ? `<div class="ds-badge emerald" style="justify-content:center;">🛡 尾舱协战：周衡 &amp; 陈默</div>` : ''}
          <div class="ds-squad-strip">
            ${['yanci', 'lujin', 'xutan', 'zhaokai'].map(id => {
              const n = S.npcs[id];
              if (!n) return '';
              const pSrc = resolvePortrait(n.id);
              const loc = DATA().ROOMS[n.room]?.short || n.room;
              return `
              <div class="ds-sq-row ${n.alive ? '' : 'dead'}" onclick="${n.alive ? `window.UI.talkNpc('${n.id}')` : ''}" title="${n.alive ? '点击交流' : '已阵亡'}">
                ${pSrc ? `<img src="${pSrc}" onerror="this.style.display='none'" alt="" class="ds-sq-ava" />` : `<div class="ds-sq-ava" style="display:flex;align-items:center;justify-content:center;font-weight:700;color:var(--ds-gold);">${esc(n.name[0])}</div>`}
                <div style="flex:1;min-width:0;display:flex;justify-content:space-between;align-items:center;">
                  <strong>${esc(n.name)}</strong>
                  <span class="ds-mono ${n.alive ? 'ds-cyan' : 'ds-crimson'}" style="font-size:10px;">${n.alive ? `${loc}·信${n.trust}` : '阵亡'}</span>
                </div>
              </div>`;
            }).join('')}
          </div>
        </aside>

        <!-- 左下角浮层：CRT 无线电与分幕叙事面板 -->
        <section class="ds-monolith ds-hud-bl ${uiLocal.logExpanded || hasChoices ? 'is-expanded' : ''} ${hasChoices || hasMoreBeats ? 'has-choices' : ''}">
          <div class="ds-radio-head">
            <span class="ds-radio-title"><span class="ds-radio-led"></span>◈ ${esc(S.sceneTitle || '坠星列车实景行动记录')}</span>
            <div style="display:flex;gap:5px;">
              ${S.round >= 2 && !S.roundDone[2] ? `<button type="button" onclick="window.UI.openRound2Modal()" class="ds-btn ds-btn-sm ds-btn-cyan">答第二轮(25分)</button>` : ''}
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
              <div class="ds-muted" style="font-size:10.5px;">支持 WASD 自由走位、点击地面移动、靠近角色/机关圆柱体按 [F] 或点标签交互</div>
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

        <!-- 右下角浮层：近距 [F] 圆柱交互提示 + 快捷按钮 + 剑修战术装备栏 -->
        <section class="ds-hud-bc">
          <div class="ds-prompts-row">
            <button id="diorama-near-prompt" type="button" class="ds-interact-pill" style="display:none;"></button>
            ${wbId ? `<button type="button" onclick="window.UI.openWorkbench('${wbId}')" class="ds-interact-pill"><span class="ds-keycap">E</span>${esc(WBS()[wbId].title.split('·')[1] || '轨道机关台')}</button>` : ''}
            <button type="button" onclick="window.UI.searchRoom()" class="ds-interact-pill cyan"><span class="ds-keycap cyan">Q</span>勘查本舱</button>
            ${S.wb.pod4HatchPried && S.roundDone[2] && !S.flags.guide_released
              ? `<button type="button" onclick="window.UI.triggerAct3()" class="ds-interact-pill crimson">🚀 登环脱离</button>`
              : `<button type="button" onclick="window.UI.waitOrbit()" class="ds-interact-pill"><span class="ds-keycap">T</span>候折舱+${S.phase === 'protect' ? '4' : '5'}m</button>`}
          </div>
          ${renderHotbar(S)}
        </section>

        ${S.toast ? `<div class="ds-toast"><span>${esc(S.toast)}</span><button type="button" onclick="window.UI.clearToast()" class="ds-btn ds-btn-sm">✕</button></div>` : ''}
      </main>

      ${S.activeCrisis ? renderCrisisOverlay(S) : ''}
      ${S.modal ? renderModal(S) : ''}
    </div>`;
  }

  function renderOrbitalMinimapSvg(S) {
    const rooms = DATA().ROOMS;
    const edges = [
      ['pod_6', 'pod_5'],
      ['pod_5', 'pod_4'],
      ['pod_4', 'pod_3'],
      ['pod_3', 'pod_2'],
      ['pod_2', 'pod_1'],
      ['pod_1', 'pod_8'],
      ['pod_8', 'pod_7'],
      ['pod_7', 'pod_6']
    ];
    const folded = S.foldAngle === 90;
    return `
    <svg viewBox="0 0 100 100" class="ds-minimap-svg">
      <circle cx="50" cy="52" r="34" fill="none" stroke="${folded ? 'rgba(88,196,166,0.3)' : 'rgba(111,216,234,0.16)'}" stroke-width="0.9" stroke-dasharray="2.5 2" />
      ${edges.map(([a, b]) => {
        const ra = rooms[a], rb = rooms[b];
        const locked = a === 'pod_2' && b === 'pod_1' && !S.flags.guide_released;
        return `<line x1="${ra.x}" y1="${ra.y}" x2="${rb.x}" y2="${rb.y}" stroke="${locked ? 'rgba(200,55,55,0.65)' : 'rgba(111,216,234,0.3)'}" stroke-width="0.95" ${locked ? 'stroke-dasharray="1.8 1.4"' : ''} />`;
      }).join('')}
      ${Object.values(rooms).map(r => {
        const isHere = S.room === r.id;
        const isNeighbor = rooms[S.room]?.neighbors.includes(r.id);
        const isDanger = r.id === 'pod_1';
        const fill = isHere ? '#c83737' : (isDanger ? '#240b10' : (isNeighbor ? '#15232d' : '#0b0e14'));
        const stroke = isHere ? '#d6b274' : (isDanger ? '#e85d4a' : (isNeighbor ? '#6fd8ea' : 'rgba(226,212,188,0.22)'));
        return `
        <g class="ds-map-node" onclick="window.UI.moveTo('${r.id}')">
          <rect x="${r.x - 13.5}" y="${r.y - 5.5}" width="27" height="11" rx="1" fill="${fill}" stroke="${stroke}" stroke-width="${isHere ? '1.1' : '0.65'}" />
          <text x="${r.x}" y="${r.y + 1.4}" text-anchor="middle" fill="${isHere ? '#fff' : '#d8e4ec'}" font-size="3.4" font-weight="${isHere ? '700' : '500'}">${esc(r.short)}</text>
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
      const isWard = (id === 'golden_gate_ward' || id === 'huangshen_seal') && S.room === 'pod_4' && !S.wb.pod4WardPlaced;
      const clickAttr = isHeal
        ? `onclick="window.UI.useConsumable('med_spray')"`
        : (isWard ? `onclick="window.UI.execWb('wb_pod4_hatch','ward_threshold','place_ward')"` : `onclick="window.UI.openDossier()"`);
      slots.push(`
        <button type="button" class="ds-slot" ${it ? clickAttr : 'disabled'} title="${esc(it ? it.desc : '空装备槽')}">
          <div class="ds-slot-top"><span>[${i + 1}]</span><span>${isHeal ? '可用' : (isWard ? '布阵' : (it ? '已装备' : '--'))}</span></div>
          <div class="ds-slot-name">${esc(it ? it.name : '空槽位')}</div>
          <div class="ds-slot-bar" style="--slot-accent:${isHeal ? '#58c4a6' : (isWard ? '#6fd8ea' : (it ? '#d6b274' : 'rgba(255,255,255,0.1)'))};"></div>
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
      return `<div class="ds-entry broadcast"><div class="ds-mono ds-gold" style="font-size:10px;margin-bottom:2px;">[${esc(item.time)}] ORBITAL &amp; WATCH TERMINAL</div>${esc(item.text)}</div>`;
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
          <span class="ds-mono ds-crimson" style="font-size:10.5px;letter-spacing:0.16em;">⚡ XIAOLIAN SWORD REACTION WINDOW</span>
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
              <div class="ds-mono ds-gold" style="font-size:10px;letter-spacing:0.15em;">ORBITAL DOSSIER &amp; INVENTORY</div>
              <h3 class="ds-serif" style="font-size:18px;">零高亮实测/黑匣原件夹与战术背囊</h3>
            </div>
            <button type="button" onclick="window.UI.closeModal()" class="ds-btn ds-btn-sm">关闭 ✕</button>
          </div>

          <div class="ds-mono ds-cyan" style="font-size:11px;font-weight:700;">📜 已搜获原件档案：</div>
          <div style="display:flex;flex-direction:column;gap:6px;">
            ${S.docs.length === 0
              ? '<div class="ds-muted">尚未搜获轨道实测或底层黑匣原件（可在6号舷窗、5号总线台、4号舱、8号尾舱查验）</div>'
              : S.docs.map(docId => `<button type="button" onclick="window.UI.openDoc('${docId}')" class="ds-choice-btn" style="display:flex;justify-content:space-between;"><span>📜 ${esc(docs[docId].title)}</span><span class="ds-mono ds-gold">翻验 →</span></button>`).join('')}
          </div>

          ${S.evidence.length ? `
          <div class="ds-mono ds-emerald" style="font-size:11px;font-weight:700;margin-top:4px;">◈ 关键实测与黑匣物证（不占格）：</div>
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
          <div class="ds-mono ds-muted" style="font-size:11px;margin-top:4px;">本舱暂放物资：</div>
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
              <div class="ds-mono ds-cyan" style="font-size:10px;letter-spacing:0.16em;">ORBITAL WORKBENCH // 零空气墙轨道机关拆解</div>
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

    if (m.type === 'r2_answer') {
      return `
      <div class="ds-overlay" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="ds-monolith ds-modal-card">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <h3 class="ds-serif" style="font-size:18px;">第二轮考题：补全本趟列车“脱轨”与广播调度的真正原因</h3>
            <button type="button" onclick="window.UI.closeModal()" class="ds-btn ds-btn-sm">取消</button>
          </div>
          <div style="display:flex;flex-direction:column;gap:8px;">
            <button type="button" onclick="window.UI.submitR2('subway_power_fault')" class="ds-choice-btn">▸ 城市地下环线高压第三轨短路引发无人自动驾驶失控</button>
            <button type="button" onclick="window.UI.submitR2('terrorist_hijack')" class="ds-choice-btn">▸ 武装恐怖分子劫持 1 号车头并释放改造机械犬勒索乘客</button>
            <button type="button" onclick="window.UI.submitR2('orbital_guide_trap')" class="ds-choice-btn">▸ 脱离近地轨道再入大气层的生物实验舱链，1号舱高智实验体“引路人”劫持广播骗取活体密钥</button>
          </div>
        </div>
      </div>`;
    }

    if (m.type === 'history') {
      return `
      <div class="ds-overlay" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="ds-monolith ds-modal-card ds-scroll">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <h3 class="ds-serif" style="font-size:18px;">📜 坠星列车行动全程日志</h3>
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
    if (wbId === 'wb_porthole_physics') {
      if (partId === 'coin_drop') {
        return [
          { id: 'do_coin', label: S.wb.coinDropped ? '✓ 已与严辞完成五角硬币微失重落体实测' : '🪙 协同严辞抛掷五角硬币观测自由落体与扬尘漂移角' }
        ];
      }
      return [
        { id: 'touch_glass', label: S.flags.porthole_touched ? '✓ 已揭开地铁贴纸确认 70℃ 石英舷窗与 ORB-CHAIN-09 航天钢印' : '🔥 撕开窗角伪装贴纸并亲手测试双层石英舷窗温度' }
      ];
    }

    if (wbId === 'wb_bus_port') {
      if (partId === 'blackbox_dump') {
        return [
          { id: 'dump_log', label: S.wb.blackboxDumped ? '✓ 已完整导出《5号舱 CAN 总线黑匣全本》' : '💻 掩护许檀接入自制嗅探针导出底层黑匣日志（将惊动 3 号舱机械犬！）' }
        ];
      }
      return [
        { id: 'send_unlock_pulse', label: S.wb.pod4UnlockedElectronic ? '✓ 4 号中段舱顶环电子电磁锁已由本地脉冲强制解开' : '⚡ 绕过 1 号主控向 4 号中段应急接驳环发送本地电子解锁指令' }
      ];
    }

    if (wbId === 'wb_pod4_hatch') {
      if (partId === 'ward_threshold') {
        return [
          { id: 'place_ward', label: S.wb.pod4WardPlaced ? '✓ 4 号气闸前段已布妥守御《画地界/泥封》金关' : '🛡 在通往 3 号舱的气闸门槛提前布下《画地界》或《泥封》（八角金关落地）' }
        ];
      }
      return [
        { id: 'pry_hatch', label: S.wb.pod4HatchPried ? '✓ 4 号舱顶部折叠应急接驳环已撬开洞通' : `🔧 趁 90° 旋转折叠窗口（当前 ${S.foldAngle}°）与陆烬合力用钛合金撬杆顶开顶环机械盖` }
      ];
    }

    return [
      { id: 'jam_valve_seal', label: S.wb.pod2Warned ? '✓ 已砸弯绿色泄压阀护扣并严令全员禁触' : '⚔️ 用剑柄砸弯泄压阀外护扣并向全队发出严厉禁令' },
      { id: 'pull_green_valve', label: '⚠️ 听信温柔女声广播拉下绿色手动应急泄压阀（放虎出笼！）', danger: true }
    ];
  }

  function renderSpaceHall(S) {
    const st = S.settlement;
    const isDual = st.worldline === 'old_squad_survives';
    const ed = S.hallEdition || 'numinous';
    const items = DATA().SPACE_SHOP_ITEMS;

    return `
    <div class="ds-root">
      <header class="ds-hud-bar">
        <div class="ds-hud-left">
          <span class="ds-dot"></span>
          <strong class="ds-serif">深红漩涡大厅 · 第三场清算完毕 · 四人核心集结</strong>
          <span class="ds-badge ${S.flags.squad_charter_formed ? 'emerald' : 'cyan'}">${S.flags.squad_charter_formed ? 'G037 已正式建队' : '待缔结建队契约'}</span>
        </div>
        <div class="ds-hud-right">
          <button type="button" onclick="window.UI.setHallEdition('judgment')" class="ds-btn ds-btn-sm ${ed === 'judgment' ? 'ds-btn-gold' : ''}">A 即梦</button>
          <button type="button" onclick="window.UI.setHallEdition('numinous')" class="ds-btn ds-btn-sm ${ed === 'numinous' ? 'ds-btn-gold' : ''}">B MJ</button>
          <button type="button" onclick="window.UI.restartExam()" class="ds-btn ds-btn-sm">${isDual ? '重开体验独活老兵线' : '重开体验双队合流线'}</button>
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
                <span>轨道勘破、斩缆救人与${st.b04Saved ? ' B-04 护送' : '破局'}贡献</span><b class="ds-mono ds-emerald">+${st.bonus}</b>
                <span>上场结余带入</span><b class="ds-mono">+${st.carry}</b>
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
                <strong class="ds-serif">72 小时休整 · 四人正式建队与赛前磨合</strong>
                <span class="ds-badge">AP ${S.restAP}/3</span>
              </div>
              ${S.spaceNote ? `<div class="ds-paper"><p>${esc(S.spaceNote)}</p></div>` : ''}

              <button type="button" onclick="window.UI.formSquad()" ${S.flags.squad_charter_formed ? 'disabled' : ''} class="ds-choice-btn" style="border-color:var(--ds-gold);">
                ${S.flags.squad_charter_formed
                  ? '✓ 已缔结【G037 小队正式建队凭证】（严辞队长 · 许檀副队 · 陆烬主C · 陆寻守御控场）'
                  : '🤝 四人合资兑下【G037 小队正式建队凭证】（你分摊 20 分 · 推举严辞任队长）'}
              </button>
              <button type="button" onclick="window.UI.spaceRest('yanci_talk')" ${S.restAP <= 0 ? 'disabled' : ''} class="ds-choice-btn">🍵 与新任队长严辞复盘公共战区《万仙疫城》预告 (-1 AP)</button>
              <button type="button" onclick="window.UI.spaceRest('lujin_spar')" ${S.restAP <= 0 ? 'disabled' : ''} class="ds-choice-btn">⚔️ 训练室以《宵练剑意》陪陆烬喂招 (-1 AP · AGI+1)</button>
              <button type="button" onclick="window.UI.spaceRest('xutan_decode')" ${S.restAP <= 0 ? 'disabled' : ''} class="ds-choice-btn">💻 协助许檀破译 B-04 星轨索引与抗模因滤波 (-1 AP · OBS+1)</button>

              <button type="button" onclick="window.UI.syncAndEnterMainHall()" class="ds-cta-chamfer" style="margin-top:4px;text-align:center;">
                🌀 同步四人小队高羁绊与 C 级剑修构筑 · 踏入深红漩涡主终端 →
              </button>
            </div>
          </div>

          <div class="ds-monolith" style="padding:20px;display:flex;flex-direction:column;gap:10px;">
            <div>
              <div class="ds-mono ds-cyan" style="font-size:10px;letter-spacing:0.16em;">CRIMSON VORTEX C-TIER EXCHANGE</div>
              <h3 class="ds-serif" style="font-size:18px;margin-top:3px;">深红旋涡兑换光幕（迈向 C 级炼气与先天剑骨）</h3>
              <p class="ds-muted">先在左栏合资兑下【G037 小队正式建队凭证（20分）】，再用余分兑出《炼气守御心法 (C019)》或【先天剑骨雏形 (B026)】同步进主终端！</p>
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
        <div class="ds-mono ds-crimson" style="font-size:11px;letter-spacing:0.18em;">ORBITAL BURNUP</div>
        <h2 class="ds-serif" style="font-size:24px;margin:8px 0 12px;">考生 CN-09471 已随坠星焚毁</h2>
        <p class="ds-muted" style="font-size:13px;line-height:1.72;margin-bottom:20px;">${esc(S.gameOverReason || '近地轨道实验舱链在 38km 稠密大气层中彻底解体化作火雨。')}</p>
        <div style="display:flex;justify-content:center;gap:10px;">
          <button type="button" onclick="window.UI.restartExam()" class="ds-cta-chamfer">重新挑战《坠星列车》</button>
          <a href="../index.html" class="ds-btn">返回主终端</a>
        </div>
      </div>
    </div>`;
  }

  global.UI = {
    render,
    execStageAct(act) {
      if (E().hasUnrevealedBeats()) E().revealAllBeats();
      if (act === 'search') global.EXAM3_STORY.searchCurrentRoom();
      else if (act === 'trigger_act3') {
        global.EXAM3_STORY.triggerAct3AirlockClimax();
        E().emit();
      }
      else if (act.startsWith('move:')) global.EXAM3_STORY.moveToRoom(act.slice(5));
      else if (act.startsWith('wb:')) this.openWorkbench(act.slice(3));
      else if (act.startsWith('talk:')) global.EXAM3_STORY.talkToNpc(act.slice(5));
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
    nextBeat() { E().advanceBeat(); },
    revealAll() { E().revealAllBeats(); },
    dispatchStory(act) { global.EXAM3_STORY.dispatch(act); },
    moveTo(roomId) { global.EXAM3_STORY.moveToRoom(roomId); },
    searchRoom() { global.EXAM3_STORY.searchCurrentRoom(); },
    talkNpc(npcId) { global.EXAM3_STORY.talkToNpc(npcId); },
    waitOrbit() { global.EXAM3_STORY.waitOrbitStep(); },
    triggerAct3() {
      global.EXAM3_STORY.triggerAct3AirlockClimax();
      E().emit();
    },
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
    openRound2Modal() {
      SRef().modal = { type: 'r2_answer' };
      render();
    },
    submitR2(key) { global.EXAM3_STORY.submitRound2Answer(key); },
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
    formSquad() { E().formOfficialSquad(); },
    buySpaceItem(id) { E().buySpaceItem(id); },
    spaceRest(act) { E().spaceRestAction(act); },
    setHallEdition(ed) {
      SRef().hallEdition = ed;
      try { localStorage.setItem('death_exam_hall_edition', ed); } catch {}
      render();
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
