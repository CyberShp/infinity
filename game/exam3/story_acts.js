// ============================================================================
// 《全球死考 · 第三场：坠星列车》v1.0 — 分幕剧情、老带新交锋与秒级斩缆高光模块
// 完整涵盖：老兵立威 / 严辞抛硬币验微失重 / 陆烬徒手锁死机械犬 / 许檀贪10秒黑匣与宵练切伺服束 /
//          赵凯违令开闸放“引路人” / 秒级斩断液压光缆救陆烬 / B-04休眠舱可选追加题 / 双世界线兼容
// ============================================================================
(function (global) {
  'use strict';

  const E = () => global.EXAM3_ENGINE;
  const SRef = () => global.EXAM3_ENGINE.S;

  const Story = {
    // ================= 第一幕：10 分钟新人保护期 · 老兵立威与硬币首秀 =================
    startOpeningScene() {
      const S = SRef();
      if (global.AudioEngine) {
        global.AudioEngine.playBgm('alley_mist');
        global.AudioEngine.playSystemBroadcast(
          'sys_intro_60s',
          '欢迎进入合作模式考场：坠星列车。本场含新入驻考生，新人保护期十分钟，倒计时结束后发布第一轮考题。'
        );
      }

      const worldlineNote = S.worldline === 'old_squad_survives'
        ? '腕表微震，一条加密短讯先一步跳出——是落在环轨另一侧 7～8 号尾舱的老队长周衡：“陆寻！我和陈默被隔在尾段配电舱，中间隔着高压电弧锁，你那边有五个刚进场的新人，先替我稳住他们，咱们两边夹击汇合！”'
        : '传送白光散去。这是你独自熬过黑水船坞后的第三场死考——腰间悬着旧法剑，胸口揣着刚兑出的《宵练剑意》，身前地板上横七竖八躺着五名初次被拉进死考世界的新人。';

      E().beginScene('intro_train', '第一幕 · 6号车厢醒觉与老兵镇场', [
        {
          type: 'broadcast',
          text: '【全球死考 · 老带新合作场载入】\n考场名称：《坠星列车》｜当前难度：D+｜本舱考生：6 人（1 名三场老兵 ＋ 5 名零场新人）\n新人保护期：10:00（窗外一片漆黑，不时掠过刺目蓝白电弧，金属地板传来剧烈高频震颤）。'
        },
        { type: 'narration', text: worldlineNote },
        {
          type: 'narration',
          text: '34 岁的西装男赵凯和白领周敏刚看清手腕上的黑色腕表便崩溃尖叫起来，拼命拍打车门喊着“地铁脱轨绑架”。而车厢另一侧，三名年轻新人却在短短五秒内各自站定——穿深黑长风衣的 23 岁青年（严辞）目光沉静地扫过你的旧法剑；眉眼凌厉的 21 岁寸头少年（陆烬）半蹲绷紧肌肉护住身侧；戴细框眼镜的连帽衫女生（许檀）已经低头去摸车厢侧壁的数据检修盖。'
        },
        {
          type: 'narration',
          text: '你按住剑柄敲响金属扶手，只用最简短冷硬的四句话镇住全场：“看腕表。每场通关强制扣 60 分，负分抹杀。没经物证核实前一个字都别信外面的声音。想活命现在闭嘴听指挥。”'
        },
        {
          type: 'dialog',
          speaker: '严辞（CN-10284 · 新人）',
          portrait: 'yanci',
          emotion: 'calm',
          text: '“……明白了，前辈。你虎口有常年握兵器的老茧，眼神也没乱，这地方的底层规则我们听你的。”'
        }
      ], [
        { label: '趁保护期前几分钟，先带严辞与许檀勘查 6 号车厢异常', action: 'enter_free_protect' },
        { label: '直接在过道做微重力测试（提前触发硬币与舷窗实测）', action: 'do_early_coin_test' }
      ]);
    },

    dispatch(action) {
      const S = SRef();
      if (action === 'enter_free_protect' || action === 'resume_explore') {
        S.sceneId = 'free_explore';
        S.pendingChoices = [];
        E().emit();
        return;
      }
      if (action === 'do_early_coin_test') {
        S.elapsedMin = Math.max(S.elapsedMin, 6);
        this.triggerSixMinuteCoinBeat();
        return;
      }
      if (action === 'finish_protect_to_r1') {
        S.elapsedMin = Math.max(10, S.elapsedMin);
        this.endProtectAndStartRound1();
        return;
      }
      if (action === 'r1_pick_pod4') {
        this.submitRound1Choice('pod_4');
        return;
      }
      if (action === 'r1_pick_pod1') {
        this.submitRound1Choice('pod_1');
        return;
      }
      if (action === 'open_r2_modal') {
        S.modal = { type: 'r2_answer' };
        E().emit();
        return;
      }
      if (action === 'accept_b04_rescue') {
        this.resolveOptionalB04(true);
        return;
      }
      if (action === 'skip_b04_eject_now') {
        this.resolveOptionalB04(false);
        return;
      }
      if (action === 'final_eject_launch') {
        this.completeFinalEjection();
      }
    },

    // ================= 保护期第 6 分钟：温柔女声伪造广播 × 严辞硬币落体首秀 =================
    triggerSixMinuteCoinBeat() {
      const S = SRef();
      S.flags.gravity_tested = true;
      S.wb.coinDropped = true;
      E().addDoc('doc_coin_window');
      E().addItem('test_coin', true);
      E().addContribution(10, '保护期与严辞完成硬币自由落体核验，识破“地下地铁”表层伪装');

      E().beginScene('coin_drop_revelation', '第一幕 · 温柔广播与慢半拍的硬币', [
        {
          type: 'broadcast',
          text: '【车载扬声器 · 温柔沉稳的女声广播】\n“各位乘客请勿惊慌，这里是城市地下环线应急调度中心。本列车因供电故障脱离常规轨道，请幸存乘客协助清理 3 至 5 号车厢失控的安保机械犬，尽快前往 1 号车头驾驶室拉下手动紧急制动闸……”'
        },
        {
          type: 'narration',
          text: '赵凯一听见广播如蒙大赦，拽起周敏就要往 1 号车头冲：“听见没有！官方调度让咱们去 1 号车头拉手刹！”\n然而 23 岁的严辞连眼皮都没抬，从风衣口袋捻出一枚五角硬币，在胸前松开手指——'
        },
        {
          type: 'evidence',
          text: '叮……硬币在空中滞留了诡异的大半拍才轻飘飘落向地板！与此同时，车体剧烈一震，地板缝隙扬起的灰尘非但没有往下掉，反而斜斜飘向了天花板！'
        },
        {
          type: 'dialog',
          speaker: '严辞（抬头直视你的眼睛）',
          portrait: 'yanci',
          emotion: 'calm',
          text: '“前辈，地下隧道的水平列车不会有微失重，窗玻璃内壁更不会烫到七十度。这里根本不是地下——我们在高空往下掉。”'
        }
      ], [
        { label: '赞许严辞的判断，继续推进至 10:00 迎接第一轮考题', action: 'finish_protect_to_r1' }
      ]);

      // 注册一次性子动作
      this._finishProtectHook = true;
      E().emit();
    },

    endProtectAndStartRound1() {
      const S = SRef();
      S.phase = 'explore';
      S.elapsedMin = Math.max(10, S.elapsedMin);
      S.round = 1;
      E().recalcOrbitalPhysics();

      if (global.AudioEngine) {
        global.AudioEngine.playBgm('manor_protect');
        global.AudioEngine.playSystemBroadcast(
          'sys_round1_start',
          '十分钟新人保护期结束。现发布第一轮抉择考题：列车已脱离常规轨道，请在三十分钟内选择并进入安全车厢。'
        );
      }

      E().beginScene('round1_prompt', '第一轮 · 真假「安全车厢」抉择', [
        {
          type: 'broadcast',
          text: '【第一轮 · 抉择考题（基础分 20 分）】\n题面：列车已脱离常规轨道，请在 30 分钟内选择并进入「安全车厢」。\n注意观察：腕表题面自始至终只写“脱离常规轨道”，从未提过“去 1 号车头拉刹车”半个字！'
        },
        {
          type: 'dialog',
          speaker: '许檀（举着改装钥匙扣探针）',
          portrait: 'xutan',
          emotion: 'tense',
          text: '“前辈！隔壁 5 号车厢有整条舱链的底层 CAN 总线检修口，中段 4 号车厢结构最厚实！赵大哥非要去 1 号车头，咱们跟谁走？”'
        }
      ], [
        { label: '【老兵拍板】不信车载广播！全队向中段 5 号总线舱与 4 号换乘舱推进', action: 'r1_pick_pod4' },
        { label: '【轻信广播】顺着温柔女声指引直奔 1 号车头驾驶室', action: 'r1_pick_pod1' }
      ]);
      E().emit();
    },

    submitRound1Choice(targetPod) {
      const S = SRef();
      S.round1Choice = targetPod;
      if (targetPod === 'pod_4') {
        S.roundDone[1] = true;
        S.room = 'pod_5';
        S.npcs.yanci.room = 'pod_5';
        S.npcs.lujin.room = 'pod_5';
        S.npcs.xutan.room = 'pod_5';
        E().addItem('xutan_sniffer', true);
        E().addContribution(10, '第一轮看穿车头广播诱导，率新人推进中段安全舱段');

        E().beginScene('r1_pod5_arrival', '推进中段 · 5号总线舱与蠢蠢欲动的暗影', [
          {
            type: 'narration',
            text: '你果断喝止盲动，带领严辞、陆烬、许檀穿过气密门进入 5 号总线检修舱（赵凯与周敏骂骂咧咧缩在后面半信半疑跟着）。腕表轻震：【第一轮安全舱向核验已锁定（20分）】。'
          },
          {
            type: 'dialog',
            speaker: '陆烬（侧耳贴向 4 号舱门，眼神骤冷）',
            portrait: 'lujin',
            emotion: 'tense',
            text: '“前辈，前面 4 号和 3 号舱交界处有金属爪子抓地的动静，不止一只。许檀要撬检修口拷数据的话，我和你得替她把门堵死。”'
          }
        ], [
          { label: '展开自由行动（可在 5 号舱撬总线拷黑匣，或先去 4 号舱布防画地界）', action: 'resume_explore' }
        ]);
      } else {
        S.roundDone[1] = false;
        E().damagePlayer(25, '');
        E().beginScene('r1_pod1_mistake', '误闯前段 · 机械犬伏击警告', [
          {
            type: 'danger',
            text: '你刚带人踏入前段 3 号通道，两只潜伏阴影的黑色安保机械犬骤然扑出，高频麻醉针擦破你的肩甲（HP -25）！严辞厉声拉住众人退回 5 号舱：“广播是陷阱！它在拿我们当清道夫！”'
          }
        ], [
          { label: '退守 5 号总线舱重整旗鼓', action: 'resume_explore' }
        ]);
        S.room = 'pod_5';
      }
      E().emit();
    },

    // ================= 自由移动、搜查与对话 =================
    moveToRoom(roomId) {
      const S = SRef();
      if (S.stage !== 'play' || S.activeCrisis) return;
      if (S.room === roomId) return;
      const cur = global.EXAM3_DATA.ROOMS[S.room];
      if (!cur || !cur.neighbors.includes(roomId)) {
        S.toast = '八舱按环形轨道顺次相连，请先经过相邻舱段移动';
        E().emit();
        return;
      }

      // 1 号主控舱在未破锁前从外部电弧焊死
      if (roomId === 'pod_1' && !S.flags.guide_released) {
        S.toast = '1 号主控舱被三道外部电弧钢梁死死焊封，无法直接推门进入！';
        E().emit();
        return;
      }

      S.room = roomId;
      // 核心三人组随你协同推进中段
      if (['pod_6', 'pod_5', 'pod_4'].includes(roomId)) {
        S.npcs.yanci.room = roomId;
        S.npcs.lujin.room = roomId;
        S.npcs.xutan.room = roomId;
      }
      const target = global.EXAM3_DATA.ROOMS[roomId];
      E().pushLog('narration', `你沿微失重扶手滑入【${E().getRoomName(roomId)}】。${target.desc}`);
      S.sceneId = 'free_explore';
      S.pendingChoices = [];
      E().advanceTime(3);
      E().emit();
    },

    searchCurrentRoom() {
      const S = SRef();
      if (S.stage !== 'play' || S.activeCrisis) return;
      const r = S.room;
      const first = !S.flags.searched[r];
      S.flags.searched[r] = true;

      if (r === 'pod_6') {
        E().addDoc('doc_coin_window');
        S.flags.gravity_tested = true;
        E().pushLog('evidence', '你复核了 6 号舱双层石英舷窗与微失重痕迹，《微失重硬币落体与舷窗热辐射实测记》已收入原件夹。');
      } else if (r === 'pod_5') {
        E().addItem('xutan_sniffer', false);
        E().pushLog('narration', '5 号舱侧壁的 CAN 总线防拆铅封清晰可见，打开【5号舱黑匣接口台】即可让许檀切入底层导出真相并解锁 4 号顶环！');
      } else if (r === 'pod_4') {
        E().addDoc('doc_docking_spec');
        E().addItem('heavy_prybar', false);
        E().pushLog(
          'evidence',
          first
            ? '你在 4 号中段舱壁检修盒抽出《4号中段折叠接驳环·应急弹射分离规程》（已入原件夹），陆烬顺手从震裂的舱壁徒手扯下一根实心【钛合金扶手撬杆】！抬头看去，门楣上方果然悬着一束橙红色高压液压控制光缆！'
            : '4 号中段舱顶部的圆形应急接驳环静待解锁，可通过【4号舱机关台】预布画地界或撬开顶盖。'
        );
      } else if (r === 'pod_3') {
        S.flags.pod3_scouted = true;
        E().pushLog('danger', '3 号安保通道内，被撞弯的拘束笼旁游弋着两只改造机械犬，唯有借助狭窄气闸门与守御剑意才能无伤解决它们。');
      } else if (r === 'pod_2') {
        S.flags.pod2_scouted = true;
        E().pushLog('danger', '2 号一级隔离气闸门外焊满粗重钢梁，旁边的绿色手动泄压阀闪着诡异诱人的绿光——千万别手欠乱拉！');
      } else if (r === 'pod_7') {
        S.flags.pod7_scouted = true;
        const msg = S.worldline === 'old_squad_survives'
          ? '隔着 7 号配电舱的防爆观察窗，老队长周衡冲你竖起大拇指：“尾段交给我和陈默！8 号舱有个 B-04 活人休眠柜，等你们撬开 4 号逃生环我们就把休眠柜推过去汇合！”'
          : '巨型环轨陀螺仪正在蓄能，每满 15 分钟便会驱动舱体执行 90 度减压旋转折叠。';
        E().pushLog('narration', msg);
      } else if (r === 'pod_8') {
        S.wb.b04CryoInspected = true;
        E().addDoc('doc_b04_cryo');
        E().pushLog('evidence', '你在 8 号尾舱找到泛着蓝霜的 B-04 低温维生柜，录下《B-04 幸存者与跨文明模因手札》（已入原件夹）！');
      }

      E().advanceTime(3);
      E().emit();
    },

    talkToNpc(npcId) {
      const S = SRef();
      const n = S.npcs[npcId];
      if (!n || !n.alive) return;

      if (npcId === 'yanci') {
        const line = S.docs.includes('doc_bus_log')
          ? '“真相全串起来了：1 号舱锁着需要活体密钥的高智实验体，4 号顶舱才是唯一生路。前辈，盯紧赵凯和周敏，恐慌的人最容易在最后关头坏事。”'
          : '“腕表题面越短，文字陷阱越深。先让许檀在 5 号舱把底层总线日志扒出来，我们用铁证说话。”';
        E().pushLog('dialog', line, { speaker: '严辞（CN-10284）', portrait: 'yanci', emotion: 'calm' });
      } else if (npcId === 'lujin') {
        const line = S.flags.hounds_defeated
          ? '“前辈刚才那手顺着装甲缝切伺服束的剑法太帅了！等撬开 4 号顶舱，谁敢扑上来我先拿钢管砸碎它的牙！”'
          : '“虽然我是零分新人，但散打擂台和百米悬崖我都上过。机械狗扑过来的时候，第一只交给我硬锁！”';
        E().pushLog('dialog', line, { speaker: '陆烬（CN-10291）', portrait: 'lujin', emotion: 'calm' });
      } else if (npcId === 'xutan') {
        const line = S.wb.blackboxDumped
          ? '“黑匣全本和 4 号顶环电子锁全都搞定啦！刚才要不是前辈那一剑把机械狗挑瘫在半空，我后脖子已经多俩窟窿了……”'
          : '“给我随便找个 5 号舱检修口，只要十秒钟——最多二十秒！我肯定把这破车的老底全扒出来！”';
        E().pushLog('dialog', line, { speaker: '许檀（CN-10305）', portrait: 'xutan', emotion: 'tense' });
      } else {
        E().pushLog('dialog', '“你们几个毛头小子懂什么！广播明明说去 1 号车头拉手刹就能停下，再晚大家全得撞死！”赵凯死死攥着扶手，眼神焦躁得吓人。', {
          speaker: '赵凯 & 周敏'
        });
      }
      E().advanceTime(2);
      E().emit();
    },

    waitOrbitStep() {
      const S = SRef();
      if (S.stage !== 'play' || S.activeCrisis) return;
      if (S.phase === 'protect') {
        E().pushLog('narration', '你按住剑柄在 6 号舱静观震颤规律，保护期倒计时继续跳动……');
        E().advanceTime(4);
      } else {
        E().pushLog('narration', '舷窗外蓝白等离子电弧愈发炽烈，整列八舱圆环继续向稠密大气层高速下坠……');
        E().advanceTime(5);
      }
      E().emit();
    },

    // ================= 四座轨道机关台与第二幕「贪10秒黑匣·机械犬扑杀反应窗」 =================
    handleWorkbench(wbId, partId, actionId) {
      const S = SRef();
      if (S.stage !== 'play' || S.activeCrisis) return;

      if (wbId === 'wb_porthole_physics') {
        if (partId === 'coin_drop') {
          this.triggerSixMinuteCoinBeat();
          return;
        }
        if (partId === 'porthole_heat') {
          E().addDoc('doc_coin_window');
          E().runDocAction('touch_porthole');
          E().advanceTime(2);
          return;
        }
      }

      if (wbId === 'wb_bus_port') {
        if (partId === 'blackbox_dump') {
          if (S.wb.blackboxDumped) {
            S.toast = '底层黑匣全本日志已完整导出！';
            return;
          }
          // 触发 03-坠星列车.md 第二幕核心高光：陆烬徒手钢管锁第一只犬 + 许檀贪10秒拷黑匣秒级护卫窗！
          this.triggerAct2HoundCrisis();
          return;
        }
        if (partId === 'unlock_pod4_ring') {
          if (!S.wb.blackboxDumped) {
            S.toast = '需先撬开底层总线完成协议握手（导出黑匣日志），才能绕过主控写入 4 号顶环解锁脉冲！';
            return;
          }
          S.wb.pod4UnlockedElectronic = true;
          E().addContribution(8, '从 5 号分节点发送脉冲解除 4 号舱顶部接驳环电子死锁');
          E().pushLog('evidence', '许檀飞快敲下回车键：“搞定！4 号中段舱顶部应急接驳环的电子电磁锁已强制弹开，等舱体处于 90° 旋转折叠态就能去 4 号舱用撬杆顶开机械盖了！”');
          E().advanceTime(3);
          return;
        }
      }

      if (wbId === 'wb_pod4_hatch') {
        if (partId === 'ward_threshold') {
          if (!E().hasItem('golden_gate_ward') && !E().hasItem('huangshen_seal')) {
            S.toast = '未携带《画地界》或《黄神越章泥封》';
            return;
          }
          if (!S.wb.pod4WardPlaced) {
            S.wb.pod4WardPlaced = true;
            E().addContribution(8, '在 4 号舱气闸口提前布下守御金关防线');
          }
          E().pushLog('evidence', '你以旧法剑剑尖在 4 号舱前段气闸门槛划出一道澄澈金弧——《闭以金关·画地界》无声隐入金属地板，随时可截断扑来的强敌！');
          E().advanceTime(2);
          return;
        }
        if (partId === 'ceiling_hatch') {
          if (!S.wb.pod4UnlockedElectronic) {
            S.toast = '顶部接驳环电子死锁尚未解除，请先在 5 号总线舱写入本地解锁指令！';
            return;
          }
          if (S.foldAngle !== 90) {
            S.toast = '当前舱体尚未旋转至 90° 减压折叠对齐态（满 15 分钟自动触发旋转折叠），顶盖暂被外环卡死！';
            return;
          }
          if (!S.wb.pod4HatchPried) {
            S.wb.pod4HatchPried = true;
            E().addContribution(12, '在 90° 折舱窗口协同陆烬撬开 4 号顶部真应急接驳环');
            if (global.AudioEngine) global.AudioEngine.playSfx('gate_pry');
          }
          E().pushLog('evidence', '趁着八舱圆环完成 90° 折叠对齐，你与陆烬合力将钛合金撬杆插进顶舱卡槽猛然发力——咔嚓巨响中，通往独立防热弹射环的圆形通道豁然洞开！');
          // 若已完成第二轮答题且尚未触发第三幕高潮，立即衔接第三幕！
          if (S.roundDone[2] && !S.flags.guide_released) {
            this.triggerAct3AirlockClimax();
            return;
          }
          E().advanceTime(4);
          return;
        }
      }

      if (wbId === 'wb_pod2_seal' && partId === 'green_valve') {
        if (actionId === 'pull_green_valve') {
          E().triggerGameOver('你听信温柔女声广播亲手拉下了 2 号舱一级隔离泄压阀——焊死门后的 C+ 级高智实验体“引路人”贴面破门而出，瞬间拧断了你的颈骨借走活体虹膜。');
        } else if (actionId === 'jam_valve_seal') {
          S.wb.pod2Warned = true;
          E().addContribution(6, '勘破 2 号舱诱饵泄压阀杀机并加固警示');
          E().pushLog('system', '你用剑柄砸弯了绿色泄压阀的外护扣并严词警告全队绝不可触碰此门。');
          E().advanceTime(3);
        }
      }
    },

    // ================= 第二幕核心高光：陆烬徒手锁犬 × 许檀贪10秒黑匣护卫窗 =================
    triggerAct2HoundCrisis() {
      const S = SRef();
      E().pushLog(
        'danger',
        '【第二幕 · 安保机械犬突袭！】许檀刚撬开 5 号舱总线盖板拷到 85%，前方 4 号通道骤然窜出两只披着黑甲的改造安保机械犬！\n零强化的 21 岁新人陆烬竟不退反进，徒手扯断舱壁加固钢管狠狠横塞进第一只机械犬的咬合钢颚，双臂青筋暴起借力将其死死翻摔按在地上！\n但第二只机械犬已贴着侧壁腾空跃起，高频麻醉毒针直刺埋头死拷最后 10 秒黑匣日志的许檀后颈！'
      );

      const hasXiaolian = E().hasItem('xiaolian_manual');
      const hasWard = E().hasDefensiveWard();

      E().openCrisis({
        id: 'CRISIS_HOUND_XUTAN',
        title: '十秒护卫窗 · 许檀死拷黑匣，第二只机械犬扑颈！',
        desc: '许檀尖叫：“别拔线！还差最后 10 秒就能拷完 1 号舱真凶底牌！”第二只机械犬距她后颈不足一米！',
        secondsLeft: 10,
        maxSeconds: 10,
        options: [
          {
            id: 'xiaolian_ward_combo',
            label: '⚔️ 踏前展开《画地界/泥封》卡死走廊，反手一记《宵练剑意》顺装甲缝切开脊椎伺服束！',
            badge: '守御剑修完美解',
            enabled: hasXiaolian && (hasWard || E().hasItem('bronze_sword'))
          },
          {
            id: 'hard_body_block',
            label: '🛡 横剑硬砸合金犬头，用肩膀替许檀硬吃一记麻醉毒刺！',
            badge: '受伤保人 (-24 HP)',
            enabled: true
          }
        ]
      });
    },

    onCrisisResolved(crisisId, optionId) {
      const S = SRef();

      if (crisisId === 'CRISIS_HOUND_XUTAN') {
        S.wb.blackboxDumped = true;
        S.flags.hounds_defeated = true;
        E().addDoc('doc_bus_log');
        E().addItem('ev_blackbox_log', true);

        if (optionId === 'xiaolian_ward_combo') {
          S.flags.xutan_saved_unscathed = true;
          S.npcs.xutan.trust = 82;
          S.npcs.lujin.trust = 70;
          E().addContribution(15, '以画地界卡位＋宵练剑意无伤切瘫机械犬，保住许檀拷出完整黑匣日志');

          E().beginScene('act2_xiaolian_shine', '剑过无血刃 · 初显锋芒的守御剑道', [
            {
              type: 'evidence',
              text: '铮——！你一步跨至许檀身后，脚尖轻点布下金关地界硬生生顿住机械犬扑势；不等它二次借力，你手腕微旋，灌注《宵练剑意》的古剑并未硬砍坚硬合金头骨，而是如游鱼般贴着颈甲毫厘缝隙滑过——\n没有火花四溅的蛮力对撞，那束深藏脊椎凹槽的液压伺服线束应声齐断！机械犬保持着扑咬姿势当场瘫死在许檀脚边，连她一根头发都没碰到！'
            },
            {
              type: 'dialog',
              speaker: '许檀（吓出一身冷汗，死死抱住探针）',
              portrait: 'xutan',
              emotion: 'tense',
              text: '“我草……100% 拷完了！谢前辈救命！！你们快看日志——1 号车头根本不是驾驶室，里面焊死关着一只叫【引路人】的 C+ 高智实验体！温柔广播全是它编出来骗活人去给逃生艇刷活体虹膜的！”'
            }
          ], [
            { label: '立刻打开腕表填报第二轮《脱轨真正原因》（25分）', action: 'open_r2_modal' }
          ]);
        } else {
          E().damagePlayer(24, '');
          E().addContribution(8, '肉身挡针护住许檀完成黑匣日志导出');
          E().beginScene('act2_hurt_block', '浴血死守 · 黑匣真相大白', [
            {
              type: 'danger',
              text: '你仓促横剑硬格，麻醉毒刺擦穿你的左肩（HP -24），陆烬怒吼一声飞起钢管砸碎第二只机械犬脑壳！许檀颤抖着拔出探针导出《5号舱黑匣全本》——1 号舱“引路人”骗取活体密钥的杀局彻底曝光！'
            }
          ], [
            { label: '立即填报第二轮《脱轨真正原因》（25分）', action: 'open_r2_modal' }
          ]);
        }
        if (S.round < 2) S.round = 2;
        E().advanceTime(6); // 推进时间使轨道满 15 分钟自动完成 90° 旋转折叠！
        return;
      }

      if (crisisId === 'CRISIS_LUJIN_AIRLOCK') {
        this.resolveAct3CableSlash(optionId);
      }
    },

    // ================= 第二轮补全填报 =================
    submitRound2Answer(ansKey) {
      const S = SRef();
      S.round2Answer = ansKey;
      S.modal = null;
      if (ansKey === 'orbital_guide_trap') {
        if (!S.roundDone[2]) {
          S.roundDone[2] = true;
          E().addContribution(12, '第二轮完整还原“近地轨道坠落＋1号舱高智实验体伪造广播”双层真相');
        }
        E().pushLog(
          'broadcast',
          '【第二轮 · 补全核验完美通过（基础分 25 分已锁定）】\n真相确认：本考场实为脱离近地轨道再入大气层的生物实验舱链，1 号主控舱高智实验体“引路人”劫持广播诱骗活人解锁逃生艇。\n【第三轮 · 终局逃生开启（35分）】：请在大气层解体前开启 4 号中段舱「有效接驳口」脱离！'
        );
        S.round = 3;
      } else {
        E().pushLog('system', '腕表提示提交原因仅触及表层假象——快翻阅《6号舱微失重实测》与《5号舱黑匣日志》核对真正原因！');
      }

      if (S.wb.pod4HatchPried && S.roundDone[2] && !S.flags.guide_released) {
        this.triggerAct3AirlockClimax();
        return;
      }
      E().advanceTime(3);
      E().emit();
    },

    // ================= 第三幕最高潮：赵凯违令开闸 × 秒级斩断液压光缆救陆烬 =================
    triggerAct3AirlockClimax() {
      const S = SRef();
      if (S.flags.guide_released) return;
      S.flags.guide_released = true;
      S.difficulty = 'C+';
      S.npcs.zhaokai.alive = false;
      S.npcs.zhoumin.alive = false;
      S.room = 'pod_4';

      if (global.AudioEngine) {
        global.AudioEngine.playSfx('door_slam');
      }

      E().pushLog(
        'danger',
        '【第三幕剧变 · 蠢人开闸放虎出笼！】就在你们准备从 4 号舱撤离时，一直躲在后面发抖的赵凯和周敏竟死活不信“在天上掉”，趁乱偷溜去 2 号舱一把拉下了绿色应急解锁阀！\n刺耳警报炸响全车：【警告！1 号主控舱隔离失效，“引路人”已脱困！考场难度升至 C+！】\n走廊尽头传来两声短促惨叫，腕表连跳两行红字：【赵凯已死亡】【周敏已死亡】！\n下一秒，“引路人”远程切断 4 号舱电源——重达数吨的液压断头气闸门轰然砸落，将正在门框下殿后顶撬舱锁的陆烬死死压在半跪姿态，距离夹断他脊梁只剩最后半米！！'
      );

      E().openCrisis({
        id: 'CRISIS_LUJIN_AIRLOCK',
        title: '八秒死线 · 千斤液压气闸即将拦腰夹死陆烬！',
        desc: '陆烬双手死抵千斤钢门青筋暴裂却寸寸下沉！黑水船坞陈默断缆赴死那一幕在你脑中轰然炸开——绝不再让同伴死在眼前！',
        secondsLeft: 8,
        maxSeconds: 8,
        options: [
          {
            id: 'slash_overhead_cable',
            label: '⚡ 倾注全部真元催动《宵练剑意》· 凌空一剑斩断门楣上方拳头粗的高压控制光缆！',
            badge: '极致守御高光',
            enabled: E().hasItem('xiaolian_manual')
          },
          {
            id: 'prybar_wedge_door',
            label: '🔧 冲上去将钛合金撬杆硬塞进气闸滑轨死扛冲击！',
            badge: '虎口崩裂 (-28 HP)',
            enabled: true
          }
        ]
      });
    },

    resolveAct3CableSlash(optionId) {
      const S = SRef();
      S.flags.lujin_airlock_saved = true;
      S.wb.pod4HatchPried = true;

      if (optionId === 'slash_overhead_cable') {
        S.npcs.lujin.trust = 92;
        S.npcs.yanci.trust = 80;
        E().addContribution(20, '液压断头闸半米死线凌空一剑斩断高压控制光缆，零伤救下陆烬');

        E().beginScene('act3_cable_cut_glory', '第三幕高光 · 随过随合，一剑断缆救孤勇', [
          {
            type: 'evidence',
            text: '半米！四十厘米！陆烬指骨已被千斤重门压出渗血脆响——\n电光火石间，你将胸中全部微薄真元尽数灌入旧法剑，凌空跃起挥出一记澄澈到极致的《宵练剑意》！剑锋不碰厚重钢门分毫，精准无比地掠过门楣上方那束拳头粗的橙红高压控制光缆！\n嗤啦——！剑过无血刃，光缆齐根断绝！狂暴下压的液压断头门瞬间失压悬停在陆烬头顶三寸处！'
          },
          {
            type: 'dialog',
            speaker: '陆烬（翻滚脱身，回头死死盯着你）',
            portrait: 'lujin',
            emotion: 'calm',
            text: '“……欠你一条命。”'
          },
          {
            type: 'broadcast',
            text: '【腕表弹出回归前可选追加考题（解体剩余 05:00）】\n提示：8 号尾舱 B-04 冷休眠柜内有一名幸存研究员，若延迟弹射 3 分钟将其连舱带离，全队可额外获得 +25 分奖励与高密级世界观情报。是否接受？'
          },
          {
            type: 'dialog',
            speaker: '严辞（飞速心算秒表，看向你）',
            portrait: 'yanci',
            emotion: 'calm',
            text: S.worldline === 'old_squad_survives'
              ? '“前辈！你老队友周衡和陈默刚才已经把 B-04 休眠舱推到 5 号舱口了！只要你在 4 号门前用剑界挡住‘引路人’三分钟，我们两队人加休眠舱能一块儿走！”'
              : '“时间只够三分钟极限往返。陆烬还有体力去拖休眠舱，但‘引路人’已经摸到 3 号走廊外了——前辈，你的守御剑防线还能在门口撑住最后三分钟吗？你来拍板！”'
          }
        ], [
          { label: '🔥 【接受追加题 (+25分)】横剑立于 4 号门前死守 180 秒，掩护带离 B-04 休眠舱！', action: 'accept_b04_rescue' },
          { label: '🚀 【稳妥止损】不贪险分，四人立刻钻入 4 号顶部接驳环弹射脱离！', action: 'skip_b04_eject_now' }
        ]);
      } else {
        E().damagePlayer(28, '你在硬扛千斤液压气闸时力竭重伤。');
        if (S.stage === 'gameover') return;
        E().addContribution(10, '以血肉之躯卡死液压滑轨救出陆烬');
        E().beginScene('act3_wedge_save', '血染滑轨 · 险死还生', [
          {
            type: 'danger',
            text: '钛合金撬杆在刺耳摩擦声中被压弯成弓形，震得你双臂渗血（HP -28），好歹卡出半尺缝隙让陆烬滚了进来！距离大气层彻底解体仅剩最后 5 分钟！'
          }
        ], [
          { label: '🔥 咬牙再撑 3 分钟抢救 B-04 休眠舱 (+25分)', action: 'accept_b04_rescue' },
          { label: '🚀 立即进入顶部应急接驳环弹射逃生！', action: 'skip_b04_eject_now' }
        ]);
      }
      S.flags.optional_b04_prompted = true;
      E().emit();
    },

    resolveOptionalB04(accepted) {
      const S = SRef();
      S.flags.optional_b04_accepted = accepted;

      if (accepted) {
        const extraDmg = S.worldline === 'old_squad_survives' ? 5 : (E().hasDefensiveWard() ? 12 : 24);
        S.hp = Math.max(12, S.hp - extraDmg);
        S.wb.b04ResearcherExtracted = true;
        E().addItem('ev_cryo_index', true);
        E().addContribution(25, '终局死守 180 秒成功带离 B-04 冷休眠舱与跨文明模因情报');

        E().beginScene('b04_extracted_ready', '终幕 · 剑守孤门百八十秒', [
          {
            type: 'evidence',
            text: S.worldline === 'old_squad_survives'
              ? `周衡与陈默推着 95 公斤的 B-04 休眠柜冲进 4 号舱！你横剑立于气闸裂口，以《画地界》叠《宵练剑意》接连荡开“引路人”探入缝隙的三记骨爪（HP -${extraDmg}），六人连同休眠舱全数锁入顶部防热逃生环！`
              : `整整 180 秒！窗外已是赤红滚烫的大气层解体火海，你单人独剑守在 4 号气闸半米裂口前，《画地界》金光碎了又续，《宵练剑意》水泼不进，硬生生把狂暴撞门的 C+ 实验体“引路人”挡在门外（HP -${extraDmg}），直到陆烬扛着 B-04 休眠舱吼出那句“进舱了，快走”！`
          }
        ], [
          { label: '🌌 拉下分离拉杆 · 点火弹射脱离火海！', action: 'final_eject_launch' }
        ]);
      } else {
        E().beginScene('eject_direct_ready', '终幕 · 果断封舱脱离', [
          {
            type: 'narration',
            text: '你不恋战贪功，反手将最后一枚封符拍死在气闸门缝上，掩护严辞、陆烬、许檀依次跃入 4 号顶部防热接驳环并锁死内舱盖！'
          }
        ], [
          { label: '🌌 拉下分离拉杆 · 点火弹射脱离火海！', action: 'final_eject_launch' }
        ]);
      }
      E().emit();
    },

    completeFinalEjection() {
      const S = SRef();
      if (global.AudioEngine) global.AudioEngine.playSfx('gate_unseal');

      if (S.worldline === 'old_squad_survives') {
        E().finishExam(
          'E3_DUAL_SQUAD_ALLIANCE',
          'S 评价 ·【双队合流 · 坠星破局】',
          '你在近地轨道坠落死局中镇住全场，携手新人双星严辞、陆烬与技术天才许檀看穿“引路人”广播杀局、一剑断缆救下陆烬，更与老队友周衡、陈默里应外合带出 B-04 休眠舱！防热逃生环冲出解体火流星群，六人全员凯旋！'
        );
        return;
      }

      if (S.wb.b04ResearcherExtracted && S.flags.lujin_airlock_saved) {
        E().finishExam(
          'E3_PERFECT_VETERAN',
          'A+ 评价 ·【一剑断缆 · 四人建队之始】',
          '作为全场唯一的三场老兵，你带出了死考空间最耀眼的三名新人——严辞一步追平 C+ 智谋全局，陆烬欠你一条命甘当锋矢，许檀奉上跨文明黑匣密档。当独立逃生环在漫天坠星火雨中张开伞翼时，属于你们四人的真正传奇才刚刚揭幕！'
        );
        return;
      }

      E().finishExam(
        'E3_STANDARD_CLEAR',
        'B+ 评价 ·【脱离坠星 · 新锐成军】',
        '你与严辞、陆烬、许檀成功识破 1 号主控舱“引路人”的温柔广播陷阱，自 4 号中段折叠接驳环安全弹射回归死考空间，四人正式确立合作默契。'
      );
    }
  };

  global.EXAM3_STORY = Story;
})(typeof window !== 'undefined' ? window : globalThis);
