// ============================================================================
// 《全球死考 · 第三场：坠星列车》v1.0 — Style-1 怪谈重墨赛璐璐 UI 控制器
// 严格对齐 Art Bible v1.0（边狱巴士 × Hades 粗黑线稿、死黑硬影、冷青/锈金/威胁红三色、纯实色重墨）
// ============================================================================
(function (global) {
  'use strict';

  const E = () => global.EXAM3_ENGINE;
  const SRef = () => global.EXAM3_ENGINE.S;
  const DATA = () => global.EXAM3_DATA;
  const DOCS = () => global.EXAM3_DOCS;
  const WBS = () => global.EXAM3_WORKBENCHES;

  const missingAssets = new Set();

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function resolveSceneImg(sceneKey) {
    const m = global.AV_MANIFEST_E3 && global.AV_MANIFEST_E3.scenes;
    const list = (m && m[sceneKey]) || [];
    for (let i = 0; i < list.length; i++) {
      if (list[i] && !missingAssets.has(list[i])) return list[i];
    }
    return 'assets/exam3/scene_pod_cabin.webp';
  }

  function resolvePortrait(npcId) {
    const m = global.AV_MANIFEST_E3 && global.AV_MANIFEST_E3.portraits;
    const pack = m && m[npcId];
    if (!pack) return '';
    const candidates = Array.isArray(pack) ? pack : [pack];
    for (let i = 0; i < candidates.length; i++) {
      if (candidates[i] && !missingAssets.has(candidates[i])) return candidates[i];
    }
    return '';
  }

  function resolveCutinImg(crisisId) {
    const m = global.AV_MANIFEST_E3 && global.AV_MANIFEST_E3.cutins;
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
      pod_6: 'wb_porthole_physics',
      pod_5: 'wb_bus_port',
      pod_4: 'wb_pod4_hatch',
      pod_2: 'wb_pod2_seal'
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

  // ================= 1. 入场构筑选择 & 黑水船坞跨场继承页 =================
  function renderLoadoutSelect(S) {
    const presets = DATA().LOADOUT_PRESETS;
    const bgSrc = resolveSceneImg('pod_cabin');
    const isMiracleBridge = S.bridgeSnapshot && S.bridgeSnapshot.worldline === 'old_squad_survives';

    return `
    <div class="e3-shell e3-scroll">
      <img src="${bgSrc}" onerror="window.UI.onImgError(this, 'pod_cabin')" alt="" class="e3-bg-img" />
      <div class="e3-bg-scrim"></div>

      <div class="e3-center-wrap">
        <div class="e3-ink-card e3-max-lg">
          <div class="e3-head-row">
            <div>
              <div class="e3-eyebrow">GLOBAL DEATH EXAM // SEASON 01 · EXAM 03</div>
              <h1 class="e3-title-xl">坠星列车 · 轨道折环</h1>
              <p class="e3-sub">老带新匹配场（你的第 3 场 ＝ 严辞、陆烬、许檀的第 1 场）· 十分钟新人保护期 · 15分钟90°旋转折舱 × 一剑断缆四人建队</p>
            </div>
            <div class="e3-btn-row">
              <a href="exam2_blackwater_dock.html" class="e3-btn e3-btn-ghost">上一场·黑水船坞</a>
              <a href="../legacy.html" class="e3-btn e3-btn-ghost">旧版大厅</a>
              <a href="../index.html" class="e3-btn e3-btn-ghost">深红漩涡主终端</a>
            </div>
          </div>

          ${S.toast ? `<div class="e3-toast"><span>${esc(S.toast)}</span><button type="button" onclick="window.UI.clearToast()">✕</button></div>` : ''}

          ${S.bridgeSnapshot ? `
          <div class="e3-inherit-banner">
            <div class="e3-inherit-top">
              <div>
                <span class="e3-badge ${isMiracleBridge ? 'e3-badge-gold' : 'e3-badge-cyan'}">
                  ${isMiracleBridge ? '✨ 已检测到《黑水船坞》隐藏世界线：逆转黑潮·老队存续' : '⚔️ 已检测到《黑水船坞》通关档案：独活立誓·守御剑修'}
                </span>
                <h2 class="e3-card-title" style="margin-top:6px;">继承第 2 场存档直接入场（带入结余 ${S.carryPoints} 分）</h2>
                <p class="e3-muted">
                  继承世界线：${isMiracleBridge ? '周衡与陈默全员生还，将在 7～8 号尾舱与你隔空协战' : '老队覆灭后独自立誓不杀守御剑道，单枪匹马迎接五名零分新人'} ｜ 已兑武装：${S.shopOwned.length ? S.shopOwned.map(esc).join('、') : '入场自动补配 C002 旧青铜法剑与 C001 宵练剑意'}
                </p>
              </div>
              <button type="button" onclick="window.UI.chooseLoadout('inherit')" class="e3-btn e3-btn-crimson">
                携船坞档案踏入列车 →
              </button>
            </div>
          </div>` : ''}

          <div class="e3-section-label">或直接选择三场老兵预设构筑（含双世界线体验）：</div>
          <div class="e3-preset-grid">
            ${presets.map(p => {
              const pAvatar = p.worldline === 'old_squad_survives'
                ? 'assets/portraits/zhou_calm.webp'
                : '../sim/assets/portraits/yanci.webp';
              return `
              <button type="button" onclick="window.UI.chooseLoadout('${p.id}')" class="e3-preset-card">
                <img src="${pAvatar}" onerror="this.style.display='none'" alt="" class="e3-preset-avatar" />
                <div class="e3-preset-body">
                  <div class="e3-preset-tag">${esc(p.tag)}</div>
                  <div class="e3-preset-name">${esc(p.name)}</div>
                  <p class="e3-preset-desc">${esc(p.summary)}</p>
                  <div class="e3-preset-items">随身：${p.items.map(id => esc(DATA().ITEMS[id]?.name || id)).join(' · ')}</div>
                  <div class="e3-preset-note">${esc(p.note)}</div>
                </div>
              </button>`;
            }).join('')}
          </div>
        </div>
      </div>
    </div>`;
  }

  // ================= 2. 轨道折环实景主界面 =================
  function renderPlayScreen(S) {
    const eng = E();
    const room = DATA().ROOMS[S.room] || DATA().ROOMS.pod_6;
    const sceneSrc = resolveSceneImg(room.sceneKey);
    const wbId = getRoomWorkbenchId(S.room);
    const visibleItems = eng.getVisibleSceneItems();
    const totalSceneItems = eng.getCurrentSceneItems().length;
    const hasMoreBeats = eng.hasUnrevealedBeats();
    const remainingBeats = Math.max(0, totalSceneItems - visibleItems.length);
    const hasPastHistory = (S.sceneStartIdx || 0) > 0;

    const roundLabels = {
      0: '保护期 · 10:00 勘察窗',
      1: `第一轮 · 安全车厢 (${S.roundDone[1] ? '✓已锁定' : '20分'})`,
      2: `第二轮 · 脱轨真因 (${S.roundDone[2] ? '✓已破译' : '25分'})`,
      3: '第三轮 · 4号顶环脱离 (35分)'
    };

    const foldReady = S.foldAngle === 90;

    return `
    <div class="e3-play-root">
      <img src="${sceneSrc}" onerror="window.UI.onImgError(this, '${room.sceneKey}')" alt="" class="e3-bg-img is-play" />
      <div class="e3-bg-scrim is-play"></div>

      <!-- 顶部重墨腕表与轨道遥测栏 -->
      <header class="e3-topbar">
        <div class="e3-topbar-left">
          <span class="e3-pill e3-pill-clock">${esc(eng.formatWatchTime())}</span>
          <span class="e3-pill ${S.difficulty === 'C+' ? 'e3-pill-danger' : 'e3-pill-cyan'}">难度 ${esc(S.difficulty)}</span>
          <span class="e3-pill ${foldReady ? 'e3-pill-ok' : 'e3-pill-amber'}">
            折舱 ${S.foldAngle}° ${foldReady ? '▲顶环对齐' : '○待15m折环'}
          </span>
          <span class="e3-pill">${roundLabels[S.round] || ''}</span>
          <span class="e3-loc-tag">舱段：<b>${esc(eng.getRoomName(S.room))}</b></span>
        </div>

        <div class="e3-topbar-right">
          <span class="e3-pill ${S.hp <= 35 ? 'e3-pill-danger' : 'e3-pill-ok'}">
            HP ${S.hp}/${S.maxHp}
          </span>
          ${hasPastHistory ? `<button type="button" onclick="window.UI.openHistory()" class="e3-btn e3-btn-sm">📜 前情</button>` : ''}
          <button type="button" onclick="window.UI.togglePace()" class="e3-btn e3-btn-sm">${!global.AudioEngine || global.AudioEngine.paceEnabled ? '📖 逐段' : '⚡ 全显'}</button>
          <button type="button" onclick="window.UI.toggleAudio()" class="e3-btn e3-btn-sm">${global.AudioEngine && global.AudioEngine.sfxEnabled ? '🔊 音效开' : '🔇 静音'}</button>
          <a href="../index.html" class="e3-btn e3-btn-sm e3-btn-ghost">主终端</a>
        </div>
      </header>

      <!-- 主体双栏 -->
      <div class="e3-stage-grid">
        <main class="e3-narrative-col">
          ${S.toast ? `
          <div class="e3-toast" style="margin:12px 16px 0;">
            <span>${esc(S.toast)}</span>
            <button type="button" onclick="window.UI.clearToast()">✕</button>
          </div>` : ''}

          <div id="story-feed" ${hasMoreBeats ? 'onclick="window.UI.nextBeat()"' : ''} class="e3-feed e3-scroll ${hasMoreBeats ? 'is-clickable' : ''}">
            ${S.sceneTitle ? `
            <div class="e3-scene-banner">
              <span>◈ ${esc(S.sceneTitle)}</span>
              <span class="e3-mono">${visibleItems.length} / ${totalSceneItems}</span>
            </div>` : ''}
            ${visibleItems.map((item, idx) => renderLogItem(item, idx === visibleItems.length - 1)).join('')}
          </div>

          <section class="e3-action-dock e3-scroll">
            ${hasMoreBeats
              ? `<div class="e3-beat-bar">
                  <button type="button" onclick="window.UI.nextBeat()" class="e3-btn e3-btn-amber e3-flex-1">
                    <span>点击继续推进叙事（或按 Space / Enter）</span>
                    <span class="e3-mono">余 ${remainingBeats} 段 ▾</span>
                  </button>
                  <button type="button" onclick="window.UI.revealAll()" class="e3-btn e3-btn-ghost">展开本幕</button>
                </div>`
              : (S.pendingChoices && S.pendingChoices.length > 0
                  ? `<div class="e3-choice-stack">
                      ${S.pendingChoices.map(c => `
                        <button type="button" onclick="window.UI.dispatchStory('${esc(c.action)}')" class="e3-choice-btn">
                          ▸ ${esc(c.label)}
                        </button>`).join('')}
                    </div>`
                  : renderFreeActionBar(S, wbId))}
          </section>
        </main>

        <!-- 右侧情报、八舱圆环拓扑与再入大气层高度表 -->
        <aside class="e3-sidebar e3-scroll">
          ${renderOrbitalRingAndAltitude(S)}
          ${renderEscapeTracker(S)}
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
      <div class="e3-log e3-log-broadcast${cls}">
        <div class="e3-log-meta"><span>◈ ORBITAL CHAIN &amp; WATCH TERMINAL</span><span>[${esc(item.time)}]</span></div>
        <div>${esc(item.text)}</div>
      </div>`;
    }
    if (item.type === 'dialog') {
      const pSrc = item.portrait ? resolvePortrait(item.portrait) : '';
      return `
      <div class="e3-log e3-log-dialog${cls}">
        ${pSrc ? `<img src="${pSrc}" onerror="this.style.display='none'" alt="" class="e3-dialog-avatar" />` : `<div class="e3-dialog-avatar e3-avatar-fallback">${esc((item.speaker || '新')[0])}</div>`}
        <div class="e3-dialog-body">
          <div class="e3-dialog-head"><span>${esc(item.speaker || '')}</span><span class="e3-mono">${esc(item.time)}</span></div>
          <p>${esc(item.text)}</p>
        </div>
      </div>`;
    }
    if (item.type === 'danger') {
      return `<div class="e3-log e3-log-danger${cls}"><span class="e3-mono">[${esc(item.time)}]</span> ${esc(item.text)}</div>`;
    }
    if (item.type === 'evidence') {
      return `<div class="e3-log e3-log-evidence${cls}"><span class="e3-mono">[${esc(item.time)}]</span> ${esc(item.text)}</div>`;
    }
    if (item.type === 'system') {
      return `<div class="e3-log e3-log-system${cls}"><span class="e3-mono">[${esc(item.time)}]</span> ${esc(item.text)}</div>`;
    }
    return `<div class="e3-log e3-log-narration${cls}"><span class="e3-mono e3-muted">${esc(item.time)}</span> ${esc(item.text)}</div>`;
  }

  function renderFreeActionBar(S, wbId) {
    const eng = E();
    const btns = [];

    btns.push(`<button type="button" onclick="window.UI.searchRoom()" class="e3-btn">🔍 勘查本舱细节与物资</button>`);

    if (wbId && WBS()[wbId]) {
      const shortWb = WBS()[wbId].title.split('·')[1] || WBS()[wbId].title;
      btns.push(`<button type="button" onclick="window.UI.openWorkbench('${wbId}')" class="e3-btn e3-btn-amber">🛠 轨道机关台：${esc(shortWb.trim())}</button>`);
    }

    // 与存活新人对话
    ['yanci', 'lujin', 'xutan', 'zhaokai'].forEach(id => {
      const n = S.npcs[id];
      if (!n || !n.alive) return;
      btns.push(`<button type="button" onclick="window.UI.talkNpc('${n.id}')" class="e3-btn e3-btn-ghost">💬 交流：${esc(n.name)}</button>`);
    });

    // 本舱遗留物拾取
    const drops = S.roomDrops[S.room] || [];
    drops.forEach(itemId => {
      const it = DATA().ITEMS[itemId];
      if (it) {
        btns.push(`<button type="button" onclick="window.UI.pickupDrop('${itemId}')" class="e3-btn e3-btn-ghost">📥 拾取：${esc(it.name)}</button>`);
      }
    });

    // 治疗喷雾
    if (eng.hasItem('med_spray') && S.hp < S.maxHp) {
      btns.push(`<button type="button" onclick="window.UI.useConsumable('med_spray')" class="e3-btn e3-btn-ok">🩹 喷涂治疗喷雾 (+45 HP)</button>`);
    }

    // 第二轮考题填报
    if (S.round >= 2 && !S.roundDone[2]) {
      btns.push(`<button type="button" onclick="window.UI.openRound2Modal()" class="e3-btn e3-btn-cyan">📝 填报第二轮《脱轨真正原因》(25分)</button>`);
    }

    // 若已解锁第二轮并撬开 4 号顶盖，可立即集结撤离进入第三幕终局
    if (S.wb.pod4HatchPried && S.roundDone[2] && !S.flags.guide_released) {
      btns.push(`<button type="button" onclick="window.UI.triggerAct3()" class="e3-btn e3-btn-crimson">⚡ 4号顶环已开 · 召集全员登环脱离！</button>`);
    } else {
      btns.push(`<button type="button" onclick="window.UI.waitOrbit()" class="e3-btn e3-btn-ghost">⏳ 观察轨道下坠 / 等候 15m 折舱 (+${S.phase === 'protect' ? '4' : '5'} 分钟)</button>`);
    }

    return `
      <div class="e3-action-wrap">${btns.join('')}</div>
      <div class="e3-action-hint">提示：点击右侧【八舱环形拓扑图】相邻车厢即可滑行移动；1 号主控舱被外侧电弧焊死不可硬闯。</div>
    `;
  }

  // ================= 3. 八舱环形折环 SVG 拓扑 + 再入大气层高度表 =================
  function renderOrbitalRingAndAltitude(S) {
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

    // 高度条：118km (100%) -> 38km (8%)
    const altPct = Math.max(8, Math.min(100, Math.round(((S.altitudeKm - 38) / (118 - 38)) * 92 + 8)));
    const folded = S.foldAngle === 90;

    return `
    <div class="e3-side-card">
      <div class="e3-side-head">
        <span>八舱环形轨道拓扑 · 点击移动</span>
        <span class="e3-mono ${folded ? 'e3-txt-ok' : 'e3-txt-amber'}">${folded ? '90°折环已对齐' : '0°初始伪装态'}</span>
      </div>

      <div class="e3-map-row">
        <div class="e3-map-box">
          <svg viewBox="0 0 100 100" class="e3-map-svg">
            <circle cx="50" cy="52" r="34" fill="none" stroke="${folded ? 'rgba(74,201,155,0.28)' : 'rgba(111,216,234,0.16)'}" stroke-width="0.9" stroke-dasharray="2.5 2" />
            ${edges.map(([a, b]) => {
              const ra = rooms[a], rb = rooms[b];
              const isLockedEdge = (a === 'pod_2' && b === 'pod_1' && !S.flags.guide_released);
              return `<line x1="${ra.x}" y1="${ra.y}" x2="${rb.x}" y2="${rb.y}" stroke="${isLockedEdge ? 'rgba(217,48,67,0.6)' : 'rgba(111,216,234,0.3)'}" stroke-width="1.0" ${isLockedEdge ? 'stroke-dasharray="1.8 1.4"' : ''} />`;
            }).join('')}
            <text x="50" y="51" text-anchor="middle" fill="${folded ? '#4ac99b' : '#8a99a8'}" font-size="3.1" font-weight="700">ORB-CHAIN-09</text>
            <text x="50" y="56" text-anchor="middle" fill="#d6b274" font-size="2.9">折角 ${S.foldAngle}° · ${S.altitudeKm}km</text>
            ${Object.values(rooms).map(r => {
              const isHere = S.room === r.id;
              const isNeighbor = rooms[S.room]?.neighbors.includes(r.id);
              const isDanger = r.id === 'pod_1';
              const fill = isHere ? '#c93842' : (isDanger ? '#260d14' : (isNeighbor ? '#15232d' : '#0e1319'));
              const stroke = isHere ? '#ffd28a' : (isDanger ? '#d93043' : (isNeighbor ? '#6fd8ea' : 'rgba(255,255,255,0.22)'));
              return `
              <g class="e3-map-node" onclick="window.UI.moveTo('${r.id}')">
                <rect x="${r.x - 13.5}" y="${r.y - 5.2}" width="27" height="10.4" rx="2" fill="${fill}" stroke="${stroke}" stroke-width="${isHere ? '1.1' : '0.65'}" />
                <text x="${r.x}" y="${r.y + 1.3}" text-anchor="middle" fill="${isHere ? '#fff' : '#d8e4ec'}" font-size="3.15" font-weight="${isHere ? '700' : '500'}">${esc(r.short)}</text>
              </g>`;
            }).join('')}
          </svg>
        </div>

        <!-- 实时轨道再入高度标尺 -->
        <div class="e3-alt-gauge" title="初始近地轨道 118km，降至 38km 稠密大气层时舱链彻底烧毁解体">
          <div class="e3-alt-bar">
            <div class="e3-alt-fill" style="height:${altPct}%;"></div>
            <div class="e3-breakup-line" style="bottom:10%;"><span>38km毁</span></div>
          </div>
          <div class="e3-alt-cap e3-mono">${S.altitudeKm}km</div>
        </div>
      </div>
    </div>`;
  }

  function renderEscapeTracker(S) {
    const c1 = S.flags.gravity_tested;
    const c2 = S.wb.blackboxDumped && S.wb.pod4UnlockedElectronic;
    const c3 = S.wb.pod4HatchPried;
    const c4 = S.flags.lujin_airlock_saved;

    return `
    <div class="e3-side-card">
      <div class="e3-side-head">
        <span>轨道破局与建队态势</span>
        <span class="e3-mono e3-muted">${S.worldline === 'old_squad_survives' ? '双队合流线' : '老兵带新线'}</span>
      </div>
      <div class="e3-check-grid">
        <div class="e3-check-item ${c1 ? 'is-done' : ''}">
          <span>① 伪装识破</span><b>${c1 ? (S.flags.porthole_touched ? '失重+70℃舷窗' : '硬币失重已验') : '待测重力异常'}</b>
        </div>
        <div class="e3-check-item ${c2 ? 'is-done' : ''}">
          <span>② 5号总线</span><b>${c2 ? '黑匣+电锁已解' : (S.wb.blackboxDumped ? '待发4号解锁脉冲' : '待许檀撬总线')}</b>
        </div>
        <div class="e3-check-item ${c3 ? 'is-done' : ''}">
          <span>③ 4号真出口</span><b>${c3 ? '顶环已撬开' : (S.foldAngle === 90 ? '90°就绪·可撬盖' : '待15m旋转折舱')}</b>
        </div>
        <div class="e3-check-item ${c4 ? 'is-done' : ''}">
          <span>④ 核心羁绊</span><b>${c4 ? (S.wb.b04ResearcherExtracted ? '断缆救人+B04' : '一剑断缆救陆烬') : '严辞/陆烬/许檀'}</b>
        </div>
      </div>
    </div>`;
  }

  function renderInventoryAndDocs(S) {
    const items = DATA().ITEMS;
    const docs = DOCS();
    return `
    <div class="e3-side-card">
      <div class="e3-side-head">
        <span>战术背囊 (${S.bag.length}/${S.bagCap})</span>
        <span class="e3-mono e3-muted">余分 ${S.carryPoints}</span>
      </div>
      <div class="e3-tag-list">
        ${S.bag.length === 0
          ? '<span class="e3-muted">空</span>'
          : S.bag.map(id => {
              const it = items[id];
              return `<span class="e3-item-chip" title="${esc(it?.desc || '')}">
                ${esc(it?.name || id)}
                <button type="button" onclick="window.UI.dropItem('${id}')" title="暂放本舱卡槽">×</button>
              </span>`;
            }).join('')}
      </div>

      ${S.evidence.length ? `
      <div class="e3-sub-divider">关键实测与黑匣物证（不占格）</div>
      <div class="e3-tag-list">
        ${S.evidence.map(id => `<span class="e3-ev-chip" title="${esc(items[id]?.desc || '')}">${esc(items[id]?.name || id)}</span>`).join('')}
      </div>` : ''}

      <div class="e3-sub-divider">原件档案夹（零高亮 · 亲手查验）</div>
      <div class="e3-doc-list">
        ${S.docs.length === 0
          ? '<div class="e3-muted">尚未搜获轨道实测或底层黑匣原件</div>'
          : S.docs.map(docId => {
              const d = docs[docId];
              return `<button type="button" onclick="window.UI.openDoc('${docId}')" class="e3-doc-btn">
                <span>📜 ${esc(d.title)}</span><span class="e3-mono">翻阅 →</span>
              </button>`;
            }).join('')}
      </div>
    </div>`;
  }

  function renderNpcRoster(S) {
    const rooms = DATA().ROOMS;
    return `
    <div class="e3-side-card">
      <div class="e3-side-head">
        <span>同场新人考生状态</span>
        <span class="e3-mono">1老带5新</span>
      </div>
      ${S.worldline === 'old_squad_survives' ? `
      <div class="e3-ally-banner">
        <span>🛡 尾舱加密频道：<b>周衡 &amp; 陈默</b>（7～8号舱协战中）</span>
      </div>` : ''}
      <div class="e3-npc-list">
        ${Object.values(S.npcs).map(n => {
          const pSrc = resolvePortrait(n.id);
          const loc = rooms[n.room]?.short || n.room;
          return `
          <div class="e3-npc-row ${n.alive ? '' : 'is-dead'}">
            ${pSrc ? `<img src="${pSrc}" onerror="this.style.display='none'" alt="" class="e3-npc-avatar" />` : `<div class="e3-npc-avatar e3-avatar-fallback">${esc(n.name[0])}</div>`}
            <div class="e3-npc-info">
              <div class="e3-npc-top">
                <b>${esc(n.name)} <span class="e3-mono e3-muted">${esc(n.code)}</span></b>
                <span class="e3-mono ${n.alive ? 'e3-txt-cyan' : 'e3-txt-danger'}">${n.alive ? `${loc} · 信${n.trust}` : '已阵亡'}</span>
              </div>
              <div class="e3-muted">${esc(n.role)}</div>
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
    <div class="e3-modal-mask is-crisis">
      <div class="e3-crisis-box">
        ${cutinSrc ? `<div class="e3-cutin-strip"><img src="${cutinSrc}" onerror="this.parentElement.style.display='none'" alt="" /></div>` : ''}
        <div class="e3-crisis-head">
          <span class="e3-badge e3-badge-crimson">⚡ 秒级守御反应窗</span>
          <span class="e3-crisis-timer e3-mono">${c.secondsLeft}s</span>
        </div>
        <div class="e3-crisis-bar"><div style="width:${pct}%;"></div></div>
        <h3 class="e3-crisis-title">${esc(c.title)}</h3>
        <p class="e3-crisis-desc">${esc(c.desc)}</p>
        <div class="e3-choice-stack">
          ${c.options.map(opt => `
            <button type="button" ${opt.enabled ? `onclick="window.UI.resolveCrisis('${opt.id}')"` : 'disabled'} class="e3-crisis-opt">
              <div>
                <strong>${esc(opt.label)}</strong>
                ${opt.reason ? `<div class="e3-muted" style="margin-top:3px;">${esc(opt.reason)}</div>` : ''}
              </div>
              <span class="e3-mono e3-badge">${esc(opt.badge || '')}</span>
            </button>`).join('')}
        </div>
      </div>
    </div>`;
  }

  // ================= 5. 原件翻验台 / 轨道机关台 / 第二轮填报弹窗 =================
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
      <div class="e3-modal-mask" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="e3-modal-card">
          <div class="e3-head-row">
            <div>
              <div class="e3-eyebrow">ORIGINAL DOCUMENT INSPECTOR // 零高亮原件翻验</div>
              <h3 class="e3-card-title">${esc(d.title)}</h3>
              <p class="e3-muted">${esc(d.subtitle)}</p>
            </div>
            <button type="button" onclick="window.UI.closeModal()" class="e3-btn e3-btn-sm">关闭 ✕</button>
          </div>

          <div class="e3-tab-row">
            ${d.pages.map((p, idx) => `
              <button type="button" onclick="window.UI.setDocPage(${idx})" class="e3-tab-btn ${idx === pageIdx ? 'is-active' : ''}">
                ${esc(p.label)}
              </button>`).join('')}
          </div>

          <div class="e3-doc-paper">
            ${locked
              ? `<p class="e3-txt-amber">🔒 ${esc(page.lockedHint)}</p>`
              : page.body.map(line => `<p>${esc(line)}</p>`).join('')}
          </div>

          ${d.inspectActions && d.inspectActions.length ? `
          <div class="e3-btn-row">
            ${d.inspectActions.map(ia => `
              <button type="button" onclick="window.UI.runDocAction('${ia.action}')" class="e3-btn e3-btn-amber">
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
      <div class="e3-modal-mask" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="e3-modal-card">
          <div class="e3-head-row">
            <div>
              <div class="e3-eyebrow">ORBITAL WORKBENCH // 零空气墙轨道机关拆解</div>
              <h3 class="e3-card-title">${esc(wb.title)}</h3>
              <p class="e3-muted">${esc(wb.subtitle)}</p>
            </div>
            <button type="button" onclick="window.UI.closeModal()" class="e3-btn e3-btn-sm">收起 ✕</button>
          </div>

          <div class="e3-tab-row">
            ${wb.parts.map(p => `
              <button type="button" onclick="window.UI.setWbPart('${p.id}')" class="e3-tab-btn ${p.id === part.id ? 'is-active' : ''}">
                ${esc(p.name)}
              </button>`).join('')}
          </div>

          <div class="e3-doc-paper">
            <p>${esc(part.desc)}</p>
          </div>

          <div class="e3-choice-stack">
            ${actions.map(a => `
              <button type="button" onclick="window.UI.execWb('${wb.id}', '${part.id}', '${a.id}')" class="e3-choice-btn ${a.danger ? 'is-danger' : ''}">
                ▸ ${esc(a.label)}
              </button>`).join('')}
          </div>
        </div>
      </div>`;
    }

    if (m.type === 'r2_answer') {
      return `
      <div class="e3-modal-mask" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="e3-modal-card">
          <div class="e3-head-row">
            <div>
              <div class="e3-eyebrow">ROUND 02 DEDUCTION // 腕表补全填报</div>
              <h3 class="e3-card-title">第二轮考题：补全本趟列车“脱轨”与广播调度的真正原因</h3>
            </div>
            <button type="button" onclick="window.UI.closeModal()" class="e3-btn e3-btn-sm">取消</button>
          </div>
          <div class="e3-choice-stack">
            <button type="button" onclick="window.UI.submitR2('subway_power_fault')" class="e3-choice-btn">▸ 城市地下环线高压第三轨短路引发无人自动驾驶失控</button>
            <button type="button" onclick="window.UI.submitR2('terrorist_hijack')" class="e3-choice-btn">▸ 武装恐怖分子劫持 1 号车头并释放改造机械犬勒索乘客</button>
            <button type="button" onclick="window.UI.submitR2('orbital_guide_trap')" class="e3-choice-btn">▸ 脱离近地轨道再入大气层的生物实验舱链，1号舱高智实验体“引路人”劫持广播骗取活体密钥</button>
          </div>
        </div>
      </div>`;
    }

    if (m.type === 'history') {
      return `
      <div class="e3-modal-mask" onclick="if(event.target===this)window.UI.closeModal()">
        <div class="e3-modal-card">
          <div class="e3-head-row">
            <h3 class="e3-card-title">📜 坠星列车行动全程回看</h3>
            <button type="button" onclick="window.UI.closeModal()" class="e3-btn e3-btn-sm">关闭 ✕</button>
          </div>
          <div class="e3-feed e3-scroll" style="max-height:60vh;">
            ${S.history.map(item => renderLogItem(item, false)).join('')}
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
          { id: 'place_ward', label: S.wb.pod4WardPlaced ? '✓ 4 号气闸前段已布妥守御《画地界/泥封》金关' : '🛡 在通往 3 号舱的气闸门槛提前布下《画地界》或《泥封》' }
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

  // ================= 6. 考后 72 小时死考空间 · 四人正式建队（G037）& 主终端无缝同步 =================
  function renderSpaceHall(S) {
    const st = S.settlement;
    const isDual = st.worldline === 'old_squad_survives';
    const ed = S.hallEdition || 'numinous';
    const items = DATA().SPACE_SHOP_ITEMS;
    const cutinPlayer = '../sim/assets/portraits/cutin_player.webp';

    return `
    <div class="e3-shell e3-scroll">
      <img src="${resolveHallImg(ed)}" onerror="this.style.display='none'" alt="" class="e3-bg-img" style="opacity:0.72;" />
      <div class="e3-bg-scrim"></div>

      <div class="e3-space-grid">
        <!-- 左栏：清算账单、四人合资建队（G037）与主大厅桥接 -->
        <div class="e3-space-col">
          <div class="e3-ink-card">
            <div class="e3-cutin-strip" style="margin-bottom:12px;">
              <img src="${cutinPlayer}" onerror="this.parentElement.style.display='none'" alt="" />
            </div>
            <div class="e3-eyebrow">CRIMSON VORTEX SETTLEMENT // 第三场清算完毕 · 四人核心集结</div>
            <h2 class="e3-title-lg">${esc(st.rank)}</h2>
            <p class="e3-sub" style="margin-top:6px;">${esc(st.rankDesc)}</p>

            <div class="e3-bill-grid">
              <span>三轮考核基础分</span><b class="e3-mono">+${st.base}</b>
              <span>轨道勘破、斩缆救人与${st.b04Saved ? ' B-04 护送' : '破局'}贡献</span><b class="e3-mono e3-txt-ok">+${st.bonus}</b>
              <span>上场结余带入</span><b class="e3-mono">+${st.carry}</b>
              <span>死考空间强制基础费</span><b class="e3-mono e3-txt-danger">-${st.fee}</b>
              <span>白光躯体修复清算</span><b class="e3-mono e3-txt-danger">-${st.repair}</b>
              <div class="e3-bill-total">
                <span>当前可用积分（C级高阶构筑开放）</span>
                <strong class="e3-mono">${S.points} 分</strong>
              </div>
            </div>
          </div>

          <div class="e3-ink-card">
            <div class="e3-side-head">
              <span>72 小时休整 · 四人正式建队与赛前磨合</span>
              <span class="e3-mono e3-txt-amber">休整点 ${S.restAP}/3</span>
            </div>

            ${S.spaceNote ? `<div class="e3-doc-paper" style="margin-bottom:10px;"><p>${esc(S.spaceNote)}</p></div>` : ''}

            <div class="e3-choice-stack">
              <button type="button" onclick="window.UI.formSquad()" ${S.flags.squad_charter_formed ? 'disabled' : ''} class="e3-choice-btn" style="border-color:#d6b274;">
                ${S.flags.squad_charter_formed
                  ? '✓ 已缔结【G037 小队正式建队凭证】（严辞队长 · 许檀副队 · 陆烬主C · 陆寻守御控场）'
                  : '🤝 四人合资兑下【G037 小队正式建队凭证】（你分摊 20 分 · 推举严辞任队长）'}
              </button>
              <button type="button" onclick="window.UI.spaceRest('yanci_talk')" ${S.restAP <= 0 ? 'disabled' : ''} class="e3-choice-btn">
                🍵 与新任队长严辞复盘公共战区《万仙疫城》预告 (-1 AP)
              </button>
              <button type="button" onclick="window.UI.spaceRest('lujin_spar')" ${S.restAP <= 0 ? 'disabled' : ''} class="e3-choice-btn">
                ⚔️ 在私人训练室以《宵练剑意》陪陆烬演练攻防喂招 (-1 AP · AGI+1)
              </button>
              <button type="button" onclick="window.UI.spaceRest('xutan_decode')" ${S.restAP <= 0 ? 'disabled' : ''} class="e3-choice-btn">
                💻 协助许檀破译 B-04 星轨索引与抗模因耳麦滤波 (-1 AP · OBS+1)
              </button>
              <button type="button" onclick="window.UI.syncAndEnterMainHall()" class="e3-btn e3-btn-crimson" style="padding:12px 16px;justify-content:center;font-size:13px;">
                🌀 同步四人小队高羁绊与 C 级剑修构筑 · 踏入深红漩涡主终端 →
              </button>
            </div>

            <div class="e3-head-row" style="margin-top:12px;padding-top:10px;border-top:1px solid rgba(255,255,255,0.1);">
              <div class="e3-btn-row">
                <button type="button" onclick="window.UI.setHallEdition('judgment')" class="e3-btn e3-btn-sm ${ed === 'judgment' ? 'e3-btn-amber' : 'e3-btn-ghost'}">A 即梦</button>
                <button type="button" onclick="window.UI.setHallEdition('numinous')" class="e3-btn e3-btn-sm ${ed === 'numinous' ? 'e3-btn-amber' : 'e3-btn-ghost'}">B MJ</button>
              </div>
              <button type="button" onclick="window.UI.restartExam()" class="e3-btn e3-btn-sm e3-btn-ghost">
                ${isDual ? '重开本场（体验独活老兵带新线）' : '重开本场（体验双队合流隐藏线）'}
              </button>
            </div>
          </div>
        </div>

        <!-- 右栏：深红旋涡 C 级守御剑道进阶兑换 -->
        <div class="e3-space-col">
          <div class="e3-ink-card" style="height:100%;display:flex;flex-direction:column;">
            <div class="e3-eyebrow">CRIMSON VORTEX C-TIER EXCHANGE // 真实对接 500 项主商城编号</div>
            <h3 class="e3-title-lg" style="margin-bottom:4px;">深红旋涡兑换光幕（迈向 C 级炼气与先天剑骨）</h3>
            <p class="e3-muted" style="margin-bottom:12px;">建议先在左栏合资兑下【G037 小队正式建队凭证（20分）】，再用余分兑出《炼气守御心法 (C019)》或【先天剑骨雏形 (B026)】，点击同步即可全数带入主终端！</p>

            <div class="e3-shop-grid e3-scroll">
              ${items.map(it => {
                const owned = S.shopOwned.includes(it.id);
                const canBuy = !owned && S.points >= it.price;
                return `
                <div class="e3-shop-card ${it.featured ? 'is-featured' : ''} ${owned ? 'is-owned' : ''}">
                  <div class="e3-shop-top">
                    <div>
                      <span class="e3-badge ${it.tier === 'C' ? 'e3-badge-cyan' : ''}">${it.tier}级</span>
                      <strong>${esc(it.name)}</strong>
                    </div>
                    <span class="e3-mono e3-txt-amber">${it.price}分</span>
                  </div>
                  <p class="e3-shop-desc">${esc(it.desc)}</p>
                  <div class="e3-shop-foot">
                    <span class="e3-mono e3-muted">${esc(it.cat)} · ${it.id}</span>
                    ${owned
                      ? '<span class="e3-txt-ok e3-mono">✓ 已纳入构筑</span>'
                      : `<button type="button" onclick="window.UI.buySpaceItem('${it.id}')" ${canBuy ? '' : 'disabled'} class="e3-btn e3-btn-sm e3-btn-crimson">触碰兑换</button>`}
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
    <div class="e3-shell" style="display:flex;align-items:center;justify-content:center;padding:24px;">
      <div class="e3-ink-card" style="max-width:540px;text-align:center;">
        <div class="e3-eyebrow" style="color:#ff4d5e;">GLOBAL DEATH EXAM // ORBITAL BURNUP</div>
        <h2 class="e3-title-xl" style="color:#ffd4d8;margin-top:6px;">考生 CN-09471 已随坠星焚毁</h2>
        <p class="e3-sub" style="margin:14px 0 20px;line-height:1.75;color:#cfd8e0;">${esc(S.gameOverReason || '近地轨道实验舱链在 38km 稠密大气层中彻底解体化作火雨。')}</p>
        <div class="e3-btn-row" style="justify-content:center;">
          <button type="button" onclick="window.UI.restartExam()" class="e3-btn e3-btn-crimson">重新挑战《坠星列车》</button>
          <a href="../index.html" class="e3-btn e3-btn-ghost">返回深红漩涡主终端</a>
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
      const next = resolveSceneImg(sceneKey || 'pod_cabin');
      if (next && next !== src) {
        el.src = next;
      } else {
        el.onerror = null;
        el.src = 'assets/scenes/exam1_canal.webp';
      }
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
