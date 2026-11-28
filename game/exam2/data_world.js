// ============================================================================
// 《全球死考 · 第二场：黑水船坞》v1.0 — 世界基础数据
// 场次定位：主角第 2 场 · 老队覆灭、独活立誓“不杀守御剑道”、或四条件【逆转黑潮】隐藏破局
// ============================================================================
(function (global) {
  'use strict';

  // 支持独立开局三套构筑 + 读取第1场《白雾古宅》DEATH_EXAM_S1_SAVE 跨场继承构筑
  const LOADOUT_PRESETS = [
    {
      id: 'std_sword',
      name: '一周目基准 · 青铜破邪剑修胚',
      tag: '标准继承 · 净余 6 分',
      portraitKey: 'arch',
      summary: '首考与周衡、陈默生还后，花费积蓄兑换【青铜古法剑】与【治疗喷雾】，兜里还留着半只旧防风火机。',
      stats: { PHY: 11, AGI: 10, OBS: 12, WIL: 11 },
      points: 6,
      items: ['bronze_sword', 'med_spray', 'storm_lighter'],
      shopOwned: ['C002', 'G001'],
      note: '最贴合一周目正常节奏：能斩断触手自保，却将在黑潮漫船时切肤体会“无守御之剑”的刺骨无力。'
    },
    {
      id: 'thunder_wood',
      name: '道门驱煞 · 百年雷击枣木剑',
      tag: '雷火压制 · 净余 4 分',
      portraitKey: 'archive',
      summary: '首考高评价结算，倾尽积分换取【百年雷击枣木剑】与【治疗喷雾】，剑脊蕴含一缕天雷燥火。',
      stats: { PHY: 10, AGI: 10, OBS: 12, WIL: 12 },
      points: 4,
      items: ['thunder_sword', 'med_spray'],
      shopOwned: ['C003', 'G001'],
      note: '雷击木剑自带微弱阳火，近战灼烧黑丝效率更高，危急时亦可引剑脊雷火应急灼创。'
    },
    {
      id: 'rig_breaker',
      name: '二周目破局 · 索降滑轮与明火套',
      tag: '隐藏条件齐备 · T009 在身',
      portraitKey: 'climb',
      summary: '除【青铜古法剑】外，特意在空间购入一周目无人问津的冷门器材【T009 高强度碳纤维索降与破拆套】并备妥明火。',
      stats: { PHY: 12, AGI: 11, OBS: 12, WIL: 11 },
      points: 5,
      items: ['bronze_sword', 'carbon_pulley', 'storm_lighter', 'med_spray'],
      shopOwned: ['C002', 'T009', 'G001'],
      note: '具备挑战零空气墙真·隐藏线【逆转黑潮（救下周衡与陈默）】的前置器材，但其余三项时机与推理仍须分秒不差。'
    }
  ];

  // 船坞场内物品与跨场兑换器材
  const ITEMS = {
    bronze_sword: {
      id: 'bronze_sword',
      name: '青铜古法剑（C002）',
      cat: 'weapon',
      hasFlame: false,
      desc: '刻有辟邪云雷纹的凡胎法剑，单点劈砍锋利，但面对四面涌来的细密黑丝难以护住身侧同伴。'
    },
    thunder_sword: {
      id: 'thunder_sword',
      name: '百年雷击枣木剑（C003）',
      cat: 'weapon',
      hasFlame: true,
      desc: '引天雷余威淬炼的道门木剑，擦过剑脊可迸出灼热雷火，对怕火喜寒的黑丝共生体压制显著。'
    },
    carbon_pulley: {
      id: 'carbon_pulley',
      name: '碳纤维索降与滑轮套（T009）',
      cat: 'tool',
      desc: '死考商城 15 分冷门工程套件：含 800kg 承重定滑轮、35 米芳纶高强索与快速拉脱活结扣。'
    },
    storm_lighter: {
      id: 'storm_lighter',
      name: '防风煤油打火机',
      cat: 'tool',
      hasFlame: true,
      desc: '老式黄铜防风火机，海风盐雾中仍能稳定打出高温蓝焰。'
    },
    med_spray: {
      id: 'med_spray',
      name: '死考特制治疗喷雾（G001）',
      cat: 'tool',
      desc: '纳米止血成膜喷雾，立即恢复 45 HP 并封闭体表开放性创口，防止黑水顺伤口倒灌。'
    },
    alcohol_torch: {
      id: 'alcohol_torch',
      name: '医用酒精喷灯',
      cat: 'tool',
      hasFlame: true,
      desc: '医务室实验台搜出的黄铜加压酒精喷灯，火力猛烈集中。'
    },
    oil_seal_tape: {
      id: 'oil_seal_tape',
      name: '耐油氟胶密封带与喉箍',
      cat: 'tool',
      desc: '医务与轮机值班柜备用的高压油管抢修耗材，配合陈默的切割钳可在 3 分钟内封死输油管切口。'
    },
    insulated_plier: {
      id: 'insulated_plier',
      name: '万伏绝缘拔栓钳',
      cat: 'tool',
      desc: '地下泵房检修挂板上的重型绝缘钳，可安全拔除三相主配电箱铜保险栓，彻底锁死抽水泵电源。'
    },
    spare_mooring_rope: {
      id: 'spare_mooring_rope',
      name: '浸油备用系船短缆',
      cat: 'tool',
      desc: '三号干船坞缆桩旁盘着的结实短麻缆，紧急时刻可扣死闸杆或固定船身。'
    },
    welding_lance: {
      id: 'welding_lance',
      name: '便携氧炔切割焊炬',
      cat: 'tool',
      hasFlame: true,
      desc: '中段钢构廊桥施工架遗留的焊炬，余气不多，足以焊死一道铁门或烧穿近身黑潮。'
    },

    // 关键物证（不占背囊格）
    ev_charred_filament: {
      id: 'ev_charred_filament',
      name: '灼焦蜷曲的活体黑丝样本',
      cat: 'evidence',
      desc: '遇明火后剧烈抽搐碳化的黑色丝状组织，断面可见吸盘状微管，绝非工业原油。'
    },
    ev_slashed_hose: {
      id: 'ev_slashed_hose',
      name: '输油管平直新割口拓片',
      cat: 'evidence',
      desc: '救生艇高压油管切口边缘齐整光滑，残留新鲜人类指印与咸腥黑水，系入场后人为破坏。'
    },
    ev_fang_bandage: {
      id: 'ev_fang_bandage',
      name: '方锐左腕黑血纱布残片',
      cat: 'evidence',
      desc: '纱布内侧渗出的并非鲜红人血，而是夹杂微细黑丝的暗紫黏液。'
    },
    ev_fuse_core: {
      id: 'ev_fuse_core',
      name: '拔下的泵房三相主保险栓',
      cat: 'evidence',
      desc: '从地下抽水泵总配电箱彻底卸下的铜芯保险栓，物理断绝任何人在暗中合闸开泵的可能。'
    },
    bone_clapper: {
      id: 'bone_clapper',
      name: '引魂竹骨梆（首考跨场奇物）',
      cat: 'relic',
      desc: '自裴氏古宅带出的规则竹梆，敲击可短暂震慑低阶异常个体。'
    },
    blood_jade: {
      id: 'blood_jade',
      name: '乙丑借命压舌血玉（首考跨场邪物）',
      cat: 'relic',
      desc: '裴敬之含于口中百年的邪玉，受致命伤时可强行锁血一次，但结算额外扣除 15 分精血修复费。'
    }
  };

  // 六大船坞拓扑节点（围绕潮汐高差、震动源与外闸死位构建）
  const ROOMS = {
    pier_east: {
      id: 'pier_east',
      name: '东侧栈桥入场区',
      initialName: '东侧荒废栈桥',
      revealedName: '东侧栈桥 · 黑水积洼点',
      revealFlag: 'puddle_checked',
      short: '东栈桥',
      sceneKey: 'pier_east',
      x: 18,
      y: 78,
      elevation: '海拔 4.0m',
      neighbors: ['drydock_3', 'pump_room', 'corridor_bridge'],
      desc: '锈蚀铁桩支撑的混凝土栈桥，海雾浓得化不开。桥面东侧塌陷出一片尺许深的黑色积水洼，水面漂着诡异油膜却无半点柴油味。'
    },
    drydock_3: {
      id: 'drydock_3',
      name: '三号低洼干船坞',
      initialName: '三号干船坞',
      revealedName: '三号干船坞 · 唯一救生艇泊位',
      revealDoc: 'doc_boat_check',
      short: '三号船坞',
      sceneKey: 'drydock_3',
      x: 52,
      y: 80,
      elevation: '坞底 0.8m / 暗礁 3.2m',
      neighbors: ['pier_east', 'corridor_bridge', 'sluice_tower'],
      desc: '深陷地下的巨型修船石槽，唯一一艘橙白涂装的高速救生艇架在滑轨上。外侧海域黑浪翻涌，嶙峋如鬼牙的黑色暗礁在低潮水面上森然林立。'
    },
    pump_room: {
      id: 'pump_room',
      name: '地下抽水泵房',
      initialName: '地下抽水泵房',
      revealedName: '地下泵房 · 黑潮震动源',
      revealDoc: 'doc_tide_chart',
      short: '地下泵房',
      sceneKey: 'pump_room',
      x: 18,
      y: 44,
      elevation: '地下 -2.5m',
      neighbors: ['pier_east', 'corridor_bridge'],
      desc: '阴冷刺骨的地下轮机腔，三台巨型离心排干泵连接着海底总管。墙面贴着泛黄潮汐表，排水口铁滤网上糊满一团团沥青似的黑色细丝，凑近能听见极其细微的蠕动声。'
    },
    corridor_bridge: {
      id: 'corridor_bridge',
      name: '中段钢构廊桥',
      initialName: '中段钢构廊桥',
      revealedName: '中段廊桥 · 防火隔断咽喉',
      revealFlag: 'corridor_inspected',
      short: '中段廊桥',
      sceneKey: 'corridor_bridge',
      x: 52,
      y: 46,
      elevation: '海拔 4.5m',
      neighbors: ['pier_east', 'pump_room', 'infirmary', 'drydock_3', 'sluice_tower'],
      desc: '横跨干船坞中段的狭窄钢网悬廊，一扇厚重的船用防爆铁门扼守南北咽喉。检修架上扔着半瓶余气的氧炔焊炬。'
    },
    infirmary: {
      id: 'infirmary',
      name: '船坞医务与调度室',
      initialName: '船坞医务室',
      revealedName: '船坞医务室 · 深潜07隔离点',
      revealDoc: 'doc_med_log',
      short: '医务室',
      sceneKey: 'infirmary',
      x: 34,
      y: 16,
      elevation: '海拔 5.2m',
      neighbors: ['corridor_bridge', 'sluice_tower'],
      desc: '门锁被暴力撞开的二层砖混值班室。病床束缚带崩断，金属托盘里散落着发黑的止血钳、酒精喷灯和几页被黑血浸透的隔离日志。'
    },
    sluice_tower: {
      id: 'sluice_tower',
      name: '防波堤高台总闸机房',
      initialName: '防波堤总闸机房',
      revealedName: '防波堤机房 · 20秒手动死位',
      revealDoc: 'doc_sluice_order',
      short: '总闸机房',
      sceneKey: 'sluice_tower',
      x: 80,
      y: 36,
      elevation: '高台 7.8m',
      neighbors: ['corridor_bridge', 'infirmary', 'drydock_3'],
      desc: '孤悬于船坞最外侧防波堤顶端的狭小钢混机房。自动升闸电控柜早已烧成焦炭，唯有中央一根沉重的红色手动泄压升降阀连着外海千斤钢闸；门后角落堆着一截生锈的 80 公斤船用锚链配重块。'
    }
  };

  // 同场三名同行考生档案（严格对应 02-黑水船坞.md）
  const NPC_TEMPLATES = {
    zhou: {
      id: 'zhou',
      code: 'CN-04118',
      name: '周衡',
      role: '老队长 · 历 4 场（C 初强化）',
      gear: '基础防刺战术甲 / 破邪短斧 / 强光防风手电 / 战术手雷×2',
      hp: 140,
      maxHp: 140,
      alive: true,
      room: 'pier_east',
      trust: 68,
      emotion: 'calm',
      hasFlame: true,
      desc: '前消防班长，像兄长一样稳稳挡在新队员身前。腰间挂着两枚保命战术手雷。'
    },
    chen: {
      id: 'chen',
      code: 'CN-06895',
      name: '陈默',
      role: '老队员 · 历 3 场（D+ 强化）',
      gear: '工程液压切割钳 / 轮机扳手 / 高频震动贴片',
      hp: 115,
      maxHp: 115,
      alive: true,
      room: 'pier_east',
      trust: 65,
      emotion: 'calm',
      desc: '前汽修与轮机老手，嘴贫心热，负责检修救生艇与船坞电路机械。'
    },
    fang: {
      id: 'fang',
      code: 'CN-10119',
      name: '方锐',
      role: '本场补位路人 · 历 1 场（D 初）',
      gear: '普通登山镐 / 左手腕缠着渗血旧绷带',
      hp: 95,
      maxHp: 95,
      alive: true,
      room: 'pier_east',
      trust: 30,
      emotion: 'tense',
      parasitized: false,
      savedClean: false,
      exposed: false,
      mutated: false,
      desc: '沉默寡言的瘦高男子，眼神闪躲，左手腕缠着一圈隐隐渗血的纱布绷带。'
    }
  };

  // 第 2 场考后死考空间兑换目录（对齐 sim/data/shop_catalog.js 真实编号与价格，立誓“不杀守御剑道”）
  const SPACE_SHOP_ITEMS = [
    {
      id: 'C001',
      tier: 'D',
      cat: '守御剑道核心',
      featured: true,
      name: '《宵练剑意 · 入门残篇》',
      price: 35,
      desc: '出自《列子·汤问》：“吾有三剑，皆不能杀人……随过随合，觉疾而不血刃。”化剑气为无形守御圆障，专司截断突袭、偏转触手与护持身侧同伴。'
    },
    {
      id: 'C005',
      tier: 'D',
      cat: '守御阵界',
      featured: true,
      name: '《闭以金关 · 画地界（初级）》',
      price: 25,
      desc: '以剑尖或符笔划地成环，布下稳固金关防线，短时阻断黑潮、怨灵与异常体跨界扑杀。'
    },
    {
      id: 'C004',
      tier: 'D',
      cat: '守御封禁',
      featured: true,
      name: '黄神越章泥封（三枚）',
      price: 20,
      desc: '汉代道门封禁器物与门户的古印泥封，贴于闸门或裂隙可强行延缓规则突破。'
    },
    {
      id: 'B026',
      tier: 'C',
      cat: '血统与剑骨',
      requiresC: true,
      name: '先天剑骨雏形',
      price: 45,
      desc: 'C级高阶体质：御剑灵性倍增，剑意护圈半径与反应速度质变，兼修枪械火器偏慢。'
    },
    {
      id: 'B002',
      tier: 'D',
      cat: '血统与剑骨',
      name: '伪灵根（青木／金）',
      price: 15,
      desc: '古典修真入门根基，提供稳定真元池支撑《宵练剑意》与《画地界》连续运转。'
    },
    {
      id: 'A008',
      tier: 'D',
      cat: '灵异反制',
      name: '抗声模因工业降噪耳塞',
      price: 15,
      desc: '过滤次声波与伪造系统强征广播的认知污染，下场轨道/列车考场保命备件。'
    },
    {
      id: 'T004',
      tier: 'D',
      cat: '侦察科技',
      name: 'PKE 灵质与异常波探测器',
      price: 25,
      desc: '提前侦测隔墙高危灵体与拟态寄生反应，消除视野盲区。'
    },
    {
      id: 'G001',
      tier: 'D',
      cat: '战术耗材',
      name: '死考特制治疗喷雾',
      price: 8,
      desc: '瞬时止血封口并恢复生命体征，备战下一场团队硬仗。'
    }
  ];

  // 入场前若携带第1场跨场余分，可紧急补购的 D 级备件（保障首考继承玩家也有机会补齐 T009）
  const PRE_EXAM_SUPPLIES = [
    { id: 'carbon_pulley', shopId: 'T009', name: 'T009 高强度碳纤维索降与破拆套', price: 15, desc: '800kg 滑轮组与芳纶长索，可在复杂工业地形搭建配重机关。' },
    { id: 'storm_lighter', shopId: 'G_LIGHTER', name: '防风煤油打火机', price: 5, desc: '稳定明火源，无惧海风潮气。' },
    { id: 'med_spray', shopId: 'G001', name: 'G001 死考特制治疗喷雾', price: 10, desc: '快速止血并恢复 45 HP。' }
  ];

  global.EXAM2_DATA = {
    LOADOUT_PRESETS,
    ITEMS,
    ROOMS,
    NPC_TEMPLATES,
    SPACE_SHOP_ITEMS,
    PRE_EXAM_SUPPLIES
  };
})(typeof window !== 'undefined' ? window : globalThis);
