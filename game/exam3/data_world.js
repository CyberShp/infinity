// ============================================================================
// 《全球死考 · 第三场：坠星列车》v1.0 — 世界基础数据
// 场次定位：你的第 3 场 ＝ 严辞、陆烬、许檀的第 1 场（老带新匹配场 · 四人正式建队）
// 双世界线兼容：支持继承《黑水船坞》基准【独活立誓线】或隐藏【逆转黑潮·老队存续线】
// ============================================================================
(function (global) {
  'use strict';

  const LOADOUT_PRESETS = [
    {
      id: 'vow_standard',
      name: '一周目基准 · 宵练画地界老兵',
      tag: '独活立誓线 · 3场老兵 (D高/C初)',
      worldline: 'lone_sword_vow',
      summary: '经历黑水船坞老队覆灭之痛，花光积蓄兑出《宵练剑意·入门残篇》与《闭以金关·画地界》，独自迎接五道新人白光。',
      stats: { PHY: 11, AGI: 12, OBS: 12, WIL: 13 },
      points: 8,
      items: ['bronze_sword', 'xiaolian_manual', 'golden_gate_ward', 'med_spray'],
      shopOwned: ['C002', 'C001', 'C005', 'G001'],
      note: '标准守御剑修成型配置：以画地界封门卡位，以宵练剑意精准切入关节与光缆而不伤同伴分毫。'
    },
    {
      id: 'seal_tactician',
      name: '道门封禁 · 宵练泥封抗模因套',
      tag: '独活立誓线 · 封门特化',
      worldline: 'lone_sword_vow',
      summary: '主修《宵练剑意》配汉代《黄神越章泥封（三枚）》，并备有工业抗声模因耳塞抵御伪造广播干扰。',
      stats: { PHY: 11, AGI: 11, OBS: 13, WIL: 13 },
      points: 10,
      items: ['bronze_sword', 'xiaolian_manual', 'huangshen_seal', 'meme_earplugs', 'med_spray'],
      shopOwned: ['C002', 'C001', 'C004', 'A008', 'G001'],
      note: '泥封可强行延缓气闸门户破开，耳塞让你与新人在拟态广播催命时保持绝对清明。'
    },
    {
      id: 'miracle_veterans',
      name: '隐藏世界线 · 老队存续双队合流',
      tag: '逆转黑潮延续 · 周衡/陈默同场协战',
      worldline: 'old_squad_survives',
      summary: '黑水船坞零牺牲破局后的蝴蝶效应！周衡与陈默落在尾段 7–8 号舱与你加密呼应，而你在 6 号舱直面三位锋芒毕露的新人。',
      stats: { PHY: 12, AGI: 12, OBS: 12, WIL: 13 },
      points: 18,
      items: ['bronze_sword', 'xiaolian_manual', 'golden_gate_ward', 'carbon_pulley', 'med_spray'],
      shopOwned: ['C002', 'C001', 'C005', 'T009', 'G001'],
      note: '双队交锋奇观：老队长周衡稳守尾舱替你们分担 B-04 冷休眠舱护送压力，严辞与周衡两位队长隔空博弈。'
    }
  ];

  const ITEMS = {
    bronze_sword: {
      id: 'bronze_sword',
      name: '旧青铜法剑（C002）',
      cat: 'weapon',
      desc: '陪你走过船坞生死的辟邪古剑，刃口虽留细微旧痕，灌注微薄剑意后锋锐更胜往昔。'
    },
    xiaolian_manual: {
      id: 'xiaolian_manual',
      name: '《宵练剑意 · 入门残篇》（C001）',
      cat: 'art',
      desc: '“随过随合，觉疾而不血刃。”不求蛮力劈碎合金，专精顺缝切入伺服线束与凌空斩断高压控制光缆。'
    },
    golden_gate_ward: {
      id: 'golden_gate_ward',
      name: '《闭以金关 · 画地界》（C005）',
      cat: 'art',
      desc: '剑尖划地成金关圆障，在狭窄车厢气闸口可硬生生卡死失控机械犬或实验体的突进路线。'
    },
    huangshen_seal: {
      id: 'huangshen_seal',
      name: '黄神越章泥封（C004）',
      cat: 'tool',
      desc: '三枚古印封泥，摁在舱门或检修阀口可短时锁死机械与异常冲撞。'
    },
    meme_earplugs: {
      id: 'meme_earplugs',
      name: '抗声模因降噪耳塞（A008）',
      cat: 'tool',
      desc: '过滤高频焦虑泛音与伪造广播的心理暗示。'
    },
    carbon_pulley: {
      id: 'carbon_pulley',
      name: '碳纤维索降与破拆套（T009）',
      cat: 'tool',
      desc: '老兵随身保留的高强滑轮与芳纶牵引索，在微失重折叠舱段内固定伤员或休眠舱极其实用。'
    },
    med_spray: {
      id: 'med_spray',
      name: '死考特制治疗喷雾（G001）',
      cat: 'tool',
      desc: '瞬间封口止血并恢复 45 HP。'
    },
    test_coin: {
      id: 'test_coin',
      name: '严辞的五角金属硬币',
      cat: 'tool',
      desc: '严辞用来测试自由落体加速度与震颤偏移角的普通硬币，轻抛即可检验重力异常。'
    },
    xutan_sniffer: {
      id: 'xutan_sniffer',
      name: '许檀的自制总线嗅探针',
      cat: 'tool',
      desc: '许檀随身钥匙扣改装的微型 CAN/RS-485 协议探针，可从 5 号舱检修口导出底层黑匣日志。'
    },
    heavy_prybar: {
      id: 'heavy_prybar',
      name: '断裂的钛合金扶手撬杆',
      cat: 'tool',
      desc: '陆烬从 4 号舱壁徒手扯下的实心合金管，既是凶悍钝器，也能撬开顶部应急接驳环机械锁。'
    },

    // 核心物证与奖励证物（不占背囊格）
    ev_microgravity: {
      id: 'ev_microgravity',
      name: '微失重与等离子灼窗实测记录',
      cat: 'evidence',
      desc: '硬币慢半拍落地、扬尘飘向顶板、双层石英窗内壁高达 70℃——坐实并非地下隧道，而是再入大气层的近地轨道坠落体！'
    },
    ev_blackbox_log: {
      id: 'ev_blackbox_log',
      name: '近地轨道实验链 · 分离黑匣全本',
      cat: 'evidence',
      desc: '许檀冒死多贪 10 秒拷出的完整底层日志：揭穿 1 号舱高智实验体“引路人”伪造广播骗取活体生物密钥的杀局（结算额外 +15 分）。'
    },
    ev_cryo_index: {
      id: 'ev_cryo_index',
      name: 'B-04 休眠舱 · 跨文明模因样本索引',
      cat: 'evidence',
      desc: '随林博士休眠舱一并带离的高密级星轨残片，隐约指向“死考考场背后存在跨文明收割与多场次残留”。'
    }
  };

  // 八节环形密封实验舱拓扑（每 15 分钟执行一次 90° 减压旋转折叠）
  const ROOMS = {
    pod_6: {
      id: 'pod_6',
      name: '6号乘客醒觉舱',
      initialName: '6号地铁车厢',
      revealedName: '6号近地轨道乘员舱',
      revealFlag: 'gravity_tested',
      short: '6号乘员舱',
      sceneKey: 'pod_cabin',
      x: 24,
      y: 78,
      neighbors: ['pod_5', 'pod_7'],
      desc: '伪装成城市地铁环线的银灰金属车厢，冷青灯管滋滋闪烁。窗外一片漆黑却不时炸开刺目蓝白电弧，车载喇叭正用温柔女声催促乘客前往 1 号车头手动拉闸。'
    },
    pod_5: {
      id: 'pod_5',
      name: '5号总线检修舱',
      initialName: '5号设备连接厢',
      revealedName: '5号实验链 CAN 总线舱',
      revealDoc: 'doc_bus_log',
      short: '5号总线舱',
      sceneKey: 'pod_cabin',
      x: 14,
      y: 48,
      neighbors: ['pod_6', 'pod_4'],
      desc: '座椅被拆空的设备过渡厢，侧壁立着带防拆铅封的底层数据检修口，地面散落着断裂的机械犬金属爪痕。'
    },
    pod_4: {
      id: 'pod_4',
      name: '4号中段折叠接驳舱',
      initialName: '4号中段换乘厢',
      revealedName: '4号中段 · 顶部真应急接驳环',
      revealDoc: 'doc_docking_spec',
      short: '4号接驳舱',
      sceneKey: 'airlock_ring',
      x: 34,
      y: 20,
      neighbors: ['pod_5', 'pod_3'],
      desc: '整条环形舱链的几何重心！天花板暗藏着一圈厚重的圆形折叠接驳环舱盖，前后两端各有一道千斤重的重型液压隔离气闸门，门楣上方裸露着一束拳头粗的橙红高压控制光缆。'
    },
    pod_3: {
      id: 'pod_3',
      name: '3号安保犬笼通道',
      initialName: '3号安保车厢',
      revealedName: '3号改造机械犬投放廊',
      revealFlag: 'pod3_scouted',
      short: '3号安保舱',
      sceneKey: 'airlock_ring',
      x: 66,
      y: 20,
      neighbors: ['pod_4', 'pod_2'],
      desc: '两侧焊着六具被暴力撞弯的钛合金生物拘束笼，两只披着黑色复合装甲、尾端闪着高频麻醉针寒芒的安保机械犬正在阴影中低伏巡视。'
    },
    pod_2: {
      id: 'pod_2',
      name: '2号一级隔离气闸厅',
      initialName: '2号前段过渡厢',
      revealedName: '2号 · 焊死主控隔离气闸',
      revealFlag: 'pod2_scouted',
      short: '2号气闸厅',
      sceneKey: 'pod1_containment',
      x: 86,
      y: 48,
      neighbors: ['pod_3', 'pod_1'],
      desc: '通往 1 号车头的最后一道重型防爆气闸！门外被人工电弧焊死了三道隔离钢梁，偏偏旁边留着一柄闪着诱人绿光的“手动应急泄压解锁阀”。'
    },
    pod_1: {
      id: 'pod_1',
      name: '1号主控收容舱（禁区）',
      initialName: '1号列车驾驶室',
      revealedName: '1号主控舱 · 实验体“引路人”巢穴',
      revealDoc: 'doc_bus_log',
      short: '1号主控舱',
      sceneKey: 'pod1_containment',
      x: 76,
      y: 78,
      neighbors: ['pod_2', 'pod_8'],
      desc: '根本没有什么地铁司机——磨砂防弹玻璃后立着一道修长苍白的无毛人形轮廓，正捏着扯断的广播麦克风模仿温柔女声，脚边逃生艇面板亮着刺眼的【需活体未污染虹膜与脉搏解锁】！'
    },
    pod_8: {
      id: 'pod_8',
      name: '8号 B-04 冷休眠尾舱',
      initialName: '8号行李尾厢',
      revealedName: '8号尾舱 · B-04 冷休眠医疗柜',
      revealDoc: 'doc_b04_cryo',
      short: '8号休眠舱',
      sceneKey: 'pod_cabin',
      x: 50,
      y: 88,
      neighbors: ['pod_7', 'pod_1'],
      desc: '环形轨道的尾部封闭医疗舱，B-04 低温维生柜泛着幽蓝霜雾，里面封存着一名尚有微弱心率的白发研究员。'
    },
    pod_7: {
      id: 'pod_7',
      name: '7号环轨配电连接舱',
      initialName: '7号连接车厢',
      revealedName: '7号环轨陀螺仪配电舱',
      revealFlag: 'pod7_scouted',
      short: '7号配电舱',
      sceneKey: 'airlock_ring',
      x: 38,
      y: 62,
      neighbors: ['pod_6', 'pod_8'],
      desc: '维持八节实验舱环形旋转的巨型陀螺配电节，每满 15 分钟便会发出低沉蓄能嗡鸣，驱动相邻舱体完成 90 度折叠换向。'
    }
  };

  // 五名同场新人 + 可选老队支援状态（严格贴合 03-坠星列车.md 人设）
  const NPC_TEMPLATES = {
    yanci: {
      id: 'yanci',
      code: 'CN-10284',
      name: '严辞',
      role: '0分新人 · 23岁刑侦与博弈论天才',
      hp: 100,
      maxHp: 100,
      alive: true,
      room: 'pod_6',
      trust: 55,
      emotion: 'calm',
      desc: '深黑长风衣，眼神冷静如手术刀，刚进场便迅速控制呼吸观察金属地板震频与前辈反应。'
    },
    lujin: {
      id: 'lujin',
      code: 'CN-10291',
      name: '陆烬',
      role: '0分新人 · 21岁青年散打冠军/山地救援',
      hp: 115,
      maxHp: 115,
      alive: true,
      room: 'pod_6',
      trust: 50,
      emotion: 'calm',
      desc: '眉眼锋利如刀，零强化凡人躯体却蕴含惊人爆发力与动态视力，遇险本能顶在最前排。'
    },
    xutan: {
      id: 'xutan',
      code: 'CN-10305',
      name: '许檀',
      role: '0分新人 · 22岁密码学与嵌入式硕士',
      hp: 85,
      maxHp: 85,
      alive: true,
      room: 'pod_6',
      trust: 52,
      emotion: 'tense',
      desc: '戴细框眼镜、穿深色连帽机能外套，嘴碎手快，一看见底层总线接口就走不动道。'
    },
    zhaokai: {
      id: 'zhaokai',
      code: 'CN-10311',
      name: '赵凯',
      role: '0分新人 · 34岁部门主管（盲信广播）',
      hp: 90,
      maxHp: 90,
      alive: true,
      room: 'pod_6',
      trust: 20,
      emotion: 'tense',
      desc: '西装革履却神色慌乱，骨子里盲信“官方广播调度”，听不进年轻人的反常推理。'
    },
    zhoumin: {
      id: 'zhoumin',
      code: 'CN-10314',
      name: '周敏',
      role: '0分新人 · 27岁行政白领（惊惶跟风）',
      hp: 80,
      maxHp: 80,
      alive: true,
      room: 'pod_6',
      trust: 25,
      emotion: 'tense',
      desc: '死死攥着通勤包跟在赵凯身后，被剧烈舱体震颤吓得六神无主。'
    }
  };

  // 第 3 场考后死考空间兑换目录（对齐 03-坠星列车.md：四人凑分购 G037 建队凭证 + 迈向 C 级守御核心）
  const SPACE_SHOP_ITEMS = [
    {
      id: 'C019',
      tier: 'C',
      cat: '守御剑道进阶',
      featured: true,
      name: '《炼气守御心法》',
      price: 55,
      desc: 'C级正统修真守御内功！生生不息回转真元，大幅强化《宵练剑意》与《画地界》持续时长与抗冲击上限。'
    },
    {
      id: 'B026',
      tier: 'C',
      cat: '剑修核心血统',
      featured: true,
      name: '先天剑骨雏形',
      price: 45,
      desc: 'C级高阶体质：御剑灵性与剑气斩切精度倍增，凌空断缆与偏转重击如臂使指。'
    },
    {
      id: 'C001',
      tier: 'D',
      cat: '守御剑道',
      name: '《宵练剑意 · 入门残篇》',
      price: 35,
      desc: '随过随合，觉疾而不血刃（已持有则自动显示已纳入构筑）。'
    },
    {
      id: 'C005',
      tier: 'D',
      cat: '守御阵界',
      name: '《闭以金关 · 画地界（初级）》',
      price: 25,
      desc: '划地成环阻截强敌突进，配合严辞战术调度与陆烬主攻堪称铁壁。'
    },
    {
      id: 'T004',
      tier: 'D',
      cat: '侦察科技',
      name: 'PKE 灵质与异常波探测器',
      price: 25,
      desc: '隔墙捕捉高危异常体方位，备战第 4 场《万仙疫城》模因灾变。'
    },
    {
      id: 'A008',
      tier: 'D',
      cat: '模因防御',
      name: '抗声模因工业降噪耳塞',
      price: 15,
      desc: '阻断声音类模因污染与假系统播报精神冲击。'
    },
    {
      id: 'G001',
      tier: 'D',
      cat: '战术耗材',
      name: '死考特制治疗喷雾',
      price: 8,
      desc: '瞬时止血封口，团队常备医疗耗材。'
    }
  ];

  global.EXAM3_DATA = {
    LOADOUT_PRESETS,
    ITEMS,
    ROOMS,
    NPC_TEMPLATES,
    SPACE_SHOP_ITEMS
  };
})(typeof window !== 'undefined' ? window : globalThis);
