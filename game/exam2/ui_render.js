// ============================================================================
// 《全球死考 · 第二场：黑水船坞》v1.0 — Style-1 怪谈重墨赛璐璐 UI 控制器
// 严格对齐 Art Bible v1.0（边狱巴士 × Hades 粗黑线稿、死黑硬影、冷青/锈金/威胁红三色、零 backdrop-filter）
// ============================================================================
(function (global) {
  'use strict';

  const E = () => global.EXAM2_ENGINE;
  const SRef = () => global.EXAM2_ENGINE.S;
  const DATA = () => global.EXAM2_DATA;
  const DOCS = () => global.EXAM2_DOCS;
  const WBS = () => global.EXAM2_WORKBENCHES;

  const missingAssets = new Set();

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function resolveSceneImg(sceneKey) {
    const m = global.AV_MANIFEST_E2 && global.AV_MANIFEST_E2.scenes;
    const list = (m && m[sceneKey]) || [];
    for (let i = 0; i < list.length; i++) {
      if (list[i] && !missingAssets.has(list[i])) return list[i];
    }
    return 'assets/scenes/exam1_canal.webp';
  }

  function resolvePortrait(npcId, emotion) {
    const m = global.AV_MANIFEST_E2 && global.AV_MANIFEST_E2.portraits;
    const pack = m && m[npcId];
    if (!pack) return '';
    const candidates = Array.isArray(pack)
      ? pack
      : [pack[emotion] || pack.calm, pack.calm, pack.fallback].filter(Boolean);
    for (let i = 0; i < candidates.length; i++) {
      if (candidates[i] && !missingAssets.has(candidates[i])) return candidates[i];
    }
    return '';
  }

  function resolveCutinImg(crisisId) {
    const m = global.AV_MANIFEST_E2 && global.AV_MANIFEST_E2.cutins;
    const list = (m && m[crisisId]) || [];
    for (let i = 0; i < list.length; i++) {
      if (list[i] && !missingAssets.has(list[i])) return list[i];
    }
    return '';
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

  // ================= 主渲染调度 =================
  function render() {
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
      const feed = document.getElementById('story-feed');
      if (feed && !S.activeCrisis) feed.scrollTop = feed.scrollHeight;
    }
  }

  // ================= 1. 入场构筑选择 & 首考跨场继承页 =================
  function renderLoadoutSelect(S) {
    const presets = DATA().LOADOUT_PRESETS;
    const supplies = DATA().PRE_EXAM_SUPPLIES;
    const playerPortraits = (global.AV_MANIFEST_E2 && global.AV_MANIFEST_E2.playerPortraits) || {};
    const bgSrc = resolveSceneImg('drydock_3');

    return `
    <div class="e2-shell e2-scroll">
      <img src="${bgSrc}" onerror="window.UI.onImgError(this, 'drydock_3')" alt="" class="e2-bg-img" />
      <div class="e2-bg-scrim"></div>

      <div class="e2-center-wrap">
        <div class="e2-ink-card e2-max-lg">
          <div class="e2-head-row">
            <div>
              <div class="e2-eyebrow">GLOBAL DEATH EXAM // SEASON 01 · EXAM 02</div>
              <h1 class="e2-title-xl">黑水船坞 · 暗礁黑潮</h1>
              <p class="e2-sub">合作模式 · 初始难度 D+（异变 C+）· 五分钟保护期 · 零高亮水文原件 × 零空气墙 80kg 配重滑轮破局</p>
            </div>
            <div class="e2-btn-row">
              <a href="../legacy.html" class="e2-btn e2-btn-ghost">旧版大厅</a>
              <a href="../index.html" class="e2-btn e2-btn-ghost">深红漩涡主终端</a>
            </div>
          </div>

          ${S.toast ? `<div class="e2-toast"><span>${esc(S.toast)}</span><button type="button" onclick="window.UI.clearToast()">✕</button></div>` : ''}

          ${S.bridgeSnapshot ? `
          <div class="e2-inherit-banner">
            <div class="e2-inherit-top">
              <div>
                <span class="e2-badge e2-badge-cyan">已检测到第 1 场《白雾古宅》通关跨场档案</span>
                <h2 class="e2-card-title" style="margin-top:6px;">继承首考存档直接入场（净余 ${S.carryPoints} 分）</h2>
                <p class="e2-muted">首考路线：${esc(S.bridgeSnapshot.route_id || '标准通关')} ｜ 已兑武装：${S.shopOwned.length ? S.shopOwned.map(esc).join('、') : '未兑换（入场自动配发磨损青铜短剑）'}</p>
              </div>
              <button type="button" onclick="window.UI.chooseLoadout('inherit')" class="e2-btn e2-btn-crimson">
                携继承档案踏入船坞 →
              </button>
            </div>
            <div class="e2-supply-bar">
              <span class="e2-mono e2-muted">入场前紧急补兑（使用首考余分）：</span>
              ${supplies.map(sp => {
                const owned = S.shopOwned.includes(sp.shopId);
                const can = !owned && S.carryPoints >= sp.price;
                return `<button type="button" onclick="window.UI.buySupply('${sp.id}')" ${can ? '' : 'disabled'} class="e2-chip-btn ${owned ? 'is-owned' : ''}" title="${esc(sp.desc)}">
                  ${owned ? '✓ ' : '+ '}${esc(sp.name)} (${sp.price}分)
                </button>`;
              }).join('')}
            </div>
          </div>` : ''}

          <div class="e2-section-label">或选择独立入场构筑开始本场考核：</div>
          <div class="e2-preset-grid">
            ${presets.map(p => {
              const pImg = playerPortraits[p.portraitKey] || '';
              return `
              <button type="button" onclick="window.UI.chooseLoadout('${p.id}')" class="e2-preset-card">
                ${pImg ? `<img src="${pImg}" onerror="this.style.display='none'" alt="" class="e2-preset-avatar" />` : ''}
                <div class="e2-preset-body">
                  <div class="e2-preset-tag">${esc(p.tag)}</div>
                  <div class="e2-preset-name">${esc(p.name)}</div>
                  <p class="e2-preset-desc">${esc(p.summary)}</p>
                  <div class="e2-preset-items">随身：${p.items.map(id => esc(DATA().ITEMS[id]?.name || id)).join(' · ')}</div>
                  <div class="e2-preset-note">${esc(p.note)}</div>
                </div>
              </button>`;
            }).join('')}
          </div>
        </div>
      </div>
    </div>`;
  }

  // ================= 2. 船坞实景主界面 =================
  function renderPlayScreen(S) {
    const eng = E();
    const room = DATA().ROOMS[S.room] || DATA().ROOMS.pier_east;
    const sceneSrc = resolveSceneImg(room.sceneKey);
    const wbId = getRoomWorkbenchId(S.room);
    const visibleItems = eng.getVisibleSceneItems();
    const totalSceneItems = eng.getCurrentSceneItems().length;
    const hasMoreBeats = eng.hasUnrevealedBeats();
    const remainingBeats = Math.max(0, totalSceneItems - visibleItems.length);
    const hasPastHistory = (S.sceneStartIdx || 0) > 0;

    const roundLabels = {
      0: '保护期 · 05:00 勘察窗',
      1: `第一轮 · 补全源头 (${S.roundDone[1] ? '✓已锁定' : '25分'})`,
      2: `第二轮 · 水泵与干闸 (${S.roundDone[2] ? '✓已破局' : '25分'})`,
      3: '第三轮 · 满潮越礁逃生 (40分)'
    };

    const tideCleared = S.tideMeters >= S.reefThreshold;

    return `
    <div class="e2-play-root">
      <img src="${sceneSrc}" onerror="window.UI.onImgError(this, '${room.sceneKey}')" alt="" class="e2-bg-img is-play" />
      <div class="e2-bg-scrim is-play"></div>

      <!-- 顶部重墨腕表遥测栏 -->
      <header class="e2-topbar">
        <div class="e2-topbar-left">
          <span class="e2-pill e2-pill-clock">${esc(eng.formatWatchTime())}</span>
          <span class="e2-pill ${S.difficulty === 'C+' ? 'e2-pill-danger' : 'e2-pill-cyan'}">难度 ${esc(S.difficulty)}</span>
          <span class="e2-pill">${roundLabels[S.round] || ''}</span>
          <span class="e2-loc-tag">区域：<b>${esc(eng.getRoomName(S.room))}</b></span>
        </div>

        <div class="e2-topbar-right">
          <span class="e2-pill ${tideCleared ? 'e2-pill-ok' : 'e2-pill-amber'}">
            潮位 ${S.tideMeters.toFixed(2)}m / 暗礁 ${S.reefThreshold.toFixed(1)}m ${tideCleared ? '▲可越礁' : '▼搁浅区'}
          </span>
          <span class="e2-pill ${S.hp <= 35 ? 'e2-pill-danger' : 'e2-pill-ok'}">
            HP ${S.hp}/${S.maxHp}${S.bleeding ? ' 🩸渗血' : ''}
          </span>
          ${hasPastHistory ? `<button type="button" onclick="window.UI.openHistory()" class="e2-btn e2-btn-sm">📜 前情</button>` : ''}
          <button type="button" onclick="window.UI.togglePace()" class="e2-btn e2-btn-sm">${!global.AudioEngine || global.AudioEngine.paceEnabled ? '📖 逐段' : '⚡ 全显'}</button>
          <button type="button" onclick="window.UI.toggleAudio()" class="e2-btn e2-btn-sm">${global.AudioEngine && global.AudioEngine.sfxEnabled ? '🔊 音效开' : '🔇 静音'}</button>
          <a href="../index.html" class="e2-btn e2-btn-sm e2-btn-ghost">主终端</a>
        </div>
      </header>

      <!-- 主体双栏 -->
      <div class="e2-stage-grid">
        <main class="e2-narrative-col">
          ${S.toast ? `
          <div class="e2-toast" style="margin:12px 16px 0;">
            <span>${esc(S.toast)}</span>
            <button type="button" onclick="window.UI.clearToast()">✕</button>
          </div>` : ''}

          <div id="story-feed" ${hasMoreBeats ? 'onclick="window.UI.nextBeat()"' : ''} class="e2-feed e2-scroll ${hasMoreBeats ? 'is-clickable' : ''}">
            ${S.sceneTitle ? `
            <div class="e2-scene-banner">
              <span>◈ ${esc(S.sceneTitle)}</span>
              <span class="e2-mono">${visibleItems.length} / ${totalSceneItems}</span>
            </div>` : ''}
            ${visibleItems.map((item, idx) => renderLogItem(item, idx === visibleItems.length - 1)).join('')}
          </div>

          <section class="e2-action-dock e2-scroll">
            ${hasMoreBeats
              ? `<div class="e2-beat-bar">
                  <button type="button" onclick="window.UI.nextBeat()" class="e2-btn e2-btn-amber e2-flex-1">
                    <span>点击继续推进叙事（或按 Space / Enter）</span>
                    <span class="e2-mono">余 ${remainingBeats} 段 ▾</span>
                  </button>
                  <button type="button" onclick="window.UI.revealAll()" class="e2-btn e2-btn-ghost">展开本幕</button>
                </div>`
              : (S.pendingChoices && S.pendingChoices.length > 0
                  ? `<div class="e2-choice-stack">
                      ${S.pendingChoices.map(c => `
                        <button type="button" onclick="window.UI.dispatchStory('${esc(c.action)}')" class="e2-choice-btn">
                          ▸ ${esc(c.label)}
                        </button>`).join('')}
                    </div>`
                  : renderFreeActionBar(S, wbId))}
          </section>
        </main>

        <!-- 右侧情报、潮汐标尺与船坞六区拓扑 -->
        <aside class="e2-sidebar e2-scroll">
          ${renderHarborTopologyAndTide(S)}
          ${renderMiracleTracker(S)}
          ${renderInventoryAndDocs(S)}
          ${renderNpcRoster(S)}
        </aside>
      </div>

      ${S.activeCrisis ? renderCrisisOverlay(S) : ''}
      ${S.modal ? renderModal(S) : ''}
    </div>`;
  }

  function renderLogItem(item, isLatest) {
    const cls = isLatest ? ' is-latest' : '';
    if (item.type === 'broadcast') {
      return `
      <div class="e2-log e2-log-broadcast${cls}">
        <div class="e2-log-meta"><span>◈ DEATH EXAM TERMINAL BROADCAST</span><span>[${esc(item.time)}]</span></div>
        <div>${esc(item.text)}</div>
      </div>`;
    }
    if (item.type === 'dialog') {
      const pSrc = item.portrait
        ? resolvePortrait(item.portrait, item.emotion || 'calm')
        : (item.speaker && item.speaker.includes('方锐') ? resolvePortrait('fang', item.emotion || 'tense') : '');
      return `
      <div class="e2-log e2-log-dialog${cls}">
        ${pSrc ? `<img src="${pSrc}" onerror="this.style.display='none'" alt="" class="e2-dialog-avatar" />` : `<div class="e2-dialog-avatar e2-avatar-fallback">${esc((item.speaker || '考')[0])}</div>`}
        <div class="e2-dialog-body">
          <div class="e2-dialog-head"><span>${esc(item.speaker || '')}</span><span class="e2-mono">${esc(item.time)}</span></div>
          <p>${esc(item.text)}</p>
        </div>
      </div>`;
    }
    if (item.type === 'danger') {
      return `<div class="e2-log e2-log-danger${cls}"><span class="e2-mono">[${esc(item.time)}]</span> ${esc(item.text)}</div>`;
    }
    if (item.type === 'evidence') {
      return `<div class="e2-log e2-log-evidence${cls}"><span class="e2-mono">[${esc(item.time)}]</span> ${esc(item.text)}</div>`;
    }
    if (item.type === 'system') {
      return `<div class="e2-log e2-log-system${cls}"><span class="e2-mono">[${esc(item.time)}]</span> ${esc(item.text)}</div>`;
    }
    return `<div class="e2-log e2-log-narration${cls}"><span class="e2-mono e2-muted">${esc(item.time)}</span> ${esc(item.text)}</div>`;
  }

  function renderFreeActionBar(S, wbId) {
    const eng = E();
    const btns = [];

    btns.push(`<button type="button" onclick="window.UI.searchRoom()" class="e2-btn">🔍 勘查本区细节与物资</button>`);

    if (wbId && WBS()[wbId]) {
      const shortWb = WBS()[wbId].title.split('·')[1] || WBS()[wbId].title;
      btns.push(`<button type="button" onclick="window.UI.openWorkbench('${wbId}')" class="e2-btn e2-btn-amber">🛠 现场机关台：${esc(shortWb.trim())}</button>`);
    }

    // 保护期零空气墙拦截方锐（04:20 = 260s 前全程可用！）
    if (S.phase === 'protect' && !S.flags.fang_intercepted_early && !S.flags.fang_puddle_triggered) {
      btns.push(`<button type="button" onclick="window.UI.interceptFang()" class="e2-btn e2-btn-cyan">⚡ 借口查救生艇油箱 · 把方锐拉离东侧黑水洼</button>`);
    }

    // 与存活队友对话
    Object.values(S.npcs).forEach(n => {
      if (!n.alive) return;
      if (S.phase === 'protect' || n.room === S.room || n.id !== 'fang') {
        btns.push(`<button type="button" onclick="window.UI.talkNpc('${n.id}')" class="e2-btn e2-btn-ghost">💬 联络${esc(n.name)}</button>`);
      }
    });

    // 本区地面遗留物拾取
    const drops = S.roomDrops[S.room] || [];
    drops.forEach(itemId => {
      const it = DATA().ITEMS[itemId];
      if (it) {
        btns.push(`<button type="button" onclick="window.UI.pickupDrop('${itemId}')" class="e2-btn e2-btn-ghost">📥 拾取：${esc(it.name)}</button>`);
      }
    });

    // 治疗喷雾
    if (eng.hasItem('med_spray') && (S.bleeding || S.hp < S.maxHp)) {
      btns.push(`<button type="button" onclick="window.UI.useConsumable('med_spray')" class="e2-btn e2-btn-ok">🩹 喷涂止血喷雾 (+45 HP)</button>`);
    }

    // 第一轮考题填报
    if (S.round >= 1 && !S.roundDone[1]) {
      btns.push(`<button type="button" onclick="window.UI.openRound1Modal()" class="e2-btn e2-btn-cyan">📝 填报第一轮《黑水源头》答案</button>`);
    }

    // 提前推进潮汐或开启阶段节点
    if (S.phase !== 'protect' && S.round === 1 && S.elapsedMin < 35) {
      btns.push(`<button type="button" onclick="window.UI.waitTide()" class="e2-btn e2-btn-ghost">🌊 屏息候潮 (+12 分钟)</button>`);
    } else if (S.phase === 'protect') {
      btns.push(`<button type="button" onclick="window.UI.waitTide()" class="e2-btn e2-btn-ghost">⏳ 原地警戒 (+70 秒)</button>`);
    } else if (S.round >= 2 && !S.flags.act2_resolved) {
      btns.push(`<button type="button" onclick="window.UI.triggerAct2()" class="e2-btn e2-btn-crimson">⚔️ 迎击廊桥黑潮异动（进入第二幕）</button>`);
    } else if (S.flags.act2_resolved && S.tideMeters < S.reefThreshold) {
      btns.push(`<button type="button" onclick="window.UI.waitTide()" class="e2-btn e2-btn-amber">🌊 死守泊位等待满潮越过 3.2m 暗礁 (+12 分钟)</button>`);
    }

    if (S.flags.act2_resolved && S.tideMeters >= S.reefThreshold) {
      btns.push(`<button type="button" onclick="window.UI.launchEscape()" class="e2-btn e2-btn-crimson">🚤 潮位已越过 3.2m 暗礁 · 立即点火冲出防波堤！</button>`);
    }

    return `
      <div class="e2-action-wrap">${btns.join('')}</div>
      <div class="e2-action-hint">提示：点击右侧【船坞六区拓扑图】相邻节点即可移动；所有原件与机关均无空气墙限制。</div>
    `;
  }

  // ================= 3. 六区重墨拓扑图 + 实时潮位标尺 =================
  function renderHarborTopologyAndTide(S) {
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

    const tidePct = Math.max(5, Math.min(100, Math.round((S.tideMeters / 4.0) * 100)));
    const reefPct = Math.round((3.2 / 4.0) * 100);

    return `
    <div class="e2-side-card">
      <div class="e2-side-head">
        <span>船坞六区拓扑 · 点击移动</span>
        <span class="e2-mono ${S.tideMeters >= 3.2 ? 'e2-txt-ok' : 'e2-txt-amber'}">潮位 ${S.tideMeters.toFixed(2)}m</span>
      </div>

      <div class="e2-map-row">
        <div class="e2-map-box">
          <svg viewBox="0 0 100 100" class="e2-map-svg">
            ${edges.map(([a, b]) => {
              const ra = rooms[a], rb = rooms[b];
              return `<line x1="${ra.x}" y1="${ra.y}" x2="${rb.x}" y2="${rb.y}" stroke="rgba(111,216,234,0.26)" stroke-width="0.9" />`;
            }).join('')}
            ${Object.values(rooms).map(r => {
              const isHere = S.room === r.id;
              const isNeighbor = rooms[S.room]?.neighbors.includes(r.id);
              const fill = isHere ? '#c93842' : (isNeighbor ? '#15232d' : '#0e1319');
              const stroke = isHere ? '#ffd28a' : (isNeighbor ? '#6fd8ea' : 'rgba(255,255,255,0.22)');
              return `
              <g class="e2-map-node" onclick="window.UI.moveTo('${r.id}')">
                <rect x="${r.x - 14}" y="${r.y - 5.5}" width="28" height="11" rx="2" fill="${fill}" stroke="${stroke}" stroke-width="${isHere ? '1.1' : '0.65'}" />
                <text x="${r.x}" y="${r.y + 1.4}" text-anchor="middle" fill="${isHere ? '#fff' : '#d8e4ec'}" font-size="3.3" font-weight="${isHere ? '700' : '500'}">${esc(r.short)}</text>
              </g>`;
            }).join('')}
          </svg>
        </div>

        <!-- 实时水位与 3.2m 暗礁标尺 -->
        <div class="e2-tide-gauge" title="外海鬼牙暗礁顶高 3.2m，仅满潮高于 3.2m 时救生艇可安全越礁">
          <div class="e2-tide-bar">
            <div class="e2-tide-fill" style="height:${tidePct}%;"></div>
            <div class="e2-reef-line" style="bottom:${reefPct}%;"><span>3.2m礁</span></div>
          </div>
          <div class="e2-tide-cap e2-mono">${S.tideMeters.toFixed(1)}m</div>
        </div>
      </div>
    </div>`;
  }

  function renderMiracleTracker(S) {
    const c1 = S.npcs.fang.savedClean && !S.npcs.fang.parasitized;
    const c2 = S.wb.pumpDisabled;
    const c3 = S.wb.hoseRepaired;
    const c4 = S.wb.pulleyRigged && S.wb.slipknotTiedToBoat;

    return `
    <div class="e2-side-card">
      <div class="e2-side-head">
        <span>船坞生路态势核查</span>
        <span class="e2-mono e2-muted">${E().isMiracleReady() ? '✨ 零牺牲闭环就绪' : '实时态势'}</span>
      </div>
      <div class="e2-check-grid">
        <div class="e2-check-item ${c1 ? 'is-done' : (S.npcs.fang.parasitized ? 'is-fail' : '')}">
          <span>① 内部隐患</span><b>${c1 ? '方锐已救净' : (S.npcs.fang.parasitized ? '腕伤潜伏中' : '保护期观察')}</b>
        </div>
        <div class="e2-check-item ${c2 ? 'is-done' : (S.wb.pumpStarted ? 'is-fail' : '')}">
          <span>② 泵房震源</span><b>${c2 ? '铜栓已拔断' : (S.wb.pumpStarted ? '巨泵轰鸣中' : '待断电锁死')}</b>
        </div>
        <div class="e2-check-item ${c3 ? 'is-done' : ''}">
          <span>③ 救生快艇</span><b>${c3 ? (S.wb.enginePreheated ? '已补漏+预热' : '油管已密封') : '油管待检修'}</b>
        </div>
        <div class="e2-check-item ${c4 ? 'is-done' : ''}">
          <span>④ 20秒外闸</span><b>${c4 ? '80kg滑轮就绪' : (S.wb.pulleyRigged ? '待系船尾缆' : '需活人死按')}</b>
        </div>
      </div>
    </div>`;
  }

  function renderInventoryAndDocs(S) {
    const items = DATA().ITEMS;
    const docs = DOCS();
    return `
    <div class="e2-side-card">
      <div class="e2-side-head">
        <span>战术背囊 (${S.bag.length}/${S.bagCap})</span>
        <span class="e2-mono e2-muted">余分 ${S.carryPoints}</span>
      </div>
      <div class="e2-tag-list">
        ${S.bag.length === 0
          ? '<span class="e2-muted">空</span>'
          : S.bag.map(id => {
              const it = items[id];
              return `<span class="e2-item-chip" title="${esc(it?.desc || '')}">
                ${esc(it?.name || id)}
                <button type="button" onclick="window.UI.dropItem('${id}')" title="暂放本区地面">×</button>
              </span>`;
            }).join('')}
      </div>

      ${S.evidence.length ? `
      <div class="e2-sub-divider">关键物证与奇物（不占格）</div>
      <div class="e2-tag-list">
        ${S.evidence.map(id => `<span class="e2-ev-chip" title="${esc(items[id]?.desc || '')}">${esc(items[id]?.name || id)}</span>`).join('')}
      </div>` : ''}

      <div class="e2-sub-divider">原件档案夹（零高亮 · 亲手翻背查验）</div>
      <div class="e2-doc-list">
        ${S.docs.length === 0
          ? '<div class="e2-muted">尚未搜获船坞水文/医疗原件</div>'
          : S.docs.map(docId => {
              const d = docs[docId];
              return `<button type="button" onclick="window.UI.openDoc('${docId}')" class="e2-doc-btn">
                <span>📜 ${esc(d.title)}</span><span class="e2-mono">翻阅 →</span>
              </button>`;
            }).join('')}
      </div>
    </div>`;
  }

  function renderNpcRoster(S) {
    const rooms = DATA().ROOMS;
    return `
    <div class="e2-side-card">
      <div class="e2-side-head"><span>同场考生状态</span><span class="e2-mono">4 人合作场</span></div>
      <div class="e2-npc-list">
        ${Object.values(S.npcs).map(n => {
          const pSrc = resolvePortrait(n.id, n.alive ? n.emotion : 'injured');
          const loc = rooms[n.room]?.short || n.room;
          return `
          <div class="e2-npc-row ${n.alive ? '' : 'is-dead'}">
            ${pSrc ? `<img src="${pSrc}" onerror="this.style.display='none'" alt="" class="e2-npc-avatar" />` : `<div class="e2-npc-avatar e2-avatar-fallback">${esc(n.name[0])}</div>`}
            <div class="e2-npc-info">
              <div class="e2-npc-top">
                <b>${esc(n.name)} <span class="e2-mono e2-muted">${esc(n.code)}</span></b>
                <span class="e2-mono ${n.alive ? 'e2-txt-cyan' : 'e2-txt-danger'}">${n.alive ? loc : '已阵亡'}</span>
              </div>
              <div class="e2-muted">${esc(n.role)}</div>
            </div>
          </div>`;
        }).join('')}
      </div>
    </div>`;
  }

  // ================= 4. Style-1 速度线 Cut-in 秒级危机反应窗 =================
  function renderCrisisOverlay(S) {
    const c = S.activeCrisis;
    if (!c) return '';
    const cutinSrc = resolveCutinImg(c.id);
    const pct = Math.max(0, Math.min(100, Math.round((c.secondsLeft / c.maxSeconds) * 100)));

    return `
    <div class="e2-modal-mask is-crisis">
      <div class="e2-crisis-box">
        ${cutinSrc ? `<div class="e2-cutin-strip"><img src="${cutinSrc}" onerror="this.parentElement.style.display='none'" alt="" /></div>` : ''}
        <div class="e2-crisis-head">
          <span class="e2-badge e2-badge-crimson">⚡ 秒级生死反应窗</span>
          <span class="e2-crisis-timer e2-mono">${c.secondsLeft}s</span>
        </div>
        <div class="e2-crisis-bar"><div style="width:${pct}%;"></div></div>
        <h3 class="e2-crisis-title">${esc(c.title)}</h3>
        <p class="e2-crisis-desc">${esc(c.desc)}</p>
        <div class="e2-choice-stack">
          ${c.options.map(opt => `
            <button type="button" ${opt.enabled ? `onclick="window.UI.resolveCrisis('${opt.id}')"` : 'disabled'} class="e2-crisis-opt">
              <div>
                <strong>${esc(opt.label)}</strong>
                ${opt.reason ? `<div class="e2-muted" style="margin-top:3px;">${esc(opt.reason)}</div>` : ''}
              </div>
              <span class="e2-mono e2-badge">${esc(opt.badge || '')}</span>
            </button>`).join('')}
        </div>
      </div>
    </div>`;
  }

  // ================= 5. 原件翻验台 / 物理机关台 / 第一轮填报弹窗 =================
  function renderModal(S) {
    const m = S.modal;
    if (!m) return '';

    if (m.type === 'doc') {
      const d = DOCS()[m.id];
      if (!d) return '';
      const pageIdx = m.pageIdx || 0;
      const page = d.pages[pageIdx] || d.pages[0];
      const locked = page.hiddenUntilFlag && !S.flags[page.hiddenUntilFlag];

      return `
      <div class="e2-modal-mask" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="e2-modal-card">
          <div class="e2-head-row">
            <div>
              <div class="e2-eyebrow">ORIGINAL DOCUMENT INSPECTOR // 零高亮原件翻验</div>
              <h3 class="e2-card-title">${esc(d.title)}</h3>
              <p class="e2-muted">${esc(d.subtitle)}</p>
            </div>
            <button type="button" onclick="window.UI.closeModal()" class="e2-btn e2-btn-sm">关闭 ✕</button>
          </div>

          <div class="e2-tab-row">
            ${d.pages.map((p, idx) => `
              <button type="button" onclick="window.UI.setDocPage(${idx})" class="e2-tab-btn ${idx === pageIdx ? 'is-active' : ''}">
                ${esc(p.label)}
              </button>`).join('')}
          </div>

          <div class="e2-doc-paper">
            ${locked
              ? `<p class="e2-txt-amber">🔒 ${esc(page.lockedHint)}</p>`
              : page.body.map(line => `<p>${esc(line)}</p>`).join('')}
          </div>

          ${d.inspectActions && d.inspectActions.length ? `
          <div class="e2-btn-row">
            ${d.inspectActions.map(ia => `
              <button type="button" onclick="window.UI.runDocAction('${ia.action}')" class="e2-btn e2-btn-amber">
                🔎 ${esc(ia.label)}
              </button>`).join('')}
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
      <div class="e2-modal-mask" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="e2-modal-card">
          <div class="e2-head-row">
            <div>
              <div class="e2-eyebrow">PHYSICAL WORKBENCH // 零空气墙现场机关拆解</div>
              <h3 class="e2-card-title">${esc(wb.title)}</h3>
              <p class="e2-muted">${esc(wb.subtitle)}</p>
            </div>
            <button type="button" onclick="window.UI.closeModal()" class="e2-btn e2-btn-sm">收起 ✕</button>
          </div>

          <div class="e2-tab-row">
            ${wb.parts.map(p => `
              <button type="button" onclick="window.UI.setWbPart('${p.id}')" class="e2-tab-btn ${p.id === part.id ? 'is-active' : ''}">
                ${esc(p.name)}
              </button>`).join('')}
          </div>

          <div class="e2-doc-paper">
            <p>${esc(part.desc)}</p>
          </div>

          <div class="e2-choice-stack">
            ${actions.map(a => `
              <button type="button" onclick="window.UI.execWb('${wb.id}', '${part.id}', '${a.id}')" class="e2-choice-btn ${a.danger ? 'is-danger' : ''}">
                ▸ ${esc(a.label)}
              </button>`).join('')}
          </div>
        </div>
      </div>`;
    }

    if (m.type === 'r1_answer') {
      return `
      <div class="e2-modal-mask" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="e2-modal-card">
          <div class="e2-head-row">
            <div>
              <div class="e2-eyebrow">ROUND 01 DEDUCTION // 腕表补全填报</div>
              <h3 class="e2-card-title">第一轮考题：船坞黑水与船员失踪的真正源头</h3>
            </div>
            <button type="button" onclick="window.UI.closeModal()" class="e2-btn e2-btn-sm">取消</button>
          </div>
          <div class="e2-choice-stack">
            <button type="button" onclick="window.UI.submitR1('oil_toxin')" class="e2-choice-btn">▸ 远洋油轮重油泄漏引发的有毒硫化氢毒雾</button>
            <button type="button" onclick="window.UI.submitR1('deep_leviathan')" class="e2-choice-btn">▸ 潜伏于三号干船坞水下的深海巨型触手海怪</button>
            <button type="button" onclick="window.UI.submitR1('parasite_filament')" class="e2-choice-btn">▸ 深海血管拟态黑丝共生体（经开放伤口侵入静脉潜伏，惧火畏震）</button>
          </div>
        </div>
      </div>`;
    }

    if (m.type === 'history') {
      return `
      <div class="e2-modal-mask" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="e2-modal-card">
          <div class="e2-head-row">
            <h3 class="e2-card-title">📜 船坞行动全程回看</h3>
            <button type="button" onclick="window.UI.closeModal()" class="e2-btn e2-btn-sm">关闭 ✕</button>
          </div>
          <div class="e2-feed e2-scroll" style="max-height:60vh;">
            ${S.history.map(item => renderLogItem(item, false)).join('')}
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

  // ================= 6. 考后 72 小时死考空间 · 不杀守御剑道立誓 & 主大厅无缝桥接 =================
  function renderSpaceHall(S) {
    const st = S.settlement;
    const isMiracle = st.worldline === 'old_squad_survives';
    const ed = S.hallEdition || 'numinous';
    const items = DATA().SPACE_SHOP_ITEMS;
    const cutinPlayer = '../sim/assets/portraits/cutin_player.webp';

    return `
    <div class="e2-shell e2-scroll">
      <img src="${resolveHallImg(ed)}" onerror="this.style.display='none'" alt="" class="e2-bg-img" style="opacity:0.72;" />
      <div class="e2-bg-scrim"></div>

      <div class="e2-space-grid">
        <!-- 左栏：账单清算、空房间立誓与主终端桥接 -->
        <div class="e2-space-col">
          <div class="e2-ink-card">
            <div class="e2-cutin-strip" style="margin-bottom:12px;">
              <img src="${cutinPlayer}" onerror="this.parentElement.style.display='none'" alt="" />
            </div>
            <div class="e2-eyebrow">CRIMSON VORTEX SETTLEMENT // 第二场清算完毕</div>
            <h2 class="e2-title-lg">${esc(st.rank)}</h2>
            <p class="e2-sub" style="margin-top:6px;">${esc(st.rankDesc)}</p>

            <div class="e2-bill-grid">
              <span>三轮考核基础分</span><b class="e2-mono">+${st.base}</b>
              <span>侦察、机关与破局贡献</span><b class="e2-mono e2-txt-ok">+${st.bonus}</b>
              <span>首考跨场结余带入</span><b class="e2-mono">+${st.carry}</b>
              <span>死考空间强制基础费</span><b class="e2-mono e2-txt-danger">-${st.fee}</b>
              <span>白光躯体修复清算</span><b class="e2-mono e2-txt-danger">-${st.repair}</b>
              <div class="e2-bill-total">
                <span>当前可用积分（✨ C 级查看权限已解锁）</span>
                <strong class="e2-mono">${S.points} 分</strong>
              </div>
            </div>
          </div>

          <div class="e2-ink-card">
            <div class="e2-side-head">
              <span>72 小时休整 · 剑道立誓与新人降临</span>
              <span class="e2-mono e2-txt-amber">休整点 ${S.restAP}/4</span>
            </div>

            ${S.spaceNote ? `<div class="e2-doc-paper" style="margin-bottom:10px;"><p>${esc(S.spaceNote)}</p></div>` : ''}

            <div class="e2-choice-stack">
              <button type="button" onclick="window.UI.takeVow()" ${S.flags.vow_taken ? 'disabled' : ''} class="e2-choice-btn">
                ${S.flags.vow_taken ? '✓ 已立誓【古典不杀守御剑道】（WIL +2）' : '⚔️ 擦净缺口旧剑黑血 · 立下《列子·宵练》“不杀守御剑道”之誓'}
              </button>
              <button type="button" onclick="window.UI.spaceRest('doors')" ${S.restAP <= 0 ? 'disabled' : ''} class="e2-choice-btn">
                🚪 走向半圆弧廊查看周衡与陈默的私人房门 (-1 AP)
              </button>
              <button type="button" onclick="window.UI.spaceRest('practice')" ${S.restAP <= 0 ? 'disabled' : ''} class="e2-choice-btn">
                🧘 进入私人训练室演练守御剑幕与收剑步法 (-1 AP)
              </button>
              <button type="button" onclick="window.UI.spaceRest('arrival')" ${S.restAP <= 0 ? 'disabled' : ''} class="e2-choice-btn">
                ✨ 72小时归零 · 见证五道白光降临（严辞、陆烬、许檀入驻）(-1 AP)
              </button>
              <button type="button" onclick="window.UI.enterExam3()" class="e2-btn e2-btn-amber" style="padding:12px 16px;justify-content:center;font-size:13px;">
                🚄 携本场世界线与剑修构筑 · 直入第三场《坠星列车》（迎战严辞、陆烬、许檀）→
              </button>
              <button type="button" onclick="window.UI.syncAndEnterMainHall()" class="e2-btn e2-btn-crimson" style="padding:12px 16px;justify-content:center;font-size:13px;">
                🌀 同步剑修构筑与积分 · 踏入深红漩涡主终端（会合严辞小队）→
              </button>
            </div>

            <div class="e2-head-row" style="margin-top:12px;padding-top:10px;border-top:1px solid rgba(255,255,255,0.1);">
              <div class="e2-btn-row">
                <button type="button" onclick="window.UI.setHallEdition('judgment')" class="e2-btn e2-btn-sm ${ed === 'judgment' ? 'e2-btn-amber' : 'e2-btn-ghost'}">A 即梦</button>
                <button type="button" onclick="window.UI.setHallEdition('numinous')" class="e2-btn e2-btn-sm ${ed === 'numinous' ? 'e2-btn-amber' : 'e2-btn-ghost'}">B MJ</button>
              </div>
              <button type="button" onclick="window.UI.restartExam()" class="e2-btn e2-btn-sm e2-btn-ghost">
                ${isMiracle ? '重开本场（体验基准独活线）' : '二周目挑战【逆转黑潮·救下老队】'}
              </button>
            </div>
          </div>
        </div>

        <!-- 右栏：深红旋涡守御剑修专场兑换 -->
        <div class="e2-space-col">
          <div class="e2-ink-card" style="height:100%;display:flex;flex-direction:column;">
            <div class="e2-eyebrow">CRIMSON VORTEX EXCHANGE // 真实对接 500 项主商城编号</div>
            <h3 class="e2-title-lg" style="margin-bottom:4px;">深红旋涡兑换光幕（守御剑修成型期）</h3>
            <p class="e2-muted" style="margin-bottom:12px;">此处兑换的《宵练剑意 (C001)》《闭以金关·画地界 (C005)》等条目将在点击左侧同步按钮后 1:1 带入主终端与 2.5D 考场！</p>

            <div class="e2-shop-grid e2-scroll">
              ${items.map(it => {
                const owned = S.shopOwned.includes(it.id);
                const canBuy = !owned && S.points >= it.price;
                return `
                <div class="e2-shop-card ${it.featured ? 'is-featured' : ''} ${owned ? 'is-owned' : ''}">
                  <div class="e2-shop-top">
                    <div>
                      <span class="e2-badge ${it.tier === 'C' ? 'e2-badge-cyan' : ''}">${it.tier}级</span>
                      <strong>${esc(it.name)}</strong>
                    </div>
                    <span class="e2-mono e2-txt-amber">${it.price}分</span>
                  </div>
                  <p class="e2-shop-desc">${esc(it.desc)}</p>
                  <div class="e2-shop-foot">
                    <span class="e2-mono e2-muted">${esc(it.cat)} · ${it.id}</span>
                    ${owned
                      ? '<span class="e2-txt-ok e2-mono">✓ 已纳入构筑</span>'
                      : `<button type="button" onclick="window.UI.buySpaceItem('${it.id}')" ${canBuy ? '' : 'disabled'} class="e2-btn e2-btn-sm e2-btn-crimson">触碰兑换</button>`}
                  </div>
                </div>`;
              }).join('')}
            </div>
          </div>
        </div>
      </div>
    </div>`;
  }

  // ================= 7. 死亡/抹杀画面 =================
  function renderGameOver(S) {
    return `
    <div class="e2-shell" style="display:flex;align-items:center;justify-content:center;padding:24px;">
      <div class="e2-ink-card" style="max-width:540px;text-align:center;">
        <div class="e2-eyebrow" style="color:#ff4d5e;">GLOBAL DEATH EXAM // CANDIDATE TERMINATED</div>
        <h2 class="e2-title-xl" style="color:#ffd4d8;margin-top:6px;">考生 CN-09471 已葬身黑潮</h2>
        <p class="e2-sub" style="margin:14px 0 20px;line-height:1.75;color:#cfd8e0;">${esc(S.gameOverReason || '冰冷粘稠的黑色潮水吞没了三号干船坞。')}</p>
        <div class="e2-btn-row" style="justify-content:center;">
          <button type="button" onclick="window.UI.restartExam()" class="e2-btn e2-btn-crimson">重新挑战《黑水船坞》</button>
          <a href="../index.html" class="e2-btn e2-btn-ghost">返回深红漩涡主终端</a>
        </div>
      </div>
    </div>`;
  }

  // ================= 导出 UI 交互接口 =================
  global.UI = {
    render,
    onImgError(el, sceneKey) {
      const src = el.getAttribute('src');
      if (src) missingAssets.add(src);
      const next = resolveSceneImg(sceneKey || 'drydock_3');
      if (next && next !== src) {
        el.src = next;
      } else {
        el.onerror = null;
        el.src = 'assets/scenes/exam1_canal.webp';
      }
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
