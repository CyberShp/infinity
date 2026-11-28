// ============================================================================
// 《全球死考 · 第三场：坠星列车》v1.0 — 核心状态机、15分钟折舱物理、秒级斩缆窗与四人建队同步引擎
// ============================================================================
(function (global) {
  'use strict';

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function clamp(val, min, max) {
    return Math.max(min, Math.min(max, val));
  }

  function mapShopIdToExam3Item(shopId) {
    const map = {
      C001: 'xiaolian_manual',
      C002: 'bronze_sword',
      C003: 'bronze_sword',
      C004: 'huangshen_seal',
      C005: 'golden_gate_ward',
      A008: 'meme_earplugs',
      T009: 'carbon_pulley',
      G001: 'med_spray'
    };
    return map[shopId] || null;
  }

  function createInitialState(stage) {
    const DATA = global.EXAM3_DATA;
    const bridge = global.FallingTrainSave && typeof global.FallingTrainSave.readExam2Bridge === 'function'
      ? global.FallingTrainSave.readExam2Bridge()
      : null;

    return {
      version: '1.0',
      stage: stage || 'loadout_select', // loadout_select | play | space | gameover
      phase: 'protect',                 // protect (0~10min) | explore (10~45min) | finale | ending
      elapsedMin: 0,                    // 0 -> 45 分钟（45min 大气层彻底解体；每 15min 发生一次 90° 旋转折叠）
      breakupMin: 45,
      foldAngle: 0,                     // 0° 水平伪装态 | 90° 减压折叠对齐态 | 180° 二次翻转态
      foldCount: 0,
      altitudeKm: 118,                  // 轨道高度：118km -> 38km 稠密大气层解体线
      difficulty: 'D+',                 // 赵凯拉阀或玩家误开 2 号气闸后升至 C+

      round: 0,                         // 0 保护期 | 1 选择安全车厢(20) | 2 补全脱轨真因(25) | 3 有效接驳口脱离(35)
      roundDone: { 1: false, 2: false, 3: false },
      round1Choice: null,
      round2Answer: null,

      // 玩家与跨场世界线继承
      presetId: null,
      inheritedFromExam2: !!bridge,
      bridgeSnapshot: bridge ? clone(bridge) : null,
      worldline: (bridge && bridge.worldline) || 'lone_sword_vow', // 'lone_sword_vow' | 'old_squad_survives'
      playerName: '陆寻',
      playerCode: 'CN-09471',
      stats: { PHY: 11, AGI: 12, OBS: 12, WIL: 13 },
      hp: 100,
      maxHp: 100,
      qi: 100,
      maxQi: 100,
      room: 'pod_6',

      bag: [],
      bagCap: 8,
      roomDrops: {},
      evidence: [],
      docs: [],
      carryPoints: bridge ? Math.max(0, Number(bridge.points_remaining) || 0) : 0,
      shopOwned: bridge && Array.isArray(bridge.shop_owned) ? clone(bridge.shop_owned) : [],

      // 轨道舱物理机关状态
      wb: {
        coinDropped: false,
        portholeChecked: false,
        blackboxDumped: false,
        pod4UnlockedElectronic: false,
        pod4WardPlaced: false,
        pod4HatchPried: false,
        pod2ValvePulledByPlayer: false,
        pod2Warned: false,
        b04CryoInspected: false,
        b04ResearcherExtracted: false
      },

      npcs: clone(DATA.NPC_TEMPLATES),

      flags: {
        veteran_speech_given: false,
        gravity_tested: false,
        porthole_touched: false,
        pod3_scouted: false,
        pod2_scouted: false,
        pod7_scouted: false,
        hounds_defeated: false,
        xutan_saved_unscathed: false,
        guide_released: false,
        lujin_airlock_saved: false,
        optional_b04_prompted: false,
        optional_b04_accepted: false,
        squad_charter_formed: false,
        searched: {},
        talked: {}
      },

      activeCrisis: null,
      sceneId: 'intro_train',
      sceneTitle: '',
      sceneStartIdx: 0,
      revealedCount: 0,
      pendingChoices: [],
      modal: null,
      history: [],
      toast: null,

      contributionScore: 0,
      contributionLog: [],
      settlement: null,
      points: 0,
      restAP: 3,
      spaceNote: '',
      spaceSynced: false,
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
      if (global.FallingTrainSave && typeof global.FallingTrainSave.write === 'function') {
        global.FallingTrainSave.write(this.S);
      } else {
        try { localStorage.setItem('death_exam_s1e3_save_v1', JSON.stringify(this.S)); } catch {}
      }
    },

    load() {
      let data = null;
      if (global.FallingTrainSave && typeof global.FallingTrainSave.read === 'function') {
        data = global.FallingTrainSave.read();
      } else {
        try { data = JSON.parse(localStorage.getItem('death_exam_s1e3_save_v1')); } catch {}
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

    // ================= 构筑载入与黑水船坞世界线继承 =================
    applyLoadoutAndStart(modeId) {
      const S = this.S;
      const DATA = global.EXAM3_DATA;
      S.bag = [];
      S.evidence = [];
      S.docs = [];

      if (modeId === 'inherit' && S.bridgeSnapshot) {
        S.presetId = 'inherit';
        const b = S.bridgeSnapshot;
        S.worldline = b.worldline === 'old_squad_survives' ? 'old_squad_survives' : 'lone_sword_vow';
        S.carryPoints = Math.max(0, Number(b.points_remaining) || 0);
        S.shopOwned = Array.isArray(b.shop_owned) ? clone(b.shop_owned) : [];

        S.shopOwned.forEach(shopId => {
          const itemId = mapShopIdToExam3Item(shopId);
          if (itemId) this.addItem(itemId, true);
        });
        if (!this.hasItem('bronze_sword')) {
          this.addItem('bronze_sword', true);
          if (!S.shopOwned.includes('C002')) S.shopOwned.push('C002');
        }
        if (!this.hasItem('xiaolian_manual')) {
          this.addItem('xiaolian_manual', true);
          if (!S.shopOwned.includes('C001')) S.shopOwned.push('C001');
        }
      } else {
        const preset = DATA.LOADOUT_PRESETS.find(p => p.id === modeId) || DATA.LOADOUT_PRESETS[0];
        S.presetId = preset.id;
        S.worldline = preset.worldline;
        S.stats = clone(preset.stats);
        S.carryPoints = preset.points;
        S.shopOwned = clone(preset.shopOwned);
        preset.items.forEach(id => this.addItem(id, true));
      }

      S.stage = 'play';
      S.phase = 'protect';
      S.elapsedMin = 0;
      S.foldAngle = 0;
      S.altitudeKm = 118;
      S.room = 'pod_6';
      S.toast = null;

      if (global.EXAM3_STORY) {
        global.EXAM3_STORY.startOpeningScene();
      }
      this.emit();
    },

    hasItem(itemId) {
      if (!this.S) return false;
      return this.S.bag.includes(itemId) || this.S.evidence.includes(itemId);
    },

    hasDefensiveWard() {
      return this.hasItem('golden_gate_ward') || this.hasItem('huangshen_seal') || this.S.wb.pod4WardPlaced;
    },

    addItem(itemId, silent) {
      const S = this.S;
      const it = global.EXAM3_DATA.ITEMS[itemId];
      if (!it) return false;
      if (it.cat === 'evidence') {
        if (!S.evidence.includes(itemId)) S.evidence.push(itemId);
        return true;
      }
      if (S.bag.includes(itemId)) return true;
      if (S.bag.length >= S.bagCap) {
        S.roomDrops[S.room] = S.roomDrops[S.room] || [];
        if (!S.roomDrops[S.room].includes(itemId)) S.roomDrops[S.room].push(itemId);
        if (!silent) S.toast = `背囊已满，【${it.name}】暂放于本舱卡槽`;
        return false;
      }
      S.bag.push(itemId);
      return true;
    },

    removeItem(itemId, toRoom) {
      const S = this.S;
      const idx = S.bag.indexOf(itemId);
      if (idx < 0) return false;
      S.bag.splice(idx, 1);
      if (toRoom) {
        S.roomDrops[S.room] = S.roomDrops[S.room] || [];
        if (!S.roomDrops[S.room].includes(itemId)) S.roomDrops[S.room].push(itemId);
      }
      return true;
    },

    pickupRoomDrop(itemId) {
      const S = this.S;
      const arr = S.roomDrops[S.room] || [];
      const idx = arr.indexOf(itemId);
      if (idx < 0) return false;
      if (this.addItem(itemId, false)) {
        arr.splice(idx, 1);
        this.emit();
        return true;
      }
      this.emit();
      return false;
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
        this.triggerGameOver(deathReason || '你在坠入大气层的轨道实验舱链中力竭牺牲。');
      }
    },

    useConsumable(itemId) {
      const S = this.S;
      if (itemId === 'med_spray' && this.hasItem('med_spray')) {
        const idx = S.bag.indexOf('med_spray');
        if (idx >= 0) S.bag.splice(idx, 1);
        S.hp = Math.min(S.maxHp, S.hp + 45);
        S.toast = '已使用治疗喷雾，HP +45';
        this.emit();
      }
    },

    // ================= 轨道坠落高度与 15 分钟旋转折舱计算 =================
    formatWatchTime() {
      const S = this.S;
      const mm = String(S.elapsedMin).padStart(2, '0');
      if (S.phase === 'protect') {
        return `新人保护期 ${mm}:00 / 10:00`;
      }
      return `解体倒计 ${String(Math.max(0, S.breakupMin - S.elapsedMin)).padStart(2, '0')}:00｜高度 ${S.altitudeKm}km`;
    },

    recalcOrbitalPhysics() {
      const S = this.S;
      const progress = clamp(S.elapsedMin / S.breakupMin, 0, 1);
      S.altitudeKm = Math.round(118 - progress * 80); // 118km -> 38km
      const newFoldCount = Math.floor(S.elapsedMin / 15);
      if (newFoldCount > S.foldCount) {
        S.foldCount = newFoldCount;
        S.foldAngle = (S.foldCount * 90) % 180; // 15min->90°, 30min->0°(或锁定90°接驳对齐), 45min解体
        if (S.foldCount >= 1) S.foldAngle = 90; // 一旦首次旋转即进入 90° 顶舱接驳环暴露态
        this.pushLog(
          'system',
          `【轨道链减压协议触发】整座八舱圆环发出震耳金属扭转声，完成第 ${S.foldCount} 次 90° 旋转折叠！4 号中段舱顶部暗藏的圆形应急接驳环已转向外侧弹射轴线（当前轨道高度 ${S.altitudeKm}km）！`
        );
      }
    },

    advanceTime(minDelta) {
      const S = this.S;
      if (S.stage !== 'play' || S.activeCrisis) return;
      const prevMin = S.elapsedMin;
      S.elapsedMin = Math.min(S.breakupMin, S.elapsedMin + (minDelta || 3));
      this.recalcOrbitalPhysics();

      // 保护期第 6 分钟：伪造温柔广播 + 严辞硬币微失重首秀
      if (S.phase === 'protect' && prevMin < 6 && S.elapsedMin >= 6 && !S.flags.gravity_tested) {
        if (global.EXAM3_STORY) global.EXAM3_STORY.triggerSixMinuteCoinBeat();
        return;
      }

      // 第 10 分钟：保护期结束，发布第一轮“30分钟内进入安全车厢”考题
      if (S.phase === 'protect' && S.elapsedMin >= 10) {
        if (global.EXAM3_STORY) global.EXAM3_STORY.endProtectAndStartRound1();
        return;
      }

      // 若已排完黑匣日志且完成第二轮推理，推进至 32 分钟触发第三幕赵凯拉阀与陆烬气闸夹杀
      if (
        S.phase === 'explore' &&
        S.wb.blackboxDumped &&
        S.roundDone[2] &&
        !S.flags.guide_released &&
        S.elapsedMin >= 30
      ) {
        if (global.EXAM3_STORY) global.EXAM3_STORY.triggerAct3AirlockClimax();
      }
    },

    getRoomName(roomId) {
      const r = global.EXAM3_DATA.ROOMS[roomId];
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
      return this.S.history.slice(this.S.sceneStartIdx || 0);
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
      const cid = S.activeCrisis.id;
      this.clearCrisisTimer();
      S.activeCrisis = null;
      if (global.EXAM3_STORY) global.EXAM3_STORY.onCrisisResolved(cid, optionId);
      this.emit();
    },

    timeoutCrisis() {
      const S = this.S;
      if (!S || !S.activeCrisis) return;
      const cid = S.activeCrisis.id;
      this.clearCrisisTimer();
      S.activeCrisis = null;
      if (global.EXAM3_STORY) global.EXAM3_STORY.onCrisisResolved(cid, '__TIMEOUT__');
      this.emit();
    },

    runDocAction(act) {
      const S = this.S;
      if (act === 'touch_porthole' && !S.flags.porthole_touched) {
        S.flags.porthole_touched = true;
        this.addItem('ev_microgravity', true);
        this.addContribution(8, '实测双层石英舷窗高温与 ORB-CHAIN-09 航天钢印，彻底戳穿地下隧道伪装');
        S.toast = '已撕开地铁广告伪装贴纸，发现【ORB-CHAIN-09 近地轨道再入大气层】真实铭牌！';
      }
      this.emit();
    },

    runWorkbenchAction(wbId, partId, actionId) {
      if (global.EXAM3_STORY) {
        global.EXAM3_STORY.handleWorkbench(wbId, partId, actionId);
      }
      this.emit();
    },

    // ================= 终局结算、四人正式建队（G037）与主大厅同步 =================
    finishExam(endingId, rankTitle, rankDesc) {
      this.clearCrisisTimer();
      const S = this.S;
      S.roundDone[3] = true;
      const base = (S.roundDone[1] ? 20 : 10) + (S.roundDone[2] ? 25 : 10) + 35; // 满分 80
      const bonus = S.contributionScore;
      const fee = 60;
      const missingHp = S.maxHp - S.hp;
      const repair = missingHp >= 50 ? 18 : (missingHp >= 15 ? 10 : 0);

      const netEarned = base + bonus - fee - repair;
      const totalPoints = netEarned + S.carryPoints;
      const survivors = Object.values(S.npcs).filter(n => n.alive).map(n => n.id);

      if (totalPoints < 0) {
        this.triggerGameOver(
          `虽乘逃生环脱离大气层解体火海，但本场基础分(+${base})＋贡献(+${bonus})＋带入余分(+${S.carryPoints})扣除基础费(-${fee})与修复费(-${repair})后跌破零点（${totalPoints} 分），惨遭抹杀。`
        );
        return;
      }

      // 依 03-坠星列车.md 第四节账单：净落约 55+ 分，足够四人分摊 G037 建队凭证后再换 B026 先天剑骨(45) 或 C019 炼气守御心法(55)
      S.points = Math.max(72, totalPoints);
      S.stage = 'space';
      S.phase = 'ending';
      S.modal = null;

      S.settlement = {
        endingId,
        rank: rankTitle,
        rankDesc,
        worldline: S.worldline,
        base,
        bonus,
        carry: S.carryPoints,
        fee,
        repair,
        netEarned,
        totalPoints: S.points,
        survivors,
        b04Saved: S.wb.b04ResearcherExtracted
      };

      this.persistResultBridge();

      if (global.AudioEngine) {
        global.AudioEngine.playBgm('white_space');
        global.AudioEngine.playSfx('gate_unseal');
        global.AudioEngine.playSystemBroadcast(
          'sys_exam_clear',
          '第三场死考坠星列车已完成。有效接驳环弹射成功，正在为您与存活新人结算高评价奖励。'
        );
      }
      this.emit();
    },

    triggerGameOver(reason) {
      this.clearCrisisTimer();
      this.S.stage = 'gameover';
      this.S.modal = null;
      this.S.gameOverReason = reason;
      if (global.AudioEngine) {
        global.AudioEngine.playSystemBroadcast('sys_dead_player', '播报：考生 C N 零九四七一，已随轨道实验链焚毁。');
      }
      this.emit();
    },

    persistResultBridge() {
      const S = this.S;
      if (!S || !S.settlement) return;
      try {
        localStorage.setItem('DEATH_EXAM_S1E3_RESULT', JSON.stringify({
          exam3_cleared: true,
          ending_id: S.settlement.endingId,
          worldline: S.worldline,
          survivors: S.settlement.survivors,
          b04_saved: S.wb.b04ResearcherExtracted,
          squad_founded: S.flags.squad_charter_formed,
          points_remaining: S.points,
          shop_owned: S.shopOwned
        }));
      } catch {}
    },

    formOfficialSquad() {
      const S = this.S;
      if (S.flags.squad_charter_formed) return false;
      const shareCost = 20; // 严辞与陆烬拿了首考超高新人破局奖励主动出大头，你分摊 20 分凑齐 G037(100分)！
      if (S.points < shareCost) {
        S.spaceNote = `凑分购入【G037 小队正式建队凭证】需你分摊 ${shareCost} 分，当前余额不足。`;
        this.emit();
        return false;
      }
      S.points -= shareCost;
      S.flags.squad_charter_formed = true;
      if (!S.shopOwned.includes('G037')) S.shopOwned.push('G037');
      S.spaceNote = S.worldline === 'old_squad_survives'
        ? '严辞、陆烬、许檀与你凑齐 100 分兑下【G037 小队正式建队凭证】！周衡笑着把老队徽章拍在严辞掌心：“行啊后生仔，脑子比我快，以后战术大局听严辞的，老陆寻管守御控场，我跟陈默给你们压阵！”双队正式缔结同盟！'
        : '你把老队留下的空房间钥匙郑重收进抽屉，与严辞、陆烬、许檀四人合资兑下【G037 小队正式建队凭证】（你仅分摊 20 分，严辞与陆烬用首考暴涨的新人评价分包揽了大头）！你主动将队长之位推给大局观最恐怖的严辞，许檀任副队，陆烬任主 C，你坐稳全队最信赖的控防剑修前辈位！';
      this.persistResultBridge();
      this.emit();
      return true;
    },

    buySpaceItem(itemId) {
      const S = this.S;
      const it = global.EXAM3_DATA.SPACE_SHOP_ITEMS.find(x => x.id === itemId);
      if (!it || S.shopOwned.includes(itemId) || S.points < it.price) return false;
      S.points -= it.price;
      S.shopOwned.push(itemId);
      S.spaceNote = `已从深红旋涡兑出 C 级核心【${it.name}】（-${it.price} 分）！你的古典守御剑道正式跨入炼气/剑骨成型期！`;
      this.persistResultBridge();
      this.emit();
      return true;
    },

    spaceRestAction(act) {
      const S = this.S;
      if (S.restAP <= 0) return;
      S.restAP -= 1;
      if (act === 'yanci_talk') {
        S.spaceNote = '严辞站在深红旋涡下翻看公共战区预告，头也不回地递给你一杯清茶：“前辈，我在坠星列车上算过你的出剑时机——你不贪人头，每一剑都卡在队友必死的节点上。有你兜底，下场《万仙疫城》我敢把战术推到极限。”';
      } else if (act === 'lujin_spar') {
        S.stats.AGI += 1;
        S.spaceNote = '训练场里，刚刚换上电磁轨道步枪雏形的陆烬向你讨教十招，结果三次突进全被你的《宵练剑意》柔劲卸偏。少年擦了把汗心服口服：“气闸门那剑我记一辈子，以后谁想碰我后背，先过前辈你的剑界。”（AGI +1）';
      } else if (act === 'xutan_decode') {
        S.stats.OBS += 1;
        S.spaceNote = S.wb.b04ResearcherExtracted
          ? '许檀抱着平板兴奋地冲过来：“前辈！从 B-04 林博士休眠舱带回的星轨索引破译出一角了——下一场《万仙疫城》的模因石碑跟轨道实验体居然用的是同一套底层编码！”（OBS +1）'
          : '许檀把 5 号舱拷回的总线残片做成抗模因滤波补丁装进全队耳麦：“下次我保证不多贪那十秒了……好吧最多贪五秒！”（OBS +1）';
      }
      this.emit();
    },

    /**
     * 将正式建队后的四人关系（严辞/陆烬/许檀高信赖度）、C级剑骨/心法构筑与积分写入主终端 `infinity_sim_state_v1`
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
        if (catalogMap[id]) loadout.push(catalogMap[id]);
      });

      const baseStats = {
        phy: S.stats.PHY || 12,
        agi: S.stats.AGI || 13,
        obs: S.stats.OBS || 13,
        wil: S.stats.WIL || 14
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

      const simState = {
        version: 1,
        mode: 'hall',
        cycle: 3,
        worldline: S.worldline,
        squadFounded: S.flags.squad_charter_formed,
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
          examsCleared: 3,
          history: [
            { exam: '白雾古宅', result: '生还' },
            { exam: '黑水船坞', result: S.worldline === 'old_squad_survives' ? '逆转黑潮' : '独活立誓' },
            { exam: '坠星列车', result: S.settlement.rank }
          ]
        },
        relationships: {
          yanci: {
            trust: 78,
            caution: 22,
            bond: 48,
            interactions: 3,
            lastNote: '已在《坠星列车》共同看穿近地轨道真相并正式接任队长',
            memories: ['坠星列车抛硬币验失重', '四人合资兑下 G037 正式建队']
          },
          lujin: {
            trust: S.flags.lujin_airlock_saved ? 90 : 72,
            caution: 15,
            bond: 62,
            interactions: 3,
            lastNote: '《坠星列车》4号气闸前被你一剑斩断高压光缆救回性命：“欠你一条命。”',
            memories: ['徒手钢管锁死机械犬', '液压气闸死线救命之恩']
          },
          xutan: {
            trust: 80,
            caution: 18,
            bond: 50,
            interactions: 3,
            lastNote: '5号总线舱贪10秒拷日志被你以宵练剑意斩断机械犬伺服束救下',
            memories: ['5号舱黑匣破译与剑界护持']
          }
        },
        worldFeed: {
          unlockedCount: 6,
          customBulletins: [
            `【正式建队 · 四人核心成型】通过第 3 场《坠星列车》近地轨道死局，严辞（C+）、陆烬（C+）、许檀（C）与老兵陆寻（C中·守御剑修）正式缔结小队契约${S.wb.b04ResearcherExtracted ? '，并成功带离 B-04 跨文明模因线索' : ''}！`
          ]
        },
        hallLog: [
          {
            id: 'LOG_EXAM3_IMPORT',
            time: '00:00:00',
            type: 'system',
            speaker: '空间大厅 · 四人小队集结完毕',
            text: `已同步《坠星列车》通关构筑！严辞（信赖78）、陆烬（信赖${S.flags.lujin_airlock_saved ? 90 : 72}）、许檀（信赖80）已入驻小队频道，当前持有 ${S.points} 积分与 ${loadout.length} 项武装。`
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
      S.spaceNote = '四人小队信赖度与 C 级守御剑修构筑已完整同步至主终端（infinity_sim_state_v1）！';
      this.emit();
      return simState;
    }
  };

  global.EXAM3_ENGINE = Engine;
})(typeof window !== 'undefined' ? window : globalThis);
