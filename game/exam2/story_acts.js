// ============================================================================
// 《全球死考 · 第二场：黑水船坞》v1.0 — 分幕剧情、零空气墙交互与多结局导演模块
// 完整涵盖：04:20 方锐黑水洼伏笔 / 10秒烈火逼丝窗 / 泵房与暗礁题面陷阱 /
//          周衡焊门手雷断后 / 陈默20秒闸机房最后一刀 / 四条件【逆转黑潮】零牺牲真结局
// ============================================================================
(function (global) {
  'use strict';

  const E = () => global.EXAM2_ENGINE;
  const SRef = () => global.EXAM2_ENGINE.S;

  const Story = {
    // ================= 序幕：白光落地与 5 分钟保护期 =================
    startOpeningScene() {
      const S = SRef();
      if (global.AudioEngine) {
        global.AudioEngine.playBgm('alley_mist');
        global.AudioEngine.playSystemBroadcast(
          'sys_intro_60s',
          '欢迎进入第二场死考：黑水船坞。当前处于五分钟新场保护期，倒计时结束后将发布第一轮考题。'
        );
      }

      const inheritedLine = S.inheritedFromExam1
        ? (S.teamAlignment === 'black_market_duo'
          ? '半圆大厅的传送白光散去。与你结下暗盟的沈岚被分流去了另一座考场，而老队长周衡与陈默仍与你落在同一座咸腥刺骨的废弃船坞栈桥上——周衡看了你一眼，终究还是沉声道：“进场先别翻旧账，活着出去再说。”'
          : '传送白光散去，浓重的咸腥海雾瞬间糊满脸颊。老队长周衡第一时间横起破邪短斧挡在你和陈默身侧，强光手电切开湿冷的铁锈浓雾。')
        : '传送白光在冰冷的海风中散去。这是你的第二场死考——老队长周衡（历 4 场）一落地便稳稳举起强光防风手电，老搭档陈默（历 3 场）咔哒一声扣好腰间的液压切割钳，冲你点头示意。';

      E().beginScene('intro_dock', '序幕 · 东栈桥五分钟保护期', [
        {
          type: 'broadcast',
          text: '【全球死考 · 合作模式考场载入】\n考场名称：《黑水船坞》｜当前难度：D+｜入场考生：4 人\n保护期倒计时：05:00（保护期内考场主体威胁处于蛰伏态，可自由勘察栈桥与周边设施）。'
        },
        { type: 'narration', text: inheritedLine },
        {
          type: 'narration',
          text: '栈桥角落还站着第四个人——本场系统临时补位进来的瘦高男人方锐（CN-10119）。他脸色苍白、沉默寡言，左手腕缠着一圈旧纱布，正不自觉地往栈桥东侧那片塌陷的黑色积水洼旁退去。'
        },
        {
          type: 'dialog',
          speaker: '周衡（老队长）',
          portrait: 'zhou',
          emotion: 'calm',
          text: '“五分钟保护期别浪费！陈默，你盯一下前面三号干船坞那艘救生艇；新兄弟，咱们分头摸清地形——注意脚下，这船坞里的海水黑得邪门，千万别赤手沾水！”'
        }
      ], [
        { label: '立刻进入自由勘察（注意保护期腕表秒数与队友动向）', action: 'enter_free_protect' },
        { label: '先盯着补位新人方锐的手腕追问一句', action: 'ask_fang_opening' }
      ]);
    },

    dispatch(action) {
      const S = SRef();
      if (action === 'enter_free_protect') {
        S.sceneId = 'free_explore';
        S.pendingChoices = [];
        E().emit();
        return;
      }
      if (action === 'ask_fang_opening') {
        this.talkToNpc('fang');
        S.sceneId = 'free_explore';
        S.pendingChoices = [];
        E().emit();
        return;
      }
      if (action === 'r1_open_answer_modal') {
        S.modal = { type: 'r1_answer' };
        E().emit();
        return;
      }
      if (action === 'r2_hold_for_tide') {
        this.submitRound2Choice('hold_for_tide');
        return;
      }
      if (action === 'r2_pump_dry') {
        this.submitRound2Choice('pump_dry');
        return;
      }
      if (action === 'r2_seal_gate') {
        this.submitRound2Choice('seal_gate');
        return;
      }
      if (action === 'resume_explore') {
        S.sceneId = 'free_explore';
        S.pendingChoices = [];
        E().emit();
        return;
      }
      if (action === 'launch_final_escape') {
        this.executeAct3Finale();
        return;
      }
    },

    // ================= 零空气墙核心动作：04:20 前提前拉走方锐 =================
    interceptFangEarly() {
      const S = SRef();
      if (S.phase !== 'protect' || S.flags.fang_puddle_triggered || S.flags.fang_intercepted_early) return;
      S.flags.fang_intercepted_early = true;
      S.npcs.fang.savedClean = true;
      S.npcs.fang.parasitized = false;
      S.npcs.fang.room = 'drydock_3';
      S.wb.hoseSlashed = false; // 方锐未被寄生，救生艇输油管不会被他在暗中恶意割穿（仅留轻微老化需常规加固）
      E().addContribution(15, '保护期 04:20 前预判栈桥积水洼杀机，提前拉离方锐阻断黑丝寄生');

      E().beginScene('fang_saved_early', '先机拦截 · 栈桥积水洼前的拉拽', [
        {
          type: 'narration',
          text: `腕表刚刚跳到 ${E().formatWatchTime()}。眼看方锐左脚后跟就要踩进栈桥东侧那洼泛着冷光的黑水坑，你一步跨上前死死拽住他的右肩，指了指三号干船坞：“别站塌陷边上，去帮陈默扶一下救生艇滑轨检查卡！”`
        },
        {
          type: 'narration',
          text: '方锐怔了一下被你拽离水洼两步。就在他脚跟挪开的刹那，积水坑底一缕发丝粗细的乌黑细线无声探出水面半寸，扑了个空后又悄然缩回石缝阴影之中！'
        },
        {
          type: 'dialog',
          speaker: '方锐（CN-10119）',
          emotion: 'tense',
          text: '“……谢、谢谢！刚才脚底差点打滑，那水坑底下好像有什么东西晃了一下……”'
        },
        {
          type: 'evidence',
          text: '【零空气墙破局进度 ①/4 已达成】你赶在保护期 04:20 之前切断了方锐接触黑水洼的源头！他手腕仅是入场前自己紧张抓破的浅表干痂，未被深海母丝钻入静脉。'
        }
      ], [
        { label: '继续抓紧剩余保护期勘察船坞', action: 'enter_free_protect' }
      ]);
      E().emit();
    },

    // ================= 04:20 踩坑触发：10 秒烈火灼烧秒级反应窗 =================
    triggerFangPuddleCrisis() {
      const S = SRef();
      const flameName = E().getFlameSourceName();
      if (global.AudioEngine) global.AudioEngine.playSfx('water_wade');

      E().pushLog(
        'danger',
        '【04:20 突发异变】东侧栈桥传来一声滑倒闷响！方锐踩塌湿滑边缘跌坐进黑色积水洼，左手掌撑地瞬间被碎石划破手腕——一根活物般的乌黑细丝正顺着血珠往他腕部静脉疯狂钻入！距离彻底钻进深静脉只剩不到 10 秒！'
      );

      E().openCrisis({
        id: 'CRISIS_FANG_WRIST',
        title: '秒级生死窗 · 黑丝钻入方锐左腕！',
        desc: '黑色细丝已咬破方锐左腕浅表皮肉，10 秒内一旦潜入深静脉便彻底不可逆！切忌徒手硬拔！',
        secondsLeft: 10,
        maxSeconds: 10,
        options: [
          {
            id: 'cauterize_flame',
            label: flameName
              ? `🔥 立刻动用【${flameName}】按住方锐左腕创口猛烈灼烧逼出黑丝！`
              : '🔥 以高温明火灼烧创口（当前不在栈桥或身旁无可用火源！）',
            badge: '10秒唯一根除解',
            enabled: Boolean(flameName),
            reason: flameName ? '' : '需随身持有打火机/喷灯/雷击木剑，或与持防风火种的周衡同处现场'
          },
          {
            id: 'slash_wrist_blade',
            label: '🗡 拔剑削去腕口表皮试图挑出黑丝',
            badge: '冷刃反噬风险',
            enabled: true
          },
          {
            id: 'wrap_bandage_ignore',
            label: '🩹 递过纱布让他自己赶紧缠住止血',
            badge: '放任潜伏',
            enabled: true
          }
        ]
      });
    },

    onCrisisResolved(crisisId, optionId) {
      const S = SRef();
      if (crisisId === 'CRISIS_FANG_WRIST') {
        if (optionId === 'cauterize_flame' && E().hasFlameSource()) {
          const flameName = E().getFlameSourceName();
          S.npcs.fang.savedClean = true;
          S.npcs.fang.parasitized = false;
          S.flags.fang_cauterized = true;
          S.wb.hoseSlashed = false;
          E().addItem('ev_charred_filament', true);
          E().addContribution(15, '10秒生死窗内以烈火灼烧逼出方锐左腕黑丝，保住队友未异化');

          E().beginScene('fang_cauterized_ok', '烈火逼丝 · 十秒死线救回队友', [
            {
              type: 'narration',
              text: `千钧一发之际，你一把扣死方锐小臂，抄起【${flameName}】将炽烈火苗狠狠贴上他渗出黑血的左腕伤口！`
            },
            {
              type: 'evidence',
              text: '嗤——！皮肉焦糊声中，一条半寸长的乌黑肉丝发出针尖般的凄厉嘶鸣，猛地从血管浅口倒退弹射而出，在火苗里蜷曲碳化成灰！已获物证【灼焦蜷曲的活体黑丝样本】。'
            },
            {
              type: 'dialog',
              speaker: '方锐（冷汗淋漓）',
              emotion: 'tense',
              text: '“嘶——！我刚才、刚才完全没感觉到疼，要不是你这一把火，这鬼东西已经钻进我心口了！这条命算我欠你的！”'
            }
          ], [
            { label: '迎接保护期结束 · 听取第一轮死考广播', action: 'end_protect_now' }
          ]);
          // 直接推进保护期收尾
          S.protectSec = 300;
          this.endProtectionAndStartRound1(true);
          return;
        }

        // 未能用火灼烧（冷刃挑、包扎或超时）：方锐彻底被深静脉寄生接管！
        S.npcs.fang.parasitized = true;
        S.npcs.fang.savedClean = false;
        S.wb.hoseSlashed = true;
        if (optionId === 'slash_wrist_blade') {
          E().damagePlayer(8, '');
          E().pushLog('danger', '你挥剑挑向伤口，不料黑丝见冷铁反倒顺着血槽疾缩入深静脉，溅起的一滴黑血擦过你手背火辣刺痛（HP -8）！');
        } else {
          E().pushLog('danger', '短短十秒转瞬即逝！等方锐手忙脚乱用旧纱布缠住手腕站起身时，那缕黑丝早已消失在青紫色的深静脉深处。');
        }
        E().pushLog('dialog', '“没、没事……就是上一场留下的旧口子崩开了，省点积分没让空间修。”方锐低着头把渗血的左手缩进袖管，眼神深处掠过一丝极难察觉的僵硬冷漠。', {
          speaker: '方锐（CN-10119）',
          emotion: 'tense'
        });
        S.protectSec = 300;
        this.endProtectionAndStartRound1(true);
        return;
      }

      if (crisisId === 'CRISIS_FANG_BETRAYAL') {
        this.resolveAct2BetrayalOutcome(optionId);
      }
    },

    endProtectionAndStartRound1(appendMode) {
      const S = SRef();
      S.phase = 'explore';
      S.elapsedMin = 5;
      S.round = 1;
      E().recalcTide();

      // NPC 分散至工作点
      S.npcs.zhou.room = 'corridor_bridge';
      S.npcs.chen.room = 'drydock_3';
      S.npcs.fang.room = S.npcs.fang.parasitized ? 'pump_room' : 'drydock_3';

      if (global.AudioEngine) {
        global.AudioEngine.playBgm('manor_protect');
        global.AudioEngine.playSystemBroadcast(
          'sys_round1_start',
          '五分钟保护期已结束。现发布第一轮补全考题：查明废弃船坞海水变黑且所有船员失踪的真正源头。'
        );
      }

      const beats = [
        {
          type: 'broadcast',
          text: '【第一轮 · 补全考题已发布（基础分 25 分）】\n题面：查明三号废弃船坞海水变黑、且原船厂船员全员失踪的真正源头：______。\n提示：干船坞底部已开始随海潮缓慢渗入黑水，当前坞外潮位 1.40m（距离满潮尚余 85 分钟）。'
        },
        {
          type: 'dialog',
          speaker: '陈默（三号船坞对讲）',
          portrait: 'chen',
          emotion: 'tense',
          text: '“周队！三号干船坞底下找到唯一一艘高速救生艇了，但坞底全是黑水，而且外海一排鬼牙似的暗礁露在水面上！咱们是不是得先去地下泵房看看水泵，再上二楼医务室找找船员日志？”'
        }
      ];

      if (appendMode) {
        beats.forEach(b => E().pushLog(b.type, b.text, b));
        S.sceneId = 'free_explore';
        S.pendingChoices = [];
      } else {
        E().beginScene('round1_start', '第一轮 · 黑水源头勘查', beats, [
          { label: '展开全船坞六区自由调查（零空气墙）', action: 'resume_explore' }
        ]);
      }
    },

    // ================= 自由移动、搜查与 NPC 交谈 =================
    moveToRoom(roomId) {
      const S = SRef();
      if (S.stage !== 'play' || S.activeCrisis) return;
      if (S.room === roomId) return;
      const cur = global.EXAM2_DATA.ROOMS[S.room];
      if (!cur || !cur.neighbors.includes(roomId)) {
        S.toast = '两处区域不直接相连，请沿相邻通道移动';
        E().emit();
        return;
      }
      S.room = roomId;
      const target = global.EXAM2_DATA.ROOMS[roomId];
      if (global.AudioEngine) global.AudioEngine.playSfx('watch', { volume: 0.28 });
      E().pushLog('narration', `你穿过浓重盐雾抵达【${E().getRoomName(roomId)}】（${target.elevation}）。${target.desc}`);
      S.sceneId = 'free_explore';
      S.pendingChoices = [];
      E().advanceTime({ sec: 45, min: 4 });
      E().emit();
    },

    searchCurrentRoom() {
      const S = SRef();
      if (S.stage !== 'play' || S.activeCrisis) return;
      const r = S.room;
      const first = !S.flags.searched[r];
      S.flags.searched[r] = true;

      if (r === 'pier_east') {
        S.flags.puddle_checked = true;
        E().pushLog(
          'narration',
          first
            ? '你蹲在东栈桥塌陷积水洼三尺外借冷光细看：水洼底下根本不是死水，几缕发丝般极细的黑色丝线正贴着石缝缓慢游弋，一旦有活物血气靠近便悄然昂起前端！'
            : '东侧积水洼依旧幽黑死寂，你谨慎避开了飞溅的水星。'
        );
      } else if (r === 'pump_room') {
        E().addDoc('doc_tide_chart');
        const gotPlier = E().addItem('insulated_plier', false);
        E().pushLog(
          'evidence',
          first
            ? `你在地下泵房配电柜旁撕下了《三号修造坞·潮汐水文与暗礁航道图》（已入原件夹），并从墙挂工具板取下【万伏绝缘拔栓钳】${gotPlier ? '' : '（暂放地面）'}！排水滤网上的黑丝正随着海潮渗入轻轻颤动。`
            : '三台离心大水泵静静蛰伏在阴暗地下腔体中，可随时打开【泵房配电拆解台】处置滤网或总电闸。'
        );
      } else if (r === 'infirmary') {
        E().addDoc('doc_med_log');
        E().addItem('oil_seal_tape', false);
        E().addItem('alcohol_torch', false);
        E().pushLog(
          'evidence',
          first
            ? '你在二楼医务室翻出染血的《远洋科考船“深潜07”·隔离解剖志》（已入原件夹），并在器械柜搜获【医用酒精喷灯】与抢修油管急需的【耐油氟胶密封带与喉箍】！'
            : '医务室崩断的病床束缚带上残留着干涸黑渍，解剖日志已全部收妥。'
        );
      } else if (r === 'drydock_3') {
        E().addDoc('doc_boat_check');
        E().addItem('spare_mooring_rope', false);
        if (S.wb.hoseSlashed) {
          E().addItem('ev_slashed_hose', true);
        }
        E().pushLog(
          'evidence',
          first
            ? `你跃上三号干船坞滑轨旁的救生艇，在驾驶台找到《高速救生艇点检卡》与【浸油备用系船短缆】！掀开轮机舱盖细看——${S.wb.hoseSlashed ? '主输油软管上赫然有一道平直光滑的新鲜刀割口（已获物证【输油管平直新割口拓片】）！' : '主油箱满油，仅高压软管接头略显老化松动，用密封带加固即可万无一失！'}`
            : '救生艇静静停在滑轨上，外侧鬼牙暗礁在黑浪间若隐若现。可通过【救生艇轮机台】修补油管、预热引擎或系挂尾缆。'
        );
      } else if (r === 'corridor_bridge') {
        S.flags.corridor_inspected = true;
        E().addItem('welding_lance', false);
        E().pushLog(
          'evidence',
          first
            ? '你在中段钢构廊桥的检修架下摸到一把尚存余气的【便携氧炔切割焊炬】！廊桥中央那扇厚重的防爆隔断铁门插销完好，一旦黑潮涌来便是扼守船坞的唯一咽喉。'
            : '海风穿过钢构廊桥发出呜咽低鸣，防爆铁门随时可以落锁封断。'
        );
      } else if (r === 'sluice_tower') {
        E().addDoc('doc_sluice_order');
        E().pushLog(
          'evidence',
          first
            ? '你登上防波堤最外侧高台机房，在烧焦的电控柜上取下《防波堤外侧千斤钢闸·液压烧毁报修单》（已入原件夹）！低头看向门后阴影——一截死沉的 80 公斤生锈船用锚链配重块静静躺在角落，头顶工字钢横梁焊着一只承重吊耳。'
            : '高台机房外便是咆哮的黑水外海，红色手动升降阀孤零零立在控制台正中。'
        );
      }

      S.sceneId = 'free_explore';
      S.pendingChoices = [];
      E().advanceTime({ sec: 55, min: 5 });
      E().emit();
    },

    talkToNpc(npcId) {
      const S = SRef();
      const npc = S.npcs[npcId];
      if (!npc || !npc.alive) return;

      if (npcId === 'fang') {
        S.flags.fang_questioned = true;
        if (npc.savedClean) {
          E().pushLog('dialog', '“多亏你刚才拉我一把！我现在一步也不敢靠近黑水了，需要搬东西或者盯梢你尽管吩咐我！”', {
            speaker: '方锐（CN-10119）',
            emotion: 'calm'
          });
        } else {
          E().addDoc('doc_fang_note');
          E().addItem('ev_fang_bandage', true);
          E().pushLog(
            'dialog',
            '你盯着方锐左手腕渗血的旧纱布冷声发问：“死考空间每次结算都会强制白光修复躯体，你怎么可能带着上一场流血的新伤进场？”\n方锐瞳孔猛缩了一下，把左手往背后藏去，干巴巴地挤出一句：“上、上场积分刚够扣基础费，我没修……”——可你分明瞥见纱布边缘渗出的是一缕暗紫黑黏液！（已整理《方锐腕伤疑点备忘》）',
            { speaker: '你 × 方锐', emotion: 'tense' }
          );
        }
      } else if (npcId === 'zhou') {
        const msg = S.docs.includes('doc_tide_chart') && S.docs.includes('doc_sluice_order')
          ? '“好小子，潮汐暗礁和高台手动死闸都给你摸清了！要是咱们真有滑轮长索，趁涨潮前叫上陈默去高台把那 80 公斤废锚链吊起来替活人压阀，说不定真能一个不死全冲出去！”'
          : '“这船坞透着股阴损劲儿。记住，真到了绝路上，我这把老骨头断后，你和陈默只管往前冲，谁也别回头犯傻！”';
        E().pushLog('dialog', msg, { speaker: '周衡（老队长）', portrait: 'zhou', emotion: 'calm' });
      } else if (npcId === 'chen') {
        const msg = S.wb.hoseRepaired
          ? '“输油管喉箍我已经用液压钳死死卡牢了，半滴柴油都不漏！就等水位漫过外头那排 3.2 米的鬼牙暗礁！”'
          : '“妈的，这救生艇主油箱明明满着，高压输油软管却裂了口子！快去二楼医务室或者值班柜找找有没有【耐油密封胶带】，给我三分钟就能缠死补好！”';
        E().pushLog('dialog', msg, { speaker: '陈默（轮机手）', portrait: 'chen', emotion: 'tense' });
      }

      E().advanceTime({ sec: 40, min: 3 });
      E().emit();
    },

    // ================= 四座零空气墙物理拆解与机关台处理 =================
    handleWorkbench(wbId, partId, actionId) {
      const S = SRef();
      if (S.stage !== 'play' || S.activeCrisis) return;

      // 1. 地下抽水泵房
      if (wbId === 'wb_pump_station') {
        if (partId === 'filter_mesh') {
          if (actionId === 'burn_sample') {
            if (!E().hasFlameSource()) {
              S.toast = '手头没有可用明火源（打火机/酒精喷灯/焊炬/雷击木剑）！';
              return;
            }
            if (!S.wb.filterBurned) {
              S.wb.filterBurned = true;
              E().addItem('ev_charred_filament', true);
              E().addContribution(8, '以明火灼烧泵房滤网黑丝取得活体寄生铁证');
            }
            E().pushLog('evidence', `你举起【${E().getFlameSourceName()}】凑近排水滤网——那团看似原油的黑丝瞬间像活蛇般惊恐乱扭，被高温烧得噼啪爆响碳化！已获物证【灼焦蜷曲的活体黑丝样本】。`);
          } else if (actionId === 'poke_bare') {
            S.bleeding = true;
            E().damagePlayer(15, '你在地下泵房鲁莽触碰活体黑丝，被成群寄生丝顺指尖钻入心脉。');
            E().pushLog('danger', '你试图用冷铁尖端硬挑滤网黑丝——数根黑丝骤然弹起扎破你的指节（HP -15，触发流血），幸好你猛甩手背震断了尾丝！快用治疗喷雾封口！');
          }
        } else if (partId === 'main_breaker') {
          if (actionId === 'pull_fuse') {
            if (!E().hasItem('insulated_plier')) {
              E().damagePlayer(18, '你徒手硬拔高压三相保险栓惨遭电弧重创。');
              E().pushLog('danger', '啪啦！高压电弧狠狠弹开你的手指（HP -18）！必须先在泵房工具板找到【万伏绝缘拔栓钳】才能安全卸下三相铜栓！');
              return;
            }
            if (!S.wb.pumpDisabled) {
              S.wb.pumpDisabled = true;
              S.wb.pumpStarted = false;
              E().addItem('ev_fuse_core', true);
              E().addContribution(15, '用绝缘钳拔除泵房三相主保险栓，彻底锁死海底震动源');
              if (global.AudioEngine) global.AudioEngine.playSfx('gate_pry');
            }
            E().pushLog('evidence', '【零空气墙破局进度 ②/4 已达成】你用【万伏绝缘拔栓钳】咔嚓三声将三相主铜保险栓连根拔起揣入怀中！整座地下抽水泵房指示灯彻底熄灭——就算有人被寄生想暗中拉闸开泵，也再不可能制造半点低频震动惊醒海底黑潮！');
          } else if (actionId === 'start_pump_trap') {
            if (S.wb.pumpDisabled) {
              S.toast = '三相主保险栓已被你亲手拔除，抽水泵已物理断电无法合闸';
              return;
            }
            S.wb.pumpStarted = true;
            S.flags.swarm_awakened = true;
            S.difficulty = 'C+';
            E().recalcTide();
            if (global.AudioEngine) global.AudioEngine.playSfx('sluice_rush');
            E().pushLog('danger', '轰隆隆——！！你合下大功率排干泵电闸，三台离心巨泵发出震耳欲聋的 90 分贝低频轰鸣！坞内海水被迅速抽干至 0.85m，而海底总管深处骤然传来令人头皮炸裂的万千黑丝躁动声——考场难度当场飙升至 C+！');
          }
        }
        E().advanceTime({ sec: 45, min: 4 });
        return;
      }

      // 2. 三号干船坞 · 救生艇
      if (wbId === 'wb_lifeboat') {
        if (partId === 'fuel_hose') {
          if (!E().hasItem('oil_seal_tape')) {
            S.toast = '缺少【耐油氟胶密封带与喉箍】（可前往二楼船坞医务室/值班柜搜寻）';
            return;
          }
          if (!S.wb.hoseRepaired) {
            S.wb.hoseRepaired = true;
            E().addContribution(10, '协同陈默用耐油氟胶带与液压钳彻底修妥救生艇高压输油管');
          }
          E().pushLog('evidence', '你递上【耐油氟胶密封带与喉箍】，与陈默钻进狭窄轮机舱一圈圈缠死输油管切口，再由陈默用液压钳咔哒锁死双层钢箍——滴油不漏！');
        } else if (partId === 'engine_preheat') {
          if (!S.wb.hoseRepaired) {
            S.toast = '高压输油管仍在漏油，强行通电预热极易引燃舱底柴油，请先修补油管！';
            return;
          }
          S.wb.enginePreheated = true;
          E().pushLog('system', '救生艇低压电热塞预热完毕，仪表盘绿灯亮起，只要潮水漫过 3.2m 暗礁线即可秒速点火冲港！');
        } else if (partId === 'stern_cleat') {
          if (!S.wb.pulleyRigged) {
            S.toast = '高台总闸机房尚未架好 80kg 锚链滑轮活结，船尾暂时无绳可系！';
            return;
          }
          if (!S.wb.slipknotTiedToBoat) {
            S.wb.slipknotTiedToBoat = true;
            E().addContribution(15, '将高台 80kg 锚链远程拉脱活结索牵引系紧于救生艇船尾');
          }
          E().pushLog('evidence', '【零空气墙破局进度 ④/4 全部咬合！】你将从高台总闸机房一路垂放下来的 35 米芳纶活结副索，稳稳系在救生艇船尾绞桩上！待满潮全员登艇那一秒猛拉此绳，80 公斤锚链便会替活人死死压住升降阀满 20 秒！');
        }
        E().advanceTime({ sec: 40, min: 4 });
        return;
      }

      // 3. 防波堤高台总闸机房 · 80kg 锚链滑轮机关
      if (wbId === 'wb_sluice_rig') {
        if (partId === 'anchor_weight') {
          if (actionId === 'solo_lift') {
            E().damagePlayer(10, '你强行单人硬搬 80 公斤生锈锚链导致脱力重伤。');
            E().pushLog('danger', '你咬牙抱住湿滑冰冷的 80.4 公斤铸铁锚链往上硬提——沉重铁块纹丝不动，反倒扯得你虎口与后腰剧痛（HP -10）！单人绝无可能抱上一人高的阀台！');
          } else if (actionId === 'team_stage_anchor') {
            if (S.phase === 'protect') {
              S.toast = '周衡与陈默正在栈桥/船坞初检，等保护期结束（05:00后）再在对讲机召集他们协力搬运！';
              return;
            }
            if (!S.npcs.zhou.alive || !S.npcs.chen.alive) {
              S.toast = '老队人手已折损不足三人，再也无法合力抬起 80 公斤死铁块……';
              return;
            }
            if (S.elapsedMin > 70 || S.flags.swarm_awakened) {
              S.toast = '已过涨潮前 20 分钟安全窗口（或黑潮已全面暴走），游荡寄生群封堵外堤，三人无法再静心吊装重物！';
              return;
            }
            if (!S.wb.anchorStaged) {
              S.wb.anchorStaged = true;
              E().addContribution(10, '在涨潮前 20 分钟安全窗内召集周衡与陈默三人合力将 80kg 锚链挪至吊耳正下方');
            }
            E().pushLog('evidence', '你通过短距对讲叫来周衡与陈默！三名壮劳力喊着号子青筋暴起，硬生生将门后那截 80.4 公斤生锈船用锚链拖到顶梁工字钢吊耳与红色升降阀正下方！');
          }
        } else if (partId === 'pulley_valve_rig') {
          if (!S.wb.anchorStaged) {
            S.toast = '请先召集周衡、陈默三人将门后 80kg 锚链配重块挪至阀台正下方！';
            return;
          }
          if (!E().hasItem('carbon_pulley')) {
            S.toast = '缺少关键工程器材【T009 高强度碳纤维索降与滑轮套】！没有 800kg 承重定滑轮与 35 米芳纶索，根本无法悬吊配重并远控拉脱！';
            return;
          }
          if (S.elapsedMin > 75) {
            S.toast = '潮水已逼近满潮临界，来不及精细穿引 35 米远程活结索了！';
            return;
          }
          if (!S.wb.pulleyRigged) {
            S.wb.pulleyRigged = true;
            E().addContribution(20, '用 T009 碳纤维索降滑轮将 80kg 锚链高悬于手动升降阀正上方并放出远程活结索');
            if (global.AudioEngine) global.AudioEngine.playSfx('gate_pry');
          }
          E().pushLog('evidence', '【零空气墙破局进度 ③/4 已达成】你将【T009 碳纤维定滑轮】锁死在机房顶梁 1 吨吊耳上，周衡、陈默合力拉绳将 80 公斤锚链稳稳吊悬在红色手动升降阀正上方半尺处，打好一扯即落的千斤活结，并将 35 米芳纶副索顺窗抛向三号干船坞救生艇尾！（别忘了回救生艇尾把副索系牢！）');
        }
        E().advanceTime({ sec: 50, min: 6 });
        return;
      }

      // 4. 中段钢构廊桥防爆门
      if (wbId === 'wb_corridor_gate' && partId === 'fire_barrier') {
        if (!E().hasFlameSource()) {
          S.toast = '需要氧炔焊炬、酒精喷灯或打火机才能预置高温灼烧防线';
          return;
        }
        if (!S.wb.corridorFortified) {
          S.wb.corridorFortified = true;
          E().addContribution(6, '预先加固中段廊桥防爆门与明火阻截槽');
        }
        E().pushLog('system', '你用高温火源将廊桥防爆门底槽烘得滚烫并校准了重型插销，一旦黑潮涌来可争取宝贵的缓冲时间。');
        E().advanceTime({ sec: 40, min: 3 });
      }
    },

    // ================= 第一轮补全提交 & 第二轮题面文字陷阱抉择 =================
    submitRound1Answer(choiceKey) {
      const S = SRef();
      S.round1Answer = choiceKey;
      S.modal = null;
      if (choiceKey === 'parasite_filament') {
        if (!S.roundDone[1]) {
          S.roundDone[1] = true;
          E().addContribution(12, '第一轮精准勘破“深海血管拟态黑丝共生体”真身');
        }
        E().pushLog('broadcast', '【第一轮 · 补全核验通过】\n已确认黑水源头：深海未知血管拟态共生体（经伤口侵入宿主潜伏，惧高温明火，遇高频泵震集群狂暴）。基础分 25 分已锁定！');
      } else {
        S.roundDone[1] = false;
        E().pushLog('system', '腕表发出一声低沉蜂鸣：“提交答案与核心物证偏差较大，仅记录保底参与度。”——看来还未摸清医务室日志与滤网黑丝的真正联系。');
      }
      E().advanceTime({ min: 4 });
      E().emit();
    },

    triggerRound2Prompt() {
      const S = SRef();
      S.round = 2;
      if (global.AudioEngine) {
        global.AudioEngine.playSystemBroadcast(
          'sys_r1_done_r2',
          '第二轮抉择考题已发布。黑潮将在九十分钟后涨满干船坞，请决定启动大功率抽水泵，还是封死防波干闸。'
        );
      }

      E().beginScene('round2_trap_choice', '第二轮 · 致命二选一文字陷阱', [
        {
          type: 'broadcast',
          text: '【第二轮 · 抉择考题（基础分 25 分）】\n黑潮将在 90 分钟后涨满三号干船坞。请小队立即作出抉择：\n选项甲：启动地下泵房「大功率排干抽水泵」排空黑水；\n选项乙：落锁焊死外侧「防波干闸」阻挡涨潮漫入。'
        },
        {
          type: 'dialog',
          speaker: '陈默（急促）',
          portrait: 'chen',
          emotion: 'tense',
          text: '“黑水已经漫到滑轨脚下了！周队，系统让咱们在【开抽水泵排干】和【封死防波干闸】里二选一，咱们选哪个？！”'
        },
        {
          type: 'narration',
          text: S.docs.includes('doc_tide_chart')
            ? '你脑海中瞬间闪过《潮汐水文与暗礁航道图》上的血红数字——外港鬼牙暗礁高达 3.2 米！无论是排干船坞还是封死干闸，救生艇都会永远卡死在低潮暗礁内侧！死考题面根本是个诱人自断生路的文字杀局！'
            : '海风呼啸，外港嶙峋的黑色暗礁高高露出水面。这道看似非此即彼的选择题背后，似乎藏着极其阴险的水位圈套……'
        }
      ], [
        {
          label: '【识破题面陷阱】喝止众人：“两个都不能选！暗礁高 3.2 米，必须断死水泵静待满潮托船越礁！”',
          action: 'r2_hold_for_tide'
        },
        {
          label: '【顺从选项甲】启动地下大功率抽水泵排干黑水',
          action: 'r2_pump_dry'
        },
        {
          label: '【顺从选项乙】封死外侧防波干闸阻挡黑潮涨入',
          action: 'r2_seal_gate'
        }
      ]);
      E().emit();
    },

    submitRound2Choice(choice) {
      const S = SRef();
      S.round2Choice = choice;
      if (choice === 'hold_for_tide') {
        S.roundDone[2] = true;
        E().addContribution(12, '识破第二轮题面二选一文字陷阱，保全满潮越礁唯一航道');
        E().beginScene('round2_wise', '看破死局 · 蓄潮待发', [
          {
            type: 'dialog',
            speaker: '周衡（眼神一凛）',
            portrait: 'zhou',
            emotion: 'calm',
            text: '“好险！差点着了死考文字游戏的道——外头暗礁 3.2 米高，不靠满潮海水把船托起来，神仙也开不出港！听新兄弟的，谁也不准碰排干泵和防波干闸，全力备战满潮冲港！”'
          },
          {
            type: 'system',
            text: '腕表静默两秒后亮起微光：【第二轮 · 航道抉择已记录（未落入死路陷阱）】。距离满潮窗口还有约 40 分钟，抓紧最后时间检查泵房保险栓、救生艇油管与高台闸机！'
          }
        ], [
          { label: '把握满潮前最后窗口继续整备', action: 'resume_explore' }
        ]);
      } else if (choice === 'pump_dry') {
        if (!S.wb.pumpDisabled) {
          S.wb.pumpStarted = true;
          S.flags.swarm_awakened = true;
          S.difficulty = 'C+';
        }
        E().recalcTide();
        E().beginScene('round2_pump_disaster', '误踏陷阱 · 巨泵轰鸣惊黑潮', [
          {
            type: 'danger',
            text: S.wb.pumpDisabled
              ? '陈默冲向泵房拉闸，却发现三相铜保险栓早已被你拔空——水泵没有启动，反而阴差阳错保住了船坞水位！'
              : '大功率抽水泵轰然运转！船坞水位骤降至 0.85 米，救生艇死死搁浅在干涸石槽底部，更可怕的是 90 分贝低频震动瞬间惊醒了海底成百上千的黑色寄生群！'
          }
        ], [
          { label: '立刻应对突发剧变', action: 'resume_explore' }
        ]);
      } else if (choice === 'seal_gate') {
        S.wb.gateSealedShut = true;
        E().recalcTide();
        E().beginScene('round2_seal_trap', '作茧自缚 · 干闸锁死断航路', [
          {
            type: 'danger',
            text: '防波干闸轰然落锁封死！坞内黑水虽然不再上涨，但水位永远停在了 1.45 米——救生艇连滑轨都下不去，更别提越过外侧 3.2 米高的鬼牙暗礁！'
          }
        ], [
          { label: '设法在黑潮合围前补救', action: 'resume_explore' }
        ]);
      }
      E().emit();
    },

    // ================= 第二幕大转折：方锐背叛与周衡断后 vs 全员静默守望 =================
    triggerAct2TurningPoint() {
      const S = SRef();
      if (S.flags.act2_resolved) return;

      // 分支 A：方锐已在 04:20 前或 10 秒火灼中获救（未异化！）
      if (S.npcs.fang.savedClean && !S.npcs.fang.parasitized) {
        S.flags.act2_resolved = true;
        E().beginScene('act2_clean_vigil', '第二幕 · 暗潮涌动与四人同舟', [
          {
            type: 'narration',
            text: `考场计时推进至 ${S.elapsedMin} 分钟，外海黑潮水位已涨至 ${S.tideMeters} 米。浓雾深处不时掠过零星黑色触须拍打栈桥铁桩的闷响。`
          },
          {
            type: 'narration',
            text: S.wb.pumpDisabled
              ? '正因为你提前拔除了泵房三相保险栓，又在入场之初救下了方锐——整座船坞既无人从内部破坏输油管，也没有半点水泵震动惊醒海底母巢！海底数以百计的寄生群始终处于半休眠游荡态。'
              : '得益于你一早救下方锐，队伍内部无人背刺！四人背靠背守在三号干船坞廊桥口，用火光稳稳逼退了少数试探登岸的黑丝。'
          },
          {
            type: 'dialog',
            speaker: '周衡（振奋低声）',
            portrait: 'zhou',
            emotion: 'calm',
            text: E().isMiracleReady()
              ? '“神了！方锐没事，泵房断电，救生艇修妥，高台那 80 公斤锚链活结也牵到船尾了——兄弟们，等潮水漫过 3.2 米暗礁线，咱们四个一个不少全冲出去！”'
              : '“内部没出乱子就是天大的幸事！趁满潮前最后十几分钟，赶紧检查救生艇油管和高台总闸还有没有遗漏！”'
          }
        ], [
          { label: '做满潮登艇前的最后冲刺检查', action: 'resume_explore' }
        ]);
        E().emit();
        return;
      }

      // 分支 B：标准惨烈主线 —— 方锐已被深度寄生接管，暗中拉泵割管并暴起偷袭陈默！
      S.npcs.fang.mutated = true;
      S.flags.swarm_awakened = true;
      S.difficulty = 'C+';
      if (!S.wb.pumpDisabled) {
        // 方锐暗中合上抽水泵震醒黑潮，但周衡随后炸毁泵管令潮水继续倒灌漫入（还原详纲：水泵轰鸣惊醒寄生群，难度升至C+，潮水仍随破口涨过3.2m）
        E().pushLog('danger', '轰——！！原本说去侧廊放哨的方锐，竟在暗中一把拉下了抽水泵过载电闸！震耳欲聋的低频轰鸣瞬间惊醒海底数以百计的黑色寄生群，整座船坞难度骤升至 C+！');
      } else {
        E().pushLog('narration', '潜伏已久的方锐摸进泵房企图合闸唤醒海底母巢，却抓了一把空荡荡的保险栓座——他脖颈青筋暴起，彻底撕下伪装冲向中段钢构廊桥！');
      }

      if (!S.wb.hoseRepaired) {
        S.wb.hoseSlashed = true;
      }

      E().openCrisis({
        id: 'CRISIS_FANG_BETRAYAL',
        title: '第二幕生死瞬 · 方锐暴起背刺陈默！',
        desc: '中段廊桥浓雾里，方锐左臂猛然炸裂成三条漆黑骨刃，从背后直刺正在俯身抢修油管的陈默后心！',
        secondsLeft: 9,
        maxSeconds: 9,
        options: [
          {
            id: 'parry_with_sword',
            label: '⚔️ 横剑硬格黑刃，死挡在陈默后背前！',
            badge: '正面硬接',
            enabled: true
          },
          {
            id: 'clapper_stun',
            label: '🎋 猛敲首考奇物【引魂竹骨梆】偏转异化冲击！',
            badge: '奇物减伤',
            enabled: E().hasItem('bone_clapper')
          }
        ]
      });
    },

    resolveAct2BetrayalOutcome(optionId) {
      const S = SRef();
      S.flags.act2_resolved = true;
      const dmg = (optionId === 'clapper_stun' || S.wb.corridorFortified) ? 10 : 22;
      S.hp = Math.max(15, S.hp - dmg);

      // 老队长周衡壮烈断后牺牲（严格还原 02-黑水船坞.md 第二幕原文张力）
      S.npcs.zhou.alive = false;
      S.npcs.fang.alive = false;
      S.room = 'drydock_3';
      S.npcs.chen.room = 'drydock_3';
      if (global.AudioEngine) global.AudioEngine.playSfx('door_slam');

      E().beginScene('act2_zhou_sacrifice', '第二幕 · 廊桥火光与老队长的背影', [
        {
          type: 'narration',
          text: `铛——！！你凭直觉全力挥剑硬格开方锐化作黑刃的左臂，凡人底子加上低阶法剑力道不足，反震之力震得你虎口崩裂（HP -${dmg}），第二根毒蛇般的黑触手已贴着剑脊直刺你胸口！`
        },
        {
          type: 'danger',
          text: '电光石火间，一道宽厚的身影猛扑过来——老队长周衡一斧劈断刺向你的黑触手，他自己的左胸却被方锐自爆式的寄生黑刺狠狠洞穿！'
        },
        {
          type: 'dialog',
          speaker: '周衡（满口鲜血怒吼）',
          portrait: 'zhou',
          emotion: 'injured',
          text: '“别回头！！去帮陈默把船开出去——！！”'
        },
        {
          type: 'narration',
          text: '周衡用尽最后一丝力气一脚把你踹出中段防爆铁门，反手从内侧将门闩死死焊死！隔着滚烫的铁门舷窗，你只看见他扯掉腰间两枚战术手雷的拉环，张开双臂撞向彻底异化的方锐与涌满走廊的滔天黑潮——轰隆巨响与烈焰吞没了廊桥，腕表弹出一行刺目血字：\n【考生 CN-04118（周衡）已死亡】'
        }
      ], [
        { label: '强忍泪意退回三号干船坞，与陈默死守救生艇待潮', action: 'resume_explore' }
      ]);
    },

    // ================= 推进待潮与第三幕终局逃生 =================
    waitTideStep() {
      const S = SRef();
      if (S.stage !== 'play' || S.activeCrisis) return;
      if (S.phase === 'protect') {
        E().pushLog('narration', '你在栈桥上屏息观察四周雾气与水纹变化，腕表秒针飞快走动。');
        E().advanceTime({ sec: 70 });
        E().emit();
        return;
      }
      E().pushLog('narration', `海潮拍击防波堤的闷响愈发急促，三号干船坞内的黑水正一寸寸漫上滑轨……`);
      E().advanceTime({ min: 12 });
      E().emit();
    },

    triggerRound3LaunchReady() {
      const S = SRef();
      S.round = 3;
      S.elapsedMin = 90;
      E().recalcTide();
      if (global.AudioEngine) {
        global.AudioEngine.playSfx('sluice_rush');
      }

      E().beginScene('round3_tide_peak', '第三轮 · 满潮越礁与防波堤死闸', [
        {
          type: 'broadcast',
          text: `【第三轮 · 终局逃生已开启（基础分 40 分）】\n当前时间：90:00｜外港满潮水位：${S.tideMeters}m（暗礁高度 3.20m）。\n唯一任务：驾驶三号干船坞高速救生艇冲出防波堤外侧钢闸，驶离黑水海域！`
        },
        {
          type: 'narration',
          text: E().isMiracleReady()
            ? '墨黑的海水终于漫过 3.2 米暗礁死线，将高速救生艇稳稳托浮起来！油管已补妥、引擎已预热，那根连着高台 80 公斤锚链配重的芳纶活结副索正紧紧绷在船尾绞桩上——全员零牺牲破局万事俱备！'
            : '海水终于漫过暗礁死线将救生艇托浮入水！然而无数黑色寄生丝正顺着船舷疯狂攀爬，更致命的是——防波堤外侧千斤钢闸自动电机早已烧毁，若无远程配重机关，就必须有人留在高台闸机房内死死按住手动升降阀满 20 秒！'
        }
      ], [
        { label: '🚤 立即发动救生艇 · 冲击防波堤外海总闸！', action: 'launch_final_escape' }
      ]);
      E().emit();
    },

    executeAct3Finale() {
      const S = SRef();

      // 致命陷阱 1：防波干闸被焊死，坞内水深不足 1.5m
      if (S.wb.gateSealedShut) {
        E().triggerGameOver(
          '因你在第二轮选择了“封死防波干闸”，坞内水位被死死锁在 1.45 米，救生艇根本无法浮离滑轨，全队在涌入船坞的黑潮合围中全军覆没。'
        );
        return;
      }

      // 致命陷阱 2：大功率抽水泵持续运转未断电，船底撞碎在 3.2m 暗礁上
      if (S.wb.pumpStarted && !S.wb.pumpDisabled) {
        E().triggerGameOver(
          '因大功率排干泵抽空了坞内海水（水位仅 0.85 米），救生艇强行冲港瞬间被海拔 3.2 米的玄武岩鬼牙暗礁生生剖碎船底，全员坠入黑潮母巢！'
        );
        return;
      }

      // 若未提前修妥输油管，陈默临场带血抢修 3 分钟，玩家硬扛黑丝受重创
      if (!S.wb.hoseRepaired) {
        E().damagePlayer(35, '救生艇输油管破裂熄火，你在掩护抢修时被漫船黑丝吞没。');
        if (S.stage === 'gameover') return;
        S.wb.hoseRepaired = true;
      }

      // 结局一：四项苛刻条件全部咬合 —— 【逆转黑潮 · 老队存续真结局】！
      if (E().isMiracleReady()) {
        if (global.AudioEngine) global.AudioEngine.playSfx('oar_water');
        E().addContribution(25, '达成【逆转黑潮】四重苛刻条件，80kg锚链远控压阀零牺牲全员生还');
        E().pushLog(
          'evidence',
          '“全员上船——拉活结！！”\n周衡一斧荡开船头黑浪，陈默猛推满油节流阀，方锐死死稳住舱门，你在救生艇冲出泊位的瞬间用尽全力猛拽船尾芳纶副索——\n高台总闸机房内，千斤活结应声崩开，80.4 公斤生锈船用锚链轰然砸在红色手动升降阀上，替活人死死压满整整 20 秒！外侧千斤钢闸隆隆升至顶点，橙白救生艇如离弦之箭跃过 3.2 米暗礁群冲进浩瀚外海！'
        );
        E().finishExam(
          'IF_MIRACLE',
          'S- 破格评价 ·【逆转黑潮 · 老队全员存续】',
          '你在五分钟保护期精准截断方锐腕部寄生、拔除泵房三相保险栓断绝震动源，并借 T009 碳纤维滑轮与 80 公斤锚链破解了必死一人的 20 秒总闸死局！周衡、陈默、方锐与你四人零牺牲冲出黑水海域，硬生生改写了老队覆灭的宿命！',
          'old_squad_survives'
        );
        return;
      }

      // 结局二：周衡尚存（救下了方锐未背叛），但未完成 80kg 滑轮远控机关 —— 老队长周衡主动留守闸机房 20 秒
      if (S.npcs.zhou.alive) {
        S.npcs.zhou.alive = false;
        if (global.AudioEngine) global.AudioEngine.playSfx('oar_water');
        E().finishExam(
          'M2_CAPTAIN_VALVE',
          'B- 评价 ·【孤台压闸 · 差一步的奇迹】',
          '你虽提前化解了方锐的内部寄生，却未能备齐 T009 滑轮与船尾远程锚链配重。面对必须有人死按 20 秒的高台升降阀，老队长周衡把陈默与方锐塞进船舱，独自冲上总闸机房死死按住红阀直到黑潮淹没窗口——救生艇冲出防波堤，你握着缺口法剑，第一次痛恨自己没有隔绝黑潮的守御之术。',
          'bitter_remnant'
        );
        return;
      }

      // 结局三（基准史诗主线）：周衡已在廊桥断后，陈默完成闸机房最后一刀 —— 【独活 · 不杀之剑】！
      S.npcs.chen.alive = false;
      if (global.AudioEngine) global.AudioEngine.playSfx('oar_water');
      E().addContribution(15, '在黑潮漫船绝境中浴血殿后，见证老队托付生路');
      E().finishExam(
        'M1_LONE_SWORD',
        'C+ 评价 ·【独活余烬 · 不杀守御立誓】',
        '满潮漫过 3.2 米暗礁，寄生黑丝从四面八方爬满船舷。你提着崩出缺口的法剑拼命劈砍，却切肤体会到普通斩击“每挡开一根就有三根绕向同伴”的彻底无力。最后 5 秒，满嘴黑血的陈默把你推进驾驶舱，顺手抄起备用短缆扣死外闸，回头冲你咧嘴一笑，反手一改锥挑断系船缆绳将救生艇送出防波堤！身后钢闸轰然砸落——【队友周衡已死亡】【队友陈默已死亡】【原小队成员归零，小队强制解散】。',
        'lone_sword_vow'
      );
    }
  };

  global.EXAM2_STORY = Story;
})(typeof window !== 'undefined' ? window : globalThis);
