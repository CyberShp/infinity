// ============================================================================
// 《全球死考 · 第二场：黑水船坞》v1.0 — 核心状态机、潮汐物理、秒级危机窗与跨场大厅同步引擎
// ============================================================================
(function (global) {
  'use strict';

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function clamp(val, min, max) {
    return Math.max(min, Math.min(max, val));
  }

  function mapShopIdToFieldItem(shopId) {
    const map = {
      C002: 'bronze_sword',
      C003: 'thunder_sword',
      T009: 'carbon_pulley',
      T010: 'carbon_pulley',
      G001: 'med_spray',
      G_LIGHTER: 'storm_lighter'
    };
    return map[shopId] || null;
  }

  function createInitialState(stage) {
    const DATA = global.EXAM2_DATA;
    const bridge = global.BlackwaterSave && typeof global.BlackwaterSave.readBridge === 'function'
      ? global.BlackwaterSave.readBridge()
      : null;

    return {
      version: '1.0',
      stage: stage || 'loadout_select', // loadout_select | play | space | gameover
      phase: 'protect',                 // protect (0~300s) | explore (5~90min) | act2_crisis | act3_launch | ending
      protectSec: 0,                    // 保护期精确秒数 0 -> 300 (04:20 = 260s 为方锐踩黑水坑节点)
      elapsedMin: 0,                    // 全场总分钟数 0 -> 90 (90min 满潮 3.8m)
      tideMeters: 1.4,                  // 当前潮位：初始 1.4m，暗礁线 3.2m，满潮 3.8m
      reefThreshold: 3.2,
      difficulty: 'D+',                 // D+ -> 泵房震动或背叛爆发升至 C+

      round: 0,                         // 0 保护期 | 1 补全源头 | 2 抉择水泵/干闸 | 3 救生艇越礁逃生
      roundDone: { 1: false, 2: false, 3: false },
      round1Answer: null,
      round2Choice: null,

      // 玩家属性与跨场继承信息
      presetId: null,
      inheritedFromExam1: !!bridge,
      bridgeSnapshot: bridge ? clone(bridge) : null,
      playerName: '陆寻',
      callsign: '陆寻',
      playerCode: 'CN-09471',
      teamAlignment: (bridge && bridge.team_alignment) || 'zhou_squad',
      stats: { PHY: 11, AGI: 10, OBS: 12, WIL: 11 },
      hp: 100,
      maxHp: 100,
      sta: 100,
      maxSta: 100,
      bleeding: false,
      room: 'pier_east',

      // 8格战术腰封背囊 + 独立物证夹 + 文档夹
      bag: [],
      bagCap: 8,
      roomDrops: {},
      evidence: [],
      docs: [],
      clues: [],
      carryPoints: bridge ? Math.max(0, Number(bridge.net_points_remaining) || 0) : 0,
      shopOwned: bridge && Array.isArray(bridge.redeemed_loadout) ? clone(bridge.redeemed_loadout) : [],

      // 物理机关与环境持久态
      wb: {
        filterBurned: false,
        pumpStarted: false,
        pumpDisabled: false,
        gateSealedShut: false,
        hoseSlashed: true,
        hoseRepaired: false,
        enginePreheated: false,
        anchorStaged: false,
        pulleyRigged: false,
        slipknotTiedToBoat: false,
        corridorFortified: false
      },

      // 同场 NPC 状态机
      npcs: clone(DATA.NPC_TEMPLATES),

      // 关键剧情与蝴蝶效应标志位
      flags: {
        puddle_checked: false,
        corridor_inspected: false,
        tide_chart_flipped: false,
        sluice_order_back: false,
        fang_questioned: false,
        fang_intercepted_early: false,
        fang_puddle_triggered: false,
        fang_cauterized: false,
        swarm_awakened: false,
        act2_resolved: false,
        blood_jade_used: false,
        vow_taken: false,
        searched: {},
        talked: {}
      },

      // 秒级危机反应窗状态
      activeCrisis: null, // { id, title, desc, secondsLeft, maxSeconds, options: [{id, label, badge, enabled, reason}] }

      // 叙事节拍与弹窗
      sceneId: 'intro_dock',
      sceneTitle: '',
      sceneStartIdx: 0,
      revealedCount: 0,
      pendingChoices: [],
      modal: null,
      history: [],
      toast: null,

      // 结算与死考空间 72h 休整
      contributionScore: 0,
      contributionLog: [],
      settlement: null,
      points: 0,
      cTierUnlocked: !!(bridge && bridge.c_tier_unlocked),
      restAP: 4,
      spaceNote: '',
      spaceSynced: false,
      shopFilter: '全部',
      hallEdition: (function () {
        try { return localStorage.getItem('death_exam_hall_edition') || 'numinous'; }
        catch { return 'numinous'; }
      })()
    };
  }

  const Engine = {
    S: null,
    listeners: [],
    _crisisTimer: null,

    onUpdate(fn) {
      this.listeners.push(fn);
    },

    emit() {
      this.save();
      this.listeners.forEach(fn => {
        try { fn(this.S); } catch (e) { console.error(e); }
      });
    },

    init(stage) {
      this.clearCrisisTimer();
      if (global.AudioEngine && typeof global.AudioEngine.stopSystemBroadcast === 'function') {
        global.AudioEngine.stopSystemBroadcast();
      }
      this.S = createInitialState(stage);
      return this.S;
    },

    save() {
      if (!this.S || this.S.stage === 'loadout_select') return;
      if (global.BlackwaterSave && typeof global.BlackwaterSave.write === 'function') {
        global.BlackwaterSave.write(this.S);
      } else {
        try { localStorage.setItem('death_exam_s1e2_save_v1', JSON.stringify(this.S)); } catch {}
      }
    },

    load() {
      let data = null;
      if (global.BlackwaterSave && typeof global.BlackwaterSave.read === 'function') {
        data = global.BlackwaterSave.read();
      } else {
        try { data = JSON.parse(localStorage.getItem('death_exam_s1e2_save_v1')); } catch {}
      }
      if (data && data.version === '1.0') {
        this.S = data;
        if (this.S.activeCrisis && this.S.activeCrisis.secondsLeft > 0) {
          this.startCrisisCountdown();
        }
        return true;
      }
      return false;
    },

    // ================= 构筑选择与首考继承 =================
    buyPreExamSupply(supplyId) {
      const S = this.S;
      if (!S || S.stage !== 'loadout_select') return false;
      const sup = global.EXAM2_DATA.PRE_EXAM_SUPPLIES.find(x => x.id === supplyId);
      if (!sup || S.carryPoints < sup.price) return false;
      if (S.shopOwned.includes(sup.shopId)) return false;
      S.carryPoints -= sup.price;
      S.shopOwned.push(sup.shopId);
      S.toast = `已在入场前紧急补兑【${sup.name}】（剩余跨场积分 ${S.carryPoints} 分）`;
      this.emit();
      return true;
    },

    applyLoadoutAndStart(modeId) {
      const S = this.S;
      const DATA = global.EXAM2_DATA;
      S.bag = [];
      S.evidence = [];
      S.docs = [];

      if (modeId === 'inherit' && S.bridgeSnapshot) {
        S.presetId = 'inherit';
        const b = S.bridgeSnapshot;
        const redeemed = Array.isArray(S.shopOwned) ? S.shopOwned : [];
        redeemed.forEach(shopId => {
          const itemId = mapShopIdToFieldItem(shopId);
          if (itemId) this.addItem(itemId, true);
        });
        // 若首考未买武器，保底配发一把磨损青铜短剑以免赤手空拳
        if (!this.hasItem('bronze_sword') && !this.hasItem('thunder_sword')) {
          this.addItem('bronze_sword', true);
          if (!S.shopOwned.includes('C002')) S.shopOwned.push('C002');
        }
        // 首考出身带来的随身火机或止血带细节继承
        if (b.player_origin === 'climb' || b.player_origin === 'arch') {
          S.stats.PHY = 12;
          S.stats.OBS = 12;
        }
        if (b.unique_relic === 'bone_clapper') this.addItem('bone_clapper', true);
        if (b.unique_relic === 'blood_jade') this.addItem('blood_jade', true);
      } else {
        const preset = DATA.LOADOUT_PRESETS.find(p => p.id === modeId) || DATA.LOADOUT_PRESETS[0];
        S.presetId = preset.id;
        S.stats = clone(preset.stats);
        S.carryPoints = preset.points;
        S.shopOwned = clone(preset.shopOwned);
        preset.items.forEach(id => this.addItem(id, true));
      }

      S.stage = 'play';
      S.phase = 'protect';
      S.protectSec = 0;
      S.elapsedMin = 0;
      S.tideMeters = 1.4;
      S.room = 'pier_east';
      S.toast = null;

      if (global.EXAM2_STORY) {
        global.EXAM2_STORY.startOpeningScene();
      }
      this.emit();
    },

    // ================= 物品、原件与体征辅助 =================
    hasItem(itemId) {
      if (!this.S) return false;
      return this.S.bag.includes(itemId) || this.S.evidence.includes(itemId);
    },

    hasFlameSource() {
      const S = this.S;
      if (!S) return false;
      const items = global.EXAM2_DATA.ITEMS;
      for (const id of S.bag) {
        if (items[id] && items[id].hasFlame) return true;
      }
      // 若周衡存活且在同一房间，可借周衡的防风手电/火源协同灼烧
      if (S.npcs.zhou && S.npcs.zhou.alive && S.npcs.zhou.room === S.room) {
        return true;
      }
      return false;
    },

    getFlameSourceName() {
      if (this.hasItem('alcohol_torch')) return '医用酒精喷灯';
      if (this.hasItem('welding_lance')) return '便携氧炔切割焊炬';
      if (this.hasItem('storm_lighter')) return '防风煤油打火机';
      if (this.hasItem('thunder_sword')) return '百年雷击枣木剑（剑脊雷火）';
      if (this.S.npcs.zhou.alive && this.S.npcs.zhou.room === this.S.room) return '周衡随身防风火种';
      return null;
    },

    addItem(itemId, silent) {
      const S = this.S;
      const it = global.EXAM2_DATA.ITEMS[itemId];
      if (!it) return false;
      if (it.cat === 'evidence' || it.cat === 'relic') {
        if (!S.evidence.includes(itemId)) S.evidence.push(itemId);
        return true;
      }
      if (S.bag.includes(itemId)) return true;
      if (S.bag.length >= S.bagCap) {
        S.roomDrops[S.room] = S.roomDrops[S.room] || [];
        if (!S.roomDrops[S.room].includes(itemId)) S.roomDrops[S.room].push(itemId);
        if (!silent) S.toast = `背囊已满（${S.bagCap}格），【${it.name}】暂放于本区地面`;
        return false;
      }
      S.bag.push(itemId);
      return true;
    },

    removeItem(itemId, dropToRoom) {
      const S = this.S;
      const idx = S.bag.indexOf(itemId);
      if (idx === -1) return false;
      S.bag.splice(idx, 1);
      if (dropToRoom) {
        S.roomDrops[S.room] = S.roomDrops[S.room] || [];
        if (!S.roomDrops[S.room].includes(itemId)) S.roomDrops[S.room].push(itemId);
      }
      return true;
    },

    pickupRoomDrop(itemId) {
      const S = this.S;
      const drops = S.roomDrops[S.room] || [];
      const idx = drops.indexOf(itemId);
      if (idx === -1) return false;
      if (S.bag.length >= S.bagCap) {
        S.toast = '战术背囊已满，请先丢弃一件闲置工具再拾取';
        this.emit();
        return false;
      }
      drops.splice(idx, 1);
      S.bag.push(itemId);
      S.toast = `已拾取【${global.EXAM2_DATA.ITEMS[itemId].name}】`;
      this.emit();
      return true;
    },

    addDoc(docId) {
      if (!this.S.docs.includes(docId)) {
        this.S.docs.push(docId);
        if (global.AudioEngine) global.AudioEngine.playSfx('paper_flip');
      }
    },

    addContribution(pts, reason) {
      this.S.contributionScore += pts;
      this.S.contributionLog.push({ pts, reason });
    },

    damagePlayer(amount, deathReason) {
      const S = this.S;
      S.hp = Math.max(0, S.hp - amount);
      if (global.AudioEngine) global.AudioEngine.playSfx('danger_hit');
      if (S.hp <= 0) {
        if (this.hasItem('blood_jade') && !S.flags.blood_jade_used) {
          S.flags.blood_jade_used = true;
          S.hp = 18;
          this.pushLog('system', '口中【乙丑借命压舌血玉】骤然碎裂发烫，强行吊住你最后一缕心脉（HP 锁回 18，结算将额外扣除精血代偿）！');
          return;
        }
        this.triggerGameOver(deathReason || '你在黑水船坞中力竭身亡，冰冷的黑潮漫过了你的口鼻。');
      }
    },

    useConsumable(itemId) {
      const S = this.S;
      if (itemId === 'med_spray' && this.hasItem('med_spray')) {
        this.removeItem('med_spray', false);
        S.hp = Math.min(S.maxHp, S.hp + 45);
        S.bleeding = false;
        S.toast = '纳米止血喷雾瞬间成膜封口，HP +45 并消除开放创口渗血';
        this.emit();
      }
    },

    // ================= 时钟与潮汐物理演进 =================
    formatWatchTime() {
      const S = this.S;
      if (S.phase === 'protect') {
        const mm = String(Math.floor(S.protectSec / 60)).padStart(2, '0');
        const ss = String(S.protectSec % 60).padStart(2, '0');
        return `保护期 ${mm}:${ss} / 05:00`;
      }
      const mm = String(S.elapsedMin).padStart(2, '0');
      return `考场计时 ${mm}:00 / 90:00`;
    },

    recalcTide() {
      const S = this.S;
      if (S.wb.gateSealedShut) {
        S.tideMeters = Math.min(S.tideMeters, 1.45);
        return;
      }
      if (S.wb.pumpStarted && !S.wb.pumpDisabled) {
        S.tideMeters = 0.85;
        return;
      }
      // 0~5min 保护期维持 1.4m，5~90min 线性涨潮至 3.8m（约 72min 越过 3.2m 暗礁线）
      const progress = clamp((S.elapsedMin - 5) / 85, 0, 1);
      S.tideMeters = Number((1.4 + progress * 2.4).toFixed(2));
    },

    advanceTime(deltaObj) {
      const S = this.S;
      if (S.stage !== 'play' || S.activeCrisis) return;

      if (S.phase === 'protect') {
        const sec = deltaObj.sec || 50;
        S.protectSec = Math.min(300, S.protectSec + sec);
        S.elapsedMin = Math.floor(S.protectSec / 60);

        // 04:20 (260s) 致命伏笔判定：方锐若未被提前拉走，踩入东栈桥黑水洼！
        if (
          S.protectSec >= 260 &&
          !S.flags.fang_intercepted_early &&
          !S.flags.fang_puddle_triggered
        ) {
          S.flags.fang_puddle_triggered = true;
          if (global.EXAM2_STORY) {
            global.EXAM2_STORY.triggerFangPuddleCrisis();
          }
          return;
        }

        if (S.protectSec >= 300) {
          if (global.EXAM2_STORY) {
            global.EXAM2_STORY.endProtectionAndStartRound1();
          }
        }
        return;
      }

      const min = deltaObj.min || 4;
      S.elapsedMin = Math.min(90, S.elapsedMin + min);
      this.recalcTide();

      // 35 分钟自动推送第二轮抉择考题（若尚未发布）
      if (S.elapsedMin >= 35 && S.round < 2) {
        if (global.EXAM2_STORY) global.EXAM2_STORY.triggerRound2Prompt();
        return;
      }

      // 52 分钟且已完成第二轮作答后，若尚未进入第二幕转折，自动触发第二幕
      if (S.elapsedMin >= 52 && S.round >= 2 && S.round2Choice && !S.flags.act2_resolved) {
        if (global.EXAM2_STORY) global.EXAM2_STORY.triggerAct2TurningPoint();
        return;
      }

      // 85 分钟潮位越过 3.2m 暗礁线，推送第三轮终局登艇信号
      if (S.elapsedMin >= 85 && S.flags.act2_resolved && S.round < 3) {
        if (global.EXAM2_STORY) global.EXAM2_STORY.triggerRound3LaunchReady();
      }
    },

    // ================= 叙事节拍与房间名称 =================
    getRoomName(roomId) {
      const r = global.EXAM2_DATA.ROOMS[roomId];
      if (!r) return roomId || '';
      const S = this.S;
      if (!S) return r.initialName || r.name;
      const unlocked =
        (r.revealFlag && S.flags[r.revealFlag]) ||
        (r.revealDoc && S.docs.includes(r.revealDoc));
      return unlocked ? (r.revealedName || r.name) : (r.initialName || r.name);
    },

    beginScene(sceneId, title, beats, choices) {
      const S = this.S;
      S.sceneId = sceneId;
      S.sceneTitle = title || S.sceneTitle;
      S.sceneStartIdx = S.history.length;
      beats.forEach(b => {
        S.history.push({
          type: b.type || 'narration',
          speaker: b.speaker || '',
          portrait: b.portrait || '',
          emotion: b.emotion || 'calm',
          time: this.formatWatchTime(),
          text: b.text
        });
      });
      const paceOn = !global.AudioEngine || global.AudioEngine.paceEnabled !== false;
      S.revealedCount = paceOn ? Math.min(2, beats.length) : beats.length;
      S.pendingChoices = Array.isArray(choices) ? choices : [];
    },

    pushLog(type, text, extra) {
      const S = this.S;
      S.history.push(Object.assign({
        type: type || 'narration',
        time: this.formatWatchTime(),
        text
      }, extra || {}));
      S.revealedCount = this.getCurrentSceneItems().length;
    },

    getCurrentSceneItems() {
      const S = this.S;
      return S.history.slice(S.sceneStartIdx || 0);
    },

    getVisibleSceneItems() {
      const all = this.getCurrentSceneItems();
      return all.slice(0, this.S.revealedCount || all.length);
    },

    hasUnrevealedBeats() {
      return this.getVisibleSceneItems().length < this.getCurrentSceneItems().length;
    },

    advanceBeat() {
      if (!this.hasUnrevealedBeats()) return;
      this.S.revealedCount += 1;
      this.emit();
    },

    revealAllBeats() {
      this.S.revealedCount = this.getCurrentSceneItems().length;
      this.emit();
    },

    // ================= 秒级危机反应窗 =================
    openCrisis(crisisObj) {
      this.clearCrisisTimer();
      this.S.activeCrisis = crisisObj;
      if (global.AudioEngine) {
        global.AudioEngine.playBgm('crisis');
        global.AudioEngine.playSfx('watch');
      }
      this.startCrisisCountdown();
      this.emit();
    },

    startCrisisCountdown() {
      this.clearCrisisTimer();
      // 仅在浏览器真实 DOM 环境下启动秒表，Node 自动化测试可确定性手动调用 resolveCrisis / timeoutCrisis
      if (typeof window === 'undefined' || !window.document) return;
      this._crisisTimer = setInterval(() => {
        if (!this.S || !this.S.activeCrisis) {
          this.clearCrisisTimer();
          return;
        }
        this.S.activeCrisis.secondsLeft = Math.max(0, this.S.activeCrisis.secondsLeft - 1);
        if (this.S.activeCrisis.secondsLeft <= 0) {
          this.timeoutCrisis();
          return;
        }
        this.emit();
      }, 1000);
    },

    clearCrisisTimer() {
      if (this._crisisTimer) {
        clearInterval(this._crisisTimer);
        this._crisisTimer = null;
      }
    },

    resolveCrisis(optionId) {
      const S = this.S;
      if (!S || !S.activeCrisis) return;
      const crisisId = S.activeCrisis.id;
      this.clearCrisisTimer();
      S.activeCrisis = null;
      if (global.EXAM2_STORY) {
        global.EXAM2_STORY.onCrisisResolved(crisisId, optionId);
      }
      this.emit();
    },

    timeoutCrisis() {
      const S = this.S;
      if (!S || !S.activeCrisis) return;
      const crisisId = S.activeCrisis.id;
      this.clearCrisisTimer();
      S.activeCrisis = null;
      if (global.EXAM2_STORY) {
        global.EXAM2_STORY.onCrisisResolved(crisisId, '__TIMEOUT__');
      }
      this.emit();
    },

    // ================= 原件翻验与物理机关交互 =================
    runDocAction(actionKey) {
      const S = this.S;
      if (actionKey === 'flip_tide_chart' && !S.flags.tide_chart_flipped) {
        S.flags.tide_chart_flipped = true;
        this.addContribution(5, '刮开潮汐表背面盐霜，发现轮机长关于排干泵震动与干闸死路的警告');
        S.toast = '已刮净背面盐霜，露出了轮机长的红铅笔手写批注！';
      } else if (actionKey === 'flip_sluice_order' && !S.flags.sluice_order_back) {
        S.flags.sluice_order_back = true;
        this.addContribution(5, '查获报修单复写纸背面的 80kg 锚链配重与顶梁吊耳记录');
        S.toast = '已在第三联复写纸背面发现门后 80.4kg 锚链配重与 1 吨工字钢吊耳记录！';
      }
      this.emit();
    },

    runWorkbenchAction(wbId, partId, actionId) {
      if (global.EXAM2_STORY) {
        global.EXAM2_STORY.handleWorkbench(wbId, partId, actionId);
      }
      this.emit();
    },

    // ================= 终局结算、立誓与跨向主大厅同步 =================
    isMiracleReady() {
      const S = this.S;
      return Boolean(
        S.npcs.fang.savedClean &&
        !S.npcs.fang.parasitized &&
        S.wb.pumpDisabled &&
        S.wb.pulleyRigged &&
        S.wb.slipknotTiedToBoat &&
        S.wb.hoseRepaired &&
        S.npcs.zhou.alive &&
        S.npcs.chen.alive
      );
    },

    finishExam(endingId, rankTitle, rankDesc, worldline) {
      this.clearCrisisTimer();
      const S = this.S;
      S.roundDone[3] = true;
      const base = (S.roundDone[1] ? 25 : 15) + (S.roundDone[2] ? 25 : 10) + 40;
      const bonus = S.contributionScore;
      const fee = 60;
      const missingHp = S.maxHp - S.hp;
      let repair = 0;
      if (missingHp >= 60) repair = 20;
      else if (missingHp >= 25 || S.bleeding) repair = 15;
      else if (missingHp >= 8) repair = 8;
      if (S.flags.blood_jade_used) repair += 15;
      if (endingId === 'IF_MIRACLE') repair = Math.min(repair, 5);

      const netEarned = base + bonus - fee - repair;
      const totalPoints = netEarned + S.carryPoints;
      const survivors = Object.values(S.npcs).filter(n => n.alive).map(n => n.id);

      if (totalPoints < 0) {
        this.triggerGameOver(
          `救生艇虽冲出防波堤，但本场基础分(+${base})＋贡献(+${bonus})＋上场结余(+${S.carryPoints})扣除基础费(-${fee})与躯体修复费(-${repair})后，总积分跌至负数（${totalPoints} 分）。深红旋涡降下抹杀白光。`,
          '提示：结算总积分低于零点，执行抹杀。',
          'sys_erasure'
        );
        return;
      }

      // 依设计总纲：第 2 场通关后累计达 45~60+ 分，正式开放 C 级查看权限
      S.points = endingId === 'IF_MIRACLE' ? Math.max(78, totalPoints) : Math.max(60, totalPoints);
      S.cTierUnlocked = true;
      S.stage = 'space';
      S.phase = 'ending';
      S.modal = null;

      S.settlement = {
        endingId,
        rank: rankTitle,
        rankDesc,
        worldline, // 'lone_sword_vow' | 'old_squad_survives' | 'bitter_remnant'
        base,
        bonus,
        carry: S.carryPoints,
        fee,
        repair,
        netEarned,
        totalPoints: S.points,
        survivors
      };

      try {
        localStorage.setItem('DEATH_EXAM_S1E2_RESULT', JSON.stringify({
          exam2_cleared: true,
          ending_id: endingId,
          worldline,
          survivors,
          points_remaining: S.points,
          c_tier_unlocked: true,
          shop_owned: S.shopOwned,
          vow_taken: S.flags.vow_taken
        }));
      } catch {}

      if (global.AudioEngine) {
        global.AudioEngine.playBgm('white_space');
        global.AudioEngine.playSfx('gate_unseal');
        global.AudioEngine.playSystemBroadcast(
          'sys_exam_clear',
          '第三轮考核已完成。救生艇已驶离黑水海域，正在传回死考空间大厅。'
        );
      }
      this.emit();
    },

    triggerGameOver(reason, spokenOverride, voiceKeyOverride) {
      this.clearCrisisTimer();
      this.S.stage = 'gameover';
      this.S.modal = null;
      this.S.gameOverReason = reason;
      if (global.AudioEngine) {
        global.AudioEngine.playSystemBroadcast(
          voiceKeyOverride || 'sys_dead_player',
          spokenOverride || '播报：考生 C N 零九四七一，已葬身黑水船坞。'
        );
      }
      this.emit();
    },

    // ================= 72小时休整、不杀剑道立誓与主终端同步 =================
    takeSwordVow() {
      const S = this.S;
      if (S.flags.vow_taken) return;
      S.flags.vow_taken = true;
      S.stats.WIL += 2;
      S.spaceNote = '你用干净软布一点点擦去旧剑刃口干涸的黑血，在空寂的半圆大厅里默念《列子·汤问》：“吾有三剑，皆不能杀人……随过随合，觉疾而不血刃。”握剑不为争锋夺命，只为从今往后再不让伸向同伴的死路从眼皮底下漏过去（意志 WIL +2）！';
      this.emit();
    },

    buySpaceItem(itemId) {
      const S = this.S;
      const it = global.EXAM2_DATA.SPACE_SHOP_ITEMS.find(x => x.id === itemId);
      if (!it) return false;
      if (it.requiresC && !S.cTierUnlocked) return false;
      if (S.shopOwned.includes(itemId) || S.points < it.price) return false;
      S.points -= it.price;
      S.shopOwned.push(itemId);
      S.spaceNote = `指尖探入深红旋涡，扣除 ${it.price} 积分——【${it.name}】化作流光没入掌心！已同步记入你的跨场剑修构筑。`;
      this.emit();
      return true;
    },

    spaceRestAction(act) {
      const S = this.S;
      if (S.restAP <= 0) return;
      S.restAP -= 1;
      const isMiracle = S.settlement && S.settlement.worldline === 'old_squad_survives';
      if (act === 'doors') {
        S.spaceNote = isMiracle
          ? '隔壁周衡和陈默的房门亮着温暖的微光！周衡提着两罐冰镇啤酒走出来重重捶了下你的胸口：“好小子，80公斤锚链挂滑轮亏你想得出来！下场不管分到哪儿，咱老队接着并肩闯！”'
          : '你独自走到弧廊旁——写着【CN-04118 周衡】与【CN-06895 陈默】的两扇私人房门已经彻底褪成死灰，门牌清空。系统冰冷提示：原小队仅余单人留守，下场将强制分配新一批考生入驻本空间。';
      } else if (act === 'practice') {
        S.stats.AGI += 1;
        S.spaceNote = S.shopOwned.includes('C001')
          ? '你在私人训练室闭目挥演《宵练剑意》，青白剑气如水幕随过随合，十米之内落叶未沾衣角已被柔劲尽数荡开（AGI +1）。'
          : '你在私人训练室反复演练截击与收剑护身步法，虎口崩裂的旧痕已化作更稳的握剑肌肉记忆（AGI +1）。';
      } else if (act === 'arrival') {
        S.spaceNote = isMiracle
          ? '72 小时休整倒计时归零！深红旋涡旁骤然亮起数道传送白光——身披深黑长风衣的青年（严辞）、眼神凌厉的战术夹克少年（陆烬）与戴细框眼镜的机能服少女（许檀）踏入大厅，与你们老队四目相对！【老队存续世界线已激活】'
          : '72 小时休整结束！空荡荡的原空间大厅中央骤然亮起五道刺目白光——严辞、陆烬、许檀与另外两名新人自白光中走出。你按住腰间新换的守御法剑，迎上了他们审视的目光。';
      }
      this.emit();
    },

    /**
     * 将本场结算后的积分、C级权限、玩家代号与兑换构筑无缝写入主终端 `infinity_sim_state_v1`
     * 完全兼容 sim/engine/rule_engine.js，零侵入主大厅源码！
     */
    syncToMainSimulator() {
      const S = this.S;
      if (!S || !S.settlement) return null;

      const catalog = (global.INFINITY && Array.isArray(global.INFINITY.SHOP_CATALOG))
        ? global.INFINITY.SHOP_CATALOG
        : [];
      const catalogMap = Object.create(null);
      catalog.forEach(item => {
        if (item && item.id) catalogMap[item.id] = clone(item);
      });

      const loadout = [];
      const seen = new Set();
      (S.shopOwned || []).forEach(id => {
        if (seen.has(id)) return;
        seen.add(id);
        if (catalogMap[id]) {
          loadout.push(catalogMap[id]);
        }
      });

      const baseStats = {
        phy: S.stats.PHY || 11,
        agi: S.stats.AGI || 11,
        obs: S.stats.OBS || 12,
        wil: S.stats.WIL || 12
      };

      let phy = baseStats.phy;
      let agi = baseStats.agi;
      let obs = baseStats.obs;
      let wil = baseStats.wil;
      let energyBonus = 0;
      loadout.forEach(it => {
        if (!it || !it.powerDelta) return;
        phy += Number(it.powerDelta.phy) || 0;
        agi += Number(it.powerDelta.agi) || 0;
        obs += Number(it.powerDelta.obs) || 0;
        wil += Number(it.powerDelta.wil) || 0;
        energyBonus += Number(it.powerDelta.energy) || 0;
      });

      const maxHp = Math.max(80, 100 + Math.max(0, (phy - 10) * 6));
      const maxEnergy = Math.max(60, 100 + energyBonus);
      const maxSanity = Math.max(80, 100 + Math.max(0, (wil - 10) * 4));
      const isMiracle = S.settlement.worldline === 'old_squad_survives';

      const simState = {
        version: 1,
        mode: 'hall',
        cycle: 2,
        worldline: S.settlement.worldline,
        player: {
          name: S.playerName || '陆寻',
          callsign: S.playerCode || 'CN-09471',
          points: S.points,
          permission: 'C',
          hp: maxHp,
          maxHp,
          energy: maxEnergy,
          maxEnergy,
          sanity: maxSanity,
          maxSanity,
          baseStats,
          derivedStats: { phy, agi, obs, wil, maxHp, maxEnergy, maxSanity },
          loadout,
          cooldowns: {},
          examsCleared: 2,
          history: [
            { exam: '白雾古宅', result: '生还' },
            { exam: '黑水船坞', result: S.settlement.rank, worldline: S.settlement.worldline }
          ]
        },
        relationships: {},
        worldFeed: {
          unlockedCount: 5,
          customBulletins: [
            isMiracle
              ? '【跨场蝴蝶效应 · 老队存续线】《黑水船坞》零伤亡破局！周衡（CN-04118）与陈默（CN-06895）全员生还留驻空间，与新入驻的严辞、陆烬、许檀形成双队合流态势。'
              : '【剑道立誓 · 守御之始】经历《黑水船坞》老队覆灭之痛，CN-09471 独活留守原空间并立誓主修“古典不杀守御剑道”，五道白光随即送来严辞、陆烬、许檀等新人。'
          ]
        },
        hallLog: [
          {
            id: 'LOG_EXAM2_IMPORT',
            time: '00:00:00',
            type: 'system',
            speaker: '空间大厅 · 跨场档案接续',
            text: isMiracle
              ? `已继承《黑水船坞》【逆转黑潮·零牺牲】存档！当前持有 ${S.points} 积分与 C 级权限，已携 ${loadout.length} 项武装与严辞小队汇合。`
              : `已继承《黑水船坞》【不杀剑道立誓】存档！当前持有 ${S.points} 积分与 C 级权限，已携 ${loadout.length} 项武装迎接严辞、陆烬、许檀入驻空间。`
          }
        ],
        sparringStats: { count: 0, lastResult: null },
        exam: null,
        lastSettlement: null
      };

      try {
        if (global.localStorage) {
          global.localStorage.setItem('infinity_sim_state_v1', JSON.stringify(simState));
        }
      } catch {}

      S.spaceSynced = true;
      S.spaceNote = '跨场构筑与世界线档案已写入深红漩涡主终端（infinity_sim_state_v1）！正在前往空间主大厅……';
      this.emit();
      return simState;
    }
  };

  global.EXAM2_ENGINE = Engine;
})(typeof window !== 'undefined' ? window : globalThis);
