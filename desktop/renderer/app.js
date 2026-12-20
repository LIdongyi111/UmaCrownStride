// ================= 预设数据（全部使用 wiki.biligame.com/umamusume 官方图鉴图标） =================
    const STORAGE_KEY = 'umaauto_ui_state_v3_wiki';

    const APT_LEVELS = ['S', 'A', 'B', 'C', 'D', 'E', 'F', 'G'];

    const CARD_TYPES = {
      spd: { label: '速', cls: 'type-spd' },
      sta: { label: '耐', cls: 'type-sta' },
      pow: { label: '力', cls: 'type-pow' },
      gut: { label: '根', cls: 'type-gut' },
      wis: { label: '智', cls: 'type-wis' },
      frd: { label: '友', cls: 'type-frd' },
      grp: { label: '团', cls: 'type-frd' }
    };

    const PRESET_UMAS = [
      {
        id: 'kitasan', name: '北部玄驹', en: '北部玄驹', stars: 5,
        img: 'assets/asset_05_7bd11a4a3ca5.webp',
        bonuses: ['速 +20%', '耐 +10%'],
        apt: { turf: 'A', dirt: 'G', short: 'E', mile: 'B', mid: 'A', long: 'A', front: 'A', pace: 'B', late: 'C', end: 'G' },
        hiddenRaces: ['皋月赏', '东京优骏', '菊花赏', '有马纪念', '大阪杯', '天皇赏(春)', '宝冢纪念']
      },
      {
        id: 'oguri', name: '小栗帽', en: 'Oguri Cap', stars: 4,
        img: 'assets/asset_09_dd561e1c90db.webp',
        bonuses: ['速 +20%', '力 +10%'],
        apt: { turf: 'A', dirt: 'B', short: 'E', mile: 'A', mid: 'A', long: 'B', front: 'F', pace: 'A', late: 'A', end: 'D' },
        hiddenRaces: ['英里冠军赛', '有马纪念', '安田纪念']
      },
      {
        id: 'duramente', name: '大鸣大放', en: 'Duramente', stars: 3,
        img: 'assets/asset_10_2ee4795a7541.webp',
        bonuses: ['速 +10%', '力 +10%', '智 +10%'],
        apt: { turf: 'A', dirt: 'G', short: 'G', mile: 'C', mid: 'A', long: 'B', front: 'G', pace: 'B', late: 'A', end: 'A' },
        hiddenRaces: ['皋月赏', '东京优骏']
      },
      {
        id: 'condor', name: '神鹰', en: 'El Condor Pasa', stars: 4,
        img: 'assets/asset_11_2f407ff6b9f3.webp',
        bonuses: ['速 +20%', '智 +10%'],
        apt: { turf: 'A', dirt: 'B', short: 'F', mile: 'A', mid: 'A', long: 'B', front: 'E', pace: 'A', late: 'A', end: 'C' },
        hiddenRaces: ['NHK英里杯', '日本杯']
      },
      {
        id: 'cafe', name: '曼城茶座', en: 'Manhattan Cafe', stars: 3,
        img: 'assets/asset_12_f224316818a3.webp',
        bonuses: ['耐 +30%'],
        apt: { turf: 'A', dirt: 'G', short: 'G', mile: 'F', mid: 'B', long: 'A', front: 'G', pace: 'C', late: 'A', end: 'B' },
        hiddenRaces: ['菊花赏', '有马纪念', '天皇赏(春)']
      },
      {
        id: 'teio', name: '东海帝王', en: 'Tokai Teio', stars: 3,
        img: 'assets/asset_13_d94b1a9266d0.webp',
        bonuses: ['速 +20%', '耐 +10%'],
        apt: { turf: 'A', dirt: 'G', short: 'F', mile: 'E', mid: 'A', long: 'B', front: 'D', pace: 'A', late: 'C', end: 'E' },
        hiddenRaces: ['皋月赏', '东京优骏', '有马纪念']
      },
      {
        id: 'mcqueen', name: '目白麦昆', en: 'Mejiro McQueen', stars: 3,
        img: 'assets/asset_14_7537fe72bcee.webp',
        bonuses: ['耐 +20%', '智 +10%'],
        apt: { turf: 'A', dirt: 'E', short: 'G', mile: 'F', mid: 'A', long: 'A', front: 'B', pace: 'A', late: 'D', end: 'F' },
        hiddenRaces: ['菊花赏', '天皇赏(春)', '宝冢纪念']
      },
      {
        id: 'spe', name: '特别周', en: 'Special Week', stars: 3,
        img: 'assets/asset_15_ab86e39d3f44.webp',
        bonuses: ['耐 +20%', '智 +10%'],
        apt: { turf: 'A', dirt: 'G', short: 'F', mile: 'C', mid: 'A', long: 'A', front: 'G', pace: 'A', late: 'A', end: 'C' },
        hiddenRaces: ['东京优骏', '日本杯', '天皇赏(春)']
      },
      {
        id: 'suzuka', name: '无声铃鹿', en: 'Silence Suzuka', stars: 3,
        img: 'assets/asset_16_76da1440addc.webp',
        bonuses: ['速 +20%', '根 +10%'],
        apt: { turf: 'A', dirt: 'G', short: 'D', mile: 'A', mid: 'A', long: 'E', front: 'A', pace: 'C', late: 'E', end: 'G' },
        hiddenRaces: ['宝冢纪念', '每日王冠', '天皇赏(秋)']
      },
      {
        id: 'golshi', name: '黄金船', en: 'Gold Ship', stars: 3,
        img: 'assets/asset_17_82b858575e5d.webp',
        bonuses: ['耐 +20%', '力 +10%'],
        apt: { turf: 'A', dirt: 'G', short: 'G', mile: 'C', mid: 'A', long: 'A', front: 'G', pace: 'B', late: 'B', end: 'A' },
        hiddenRaces: ['皋月赏', '菊花赏', '宝冢纪念']
      }
    ];

    // 事件类型徽章样式
    const EVENT_TYPE_STYLES = {
      '连续事件': 'bg-violet-50 text-violet-700 border-violet-200',
      '随机事件': 'bg-sky-50 text-sky-700 border-sky-200',
      '外出事件': 'bg-emerald-50 text-emerald-700 border-emerald-200',
      '自定义事件': 'bg-amber-50 text-amber-700 border-amber-200'
    };

    function defaultCardEvents(type) {
      if (type === 'frd') {
        return [
          { name: '初次邂逅 / 解锁外出', type: '随机事件', options: ['选 1：解锁友人外出', '选 2：属性/羁绊（中断外出）'] },
          { name: '友人外出 · 第 1 段', type: '外出事件', options: ['选 1：体力+干劲'] },
          { name: '友人外出 · 第 3 段', type: '外出事件', options: ['选 1：体力+属性', '选 2：属性强化'] },
          { name: '友人外出 · 第 5 段', type: '外出事件', options: ['选 1：金技能灵光'] }
        ];
      }
      return [
        { name: '连续事件 1', type: '连续事件', options: ['选 1：继续连锁', '选 2：体力/中断'] },
        { name: '连续事件 2', type: '连续事件', options: ['选 1：继续连锁', '选 2：下位技能/体力'] },
        { name: '连续事件 3', type: '连续事件', options: ['选 1：金技能 A', '选 2：金技能 B / 属性'] },
        { name: '随机事件 1', type: '随机事件', options: ['选 1：主属性 + 羁绊', '选 2：体力回复'] },
        { name: '随机事件 2', type: '随机事件', options: ['选 1：技能灵光', '选 2：干劲 / 技能 Pt'] }
      ];
    }

    const PRESET_CARDS = [
      {
        id: '30188', name: '都留岐凉花', title: 'SSR 友人 · 【共同描绘闪闪的光辉】', type: 'frd', lb: 4,
        aliases: ['凉花', '友凉花', '都留岐', 'UAF友人', 'ryoka'],
        img: 'assets/asset_18_ad2b90a14ac1.webp',
        events: [
          { name: '射穿的是……', type: '随机事件', options: ['选 1：体力上限+4 / 体力+32 / 干劲+1（解锁外出）', '选 2：耐力+37 / 力量+37 / 对抗意识○ Lv+5（中断外出）'] },
          { name: '忙碌令人开心！', type: '随机事件', options: ['选 1：速度+18 / 羁绊+5', '选 2：体力+24 / 羁绊+5'] },
          { name: '令人意外的真实样貌？', type: '外出事件', options: ['无分支：体力+56 / 干劲+1 / 速度+18 / 全竞技Lv+1'] },
          { name: '「正如你所说的那样」', type: '外出事件', options: ['无分支：体力+48 / 干劲+1 / 速度+12 / 智力+12 / 全竞技Lv+1'] },
          { name: '在你心中点亮一盏灯', type: '外出事件', options: ['选 1：体力+80 / 干劲+1 / 全竞技Lv+1', '选 2：干劲+1 / 速度+56 / 全竞技Lv+1'] },
          { name: '无论未来是什么颜色', type: '外出事件', options: ['无分支：体力+48 / 干劲+1 / 速度+31 / 全竞技Lv+1'] },
          { name: '向那份努力表达敬意', type: '外出事件', options: ['无分支：体力+56~64 / 速度+18~37 / 先发制人 Lv+1~3'] }
        ]
      },
      {
        id: '30161', name: '神鹰', title: 'SSR 速度 · 【飞向宏图大志】', type: 'spd', lb: 4,
        aliases: ['速神鹰', '飞鹰', '神鹰', '速鹰', 'el condor pasa'],
        img: 'assets/asset_19_af66348e1270.webp',
        events: [
          { name: 'Bon appétit♪法国菜！', type: '连续事件', options: ['选 1：速度+5~15 / 加快节奏 Lv+1~3 / 羁绊+5~15', '选 2：体力+15 / 技能Pt+15 / 羁绊+5'] },
          { name: '为了有一天能站上顶点！', type: '连续事件', options: ['无分支：体力+10 / 干劲+1 / 技能Pt+10 / 紧咬不放 Lv+1'] },
          { name: '飞向世界', type: '连续事件', options: ['选 1：速度+10~20 / 耐力+5~20 / 将军(王手) Lv+1~3', '选 2：体力+5~10 / 速度+5~10 / 弧线专家 Lv+1~3'] },
          { name: '熊熊燃烧·Fire！', type: '随机事件', options: ['选 1：耐力+10 / 羁绊+5', '选 2：体力-10 / 力量+20 / 羁绊+5'] },
          { name: 'Secret note！', type: '随机事件', options: ['选 1：力量+10 / 羁绊+5', '选 2：晴天○ Lv+1 / 羁绊+5'] }
        ]
      },
      {
        id: '30178', name: '大鸣大放', title: 'SSR 速度 · 【血脉的胎动】', type: 'spd', lb: 4,
        aliases: ['速大鸣', '大鸣', '大鸣大放', 'duramente'],
        img: 'assets/asset_20_db15ba7f097d.webp',
        events: [
          { name: 'Vol.1『禁欲的彼岸』', type: '连续事件', options: ['无分支：全属性+5 / 羁绊+10'] },
          { name: 'Vol.2『脉脉相承』', type: '连续事件', options: ['选 1：体力+15 / 速度+15 / 羁绊+5（继续连锁）', '选 2：速度+7 / 力量+7 / 永不放弃 Lv+1（中断连锁）'] },
          { name: 'Vol.3『其名为大鸣大放』', type: '连续事件', options: ['无分支：体力+5~15 / 速度+10~20 / 力量+10~20 / 永不放弃 Lv+2~3'] },
          { name: '应当流下的汗水', type: '随机事件', options: ['选 1：速度+10 / 毅力+10 / 羁绊+5', '选 2：体力+25 / 羁绊+5'] },
          { name: '应当追逐的背影', type: '随机事件', options: ['选 1：耐力+15 / 羁绊+5', '选 2：点火 Lv+1 / 羁绊+5'] }
        ]
      },
      {
        id: '30173', name: '万籁争鸣', title: 'SSR 耐力 · 【大地与我们的ensemble】', type: 'sta', lb: 4,
        aliases: ['万籁', '根万籁', '耐万籁', '万籁争鸣', 'sounds of earth'],
        img: 'assets/asset_21_932d5360a7cd.webp',
        events: [
          { name: '你是tempo giusto的andante', type: '连续事件', options: ['选 1：耐力+10 / 直线巧者 Lv+2（3段→疾风一文字）', '选 2：毅力+10 / 直线回复 Lv+2（3段→好转一息）'] },
          { name: '从quindicesima到loco……但是……', type: '连续事件', options: ['选 1：体力+10 / 耐力+10 / 毅力+10 / 正向思考（继续）', '选 2：体力+25 / 技能Pt+25（中断连锁）'] },
          { name: '总有一天达成grandioso的session', type: '连续事件', options: ['无分支：体力+15 / 疾风一文字或好转一息 Lv+2'] },
          { name: '突发合奏', type: '随机事件', options: ['选 1：干劲+1 / 速度+10 / 羁绊+5', '选 2：耐力+15 / 羁绊+5'] },
          { name: '将con fuoco的「爱」献给你', type: '随机事件', options: ['选 1：耐力+10 / 毅力+5 / 羁绊+5', '选 2：锁定 Lv+1 / 羁绊+5'] }
        ]
      },
      {
        id: '30157', name: '曼城茶座', title: 'SSR 智力 · 【与你共赏的泡沫】', type: 'wis', lb: 4,
        aliases: ['智茶座', '茶座', '咖啡', '曼城茶座', 'manhattan cafe'],
        img: 'assets/asset_22_f11fcd91dfd4.webp',
        events: [
          { name: '没入寂静', type: '连续事件', options: ['选 1：体力+10 / 耐力+5 / 智力+5（继续连锁）', '选 2：技能Pt+25 / 竖起尾巴 Lv+2（中断连锁）'] },
          { name: '温暖的呼唤声', type: '连续事件', options: ['选 1：体力+15 / 居中弯道○ Lv+1（继续连锁）', '选 2：智力+30 / 技能Pt+15（中断连锁）'] },
          { name: '水面的另一边', type: '连续事件', options: ['选 1：耐力+20 / 智力+10 / 浑然忘我 Lv+2', '选 2：耐力+10 / 智力+20 / 冷却 Lv+2'] },
          { name: '夜晚独跑', type: '随机事件', options: ['选 1：耐力+10 / 羁绊+5', '选 2：体力+10 / 耐力+5 / 羁绊+5'] },
          { name: '偏好宁静', type: '随机事件', options: ['选 1：耐力+5 / 技能Pt+15 / 羁绊+5', '选 2：非主要距离○ Lv+1 / 羁绊+5'] }
        ]
      },
      {
        id: '30187', name: '黄金巨匠', title: 'SSR 根性 · 【唯有君临】', type: 'gut', lb: 4,
        aliases: ['根巨匠', '巨匠', '黄金巨匠', 'orfevre'],
        img: 'assets/asset_23_ea3ac9870e90.webp',
        events: [
          { name: '王的气质', type: '连续事件', options: ['选 1：干劲+1 / 全属性+3 / 羁绊+10', '选 2：体力+15 / 技能Pt+10 / 羁绊+5'] },
          { name: '王的命令', type: '连续事件', options: ['选 1：毅力+20 / 快速 Lv+1（继续连锁）', '选 2：全属性+3 / 神速 Lv+1（中断连锁）'] },
          { name: '王的天资', type: '连续事件', options: ['无分支：全属性+5~7 / 技能Pt+10~15 / 神速 Lv+2~3'] },
          { name: '王的赞扬', type: '随机事件', options: ['选 1：速度+20 / 羁绊+5', '选 2：耐力+20 / 羁绊+5'] },
          { name: '王的霸道', type: '随机事件', options: ['选 1：体力+30 / 羁绊+5', '选 2：破格 Lv+1 / 羁绊+5'] }
        ]
      },
      {
        id: '30172', name: '目白麦昆', title: 'SSR 智力 · 【轰出去吧——！！？】', type: 'wis', lb: 4,
        aliases: ['智麦昆', '麦昆', '目白麦昆', 'mcqueen'],
        img: 'assets/asset_24_b23b46982f2a.webp',
        events: [
          { name: '直球，完投的勇气', type: '连续事件', options: ['无分支：体力+10~15 / 干劲+1 / 羁绊+5~15'] },
          { name: '享受棒球！', type: '连续事件', options: ['无分支：体力+10 / 智力+10 / 阪神赛场○ Lv+2 / 迈向胜利 Lv+2'] },
          { name: '将声援寄托在白球上', type: '连续事件', options: ['选 1：智力+20~30 / 轰出去吧！Lv+1~3', '选 2：体力+5~15 / 速度+15~30 / 技能Pt+10~30'] },
          { name: '为了维持体重', type: '随机事件', options: ['选 1：体力-10 / 耐力+15 / 羁绊+5', '选 2：体力上限+4 / 耐力+5 / 羁绊+5'] },
          { name: '为了达到巅峰', type: '随机事件', options: ['选 1：耐力+5 / 毅力+5 / 羁绊+5', '选 2：先锋 Lv+1 / 羁绊+5'] }
        ]
      },
      {
        id: '30010', name: '美妙姿势', title: 'SSR 智力 · 【满溢的感谢之情】', type: 'wis', lb: 4,
        aliases: ['智美妙', '美妙', '美妙姿势', 'fine motion'],
        img: 'assets/asset_25_0e93094056af.webp',
        events: [
          { name: '很棒的♪练习好日子', type: '连续事件', options: ['选 1：智力+5 / 技能Pt+20 / 羁绊+5', '选 2：速度+10 / 耐力+5', '选 3：获得「擅长练习○」 / 羁绊+5'] },
          { name: '很棒的♪演唱会好日子', type: '连续事件', options: ['无分支：体力+10 / 技能Pt+10'] },
          { name: '很棒的♪竞赛好日子', type: '连续事件', options: ['无分支：体力-10 / 毅力+5 / 智力+5~10 / 速度之星 Lv+1~3'] },
          { name: '心跳加速运动鞋', type: '随机事件', options: ['选 1：速度+5 / 技能Pt+10 / 羁绊+5', '选 2：体力-10 / 耐力+5 / 技能Pt+20 / 羁绊+5'] },
          { name: '回忆的三叶草', type: '随机事件', options: ['选 1：弯道巧者○ Lv+1 / 羁绊+5', '选 2：毅力+15 / 羁绊+5'] }
        ]
      },
      {
        id: '30016', name: '超级小海湾', title: 'SSR 耐力 · 【一粒的安适感】', type: 'sta', lb: 4,
        aliases: ['耐小海湾', '小海湾', '小溪', '超级小海湾', 'super creek'],
        img: 'assets/asset_26_2784fcb150f1.webp',
        events: [
          { name: '刚煮好的满满一锅', type: '连续事件', options: ['无分支：体力+10 / 耐力+5'] },
          { name: '煮出浓稠温润好滋味', type: '连续事件', options: ['无分支：耐力+5 / 力量+5'] },
          { name: '吃不够欢迎再吃，乖孩子们！', type: '连续事件', options: ['无分支：耐力+10 / 力量+5 / 圆弧的艺术家 Lv+1'] },
          { name: '要帮忙请交给我♪', type: '随机事件', options: ['选 1：体力+15 / 羁绊+5', '选 2：耐力+10 / 羁绊+5'] },
          { name: '要体贴请交给我♪', type: '随机事件', options: ['选 1：深呼吸 Lv+1 / 羁绊+5', '选 2：体力+10 / 耐力+5 / 羁绊+5'] }
        ]
      },
      {
        id: '30028', name: '北部玄驹', title: 'SSR 速度 · 【被逼近的热情推着】', type: 'spd', lb: 4,
        aliases: ['速北黑', '北黑', '北部玄驹', 'kitasan'],
        img: 'assets/asset_27_e9ef174249cb.webp',
        events: [
          { name: '追逐闪耀的身影', type: '连续事件', options: ['无分支：干劲+1 / 速力智+2 / 羁绊+5'] },
          { name: '好心终会有好报', type: '连续事件', options: ['选 1：体力+10 / 干劲+1 / 羁绊+5', '选 2：速度+5~10 / 直线巧者 Lv+1~3 / 羁绊+5'] },
          { name: '两人共渡的光荣之道', type: '连续事件', options: ['无分支：速度+5~10 / 力量+5~10 / 弧线专家 Lv+1~3'] },
          { name: '啊啊，友情', type: '随机事件', options: ['选 1：干劲+1 / 力量+5 / 羁绊+5', '选 2：体力+10 / 羁绊+5'] },
          { name: '啊啊，故乡', type: '随机事件', options: ['选 1：速度+5 / 力量+10 / 羁绊+5', '选 2：获得「擅长练习○」 / 羁绊+5'] }
        ]
      },
      {
        id: '30146', name: '小栗帽', title: 'SSR 智力 · 【奔跑吧，奔跑啊，奔跑吧！！】', type: 'wis', lb: 4,
        aliases: ['小栗帽', '力小栗帽', '智小栗帽', 'oguri'],
        img: 'assets/asset_28_86e65992b8a8.webp',
        events: [
          { name: '想要听到那句谢谢', type: '连续事件', options: ['无分支：技能Pt+30 / 羁绊+5'] },
          { name: '想化作喜悦的笑容', type: '连续事件', options: ['选 1：体力+10~30 / 速度+10 / 777 Lv+1', '选 2：速度+7 / 智力+7 / 技能Pt+20 / 羁绊+5'] },
          { name: '想与大家一同展露笑容', type: '连续事件', options: ['无分支：速度+7~10 / 智力+7~10 / 乘胜追击 Lv+1~3'] },
          { name: '该如何回答才好……', type: '随机事件', options: ['选 1：体力+5 / 力量+5', '选 2：体力-10 / 毅力+15'] },
          { name: '人群真是辛苦啊……', type: '随机事件', options: ['选 1：力量+5 / 技能Pt+15', '选 2：中山竞马场○ Lv+1'] }
        ]
      }
    ];

    // UmaDNA 风格相性关系组（基于适性/世代/羁绊计算基础两两与三元相性）
    const UMA_RELATION_GROUPS = [
      { id: 'turf', pts: 6, members: ['kitasan','oguri','duramente','condor','cafe','teio','mcqueen','spe','suzuka','golshi'] },
      { id: 'mid', pts: 7, members: ['kitasan','oguri','duramente','condor','teio','mcqueen','spe','suzuka','golshi'] },
      { id: 'long', pts: 7, members: ['kitasan','cafe','mcqueen','spe','golshi'] },
      { id: 'mile', pts: 6, members: ['oguri','condor','suzuka'] },
      { id: 'pace', pts: 6, members: ['oguri','condor','teio','mcqueen','spe'] },
      { id: 'front', pts: 6, members: ['kitasan','suzuka','mcqueen'] },
      { id: 'late', pts: 6, members: ['oguri','duramente','condor','cafe','spe'] },
      { id: 'end', pts: 6, members: ['duramente','golshi','cafe'] },
      { id: 'classic_gold', pts: 9, members: ['kitasan','duramente','teio','mcqueen','spe','golshi'] },
      { id: 'golden_gen', pts: 10, members: ['spe','suzuka','condor'] },
      { id: 'teio_mc', pts: 10, members: ['teio','mcqueen','kitasan','golshi'] },
      { id: 'stayers', pts: 8, members: ['kitasan','mcqueen','cafe','golshi','spe'] }
    ];

    function calcPairAffinity(idA, idB) {
      if (!idA || !idB || idA === idB) return 0;
      let sum = 0;
      for (const g of UMA_RELATION_GROUPS) {
        if (g.members.includes(idA) && g.members.includes(idB)) sum += g.pts;
      }
      return sum;
    }

    function calcTripleAffinity(uId, pId, gpId) {
      if (!uId || !pId || !gpId || uId === pId || uId === gpId || pId === gpId) return 0;
      let sum = 0;
      for (const g of UMA_RELATION_GROUPS) {
        if (g.members.includes(uId) && g.members.includes(pId) && g.members.includes(gpId)) sum += g.pts;
      }
      return sum;
    }

    function computeAffinityDetail(prof) {
      if (!prof || !Array.isArray(prof.parents) || prof.parents.length < 2) {
        return {
          configured: false,
          uId: prof?.umaId || '',
          p1Id: '', p2Id: '', g1a: '', g1b: '', g2a: '', g2b: '',
          u_p1: 0, u_p2: 0, p1_p2: 0, tri1a: 0, tri1b: 0, tri2a: 0, tri2b: 0,
          baseTotal: 0, gpTotal: 0, g1WinsP1: 0, g1WinsP2: 0, g1WinsCross: 0, totalG1Wins: 0, saddlePts: 0,
          total: 0, grade: '—',
          badgeCls: 'bg-slate-100 text-slate-500 border-slate-200',
          warnings: []
        };
      }
      const uId = prof.umaId;
      const p1 = prof.parents[0] || {};
      const p2 = prof.parents[1] || {};
      const p1Id = p1.umaId || '';
      const p2Id = p2.umaId || '';
      const g1a = p1.gp1Id || '';
      const g1b = p1.gp2Id || '';
      const g2a = p2.gp1Id || '';
      const g2b = p2.gp2Id || '';

      const u_p1 = calcPairAffinity(uId, p1Id);
      const u_p2 = calcPairAffinity(uId, p2Id);
      const p1_p2 = calcPairAffinity(p1Id, p2Id);
      const tri1a = calcTripleAffinity(uId, p1Id, g1a);
      const tri1b = calcTripleAffinity(uId, p1Id, g1b);
      const tri2a = calcTripleAffinity(uId, p2Id, g2a);
      const tri2b = calcTripleAffinity(uId, p2Id, g2b);

      const g1WinsP1 = Number(p1.sharedG1 ?? 6);
      const g1WinsP2 = Number(p2.sharedG1 ?? 6);
      const g1WinsCross = Number(prof.parentCrossG1 ?? 6);
      const totalG1Wins = g1WinsP1 + g1WinsP2 + g1WinsCross;
      const saddlePts = totalG1Wins * 3; // 胜鞍重胜加成：每场共同 G1 +3 pt

      const baseTotal = u_p1 + u_p2 + p1_p2;
      const gpTotal = tri1a + tri1b + tri2a + tri2b;
      const total = baseTotal + gpTotal + saddlePts;

      let grade = '△';
      let badgeCls = 'bg-slate-100 hover:bg-slate-200 text-slate-600 border-slate-300';
      if (total >= 151) {
        grade = '◎';
        badgeCls = 'bg-rose-50 hover:bg-rose-100 text-rose-600 border-rose-200';
      } else if (total >= 51) {
        grade = '○';
        badgeCls = 'bg-amber-50 hover:bg-amber-100 text-amber-700 border-amber-200';
      }

      const warnings = [];
      if (uId === p1Id || uId === p2Id) warnings.push('亲代与育成马娘同名（该项基础相性为 0）');
      if (p1Id === p2Id) warnings.push('双亲种马同名（双亲互配相性为 0）');

      return {
        configured: true,
        uId, p1Id, p2Id, g1a, g1b, g2a, g2b,
        u_p1, u_p2, p1_p2, tri1a, tri1b, tri2a, tri2b,
        baseTotal, gpTotal, g1WinsP1, g1WinsP2, g1WinsCross, totalG1Wins, saddlePts,
        total, grade, badgeCls, warnings
      };
    }

    const PRESET_PARENTS = [];

    function buildEmptyDeckCards() {
      return [0, 1, 2, 3, 4, 5].map(idx => ({
        cardId: '',
        lb: 4,
        lv: 50,
        borrowed: idx === 5
      }));
    }

    function buildDefaultDeckPresets() {
      const presets = {};
      for (let i = 1; i <= 10; i++) {
        presets[i] = { name: `卡组 ${i}`, cards: buildEmptyDeckCards() };
      }
      return presets;
    }

    function defaultProfile(overrides = {}) {
      return {
        id: overrides.id || 'prof_' + Date.now() + '_' + Math.random().toString(36).slice(2, 6),
        name: overrides.name || '北部玄驹 · 国服 U.A.F. 常规冲分',
        umaId: 'kitasan',
        apt: { ...PRESET_UMAS[0].apt },
        activeDeckSlot: 1,
        deckPresets: buildDefaultDeckPresets(),
        cardEventChoices: {
          '30188': { '射穿的是……': 1, '在你心中点亮一盏灯': 1 },
          '30161': { 'Bon appétit♪法国菜！': 1, '飞向世界': 1 }
        },
        parentCrossG1: 0,
        customCardEvents: {},
        parents: [],
        run: {
          maxTurns: 78,
          loopCount: 1,
          autoSettle: true,
          saveScreenshots: false,
          runName: '',
          initDeck: true,
          initApt: true
        },
        strategy: {
          eventDefaultPolicy: 'smart',
          fanEnabled: true,
          g1Thresh: 100,
          fallbackThresh: 70,
          lastTurnMust: true,
          lastTurnWindow: 1,
          skipOp: true,
          hiddenPriority: true,
          minApt: 'C',
          customRaces: [],
          forcedRaces: {},
          consultMargin: 20,
          samples: 1,
          skillPtMode: 'record_only',
          alarmLimit: 2,
          tpRefill: 'none',
          tpJewelCap: 3,
          friendCapTrain: true,
          autoBlockers: true,
          stopAtEnd: false
        },
        advanced: {
          homeThresh: 0.85,
          raceThresh: 0.72,
          buffThresh: 0.65,
          multiScaleOcr: true,
          statGuard: true,
          eventPolicy: 'first',
          unknownAction: 'stop_save',
          maxFailRate: 20,
          connectTimeout: 60,
          skipRaceAnim: true,
          autoInfirmary: false,
          saveShots: true,
          autoZip: true,
          autoVerify: true,
          customParams: [
            { key: 'uaf_rankGainIncreased', value: 'true' }
          ]
        },
        ...overrides
      };
    }

    function createInitialState() {
      const p1 = defaultProfile({
        id: 'prof_kitasan_main',
        name: '北部玄驹 · 国服 U.A.F. 常规冲分'
      });
      const p2 = defaultProfile({
        id: 'prof_smoke_test',
        name: '开局快速冒烟测试',
        run: { maxTurns: 1, loopCount: 1, runName: 'smoke_test', initDeck: true, initApt: true }
      });
      return {
        activeTab: 'overview',
        activeProfileId: p1.id,
        customUmas: [],
        customCards: [],
        profiles: [p1, p2],
        env: {
          server: 'cn',
          scenario: 'uaf',
          device: '127.0.0.1:16384',
          resolution: '720×1280'
        },
        ai: {
          engine: 'custom',
          maxDepth: 16,
          radicalFactor: 3,
          searchSingleMax: 5000,
          weights: {
            statScales: [1.0, 1.0, 1.0, 1.0, 1.0],
            statTargets: [0, 0, 0, 0, 0],
            statTargetPenalty: 2.0,
            skillScoreScale: 1.0,
            ptScoreRateOverride: 0,
            uafAllWinBonus: 600,
            uafWinPerColorBonus: 120
          }
        }
      };
    }

    let state = loadState();

    function loadState() {
      try {
        const raw = localStorage.getItem(STORAGE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw);
          if (parsed && Array.isArray(parsed.profiles) && parsed.profiles.length > 0) {
            if (!parsed._parentsClearedV1) {
              parsed.profiles.forEach(p => {
                p.parents = [];
                p.parentCrossG1 = 0;
                if (p.run && p.run.autoSettle === undefined) p.run.autoSettle = true;
                if (p.strategy && !p.strategy.eventDefaultPolicy) p.strategy.eventDefaultPolicy = 'smart';
              });
              parsed._parentsClearedV1 = true;
            }
            if (!parsed._cardIdFixV2) {
              const idRemap = { '1014': '30161', '30160': '30157' };
              parsed.profiles.forEach(p => {
                if (p.cardEventChoices && typeof p.cardEventChoices === 'object') {
                  Object.entries(idRemap).forEach(([oldId, newId]) => {
                    if (p.cardEventChoices[oldId]) {
                      p.cardEventChoices[newId] = Object.assign({}, p.cardEventChoices[oldId], p.cardEventChoices[newId] || {});
                      delete p.cardEventChoices[oldId];
                    }
                  });
                }
                if (p.deckPresets && typeof p.deckPresets === 'object') {
                  Object.values(p.deckPresets).forEach(preset => {
                    if (preset && Array.isArray(preset.cards)) {
                      preset.cards.forEach(c => {
                        if (c && idRemap[String(c.cardId)]) c.cardId = idRemap[String(c.cardId)];
                      });
                    }
                  });
                }
              });
              parsed._cardIdFixV2 = true;
            }
            if (!parsed._deckCleanupV3) {
              parsed.profiles = parsed.profiles.filter(p => p && p.id !== 'prof_smoke_test');
              if (!parsed.profiles.length) parsed.profiles = [defaultProfile({ id: 'prof_kitasan_main' })];
              parsed.profiles.forEach(p => {
                p.deckPresets = buildDefaultDeckPresets();
              });
              parsed._deckCleanupV3 = true;
            }
            return parsed;
          }
        }
      } catch (e) {}
      const init = createInitialState();
      init._parentsClearedV1 = true;
      init._cardIdFixV2 = true;
      init._deckCleanupV3 = true;
      return init;
    }

    const undoStack = [];
    let isRestoringUndo = false;
    let lastSavedSnapshot = null;

    function updateAutoSaveBadge() {
      const txt = document.getElementById('autoSaveText');
      if (txt) {
        const now = new Date();
        const pad = n => String(n).padStart(2, '0');
        txt.textContent = `已自动保存 ${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
      }
      const undoBtn = document.getElementById('btnUndoEdit');
      if (undoBtn) undoBtn.disabled = undoStack.length === 0;
    }

    function saveState(skipUndo = false) {
      try {
        const nextStr = JSON.stringify(state);
        if (!skipUndo && !isRestoringUndo && lastSavedSnapshot && lastSavedSnapshot !== nextStr) {
          undoStack.push(lastSavedSnapshot);
          if (undoStack.length > 15) undoStack.shift();
        }
        lastSavedSnapshot = nextStr;
        localStorage.setItem(STORAGE_KEY, nextStr);
        updateAutoSaveBadge();
      } catch (e) {}
    }

    function getAllUmas() { return [...PRESET_UMAS, ...(state.customUmas || [])]; }
    function getAllCards() { return [...PRESET_CARDS, ...(state.customCards || [])]; }
    function getActiveProfile() { return state.profiles.find(p => p.id === state.activeProfileId) || state.profiles[0]; }
    function getUmaById(id) { return getAllUmas().find(u => String(u.id) === String(id)) || PRESET_UMAS[0] || { id: '', name: '未选择', stars: 3, img: '', apt: { turf: 'A', dirt: 'G', short: 'G', mile: 'C', mid: 'A', long: 'A', front: 'A', pace: 'A', late: 'E', end: 'G' } }; }
    function getCardById(id) {
      if (!id) return null;
      return getAllCards().find(c => String(c.id) === String(id)) || null;
    }

    function getCurrentDeckPreset(prof) {
      if (!prof.deckPresets) prof.deckPresets = buildDefaultDeckPresets();
      const slot = prof.activeDeckSlot || 1;
      if (!prof.deckPresets[slot]) {
        prof.deckPresets[slot] = buildDefaultDeckPresets()[1];
      }
      return prof.deckPresets[slot];
    }

    function getCardEventsFor(prof, card) {
      const base = card.events || defaultCardEvents(card.type);
      const extras = (prof.customCardEvents && prof.customCardEvents[card.id]) || [];
      return [...base, ...extras];
    }

    function getEventChoice(prof, cardId, eventName) {
      return (prof.cardEventChoices && prof.cardEventChoices[cardId] && prof.cardEventChoices[cardId][eventName]) || 0;
    }

    function setEventChoice(prof, cardId, eventName, choiceVal) {
      prof.cardEventChoices = prof.cardEventChoices || {};
      prof.cardEventChoices[cardId] = prof.cardEventChoices[cardId] || {};
      if (choiceVal === 0) delete prof.cardEventChoices[cardId][eventName];
      else prof.cardEventChoices[cardId][eventName] = choiceVal;
    }

    function countConfiguredEvents(prof, cardId) {
      const map = (prof.cardEventChoices && prof.cardEventChoices[cardId]) || {};
      return Object.keys(map).length;
    }

    // ================= Toast & 复制 =================
    let toastTimer = null;
    function showToast(msg) {
      const el = document.getElementById('toast');
      document.getElementById('toastText').textContent = msg;
      el.classList.remove('opacity-0');
      el.classList.add('opacity-100');
      if (toastTimer) clearTimeout(toastTimer);
      toastTimer = setTimeout(() => {
        el.classList.remove('opacity-100');
        el.classList.add('opacity-0');
      }, 2200);
    }

    function copyText(text, label = '已复制到剪贴板') {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(() => showToast(label)).catch(() => fallbackCopy(text, label));
      } else {
        fallbackCopy(text, label);
      }
    }

    function fallbackCopy(text, label) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); showToast(label); } catch (e) { showToast('复制失败，请手动复制'); }
      document.body.removeChild(ta);
    }

    // ================= Modal 管理 =================
    function openModal(title, htmlContent) {
      document.getElementById('modalTitle').textContent = title;
      document.getElementById('modalBody').innerHTML = htmlContent;
      const bd = document.getElementById('modalBackdrop');
      bd.classList.remove('hidden');
      bd.classList.add('flex');
      window.lucide && lucide.createIcons();
    }

    function closeModal() {
      const bd = document.getElementById('modalBackdrop');
      bd.classList.add('hidden');
      bd.classList.remove('flex');
    }

    document.getElementById('modalCloseBtn').addEventListener('click', closeModal);
    document.getElementById('modalBackdrop').addEventListener('click', (e) => {
      if (e.target.id === 'modalBackdrop') closeModal();
    });

    // ================= CLI 命令拼装（兼容 Windows PowerShell 5.1） =================
    function buildStartCommand(prof) {
      const py = 'python';
      const sc = (state.env && state.env.scenario) || 'uaf';
      const parts = [];
      if (prof.run.initDeck) parts.push(`${py} tools/read_deck.py --scenario ${sc}`);
      if (prof.run.initApt) parts.push(`${py} tools/read_aptitude.py`);
      const maxTurns = Number(document.getElementById('inputMaxTurns')?.value) || prof.run.maxTurns || 78;
      let loopCmd = `${py} tools/auto_loop.py --scenario ${sc} --max ${maxTurns} --deck ${prof.activeDeckSlot || 1}`;
      if (document.getElementById('chkAutoStart')?.checked) {
        loopCmd += ' --auto-start';
      }
      if (prof.run.runName && prof.run.runName.trim()) {
        loopCmd += ` --run-name ${prof.run.runName.trim()}`;
      }
      parts.push(loopCmd);
      return parts.join('; ');
    }

    // ================= 渲染主逻辑 =================
    function renderAll() {
      const prof = getActiveProfile();
      renderHeaderAndSidebar(prof);
      renderOverview(prof);
      renderStrategy(prof);
      renderRaceScheduler(prof);
      renderAdvanced(prof);
      renderTools();
      if (typeof renderAiPanel === 'function') renderAiPanel();
      switchTab(state.activeTab, false);
      window.lucide && lucide.createIcons();
    }

    function renderHeaderAndSidebar(prof) {
      document.getElementById('headerServerSelect').value = state.env.server || 'cn';
      document.getElementById('sidebarServerLabel').textContent =
        state.env.server === 'tw' ? '台服（测试环境）' : '国服（主目标）';
      document.getElementById('sidebarDeckSlot').textContent = `卡组 ${prof.activeDeckSlot || 1}`;

      const sel = document.getElementById('profileSelect');
      sel.innerHTML = state.profiles.map(p =>
        `<option value="${p.id}" ${p.id === prof.id ? 'selected' : ''}>${escapeHtml(p.name)}</option>`
      ).join('');

      document.getElementById('profileCountBadge').textContent = state.profiles.length;
      const list = document.getElementById('sidebarProfileList');
      list.innerHTML = state.profiles.map(p => {
        const uma = getUmaById(p.umaId);
        const active = p.id === prof.id;
        return `
          <button data-pick-profile="${p.id}" class="w-full text-left px-2 py-1.5 rounded-lg text-xs transition flex items-center gap-2 ${active ? 'bg-emerald-50 text-emerald-800 font-semibold border border-emerald-200' : 'text-slate-600 hover:bg-slate-50 border border-transparent'}">
            <img src="${uma.img}" alt="${escapeHtml(uma.name)}" class="w-6 h-6 rounded-md object-contain bg-white shrink-0 border border-slate-200" />
            <span class="truncate flex-1">${escapeHtml(p.name)}</span>
          </button>
        `;
      }).join('');

      list.querySelectorAll('[data-pick-profile]').forEach(btn => {
        btn.addEventListener('click', () => {
          state.activeProfileId = btn.dataset.pickProfile;
          saveState();
          renderAll();
          showToast('已切换配置方案');
        });
      });

      document.getElementById('sidebarDevice').textContent = state.env.device;
      document.getElementById('sidebarSkillPtRule').textContent =
        prof.strategy.skillPtMode === 'record_only' ? '技能 Pt：只记录不花'
        : prof.strategy.skillPtMode === 'manual_pause' ? '技能 Pt：大会前暂停'
        : '技能 Pt：终局自动学习';
    }

    function renderOverview(prof) {
      const uma = getUmaById(prof.umaId);
      const deckPreset = getCurrentDeckPreset(prof);
      const deckCards = deckPreset.cards;

      document.getElementById('overviewProfileName').textContent = prof.name;
      const tpVal = (prof.strategy && prof.strategy.tpRefill) || 'none';
      const tpCap = (prof.strategy && prof.strategy.tpJewelCap) || 3;
      const tpLabels = { none: '不自动回复', bottle: '仅体力药', jewel: `体力药+萝卜(上限${tpCap}次)` };
      document.getElementById('overviewTpBadge').textContent = `回复TP：${tpLabels[tpVal] || '不自动回复'}`;
      document.getElementById('overviewLoopBadge').textContent = `连续 ${prof.run.loopCount || 1} 局`;
      document.getElementById('overviewQuickSummary').textContent =
        `当前卡组 ${prof.activeDeckSlot || 1} · 粉丝策略：${prof.strategy.fanEnabled ? `G1 ≤ ${prof.strategy.g1Thresh} / 兜底 ≤ ${prof.strategy.fallbackThresh}` : '关闭'} · 商量门槛 ${prof.strategy.consultMargin} 分 · 事件：${(prof.strategy.eventDefaultPolicy || 'smart') === 'smart' ? '智能最优' : prof.strategy.eventDefaultPolicy === 'manual_pause' ? '遇未配置暂停' : '一律选1'}`;

      document.getElementById('inputLoopCount').value = prof.run.loopCount || 1;
      document.getElementById('strTpRefill').value = tpVal;
      document.getElementById('inputRunName').value = prof.run.runName || '';
      document.getElementById('chkInitDeck').checked = !!prof.run.initDeck;
      document.getElementById('chkInitApt').checked = !!prof.run.initApt;
      const chkAutoSettle = document.getElementById('chkAutoSettle');
      if (chkAutoSettle) chkAutoSettle.checked = prof.run.autoSettle !== false;
      const chkSaveShots = document.getElementById('chkSaveScreenshots');
      if (chkSaveShots) chkSaveShots.checked = Boolean(prof.run.saveScreenshots);
      if (typeof syncTpJewelCapBadge === 'function') syncTpJewelCapBadge();

      // 马娘头像与信息
      document.getElementById('umaAvatarImg').src = uma.img;
      document.getElementById('umaAvatarImg').alt = uma.name;
      document.getElementById('umaName').textContent = uma.name;
      document.getElementById('umaStars').textContent = '★'.repeat(uma.stars || 3);
      document.getElementById('umaSubtitle').textContent = `${uma.en || 'Custom Trainee'} · 隐藏事件 ${uma.hiddenRaces.length} 场`;
      document.getElementById('umaBonusTags').innerHTML = (uma.bonuses || []).map(b =>
        `<span class="text-[11px] font-medium px-2 py-0.5 rounded-md bg-white border border-slate-200 text-slate-700">${escapeHtml(b)}</span>`
      ).join('');

      // 资质矩阵
      const aptGroups = [
        { title: '场地', items: [['turf', '草地'], ['dirt', '泥地']] },
        { title: '距离', items: [['short', '短'], ['mile', '英'], ['mid', '中'], ['long', '长']] },
        { title: '脚质', items: [['front', '领跑'], ['pace', '前列'], ['late', '居中'], ['end', '后追']] }
      ];
      const aptEl = document.getElementById('aptitudeGrid');
      aptEl.innerHTML = aptGroups.map(g => `
        <div class="flex items-center gap-2 text-xs">
          <span class="w-8 text-slate-400 font-medium shrink-0">${g.title}</span>
          <div class="flex flex-wrap gap-1.5 flex-1">
            ${g.items.map(([key, lbl]) => {
              const val = prof.apt[key] || 'G';
              return `
                <button data-apt-key="${key}" title="点击切换资质等级" class="inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[11px] font-semibold transition hover:opacity-85 apt-${val}">
                  <span class="opacity-75 font-normal">${lbl}</span>
                  <span>${val}</span>
                </button>
              `;
            }).join('')}
          </div>
        </div>
      `).join('');

      aptEl.querySelectorAll('[data-apt-key]').forEach(btn => {
        btn.addEventListener('click', () => {
          const k = btn.dataset.aptKey;
          const idx = APT_LEVELS.indexOf(prof.apt[k] || 'G');
          prof.apt[k] = APT_LEVELS[(idx + 1) % APT_LEVELS.length];
          saveState();
          renderOverview(prof);
        });
      });

      document.getElementById('hiddenEventCount').textContent = `${uma.hiddenRaces.length} 场`;
      document.getElementById('umaHiddenRaces').innerHTML = uma.hiddenRaces.length
        ? uma.hiddenRaces.map(r => `<span class="text-[11px] px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-medium">${escapeHtml(r)}</span>`).join('')
        : '<span class="text-xs text-slate-400">暂无隐藏事件记录</span>';

      // 实时计算并渲染种马与相性区（清空态显示简洁占位提示）
      const aff = computeAffinityDetail(prof);
      const affEl = document.getElementById('affinityBadge');
      affEl.className = `inline-flex items-center gap-1 text-[11px] font-bold px-2.5 py-0.5 rounded-full border transition cursor-pointer ${aff.badgeCls}`;
      affEl.innerHTML = aff.configured
        ? `<span>相性 <span class="font-mono">${aff.total}</span> · ${aff.grade}</span><span class="text-[10px] opacity-75">(明细)</span>`
        : `<span>未配置</span>`;

      const parentGrid = document.getElementById('parentSlotsGrid');
      const parentsList = Array.isArray(prof.parents) ? prof.parents : [];
      if (!parentsList.length) {
        parentGrid.innerHTML = `
          <div class="md:col-span-2 p-6 rounded-xl border-2 border-dashed border-slate-200 bg-slate-50/70 text-center space-y-1.5">
            <div class="text-xs font-bold text-slate-600">种马数据已清空（选种马模块暂缓）</div>
            <p class="text-[11px] text-slate-400">当前自动开局在「选择继承马娘」页面会直接沿用游戏里已选好的默认种马，不影响首页开局与策略事件运行。</p>
          </div>
        `;
        document.getElementById('factorTotalBar').innerHTML = '<span class="text-[11px] text-slate-400">暂未配置</span>';
        const whiteBarEmpty = document.getElementById('whiteFactorTotalBar');
        if (whiteBarEmpty) whiteBarEmpty.innerHTML = '<span class="text-[11px] text-slate-400">暂未配置</span>';
      } else {
        parentGrid.innerHTML = parentsList.map((p, idx) => `
          <div data-parent-idx="${idx}" class="slot-card cursor-pointer p-3.5 rounded-xl border ${p.borrowed ? 'bg-amber-50/40 border-amber-300 border-dashed' : 'bg-white border-slate-200'} flex flex-col justify-between gap-3">
            <div class="flex items-center gap-3">
              <img src="${p.img || ''}" alt="${escapeHtml(p.name)}" class="w-14 h-[60px] rounded-xl object-contain bg-white border ${p.borrowed ? 'border-amber-300' : 'border-indigo-100'} shrink-0 shadow-sm" />
              <div class="min-w-0 flex-1">
                <div class="flex items-center justify-between gap-1">
                  <span class="text-[11px] font-bold px-1.5 py-0.5 rounded ${p.borrowed ? 'bg-amber-100 text-amber-800' : 'bg-indigo-50 text-indigo-700'}">${p.borrowed ? '好友借用' : `自有种马 ${idx + 1}`}</span>
                  <i data-lucide="edit-3" class="w-3.5 h-3.5 text-slate-400"></i>
                </div>
                <div class="text-sm font-bold text-slate-900 mt-1 truncate">${escapeHtml(p.name)}</div>
              </div>
            </div>
            <div class="space-y-1.5 text-xs">
              <div class="flex items-center gap-1.5">
                <span class="px-2 py-0.5 rounded-md bg-blue-50 text-blue-700 border border-blue-200 font-semibold">${escapeHtml(p.blue.stat)} ★${p.blue.stars}</span>
                <span class="px-2 py-0.5 rounded-md bg-rose-50 text-rose-700 border border-rose-200 font-semibold">${escapeHtml(p.red.label)} ★${p.red.stars}</span>
              </div>
              <div class="flex flex-wrap gap-1 pt-0.5">
                ${(p.white || []).map(w => `<span class="text-[11px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">${escapeHtml(w)}</span>`).join('')}
              </div>
            </div>
          </div>
        `).join('');
        parentGrid.querySelectorAll('[data-parent-idx]').forEach(card => {
          card.addEventListener('click', () => openParentModal(Number(card.dataset.parentIdx)));
        });
        const totals = {};
        const whiteMap = {};
        parentsList.forEach(p => {
          totals[p.blue.stat] = (totals[p.blue.stat] || 0) + Number(p.blue.stars || 0);
          (p.white || []).forEach(w => {
            const m = String(w).match(/^(.*?)\s*★\s*(\d+)$/);
            const wName = m ? m[1].trim() : String(w).trim();
            const wStars = m ? Number(m[2]) : 1;
            whiteMap[wName] = (whiteMap[wName] || 0) + wStars;
          });
        });
        document.getElementById('factorTotalBar').innerHTML = Object.entries(totals).map(([k, v]) =>
          `<span class="text-xs font-bold px-2.5 py-1 rounded-lg bg-blue-600 text-white">${escapeHtml(k)} ★${v}</span>`
        ).join('') + parentsList.map(p =>
          `<span class="text-xs font-semibold px-2 py-1 rounded-lg bg-rose-50 text-rose-700 border border-rose-200">${escapeHtml(p.red.label)} ★${p.red.stars}</span>`
        ).join('');
        const whiteBar = document.getElementById('whiteFactorTotalBar');
        if (whiteBar) {
          const whiteEntries = Object.entries(whiteMap).sort((a, b) => b[1] - a[1]);
          whiteBar.innerHTML = whiteEntries.length ? whiteEntries.map(([name, stars]) =>
            `<span class="text-[11px] font-medium px-2 py-0.5 rounded-md bg-white text-slate-700 border border-slate-200">${escapeHtml(name)} ★${stars}</span>`
          ).join('') : '<span class="text-[11px] text-slate-400">暂无白因子记录</span>';
        }
      }

      // 卡组选择 1-10 按钮条（显示编号 + 备注名）
      const slotBar = document.getElementById('deckSlotSelector');
      const curSlot = prof.activeDeckSlot || 1;
      slotBar.innerHTML = Array.from({ length: 10 }, (_, i) => i + 1).map(n => {
        const active = n === curSlot;
        const presetName = (prof.deckPresets && prof.deckPresets[n] && prof.deckPresets[n].name) || `卡组 ${n}`;
        const shortName = presetName.length > 6 ? presetName.slice(0, 6) + '…' : presetName;
        return `
          <button data-deck-slot="${n}" title="卡组 ${n}：${escapeHtml(presetName)}" class="px-2 py-1 rounded-lg text-[11px] font-bold transition inline-flex items-center gap-1 ${active ? 'bg-emerald-600 text-white shadow-sm' : 'bg-white hover:bg-emerald-50 text-slate-600 border border-slate-200'}">
            <span class="px-1 rounded ${active ? 'bg-white/25 text-white' : 'bg-slate-100 text-slate-700'}">${n}</span>
            <span class="max-w-[74px] truncate">${escapeHtml(shortName)}</span>
          </button>
        `;
      }).join('');

      slotBar.querySelectorAll('[data-deck-slot]').forEach(btn => {
        btn.addEventListener('click', () => {
          prof.activeDeckSlot = Number(btn.dataset.deckSlot);
          saveState();
          renderAll();
          showToast(`已切换至卡组 ${prof.activeDeckSlot}`);
        });
      });

      document.getElementById('deckSlotNameInput').value = deckPreset.name || '';

      // 6 张官方图鉴协助卡槽（附带单卡事件固定选项按钮）
      const typeCounts = {};
      const deckGrid = document.getElementById('deckSlotsGrid');
      const isCompactDeck = state.deckViewMode === 'compact';
      const btnCardsV = document.getElementById('btnDeckViewCards');
      const btnCompactV = document.getElementById('btnDeckViewCompact');
      if (btnCardsV && btnCompactV) {
        btnCardsV.className = `px-2 py-0.5 rounded-md font-semibold transition ${!isCompactDeck ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900'}`;
        btnCompactV.className = `px-2 py-0.5 rounded-md font-semibold transition ${isCompactDeck ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900'}`;
      }
      if (isCompactDeck) {
        deckGrid.className = 'grid grid-cols-1 md:grid-cols-2 gap-2';
        deckGrid.innerHTML = deckCards.map((slot, idx) => {
          const card = getCardById(slot.cardId);
          const isBorrow = idx === 5;
          if (!card) {
            return `
              <div data-deck-idx="${idx}" class="p-2.5 rounded-xl border border-dashed ${isBorrow ? 'border-amber-300 bg-amber-50/30' : 'border-slate-300 bg-slate-50/60'} flex items-center justify-between gap-2.5 hover:border-emerald-400 cursor-pointer transition">
                <div class="flex items-center gap-2.5 min-w-0 flex-1" data-pick-card-slot="${idx}">
                  <div class="w-9 h-12 rounded-md border border-dashed border-slate-300 bg-white flex items-center justify-center text-slate-400 text-lg font-bold shrink-0">＋</div>
                  <div class="min-w-0">
                    <div class="text-xs font-bold text-slate-600">${isBorrow ? '借用位（未选择）' : `卡槽 #${idx + 1}（空）`}</div>
                    <div class="text-[10px] text-slate-400 mt-0.5">点击从 362 张真卡图鉴中选择</div>
                  </div>
                </div>
              </div>
            `;
          }
          const t = CARD_TYPES[card.type] || CARD_TYPES.spd;
          typeCounts[t.label] = (typeCounts[t.label] || 0) + 1;
          const evCount = countConfiguredEvents(prof, card.id);
          const roleBadge = isBorrow
            ? '<span class="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-bold">借用协助卡</span>'
            : (card.type === 'frd' ? '<span class="px-1.5 py-0.5 rounded bg-pink-100 text-pink-700 text-[10px] font-bold">友人协助卡</span>' : `<span class="px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 text-[10px] font-bold">自带 #${idx + 1}</span>`);
          return `
            <div data-deck-idx="${idx}" class="p-2.5 rounded-xl border ${isBorrow ? 'border-amber-300 bg-amber-50/40' : 'border-slate-200 bg-white'} flex items-center justify-between gap-2.5 hover:border-emerald-300 transition">
              <div class="flex items-center gap-2.5 min-w-0 cursor-pointer flex-1" data-pick-card-slot="${idx}">
                <img src="${card.img}" alt="${escapeHtml(card.name)}" class="w-9 h-12 rounded-md object-cover border border-slate-200 shrink-0" />
                <div class="min-w-0">
                  <div class="flex items-center gap-1.5 flex-wrap">
                    <span class="text-[10px] font-bold px-1.5 py-0.5 rounded border ${t.cls}">${t.label}</span>
                    ${roleBadge}
                    <span class="text-xs font-extrabold text-slate-900 truncate">${escapeHtml(card.fullName || card.name)}</span>
                  </div>
                  <div class="text-[10px] text-slate-500 mt-0.5">${escapeHtml(card.rarity || 'SSR')} · #${escapeHtml(card.id)} · ${slot.lb === 4 ? '满破' : `${slot.lb}破`}</div>
                </div>
              </div>
              <div class="flex items-center gap-1 shrink-0">
                <button type="button" data-card-ev-btn="${card.id}" class="px-2 py-1 rounded-lg text-[10px] font-bold transition ${evCount > 0 ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-indigo-50'}">
                  ${evCount > 0 ? `已固定 ${evCount} 项` : '事件'}
                </button>
                <button type="button" data-clear-slot="${idx}" title="清空此槽" class="px-1.5 py-1 rounded-lg bg-slate-100 hover:bg-rose-100 text-slate-500 hover:text-rose-700 text-[10px] font-bold">×</button>
              </div>
            </div>
          `;
        }).join('');
      } else {
        deckGrid.className = 'grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-3.5';
        deckGrid.innerHTML = deckCards.map((slot, idx) => {
        const card = getCardById(slot.cardId);
        const isBorrow = idx === 5;
        if (!card) {
          return `
            <div data-deck-idx="${idx}" class="slot-card cursor-pointer rounded-xl overflow-hidden border-2 border-dashed bg-slate-50/60 flex flex-col justify-between ${isBorrow ? 'border-amber-400 bg-amber-50/30' : 'border-slate-300 hover:border-emerald-400'}">
              <div class="support-card-art flex flex-col items-center justify-center text-center p-3 gap-1.5" style="min-height:170px;">
                <span class="w-10 h-10 rounded-full bg-white border border-slate-200 text-slate-400 flex items-center justify-center text-xl font-bold shadow-sm">＋</span>
                <div class="text-xs font-bold text-slate-600">${isBorrow ? '借用位' : `第 ${idx + 1} 槽`}</div>
                <div class="text-[10px] text-slate-400">点击选择支援卡</div>
              </div>
            </div>
          `;
        }
        const t = CARD_TYPES[card.type] || CARD_TYPES.spd;
        typeCounts[t.label] = (typeCounts[t.label] || 0) + 1;
        const evCount = countConfiguredEvents(prof, card.id);
        return `
          <div data-deck-idx="${idx}" class="slot-card cursor-pointer rounded-xl overflow-hidden border-2 bg-white flex flex-col ${isBorrow ? 'border-amber-400 ring-2 ring-amber-200/80' : 'border-slate-200 hover:border-emerald-400'}">
            <div class="support-card-art">
              <img src="${card.img}" alt="${escapeHtml(card.name)}" class="w-full h-full object-cover object-top" />
              <div class="absolute top-1.5 left-1.5 right-1.5 flex items-center justify-between gap-1">
                <span class="text-[11px] font-bold px-2 py-0.5 rounded-md shadow-sm border ${t.cls}">${t.label}</span>
                <div class="flex items-center gap-1">
                  ${isBorrow
                    ? '<span class="text-[10px] font-bold px-1.5 py-0.5 rounded-md bg-amber-500 text-white shadow-sm">借用</span>'
                    : `<span class="text-[10px] font-bold px-1.5 py-0.5 rounded-md bg-slate-900/75 text-amber-300 backdrop-blur-sm">${slot.lb === 4 ? '满破' : `${slot.lb}破`}</span>`
                  }
                  <button type="button" data-clear-slot="${idx}" title="清空此槽" class="w-5 h-5 rounded-md bg-slate-900/70 hover:bg-rose-600 text-white text-[11px] font-bold flex items-center justify-center">×</button>
                </div>
              </div>
              <div class="absolute inset-x-0 bottom-0 bg-gradient-to-t from-slate-950/95 via-slate-950/70 to-transparent px-2.5 pt-7 pb-2 text-white">
                <div class="text-xs font-bold leading-tight truncate" title="${escapeHtml(card.fullName || card.name)}">${escapeHtml(card.name)}</div>
                <div class="text-[9.5px] text-slate-300 truncate">${escapeHtml(card.cardSubtitle || ('#' + card.id))}</div>
              </div>
            </div>
            <!-- 底部快捷事件固定选项按钮 -->
            <button data-card-events="${card.id}" class="w-full px-2.5 py-1.5 text-[11px] font-semibold flex items-center justify-between border-t transition ${evCount > 0 ? 'bg-indigo-50 text-indigo-700 border-indigo-100 hover:bg-indigo-100' : 'bg-slate-50 text-slate-600 border-slate-100 hover:bg-slate-100'}">
              <span class="inline-flex items-center gap-1"><i data-lucide="git-branch" class="w-3 h-3"></i>事件选项</span>
              <span class="font-mono text-[10px] px-1.5 py-0.5 rounded ${evCount > 0 ? 'bg-indigo-600 text-white' : 'bg-slate-200 text-slate-600'}">${evCount > 0 ? `已固定 ${evCount} 项` : '未固定'}</span>
            </button>
          </div>
        `;
      }).join('');

      }
      deckGrid.querySelectorAll('[data-clear-slot]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          const idx = Number(btn.dataset.clearSlot);
          deckCards[idx] = { cardId: '', lb: 4, lv: 50, borrowed: idx === 5 };
          saveState();
          renderAll();
          showToast(`已清空第 ${idx + 1} 槽`);
        });
      });
      deckGrid.querySelectorAll('[data-pick-card-slot]').forEach(el => el.addEventListener('click', () => openCardPickerModal(Number(el.dataset.pickCardSlot))));
      deckGrid.querySelectorAll('[data-card-ev-btn]').forEach(el => el.addEventListener('click', (e) => { e.stopPropagation(); openCardEventsModal(el.dataset.cardEvBtn); }));
      deckGrid.querySelectorAll('[data-deck-idx]').forEach(el => {
        el.addEventListener('click', () => openCardPickerModal(Number(el.dataset.deckIdx)));
      });
      deckGrid.querySelectorAll('[data-card-events]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          openCardEventsModal(btn.dataset.cardEvents);
        });
      });

      document.getElementById('deckTypeSummary').innerHTML = Object.entries(typeCounts).map(([lbl, cnt]) =>
        `<span class="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-semibold">${cnt}${lbl}</span>`
      ).join('');
    }

    // ================= 协助卡事件固定选项（弹窗 + 策略页总览） =================
    function openCardEventsModal(cardId) {
      const prof = getActiveProfile();
      const card = getCardById(cardId);
      if (!card) return;
      const events = getCardEventsFor(prof, card);

      openModal(`协助卡事件固定选项 · ${card.name}`, `
        <div class="space-y-4">
          <div class="flex items-center gap-3 p-3 rounded-xl bg-slate-50 border border-slate-200">
            <img src="${card.img}" alt="${escapeHtml(card.name)}" class="w-12 h-16 rounded-lg object-cover border border-slate-200 shrink-0" />
            <div class="text-xs">
              <div class="text-sm font-bold text-slate-900">${escapeHtml(card.name)} <span class="font-mono text-xs text-slate-400">#${escapeHtml(card.id)}</span></div>
              <div class="text-slate-500 mt-0.5">为下方每个事件指定固定点击第几个选项；选「默认」则按全局策略执行（通常选第 1 项）</div>
            </div>
          </div>

          <div id="modalEventRows" class="space-y-2.5">
            ${events.map((ev, idx) => {
              const curChoice = getEventChoice(prof, card.id, ev.name);
              const optCount = Math.max(2, (ev.options || []).length);
              return `
                <div class="p-3 rounded-xl border border-slate-200 bg-white space-y-2">
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <div class="flex items-center gap-1.5 min-w-0">
                      <span class="text-[10px] font-bold px-1.5 py-0.5 rounded border shrink-0 ${EVENT_TYPE_STYLES[ev.type || '随机事件'] || EVENT_TYPE_STYLES['随机事件']}">${escapeHtml(ev.type || '随机事件')}</span>
                      <span class="text-xs font-bold text-slate-800 truncate">${escapeHtml(ev.name)}</span>
                    </div>
                    <div class="flex items-center gap-1">
                      ${[0, 1, 2, 3].map(v => {
                        if (v === 3 && optCount < 3 && curChoice !== 3) return '';
                        const active = curChoice === v;
                        const label = v === 0 ? '默认' : `选 ${v}`;
                        return `<button data-ev-idx="${idx}" data-ev-val="${v}" class="px-2.5 py-1 rounded-lg text-[11px] font-semibold transition ${active ? 'bg-indigo-600 text-white shadow-sm' : 'bg-slate-100 hover:bg-slate-200 text-slate-700'}">${label}</button>`;
                      }).join('')}
                    </div>
                  </div>
                  ${(ev.options && ev.options.length) ? `
                    <div class="flex flex-wrap gap-1.5 text-[11px] text-slate-500">
                      ${ev.options.map((o, oi) => `<span class="px-2 py-0.5 rounded bg-slate-50 border border-slate-100 ${curChoice === oi + 1 ? 'text-indigo-700 border-indigo-200 bg-indigo-50 font-medium' : ''}">${escapeHtml(o)}</span>`).join('')}
                    </div>
                  ` : ''}
                </div>
              `;
            }).join('')}
          </div>

          <!-- 添加自定义事件 -->
          <div class="pt-3 border-t border-slate-100 space-y-2 text-xs">
            <div class="font-bold text-slate-700">添加该协助卡的自定义事件</div>
            <div class="flex flex-wrap gap-2">
              <input id="newCardEvName" type="text" placeholder="事件标题（如：夏日特训的邀请）" class="flex-1 min-w-[160px] px-3 py-1.5 border border-slate-200 rounded-lg focus:outline-none focus:border-indigo-500" />
              <select id="newCardEvType" class="px-2 py-1.5 border border-slate-200 rounded-lg font-medium text-slate-700">
                <option value="连续事件">连续事件</option>
                <option value="随机事件" selected>随机事件</option>
                <option value="外出事件">外出事件</option>
                <option value="自定义事件">自定义事件</option>
              </select>
              <select id="newCardEvOpt" class="px-2.5 py-1.5 border border-slate-200 rounded-lg font-semibold">
                <option value="1">固定选 1</option>
                <option value="2">固定选 2</option>
                <option value="3">固定选 3</option>
              </select>
              <button id="btnAddCustomCardEv" class="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold">添加事件</button>
            </div>
          </div>
        </div>
      `);

      document.querySelectorAll('#modalEventRows [data-ev-idx]').forEach(btn => {
        btn.addEventListener('click', () => {
          const ev = events[Number(btn.dataset.evIdx)];
          const val = Number(btn.dataset.evVal);
          setEventChoice(prof, card.id, ev.name, val);
          saveState();
          renderOverview(prof);
          renderStrategy(prof);
          openCardEventsModal(card.id);
        });
      });

      document.getElementById('btnAddCustomCardEv').addEventListener('click', () => {
        const name = document.getElementById('newCardEvName').value.trim();
        const choice = Number(document.getElementById('newCardEvOpt').value);
        if (!name) { showToast('请输入事件标题'); return; }
        prof.customCardEvents = prof.customCardEvents || {};
        prof.customCardEvents[card.id] = prof.customCardEvents[card.id] || [];
        const evType = document.getElementById('newCardEvType').value || '自定义事件';
        prof.customCardEvents[card.id].push({ name, type: evType, options: ['选 1', '选 2', '选 3'] });
        setEventChoice(prof, card.id, name, choice);
        saveState();
        renderOverview(prof);
        renderStrategy(prof);
        openCardEventsModal(card.id);
        showToast(`已添加事件：${name}`);
      });
    }

    let eventSearchQuery = '';
    let eventSearchType = 'all';
    let eventSearchDeckOnly = false;
    let eventSearchFixedOnly = false;

    function renderFixedEventsSummary(prof) {
      const box = document.getElementById('fixedEventsSummaryChips');
      if (!box) return;
      const items = [];
      const map = prof.cardEventChoices || {};
      Object.entries(map).forEach(([cid, evObj]) => {
        const card = getCardById(cid);
        Object.entries(evObj || {}).forEach(([evName, choice]) => {
          if (choice > 0) {
            const evMeta = card ? getCardEventsFor(prof, card).find(e => e.name === evName) : null;
            const optText = (evMeta && evMeta.options && evMeta.options[choice - 1]) ? evMeta.options[choice - 1] : `选 ${choice}`;
            items.push({ cid, cardName: card ? card.name : cid, evName, choice, optText });
          }
        });
      });
      if (!items.length) {
        box.innerHTML = '<span class="text-slate-500">当前未固定任何协助卡事件选项（全部走默认策略）</span>';
        return;
      }
      box.innerHTML = `<span class="font-bold text-indigo-800 mr-1">已固定 ${items.length} 项：</span>` + items.map(it => `
        <span title="${escapeHtml(it.cardName)} · ${escapeHtml(it.evName)} → ${escapeHtml(it.optText)}" class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-white border border-indigo-200 text-indigo-800 text-[11px] font-medium">
          <span>${escapeHtml(it.cardName)} · ${escapeHtml(it.evName)} (选${it.choice})</span>
          <button type="button" data-unfix-cid="${it.cid}" data-unfix-ev="${escapeHtml(it.evName)}" class="text-indigo-400 hover:text-rose-600 font-bold">×</button>
        </span>
      `).join('');
      box.querySelectorAll('[data-unfix-cid]').forEach(btn => {
        btn.addEventListener('click', () => {
          setEventChoice(prof, btn.dataset.unfixCid, btn.dataset.unfixEv, 0);
          saveState();
          renderOverview(prof);
          renderStrategy(prof);
        });
      });
    }

    function highlightText(text, q) {
      const safe = escapeHtml(text);
      if (!q) return safe;
      const escQ = escapeHtml(q).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      return safe.replace(new RegExp(`(${escQ})`, 'gi'), '<mark class="bg-amber-200 text-slate-900 rounded px-0.5">$1</mark>');
    }

    function renderEventSearchResults(prof) {
      const q = (eventSearchQuery || '').trim();
      const wrap = document.getElementById('eventSearchResultsWrap');
      const listEl = document.getElementById('eventSearchResultsList');
      const countEl = document.getElementById('eventSearchCountText');
      const clearBtn = document.getElementById('btnClearEventSearch');
      clearBtn.classList.toggle('hidden', !q);

      // 更新已固定协助卡事件摘要条
      renderFixedEventsSummary(prof);

      const activeFilter = q.length > 0 || eventSearchType !== 'all' || eventSearchDeckOnly || eventSearchFixedOnly;
      if (!activeFilter) {
        wrap.classList.add('hidden');
        return;
      }

      const deckIds = new Set(getCurrentDeckPreset(prof).cards.map(c => c.cardId));
      const allCards = getAllCards();
      const qLower = q.toLowerCase();
      const matches = [];

      for (const card of allCards) {
        if (eventSearchDeckOnly && !deckIds.has(card.id)) continue;
        const typeLabel = (CARD_TYPES[card.type] || CARD_TYPES.spd).label;
        const cardHaystack = [
          card.name, card.title || '', card.id, typeLabel,
          `${typeLabel}${card.name}`,
          ...(card.aliases || [])
        ].join(' ').toLowerCase();
        const cardMatched = qLower && cardHaystack.includes(qLower);

        const events = getCardEventsFor(prof, card);
        for (const ev of events) {
          const evType = ev.type || '随机事件';
          if (eventSearchType !== 'all' && evType !== eventSearchType) continue;
          const evNameMatched = qLower && ev.name.toLowerCase().includes(qLower);
          const evOptMatched = qLower && (ev.options || []).some(o => o.toLowerCase().includes(qLower));
          const fixedChoice = getEventChoice(prof, card.id, ev.name);
          if (eventSearchFixedOnly && fixedChoice === 0) continue;
          if (!qLower || cardMatched || evNameMatched || evOptMatched) {
            matches.push({ card, ev, evType, inDeck: deckIds.has(card.id) });
          }
        }
      }

      wrap.classList.remove('hidden');
      countEl.textContent = `找到 ${matches.length} 个匹配事件${q ? `（关键词：“${q}”）` : ''}`;

      if (!matches.length) {
        listEl.innerHTML = `<div class="p-4 rounded-xl border border-dashed border-slate-200 text-center text-xs text-slate-400"><div class="flex flex-col items-center gap-1.5"><img src="assets/asset_29_300f5e2793e0.webp" alt="未找到" class="w-12 h-12 object-contain" /><span>未找到匹配的协助卡或事件，试试搜「速神鹰」「凉花」「飞向世界」吧～</span></div></div>`;
        return;
      }

      listEl.innerHTML = matches.map(({ card, ev, evType, inDeck }) => {
        const t = CARD_TYPES[card.type] || CARD_TYPES.spd;
        const cur = getEventChoice(prof, card.id, ev.name);
        const optCount = Math.max(2, (ev.options || []).length);
        const isSingle = (ev.options || []).length === 1 && ev.options[0].startsWith('无分支');
        return `
          <div class="p-3 rounded-xl border border-slate-200 bg-white hover:border-indigo-200 transition flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
            <div class="flex items-start gap-2.5 min-w-0 flex-1">
              <img src="${card.img}" alt="${escapeHtml(card.name)}" class="w-9 h-12 rounded-md object-cover border border-slate-200 shrink-0" />
              <div class="min-w-0 flex-1 space-y-1">
                <div class="flex flex-wrap items-center gap-1.5">
                  <span class="text-[10px] font-bold px-1.5 py-0.5 rounded border ${t.cls}">${t.label}</span>
                  <span class="text-xs font-bold text-slate-700">${highlightText(card.name, q)}</span>
                  ${inDeck ? '<span class="text-[10px] px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold">当前卡组</span>' : ''}
                  <span class="text-[10px] font-bold px-1.5 py-0.5 rounded border ${EVENT_TYPE_STYLES[evType] || EVENT_TYPE_STYLES['随机事件']}">${escapeHtml(evType)}</span>
                </div>
                <div class="text-xs font-bold text-slate-900">${highlightText(ev.name, q)}</div>
                <div class="flex flex-wrap gap-1 text-[11px] text-slate-500">
                  ${(ev.options || []).map((o, oi) => `<span class="px-1.5 py-0.5 rounded bg-slate-50 border border-slate-100 ${cur === oi + 1 ? 'text-indigo-700 border-indigo-200 bg-indigo-50 font-medium' : ''}">${highlightText(o, q)}</span>`).join('')}
                </div>
              </div>
            </div>
            <div class="flex items-center gap-1 shrink-0 self-end sm:self-center">
              ${isSingle
                ? '<span class="text-[11px] px-2.5 py-1 rounded-lg bg-slate-100 text-slate-500 font-medium">无分支自动通过</span>'
                : [0, 1, 2, 3].map(v => {
                    if (v === 3 && optCount < 3 && cur !== 3) return '';
                    const active = cur === v;
                    if (v === 0) {
                      return `<button data-srch-card="${card.id}" data-srch-ev="${escapeHtml(ev.name)}" data-srch-val="0" title="不固定（按脚本默认策略）" class="px-2.5 py-1 rounded-lg text-[11px] font-semibold transition ${active ? 'bg-slate-800 text-white shadow-sm' : 'bg-slate-100 hover:bg-slate-200 text-slate-700'}">默认</button>`;
                    }
                    const fullOpt = (ev.options && ev.options[v - 1]) ? ev.options[v - 1] : `选 ${v}`;
                    const cleanOpt = fullOpt.replace(/^选\s*\d+[：:]\s*/, '');
                    const shortOpt = cleanOpt.length > 10 ? cleanOpt.slice(0, 10) + '…' : cleanOpt;
                    return `<button data-srch-card="${card.id}" data-srch-ev="${escapeHtml(ev.name)}" data-srch-val="${v}" title="${escapeHtml(fullOpt)}" class="px-2.5 py-1 rounded-lg text-[11px] font-semibold transition max-w-[140px] truncate ${active ? 'bg-indigo-600 text-white shadow-sm' : 'bg-slate-100 hover:bg-indigo-50 hover:text-indigo-700 text-slate-700'}">${v}. ${escapeHtml(shortOpt)}</button>`;
                  }).join('')
              }
            </div>
          </div>
        `;
      }).join('');

      listEl.querySelectorAll('[data-srch-card]').forEach(btn => {
        btn.addEventListener('click', () => {
          setEventChoice(prof, btn.dataset.srchCard, btn.dataset.srchEv, Number(btn.dataset.srchVal));
          saveState();
          renderOverview(prof);
          renderStrategy(prof);
        });
      });
    }

    function renderStrategy(prof) {
      const s = prof.strategy;
      document.getElementById('stratDeckNum').textContent = prof.activeDeckSlot || 1;
      renderEventSearchResults(prof);

      // 渲染当前 6 张卡的事件快捷卡片
      const deckCards = getCurrentDeckPreset(prof).cards;
      const evGrid = document.getElementById('strategyCardEventsGrid');
      const filledSlots = deckCards.map((slot, idx) => ({ slot, idx, card: getCardById(slot.cardId) })).filter(x => x.card);
      evGrid.innerHTML = filledSlots.length ? filledSlots.map(({ idx, card }) => {
        const events = getCardEventsFor(prof, card).slice(0, 4);
        return `
          <div class="p-3 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2.5">
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-2 min-w-0">
                <img src="${card.img}" alt="${escapeHtml(card.name)}" class="w-9 h-12 rounded-md object-cover border border-slate-200 shrink-0" />
                <div class="min-w-0">
                  <div class="text-xs font-bold text-slate-900 truncate">${escapeHtml(card.name)} ${idx === 5 ? '<span class="text-[10px] text-amber-600">(借用)</span>' : ''}</div>
                  <div class="text-[10px] text-slate-500">已固定 ${countConfiguredEvents(prof, card.id)} 项</div>
                </div>
              </div>
              <button data-strat-card-ev="${card.id}" class="px-2 py-1 rounded-lg bg-white hover:bg-indigo-50 border border-slate-200 hover:border-indigo-300 text-[11px] font-semibold text-indigo-700 shrink-0">全部事件</button>
            </div>
            <div class="space-y-1.5">
              ${events.map(ev => {
                const cur = getEventChoice(prof, card.id, ev.name);
                return `
                  <div class="flex items-center justify-between gap-2 text-[11px] bg-white px-2 py-1 rounded-lg border border-slate-100">
                    <div class="flex items-center gap-1 min-w-0">
                      <span class="text-[9px] font-bold px-1 py-0.5 rounded border shrink-0 ${EVENT_TYPE_STYLES[ev.type || '随机事件'] || EVENT_TYPE_STYLES['随机事件']}">${escapeHtml((ev.type || '随机').slice(0, 2))}</span>
                      <span class="truncate text-slate-700">${escapeHtml(ev.name)}</span>
                    </div>
                    <div class="flex items-center gap-0.5 shrink-0">
                      ${[0, 1, 2].map(v => `
                        <button data-quick-card="${card.id}" data-quick-ev="${escapeHtml(ev.name)}" data-quick-val="${v}" class="px-1.5 py-0.5 rounded text-[10px] font-semibold ${cur === v ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}">${v === 0 ? '默' : v}</button>
                      `).join('')}
                    </div>
                  </div>
                `;
              }).join('')}
            </div>
          </div>
        `;
      }).join('') : '<div class="col-span-full text-center py-4 text-xs text-slate-400">当前卡组槽位为空，先在首页选好协助卡即可在此固定事件</div>';

      evGrid.querySelectorAll('[data-strat-card-ev]').forEach(btn => {
        btn.addEventListener('click', () => openCardEventsModal(btn.dataset.stratCardEv));
      });
      evGrid.querySelectorAll('[data-quick-card]').forEach(btn => {
        btn.addEventListener('click', () => {
          setEventChoice(prof, btn.dataset.quickCard, btn.dataset.quickEv, Number(btn.dataset.quickVal));
          saveState();
          renderOverview(prof);
          renderStrategy(prof);
        });
      });

      const evPolEl = document.getElementById('strEventDefaultPolicy');
      if (evPolEl) evPolEl.value = s.eventDefaultPolicy || 'smart';
      document.getElementById('strFanEnabled').checked = !!s.fanEnabled;
      document.getElementById('strG1Thresh').value = s.g1Thresh;
      document.getElementById('valG1Thresh').value = s.g1Thresh;
      document.getElementById('strFallbackThresh').value = s.fallbackThresh;
      document.getElementById('valFallbackThresh').value = s.fallbackThresh;
      const winEl = document.getElementById('strLastTurnWindow');
      if (winEl) winEl.value = s.lastTurnWindow || 1;
      document.getElementById('strLastTurnMust').checked = !!s.lastTurnMust;
      document.getElementById('strSkipOp').checked = !!s.skipOp;
      document.getElementById('strHiddenPriority').checked = !!s.hiddenPriority;
      document.getElementById('strMinApt').value = s.minApt;
      document.getElementById('strConsultMargin').value = s.consultMargin;
      document.getElementById('valConsultMargin').textContent = `${s.consultMargin} 分`;
      document.getElementById('strSamples').value = String(s.samples);
      document.getElementById('strSkillPtMode').value = s.skillPtMode;
      document.getElementById('strAlarmLimit').value = s.alarmLimit ?? 2;
      document.getElementById('strTpRefill').value = s.tpRefill || 'none';
      document.getElementById('strFriendCapTrain').checked = !!s.friendCapTrain;
      document.getElementById('strAutoBlockers').checked = !!s.autoBlockers;
      const stopAtEnd = prof.run && prof.run.autoSettle === false;
      s.stopAtEnd = stopAtEnd;
      document.getElementById('strStopAtEnd').checked = stopAtEnd;

      const races = s.customRaces || [];
      const forcedCount = Object.keys(s.forcedRaces || {}).length;
      document.getElementById('customRaceCount').textContent = forcedCount > 0 ? `回合强制 ${forcedCount} 场 · 手动 ${races.length} 场` : `${races.length} 场`;
      const container = document.getElementById('customRaceTags');
      container.innerHTML = races.length ? races.map((r, i) => `
        <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-xs font-medium">
          ${escapeHtml(r)}
          <button data-del-race="${i}" class="text-amber-600 hover:text-rose-600 font-bold ml-0.5">&times;</button>
        </span>
      `).join('') : '<span class="text-xs text-slate-400">未添加额外预约赛（默认按粉丝策略 + 隐藏事件自动选场）</span>';

      container.querySelectorAll('[data-del-race]').forEach(btn => {
        btn.addEventListener('click', () => {
          prof.strategy.customRaces.splice(Number(btn.dataset.delRace), 1);
          saveState();
          renderStrategy(prof);
        });
      });
    }

    function renderAdvanced(prof) {
      const a = prof.advanced || defaultProfile().advanced;
      prof.advanced = a;
      document.getElementById('advHomeThresh').value = a.homeThresh;
      document.getElementById('advRaceThresh').value = a.raceThresh;
      document.getElementById('advBuffThresh').value = a.buffThresh;
      document.getElementById('advMultiScaleOcr').checked = !!a.multiScaleOcr;
      document.getElementById('advStatGuard').checked = !!a.statGuard;
      document.getElementById('advEventPolicy').value = a.eventPolicy;
      document.getElementById('advUnknownAction').value = a.unknownAction;
      document.getElementById('advMaxFailRate').value = a.maxFailRate;
      document.getElementById('advConnectTimeout').value = a.connectTimeout;
      document.getElementById('advSkipRaceAnim').checked = !!a.skipRaceAnim;
      document.getElementById('advAutoInfirmary').checked = !!a.autoInfirmary;
      document.getElementById('advSaveShots').checked = !!a.saveShots;
      document.getElementById('advAutoZip').checked = !!a.autoZip;
      document.getElementById('advAutoVerify').checked = !!a.autoVerify;

      const kvList = document.getElementById('customKvList');
      const items = a.customParams || [];
      kvList.innerHTML = items.length ? items.map((item, idx) => `
        <div class="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-slate-50 border border-slate-200 text-xs">
          <div class="font-mono truncate">
            <span class="font-semibold text-slate-800">${escapeHtml(item.key)}</span>
            <span class="text-slate-400 mx-1">=</span>
            <span class="text-emerald-700">${escapeHtml(item.value)}</span>
          </div>
          <button data-del-kv="${idx}" class="text-slate-400 hover:text-rose-600 shrink-0 text-sm font-bold px-1">&times;</button>
        </div>
      `).join('') : '<div class="text-xs text-slate-400 py-2">暂无自定义扩展参数</div>';

      kvList.querySelectorAll('[data-del-kv]').forEach(btn => {
        btn.addEventListener('click', () => {
          prof.advanced.customParams.splice(Number(btn.dataset.delKv), 1);
          saveState();
          renderAdvanced(prof);
        });
      });
    }

    function renderTools() {
      document.getElementById('envServer').value = state.env.server || 'cn';
      document.getElementById('envDevice').value = state.env.device;
      document.getElementById('envResolution').value = state.env.resolution;

      const py = 'python';
      const tools = [
        { name: '核对当前画面', desc: '截图并识别页面/数值，不点击游戏', cmd: `${py} tools/probe_screen.py` },
        { name: '开局识别卡组', desc: '识别 6 张协助卡并写入 runtime/deck.json', cmd: `${py} tools/read_deck.py` },
        { name: '开局读取资质', desc: '点能力详情读草/泥/距离/脚质资质', cmd: `${py} tools/read_aptitude.py` },
        { name: '单回合试跑', desc: '先跑 1 回合看日志再放量', cmd: `${py} tools/auto_loop.py --max 1` },
        { name: '站位与等级采集', desc: '采集 5 格人头/羁绊/hint/15 级/商量角标', cmd: `${py} tools/read_placement.py` },
        { name: '完整实时面板', desc: '读五格颜色 + 15 级等级并问 UmaAi', cmd: `${py} tools/live_panel.py --uaf` },
        { name: '读取训练加成真值', desc: '读取游戏 5 格真实训练增量 → gains.json', cmd: `${py} tools/read_gains.py` },
        { name: '读取大会累计优胜', desc: '校准 uaf_winHistory 与 uaf_winCounts', cmd: `${py} tools/read_uaf_wins.py --write` },
        { name: '单回合执行', desc: '直接用现有 state 问 UmaAi 并执行', cmd: `${py} tools/execute_turn.py --turn 17 --confirm` },
        { name: '执行商量改色', desc: '示例：黄→蓝（加 --go 才真实点击）', cmd: `${py} tools/do_consult.py --from 黄 --to 蓝 --go` },
        { name: '执行友人外出', desc: '自动选友人推进外出进度（上限 5/5）', cmd: `${py} tools/do_outing.py --go` },
        { name: '执行自由比赛', desc: '按赛程表+资质≥C 选场（跳过 OP）', cmd: `${py} tools/do_race.py --pick --go` },
        { name: '执行 U.A.F. 大会', desc: '自动打大会并过结算（不消耗回合）', cmd: `${py} tools/do_uaf.py --go` },
        { name: '整局日志审计', desc: '校验回合连续性与技能 Pt 未花', cmd: `${py} tools/verify_run.py --run 20261217_newcareer3 --check-skillpt` },
        { name: '粉丝策略审计', desc: '核对 fan_plan 决策日志', cmd: `${py} tools/verify_fan_plan_log.py --run 20261217_newcareer3` },
        { name: '离线单元测试 (50项)', desc: '不碰模拟器，验证全部回归用例', cmd: `${py} -m unittest discover -s tests -v` }
      ];

      const listEl = document.getElementById('toolCmdList');
      listEl.innerHTML = tools.map((t, i) => `
        <button data-tool-idx="${i}" class="text-left p-3 rounded-xl border border-slate-200 hover:border-emerald-400 hover:bg-emerald-50/30 transition group flex flex-col justify-between gap-1.5">
          <div class="flex items-center justify-between gap-2 w-full">
            <span class="text-xs font-bold text-slate-800 group-hover:text-emerald-700">${escapeHtml(t.name)}</span>
            <i data-lucide="copy" class="w-3.5 h-3.5 text-slate-400 group-hover:text-emerald-600 shrink-0"></i>
          </div>
          <span class="text-[11px] text-slate-500">${escapeHtml(t.desc)}</span>
          <code class="text-[10.5px] font-mono text-slate-600 bg-slate-100 px-2 py-1 rounded w-full truncate">${escapeHtml(t.cmd)}</code>
        </button>
      `).join('');

      listEl.querySelectorAll('[data-tool-idx]').forEach(btn => {
        btn.addEventListener('click', () => {
          const item = tools[Number(btn.dataset.toolIdx)];
          copyText(item.cmd, `已复制：${item.name}`);
        });
      });
    }

    // ================= 交互弹窗：选马娘 / 选协助卡 / 复制卡组 / 选种马 / 新增配置 =================
    function openUmaModal() {
      const prof = getActiveProfile();
      const allUmas = getAllUmas();
      let filterStar = 'all';
      let umaKeyword = '';
      let uploadedUmaImg = '';

      openModal(`选择育成马娘（共 ${allUmas.length} 位 · 国服全量图鉴）`, `
        <div class="space-y-3.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex flex-wrap gap-1" id="umaStarFilterBar">
              <button data-ustar="all" class="px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-900 text-white">全部 (${allUmas.length})</button>
              <button data-ustar="3" class="px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-amber-700 hover:bg-amber-50">★★★ 3星</button>
              <button data-ustar="2" class="px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200">★★ 2星</button>
              <button data-ustar="1" class="px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200">★ 1星</button>
            </div>
            <span id="umaMatchCount" class="text-[11px] text-slate-500">显示 ${allUmas.length} 位</span>
          </div>

          <input id="umaSearchInput" type="text" placeholder="搜索马娘名字、称号或 ID（如：北部玄驹、泳装、小栗帽、106801）..." class="w-full px-3 py-2 text-xs border border-slate-200 rounded-xl focus:outline-none focus:border-emerald-500" />

          <div id="umaPickerList" class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-h-[360px] overflow-y-auto pr-1"></div>

          <div class="pt-3 border-t border-slate-100 space-y-2">
            <div class="text-xs font-bold text-slate-700">自定义新增马娘（支持上传本地图鉴图标）</div>
            <div class="flex flex-wrap gap-2 items-center">
              <input id="customUmaName" type="text" placeholder="马娘名称（如：米浴）" class="flex-1 min-w-[140px] px-3 py-1.5 text-xs border border-slate-200 rounded-lg focus:outline-none focus:border-emerald-500" />
              <input id="customUmaRaces" type="text" placeholder="隐藏事件（逗号分隔，可选）" class="flex-1 min-w-[160px] px-3 py-1.5 text-xs border border-slate-200 rounded-lg focus:outline-none focus:border-emerald-500" />
              <label class="px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-medium cursor-pointer">
                <span id="customUmaImgLabel">上传图标</span>
                <input id="customUmaImgInput" type="file" accept="image/*" class="hidden" />
              </label>
              <button id="btnAddCustomUma" class="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold">添加并选用</button>
            </div>
          </div>
        </div>
      `);

      function renderUmaList() {
        const listEl = document.getElementById('umaPickerList');
        const kw = umaKeyword.toLowerCase();
        const filtered = allUmas.filter(u => {
          const st = Math.min(3, Number(u.stars || 3));
          const okStar = filterStar === 'all' || String(st) === filterStar;
          const okKw = !kw
            || (u.name || '').toLowerCase().includes(kw)
            || (u.fullName || '').toLowerCase().includes(kw)
            || (u.title || '').toLowerCase().includes(kw)
            || (u.en || '').toLowerCase().includes(kw)
            || String(u.id || '').includes(kw);
          return okStar && okKw;
        });
        const cntEl = document.getElementById('umaMatchCount');
        if (cntEl) cntEl.textContent = `显示 ${filtered.length} / ${allUmas.length} 位`;
        listEl.innerHTML = filtered.length ? filtered.map(u => {
          const selected = u.id === prof.umaId;
          const subTitle = u.title ? `【${u.title}】` : '';
          return `
            <button data-pick-uma="${u.id}" class="text-left p-2.5 rounded-xl border transition flex items-center gap-3 ${selected ? 'border-emerald-500 bg-emerald-50/60 ring-1 ring-emerald-500' : 'border-slate-200 hover:border-slate-300 hover:bg-slate-50'}">
              <img src="${u.img}" alt="${escapeHtml(u.name)}" loading="lazy" class="w-14 h-[60px] rounded-xl object-contain bg-white shrink-0 border border-slate-200 shadow-sm" />
              <div class="min-w-0 flex-1">
                <div class="flex items-center justify-between gap-1">
                  <span class="text-sm font-bold text-slate-900 truncate">${escapeHtml(u.name)}</span>
                  <span class="text-[11px] text-amber-500 shrink-0">${'★'.repeat(u.stars || 3)}</span>
                </div>
                ${subTitle ? `<div class="text-[10.5px] text-rose-700/80 truncate">${escapeHtml(subTitle)}</div>` : ''}
                <div class="text-[11px] text-slate-500 truncate mt-0.5">草${u.apt.turf} 泥${u.apt.dirt} · 短${u.apt.short} 英${u.apt.mile} 中${u.apt.mid} 长${u.apt.long}</div>
                <div class="text-[10.5px] text-emerald-700 mt-0.5 truncate">${(u.bonuses || []).join(' · ')}${(u.hiddenRaces || []).length ? ` · 隐藏 ${u.hiddenRaces.length} 场` : ''}</div>
              </div>
            </button>
          `;
        }).join('') : '<div class="col-span-full text-center py-8 text-xs text-slate-400">未找到匹配的赛马娘</div>';

        listEl.querySelectorAll('[data-pick-uma]').forEach(btn => {
          btn.addEventListener('click', () => {
            const u = getUmaById(btn.dataset.pickUma);
            if (u.id === prof.umaId) {
              closeModal();
              return;
            }
            openConfirmActionModal({
              title: '确认更换育成马娘',
              message: `确定将当前育成马娘切换为「${u.fullName || u.name}」吗？资质将同步重置为该马娘初始资质，并会重新计算双种马相性与隐藏赛事。`,
              confirmText: '确认更换',
              tone: 'amber',
              onConfirm: () => {
                prof.umaId = u.id;
                prof.apt = { ...u.apt };
                saveState();
                renderAll();
                showToast(`已切换育成马娘：${u.fullName || u.name}`);
              }
            });
          });
        });
      }

      document.querySelectorAll('#umaStarFilterBar button').forEach(btn => {
        btn.addEventListener('click', () => {
          filterStar = btn.dataset.ustar;
          document.querySelectorAll('#umaStarFilterBar button').forEach(b => {
            b.className = b.dataset.ustar === filterStar
              ? 'px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-900 text-white'
              : 'px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200';
          });
          renderUmaList();
        });
      });

      document.getElementById('umaSearchInput').addEventListener('input', (e) => {
        umaKeyword = e.target.value.trim();
        renderUmaList();
      });

      renderUmaList();

      document.getElementById('customUmaImgInput').addEventListener('change', (e) => {
        const f = e.target.files[0];
        if (!f) return;
        const r = new FileReader();
        r.onload = () => {
          uploadedUmaImg = r.result;
          document.getElementById('customUmaImgLabel').textContent = '已选图片 ✓';
        };
        r.readAsDataURL(f);
      });

      document.getElementById('btnAddCustomUma').addEventListener('click', () => {
        const name = document.getElementById('customUmaName').value.trim();
        if (!name) { showToast('请输入马娘名称'); return; }
        const racesRaw = document.getElementById('customUmaRaces').value.trim();
        const races = racesRaw ? racesRaw.split(/[,，、]/).map(s => s.trim()).filter(Boolean) : [];
        const newUma = {
          id: 'uma_custom_' + Date.now(),
          name, en: 'Custom Trainee', stars: 3,
          img: uploadedUmaImg || PRESET_UMAS[0].img,
          bonuses: ['自定义育成'],
          apt: { turf: 'A', dirt: 'G', short: 'E', mile: 'B', mid: 'A', long: 'A', front: 'B', pace: 'A', late: 'B', end: 'G' },
          hiddenRaces: races
        };
        state.customUmas.push(newUma);
        prof.umaId = newUma.id;
        prof.apt = { ...newUma.apt };
        saveState();
        renderAll();
        closeModal();
        showToast(`已添加并选择：${name}`);
      });
    }

    function openCardPickerModal(slotIdx) {
      const prof = getActiveProfile();
      const deckCards = getCurrentDeckPreset(prof).cards;
      const currentSlot = deckCards[slotIdx];
      const isBorrow = slotIdx === 5;
      let filterType = 'all';
      let filterRarity = 'all';
      let keyword = '';
      let uploadedCardImg = '';
      const totalCards = getAllCards().length;

      openModal(isBorrow ? `卡组 ${prof.activeDeckSlot} · 选择借用协助卡（共 ${totalCards} 张国服图鉴）` : `卡组 ${prof.activeDeckSlot} · 选择第 ${slotIdx + 1} 槽协助卡（共 ${totalCards} 张）`, `
        <div class="space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex flex-wrap gap-1" id="cardTypeFilterBar">
              <button data-ctype="all" class="px-2 py-1 rounded-lg text-xs font-semibold bg-slate-900 text-white">全部</button>
              ${Object.entries(CARD_TYPES).map(([k, v]) =>
                `<button data-ctype="${k}" class="px-2 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200">${v.label}</button>`
              ).join('')}
            </div>
            <div class="flex items-center gap-1" id="cardRarityFilterBar">
              <button data-crar="all" class="px-2 py-1 rounded-lg text-[11px] font-bold bg-indigo-600 text-white">全稀有度</button>
              <button data-crar="SSR" class="px-2 py-1 rounded-lg text-[11px] font-bold bg-slate-100 text-amber-700 hover:bg-amber-50">SSR</button>
              <button data-crar="SR" class="px-2 py-1 rounded-lg text-[11px] font-bold bg-slate-100 text-violet-700 hover:bg-violet-50">SR</button>
              <button data-crar="R" class="px-2 py-1 rounded-lg text-[11px] font-bold bg-slate-100 text-slate-600 hover:bg-slate-200">R</button>
            </div>
            <div class="flex items-center gap-1.5 text-xs">
              <span class="text-slate-500">突破：</span>
              <select id="cardLbSelect" class="border border-slate-200 rounded-lg px-2 py-1 font-semibold">
                <option value="4" ${currentSlot.lb === 4 ? 'selected' : ''}>满破 (4破)</option>
                <option value="3" ${currentSlot.lb === 3 ? 'selected' : ''}>3 破</option>
                <option value="2" ${currentSlot.lb === 2 ? 'selected' : ''}>2 破</option>
                <option value="1" ${currentSlot.lb === 1 ? 'selected' : ''}>1 破</option>
                <option value="0" ${currentSlot.lb === 0 ? 'selected' : ''}>0 破</option>
              </select>
            </div>
          </div>

          <div class="flex items-center gap-2">
            <input id="cardSearchInput" type="text" placeholder="搜索协助卡名称、称号、简称或 ID（如：凉花、大鸣大放、速大鸣、耐万籁、根巨匠、30188）..." class="flex-1 px-3 py-2 text-xs border border-slate-200 rounded-xl focus:outline-none focus:border-emerald-500" />
            <span id="cardMatchCount" class="text-[11px] text-slate-500 shrink-0 font-mono">${totalCards} 张</span>
            <button id="btnClearPickedSlot" type="button" class="px-2.5 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 text-[11px] font-bold shrink-0">清空此格</button>
          </div>

          <div id="cardPickerList" style="max-height:360px;" class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3 overflow-y-auto pr-1"></div>

          <div class="pt-3 border-t border-slate-100 space-y-2">
            <div class="text-xs font-bold text-slate-700">添加自定义协助卡（支持上传本地卡图）</div>
            <div class="flex flex-wrap gap-2 items-center">
              <input id="newCardName" type="text" placeholder="卡名" class="flex-1 min-w-[110px] px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg" />
              <input id="newCardId" type="text" placeholder="ID (如 30199)" class="w-24 px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg font-mono" />
              <select id="newCardType" class="px-2 py-1.5 text-xs border border-slate-200 rounded-lg">
                ${Object.entries(CARD_TYPES).map(([k, v]) => `<option value="${k}">${v.label}</option>`).join('')}
              </select>
              <label class="px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-medium cursor-pointer">
                <span id="customCardImgLabel">上传卡图</span>
                <input id="customCardImgInput" type="file" accept="image/*" class="hidden" />
              </label>
              <button id="btnAddCustomCard" class="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold">添加并装备</button>
            </div>
          </div>
        </div>
      `);

      document.getElementById('btnClearPickedSlot')?.addEventListener('click', () => {
        deckCards[slotIdx] = { cardId: '', lb: 4, lv: 50, borrowed: isBorrow };
        saveState();
        renderAll();
        closeModal();
        showToast(`已清空第 ${slotIdx + 1} 槽`);
      });

      document.getElementById('customCardImgInput').addEventListener('change', (e) => {
        const f = e.target.files[0];
        if (!f) return;
        const r = new FileReader();
        r.onload = () => {
          uploadedCardImg = r.result;
          document.getElementById('customCardImgLabel').textContent = '已选卡图 ✓';
        };
        r.readAsDataURL(f);
      });

      function renderCardList() {
        const listEl = document.getElementById('cardPickerList');
        const allCards = getAllCards();
        const cards = allCards.filter(c => {
          const okType = filterType === 'all' || c.type === filterType;
          const rar = c.rarity || ((c.title || '').startsWith('SR ') ? 'SR' : (c.title || '').startsWith('R ') ? 'R' : 'SSR');
          const okRar = filterRarity === 'all' || rar === filterRarity;
          const okKw = !keyword
            || (c.name || '').toLowerCase().includes(keyword)
            || String(c.id || '').includes(keyword)
            || (c.title || '').toLowerCase().includes(keyword)
            || (c.fullName || '').toLowerCase().includes(keyword)
            || (c.aliases || []).some(a => a.toLowerCase().includes(keyword));
          return okType && okRar && okKw;
        });
        const cntEl = document.getElementById('cardMatchCount');
        if (cntEl) cntEl.textContent = `${cards.length} / ${allCards.length} 张`;
        listEl.innerHTML = cards.length ? cards.map(c => {
          const t = CARD_TYPES[c.type] || CARD_TYPES.spd;
          const rar = c.rarity || 'SSR';
          const rarCls = rar === 'SSR' ? 'bg-amber-500 text-white' : rar === 'SR' ? 'bg-violet-600 text-white' : 'bg-slate-600 text-white';
          const isCur = c.id === currentSlot.cardId;
          return `
            <button data-pick-card="${c.id}" title="${escapeHtml(c.fullName || c.title || c.name)}" class="text-left rounded-xl overflow-hidden border-2 transition relative group ${isCur ? 'border-emerald-500 ring-2 ring-emerald-200' : 'border-slate-200 hover:border-emerald-400'}">
              <div class="support-card-art">
                <img src="${c.img}" alt="${escapeHtml(c.name)}" loading="lazy" class="w-full h-full object-cover object-top" />
                <span class="absolute top-1.5 left-1.5 text-[10px] font-bold px-1.5 py-0.5 rounded border ${t.cls}">${t.label}</span>
                <span class="absolute top-1.5 right-1.5 text-[9.5px] font-extrabold px-1.5 py-0.5 rounded ${isCur ? 'bg-emerald-600 text-white' : rarCls}">${isCur ? '当前' : rar}</span>
                <div class="absolute inset-x-0 bottom-0 bg-gradient-to-t from-slate-950/95 via-slate-950/70 to-transparent px-2 pt-6 pb-2 text-white">
                  <div class="text-xs font-bold truncate">${escapeHtml(c.name)}</div>
                  <div class="text-[9.5px] text-slate-200 truncate">${escapeHtml(c.cardSubtitle || ('#' + c.id))}</div>
                </div>
              </div>
            </button>
          `;
        }).join('') : '<div class="col-span-full text-center py-6 text-xs text-slate-400">未找到匹配的协助卡</div>';

        listEl.querySelectorAll('[data-pick-card]').forEach(btn => {
          btn.addEventListener('click', () => {
            deckCards[slotIdx] = {
              cardId: btn.dataset.pickCard,
              lb: Number(document.getElementById('cardLbSelect').value),
              borrowed: isBorrow
            };
            saveState();
            renderAll();
            closeModal();
            const picked = getCardById(btn.dataset.pickCard);
            showToast(isBorrow ? `已更换借用协助卡：${picked.name}` : `已装备：${picked.name}`);
          });
        });
      }

      document.querySelectorAll('#cardRarityFilterBar button').forEach(btn => {
        btn.addEventListener('click', () => {
          filterRarity = btn.dataset.crar;
          document.querySelectorAll('#cardRarityFilterBar button').forEach(b => {
            b.className = b.dataset.crar === filterRarity
              ? 'px-2 py-1 rounded-lg text-[11px] font-bold bg-indigo-600 text-white'
              : 'px-2 py-1 rounded-lg text-[11px] font-bold bg-slate-100 text-slate-700 hover:bg-slate-200';
          });
          renderCardList();
        });
      });

      document.querySelectorAll('#cardTypeFilterBar button').forEach(btn => {
        btn.addEventListener('click', () => {
          filterType = btn.dataset.ctype;
          document.querySelectorAll('#cardTypeFilterBar button').forEach(b => {
            b.className = b === btn
              ? 'px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-900 text-white'
              : 'px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200';
          });
          renderCardList();
        });
      });

      document.getElementById('cardSearchInput').addEventListener('input', (e) => {
        keyword = e.target.value.trim().toLowerCase();
        renderCardList();
      });

      document.getElementById('btnAddCustomCard').addEventListener('click', () => {
        const name = document.getElementById('newCardName').value.trim();
        const id = document.getElementById('newCardId').value.trim() || String(Math.floor(30200 + Math.random() * 700));
        const type = document.getElementById('newCardType').value;
        if (!name) { showToast('请输入协助卡名称'); return; }
        const newCard = {
          id, name, title: `SSR ${CARD_TYPES[type].label} · 自定义`, type, lb: 4,
          img: uploadedCardImg || PRESET_CARDS[0].img,
          events: defaultCardEvents(type)
        };
        state.customCards.push(newCard);
        deckCards[slotIdx] = { cardId: id, lb: Number(document.getElementById('cardLbSelect').value), borrowed: isBorrow };
        saveState();
        renderAll();
        closeModal();
        showToast(`已添加并装备：${name}`);
      });

      renderCardList();
    }

    function openCopyDeckSlotModal() {
      const prof = getActiveProfile();
      const cur = prof.activeDeckSlot || 1;
      const curName = getCurrentDeckPreset(prof).name || `卡组 ${cur}`;
      let pendingTarget = null;

      openModal(`复制卡组 ${cur}（${escapeHtml(curName)}）`, `
        <div class="space-y-4 text-xs">
          <p class="text-slate-600">选择要覆盖的目标卡组编队（显示各槽位当前备注名）：</p>
          <div class="grid grid-cols-2 sm:grid-cols-5 gap-2">
            ${Array.from({ length: 10 }, (_, i) => i + 1).map(n => {
              const tName = (prof.deckPresets && prof.deckPresets[n] && prof.deckPresets[n].name) || `卡组 ${n}`;
              return `
                <button type="button" data-copy-target="${n}" ${n === cur ? 'disabled' : ''} class="p-2 rounded-xl border text-left transition ${n === cur ? 'bg-slate-100 text-slate-400 border-slate-200 cursor-not-allowed' : 'bg-white hover:bg-emerald-50 hover:border-emerald-400 text-slate-800 border-slate-200'}">
                  <div class="font-extrabold">卡组 ${n}</div>
                  <div class="text-[10px] text-slate-500 truncate mt-0.5">${escapeHtml(tName)}</div>
                </button>
              `;
            }).join('')}
          </div>
          <div id="copyDeckConfirmBox" class="hidden p-3 rounded-xl bg-amber-50 border border-amber-200 space-y-2.5">
            <div id="copyDeckConfirmText" class="font-semibold text-amber-950"></div>
            <div class="flex justify-end gap-2">
              <button id="btnCancelCopyTarget" type="button" class="px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-slate-600 font-semibold">取消</button>
              <button id="btnConfirmCopyTarget" type="button" class="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-bold">确认覆盖复制</button>
            </div>
          </div>
        </div>
      `);

      const box = document.getElementById('copyDeckConfirmBox');
      const txt = document.getElementById('copyDeckConfirmText');
      document.querySelectorAll('[data-copy-target]').forEach(btn => {
        btn.addEventListener('click', () => {
          pendingTarget = Number(btn.dataset.copyTarget);
          const targetName = (prof.deckPresets && prof.deckPresets[pendingTarget] && prof.deckPresets[pendingTarget].name) || `卡组 ${pendingTarget}`;
          txt.textContent = `确认将「卡组 ${cur} · ${curName}」覆盖到「卡组 ${pendingTarget} · ${targetName}」？原目标槽位编队将被替换。`;
          box.classList.remove('hidden');
        });
      });
      document.getElementById('btnCancelCopyTarget').addEventListener('click', () => {
        pendingTarget = null;
        box.classList.add('hidden');
      });
      document.getElementById('btnConfirmCopyTarget').addEventListener('click', () => {
        if (!pendingTarget) return;
        prof.deckPresets[pendingTarget] = JSON.parse(JSON.stringify(getCurrentDeckPreset(prof)));
        prof.deckPresets[pendingTarget].name = `${curName} (副本)`;
        saveState();
        renderAll();
        closeModal();
        showToast(`已将卡组 ${cur} 覆盖复制到卡组 ${pendingTarget}`);
      });
    }

    function openAffinityModal() {
      const prof = getActiveProfile();
      const aff = computeAffinityDetail(prof);
      if (!aff.configured) {
        showToast('种马模块已清空（选种马暂缓，开局沿用游戏默认）');
        return;
      }
      const u = getUmaById(aff.uId);
      const p1 = getUmaById(aff.p1Id);
      const p2 = getUmaById(aff.p2Id);
      const allUmas = getAllUmas();
      const pct = Math.min(100, Math.round((aff.total / 180) * 100));

      const renderUmaSelect = (id, curVal) => `
        <select id="${id}" class="w-full px-2 py-1.5 border border-slate-200 rounded-lg text-xs font-medium bg-white">
          ${allUmas.map(x => `<option value="${x.id}" ${x.id === curVal ? 'selected' : ''}>${escapeHtml(x.name)}</option>`).join('')}
        </select>
      `;

      openModal('相性数值明细（UmaDNA 计算模型）', `
        <div class="space-y-4 text-xs">
          <!-- 总分横幅 -->
          <div class="p-4 rounded-xl bg-gradient-to-r from-slate-900 to-slate-800 text-white flex flex-wrap items-center justify-between gap-3">
            <div class="flex items-center gap-3">
              <img src="${u.img}" alt="${escapeHtml(u.name)}" class="w-12 h-14 rounded-xl object-contain bg-white/10 p-0.5 border border-white/20" />
              <div>
                <div class="text-[11px] text-slate-300">当前育成：${escapeHtml(u.name)} × (${escapeHtml(p1.name)} + ${escapeHtml(p2.name)})</div>
                <div class="flex items-baseline gap-2 mt-0.5">
                  <span class="text-2xl font-extrabold font-mono text-white">${aff.total}</span>
                  <span class="text-lg font-extrabold ${aff.grade === '◎' ? 'text-rose-400' : aff.grade === '○' ? 'text-amber-300' : 'text-slate-400'}">${aff.grade}</span>
                  <span class="text-[11px] text-slate-300">${aff.total >= 151 ? '已达 ◎ 双圈线 (≥151)' : `距 ◎ 双圈线还差 ${151 - aff.total} pt`}</span>
                </div>
              </div>
            </div>
            <a href="https://umadna.com/" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white/15 hover:bg-white/25 text-white text-xs font-semibold transition">
              <span>打开 UmaDNA</span>
              <i data-lucide="external-link" class="w-3.5 h-3.5"></i>
            </a>
          </div>

          ${aff.warnings.length ? `
            <div class="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 font-medium">
              ⚠️ ${aff.warnings.join('；')}
            </div>
          ` : ''}

          <!-- 进度条 -->
          <div class="space-y-1">
            <div class="flex justify-between text-[11px] text-slate-500 font-mono">
              <span>△ &lt; 51</span>
              <span>○ 51 ~ 150</span>
              <span class="text-rose-600 font-bold">◎ ≥ 151</span>
            </div>
            <div class="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden relative">
              <div class="h-full rounded-full transition-all ${aff.total >= 151 ? 'bg-rose-500' : aff.total >= 51 ? 'bg-amber-400' : 'bg-slate-400'}" style="width:${pct}%"></div>
              <div class="absolute top-0 bottom-0 w-0.5 bg-rose-700/70" style="left:${Math.round((151/180)*100)}%" title="151 双圈线"></div>
            </div>
          </div>

          <!-- 分项构成 -->
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <div class="text-slate-500">亲代基础相性</div>
              <div class="text-lg font-extrabold font-mono text-slate-900 mt-0.5">${aff.baseTotal}</div>
              <div class="text-[11px] text-slate-500 mt-1 space-y-0.5">
                <div>育成×父1：+${aff.u_p1}</div>
                <div>育成×父2：+${aff.u_p2}</div>
                <div>父1×父2：+${aff.p1_p2}</div>
              </div>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <div class="text-slate-500">祖辈三元相性</div>
              <div class="text-lg font-extrabold font-mono text-indigo-700 mt-0.5">${aff.gpTotal}</div>
              <div class="text-[11px] text-slate-500 mt-1 space-y-0.5">
                <div>父1祖辈：+${aff.tri1a} / +${aff.tri1b}</div>
                <div>父2祖辈：+${aff.tri2a} / +${aff.tri2b}</div>
              </div>
            </div>
            <div class="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <div class="text-slate-500">重胜 G1 胜鞍 (+3/场)</div>
              <div class="text-lg font-extrabold font-mono text-emerald-700 mt-0.5">+${aff.saddlePts}</div>
              <div class="text-[11px] text-slate-500 mt-1">
                合计 ${aff.totalG1Wins} 场共同 G1 胜鞍
              </div>
            </div>
          </div>

          <!-- 快速调整祖辈与 G1 重胜场次 -->
          <div class="p-3.5 rounded-xl border border-slate-200 bg-white space-y-3">
            <div class="font-bold text-slate-800">调整祖辈马娘与重胜 G1 胜鞍场次（实时重算）</div>
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              <div>
                <label class="block text-[11px] text-slate-500 mb-1">种马1 · 祖辈A</label>
                ${renderUmaSelect('affGp1a', aff.g1a)}
              </div>
              <div>
                <label class="block text-[11px] text-slate-500 mb-1">种马1 · 祖辈B</label>
                ${renderUmaSelect('affGp1b', aff.g1b)}
              </div>
              <div>
                <label class="block text-[11px] text-slate-500 mb-1">种马2 · 祖辈A</label>
                ${renderUmaSelect('affGp2a', aff.g2a)}
              </div>
              <div>
                <label class="block text-[11px] text-slate-500 mb-1">种马2 · 祖辈B</label>
                ${renderUmaSelect('affGp2b', aff.g2b)}
              </div>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-1">
              <div>
                <label class="block text-[11px] text-slate-500 mb-1">父1与祖辈重胜 G1 场次</label>
                <input id="affG1P1" type="number" min="0" max="30" value="${aff.g1WinsP1}" class="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg font-mono font-bold text-center" />
              </div>
              <div>
                <label class="block text-[11px] text-slate-500 mb-1">父2与祖辈重胜 G1 场次</label>
                <input id="affG1P2" type="number" min="0" max="30" value="${aff.g1WinsP2}" class="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg font-mono font-bold text-center" />
              </div>
              <div>
                <label class="block text-[11px] text-slate-500 mb-1">双亲间重胜 G1 场次</label>
                <input id="affG1Cross" type="number" min="0" max="30" value="${aff.g1WinsCross}" class="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg font-mono font-bold text-center" />
              </div>
            </div>
          </div>
        </div>
      `);

      const applyAffinityEdits = () => {
        prof.parents[0].gp1Id = document.getElementById('affGp1a').value;
        prof.parents[0].gp2Id = document.getElementById('affGp1b').value;
        prof.parents[1].gp1Id = document.getElementById('affGp2a').value;
        prof.parents[1].gp2Id = document.getElementById('affGp2b').value;
        prof.parents[0].sharedG1 = Math.max(0, Math.min(30, Number(document.getElementById('affG1P1').value) || 0));
        prof.parents[1].sharedG1 = Math.max(0, Math.min(30, Number(document.getElementById('affG1P2').value) || 0));
        prof.parentCrossG1 = Math.max(0, Math.min(30, Number(document.getElementById('affG1Cross').value) || 0));
        saveState();
        renderOverview(prof);
        openAffinityModal();
      };

      ['affGp1a', 'affGp1b', 'affGp2a', 'affGp2b', 'affG1P1', 'affG1P2', 'affG1Cross'].forEach(id => {
        document.getElementById(id).addEventListener('change', applyAffinityEdits);
      });
    }

    function openParentModal(idx) {
      const prof = getActiveProfile();
      const cur = (prof.parents || [])[idx];
      if (!cur) {
        showToast('种马模块已清空（选种马暂缓）');
        return;
      }
      const allUmas = getAllUmas();
      openModal(`编辑种马 ${idx + 1}`, `
        <div class="space-y-4">
          <div>
            <div class="text-xs font-bold text-slate-700 mb-2">快速选择预设种马</div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              ${PRESET_PARENTS.map((p, i) => `
                <button data-preset-parent="${i}" class="text-left p-2.5 rounded-xl border border-slate-200 hover:border-indigo-400 hover:bg-indigo-50/30 transition flex items-center gap-2.5">
                  <img src="${p.img}" alt="${escapeHtml(p.name)}" class="w-11 h-12 rounded-lg object-contain bg-white shrink-0 border border-slate-200" />
                  <div class="min-w-0 flex-1">
                    <div class="flex items-center justify-between text-xs font-bold text-slate-800">
                      <span class="truncate">${escapeHtml(p.name)}</span>
                      <span class="text-[10px] px-1.5 py-0.5 rounded shrink-0 ml-1 ${p.borrowed ? 'bg-amber-100 text-amber-800' : 'bg-indigo-50 text-indigo-700'}">${p.borrowed ? '借用' : '自有'}</span>
                    </div>
                    <div class="text-[11px] text-slate-500 mt-0.5">${p.blue.stat}★${p.blue.stars} · ${p.red.label}★${p.red.stars} · G1胜鞍 ${p.sharedG1}场</div>
                  </div>
                </button>
              `).join('')}
            </div>
          </div>

          ${cur.borrowed ? `
          <div class="border-t border-slate-100 pt-3">
            <div class="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-2">
              <i data-lucide="lock" class="w-4 h-4 text-amber-600 shrink-0 mt-0.5"></i>
              <div>
                <div class="font-bold">好友借用种马仅支持选择，不可编辑对方因子</div>
                <p class="text-[11px] text-amber-800 mt-0.5">如需自定义蓝/红/白因子，请在上方切换为「自有种马」后再编辑。</p>
              </div>
            </div>
          </div>` : ''}
          <div class="border-t border-slate-100 pt-3 space-y-2.5 text-xs ${cur.borrowed ? 'hidden' : ''}">
            <div class="font-bold text-slate-700">自定义自有种马因子与属性</div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label class="block text-slate-500 mb-1">种马对应角色（用于计算相性值）</label>
                <select id="editParentUmaId" class="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg bg-white font-medium">
                  ${allUmas.map(u => `<option value="${u.id}" ${(cur.umaId || 'oguri') === u.id ? 'selected' : ''}>${escapeHtml(u.name)}</option>`).join('')}
                </select>
              </div>
              <div>
                <label class="block text-slate-500 mb-1">种马显示名称</label>
                <input id="editParentName" type="text" value="${escapeHtml(cur.name)}" class="w-full px-3 py-1.5 border border-slate-200 rounded-lg" />
              </div>
              <div>
                <label class="block text-slate-500 mb-1">分支重胜 G1 场次（每场 +3 相性）</label>
                <input id="editParentG1" type="number" min="0" max="30" value="${cur.sharedG1 ?? 6}" class="w-full px-3 py-1.5 border border-slate-200 rounded-lg font-mono font-bold" />
              </div>
              <div class="flex items-end">
                <label class="inline-flex items-center gap-2 p-2 rounded-lg bg-amber-50 border border-amber-200 w-full cursor-pointer">
                  <input id="editParentBorrow" type="checkbox" ${cur.borrowed ? 'checked' : ''} class="rounded text-amber-600" />
                  <span class="font-semibold text-amber-900">标记为好友借用种马</span>
                </label>
              </div>
              <div>
                <label class="block text-slate-500 mb-1">蓝因子属性 &amp; 星级</label>
                <div class="flex gap-2">
                  <select id="editBlueStat" class="flex-1 px-2.5 py-1.5 border border-slate-200 rounded-lg">
                    ${['速', '耐', '力', '根', '智'].map(s => `<option value="${s}" ${cur.blue.stat === s ? 'selected' : ''}>${s}</option>`).join('')}
                  </select>
                  <input id="editBlueStars" type="number" min="1" max="9" value="${cur.blue.stars}" class="w-20 px-2.5 py-1.5 border border-slate-200 rounded-lg text-center font-bold" />
                </div>
              </div>
              <div>
                <label class="block text-slate-500 mb-1">红因子适性 &amp; 星级</label>
                <div class="flex gap-2">
                  <select id="editRedLabel" class="flex-1 px-2.5 py-1.5 border border-slate-200 rounded-lg">
                    ${['草地', '泥地', '短距离', '英里', '中距离', '长距离', '领跑', '前列', '居中', '后追'].map(s => `<option value="${s}" ${cur.red.label === s ? 'selected' : ''}>${s}</option>`).join('')}
                  </select>
                  <input id="editRedStars" type="number" min="1" max="9" value="${cur.red.stars}" class="w-20 px-2.5 py-1.5 border border-slate-200 rounded-lg text-center font-bold" />
                </div>
              </div>
            </div>
            <div>
              <label class="block text-slate-500 mb-1">白因子 / 剧本因子（逗号分隔）</label>
              <input id="editWhiteFactors" type="text" value="${escapeHtml((cur.white || []).join(', '))}" class="w-full px-3 py-1.5 border border-slate-200 rounded-lg" />
            </div>
            <div class="flex justify-end gap-2 pt-1">
              <button id="btnSaveParent" class="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold">保存种马配置</button>
            </div>
          </div>
        </div>
      `);

      document.getElementById('editParentUmaId').addEventListener('change', (e) => {
        const u = getUmaById(e.target.value);
        const isBorrow = document.getElementById('editParentBorrow').checked;
        document.getElementById('editParentName').value = `${u.name}（${isBorrow ? '好友借用' : '自有'}）`;
      });

      document.querySelectorAll('[data-preset-parent]').forEach(btn => {
        btn.addEventListener('click', () => {
          prof.parents[idx] = JSON.parse(JSON.stringify(PRESET_PARENTS[Number(btn.dataset.presetParent)]));
          saveState();
          renderAll();
          closeModal();
          showToast(`已更新种马 ${idx + 1}`);
        });
      });

      document.getElementById('btnSaveParent').addEventListener('click', () => {
        const umaId = document.getElementById('editParentUmaId').value;
        const umaObj = getUmaById(umaId);
        const name = document.getElementById('editParentName').value.trim() || `${umaObj.name}（自有）`;
        const whiteRaw = document.getElementById('editWhiteFactors').value.trim();
        prof.parents[idx] = {
          id: cur.id || 'p_' + Date.now(),
          umaId,
          gp1Id: cur.gp1Id || 'spe',
          gp2Id: cur.gp2Id || 'teio',
          sharedG1: Math.max(0, Math.min(30, Number(document.getElementById('editParentG1').value) || 0)),
          name,
          img: umaObj.img || cur.img || (PRESET_PARENTS[0] && PRESET_PARENTS[0].img) || '',
          borrowed: document.getElementById('editParentBorrow').checked,
          blue: {
            stat: document.getElementById('editBlueStat').value,
            stars: Math.max(1, Math.min(9, Number(document.getElementById('editBlueStars').value) || 9))
          },
          red: {
            label: document.getElementById('editRedLabel').value,
            stars: Math.max(1, Math.min(9, Number(document.getElementById('editRedStars').value) || 6))
          },
          white: whiteRaw ? whiteRaw.split(/[,，]/).map(s => s.trim()).filter(Boolean) : []
        };
        saveState();
        renderAll();
        closeModal();
        showToast(`已保存种马 ${idx + 1}`);
      });
    }

    function openNewProfileModal() {
      const cur = getActiveProfile();
      openModal('新增配置方案', `
        <div class="space-y-4 text-xs">
          <div>
            <label class="block font-semibold text-slate-700 mb-1">配置名称</label>
            <input id="newProfName" type="text" placeholder="例如：小栗帽 · 国服英里大赛育成" class="w-full px-3 py-2 border border-slate-200 rounded-xl focus:outline-none focus:border-emerald-500" />
          </div>
          <div class="space-y-2">
            <div class="font-semibold text-slate-700">创建方式</div>
            <label class="flex items-center gap-2 p-2.5 rounded-xl border border-slate-200 cursor-pointer">
              <input type="radio" name="newProfMode" value="clone" checked class="text-emerald-600" />
              <span>基于当前配置「${escapeHtml(cur.name)}」复制一份</span>
            </label>
            <label class="flex items-center gap-2 p-2.5 rounded-xl border border-slate-200 cursor-pointer">
              <input type="radio" name="newProfMode" value="blank" class="text-emerald-600" />
              <span>使用国服 UAF 默认模板（北部玄驹 + 推荐策略）新建</span>
            </label>
          </div>
          <div class="flex justify-end gap-2 pt-2">
            <button id="btnConfirmNewProf" class="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold">创建并切换</button>
          </div>
        </div>
      `);

      document.getElementById('btnConfirmNewProf').addEventListener('click', () => {
        const name = document.getElementById('newProfName').value.trim() || `新配置 ${state.profiles.length + 1}`;
        const mode = document.querySelector('input[name="newProfMode"]:checked').value;
        const created = mode === 'clone'
          ? { ...JSON.parse(JSON.stringify(cur)), id: 'prof_' + Date.now(), name }
          : defaultProfile({ name });
        state.profiles.push(created);
        state.activeProfileId = created.id;
        saveState();
        renderAll();
        closeModal();
        showToast(`已新增配置：${name}`);
      });
    }

    function openManageProfileModal() {
      const cur = getActiveProfile();
      openModal('管理当前配置', `
        <div class="space-y-4 text-xs">
          <div>
            <label class="block font-semibold text-slate-700 mb-1">重命名配置</label>
            <div class="flex gap-2">
              <input id="renameProfInput" type="text" value="${escapeHtml(cur.name)}" class="flex-1 px-3 py-2 border border-slate-200 rounded-xl focus:outline-none focus:border-emerald-500" />
              <button id="btnDoRename" class="px-4 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-semibold">保存名称</button>
            </div>
          </div>
          <div class="pt-3 border-t border-slate-100 flex items-center justify-between">
            <div>
              <div class="font-semibold text-rose-700">删除此配置</div>
              <div class="text-slate-400 mt-0.5">${state.profiles.length <= 1 ? '至少保留 1 个配置方案' : '删除后无法恢复，可先导出 JSON 备份'}</div>
            </div>
            <button id="btnDoDelete" ${state.profiles.length <= 1 ? 'disabled' : ''} class="px-3.5 py-2 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 font-semibold disabled:opacity-40 disabled:cursor-not-allowed">删除配置</button>
          </div>
        </div>
      `);

      document.getElementById('btnDoRename').addEventListener('click', () => {
        const val = document.getElementById('renameProfInput').value.trim();
        if (!val) { showToast('名称不能为空'); return; }
        cur.name = val;
        saveState();
        renderAll();
        closeModal();
        showToast('配置名称已更新');
      });

      document.getElementById('btnDoDelete').addEventListener('click', () => {
        if (state.profiles.length <= 1) return;
        openConfirmActionModal({
          title: '确认删除配置',
          message: `确定永久删除配置「${cur.name}」吗？建议先导出 JSON 备份，删除后仅可通过「撤销」恢复最近一步。`,
          confirmText: '确认删除',
          tone: 'red',
          onConfirm: () => {
            state.profiles = state.profiles.filter(p => p.id !== cur.id);
            state.activeProfileId = state.profiles[0].id;
            saveState();
            renderAll();
            showToast('已删除配置', 'pout');
          }
        });
      });
    }

    // ================= 运行监控图表与模拟 =================
    const BENCHMARK_SNAPSHOT = {
      turn: 77,
      finished: true,
      date: '已安全停手 (career_finished)',
      stats: [1364, 1129, 1270, 1337, 1187],
      pt: 3341,
      uaf: [352, 320, 335],
      fanVerify: 'PASS',
      runVerify: '待核验（未落盘T77）',
      logs: [
        `---------------- 回合 76 → 77（URA决胜系列赛 决胜 · 已安全停手） ----------------\n  读数：剩余 0 · U.A.F. URA · 技能Pt 3341 · 体力 68.4%\n  五维：1364/1129/1270/1337/1187（总 6287）\n  大会：5/5 全部 15/15 满贯 · 友人 5/5 已走完\n  粉丝策略校验：verify_fan_plan_log PASS (0 err)\n  整局日志校验：_verify_run 待执行（turn 77 仅识别终局状态，未单独落盘回合记录）\n  状态：turn 77 赛后识别「培育结束确认」→ 安全停手 (career_finished)`
      ]
    };

    let simState = JSON.parse(JSON.stringify(BENCHMARK_SNAPSHOT));
    let statsChart = null;

    const barValueLabelsPlugin = {
      id: 'barValueLabels',
      afterDatasetsDraw(chart) {
        const { ctx } = chart;
        ctx.save();
        ctx.font = '700 11px ui-monospace, SFMono-Regular, Menlo, monospace';
        ctx.fillStyle = '#334155';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'bottom';
        const meta = chart.getDatasetMeta(0);
        meta.data.forEach((bar, i) => {
          const val = chart.data.datasets[0].data[i];
          if (val !== undefined && val !== null) {
            ctx.fillText(String(val), bar.x, bar.y - 5);
          }
        });
        ctx.restore();
      }
    };

    function initOrUpdateChart() {
      if (typeof Chart === 'undefined') return;
      const ctx = document.getElementById('statsChart');
      if (!ctx) return;
      const sum = simState.stats.reduce((a, b) => a + b, 0);
      const isDone = !!simState.finished || simState.turn >= 77;
      const turnEl = document.getElementById('monTurnVal');
      const dateEl = document.getElementById('monDateVal');
      turnEl.textContent = isDone ? '已完成 77 / 77' : `进行中 · 回合 ${simState.turn} / 77`;
      turnEl.className = `text-lg font-bold mt-1 ${isDone ? 'text-emerald-700' : 'text-slate-900'}`;
      dateEl.textContent = isDone ? '已安全停手 (career_finished)' : simState.date;
      document.getElementById('monStatSum').textContent = sum.toLocaleString();
      document.getElementById('monStatDetail').textContent = simState.stats.join('/');
      document.getElementById('monSkillPt').textContent = simState.pt.toLocaleString();
      document.getElementById('uafBlueLv').textContent = `Lv ${simState.uaf[0]}`;
      document.getElementById('uafRedLv').textContent = `Lv ${simState.uaf[1]}`;
      document.getElementById('uafYellowLv').textContent = `Lv ${simState.uaf[2]}`;
      document.getElementById('turnLogOutput').textContent = simState.logs.join('\n\n');

      // 补全运行监控实时态势卡
      const remainTurns = Math.max(0, 77 - simState.turn);
      const uafRemain = isDone ? 0 : Math.max(0, 5 - Math.floor(simState.turn / 15));
      const elGoal = document.getElementById('monCurrentGoal');
      const elFans = document.getElementById('monFansStatus');
      const elRem = document.getElementById('monRemainInfo');
      const elEm = document.getElementById('monEnergyMood');
      const elAct = document.getElementById('monCurrentAction');
      const elStop = document.getElementById('monStopReason');
      const elEta = document.getElementById('monEtaBadge');
      if (elGoal) elGoal.textContent = isDone ? 'URA决胜系列赛 · 决胜（目标第1）' : `${simState.date} · 目标育成中`;
      if (elFans) elFans.textContent = isDone ? '312,400 · 已达标' : `${(3200 + simState.turn * 3800).toLocaleString()} / 目标进行中`;
      if (elRem) elRem.textContent = `剩 ${remainTurns} 回合 · U.A.F. 剩 ${uafRemain} 场`;
      if (elEm) elEm.textContent = isDone ? '68.4% · 绝佳 ↑↑' : `${55 + (simState.turn * 7) % 40}% · 绝佳 ↑↑`;
      if (elAct) elAct.textContent = isDone ? '识别培育结束确认 → 安全停手' : '训练决策评估中（UmaAi）';
      if (elStop) elStop.textContent = isDone ? '无异常 · 正常终局停手' : '无错误记录';
      if (elEta) elEta.textContent = isDone ? '预计结束：本局已完成' : `预计结束：约 ${Math.max(1, Math.round(remainTurns * 0.25))} 分钟`;
      const elLastDec = document.getElementById('monLastDecision');
      const elDateTurn = document.getElementById('monDateTurnCompact');
      const elRetry = document.getElementById('monRetryCount');
      if (elLastDec) elLastDec.textContent = isDone ? '识别终局确认 → 安全停手' : '对比训练收益 → 选速度(+38)';
      if (elDateTurn) elDateTurn.textContent = `${isDone ? '第3年 URA决胜' : simState.date} · ${simState.turn}/77`;
      if (elRetry) elRetry.textContent = `${simState.retryCount || 0} 次`;
      if (logFollowEnabled) {
        const logPre = document.getElementById('turnLogOutput');
        if (logPre) logPre.scrollTop = logPre.scrollHeight;
      }
      if (typeof syncFinishedBanner === 'function') syncFinishedBanner();
      updateGlobalHeaderStatus();

      const fanBadge = document.getElementById('monFanVerifyBadge');
      const runBadge = document.getElementById('monRunVerifyBadge');
      if (fanBadge) {
        fanBadge.textContent = simState.fanVerify || 'PASS';
      }
      if (runBadge) {
        runBadge.textContent = simState.runVerify || (isDone ? '待核验（未落盘T77）' : '育成中未校验');
      }

      const maxStat = Math.max(1500, ...simState.stats.map(v => Math.ceil(v / 300) * 300));

      if (statsChart) {
        statsChart.data.datasets[0].data = [...simState.stats];
        statsChart.options.scales.y.max = maxStat;
        statsChart.resize();
        statsChart.update();
        return;
      }

      statsChart = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: ['速度', '耐力', '力量', '根性', '智力'],
          datasets: [{
            label: '当前属性值',
            data: [...simState.stats],
            backgroundColor: ['#3b82f6', '#ef4444', '#f59e0b', '#ec4899', '#10b981'],
            borderRadius: 8,
            maxBarThickness: 44
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          layout: { padding: { top: 20 } },
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                label: (c) => `当前值：${c.parsed.y}`
              }
            }
          },
          scales: {
            y: {
              beginAtZero: true,
              min: 0,
              max: maxStat,
              ticks: {
                stepSize: 300,
                color: '#64748b',
                font: { size: 11 }
              },
              grid: { color: '#f1f5f9' }
            },
            x: { grid: { display: false } }
          }
        },
        plugins: [barValueLabelsPlugin]
      });
    }

    document.getElementById('btnSimStep').addEventListener('click', () => {
      if (simState.finished || simState.turn >= 77) {
        simState = {
          turn: 1, finished: false, date: '新手级 7月前半', stats: [260, 185, 220, 210, 195], pt: 180, uaf: [18, 12, 24], fanVerify: '进行中', runVerify: '育成中未校验', logs: []
        };
      } else {
        simState.turn += 1;
        if (simState.turn >= 77) {
          simState.finished = true;
          simState.fanVerify = 'PASS';
          simState.runVerify = '待核验（未落盘T77）';
        }
        const gains = [24, 14, 18, 16, 15].map(g => g + Math.floor(Math.random() * 14));
        simState.stats = simState.stats.map((v, i) => Math.min(1600, v + gains[i]));
        simState.pt += 35 + Math.floor(Math.random() * 25);
        simState.uaf = simState.uaf.map(v => v + Math.floor(Math.random() * 8));
        simState.date = simState.turn <= 23 ? '新手级 育成中' : simState.turn <= 47 ? '经典级 育成中' : simState.turn <= 71 ? '资深级 育成中' : 'URA决胜系列赛';
      }
      const actions = ['速', '耐', '力', '根', '智'];
      const pick = actions[simState.turn % 5];
      const entry =
        `---------------- 回合 ${simState.turn}（${simState.date}） ----------------\n` +
        `  读数：技能Pt ${simState.pt} · 体力 ${55 + (simState.turn * 7) % 40}%\n` +
        `  五维：${simState.stats.join('/')}（总 ${simState.stats.reduce((a, b) => a + b, 0)}）\n` +
        `  UmaAi：推荐 ${pick} · MC 相谈 无 · 执行：确认缎带命中并训练`;
      simState.logs.unshift(entry);
      initOrUpdateChart();
    });

    document.getElementById('btnSimReset').addEventListener('click', () => {
      simState = JSON.parse(JSON.stringify(BENCHMARK_SNAPSHOT));
      initOrUpdateChart();
      showToast('已恢复参考快照 20261217_newcareer3');
    });

    // ================= Tab 切换 =================
    function switchTab(tabName, save = true) {
      state.activeTab = tabName;
      if (save) saveState();
      document.querySelectorAll('.tab-panel').forEach(p => {
        p.classList.toggle('hidden', p.id !== `tab-${tabName}`);
      });
      document.querySelectorAll('[data-tab]').forEach(btn => {
        const isActive = btn.dataset.tab === tabName;
        btn.classList.toggle('active', isActive);
        if (!isActive) btn.classList.add('text-slate-600');
        else btn.classList.remove('text-slate-600');
      });
      if (tabName === 'monitor') {
        setTimeout(initOrUpdateChart, 30);
      }
    }

    document.querySelectorAll('[data-tab]').forEach(btn => {
      btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });

    // ================= 事件绑定 =================
    function handleServerSwitch(nextServer, selectEl) {
      if (nextServer === state.env.server) return;
      const label = nextServer === 'cn' ? '国服《闪耀！优俊少女》（主目标）' : '台服《賽馬娘Pretty Derby》（测试环境）';
      openConfirmActionModal({
        title: '确认切换目标区服',
        message: `确定将运行区服切换为「${label}」吗？请确认模拟器内启动的游戏客户端与目标区服一致。`,
        confirmText: '确认切换',
        tone: 'amber',
        onCancel: () => {
          if (selectEl) selectEl.value = state.env.server;
        },
        onConfirm: () => {
          state.env.server = nextServer;
          saveState();
          renderAll();
          showToast(nextServer === 'cn' ? '已切换至国服（主目标）' : '已切换至台服（测试环境）');
        }
      });
    }
    document.getElementById('headerServerSelect').addEventListener('change', (e) => handleServerSwitch(e.target.value, e.target));
    document.getElementById('envServer').addEventListener('change', (e) => handleServerSwitch(e.target.value, e.target));

    document.getElementById('profileSelect').addEventListener('change', (e) => {
      state.activeProfileId = e.target.value;
      saveState();
      renderAll();
      showToast('已切换配置方案');
    });

    document.getElementById('btnNewProfile').addEventListener('click', openNewProfileModal);
    document.getElementById('btnManageProfile').addEventListener('click', openManageProfileModal);
    document.getElementById('btnSelectUma').addEventListener('click', openUmaModal);
    document.getElementById('umaHeroCard').addEventListener('click', openUmaModal);
    document.getElementById('btnSwapFriendHighlight').addEventListener('click', () => openCardPickerModal(5));
    document.getElementById('btnCopyDeckSlot').addEventListener('click', openCopyDeckSlotModal);

    document.getElementById('btnOpenAllCardEvents').addEventListener('click', () => {
      switchTab('strategy');
      showToast('已定位到协助卡事件固定选项');
    });

    document.getElementById('btnResetDeckEvents').addEventListener('click', () => {
      const prof = getActiveProfile();
      const deckCards = getCurrentDeckPreset(prof).cards;
      deckCards.forEach(s => {
        if (prof.cardEventChoices) delete prof.cardEventChoices[s.cardId];
      });
      saveState();
      renderOverview(prof);
      renderStrategy(prof);
      showToast('当前卡组事件已全部恢复默认');
    });

    document.getElementById('deckSlotNameInput').addEventListener('input', (e) => {
      const prof = getActiveProfile();
      getCurrentDeckPreset(prof).name = e.target.value;
      saveState();
    });

    // 育成状态机：'idle'（就绪） | 'running'（运行中） | 'paused'（已暂停） | 'finished'（已完成/已安全停手）
    let careerRunState = 'idle';

    function updateGlobalHeaderStatus() {
      const dot = document.getElementById('globalRunDot');
      const badge = document.getElementById('globalRunStateBadge');
      const turnEl = document.getElementById('globalRunTurnText');
      const goalEl = document.getElementById('globalRunGoalText');
      if (!dot || !badge) return;

      const map = {
        idle:     { text: '就绪',   dot: 'bg-emerald-500',               cls: 'bg-emerald-100 text-emerald-800' },
        running:  { text: '运行中', dot: 'bg-emerald-500 animate-pulse', cls: 'bg-emerald-600 text-white' },
        paused:   { text: '已暂停', dot: 'bg-amber-500',                 cls: 'bg-amber-100 text-amber-800' },
        finished: { text: '已完成', dot: 'bg-sky-500',                   cls: 'bg-sky-100 text-sky-800' },
        error:    { text: '错误',   dot: 'bg-red-600 animate-pulse',     cls: 'bg-red-100 text-red-700' }
      };
      const cfg = map[careerRunState] || map.idle;
      dot.className = `w-2.5 h-2.5 rounded-full shrink-0 ${cfg.dot}`;
      badge.className = `px-1.5 py-0.5 rounded-md text-[11px] font-extrabold shrink-0 ${cfg.cls}`;
      badge.textContent = cfg.text;
      if (turnEl) turnEl.textContent = `回合 ${simState.turn}/77`;
      if (goalEl) goalEl.textContent = simState.finished ? '目标：URA决胜系列赛 · 已安全停手' : `目标：${simState.date}`;
    }

    function updateCareerControlUI() {
      const btnStart = document.getElementById('btnStartCareer');
      const btnStartLabel = document.getElementById('btnStartCareerLabel');
      const btnStop = document.getElementById('btnStopCareer');
      const btnStopLabel = document.getElementById('btnStopCareerLabel');
      const btnResume = document.getElementById('btnResumeCareer');
      const statusText = document.getElementById('heroEngineStatusText');
      const dot = document.getElementById('heroEngineDot');
      const mascotImg = document.getElementById('heroEngineMascotImg');
      const prof = getActiveProfile();
      const loops = prof.run.loopCount || 1;
      const tpMap = { none: '不自动回复', bottle: '优先体力药', jewel: '体力药+萝卜' };
      const tpText = tpMap[(prof.strategy && prof.strategy.tpRefill) || 'none'] || '不自动回复';

      if (careerRunState === 'running') {
        btnStart.disabled = true;
        btnStartLabel.textContent = '育成运行中';
        btnResume.disabled = true;
        btnStop.disabled = false;
        btnStopLabel.textContent = '暂停 / 停止';
        dot.className = 'w-2 h-2 rounded-full bg-emerald-500 animate-pulse';
        statusText.textContent = `育成运行中 · 连续 ${loops} 局 · 回复TP：${tpText}`;
        const exp = MASCOT_EXPRESSIONS.find(e => e.key === 'excited');
        if (exp && mascotImg) mascotImg.src = exp.img;
      } else if (careerRunState === 'paused') {
        btnStart.disabled = true;
        btnStartLabel.textContent = '启动育成';
        btnResume.disabled = false;
        btnStop.disabled = false;
        btnStopLabel.textContent = '终止本局';
        dot.className = 'w-2 h-2 rounded-full bg-amber-500';
        statusText.textContent = '已暂停育成 · 可点击「继续育成」恢复，或「终止本局」结束';
        const exp = MASCOT_EXPRESSIONS.find(e => e.key === 'pout');
        if (exp && mascotImg) mascotImg.src = exp.img;
      } else if (careerRunState === 'finished') {
        btnStart.disabled = false;
        btnStartLabel.textContent = '开始下一局';
        btnResume.disabled = true;
        btnStop.disabled = true;
        btnStopLabel.textContent = '停止育成';
        dot.className = 'w-2 h-2 rounded-full bg-sky-500';
        statusText.textContent = '本局已完成 / 已安全停手 · 点击「开始下一局」开启新一轮育成';
        const exp = MASCOT_EXPRESSIONS.find(e => e.key === 'sparkle');
        if (exp && mascotImg) mascotImg.src = exp.img;
      } else {
        // idle（就绪）：仅启用“启动育成”
        btnStart.disabled = false;
        btnStartLabel.textContent = '启动育成';
        btnResume.disabled = true;
        btnStop.disabled = true;
        btnStopLabel.textContent = '停止育成';
        dot.className = 'w-2 h-2 rounded-full bg-emerald-500';
        statusText.textContent = '星冕引擎已就绪 · 点击「启动育成」即可开跑';
        const exp = MASCOT_EXPRESSIONS.find(e => e.key === 'wink');
        if (exp && mascotImg) mascotImg.src = exp.img;
      }
    }

    function openStopConfirmModal() {
      const isRunning = careerRunState === 'running';
      openModal('确认停止 / 暂停育成', `
        <div class="space-y-4 text-xs">
          <div class="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-900 flex items-start gap-2.5">
            <i data-lucide="triangle-alert" class="w-4 h-4 text-red-600 shrink-0 mt-0.5"></i>
            <div class="space-y-1">
              <div class="font-bold">危险操作二次确认</div>
              <p class="text-[11px] leading-relaxed text-red-800">${isRunning
                ? '你可以选择「暂停育成」以保留当前回合进度（稍后可点继续育成），或「确认终止本局」立即结束当前自动化流程。'
                : '确认终止后将结束本局自动化任务并标记为已安全停手，无法再通过「继续育成」恢复本局。'}</p>
            </div>
          </div>
          <div class="flex flex-wrap justify-end gap-2 pt-1">
            <button id="btnCancelStopModal" type="button" class="px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold transition">取消</button>
            ${isRunning ? '<button id="btnConfirmPauseCareer" type="button" class="px-3.5 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-white font-semibold transition">暂停育成（可继续）</button>' : ''}
            <button id="btnConfirmTerminateCareer" type="button" class="px-3.5 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-white font-bold transition shadow-sm">确认终止本局</button>
          </div>
        </div>
      `);
      document.getElementById('btnCancelStopModal').addEventListener('click', closeModal);
      const pauseBtn = document.getElementById('btnConfirmPauseCareer');
      if (pauseBtn) {
        pauseBtn.addEventListener('click', () => {
          careerRunState = 'paused';
          updateCareerControlUI();
          updateGlobalHeaderStatus();
          closeModal();
          setMascotExpression('pout', '已暂停育成，随时可以点「继续育成」接着跑哦～');
          showToast('已暂停育成（进度已保留）', 'pout');
        });
      }
      document.getElementById('btnConfirmTerminateCareer').addEventListener('click', () => {
        careerRunState = 'finished';
        updateCareerControlUI();
        updateGlobalHeaderStatus();
        closeModal();
        setMascotExpression('sparkle', '本局已安全停手！准备好后点「开始下一局」吧～');
        showToast('已安全终止本局育成', 'pout');
      });
    }

    document.getElementById('btnStartCareer').addEventListener('click', () => {
      openPreflightCheckModal(() => {
        const wasFinished = careerRunState === 'finished';
        careerRunState = 'running';
        simState.finished = false;
        updateCareerControlUI();
        updateGlobalHeaderStatus();
        syncFinishedBanner();
        switchTab('monitor');
        const prof = getActiveProfile();
        const loops = prof.run.loopCount || 1;
        setMascotExpression('excited', wasFinished
          ? `开始下一局！预检全通过，已切至运行监控（连续 ${loops} 局）！`
          : `启动育成！预检全通过，已自动切至运行监控（连续 ${loops} 局）！`);
        showToast(wasFinished ? `已开启下一局育成（连续 ${loops} 局）` : `已启动育成，自动切至运行监控`, 'excited');
      });
    });

    document.getElementById('btnStopCareer').addEventListener('click', () => {
      if (careerRunState === 'running' || careerRunState === 'paused') {
        openStopConfirmModal();
      }
    });

    document.getElementById('btnResumeCareer').addEventListener('click', () => {
      if (careerRunState !== 'paused') return;
      careerRunState = 'running';
      updateCareerControlUI();
      updateGlobalHeaderStatus();
      switchTab('monitor');
      setMascotExpression('starry', '继续育成！已切回运行监控接管当前进度！');
      showToast('已继续当前育成进度', 'starry');
    });

    // 导出 / 导入 JSON
    document.getElementById('btnExportJson').addEventListener('click', () => {
      const prof = getActiveProfile();
      const payload = { exportedAt: new Date().toISOString(), profile: prof, env: state.env };
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `crownstride_${prof.name.replace(/[^\w\u4e00-\u9fa5-]+/g, '_')}.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('已导出配置 JSON');
    });

    document.getElementById('btnImportJson').addEventListener('click', () => {
      document.getElementById('importFileInput').click();
    });

    document.getElementById('importFileInput').addEventListener('change', (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const data = JSON.parse(reader.result);
          const imported = data.profile || data;
          if (!imported || !imported.name) {
            showToast('JSON 格式不匹配星冕配置');
            return;
          }
          openImportDiffModal(imported, data.env);
        } catch (err) {
          showToast('JSON 解析失败');
        }
      };
      reader.readAsText(file);
      e.target.value = '';
    });

    ['inputLoopCount', 'inputRunName', 'chkInitDeck', 'chkInitApt', 'chkAutoSettle', 'chkSaveScreenshots'].forEach(id => {
      const el = document.getElementById(id);
      if (!el) return;
      const evt = el.type === 'checkbox' ? 'change' : 'input';
      el.addEventListener(evt, () => {
        const prof = getActiveProfile();
        prof.run.loopCount = Math.max(1, Math.min(99, Number(document.getElementById('inputLoopCount').value) || 1));
        prof.run.runName = document.getElementById('inputRunName').value.trim();
        prof.run.initDeck = document.getElementById('chkInitDeck').checked;
        prof.run.initApt = document.getElementById('chkInitApt').checked;
        const asEl = document.getElementById('chkAutoSettle');
        if (asEl) {
          prof.run.autoSettle = asEl.checked;
          prof.strategy.stopAtEnd = !asEl.checked;
        }
        const ssEl = document.getElementById('chkSaveScreenshots');
        if (ssEl) {
          prof.run.saveScreenshots = ssEl.checked;
        }
        saveState();
        renderOverview(prof);
        renderStrategy(prof);
      });
    });

      const btnAddRaceEl = document.getElementById('btnAddRace');
      if (btnAddRaceEl) btnAddRaceEl.addEventListener('click', () => {
      const inp = document.getElementById('inputAddRace');
      const val = inp.value.trim();
      if (!val) return;
      const prof = getActiveProfile();
      prof.strategy.customRaces = prof.strategy.customRaces || [];
      if (!prof.strategy.customRaces.includes(val)) {
        prof.strategy.customRaces.push(val);
        saveState();
        renderStrategy(prof);
        showToast(`已预约赛事：${val}`);
      }
      inp.value = '';
    });

    const strategyBindings = [
      ['strEventDefaultPolicy', 'eventDefaultPolicy', 'value'],
      ['strFanEnabled', 'fanEnabled', 'checked'],
      ['strG1Thresh', 'g1Thresh', 'number'],
      ['strFallbackThresh', 'fallbackThresh', 'number'],
      ['strLastTurnMust', 'lastTurnMust', 'checked'],
      ['strSkipOp', 'skipOp', 'checked'],
      ['strHiddenPriority', 'hiddenPriority', 'checked'],
      ['strMinApt', 'minApt', 'value'],
      ['strConsultMargin', 'consultMargin', 'number'],
      ['strSamples', 'samples', 'number'],
      ['strSkillPtMode', 'skillPtMode', 'value'],
      ['strAlarmLimit', 'alarmLimit', 'number'],
      ['strTpRefill', 'tpRefill', 'value'],
      ['strFriendCapTrain', 'friendCapTrain', 'checked'],
      ['strAutoBlockers', 'autoBlockers', 'checked'],
      ['strStopAtEnd', 'stopAtEnd', 'checked']
    ];
    strategyBindings.forEach(([elId, key, kind]) => {
      const el = document.getElementById(elId);
      if (!el) return;
      const evt = kind === 'checked' || el.tagName === 'SELECT' ? 'change' : 'input';
      el.addEventListener(evt, () => {
        const prof = getActiveProfile();
        prof.strategy[key] = kind === 'checked' ? el.checked : kind === 'number' ? Number(el.value) : el.value;
        if (key === 'stopAtEnd') {
          prof.run.autoSettle = !el.checked;
        }
        saveState();
        renderStrategy(prof);
        renderOverview(prof);
        renderHeaderAndSidebar(prof);
      });
    });

    const advancedBindings = [
      ['advHomeThresh', 'homeThresh', 'number'],
      ['advRaceThresh', 'raceThresh', 'number'],
      ['advBuffThresh', 'buffThresh', 'number'],
      ['advMultiScaleOcr', 'multiScaleOcr', 'checked'],
      ['advStatGuard', 'statGuard', 'checked'],
      ['advEventPolicy', 'eventPolicy', 'value'],
      ['advUnknownAction', 'unknownAction', 'value'],
      ['advMaxFailRate', 'maxFailRate', 'number'],
      ['advConnectTimeout', 'connectTimeout', 'number'],
      ['advSkipRaceAnim', 'skipRaceAnim', 'checked'],
      ['advAutoInfirmary', 'autoInfirmary', 'checked'],
      ['advSaveShots', 'saveShots', 'checked'],
      ['advAutoZip', 'autoZip', 'checked'],
      ['advAutoVerify', 'autoVerify', 'checked']
    ];
    advancedBindings.forEach(([elId, key, kind]) => {
      const el = document.getElementById(elId);
      const evt = kind === 'checked' || el.tagName === 'SELECT' ? 'change' : 'input';
      el.addEventListener(evt, () => {
        const prof = getActiveProfile();
        prof.advanced[key] = kind === 'checked' ? el.checked : kind === 'number' ? Number(el.value) : el.value;
        saveState();
      });
    });

    document.getElementById('btnAddKv').addEventListener('click', () => {
      const k = document.getElementById('newKvKey').value.trim();
      const v = document.getElementById('newKvVal').value.trim();
      if (!k) { showToast('请输入参数名'); return; }
      const prof = getActiveProfile();
      prof.advanced.customParams = prof.advanced.customParams || [];
      prof.advanced.customParams.push({ key: k, value: v || 'true' });
      document.getElementById('newKvKey').value = '';
      document.getElementById('newKvVal').value = '';
      saveState();
      renderAdvanced(prof);
      showToast(`已添加扩展参数：${k}`);
    });

    [
      ['envDevice', 'device']
    ].forEach(([elId, key]) => {
      document.getElementById(elId).addEventListener('input', (e) => {
        state.env[key] = e.target.value;
        saveState();
        renderTools();
        renderOverview(getActiveProfile());
        renderHeaderAndSidebar(getActiveProfile());
      });
    });

    function escapeHtml(str) {
      return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }

    // ================= 星冕看板娘（12 款专属表情动态互动） =================
    const MASCOT_EXPRESSIONS = [
      { key: 'happy',   label: '开心微笑', img: 'assets/asset_03_e209a7291a05.webp',   line: '今天也一起向着冠军草道冲刺吧！' },
      { key: 'wink',    label: '比耶眨眼', img: 'assets/asset_04_e297a61c64ae.webp',    line: '卡组和种马都配好啦，这把稳了～' },
      { key: 'starry',  label: '星星眼',   img: 'assets/asset_02_e3afd9d22d8f.webp',  line: '启动命令已就绪！准备开启全自动 UAF 冲分！' },
      { key: 'sparkle', label: '闪闪发光', img: 'assets/asset_06_91d9c212e4f7.webp', line: '哇！双圈相性 ◎ 达成，继承一定超顺！' },
      { key: 'excited', label: '满怀期待', img: 'assets/asset_08_cafbc65e6070.webp', line: '模拟监控运行中，全员 5/5 竞技冲鸭！' },
      { key: 'smug',    label: '得意坏笑', img: 'assets/asset_07_457bf7b60993.webp',    line: '哼哼，固定事件选项锁死，再也不怕点错啦！' },
      { key: 'snack',   label: '干饭摸鱼', img: 'assets/asset_30_956d7b19e77a.webp',   line: '咔嚓咔嚓…趁自动跑图的时候偷吃一口点心～' },
      { key: 'blush',   label: '害羞脸红', img: 'assets/asset_31_f62fd51cd57d.webp',   line: '被、被训练员一直点着看会害羞的啦…' },
      { key: 'pout',    label: '鼓腮督促', img: 'assets/asset_32_f6ad1f8aebb8.webp',    line: '唔，相性还没到 ◎ 线哦，要不要再调调种马？' },
      { key: 'shock',   label: '惊吓提醒', img: 'assets/asset_33_7aad753b6b35.webp',   line: '呀！检测到同名种马或相性偏低，快检查一下！' },
      { key: 'cry',     label: '委屈哭哭', img: 'assets/asset_29_300f5e2793e0.webp',     line: '呜呜…事件选项被重置啦，要重新配置吗？' },
      { key: 'sleepy',  label: '挂机打盹', img: 'assets/asset_34_c5d99d415a34.webp',  line: '呼噜…挂机交给我，训练员放心去休息吧…' }
    ];

    let currentMascotIdx = 0;

    function setMascotExpression(key, customLine) {
      const idx = MASCOT_EXPRESSIONS.findIndex(e => e.key === key);
      const expr = idx >= 0 ? MASCOT_EXPRESSIONS[idx] : MASCOT_EXPRESSIONS[0];
      currentMascotIdx = idx >= 0 ? idx : 0;
      const sideImg = document.getElementById('sidebarMascotImg');
      const headImg = document.getElementById('headerMascotImg');
      const moodEl = document.getElementById('mascotMoodTag');
      const speechEl = document.getElementById('mascotSpeech');
      if (sideImg) sideImg.src = expr.img;
      if (headImg) headImg.src = expr.img;
      if (moodEl) moodEl.textContent = expr.label;
      if (speechEl) speechEl.textContent = customLine || expr.line;
    }

    function cycleMascotExpression() {
      currentMascotIdx = (currentMascotIdx + 1) % MASCOT_EXPRESSIONS.length;
      const expr = MASCOT_EXPRESSIONS[currentMascotIdx];
      setMascotExpression(expr.key, expr.line);
    }

    function openMascotGalleryModal() {
      openModal('星冕助手 · 12 款专属表情面板', `
        <div class="space-y-3 text-xs">
          <p class="text-stone-500">点击任意表情即可立刻切换侧边栏与顶部徽章的看板娘状态：</p>
          <div class="grid grid-cols-3 sm:grid-cols-4 gap-2.5">
            ${MASCOT_EXPRESSIONS.map(e => `
              <button data-pick-mascot="${e.key}" class="p-2.5 rounded-xl border border-amber-200/80 hover:border-rose-400 bg-gradient-to-b from-white to-amber-50/40 flex flex-col items-center gap-1.5 transition hover:-translate-y-0.5">
                <img src="${e.img}" alt="${escapeHtml(e.label)}" class="w-16 h-16 object-contain" />
                <span class="font-bold text-stone-700">${escapeHtml(e.label)}</span>
              </button>
            `).join('')}
          </div>
        </div>
      `);
      document.querySelectorAll('[data-pick-mascot]').forEach(btn => {
        btn.addEventListener('click', () => {
          setMascotExpression(btn.dataset.pickMascot);
          closeModal();
          showToast('已切换看板娘表情');
        });
      });
    }

    function applyBrandName() {
      const name = state.brandName || '星冕 · CrownStride';
      const el = document.getElementById('brandTitleText');
      if (el) el.textContent = name;
      document.title = `${name} — 国服《闪耀！优俊少女》专属智驾育成台`;
    }

    function openBrandNameModal() {
      const cur = state.brandName || '星冕 · CrownStride';
      openModal('自定义你的专属控制台名称', `
        <div class="space-y-4 text-xs">
          <div>
            <label class="block font-semibold text-stone-700 mb-1">控制台名称</label>
            <input id="inputBrandName" type="text" value="${escapeHtml(cur)}" placeholder="例如：星冕 · CrownStride" class="w-full px-3 py-2 border border-amber-200 rounded-xl focus:outline-none focus:border-rose-500 font-semibold text-stone-800" />
          </div>
          <div class="space-y-1.5">
            <div class="text-stone-500">灵感推荐（点击即填）：</div>
            <div class="flex flex-wrap gap-1.5">
              ${['星冕 · CrownStride', '赤冕疾风 · CrimsonDash', '冠羽领航 · TurfCrown', '辉蹄星轨 · StarHoof'].map(s => `
                <button data-brand-preset="${escapeHtml(s)}" class="px-2.5 py-1 rounded-lg bg-amber-50 hover:bg-rose-50 border border-amber-200 text-stone-700 font-medium transition">${escapeHtml(s)}</button>
              `).join('')}
            </div>
          </div>
          <div class="flex justify-end gap-2 pt-1">
            <button id="btnSaveBrandName" class="px-4 py-2 rounded-xl bg-gradient-to-r from-rose-600 to-amber-600 hover:from-rose-700 hover:to-amber-700 text-white font-semibold">保存名称</button>
          </div>
        </div>
      `);
      document.querySelectorAll('[data-brand-preset]').forEach(b => {
        b.addEventListener('click', () => {
          document.getElementById('inputBrandName').value = b.dataset.brandPreset;
        });
      });
      document.getElementById('btnSaveBrandName').addEventListener('click', () => {
        const val = document.getElementById('inputBrandName').value.trim();
        if (!val) return;
        state.brandName = val;
        saveState();
        applyBrandName();
        setMascotExpression('sparkle', `新名字「${val}」超有气势！`);
        closeModal();
        showToast(`已更名为：${val}`);
      });
    }

    document.getElementById('btnMascotCycle').addEventListener('click', cycleMascotExpression);
    document.getElementById('btnBrandMascot').addEventListener('click', cycleMascotExpression);
    document.getElementById('btnOpenMascotGallery').addEventListener('click', openMascotGalleryModal);
    document.getElementById('btnEditBrandName').addEventListener('click', openBrandNameModal);

    // 回复TP切换同步更新状态条
    document.getElementById('strTpRefill').addEventListener('change', () => {
      updateCareerControlUI();
    });
    // 初始化育成控制按钮状态
    updateCareerControlUI();
    document.getElementById('btnResetDeckEvents').addEventListener('click', () => {
      setMascotExpression('cry', '当前卡组事件已全部恢复默认啦～');
    });

    applyBrandName();

    // ================= 开幕动画控制（点击中间头像或跳过按钮进入软件） =================
    let splashHideTimer = null;

    function closeOpeningSplash(withCheer = false) {
      const el = document.getElementById('openingSplash');
      if (!el || el.classList.contains('splash-hide')) return;
      clearTimeout(splashHideTimer);

      const imgEl = document.getElementById('splashMascotImg');
      const greetEl = document.getElementById('splashGreeting');
      const sparkle = MASCOT_EXPRESSIONS.find(e => e.key === 'sparkle');

      if (withCheer) {
        if (imgEl && sparkle) imgEl.src = sparkle.img;
        if (greetEl) greetEl.textContent = '出发！冠军草道见～';
        splashHideTimer = setTimeout(() => {
          el.classList.add('splash-hide');
          splashHideTimer = setTimeout(() => {
            el.style.display = 'none';
          }, 520);
        }, 260);
      } else {
        el.classList.add('splash-hide');
        splashHideTimer = setTimeout(() => {
          el.style.display = 'none';
        }, 520);
      }
    }

    function playOpeningSplash() {
      const el = document.getElementById('openingSplash');
      if (!el) return;
      clearTimeout(splashHideTimer);

      const brand = state.brandName || '星冕 · CrownStride';
      const titleEl = document.getElementById('splashBrandTitle');
      if (titleEl) titleEl.textContent = brand;

      const imgEl = document.getElementById('splashMascotImg');
      const greetEl = document.getElementById('splashGreeting');
      const starry = MASCOT_EXPRESSIONS.find(e => e.key === 'starry');
      if (imgEl && starry) imgEl.src = starry.img;
      if (greetEl) greetEl.textContent = '欢迎回来，训练员！点击中间头像即可进入控制台～';

      el.style.display = 'flex';
      el.classList.remove('splash-hide');
    }

    const enterAvatarBtn = document.getElementById('btnEnterApp');
    enterAvatarBtn.addEventListener('click', () => closeOpeningSplash(true));
    enterAvatarBtn.addEventListener('mouseenter', () => {
      const imgEl = document.getElementById('splashMascotImg');
      const sparkle = MASCOT_EXPRESSIONS.find(e => e.key === 'sparkle');
      if (imgEl && sparkle) imgEl.src = sparkle.img;
    });
    enterAvatarBtn.addEventListener('mouseleave', () => {
      const el = document.getElementById('openingSplash');
      if (el && el.classList.contains('splash-hide')) return;
      const imgEl = document.getElementById('splashMascotImg');
      const starry = MASCOT_EXPRESSIONS.find(e => e.key === 'starry');
      if (imgEl && starry) imgEl.src = starry.img;
    });
    document.getElementById('btnEnterAppHint').addEventListener('click', () => closeOpeningSplash(true));
    document.getElementById('btnSkipSplash').addEventListener('click', () => {
      try { localStorage.setItem('crownstride_skip_splash', '1'); } catch (e) {}
      closeOpeningSplash(false);
      showToast('已跳过开幕，下次打开将直接进入控制台');
    });
    try {
      if (localStorage.getItem('crownstride_skip_splash') === '1') {
        const sp = document.getElementById('openingSplash');
        if (sp) sp.style.display = 'none';
      }
    } catch (e) {}
    document.getElementById('btnReplaySplash').addEventListener('click', playOpeningSplash);
    playOpeningSplash();

    // 相性数值明细弹窗入口
    document.getElementById('affinityBadge').addEventListener('click', openAffinityModal);

    // 协助卡事件搜索与类型筛选绑定
    document.getElementById('eventSearchInput').addEventListener('input', (e) => {
      eventSearchQuery = e.target.value;
      renderEventSearchResults(getActiveProfile());
    });
    document.getElementById('btnClearEventSearch').addEventListener('click', () => {
      eventSearchQuery = '';
      document.getElementById('eventSearchInput').value = '';
      renderEventSearchResults(getActiveProfile());
    });
    document.getElementById('chkSearchDeckOnly').addEventListener('change', (e) => {
      eventSearchDeckOnly = e.target.checked;
      renderEventSearchResults(getActiveProfile());
    });
    document.querySelectorAll('#eventTypeFilterBar [data-ev-type]').forEach(btn => {
      btn.addEventListener('click', () => {
        eventSearchType = btn.dataset.evType;
        document.querySelectorAll('#eventTypeFilterBar [data-ev-type]').forEach(b => {
          const active = b.dataset.evType === eventSearchType;
          b.className = `ev-type-pill px-2.5 py-1.5 rounded-lg font-semibold transition ${active ? 'bg-indigo-600 text-white' : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-100'}`;
        });
        renderEventSearchResults(getActiveProfile());
      });
    });
    document.querySelectorAll('[data-quick-search]').forEach(btn => {
      btn.addEventListener('click', () => {
        const kw = btn.dataset.quickSearch;
        eventSearchQuery = kw;
        document.getElementById('eventSearchInput').value = kw;
        renderEventSearchResults(getActiveProfile());
      });
    });


    // ================= BWIKI 完整赛事大全（297 场）与自定义回合强制赛程 =================
    const WIKI_RACES = [{"id":1001,"name":"二月锦标赛","alias":"二月S","grade":"GⅠ","venue":"东京","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":10000,"req":12000,"note":"春泥地赛","stats":"速度,耐力","slots":["3-2-late"]},{"id":1002,"name":"中京短途赛","alias":"高松宫纪念","grade":"GⅠ","venue":"中京","surface":"草地","len":1200,"dist":"短距离","dir":"逆","fans":13000,"req":15000,"note":"春短距离赛","stats":"","slots":["3-3-late"]},{"id":1003,"name":"大阪杯","alias":"","grade":"GⅠ","venue":"阪神","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":13500,"req":20000,"note":"春季高级三冠","stats":"毅力","slots":["3-3-late"]},{"id":1004,"name":"樱花奖","alias":"樱花赏","grade":"GⅠ","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":10500,"req":4500,"note":"八大竞赛,三后冠","stats":"力量","slots":["2-4-early"]},{"id":1005,"name":"皋月奖","alias":"皋月赏","grade":"GⅠ","venue":"中山","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":11000,"req":4500,"note":"八大竞赛,经典三冠","stats":"速度","slots":["2-4-early"]},{"id":1006,"name":"天王奖（春）","alias":"天皇赏（春）","grade":"GⅠ","venue":"京都","surface":"草地","len":3200,"dist":"长距离","dir":"顺","fans":15000,"req":20000,"note":"八大竞赛,春季高级三冠","stats":"","slots":["3-4-late"]},{"id":1007,"name":"广播协会英里杯","alias":"NHK英里赛","grade":"GⅠ","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":10500,"req":5000,"note":"","stats":"耐力,毅力","slots":["2-5-early"]},{"id":1008,"name":"维多利亚英里赛","alias":"","grade":"GⅠ","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":10500,"req":10000,"note":"女王杯连霸","stats":"耐力,毅力","slots":["3-5-early"]},{"id":1009,"name":"奥克斯","alias":"优骏牝马/橡树大赛","grade":"GⅠ","venue":"东京","surface":"草地","len":2400,"dist":"中距离","dir":"逆","fans":11000,"req":6000,"note":"八大竞赛,三后冠","stats":"","slots":["2-5-late"]},{"id":1010,"name":"东京优骏（全国德比）","alias":"日本德比","grade":"GⅠ","venue":"东京","surface":"草地","len":2400,"dist":"中距离","dir":"逆","fans":20000,"req":6000,"note":"八大竞赛,经典三冠","stats":"","slots":["2-5-late"]},{"id":1011,"name":"东京英里赛","alias":"安田纪念","grade":"GⅠ","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":13000,"req":15000,"note":"春季英里赛","stats":"耐力,毅力","slots":["2-6-early","3-6-early"]},{"id":1012,"name":"宝冢纪念","alias":"","grade":"GⅠ","venue":"阪神","surface":"草地","len":2200,"dist":"中距离","dir":"顺","fans":15000,"req":20000,"note":"春大奖赛,春季高级三冠","stats":"速度","slots":["2-6-late","3-6-late"]},{"id":1013,"name":"短途者锦标赛","alias":"短途马锦标","grade":"GⅠ","venue":"中山","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":13000,"req":15000,"note":"秋短距离赛","stats":"","slots":["2-9-late","3-9-late"]},{"id":1014,"name":"秋华奖","alias":"秋华赏","grade":"GⅠ","venue":"京都","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":10000,"req":7500,"note":"三后冠","stats":"力量","slots":["2-10-late"]},{"id":1015,"name":"菊花奖","alias":"菊花赏","grade":"GⅠ","venue":"京都","surface":"草地","len":3000,"dist":"长距离","dir":"顺","fans":12000,"req":7500,"note":"八大竞赛,经典三冠","stats":"力量,智力","slots":["2-10-late"]},{"id":1016,"name":"天王奖（秋）","alias":"天皇赏（秋）","grade":"GⅠ","venue":"东京","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":15000,"req":20000,"note":"八大竞赛,秋季高级三冠","stats":"","slots":["2-10-late","3-10-late"]},{"id":1017,"name":"伊丽莎白女王杯","alias":"","grade":"GⅠ","venue":"京都","surface":"草地","len":2200,"dist":"中距离","dir":"顺","fans":10500,"req":10000,"note":"女王杯连霸","stats":"速度","slots":["2-11-early","3-11-early"]},{"id":1018,"name":"英里冠军赛","alias":"一哩冠军赛","grade":"GⅠ","venue":"京都","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":11000,"req":15000,"note":"秋季英里赛","stats":"速度","slots":["2-11-late","3-11-late"]},{"id":1019,"name":"全国杯","alias":"日本杯","grade":"GⅠ","venue":"东京","surface":"草地","len":2400,"dist":"中距离","dir":"逆","fans":30000,"req":25000,"note":"秋季高级三冠","stats":"","slots":["2-11-late","3-11-late"]},{"id":1020,"name":"全国冠军杯","alias":"日本冠军杯","grade":"GⅠ","venue":"中京","surface":"泥地","len":1800,"dist":"英里","dir":"逆","fans":10000,"req":12000,"note":"秋泥地赛","stats":"耐力","slots":["2-12-early","3-12-early"]},{"id":1021,"name":"阪神初级少女杯赛","alias":"阪神JF","grade":"GⅠ","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":6500,"req":1000,"note":"","stats":"力量","slots":["1-12-early"]},{"id":1022,"name":"朝日杯未来锦标赛","alias":"朝日杯FS","grade":"GⅠ","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":7000,"req":1000,"note":"","stats":"力量","slots":["1-12-early"]},{"id":1023,"name":"中山大奖赛","alias":"有马纪念","grade":"GⅠ","venue":"中山","surface":"草地","len":2500,"dist":"长距离","dir":"顺","fans":30000,"req":25000,"note":"秋大奖赛,八大竞赛,秋季高级三冠","stats":"耐力,毅力","slots":["2-12-late","3-12-late"]},{"id":1024,"name":"希望锦标赛","alias":"希望S","grade":"GⅠ","venue":"中山","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":7000,"req":1000,"note":"","stats":"速度","slots":["1-12-late"]},{"id":1101,"name":"帝王奖","alias":"帝王赏","grade":"GⅠ","venue":"大井","surface":"泥地","len":2000,"dist":"中距离","dir":"顺","fans":6000,"req":12000,"note":"","stats":"耐力","slots":["3-6-late"]},{"id":1102,"name":"全国泥地德比","alias":"日本泥地德比","grade":"GⅠ","venue":"大井","surface":"泥地","len":2000,"dist":"中距离","dir":"顺","fans":4500,"req":4000,"note":"","stats":"耐力","slots":["2-7-early"]},{"id":1103,"name":"全国育成杯女士经典赛","alias":"JBC女士经典赛","grade":"GⅠ","venue":"大井","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":4100,"req":12000,"note":"","stats":"力量","slots":["2-11-early","3-11-early"]},{"id":1104,"name":"全国育成杯短途赛","alias":"JBC短途赛","grade":"GⅠ","venue":"大井","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":6000,"req":12000,"note":"","stats":"毅力,智力","slots":["2-11-early","3-11-early"]},{"id":1105,"name":"全国育成杯经典赛","alias":"JBC经典赛","grade":"GⅠ","venue":"大井","surface":"泥地","len":2000,"dist":"中距离","dir":"顺","fans":8000,"req":12000,"note":"","stats":"耐力","slots":["2-11-early","3-11-early"]},{"id":1106,"name":"东京盛典赛","alias":"东京大赏典","grade":"GⅠ","venue":"大井","surface":"泥地","len":2000,"dist":"中距离","dir":"顺","fans":8000,"req":12000,"note":"","stats":"耐力","slots":["2-12-late","3-12-late"]},{"id":1107,"name":"川崎纪念","alias":"","grade":"GⅠ","venue":"川崎","surface":"泥地","len":2100,"dist":"中距离","dir":"逆","fans":6000,"req":12000,"note":"","stats":"耐力,智力","slots":["3-2-early"]},{"id":1108,"name":"全日本新手级优骏","alias":"","grade":"GⅠ","venue":"川崎","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":4200,"req":1000,"note":"","stats":"智力","slots":["1-12-late"]},{"id":1109,"name":"柏纪念","alias":"","grade":"GⅠ","venue":"船桥","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":8000,"req":12000,"note":"","stats":"","slots":["3-5-early"]},{"id":1110,"name":"英里冠军赛南部杯","alias":"南部杯","grade":"GⅠ","venue":"盛冈","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":6000,"req":12000,"note":"","stats":"耐力,智力","slots":["2-10-early","3-10-early"]},{"id":2001,"name":"日经新春杯","alias":"","grade":"GⅡ","venue":"京都","surface":"草地","len":2400,"dist":"中距离","dir":"顺","fans":5700,"req":1800,"note":"","stats":"力量","slots":["3-1-early"]},{"id":2002,"name":"东海锦标赛","alias":"东海S","grade":"GⅡ","venue":"中京","surface":"泥地","len":1800,"dist":"英里","dir":"逆","fans":5500,"req":1800,"note":"","stats":"耐力","slots":["3-1-late"]},{"id":2003,"name":"合众国交流杯","alias":"美国JCC","grade":"GⅡ","venue":"中山","surface":"草地","len":2200,"dist":"中距离","dir":"顺","fans":6200,"req":1900,"note":"","stats":"耐力,毅力","slots":["3-1-late"]},{"id":2004,"name":"京都纪念","alias":"","grade":"GⅡ","venue":"京都","surface":"草地","len":2200,"dist":"中距离","dir":"顺","fans":6200,"req":1900,"note":"","stats":"速度","slots":["3-2-early"]},{"id":2005,"name":"中山纪念","alias":"","grade":"GⅡ","venue":"中山","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":6700,"req":1900,"note":"","stats":"","slots":["3-2-late"]},{"id":2006,"name":"弥生奖","alias":"弥生赏","grade":"GⅡ","venue":"中山","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":5400,"req":1750,"note":"","stats":"速度","slots":["2-3-early"]},{"id":2007,"name":"金鯱奖","alias":"金鯱赏","grade":"GⅡ","venue":"中京","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":6700,"req":2000,"note":"","stats":"","slots":["3-3-early"]},{"id":2008,"name":"少女竞技赛","alias":"赛马娘赛","grade":"GⅡ","venue":"阪神","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":5200,"req":1750,"note":"","stats":"","slots":["2-3-early"]},{"id":2009,"name":"阪神盛典赛","alias":"阪神大赏典","grade":"GⅡ","venue":"阪神","surface":"草地","len":3000,"dist":"长距离","dir":"顺","fans":6700,"req":2000,"note":"","stats":"力量","slots":["3-3-late"]},{"id":2010,"name":"春季锦标赛","alias":"春季S","grade":"GⅡ","venue":"中山","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":5400,"req":1750,"note":"","stats":"","slots":["2-3-late"]},{"id":2011,"name":"日经奖","alias":"日经赏","grade":"GⅡ","venue":"中山","surface":"草地","len":2500,"dist":"长距离","dir":"顺","fans":6700,"req":2000,"note":"","stats":"耐力,毅力","slots":["3-3-late"]},{"id":2012,"name":"阪神优俊少女锦标赛","alias":"阪神牝马S","grade":"GⅡ","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":5500,"req":1800,"note":"","stats":"力量","slots":["3-4-early"]},{"id":2013,"name":"无翼鸟杯","alias":"新西兰杯","grade":"GⅡ","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":5400,"req":1750,"note":"","stats":"力量","slots":["2-4-early"]},{"id":2014,"name":"英里杯","alias":"一哩跑者杯","grade":"GⅡ","venue":"京都","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":5900,"req":1900,"note":"","stats":"速度","slots":["3-4-late"]},{"id":2015,"name":"芙洛拉锦标赛","alias":"花仙S","grade":"GⅡ","venue":"东京","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":5200,"req":1750,"note":"","stats":"","slots":["2-4-late"]},{"id":2016,"name":"青叶奖","alias":"青叶赏","grade":"GⅡ","venue":"东京","surface":"草地","len":2400,"dist":"中距离","dir":"逆","fans":5400,"req":1800,"note":"","stats":"","slots":["2-4-late"]},{"id":2017,"name":"京都新闻杯","alias":"","grade":"GⅡ","venue":"京都","surface":"草地","len":2200,"dist":"中距离","dir":"顺","fans":5400,"req":1750,"note":"","stats":"速度","slots":["2-5-early"]},{"id":2018,"name":"京王杯春季杯","alias":"","grade":"GⅡ","venue":"东京","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":5900,"req":1900,"note":"","stats":"耐力,力量","slots":["3-5-early"]},{"id":2019,"name":"目黑纪念","alias":"","grade":"GⅡ","venue":"东京","surface":"草地","len":2500,"dist":"长距离","dir":"逆","fans":5700,"req":1800,"note":"","stats":"耐力","slots":["3-5-late"]},{"id":2020,"name":"札幌纪念","alias":"","grade":"GⅡ","venue":"札幌","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":7000,"req":2000,"note":"","stats":"力量","slots":["2-8-late","3-8-late"]},{"id":2021,"name":"人马锦标赛","alias":"人马S","grade":"GⅡ","venue":"阪神","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":5900,"req":1900,"note":"","stats":"","slots":["2-9-early","3-9-early"]},{"id":2022,"name":"玫瑰锦标赛","alias":"玫瑰S","grade":"GⅡ","venue":"阪神","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":5200,"req":1750,"note":"","stats":"力量","slots":["2-9-early"]},{"id":2023,"name":"圣光纪念","alias":"圣烈特纪念","grade":"GⅡ","venue":"中山","surface":"草地","len":2200,"dist":"中距离","dir":"顺","fans":5400,"req":1750,"note":"","stats":"耐力,毅力","slots":["2-9-late"]},{"id":2024,"name":"神户新闻杯","alias":"","grade":"GⅡ","venue":"阪神","surface":"草地","len":2400,"dist":"中距离","dir":"顺","fans":5400,"req":1750,"note":"","stats":"力量","slots":["2-9-late"]},{"id":2025,"name":"全国邀请赛","alias":"产经赏","grade":"GⅡ","venue":"中山","surface":"草地","len":2200,"dist":"中距离","dir":"顺","fans":6700,"req":2000,"note":"","stats":"耐力,毅力","slots":["2-9-late","3-9-late"]},{"id":2026,"name":"每日王冠","alias":"","grade":"GⅡ","venue":"东京","surface":"草地","len":1800,"dist":"英里","dir":"逆","fans":6700,"req":2000,"note":"","stats":"速度","slots":["2-10-early","3-10-early"]},{"id":2027,"name":"京都盛典赛","alias":"京都大赏典","grade":"GⅡ","venue":"京都","surface":"草地","len":2400,"dist":"中距离","dir":"顺","fans":6700,"req":2000,"note":"","stats":"力量","slots":["2-10-early","3-10-early"]},{"id":2028,"name":"府中优俊少女锦标赛","alias":"府中牝马S","grade":"GⅡ","venue":"东京","surface":"草地","len":1800,"dist":"英里","dir":"逆","fans":5500,"req":1800,"note":"","stats":"速度","slots":["2-10-early","3-10-early"]},{"id":2029,"name":"天鹅锦标赛","alias":"天鹅S","grade":"GⅡ","venue":"京都","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":5900,"req":1900,"note":"","stats":"","slots":["2-10-late","3-10-late"]},{"id":2030,"name":"京王杯初级锦标赛","alias":"京王杯新手级S","grade":"GⅡ","venue":"东京","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":3800,"req":375,"note":"","stats":"耐力,力量","slots":["1-11-early"]},{"id":2031,"name":"白银杯","alias":"阿根廷共和国杯","grade":"GⅡ","venue":"东京","surface":"草地","len":2500,"dist":"长距离","dir":"逆","fans":5700,"req":1900,"note":"","stats":"耐力","slots":["2-11-early","3-11-early"]},{"id":2032,"name":"每日杯初级锦标赛","alias":"每日杯新手级S","grade":"GⅡ","venue":"京都","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":3800,"req":375,"note":"","stats":"速度","slots":["1-11-early"]},{"id":2033,"name":"长途锦标赛","alias":"长途跑者S","grade":"GⅡ","venue":"中山","surface":"草地","len":3600,"dist":"长距离","dir":"顺","fans":6200,"req":2000,"note":"","stats":"耐力","slots":["2-12-early","3-12-early"]},{"id":2034,"name":"阪神杯","alias":"","grade":"GⅡ","venue":"阪神","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":6700,"req":2000,"note":"","stats":"","slots":["2-12-late","3-12-late"]},{"id":2036,"name":"女士预赛","alias":"","grade":"GⅡ","venue":"大井","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":3100,"req":1800,"note":"","stats":"力量","slots":["2-10-early","3-10-early"]},{"id":2037,"name":"东京杯","alias":"","grade":"GⅡ","venue":"大井","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":3500,"req":1800,"note":"","stats":"毅力,智力","slots":["2-10-early","3-10-early"]},{"id":2038,"name":"皇后杯","alias":"","grade":"GⅡ","venue":"川崎","surface":"泥地","len":2100,"dist":"中距离","dir":"逆","fans":3500,"req":1800,"note":"","stats":"耐力,智力","slots":["3-3-early"]},{"id":2039,"name":"关东奥克斯","alias":"","grade":"GⅡ","venue":"川崎","surface":"泥地","len":2100,"dist":"中距离","dir":"逆","fans":3500,"req":1800,"note":"","stats":"耐力,智力","slots":["2-6-early"]},{"id":2040,"name":"闪长岩纪念","alias":"","grade":"GⅡ","venue":"船桥","surface":"泥地","len":2400,"dist":"中距离","dir":"逆","fans":3200,"req":1800,"note":"","stats":"耐力","slots":["3-3-late"]},{"id":2041,"name":"茶梅电视台杯","alias":"","grade":"GⅡ","venue":"船桥","surface":"泥地","len":1800,"dist":"英里","dir":"逆","fans":3200,"req":1800,"note":"","stats":"","slots":["2-9-late","3-9-late"]},{"id":3018,"name":"郁金香奖","alias":"郁金香赏","grade":"GⅡ","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":5200,"req":1750,"note":"","stats":"力量","slots":["2-3-early"]},{"id":3058,"name":"富士锦标赛","alias":"富士S","grade":"GⅡ","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":5900,"req":1900,"note":"","stats":"耐力,毅力","slots":["2-10-late","3-10-late"]},{"id":3001,"name":"京都金杯","alias":"","grade":"GⅢ","venue":"京都","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":4100,"req":1500,"note":"","stats":"速度","slots":["3-1-early"]},{"id":3002,"name":"中山金杯","alias":"","grade":"GⅢ","venue":"中山","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"速度","slots":["3-1-early"]},{"id":3003,"name":"神赞纪念","alias":"新山纪念","grade":"GⅢ","venue":"京都","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":3800,"req":1000,"note":"","stats":"速度","slots":["2-1-early"]},{"id":3004,"name":"精灵锦标赛","alias":"妖精S","grade":"GⅢ","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":3500,"req":750,"note":"","stats":"力量","slots":["2-1-early"]},{"id":3005,"name":"爱知杯","alias":"","grade":"GⅢ","venue":"中京","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":3600,"req":750,"note":"","stats":"","slots":["3-1-early"]},{"id":3006,"name":"京成杯","alias":"","grade":"GⅢ","venue":"中山","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":3800,"req":1000,"note":"","stats":"速度","slots":["2-1-early"]},{"id":3007,"name":"丝绸之路锦标赛","alias":"丝路S","grade":"GⅢ","venue":"京都","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":3900,"req":1250,"note":"","stats":"","slots":["3-1-late"]},{"id":3008,"name":"根岸锦标赛","alias":"根岸S","grade":"GⅢ","venue":"东京","surface":"泥地","len":1400,"dist":"短距离","dir":"逆","fans":3800,"req":1000,"note":"","stats":"耐力","slots":["3-1-late"]},{"id":3009,"name":"如月奖","alias":"如月赏","grade":"GⅢ","venue":"京都","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":3800,"req":1000,"note":"","stats":"","slots":["2-2-early"]},{"id":3010,"name":"东京新闻杯","alias":"","grade":"GⅢ","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":3900,"req":1250,"note":"","stats":"耐力,毅力","slots":["3-2-early"]},{"id":3011,"name":"女王杯","alias":"女王C","grade":"GⅢ","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":3500,"req":750,"note":"","stats":"耐力,毅力","slots":["2-2-early"]},{"id":3012,"name":"共同通信杯","alias":"","grade":"GⅢ","venue":"东京","surface":"草地","len":1800,"dist":"英里","dir":"逆","fans":3800,"req":1000,"note":"","stats":"速度","slots":["2-2-early"]},{"id":3013,"name":"京都优俊少女锦标赛","alias":"京都牝马S","grade":"GⅢ","venue":"京都","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":3600,"req":750,"note":"","stats":"","slots":["3-2-late"]},{"id":3014,"name":"钻石锦标赛","alias":"钻石S","grade":"GⅢ","venue":"东京","surface":"草地","len":3400,"dist":"长距离","dir":"逆","fans":4100,"req":1500,"note":"","stats":"","slots":["3-2-late"]},{"id":3015,"name":"小仓盛典赛","alias":"小仓大赏典","grade":"GⅢ","venue":"小仓","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":4100,"req":1500,"note":"","stats":"","slots":["3-2-late"]},{"id":3016,"name":"阿灵顿杯","alias":"","grade":"GⅢ","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":3800,"req":1250,"note":"","stats":"力量","slots":["2-4-early"]},{"id":3017,"name":"阪急杯","alias":"","grade":"GⅢ","venue":"阪神","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"","slots":["3-2-late"]},{"id":3019,"name":"海洋锦标赛","alias":"大海S","grade":"GⅢ","venue":"中山","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"","slots":["3-3-early"]},{"id":3020,"name":"中山优俊少女锦标赛","alias":"中山牝马S","grade":"GⅢ","venue":"中山","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":3600,"req":1000,"note":"","stats":"","slots":["3-3-early"]},{"id":3021,"name":"游隼锦标赛","alias":"猎鹰S","grade":"GⅢ","venue":"中京","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":3800,"req":1250,"note":"","stats":"","slots":["2-3-late"]},{"id":3022,"name":"百花杯","alias":"","grade":"GⅢ","venue":"中山","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":3500,"req":750,"note":"","stats":"","slots":["2-3-late"]},{"id":3023,"name":"每日杯","alias":"","grade":"GⅢ","venue":"阪神","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":3800,"req":1250,"note":"","stats":"力量","slots":["2-3-late"]},{"id":3024,"name":"三月锦标赛","alias":"三月S","grade":"GⅢ","venue":"中山","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":3600,"req":1000,"note":"","stats":"力量","slots":["3-3-late"]},{"id":3025,"name":"德比伯爵挑战赛","alias":"打比伯爵CT","grade":"GⅢ","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":3900,"req":1250,"note":"","stats":"力量","slots":["3-4-early"]},{"id":3026,"name":"心宿二锦标赛","alias":"心宿二S","grade":"GⅢ","venue":"阪神","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":3600,"req":1000,"note":"","stats":"","slots":["3-4-early"]},{"id":3027,"name":"松浪优俊少女锦标赛","alias":"福岛牝马S","grade":"GⅢ","venue":"松浪","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":3800,"req":1250,"note":"","stats":"耐力","slots":["3-4-late"]},{"id":3028,"name":"新潟盛典赛","alias":"新潟大赏典","grade":"GⅢ","venue":"新潟","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":4100,"req":1500,"note":"","stats":"耐力,力量","slots":["3-5-early"]},{"id":3029,"name":"平安锦标赛","alias":"平安S","grade":"GⅢ","venue":"京都","surface":"泥地","len":1900,"dist":"中距离","dir":"顺","fans":3600,"req":1000,"note":"","stats":"","slots":["3-5-late"]},{"id":3030,"name":"鸣尾纪念","alias":"","grade":"GⅢ","venue":"阪神","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"毅力","slots":["2-6-early","3-6-early"]},{"id":3031,"name":"人鱼锦标赛","alias":"人鱼S","grade":"GⅢ","venue":"阪神","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":3600,"req":1000,"note":"","stats":"毅力","slots":["2-6-early","3-6-early"]},{"id":3032,"name":"叶森杯","alias":"","grade":"GⅢ","venue":"东京","surface":"草地","len":1800,"dist":"英里","dir":"逆","fans":4100,"req":1500,"note":"","stats":"速度","slots":["2-6-early","3-6-early"]},{"id":3033,"name":"独角兽锦标赛","alias":"独角兽S","grade":"GⅢ","venue":"东京","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":3500,"req":750,"note":"","stats":"速度,耐力","slots":["2-6-late"]},{"id":3034,"name":"函馆短途锦标赛","alias":"函馆短途S","grade":"GⅢ","venue":"函馆","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":3900,"req":1250,"note":"","stats":"","slots":["2-6-late","3-6-late"]},{"id":3035,"name":"中部广播奖","alias":"CBC赏","grade":"GⅢ","venue":"中京","surface":"草地","len":1200,"dist":"短距离","dir":"逆","fans":3900,"req":1250,"note":"","stats":"","slots":["2-7-early","3-7-early"]},{"id":3036,"name":"日经广播奖","alias":"日经电台赏","grade":"GⅢ","venue":"松浪","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":3800,"req":1250,"note":"","stats":"耐力","slots":["2-7-early"]},{"id":3037,"name":"南河三锦标赛","alias":"南河三S","grade":"GⅢ","venue":"中京","surface":"泥地","len":1400,"dist":"短距离","dir":"逆","fans":3600,"req":1000,"note":"","stats":"","slots":["2-7-early","3-7-early"]},{"id":3038,"name":"七夕奖","alias":"七夕赏","grade":"GⅢ","venue":"松浪","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"耐力","slots":["2-7-early","3-7-early"]},{"id":3039,"name":"函馆纪念","alias":"","grade":"GⅢ","venue":"函馆","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"速度","slots":["2-7-early","3-7-early"]},{"id":3040,"name":"中京纪念","alias":"","grade":"GⅢ","venue":"中京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":3900,"req":1250,"note":"","stats":"速度","slots":["2-7-late","3-7-late"]},{"id":3041,"name":"函馆初级锦标赛","alias":"函馆新手级S","grade":"GⅢ","venue":"函馆","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":3100,"req":350,"note":"","stats":"","slots":["1-7-late"]},{"id":3042,"name":"朱鹭夏季冲刺赛","alias":"朱鹭SD","grade":"GⅢ","venue":"新潟","surface":"草地","len":1000,"dist":"短距离","dir":"直","fans":3900,"req":1250,"note":"","stats":"力量","slots":["2-7-late","3-7-late"]},{"id":3043,"name":"皇后锦标赛","alias":"女王S","grade":"GⅢ","venue":"札幌","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":3600,"req":1000,"note":"","stats":"","slots":["2-7-late","3-7-late"]},{"id":3044,"name":"小仓纪念","alias":"","grade":"GⅢ","venue":"小仓","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"力量","slots":["2-8-early","3-8-early"]},{"id":3045,"name":"猎豹锦标赛","alias":"猎豹S","grade":"GⅢ","venue":"新潟","surface":"泥地","len":1800,"dist":"英里","dir":"逆","fans":4000,"req":1250,"note":"","stats":"智力","slots":["2-8-early"]},{"id":3046,"name":"关屋纪念","alias":"","grade":"GⅢ","venue":"新潟","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":3900,"req":1250,"note":"","stats":"","slots":["2-8-early","3-8-early"]},{"id":3047,"name":"榆木锦标赛","alias":"榆树S","grade":"GⅢ","venue":"札幌","surface":"泥地","len":1700,"dist":"英里","dir":"顺","fans":3600,"req":1000,"note":"","stats":"速度","slots":["2-8-early","3-8-early"]},{"id":3048,"name":"北九州纪念","alias":"","grade":"GⅢ","venue":"小仓","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":3900,"req":1250,"note":"","stats":"速度","slots":["2-8-late","3-8-late"]},{"id":3049,"name":"新潟初级锦标赛","alias":"新潟新手级S","grade":"GⅢ","venue":"新潟","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":3100,"req":350,"note":"","stats":"","slots":["1-8-late"]},{"id":3050,"name":"科尼杯","alias":"坚兰杯","grade":"GⅢ","venue":"札幌","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"","slots":["2-8-late","3-8-late"]},{"id":3051,"name":"札幌初级锦标赛","alias":"札幌新手级S","grade":"GⅢ","venue":"札幌","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":3100,"req":350,"note":"","stats":"","slots":["1-9-early"]},{"id":3052,"name":"小仓初级锦标赛","alias":"小仓新手级S","grade":"GⅢ","venue":"小仓","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":3100,"req":350,"note":"","stats":"速度","slots":["1-9-early"]},{"id":3053,"name":"新潟纪念","alias":"","grade":"GⅢ","venue":"新潟","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":4100,"req":1500,"note":"","stats":"耐力,力量","slots":["2-9-early","3-9-early"]},{"id":3054,"name":"紫苑锦标赛","alias":"紫苑S","grade":"GⅢ","venue":"中山","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":3500,"req":1000,"note":"","stats":"速度","slots":["2-9-early"]},{"id":3055,"name":"京成杯秋季让磅赛","alias":"京成杯AH","grade":"GⅢ","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":3900,"req":1250,"note":"","stats":"力量","slots":["2-9-early","3-9-early"]},{"id":3056,"name":"天狼星锦标赛","alias":"天狼星S","grade":"GⅢ","venue":"阪神","surface":"泥地","len":2000,"dist":"中距离","dir":"顺","fans":3600,"req":1000,"note":"","stats":"耐力,力量","slots":["2-9-late","3-9-late"]},{"id":3057,"name":"沙漠皇家杯","alias":"沙特皇家杯","grade":"GⅢ","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":3300,"req":350,"note":"","stats":"耐力,毅力","slots":["1-10-early"]},{"id":3059,"name":"阿耳忒弥斯锦标赛","alias":"阿提米丝S","grade":"GⅢ","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":2900,"req":350,"note":"","stats":"耐力,毅力","slots":["1-10-late"]},{"id":3060,"name":"幻想锦标赛","alias":"幻想S","grade":"GⅢ","venue":"京都","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":2900,"req":350,"note":"","stats":"","slots":["1-11-early"]},{"id":3061,"name":"都城锦标赛","alias":"都城S","grade":"GⅢ","venue":"京都","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":3800,"req":750,"note":"","stats":"","slots":["2-11-early","3-11-early"]},{"id":3062,"name":"武藏野锦标赛","alias":"武藏野S","grade":"GⅢ","venue":"东京","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":3800,"req":1250,"note":"","stats":"速度,耐力","slots":["2-11-early","3-11-early"]},{"id":3063,"name":"松浪纪念","alias":"福岛纪念","grade":"GⅢ","venue":"松浪","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"耐力","slots":["2-11-early","3-11-early"]},{"id":3064,"name":"东京体育杯初级锦标赛","alias":"东体杯新手级S","grade":"GⅢ","venue":"东京","surface":"草地","len":1800,"dist":"英里","dir":"逆","fans":3300,"req":350,"note":"","stats":"速度","slots":["1-11-late"]},{"id":3065,"name":"京都初级锦标赛","alias":"京都新手级S","grade":"GⅢ","venue":"京都","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":3300,"req":350,"note":"","stats":"力量","slots":["1-11-late"]},{"id":3066,"name":"京阪杯","alias":"","grade":"GⅢ","venue":"京都","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":3900,"req":1250,"note":"","stats":"","slots":["2-11-late","3-11-late"]},{"id":3067,"name":"挑战杯","alias":"","grade":"GⅢ","venue":"阪神","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":4100,"req":1500,"note":"","stats":"毅力","slots":["2-12-early","3-12-early"]},{"id":3068,"name":"中日新闻杯","alias":"","grade":"GⅢ","venue":"中京","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":4100,"req":1500,"note":"","stats":"","slots":["2-12-early","3-12-early"]},{"id":3069,"name":"五车二锦标赛","alias":"五车二S","grade":"GⅢ","venue":"中山","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":3600,"req":1000,"note":"","stats":"力量","slots":["2-12-early","3-12-early"]},{"id":3070,"name":"绿松石锦标赛","alias":"绿松石S","grade":"GⅢ","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":3600,"req":1000,"note":"","stats":"力量","slots":["2-12-early","3-12-early"]},{"id":3071,"name":"TCK女王杯","alias":"","grade":"GⅢ","venue":"大井","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":2200,"req":1000,"note":"","stats":"力量","slots":["3-1-late"]},{"id":3072,"name":"东京短途赛","alias":"","grade":"GⅢ","venue":"大井","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":2700,"req":1000,"note":"","stats":"毅力,智力","slots":["3-4-late"]},{"id":3073,"name":"星光女士杯","alias":"","grade":"GⅢ","venue":"川崎","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":2500,"req":1000,"note":"","stats":"智力","slots":["2-7-early","3-7-early"]},{"id":3074,"name":"海洋杯","alias":"","grade":"GⅢ","venue":"船桥","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":2500,"req":1000,"note":"","stats":"","slots":["2-4-early","3-4-early"]},{"id":3075,"name":"女王赏","alias":"","grade":"GⅢ","venue":"船桥","surface":"泥地","len":1800,"dist":"英里","dir":"逆","fans":2100,"req":1000,"note":"","stats":"","slots":["2-12-early","3-12-early"]},{"id":3076,"name":"水星杯","alias":"","grade":"GⅢ","venue":"盛冈","surface":"泥地","len":2000,"dist":"中距离","dir":"逆","fans":2300,"req":1000,"note":"","stats":"耐力","slots":["2-7-late","3-7-late"]},{"id":3077,"name":"星团杯","alias":"","grade":"GⅢ","venue":"盛冈","surface":"泥地","len":1200,"dist":"短距离","dir":"逆","fans":2300,"req":1000,"note":"","stats":"耐力","slots":["2-8-late","3-8-late"]},{"id":4050,"name":"葵锦标赛","alias":"葵S","grade":"GⅢ","venue":"京都","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":3800,"req":1250,"note":"","stats":"","slots":["2-5-late"]},{"id":4001,"name":"万叶锦标赛","alias":"万叶S","grade":"OP","venue":"京都","surface":"草地","len":3000,"dist":"长距离","dir":"顺","fans":2400,"req":350,"note":"","stats":"力量,智力","slots":["3-1-early"]},{"id":4002,"name":"初级杯","alias":"新手级杯","grade":"OP","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2000,"req":350,"note":"","stats":"力量","slots":["2-1-early"]},{"id":4003,"name":"淀短途锦标赛","alias":"淀短途S","grade":"OP","venue":"京都","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2500,"req":350,"note":"","stats":"","slots":["3-1-early"]},{"id":4004,"name":"北河三锦标赛","alias":"北河三S","grade":"OP","venue":"中山","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":2200,"req":350,"note":"","stats":"力量","slots":["3-1-early"]},{"id":4005,"name":"一月锦标赛","alias":"一月S","grade":"OP","venue":"中山","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"力量","slots":["3-1-early"]},{"id":4006,"name":"新年锦标赛","alias":"新年S","grade":"OP","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2500,"req":350,"note":"","stats":"力量","slots":["3-1-early"]},{"id":4007,"name":"红梅锦标赛","alias":"红梅S","grade":"OP","venue":"京都","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":2000,"req":350,"note":"","stats":"","slots":["2-1-early"]},{"id":4008,"name":"昴宿锦标赛","alias":"昴宿S","grade":"OP","venue":"京都","surface":"泥地","len":1400,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["3-1-late"]},{"id":4009,"name":"若驹锦标赛","alias":"幼驹S","grade":"OP","venue":"京都","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":2000,"req":350,"note":"","stats":"力量","slots":["2-1-late"]},{"id":4010,"name":"红宝石锦标赛","alias":"红宝石S","grade":"OP","venue":"中山","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["3-1-early"]},{"id":4011,"name":"白富士锦标赛","alias":"白富士S","grade":"OP","venue":"东京","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":2600,"req":350,"note":"","stats":"","slots":["3-1-late"]},{"id":4012,"name":"藏红花锦标赛","alias":"番红花S","grade":"OP","venue":"东京","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":2000,"req":350,"note":"","stats":"耐力,力量","slots":["2-1-late"]},{"id":4013,"name":"大和锦标赛","alias":"大和S","grade":"OP","venue":"京都","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["3-2-early"]},{"id":4014,"name":"妖精锦标赛","alias":"精灵S","grade":"OP","venue":"京都","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2000,"req":350,"note":"","stats":"速度","slots":["2-2-early"]},{"id":4015,"name":"洛阳锦标赛","alias":"洛阳S","grade":"OP","venue":"京都","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2500,"req":350,"note":"","stats":"速度","slots":["3-2-early"]},{"id":4016,"name":"毕宿五锦标赛","alias":"毕宿五S","grade":"OP","venue":"京都","surface":"泥地","len":1900,"dist":"中距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["3-2-early"]},{"id":4017,"name":"情人节锦标赛","alias":"情人节S","grade":"OP","venue":"东京","surface":"泥地","len":1400,"dist":"短距离","dir":"逆","fans":2200,"req":350,"note":"","stats":"耐力","slots":["3-2-early"]},{"id":4018,"name":"风信子锦标赛","alias":"风信子S","grade":"OP","venue":"东京","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":1900,"req":350,"note":"","stats":"速度,耐力","slots":["2-2-late"]},{"id":4019,"name":"总武锦标赛","alias":"总武S","grade":"OP","venue":"中山","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":2200,"req":350,"note":"","stats":"力量","slots":["3-2-late"]},{"id":4020,"name":"堇菜锦标赛","alias":"堇S","grade":"OP","venue":"阪神","surface":"草地","len":2200,"dist":"中距离","dir":"顺","fans":2000,"req":350,"note":"","stats":"速度","slots":["2-2-late"]},{"id":4021,"name":"大阪城锦标赛","alias":"大阪城S","grade":"OP","venue":"阪神","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":2600,"req":350,"note":"","stats":"力量","slots":["3-3-early"]},{"id":4022,"name":"北极星锦标赛","alias":"北极星S","grade":"OP","venue":"阪神","surface":"泥地","len":1400,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["3-3-early"]},{"id":4023,"name":"仁川锦标赛","alias":"仁川S","grade":"OP","venue":"阪神","surface":"泥地","len":2000,"dist":"中距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"耐力,力量","slots":["3-3-early"]},{"id":4024,"name":"银莲花锦标赛","alias":"银莲花S","grade":"OP","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2000,"req":350,"note":"","stats":"力量","slots":["2-3-early"]},{"id":4025,"name":"升龙锦标赛","alias":"升龙S","grade":"OP","venue":"中京","surface":"泥地","len":1400,"dist":"短距离","dir":"逆","fans":1800,"req":350,"note":"","stats":"","slots":["2-3-early"]},{"id":4026,"name":"东风锦标赛","alias":"东风S","grade":"OP","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2500,"req":350,"note":"","stats":"力量","slots":["3-3-early"]},{"id":4027,"name":"若叶锦标赛","alias":"若叶S","grade":"OP","venue":"阪神","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":2000,"req":350,"note":"","stats":"毅力","slots":["2-3-late"]},{"id":4028,"name":"千叶锦标赛","alias":"千叶S","grade":"OP","venue":"中山","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"力量","slots":["3-3-late"]},{"id":4030,"name":"六甲锦标赛","alias":"六甲S","grade":"OP","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2500,"req":350,"note":"","stats":"力量","slots":["3-3-late"]},{"id":4031,"name":"珊瑚锦标赛","alias":"珊瑚S","grade":"OP","venue":"阪神","surface":"泥地","len":1400,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["3-4-early"]},{"id":4032,"name":"木春菊锦标赛","alias":"玛格丽特S","grade":"OP","venue":"阪神","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2000,"req":350,"note":"","stats":"","slots":["2-2-late"]},{"id":4033,"name":"伏龙锦标赛","alias":"伏龙S","grade":"OP","venue":"中山","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":1800,"req":350,"note":"","stats":"力量","slots":["2-4-early"]},{"id":4035,"name":"勿忘草奖","alias":"勿忘草赏","grade":"OP","venue":"阪神","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":2000,"req":350,"note":"","stats":"毅力","slots":["2-4-early"]},{"id":4036,"name":"京叶锦标赛","alias":"京叶S","grade":"OP","venue":"中山","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"力量","slots":["3-4-early"]},{"id":4037,"name":"春雷锦标赛","alias":"春雷S","grade":"OP","venue":"中山","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2500,"req":350,"note":"","stats":"","slots":["3-4-early"]},{"id":4038,"name":"松浪民报杯","alias":"福岛民报杯","grade":"OP","venue":"松浪","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":2600,"req":350,"note":"","stats":"耐力","slots":["3-4-early"]},{"id":4039,"name":"橘锦标赛","alias":"橘S","grade":"OP","venue":"京都","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":2000,"req":350,"note":"","stats":"","slots":["2-4-late"]},{"id":4040,"name":"绿洲锦标赛","alias":"绿洲S","grade":"OP","venue":"东京","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":2300,"req":350,"note":"","stats":"速度,耐力","slots":["3-4-late"]},{"id":4041,"name":"天王山锦标赛","alias":"天王山S","grade":"OP","venue":"京都","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["3-4-late"]},{"id":4042,"name":"端午锦标赛","alias":"端午S","grade":"OP","venue":"京都","surface":"泥地","len":1400,"dist":"短距离","dir":"顺","fans":1800,"req":350,"note":"","stats":"","slots":["2-4-late"]},{"id":4043,"name":"香豌豆锦标赛","alias":"香豌豆S","grade":"OP","venue":"东京","surface":"草地","len":1800,"dist":"英里","dir":"逆","fans":2000,"req":350,"note":"","stats":"速度","slots":["2-4-late"]},{"id":4044,"name":"谷川岳锦标赛","alias":"谷川岳S","grade":"OP","venue":"新潟","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":2500,"req":350,"note":"","stats":"","slots":["3-5-early"]},{"id":4045,"name":"主角锦标赛","alias":"主角S","grade":"OP","venue":"东京","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":2000,"req":350,"note":"","stats":"","slots":["2-5-early"]},{"id":4046,"name":"大都会锦标赛","alias":"大都会S","grade":"OP","venue":"东京","surface":"草地","len":2400,"dist":"中距离","dir":"逆","fans":2600,"req":350,"note":"","stats":"","slots":["3-5-early"]},{"id":4047,"name":"鞍马锦标赛","alias":"鞍马S","grade":"OP","venue":"京都","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["3-5-early"]},{"id":4048,"name":"钻辉锦标赛","alias":"钻辉S","grade":"OP","venue":"东京","surface":"泥地","len":2100,"dist":"中距离","dir":"逆","fans":2300,"req":350,"note":"","stats":"","slots":["3-5-early"]},{"id":4049,"name":"都大路锦标赛","alias":"都大路S","grade":"OP","venue":"京都","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":2600,"req":350,"note":"","stats":"","slots":["3-5-early"]},{"id":4051,"name":"栗东锦标赛","alias":"栗东S","grade":"OP","venue":"京都","surface":"泥地","len":1400,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["3-5-early"]},{"id":4052,"name":"青龙锦标赛","alias":"青龙S","grade":"OP","venue":"东京","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":1800,"req":350,"note":"","stats":"速度,耐力","slots":["2-5-early"]},{"id":4053,"name":"五月锦标赛","alias":"五月S","grade":"OP","venue":"东京","surface":"草地","len":1800,"dist":"英里","dir":"逆","fans":2400,"req":350,"note":"","stats":"速度","slots":["3-5-late"]},{"id":4054,"name":"凤雏锦标赛","alias":"凤雏S","grade":"OP","venue":"京都","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":1900,"req":350,"note":"","stats":"","slots":["2-5-late"]},{"id":4055,"name":"韦驮天锦标赛","alias":"韦驮天S","grade":"OP","venue":"新潟","surface":"草地","len":1000,"dist":"短距离","dir":"直","fans":2300,"req":350,"note":"","stats":"力量","slots":["3-5-late"]},{"id":4056,"name":"白百合锦标赛","alias":"白百合S","grade":"OP","venue":"京都","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":2000,"req":350,"note":"","stats":"","slots":["2-5-late"]},{"id":4057,"name":"榉锦标赛","alias":"榉树S","grade":"OP","venue":"东京","surface":"泥地","len":1400,"dist":"短距离","dir":"逆","fans":2200,"req":350,"note":"","stats":"耐力","slots":["3-5-late"]},{"id":4058,"name":"安土城锦标赛","alias":"安土城S","grade":"OP","venue":"京都","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":2500,"req":350,"note":"","stats":"","slots":["3-5-late"]},{"id":4059,"name":"汗血宝马锦标赛","alias":"阿哈尔捷金马S","grade":"OP","venue":"东京","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":2200,"req":350,"note":"","stats":"速度,耐力","slots":["2-6-late","3-6-late"]},{"id":4060,"name":"天保山锦标赛","alias":"天保山S","grade":"OP","venue":"阪神","surface":"泥地","len":1400,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["2-6-early","3-6-early"]},{"id":4061,"name":"米子锦标赛","alias":"米子S","grade":"OP","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2500,"req":350,"note":"","stats":"力量","slots":["2-6-late","3-6-late"]},{"id":4062,"name":"大沼锦标赛","alias":"大沼S","grade":"OP","venue":"函馆","surface":"泥地","len":1700,"dist":"英里","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["2-6-late","3-6-late"]},{"id":4063,"name":"天堂锦标赛","alias":"天堂S","grade":"OP","venue":"东京","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":2500,"req":350,"note":"","stats":"耐力,力量","slots":["2-6-late","3-6-late"]},{"id":4064,"name":"巴奖","alias":"巴赏","grade":"OP","venue":"函馆","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":2400,"req":350,"note":"","stats":"力量","slots":["2-7-early","3-7-early"]},{"id":4065,"name":"海之锦标赛","alias":"海洋S","grade":"OP","venue":"函馆","surface":"泥地","len":1700,"dist":"英里","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["2-7-early","3-7-early"]},{"id":4066,"name":"名铁杯","alias":"","grade":"OP","venue":"中京","surface":"泥地","len":1800,"dist":"英里","dir":"逆","fans":2300,"req":350,"note":"","stats":"耐力","slots":["2-7-early","3-7-early"]},{"id":4068,"name":"中京初级锦标赛","alias":"中京新手级S","grade":"OP","venue":"中京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":1600,"req":350,"note":"","stats":"速度","slots":["1-7-late"]},{"id":4069,"name":"松浪电视公开赛","alias":"福岛电视台OP","grade":"OP","venue":"松浪","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["2-7-late","3-7-late"]},{"id":4070,"name":"大丽花奖","alias":"大丽花赏","grade":"OP","venue":"新潟","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":1600,"req":350,"note":"","stats":"","slots":["1-8-early"]},{"id":4071,"name":"札幌日经公开赛","alias":"札幌日经OP","grade":"OP","venue":"札幌","surface":"草地","len":2600,"dist":"长距离","dir":"顺","fans":2600,"req":350,"note":"","stats":"耐力","slots":["2-8-early","3-8-early"]},{"id":4072,"name":"UHB奖","alias":"UHB赏","grade":"OP","venue":"札幌","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["2-8-early","3-8-early"]},{"id":4073,"name":"阿苏锦标赛","alias":"阿苏S","grade":"OP","venue":"小仓","surface":"泥地","len":1700,"dist":"英里","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["2-8-early","3-8-early"]},{"id":4074,"name":"凤凰奖","alias":"凤凰赏","grade":"OP","venue":"小仓","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":1600,"req":350,"note":"","stats":"速度","slots":["1-8-early"]},{"id":4075,"name":"波斯菊奖","alias":"波斯菊赏","grade":"OP","venue":"札幌","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":1600,"req":350,"note":"","stats":"","slots":["1-8-early"]},{"id":4076,"name":"NST奖","alias":"NST赏","grade":"OP","venue":"新潟","surface":"泥地","len":1200,"dist":"短距离","dir":"逆","fans":2200,"req":350,"note":"","stats":"","slots":["2-8-late","3-8-late"]},{"id":4077,"name":"三叶草奖","alias":"三叶草赏","grade":"OP","venue":"札幌","surface":"草地","len":1500,"dist":"英里","dir":"顺","fans":1600,"req":350,"note":"","stats":"","slots":["1-8-late"]},{"id":4078,"name":"向日葵奖","alias":"向日葵赏","grade":"OP","venue":"小仓","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":1600,"req":350,"note":"","stats":"速度","slots":["1-8-late"]},{"id":4079,"name":"BSN奖","alias":"BSN赏","grade":"OP","venue":"新潟","surface":"泥地","len":1800,"dist":"英里","dir":"逆","fans":2300,"req":350,"note":"","stats":"智力","slots":["2-8-late","3-8-late"]},{"id":4080,"name":"小仓日经公开赛","alias":"小仓日经OP","grade":"OP","venue":"小仓","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":2400,"req":350,"note":"","stats":"","slots":["2-8-late","3-8-late"]},{"id":4081,"name":"朱鹭锦标赛","alias":"朱鹭S","grade":"OP","venue":"新潟","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":2500,"req":350,"note":"","stats":"","slots":["2-8-late","3-8-late"]},{"id":4082,"name":"丹顶锦标赛","alias":"丹顶S","grade":"OP","venue":"札幌","surface":"草地","len":2600,"dist":"长距离","dir":"顺","fans":2400,"req":350,"note":"","stats":"耐力","slots":["2-9-early","3-9-early"]},{"id":4083,"name":"铃兰奖","alias":"铃兰赏","grade":"OP","venue":"札幌","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":1600,"req":350,"note":"","stats":"","slots":["1-9-early"]},{"id":4084,"name":"危宿三锦标赛","alias":"危宿三S","grade":"OP","venue":"阪神","surface":"泥地","len":1400,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["2-9-early","3-9-early"]},{"id":4085,"name":"野路菊锦标赛","alias":"野地菊S","grade":"OP","venue":"阪神","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":1600,"req":350,"note":"","stats":"力量","slots":["1-9-early"]},{"id":4086,"name":"日本广播奖","alias":"日本电台赏","grade":"OP","venue":"中山","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":2200,"req":350,"note":"","stats":"力量","slots":["2-9-early","3-9-early"]},{"id":4087,"name":"桔梗锦标赛","alias":"桔梗S","grade":"OP","venue":"阪神","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":1600,"req":350,"note":"","stats":"","slots":["1-9-late"]},{"id":4088,"name":"芙蓉锦标赛","alias":"芙蓉S","grade":"OP","venue":"中山","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":1600,"req":350,"note":"","stats":"速度","slots":["1-9-late"]},{"id":4089,"name":"美人蕉锦标赛","alias":"美人蕉S","grade":"OP","venue":"中山","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":1600,"req":350,"note":"","stats":"","slots":["1-9-late"]},{"id":4090,"name":"港湾人工岛锦标赛","alias":"港湾人工岛S","grade":"OP","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2500,"req":350,"note":"","stats":"力量","slots":["2-9-late","3-9-late"]},{"id":4091,"name":"蛋白石锦标赛","alias":"蛋白石S","grade":"OP","venue":"京都","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2500,"req":350,"note":"","stats":"","slots":["2-10-early","3-10-early"]},{"id":4092,"name":"绿色频道杯","alias":"","grade":"OP","venue":"东京","surface":"泥地","len":1400,"dist":"短距离","dir":"逆","fans":2300,"req":350,"note":"","stats":"耐力","slots":["2-10-early","3-10-early"]},{"id":4093,"name":"红叶锦标赛","alias":"红叶S","grade":"OP","venue":"京都","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":1600,"req":350,"note":"","stats":"","slots":["1-10-early"]},{"id":4094,"name":"十月锦标赛","alias":"十月S","grade":"OP","venue":"东京","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":2600,"req":350,"note":"","stats":"","slots":["2-10-early","3-10-early"]},{"id":4095,"name":"信越锦标赛","alias":"信越S","grade":"OP","venue":"新潟","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":2500,"req":350,"note":"","stats":"","slots":["2-10-early","3-10-early"]},{"id":4096,"name":"常春藤锦标赛","alias":"常春藤S","grade":"OP","venue":"东京","surface":"草地","len":1800,"dist":"英里","dir":"逆","fans":1700,"req":350,"note":"","stats":"速度","slots":["1-10-late"]},{"id":4097,"name":"室町锦标赛","alias":"室町S","grade":"OP","venue":"京都","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["2-10-late","3-10-late"]},{"id":4098,"name":"巴西杯","alias":"","grade":"OP","venue":"东京","surface":"泥地","len":2100,"dist":"中距离","dir":"逆","fans":2300,"req":350,"note":"","stats":"","slots":["2-10-late","3-10-late"]},{"id":4099,"name":"萩锦标赛","alias":"萩S","grade":"OP","venue":"京都","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":1700,"req":350,"note":"","stats":"","slots":["1-10-late"]},{"id":4100,"name":"仙后座锦标赛","alias":"仙后座S","grade":"OP","venue":"京都","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":2600,"req":350,"note":"","stats":"","slots":["2-10-late","3-10-late"]},{"id":4101,"name":"光明秋季冲刺赛","alias":"光芒秋季D","grade":"OP","venue":"新潟","surface":"草地","len":1000,"dist":"短距离","dir":"直","fans":2500,"req":350,"note":"","stats":"力量","slots":["2-10-late","3-10-late"]},{"id":4102,"name":"黄金杯","alias":"","grade":"OP","venue":"东京","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":2500,"req":350,"note":"","stats":"耐力,力量","slots":["2-11-early","3-11-early"]},{"id":4103,"name":"松浪初级锦标赛","alias":"福岛新手级S","grade":"OP","venue":"松浪","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":1600,"req":350,"note":"","stats":"","slots":["1-11-early"]},{"id":4104,"name":"仙女座锦标赛","alias":"仙女座S","grade":"OP","venue":"京都","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":2600,"req":350,"note":"","stats":"力量","slots":["2-11-late","3-11-late"]},{"id":4105,"name":"霜月锦标赛","alias":"霜月S","grade":"OP","venue":"东京","surface":"泥地","len":1400,"dist":"短距离","dir":"逆","fans":2200,"req":350,"note":"","stats":"耐力","slots":["2-11-late","3-11-late"]},{"id":4106,"name":"松浪民友杯","alias":"福岛民友杯","grade":"OP","venue":"松浪","surface":"泥地","len":1700,"dist":"英里","dir":"顺","fans":2300,"req":350,"note":"","stats":"力量","slots":["2-11-late","3-11-late"]},{"id":4107,"name":"首都锦标赛","alias":"首都S","grade":"OP","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":2500,"req":350,"note":"","stats":"耐力,毅力","slots":["2-11-late","3-11-late"]},{"id":4108,"name":"秋叶锦标赛","alias":"秋叶S","grade":"OP","venue":"京都","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["2-11-late","3-11-late"]},{"id":4109,"name":"青金石锦标赛","alias":"青金石S","grade":"OP","venue":"中山","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2500,"req":350,"note":"","stats":"","slots":["2-12-early","3-12-early"]},{"id":4110,"name":"师走锦标赛","alias":"师走S","grade":"OP","venue":"中山","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":2300,"req":350,"note":"","stats":"力量","slots":["2-12-early","3-12-early"]},{"id":4111,"name":"参宿七锦标赛","alias":"参宿七S","grade":"OP","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":2500,"req":350,"note":"","stats":"力量","slots":["2-12-early","3-12-early"]},{"id":4112,"name":"坦桑石锦标赛","alias":"坦桑石S","grade":"OP","venue":"阪神","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"","slots":["2-12-early","3-12-early"]},{"id":4113,"name":"十二月锦标赛","alias":"十二月S","grade":"OP","venue":"中山","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":2600,"req":350,"note":"","stats":"","slots":["2-12-early","3-12-early"]},{"id":4114,"name":"圣诞玫瑰锦标赛","alias":"圣诞玫瑰S","grade":"OP","venue":"中山","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":1600,"req":350,"note":"","stats":"","slots":["1-12-late"]},{"id":4115,"name":"银河锦标赛","alias":"银河S","grade":"OP","venue":"阪神","surface":"泥地","len":1400,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["2-12-late","3-12-late"]},{"id":4116,"name":"参宿四锦标赛","alias":"参宿四S","grade":"OP","venue":"阪神","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["2-12-late","3-12-late"]},{"id":4118,"name":"北九州短距离锦标赛","alias":"北九州短距离S","grade":"OP","venue":"小仓","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":2300,"req":350,"note":"","stats":"速度","slots":["3-2-late"]},{"id":4119,"name":"吾妻小富士锦标赛","alias":"吾妻小富士S","grade":"OP","venue":"松浪","surface":"泥地","len":1700,"dist":"英里","dir":"顺","fans":2200,"req":350,"note":"","stats":"力量","slots":["3-4-early"]},{"id":4120,"name":"斯雷普尼尔锦标赛","alias":"神骏S","grade":"OP","venue":"东京","surface":"泥地","len":2100,"dist":"中距离","dir":"逆","fans":2200,"req":350,"note":"","stats":"","slots":["2-6-early","3-6-early"]},{"id":4121,"name":"三宫锦标赛","alias":"三宫S","grade":"OP","venue":"阪神","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["2-6-late","3-6-late"]},{"id":4122,"name":"关越锦标赛","alias":"关越S","grade":"OP","venue":"新潟","surface":"草地","len":1800,"dist":"英里","dir":"逆","fans":2400,"req":350,"note":"","stats":"力量","slots":["2-8-early","3-8-early"]},{"id":4123,"name":"长月锦标赛","alias":"长月S","grade":"OP","venue":"中山","surface":"泥地","len":1200,"dist":"短距离","dir":"顺","fans":2200,"req":350,"note":"","stats":"力量","slots":["2-9-late","3-9-late"]},{"id":4124,"name":"太秦锦标赛","alias":"太秦S","grade":"OP","venue":"京都","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":2200,"req":350,"note":"","stats":"","slots":["2-10-early","3-10-early"]},{"id":4501,"name":"紫菀奖","alias":"紫菀赏","grade":"Pre-OP","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":1000,"req":350,"note":"","stats":"力量","slots":["1-9-early"]},{"id":4502,"name":"番红花奖","alias":"番红花赏","grade":"Pre-OP","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":1000,"req":350,"note":"","stats":"力量","slots":["1-9-late"]},{"id":4503,"name":"龙胆奖","alias":"龙胆赏","grade":"Pre-OP","venue":"京都","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"","slots":["1-10-early"]},{"id":4504,"name":"紫菊奖","alias":"紫菊赏","grade":"Pre-OP","venue":"京都","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"力量","slots":["1-10-early"]},{"id":4505,"name":"悬铃木奖","alias":"悬铃木赏","grade":"Pre-OP","venue":"东京","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":1000,"req":350,"note":"","stats":"速度,耐力","slots":["1-10-early"]},{"id":4506,"name":"瞿麦奖","alias":"抚子赏","grade":"Pre-OP","venue":"京都","surface":"泥地","len":1400,"dist":"短距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"","slots":["1-10-late"]},{"id":4507,"name":"百日草特别奖","alias":"百日草特别赛","grade":"Pre-OP","venue":"东京","surface":"草地","len":2000,"dist":"中距离","dir":"逆","fans":1000,"req":350,"note":"","stats":"","slots":["1-11-early"]},{"id":4508,"name":"金桂特别奖","alias":"金木犀特别赛","grade":"Pre-OP","venue":"松浪","surface":"草地","len":1800,"dist":"英里","dir":"顺","fans":1000,"req":350,"note":"","stats":"耐力","slots":["1-11-early"]},{"id":4509,"name":"酢浆草奖","alias":"酢浆草赏","grade":"Pre-OP","venue":"东京","surface":"泥地","len":1400,"dist":"短距离","dir":"逆","fans":1000,"req":350,"note":"","stats":"耐力","slots":["1-11-early"]},{"id":4510,"name":"黄菊奖","alias":"黄菊赏","grade":"Pre-OP","venue":"京都","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"力量","slots":["1-11-early"]},{"id":4511,"name":"细叶冬青奖","alias":"全缘冬青赏","grade":"Pre-OP","venue":"京都","surface":"泥地","len":1800,"dist":"英里","dir":"顺","fans":1000,"req":350,"note":"","stats":"","slots":["1-11-late"]},{"id":4512,"name":"赤松奖","alias":"赤松赏","grade":"Pre-OP","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":1000,"req":350,"note":"","stats":"耐力,毅力","slots":["1-11-late"]},{"id":4513,"name":"秋明菊奖","alias":"秋明菊赏","grade":"Pre-OP","venue":"京都","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"","slots":["1-11-late"]},{"id":4514,"name":"卡特兰奖","alias":"嘉德丽雅兰赏","grade":"Pre-OP","venue":"东京","surface":"泥地","len":1600,"dist":"英里","dir":"逆","fans":1000,"req":350,"note":"","stats":"速度,耐力","slots":["1-11-late"]},{"id":4515,"name":"秋海棠奖","alias":"秋海棠赏","grade":"Pre-OP","venue":"东京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":1000,"req":350,"note":"","stats":"耐力,毅力","slots":["1-11-late"]},{"id":4516,"name":"白菊奖","alias":"白菊赏","grade":"Pre-OP","venue":"京都","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":1000,"req":350,"note":"","stats":"速度","slots":["1-11-late"]},{"id":4517,"name":"叶牡丹奖","alias":"叶牡丹赏","grade":"Pre-OP","venue":"中山","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"速度","slots":["1-11-late"]},{"id":4518,"name":"金松奖","alias":"日本金松赏","grade":"Pre-OP","venue":"中京","surface":"草地","len":1600,"dist":"英里","dir":"逆","fans":1000,"req":350,"note":"","stats":"速度","slots":["1-11-late"]},{"id":4519,"name":"朱砂根奖","alias":"万两赏","grade":"Pre-OP","venue":"阪神","surface":"草地","len":1400,"dist":"短距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"","slots":["1-12-early"]},{"id":4520,"name":"黑松奖","alias":"黑松赏","grade":"Pre-OP","venue":"中山","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"","slots":["1-12-early"]},{"id":4521,"name":"石楠花奖","alias":"欧石楠赏","grade":"Pre-OP","venue":"阪神","surface":"草地","len":2000,"dist":"中距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"毅力","slots":["1-12-early"]},{"id":4522,"name":"橐吾奖","alias":"大吴风草赏","grade":"Pre-OP","venue":"中京","surface":"草地","len":1400,"dist":"短距离","dir":"逆","fans":1000,"req":350,"note":"","stats":"","slots":["1-12-early"]},{"id":4523,"name":"柊树奖","alias":"柊树赏","grade":"Pre-OP","venue":"中山","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":1000,"req":350,"note":"","stats":"力量","slots":["1-12-early"]},{"id":4524,"name":"山茶花奖","alias":"茶梅赏","grade":"Pre-OP","venue":"阪神","surface":"草地","len":1200,"dist":"短距离","dir":"顺","fans":1000,"req":350,"note":"","stats":"","slots":["1-12-early"]},{"id":4525,"name":"寒椿奖","alias":"寒椿赏","grade":"Pre-OP","venue":"中京","surface":"泥地","len":1400,"dist":"短距离","dir":"逆","fans":1000,"req":350,"note":"","stats":"","slots":["1-12-early"]},{"id":4526,"name":"草珊瑚奖","alias":"千两赏","grade":"Pre-OP","venue":"阪神","surface":"草地","len":1600,"dist":"英里","dir":"顺","fans":1000,"req":350,"note":"","stats":"力量","slots":["1-12-late"]}];

    const RACE_GRADE_ORDER = { 'GⅠ': 1, 'GⅡ': 2, 'GⅢ': 3, 'OP': 4, 'Pre-OP': 5 };
    const YEAR_LABELS = {
      1: { title: '第一年', sub: '新手级 · 7月起开赛' },
      2: { title: '第二年', sub: '经典级 · 三冠/三后冠' },
      3: { title: '第三年', sub: '高级 · 春秋三冠/大奖赛' }
    };

    const raceUiState = {
      year: 2,
      month: 4,
      half: 'early',
      grade: 'ALL',
      surface: 'ALL',
      dist: 'ALL',
      search: ''
    };

    const RACE_PRESETS = {
      classic_triple: {
        label: '经典三冠路线',
        entries: [
          ['2-4-early', 1005],
          ['2-5-late', 1010],
          ['2-10-late', 1015]
        ]
      },
      tiara_triple: {
        label: '三后冠路线',
        entries: [
          ['2-4-early', 1004],
          ['2-5-late', 1009],
          ['2-10-late', 1014]
        ]
      },
      senior_grand: {
        label: '高级春秋三冠',
        entries: [
          ['3-3-late', 1003],
          ['3-4-late', 1006],
          ['3-6-late', 1012],
          ['3-10-late', 1016],
          ['3-11-late', 1019],
          ['3-12-late', 1023]
        ]
      },
      dirt_g1: {
        label: '泥地 GⅠ 刷粉路线',
        entries: [
          ['1-12-late', 1108],
          ['2-7-early', 1102],
          ['2-11-early', 1105],
          ['2-12-early', 1020],
          ['2-12-late', 1106],
          ['3-2-late', 1001],
          ['3-6-late', 1101]
        ]
      }
    };

    function getTurnSlotKey(y, m, h) {
      return `${y}-${m}-${h}`;
    }

    function parseTurnSlotKey(key) {
      const [y, m, h] = key.split('-');
      return { year: Number(y), month: Number(m), half: h };
    }

    function getTurnNumber(y, m, h) {
      // 育成回合序号：第一年1月上=1 ... 第三年12月下=72
      return (y - 1) * 24 + (m - 1) * 2 + (h === 'early' ? 1 : 2);
    }

    function formatTurnSlot(y, m, h) {
      const yName = y === 1 ? '第一年' : (y === 2 ? '第二年' : '第三年');
      return `${yName} ${m}月 ${h === 'early' ? '上半' : '下半'}`;
    }

    function getGradeBadgeClass(grade) {
      if (grade === 'GⅠ') return 'race-badge-g1';
      if (grade === 'GⅡ') return 'race-badge-g2';
      if (grade === 'GⅢ') return 'race-badge-g3';
      if (grade === 'OP') return 'race-badge-op';
      return 'race-badge-preop';
    }

    function getRacesForSlot(slotKey) {
      return WIKI_RACES
        .filter(r => r.slots.includes(slotKey))
        .sort((a, b) => (RACE_GRADE_ORDER[a.grade] - RACE_GRADE_ORDER[b.grade]) || (b.fans - a.fans));
    }

    function getForcedRacesMap(prof) {
      if (!prof.strategy) prof.strategy = defaultProfile().strategy;
      if (!prof.strategy.forcedRaces || typeof prof.strategy.forcedRaces !== 'object') {
        prof.strategy.forcedRaces = {};
      }
      return prof.strategy.forcedRaces;
    }

    function setForcedRaceForSlot(slotKey, raceId) {
      const prof = getActiveProfile();
      const map = getForcedRacesMap(prof);
      const race = WIKI_RACES.find(r => r.id === raceId);
      if (!race) return;

      if (map[slotKey] && map[slotKey].raceId === raceId) {
        delete map[slotKey];
        saveState();
        renderRaceScheduler(prof);
        renderStrategy(prof);
        showToast(`已取消 ${formatTurnSlot(...Object.values(parseTurnSlotKey(slotKey)))} 的强制比赛`, 'pout');
      } else {
        map[slotKey] = {
          raceId: race.id,
          name: race.name,
          alias: race.alias || '',
          grade: race.grade,
          venue: race.venue,
          surface: race.surface,
          len: race.len,
          dist: race.dist,
          fans: race.fans
        };
        saveState();
        renderRaceScheduler(prof);
        renderStrategy(prof);
        const p = parseTurnSlotKey(slotKey);
        showToast(`已设强制：${formatTurnSlot(p.year, p.month, p.half)} → ${race.name}`, 'excited');
      }
    }

    function removeForcedRace(slotKey) {
      const prof = getActiveProfile();
      const map = getForcedRacesMap(prof);
      if (!map[slotKey]) return;
      const oldName = map[slotKey].name;
      delete map[slotKey];
      saveState();
      renderRaceScheduler(prof);
      renderStrategy(prof);
      showToast(`已移除强制比赛：${oldName}`, 'pout');
    }

    function renderRaceScheduler(prof) {
      const map = getForcedRacesMap(prof);
      const entries = Object.entries(map).sort((a, b) => {
        const pa = parseTurnSlotKey(a[0]);
        const pb = parseTurnSlotKey(b[0]);
        return getTurnNumber(pa.year, pa.month, pa.half) - getTurnNumber(pb.year, pb.month, pb.half);
      });

      // 1. Update Nav badges & top KPIs
      const totalTurns = entries.length;
      const g1Count = entries.filter(([, v]) => v.grade === 'GⅠ').length;
      const estFans = entries.reduce((sum, [, v]) => sum + (Number(v.fans) || 0), 0);

      const navBadge = document.getElementById('navForcedRaceBadge');
      const mobBadge = document.getElementById('mobileForcedRaceBadge');
      if (navBadge) {
        navBadge.textContent = String(totalTurns);
        navBadge.classList.toggle('bg-emerald-100', totalTurns > 0);
        navBadge.classList.toggle('text-emerald-700', totalTurns > 0);
        navBadge.classList.toggle('bg-rose-100', totalTurns === 0);
        navBadge.classList.toggle('text-rose-700', totalTurns === 0);
      }
      if (mobBadge) {
        mobBadge.textContent = String(totalTurns);
        mobBadge.classList.toggle('hidden', totalTurns === 0);
      }

      document.getElementById('raceStatTotalTurns').textContent = String(totalTurns);
      document.getElementById('raceStatG1Count').textContent = String(g1Count);
      document.getElementById('raceStatEstFans').textContent = `+${estFans.toLocaleString()}`;

      // Update mascot expression dynamically
      const mascotEl = document.getElementById('raceTabMascotImg');
      if (mascotEl) {
        const key = totalTurns >= 5 ? 'sparkle' : (totalTurns > 0 ? 'excited' : 'happy');
        const exp = MASCOT_EXPRESSIONS.find(e => e.key === key);
        if (exp) mascotEl.src = exp.img;
      }

      // 2. Render Year selector
      const yearBox = document.getElementById('raceYearButtons');
      yearBox.innerHTML = [1, 2, 3].map(y => {
        const count = entries.filter(([k]) => k.startsWith(`${y}-`)).length;
        const active = raceUiState.year === y;
        return `
          <button type="button" data-sel-year="${y}" class="relative px-3 py-2.5 rounded-xl border text-left transition ${active ? 'turn-pill-active' : 'bg-white border-slate-200 hover:border-rose-300 text-slate-700'}">
            <div class="flex items-center justify-between gap-1">
              <span class="text-xs sm:text-sm font-extrabold">${YEAR_LABELS[y].title}</span>
              ${count > 0 ? `<span class="px-1.5 py-0.5 rounded-full text-[10px] font-bold ${active ? 'bg-white/25 text-white' : 'bg-rose-100 text-rose-700'}">${count}场</span>` : ''}
            </div>
            <div class="text-[10px] mt-0.5 ${active ? 'text-rose-100' : 'text-slate-400'}">${YEAR_LABELS[y].sub}</div>
          </button>
        `;
      }).join('');

      yearBox.querySelectorAll('[data-sel-year]').forEach(btn => {
        btn.addEventListener('click', () => {
          const newYear = Number(btn.dataset.selYear);
          raceUiState.year = newYear;
          if (newYear === 1 && raceUiState.month < 7) {
            raceUiState.month = 7;
            raceUiState.half = 'late';
          }
          renderRaceScheduler(getActiveProfile());
        });
      });

      // 3. Render Month selector (1..12)
      const monthHint = document.getElementById('raceMonthHint');
      monthHint.textContent = raceUiState.year === 1 ? '第一年 1–6月 为出道战筹备期，7月下半起开放常规赛事' : '点击月份快速切换该月上下半赛程';

      const monthBox = document.getElementById('raceMonthButtons');
      monthBox.innerHTML = Array.from({ length: 12 }, (_, idx) => idx + 1).map(m => {
        const active = raceUiState.month === m;
        const hasEarly = !!map[getTurnSlotKey(raceUiState.year, m, 'early')];
        const hasLate = !!map[getTurnSlotKey(raceUiState.year, m, 'late')];
        const scheduledCnt = (hasEarly ? 1 : 0) + (hasLate ? 1 : 0);
        const availCnt = getRacesForSlot(getTurnSlotKey(raceUiState.year, m, 'early')).length
                       + getRacesForSlot(getTurnSlotKey(raceUiState.year, m, 'late')).length;
        const isPreDebut = raceUiState.year === 1 && availCnt === 0;
        return `
          <button type="button" data-sel-month="${m}" class="relative px-2 py-2 rounded-xl border text-center transition ${
            active
              ? 'turn-pill-active'
              : (isPreDebut ? 'bg-slate-50 border-slate-100 text-slate-400 hover:border-slate-200' : 'bg-white border-slate-200 text-slate-700 hover:border-rose-300')
          }">
            <div class="text-xs font-bold">${m}月</div>
            <div class="text-[10px] mt-0.5 ${active ? 'text-rose-100' : 'text-slate-400'}">${isPreDebut ? '出道前' : `${availCnt}场`}</div>
            ${scheduledCnt > 0 ? `<span class="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-emerald-500 text-white text-[9px] font-bold flex items-center justify-center shadow">${scheduledCnt}</span>` : ''}
          </button>
        `;
      }).join('');

      monthBox.querySelectorAll('[data-sel-month]').forEach(btn => {
        btn.addEventListener('click', () => {
          raceUiState.month = Number(btn.dataset.selMonth);
          // If early has 0 races and late has races, auto-switch to late for convenience
          const earlyCnt = getRacesForSlot(getTurnSlotKey(raceUiState.year, raceUiState.month, 'early')).length;
          const lateCnt = getRacesForSlot(getTurnSlotKey(raceUiState.year, raceUiState.month, 'late')).length;
          if (raceUiState.half === 'early' && earlyCnt === 0 && lateCnt > 0) {
            raceUiState.half = 'late';
          }
          renderRaceScheduler(getActiveProfile());
        });
      });

      // 4. Render Half (上半 / 下半) selector
      const halfBox = document.getElementById('raceHalfButtons');
      halfBox.innerHTML = [
        { key: 'early', label: '上半（前半）' },
        { key: 'late', label: '下半（后半）' }
      ].map(item => {
        const slot = getTurnSlotKey(raceUiState.year, raceUiState.month, item.key);
        const active = raceUiState.half === item.key;
        const avail = getRacesForSlot(slot).length;
        const forced = map[slot];
        return `
          <button type="button" data-sel-half="${item.key}" class="px-3.5 py-2.5 rounded-xl border text-left transition flex items-center justify-between gap-2 ${
            active ? 'turn-pill-active' : 'bg-white border-slate-200 text-slate-700 hover:border-rose-300'
          }">
            <div>
              <div class="text-xs sm:text-sm font-extrabold">${item.label}</div>
              <div class="text-[11px] mt-0.5 ${active ? 'text-rose-100' : 'text-slate-400'}">
                ${forced ? `已强排：${forced.name}` : `当回合可选 ${avail} 场`}
              </div>
            </div>
            ${forced ? `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${active ? 'bg-white/25 text-white' : 'bg-emerald-100 text-emerald-700'}">✓ 已设</span>` : `<span class="text-xs font-semibold ${active ? 'text-rose-100' : 'text-slate-400'}">${avail}</span>`}
          </button>
        `;
      }).join('');

      halfBox.querySelectorAll('[data-sel-half]').forEach(btn => {
        btn.addEventListener('click', () => {
          raceUiState.half = btn.dataset.selHalf;
          renderRaceScheduler(getActiveProfile());
        });
      });

      // 5. Current turn summary bar
      const curSlot = getTurnSlotKey(raceUiState.year, raceUiState.month, raceUiState.half);
      const allTurnRaces = getRacesForSlot(curSlot);
      const curForced = map[curSlot];

      document.getElementById('currentTurnIndexPill').textContent = `第 ${getTurnNumber(raceUiState.year, raceUiState.month, raceUiState.half)} 回合`;
      document.getElementById('currentTurnLabel').textContent = formatTurnSlot(raceUiState.year, raceUiState.month, raceUiState.half);
      document.getElementById('currentTurnAvailCount').textContent = `可选 ${allTurnRaces.length} 场`;

      const selBadge = document.getElementById('currentTurnSelectedBadge');
      const clearCurBtn = document.getElementById('btnClearCurrentTurnRace');
      if (curForced) {
        selBadge.innerHTML = `<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 font-bold"><span class="px-1.5 py-0.2 rounded text-[10px] ${getGradeBadgeClass(curForced.grade)}">${curForced.grade}</span>强制出战：${escapeHtml(curForced.name)}</span>`;
        clearCurBtn.classList.remove('hidden');
      } else {
        selBadge.innerHTML = `<span class="text-slate-400">当前回合未设置强制比赛（按默认策略执行）</span>`;
        clearCurBtn.classList.add('hidden');
      }

      // 6. Filter current turn races
      const filtered = allTurnRaces.filter(r => {
        if (raceUiState.grade !== 'ALL' && r.grade !== raceUiState.grade) return false;
        if (raceUiState.surface !== 'ALL' && r.surface !== raceUiState.surface) return false;
        if (raceUiState.dist !== 'ALL' && r.dist !== raceUiState.dist) return false;
        return true;
      });

      // Highlight filter buttons
      document.querySelectorAll('.rf-grade').forEach(b => {
        const on = b.dataset.fg === raceUiState.grade;
        b.className = `rf-grade px-2 py-0.5 rounded-md text-[11px] font-semibold transition ${on ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`;
      });
      document.querySelectorAll('.rf-surface').forEach(b => {
        const on = b.dataset.fs === raceUiState.surface;
        b.className = `rf-surface px-2 py-0.5 rounded-md text-[11px] font-semibold transition ${on ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`;
      });
      document.querySelectorAll('.rf-dist').forEach(b => {
        const on = b.dataset.fd === raceUiState.dist;
        b.className = `rf-dist px-2 py-0.5 rounded-md text-[11px] font-semibold transition ${on ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`;
      });

      // 7. Render race cards
      const cardsBox = document.getElementById('turnRaceCards');
      if (allTurnRaces.length === 0) {
        const sleepyExp = MASCOT_EXPRESSIONS.find(e => e.key === 'sleepy');
        cardsBox.innerHTML = `
          <div class="md:col-span-2 rounded-2xl border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center space-y-2">
            ${sleepyExp ? `<img src="${sleepyExp.img}" alt="暂无赛事" class="w-16 h-16 mx-auto object-contain opacity-90" />` : ''}
            <div class="text-sm font-bold text-slate-700">当前回合没有常规开放赛事</div>
            <p class="text-xs text-slate-500">${raceUiState.year === 1 && raceUiState.month <= 7 ? '第一年 6 月下半为出道战，7 月下半起才开放可预约的常规比赛。' : '请切换其他月份或上下半时段查看可跑比赛。'}</p>
          </div>
        `;
      } else if (filtered.length === 0) {
        cardsBox.innerHTML = `
          <div class="md:col-span-2 rounded-2xl border border-dashed border-slate-200 bg-slate-50/70 p-6 text-center space-y-2">
            <div class="text-sm font-bold text-slate-700">当前筛选条件下无匹配比赛</div>
            <p class="text-xs text-slate-500">本回合共有 ${allTurnRaces.length} 场赛事，可重置上方等级 / 场地 / 距离筛选查看全部。</p>
          </div>
        `;
      } else {
        cardsBox.innerHTML = filtered.map(r => {
          const isSelected = curForced && curForced.raceId === r.id;
          const surfaceTag = r.surface === '草地'
            ? '<span class="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-semibold">草地</span>'
            : '<span class="px-1.5 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 text-[10px] font-semibold">泥地</span>';
          const notes = r.note ? r.note.split(',').filter(Boolean).map(n => `<span class="px-1.5 py-0.5 rounded bg-rose-50 text-rose-700 text-[10px] font-medium">${escapeHtml(n.trim())}</span>`).join('') : '';
          const statsTag = r.stats ? `<span class="px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 text-[10px] font-medium">属性: ${escapeHtml(r.stats)}</span>` : '';
          return `
            <div data-pick-race="${r.id}" class="race-card-item cursor-pointer rounded-2xl border p-3.5 bg-white flex flex-col justify-between gap-2.5 ${isSelected ? 'race-card-selected' : 'border-slate-200 hover:border-rose-300'}">
              <div class="space-y-1.5">
                <div class="flex items-start justify-between gap-2">
                  <div class="flex items-center gap-2 flex-wrap">
                    <span class="px-2 py-0.5 rounded-md text-[11px] font-extrabold tracking-wide ${getGradeBadgeClass(r.grade)}">${r.grade}</span>
                    <span class="text-sm font-extrabold text-slate-900">${escapeHtml(r.name)}</span>
                  </div>
                  ${isSelected
                    ? '<span class="shrink-0 px-2 py-0.5 rounded-full bg-emerald-600 text-white text-[10px] font-bold">✓ 已设强制</span>'
                    : '<span class="shrink-0 px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-semibold">设为强制</span>'}
                </div>
                ${r.alias ? `<div class="text-[11px] text-slate-400">常用 / 繁中名：${escapeHtml(r.alias)}</div>` : ''}
                <div class="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-600">
                  ${surfaceTag}
                  <span class="px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 font-semibold">${r.len}m · ${r.dist}</span>
                  <span class="px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">${escapeHtml(r.venue)} · ${escapeHtml(r.dir)}时针</span>
                </div>
                ${(notes || statsTag) ? `<div class="flex flex-wrap gap-1 pt-0.5">${notes}${statsTag}</div>` : ''}
              </div>
              <div class="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px]">
                <span class="font-bold text-emerald-700">1着 +${r.fans.toLocaleString()} 粉</span>
                <span class="text-slate-400">报名需 ≥ ${r.req.toLocaleString()} 粉</span>
              </div>
            </div>
          `;
        }).join('');

        cardsBox.querySelectorAll('[data-pick-race]').forEach(card => {
          card.addEventListener('click', () => {
            setForcedRaceForSlot(curSlot, Number(card.dataset.pickRace));
          });
        });
      }

      // 8. Render Chronological Timeline on right
      const timelineBox = document.getElementById('forcedRaceTimeline');
      if (entries.length === 0) {
        const snackExp = MASCOT_EXPRESSIONS.find(e => e.key === 'snack');
        timelineBox.innerHTML = `
          <div class="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-6 text-center space-y-2">
            ${snackExp ? `<img src="${snackExp.img}" alt="暂无排程" class="w-14 h-14 mx-auto object-contain opacity-90" />` : ''}
            <div class="text-xs font-bold text-slate-700">暂未排定任何强制比赛</div>
            <p class="text-[11px] text-slate-500">在左侧选择年份、月份与上下半后点击比赛卡片，或使用上方「快捷路线预设」一键排程。</p>
          </div>
        `;
      } else {
        timelineBox.innerHTML = entries.map(([slotKey, item]) => {
          const p = parseTurnSlotKey(slotKey);
          const isCurrent = slotKey === curSlot;
          return `
            <div class="group rounded-xl border p-2.5 transition flex items-center justify-between gap-2 ${isCurrent ? 'border-rose-400 bg-rose-50/60' : 'border-slate-200 bg-white hover:border-rose-200'}">
              <button type="button" data-jump-slot="${slotKey}" class="flex-1 text-left min-w-0">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <span class="text-[10px] font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">${formatTurnSlot(p.year, p.month, p.half)}</span>
                  <span class="text-[10px] font-extrabold px-1.5 py-0.5 rounded ${getGradeBadgeClass(item.grade)}">${item.grade}</span>
                </div>
                <div class="text-xs font-extrabold text-slate-900 truncate mt-1">${escapeHtml(item.name)}</div>
                <div class="text-[10px] text-slate-500 mt-0.5">${item.surface} ${item.len}m · ${item.dist} · +${(item.fans || 0).toLocaleString()}粉</div>
              </button>
              <button type="button" data-remove-slot="${slotKey}" title="移除该回合强制赛" class="w-6 h-6 rounded-lg text-slate-400 hover:bg-rose-100 hover:text-rose-600 flex items-center justify-center shrink-0 transition">✕</button>
            </div>
          `;
        }).join('');

        timelineBox.querySelectorAll('[data-jump-slot]').forEach(btn => {
          btn.addEventListener('click', () => {
            const p = parseTurnSlotKey(btn.dataset.jumpSlot);
            raceUiState.year = p.year;
            raceUiState.month = p.month;
            raceUiState.half = p.half;
            renderRaceScheduler(getActiveProfile());
          });
        });
        timelineBox.querySelectorAll('[data-remove-slot]').forEach(btn => {
          btn.addEventListener('click', () => removeForcedRace(btn.dataset.removeSlot));
        });
      }

      // 9. Update global search panel if active
      renderGlobalRaceSearch(prof);
    }

    function renderGlobalRaceSearch(prof) {
      const q = (raceUiState.search || '').trim().toLowerCase();
      const panel = document.getElementById('globalRaceSearchPanel');
      const clearBtn = document.getElementById('btnClearRaceSearch');
      if (!q) {
        panel.classList.add('hidden');
        clearBtn.classList.add('hidden');
        return;
      }
      clearBtn.classList.remove('hidden');
      panel.classList.remove('hidden');

      const map = getForcedRacesMap(prof);
      const matches = WIKI_RACES.filter(r =>
        r.name.toLowerCase().includes(q) ||
        (r.alias && r.alias.toLowerCase().includes(q)) ||
        r.venue.toLowerCase().includes(q) ||
        r.grade.toLowerCase().includes(q) ||
        (r.note && r.note.toLowerCase().includes(q))
      ).sort((a, b) => (RACE_GRADE_ORDER[a.grade] - RACE_GRADE_ORDER[b.grade]) || (b.fans - a.fans));

      document.getElementById('globalRaceSearchTitle').textContent = `全赛程搜索「${raceUiState.search.trim()}」匹配到 ${matches.length} 场`;
      const listEl = document.getElementById('globalRaceSearchList');
      if (matches.length === 0) {
        listEl.innerHTML = '<div class="md:col-span-2 text-xs text-slate-400 py-3 text-center">未找到匹配的赛事，可尝试输入「德比」「天皇」「有马」「宝冢」「大井」等关键词</div>';
        return;
      }
      listEl.innerHTML = matches.slice(0, 30).map(r => {
        const slotBtns = r.slots.map(sk => {
          const p = parseTurnSlotKey(sk);
          const isSet = map[sk] && map[sk].raceId === r.id;
          return `
            <button type="button" data-gs-slot="${sk}" data-gs-race="${r.id}" class="px-2 py-0.5 rounded-md text-[10px] font-bold border transition ${
              isSet ? 'bg-emerald-600 text-white border-emerald-600' : 'bg-slate-50 hover:bg-rose-50 text-slate-700 hover:text-rose-700 border-slate-200'
            }">
              ${isSet ? '✓ ' : ''}${formatTurnSlot(p.year, p.month, p.half)}
            </button>
          `;
        }).join('');
        return `
          <div class="rounded-xl border border-slate-200 p-2.5 bg-slate-50/50 flex flex-col gap-1.5">
            <div class="flex items-center gap-1.5 flex-wrap">
              <span class="px-1.5 py-0.5 rounded text-[10px] font-extrabold ${getGradeBadgeClass(r.grade)}">${r.grade}</span>
              <span class="text-xs font-extrabold text-slate-900">${escapeHtml(r.name)}</span>
              ${r.alias ? `<span class="text-[10px] text-slate-400">(${escapeHtml(r.alias)})</span>` : ''}
            </div>
            <div class="text-[10px] text-slate-500">${r.venue} · ${r.surface} ${r.len}m (${r.dist}) · +${r.fans.toLocaleString()}粉</div>
            <div class="flex flex-wrap gap-1 pt-0.5">${slotBtns}</div>
          </div>
        `;
      }).join('');

      listEl.querySelectorAll('[data-gs-slot]').forEach(btn => {
        btn.addEventListener('click', () => {
          const sk = btn.dataset.gsSlot;
          const rid = Number(btn.dataset.gsRace);
          const p = parseTurnSlotKey(sk);
          raceUiState.year = p.year;
          raceUiState.month = p.month;
          raceUiState.half = p.half;
          setForcedRaceForSlot(sk, rid);
        });
      });
    }

    // 绑定自定义强制赛程交互事件
    function stepRaceTurn(delta) {
      let idx = getTurnNumber(raceUiState.year, raceUiState.month, raceUiState.half) + delta;
      if (idx < 14) idx = 14; // 第一年7月下半（首个常规赛回合）
      if (idx > 72) idx = 72; // 第三年12月下半
      const zero = idx - 1;
      raceUiState.year = Math.floor(zero / 24) + 1;
      raceUiState.month = Math.floor((zero % 24) / 2) + 1;
      raceUiState.half = (zero % 2 === 0) ? 'early' : 'late';
      renderRaceScheduler(getActiveProfile());
    }

    document.getElementById('btnPrevRaceTurn').addEventListener('click', () => stepRaceTurn(-1));
    document.getElementById('btnNextRaceTurn').addEventListener('click', () => stepRaceTurn(1));
    document.getElementById('btnClearCurrentTurnRace').addEventListener('click', () => {
      removeForcedRace(getTurnSlotKey(raceUiState.year, raceUiState.month, raceUiState.half));
    });
    document.getElementById('btnClearAllForcedRaces').addEventListener('click', () => {
      const prof = getActiveProfile();
      prof.strategy.forcedRaces = {};
      saveState();
      renderRaceScheduler(prof);
      renderStrategy(prof);
      showToast('已清空所有回合强制比赛', 'pout');
    });

    document.querySelectorAll('[data-race-preset]').forEach(btn => {
      btn.addEventListener('click', () => {
        const preset = RACE_PRESETS[btn.dataset.racePreset];
        if (!preset) return;
        const prof = getActiveProfile();
        const map = getForcedRacesMap(prof);
        preset.entries.forEach(([sk, rid]) => {
          const r = WIKI_RACES.find(x => x.id === rid);
          if (!r) return;
          map[sk] = {
            raceId: r.id,
            name: r.name,
            alias: r.alias || '',
            grade: r.grade,
            venue: r.venue,
            surface: r.surface,
            len: r.len,
            dist: r.dist,
            fans: r.fans
          };
        });
        const firstSlot = parseTurnSlotKey(preset.entries[0][0]);
        raceUiState.year = firstSlot.year;
        raceUiState.month = firstSlot.month;
        raceUiState.half = firstSlot.half;
        saveState();
        renderRaceScheduler(prof);
        renderStrategy(prof);
        showToast(`已载入「${preset.label}」（共 ${preset.entries.length} 场）`, 'sparkle');
      });
    });

    document.querySelectorAll('.rf-grade').forEach(btn => {
      btn.addEventListener('click', () => {
        raceUiState.grade = btn.dataset.fg;
        renderRaceScheduler(getActiveProfile());
      });
    });
    document.querySelectorAll('.rf-surface').forEach(btn => {
      btn.addEventListener('click', () => {
        raceUiState.surface = btn.dataset.fs;
        renderRaceScheduler(getActiveProfile());
      });
    });
    document.querySelectorAll('.rf-dist').forEach(btn => {
      btn.addEventListener('click', () => {
        raceUiState.dist = btn.dataset.fd;
        renderRaceScheduler(getActiveProfile());
      });
    });

    document.getElementById('inputGlobalRaceSearch').addEventListener('input', e => {
      raceUiState.search = e.target.value;
      renderGlobalRaceSearch(getActiveProfile());
    });
    document.getElementById('btnClearRaceSearch').addEventListener('click', () => {
      raceUiState.search = '';
      document.getElementById('inputGlobalRaceSearch').value = '';
      renderGlobalRaceSearch(getActiveProfile());
    });

    document.getElementById('btnJumpToRaceScheduler').addEventListener('click', () => {
      switchTab('races');
    });

    document.getElementById('btnExportRaceSchedule').addEventListener('click', () => {
      const prof = getActiveProfile();
      const map = getForcedRacesMap(prof);
      const schedule = Object.entries(map)
        .map(([sk, item]) => {
          const p = parseTurnSlotKey(sk);
          return {
            turn: getTurnNumber(p.year, p.month, p.half),
            year: p.year,
            month: p.month,
            half: p.half === 'early' ? '上半' : '下半',
            slot_key: sk,
            race_id: item.raceId,
            name: item.name,
            alias: item.alias || '',
            grade: item.grade,
            venue: item.venue,
            surface: item.surface,
            length: item.len,
            dist: item.dist,
            fans: item.fans
          };
        })
        .sort((a, b) => a.turn - b.turn);
      const blob = new Blob([JSON.stringify({ profile: prof.name, forced_races: schedule }, null, 2)], { type: 'application/json' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `crownstride_forced_races_${prof.id}.json`;
      a.click();
      URL.revokeObjectURL(a.href);
      showToast(`已导出 ${schedule.length} 场强制赛程 JSON`, 'happy');
    });


    // 全局状态条点击跳转运行监控
    document.getElementById('globalRunStatusPill').addEventListener('click', () => switchTab('monitor'));

    // 协助卡组大图卡片 / 紧凑列表切换
    document.getElementById('btnDeckViewCards').addEventListener('click', () => {
      state.deckViewMode = 'cards';
      saveState();
      renderOverview(getActiveProfile());
    });
    document.getElementById('btnDeckViewCompact').addEventListener('click', () => {
      state.deckViewMode = 'compact';
      saveState();
      renderOverview(getActiveProfile());
    });

    // 只看已固定 + 清除全部固定事件
    document.getElementById('chkSearchFixedOnly').addEventListener('change', (e) => {
      eventSearchFixedOnly = e.target.checked;
      renderEventSearchResults(getActiveProfile());
    });
    document.getElementById('btnClearAllFixedEvents').addEventListener('click', () => {
      const prof = getActiveProfile();
      prof.cardEventChoices = {};
      saveState();
      renderOverview(prof);
      renderStrategy(prof);
      showToast('已清除全部已固定的协助卡事件选项', 'pout');
    });

    // 粉丝策略阈值可输入数字双向联动
    document.getElementById('valG1Thresh').addEventListener('input', (e) => {
      const v = Math.max(40, Math.min(160, Number(e.target.value) || 100));
      const prof = getActiveProfile();
      prof.strategy.g1Thresh = v;
      document.getElementById('strG1Thresh').value = v;
      saveState();
      renderOverview(prof);
    });
    document.getElementById('valFallbackThresh').addEventListener('input', (e) => {
      const v = Math.max(20, Math.min(120, Number(e.target.value) || 70));
      const prof = getActiveProfile();
      prof.strategy.fallbackThresh = v;
      document.getElementById('strFallbackThresh').value = v;
      saveState();
      renderOverview(prof);
    });
    document.getElementById('strLastTurnWindow').addEventListener('input', (e) => {
      const v = Math.max(1, Math.min(5, Number(e.target.value) || 1));
      const prof = getActiveProfile();
      prof.strategy.lastTurnWindow = v;
      saveState();
    });

    // 回复TP 选「体力药+萝卜」二次确认与上限控制
    function syncTpJewelCapBadge() {
      const prof = getActiveProfile();
      const btn = document.getElementById('btnTpJewelCap');
      if (!btn) return;
      const isJewel = (prof.strategy && prof.strategy.tpRefill) === 'jewel';
      btn.classList.toggle('hidden', !isJewel);
      const cap = (prof.strategy && prof.strategy.tpJewelCap) || 3;
      btn.textContent = `萝卜上限 ${cap}次`;
    }

    function openTpJewelConfirmModal(onCancelRevert) {
      const prof = getActiveProfile();
      const curCap = (prof.strategy && prof.strategy.tpJewelCap) || 3;
      openModal('确认启用萝卜回复 TP', `
        <div class="space-y-4 text-xs">
          <div class="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900">
            <div class="font-bold">将涉及消耗宝石（萝卜）</div>
            <p class="text-[11px] mt-1">体力药用尽后自动花费萝卜回复 TP。请设置单次启动允许消耗萝卜的最高次数上限以防误耗：</p>
          </div>
          <div class="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200">
            <span class="font-semibold text-slate-700">单次启动萝卜回复上限（次）</span>
            <input id="inputTpJewelCapModal" type="number" min="1" max="20" value="${curCap}" class="w-16 text-center font-mono font-bold bg-white border border-slate-300 rounded-lg px-2 py-1" />
          </div>
          <div class="flex justify-end gap-2">
            <button id="btnCancelJewelTp" type="button" class="px-3.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold">取消（改回优先体力药）</button>
            <button id="btnConfirmJewelTp" type="button" class="px-3.5 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-600 text-white font-bold">确认启用</button>
          </div>
        </div>
      `);
      document.getElementById('btnCancelJewelTp').addEventListener('click', () => {
        if (onCancelRevert) {
          prof.strategy.tpRefill = 'bottle';
          document.getElementById('strTpRefill').value = 'bottle';
          saveState();
          renderOverview(prof);
          updateCareerControlUI();
          syncTpJewelCapBadge();
        }
        closeModal();
      });
      document.getElementById('btnConfirmJewelTp').addEventListener('click', () => {
        const cap = Math.max(1, Math.min(20, Number(document.getElementById('inputTpJewelCapModal').value) || 3));
        prof.strategy.tpRefill = 'jewel';
        prof.strategy.tpJewelCap = cap;
        saveState();
        renderOverview(prof);
        updateCareerControlUI();
        syncTpJewelCapBadge();
        closeModal();
        showToast(`已启用体力药+萝卜回复（上限 ${cap} 次）`, 'wink');
      });
    }

    document.getElementById('strTpRefill').addEventListener('change', (e) => {
      if (e.target.value === 'jewel') {
        openTpJewelConfirmModal(true);
      } else {
        syncTpJewelCapBadge();
      }
    });
    document.getElementById('btnTpJewelCap').addEventListener('click', () => openTpJewelConfirmModal(false));

    syncTpJewelCapBadge();
    updateGlobalHeaderStatus();


    // ================= v12 运维与体验增强模块 =================
    let logFollowEnabled = true;
    let notifyEnabled = false;
    let baselineRunId = '20261217_newcareer3';

    const RUN_HISTORY = [
      {
        id: '20261217_newcareer3',
        summary: '黄金船 · 国服 U.A.F. 速耐力（卡组1）',
        date: '2026-12-17 19:42',
        turn: 77,
        maxTurn: 77,
        races: 15,
        uaf: '5/5 满贯',
        fans: 312400,
        pt: 3341,
        stats: [1364, 1129, 1270, 1337, 1187],
        stopReason: 'career_finished',
        fanVerify: 'PASS',
        runVerify: '待核验（未落盘T77）',
        archiveSize: '2.4 MB',
        summaryMd: `# 星冕育成报告 · 20261217_newcareer3\n\n- 角色：黄金船（国服 U.A.F.）\n- 卡组：卡组1 · 速耐力标准编队\n- 回合：77 / 77（URA决胜系列赛 第1名）\n- 五维：1364 / 1129 / 1270 / 1337 / 1187（总计 6,287）\n- 技能Pt（未花）：3,341\n- 比赛：15 场 · 粉丝：312,400 · U.A.F.：5/5 满贯\n- 停手原因：career_finished（识别培育结束确认，安全停手）\n- 粉丝策略校验：PASS (0 err)\n- 整局日志校验：待核验（T77 仅记录终局状态未单独落盘）`,
        turnsJsonl: `{"turn":75,"date":"第3年 12月下","action":"train_speed","stats":[1328,1112,1245,1315,1164],"pt":3180,"energy":74.2}\n{"turn":76,"date":"URA决胜·半决赛","action":"race_ura_semi","stats":[1346,1120,1258,1326,1176],"pt":3255,"energy":71.0}\n{"turn":77,"date":"URA决胜·决赛","action":"career_end_confirm","stop_reason":"career_finished","stats":[1364,1129,1270,1337,1187],"pt":3341}`
      },
      {
        id: '20261216_newcareer2',
        summary: '小栗帽 · 国服 U.A.F. 先行（卡组2）',
        date: '2026-12-16 23:15',
        turn: 77,
        maxTurn: 77,
        races: 13,
        uaf: '4/5',
        fans: 268900,
        pt: 2980,
        stats: [1298, 1085, 1210, 1265, 1140],
        stopReason: 'career_finished',
        fanVerify: 'PASS',
        runVerify: 'PASS',
        archiveSize: '2.1 MB',
        summaryMd: `# 星冕育成报告 · 20261216_newcareer2\n\n- 角色：小栗帽（国服 U.A.F.）\n- 回合：77 / 77（URA决胜 第1名）\n- 五维：1298 / 1085 / 1210 / 1265 / 1140（总计 5,998）\n- 技能Pt（未花）：2,980\n- 比赛：13 场 · 粉丝：268,900 · U.A.F.：4/5\n- 停手原因：career_finished\n- 校验：粉丝策略 PASS · 整局日志 PASS`,
        turnsJsonl: `{"turn":76,"date":"URA决胜·半决赛","action":"race_ura_semi","stats":[1282,1076,1198,1254,1129],"pt":2890}\n{"turn":77,"date":"URA决胜·决赛","action":"career_end_confirm","stop_reason":"career_finished","stats":[1298,1085,1210,1265,1140],"pt":2980}`
      },
      {
        id: '20261215_testrun1',
        summary: '东海帝王 · 粉丝策略测试',
        date: '2026-12-15 16:08',
        turn: 42,
        maxTurn: 77,
        races: 7,
        uaf: '2/5',
        fans: 94200,
        pt: 1410,
        stats: [812, 654, 730, 690, 645],
        stopReason: 'unknown_page',
        fanVerify: 'PASS',
        runVerify: 'WARN（中断）',
        archiveSize: '1.2 MB',
        summaryMd: `# 星冕育成报告 · 20261215_testrun1\n\n- 角色：东海帝王\n- 回合：42 / 77（中途触发未知页面停手）\n- 五维：812 / 654 / 730 / 690 / 645（总计 3,531）\n- 停手原因：unknown_page（活动公告弹窗遮挡）\n- 建议：手动关闭弹窗后可继续育成`,
        turnsJsonl: `{"turn":41,"date":"第2年 9月下","action":"train_stamina","stats":[812,654,730,690,645],"pt":1410}\n{"turn":42,"date":"第2年 10月上","action":"pause_unknown_page","stop_reason":"unknown_page"}`
      }
    ];

    function openConfirmActionModal({ title, message, confirmText = '确认', cancelText = '取消', tone = 'amber', onConfirm, onCancel }) {
      const toneCls = tone === 'red'
        ? { box: 'bg-red-50 border-red-200 text-red-900', btn: 'bg-red-600 hover:bg-red-700 text-white' }
        : { box: 'bg-amber-50 border-amber-200 text-amber-900', btn: 'bg-amber-600 hover:bg-amber-700 text-white' };
      openModal(title, `
        <div class="space-y-4 text-xs">
          <div class="p-3.5 rounded-xl border ${toneCls.box} leading-relaxed">${escapeHtml(message)}</div>
          <div class="flex justify-end gap-2">
            <button id="btnConfirmModalCancel" type="button" class="px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold transition">${escapeHtml(cancelText)}</button>
            <button id="btnConfirmModalOk" type="button" class="px-3.5 py-2 rounded-xl font-bold transition shadow-sm ${toneCls.btn}">${escapeHtml(confirmText)}</button>
          </div>
        </div>
      `);
      document.getElementById('btnConfirmModalCancel').addEventListener('click', () => {
        closeModal();
        if (onCancel) onCancel();
      });
      document.getElementById('btnConfirmModalOk').addEventListener('click', () => {
        closeModal();
        if (onConfirm) onConfirm();
      });
    }

    function playAlertBeep() {
      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return;
        const ctx = new AudioCtx();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(740, ctx.currentTime);
        gain.gain.setValueAtTime(0.08, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start();
        osc.stop(ctx.currentTime + 0.35);
      } catch (e) {}
    }

    function triggerDesktopNotify(title, body) {
      if (!notifyEnabled) return;
      try {
        if ('Notification' in window && Notification.permission === 'granted') {
          new Notification(title, { body });
        }
      } catch (e) {}
    }

    function downloadTextFile(filename, content, mime = 'text/plain;charset=utf-8') {
      const blob = new Blob([content], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    }

    function syncFinishedBanner() {
      const banner = document.getElementById('monFinishedBanner');
      if (!banner) return;
      const show = careerRunState === 'finished' || !!simState.finished;
      banner.classList.toggle('hidden', !show);
      if (show) {
        const sSum = simState.stats.reduce((a, b) => a + b, 0);
        const elSum = document.getElementById('monEndStatSum');
        const elLine = document.getElementById('monEndStatLine');
        const elPt = document.getElementById('monEndSkillPt');
        if (elSum) elSum.textContent = sSum.toLocaleString();
        if (elLine) elLine.textContent = simState.stats.join('/');
        if (elPt) elPt.textContent = (simState.pt || 0).toLocaleString();
      }
    }

    function renderRunHistoryAndCompare() {
      const tbody = document.getElementById('runHistoryTableBody');
      const compareBox = document.getElementById('runCompareBox');
      const baseLbl = document.getElementById('baselineRunLabel');
      if (!tbody || !compareBox) return;

      const baseRun = RUN_HISTORY.find(r => r.id === baselineRunId) || RUN_HISTORY[0];
      if (baseLbl) baseLbl.textContent = baseRun.id;

      const curStats = simState.stats || [1364, 1129, 1270, 1337, 1187];
      const curSum = curStats.reduce((a, b) => a + b, 0);
      const baseSum = baseRun.stats.reduce((a, b) => a + b, 0);
      const statNames = ['速', '耐', '力', '毅', '智'];
      const diffBadge = (d) => {
        if (d === 0) return '<span class="text-slate-400 font-mono">±0</span>';
        return d > 0
          ? `<span class="text-emerald-700 font-mono font-bold">+${d}</span>`
          : `<span class="text-rose-600 font-mono font-bold">${d}</span>`;
      };

      compareBox.innerHTML = `
        <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div class="font-bold text-slate-800">基准局 vs 当前实时快照对比</div>
          <div class="text-[11px] text-slate-500">基准：<span class="font-mono text-amber-800 font-semibold">${escapeHtml(baseRun.id)}</span>（总 ${baseSum.toLocaleString()}） vs 当前（总 ${curSum.toLocaleString()} · 差值 ${diffBadge(curSum - baseSum)}）</div>
        </div>
        <div class="grid grid-cols-3 sm:grid-cols-6 gap-2 text-[11px]">
          ${statNames.map((n, i) => `
            <div class="p-2 rounded-lg bg-white border border-slate-200 flex items-center justify-between">
              <span class="font-bold text-slate-600">${n}</span>
              <span class="font-mono text-slate-900">${curStats[i]} <span class="text-[10px]">(${diffBadge(curStats[i] - baseRun.stats[i])})</span></span>
            </div>
          `).join('')}
          <div class="p-2 rounded-lg bg-white border border-slate-200 flex items-center justify-between">
            <span class="font-bold text-amber-700">Pt</span>
            <span class="font-mono text-slate-900">${simState.pt} <span class="text-[10px]">(${diffBadge(simState.pt - baseRun.pt)})</span></span>
          </div>
        </div>
      `;

      tbody.innerHTML = RUN_HISTORY.map(r => {
        const isBase = r.id === baseRun.id;
        const sum = r.stats.reduce((a, b) => a + b, 0);
        const stopCls = r.stopReason === 'career_finished'
          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
          : (r.stopReason === 'unknown_page' ? 'bg-rose-50 text-rose-700 border-rose-200' : 'bg-slate-100 text-slate-700 border-slate-200');
        return `
          <tr class="hover:bg-slate-50/80 transition ${isBase ? 'bg-amber-50/30' : ''}">
            <td class="py-2.5 pr-3">
              <div class="flex items-center gap-1.5">
                <span class="font-mono font-bold text-slate-900">${escapeHtml(r.id)}</span>
                ${isBase ? '<span class="text-[10px] px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-bold">基准</span>' : ''}
              </div>
              <div class="text-[11px] text-slate-500 mt-0.5">${escapeHtml(r.summary)} · ${escapeHtml(r.date)} · 总五维 ${sum.toLocaleString()}</div>
            </td>
            <td class="py-2.5 px-2 font-mono font-semibold text-slate-700 whitespace-nowrap">${r.turn}/${r.maxTurn}</td>
            <td class="py-2.5 px-2 whitespace-nowrap">
              <div class="font-semibold text-slate-800">${r.races} 场</div>
              <div class="text-[10px] text-slate-500">${r.fans.toLocaleString()} 粉</div>
            </td>
            <td class="py-2.5 px-2 font-semibold text-slate-700 whitespace-nowrap">${escapeHtml(r.uaf)}</td>
            <td class="py-2.5 px-2 whitespace-nowrap"><span class="px-1.5 py-0.5 rounded border text-[10px] font-mono font-semibold ${stopCls}">${escapeHtml(r.stopReason)}</span></td>
            <td class="py-2.5 px-2 whitespace-nowrap text-[10px]">
              <div class="text-emerald-700 font-bold">粉丝: ${escapeHtml(r.fanVerify)}</div>
              <div class="${r.runVerify === 'PASS' ? 'text-emerald-700' : 'text-amber-700'}">日志: ${escapeHtml(r.runVerify)}</div>
            </td>
            <td class="py-2.5 pl-2 text-right whitespace-nowrap space-x-1">
              ${!isBase ? `<button type="button" data-set-base="${r.id}" class="px-2 py-1 rounded-lg bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-200 text-[10px] font-semibold">设为基准</button>` : ''}
              <button type="button" data-view-summary="${r.id}" class="px-2 py-1 rounded-lg bg-white hover:bg-emerald-50 text-slate-700 border border-slate-200 text-[10px] font-semibold">summary.md</button>
              <button type="button" data-view-jsonl="${r.id}" class="px-2 py-1 rounded-lg bg-white hover:bg-indigo-50 text-slate-700 border border-slate-200 text-[10px] font-semibold">turns.jsonl</button>
              <button type="button" data-dl-run="${r.id}" title="下载该局归档（${r.archiveSize} 示例）" class="px-2 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-[10px] font-semibold">下载</button>
            </td>
          </tr>
        `;
      }).join('');

      tbody.querySelectorAll('[data-set-base]').forEach(btn => {
        btn.addEventListener('click', () => {
          baselineRunId = btn.dataset.setBase;
          renderRunHistoryAndCompare();
          showToast(`已将 ${baselineRunId} 设为对比基准局`);
        });
      });
      tbody.querySelectorAll('[data-view-summary]').forEach(btn => {
        btn.addEventListener('click', () => {
          const r = RUN_HISTORY.find(x => x.id === btn.dataset.viewSummary);
          if (r) openFilePreviewModal(`报告预览 · ${r.id}/summary.md`, r.summaryMd, `${r.id}_summary.md`);
        });
      });
      tbody.querySelectorAll('[data-view-jsonl]').forEach(btn => {
        btn.addEventListener('click', () => {
          const r = RUN_HISTORY.find(x => x.id === btn.dataset.viewJsonl);
          if (r) openFilePreviewModal(`日志预览 · ${r.id}/turns.jsonl`, r.turnsJsonl, `${r.id}_turns.jsonl`);
        });
      });
      tbody.querySelectorAll('[data-dl-run]').forEach(btn => {
        btn.addEventListener('click', () => {
          const r = RUN_HISTORY.find(x => x.id === btn.dataset.dlRun);
          if (!r) return;
          const payload = JSON.stringify({ run: r, exportedAt: new Date().toISOString() }, null, 2);
          downloadTextFile(`${r.id}_archive.json`, payload, 'application/json');
          showToast(`已下载 ${r.id} 归档包`);
        });
      });
    }

    function openFilePreviewModal(title, content, filename) {
      openModal(title, `
        <div class="space-y-3 text-xs">
          <div class="flex justify-end gap-2">
            <button id="btnPreviewCopy" type="button" class="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold">复制内容</button>
            <button id="btnPreviewDownload" type="button" class="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-semibold">下载 ${escapeHtml(filename)}</button>
          </div>
          <pre class="bg-slate-900 text-slate-100 font-mono text-[11.5px] leading-relaxed p-4 rounded-xl overflow-auto max-h-[55vh] whitespace-pre-wrap">${escapeHtml(content)}</pre>
        </div>
      `);
      document.getElementById('btnPreviewCopy').addEventListener('click', () => copyText(content, '已复制文件内容'));
      document.getElementById('btnPreviewDownload').addEventListener('click', () => {
        downloadTextFile(filename, content);
        showToast(`已下载 ${filename}`);
      });
    }

    function openPreflightCheckModal(onPassedLaunch) {
      const checks = [
        { key: 'adb', label: 'ADB 设备连接', detail: state.env.device || '127.0.0.1:16384', ok: true },
        { key: 'mumu', label: 'MuMu 模拟器进程', detail: '720×1280 竖屏已锁定', ok: true },
        { key: 'umaai', label: 'UmaAi 决策引擎', detail: 'U.A.F. 模型就绪', ok: true },
        { key: 'fg', label: '游戏是否在前台', detail: state.env.server === 'cn' ? '国服客户端前台运行' : '台服客户端前台运行', ok: true },
        { key: 'page', label: '当前页面是否已知', detail: '培育主界面 / 新局待命', ok: true },
        { key: 'deck', label: '卡组与资质是否已读取', detail: `当前卡组 ${getActiveProfile().activeDeckSlot || 1}（6 张协助卡已加载）`, ok: true }
      ];

      function renderChecks(simFailIdx = -1) {
        const list = checks.map((c, idx) => ({ ...c, ok: idx === simFailIdx ? false : c.ok }));
        const allOk = list.every(c => c.ok);
        openModal('启动前环境预检（Pre-flight Check）', `
          <div class="space-y-4 text-xs">
            <div class="p-3 rounded-xl border ${allOk ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-rose-50 border-rose-200 text-rose-900'} flex items-center justify-between gap-2">
              <span class="font-bold">${allOk ? '全部 6 项预检通过，可以安全启动育成' : '存在未通过的预检项（已标红），建议修复后重新检测'}</span>
              <span class="font-mono text-[11px] font-bold">${list.filter(x => x.ok).length}/${list.length}</span>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              ${list.map(c => `
                <div class="p-3 rounded-xl border ${c.ok ? 'bg-white border-emerald-200' : 'bg-rose-50/70 border-rose-300'} flex items-start gap-2.5">
                  <span class="mt-0.5 w-4 h-4 rounded-full shrink-0 flex items-center justify-center text-[10px] font-bold ${c.ok ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-600 text-white'}">${c.ok ? '✓' : '!'}</span>
                  <div class="min-w-0">
                    <div class="font-bold ${c.ok ? 'text-slate-900' : 'text-rose-800'}">${escapeHtml(c.label)}</div>
                    <div class="text-[11px] ${c.ok ? 'text-slate-500' : 'text-rose-700'} mt-0.5">${c.ok ? escapeHtml(c.detail) : '检测失败：请确认目标窗口在前台或重新连接'}</div>
                  </div>
                </div>
              `).join('')}
            </div>
            <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100">
              <div class="flex items-center gap-2">
                <button id="btnPreflightRecheck" type="button" class="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold">重新检测</button>
                <button id="btnPreflightSimFail" type="button" class="px-2.5 py-1.5 rounded-xl bg-white hover:bg-rose-50 text-rose-600 border border-rose-200 text-[11px]">模拟失败项</button>
              </div>
              <div class="flex items-center gap-2">
                <button id="btnPreflightCancel" type="button" class="px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold">取消</button>
                <button id="btnPreflightGo" type="button" ${allOk ? '' : 'disabled'} class="px-4 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold disabled:opacity-40 disabled:cursor-not-allowed shadow-sm">确认启动育成</button>
              </div>
            </div>
          </div>
        `);
        document.getElementById('btnPreflightCancel').addEventListener('click', closeModal);
        document.getElementById('btnPreflightRecheck').addEventListener('click', () => {
          renderChecks(-1);
          showToast('已重新检测全部 6 项环境状态');
        });
        document.getElementById('btnPreflightSimFail').addEventListener('click', () => renderChecks(3));
        document.getElementById('btnPreflightGo').addEventListener('click', () => {
          if (!allOk) return;
          closeModal();
          onPassedLaunch();
        });
      }
      renderChecks(-1);
    }

    function openImportDiffModal(imported, importedEnv) {
      const cur = getActiveProfile();
      const curUma = getUmaById(cur.umaId).name;
      const impUma = getUmaById(imported.umaId || cur.umaId).name;
      const curFixed = Object.values(cur.cardEventChoices || {}).reduce((s, o) => s + Object.values(o || {}).filter(v => v > 0).length, 0);
      const impFixed = Object.values(imported.cardEventChoices || {}).reduce((s, o) => s + Object.values(o || {}).filter(v => v > 0).length, 0);
      const curRaces = (cur.strategy && cur.strategy.customRaces ? cur.strategy.customRaces.length : 0);
      const impRaces = (imported.strategy && imported.strategy.customRaces ? imported.strategy.customRaces.length : 0);
      const rows = [
        ['配置名称', cur.name, imported.name],
        ['育成马娘', curUma, impUma],
        ['目标区服', state.env.server === 'cn' ? '国服' : '台服', (importedEnv && importedEnv.server === 'tw') ? '台服' : '国服'],
        ['粉丝策略阈值', `GⅠ ≤ ${cur.strategy.g1Thresh} / 兜底 ≤ ${cur.strategy.fallbackThresh}`, `GⅠ ≤ ${(imported.strategy && imported.strategy.g1Thresh) ?? 100} / 兜底 ≤ ${(imported.strategy && imported.strategy.fallbackThresh) ?? 70}`],
        ['固定事件数量', `${curFixed} 项`, `${impFixed} 项`],
        ['自定义强制赛程', `${curRaces} 场`, `${impRaces} 场`]
      ];
      openModal('导入配置差异预览与备份确认', `
        <div class="space-y-4 text-xs">
          <p class="text-slate-600">确认前请核对当前配置与待导入文件的差异。点击确认将自动备份当前配置为 JSON 后再导入新配置：</p>
          <div class="overflow-x-auto border border-slate-200 rounded-xl">
            <table class="w-full text-xs">
              <thead class="bg-slate-50 text-slate-500">
                <tr><th class="p-2 text-left">字段</th><th class="p-2 text-left">当前配置</th><th class="p-2 text-left text-indigo-700">待导入配置</th></tr>
              </thead>
              <tbody class="divide-y divide-slate-100">
                ${rows.map(([k, a, b]) => `
                  <tr>
                    <td class="p-2 font-semibold text-slate-700">${escapeHtml(k)}</td>
                    <td class="p-2 text-slate-500">${escapeHtml(String(a))}</td>
                    <td class="p-2 font-semibold ${String(a) !== String(b) ? 'text-indigo-700 bg-indigo-50/40' : 'text-slate-700'}">${escapeHtml(String(b))}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
          <div class="flex justify-end gap-2">
            <button id="btnImportCancel" type="button" class="px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold">取消导入</button>
            <button id="btnImportBackupAndApply" type="button" class="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold shadow-sm">备份当前配置并导入</button>
          </div>
        </div>
      `);
      document.getElementById('btnImportCancel').addEventListener('click', closeModal);
      document.getElementById('btnImportBackupAndApply').addEventListener('click', () => {
        downloadTextFile(`backup_${cur.name.replace(/[^\w\u4e00-\u9fa5-]+/g, '_')}.json`, JSON.stringify({ backedUpAt: new Date().toISOString(), profile: cur, env: state.env }, null, 2), 'application/json');
        imported.id = 'prof_' + Date.now();
        if (!imported.deckPresets) imported.deckPresets = buildDefaultDeckPresets();
        state.profiles.push(imported);
        state.activeProfileId = imported.id;
        if (importedEnv) state.env = { ...state.env, ...importedEnv };
        saveState();
        renderAll();
        closeModal();
        showToast(`已备份原配置并导入：${imported.name}`);
      });
    }

    function openHelpLegendModal(initialTab = 'legend') {
      openModal('帮助、图例与新手开关指南', `
        <div class="space-y-4 text-xs">
          <div class="flex gap-2 border-b border-slate-200 pb-2">
            <button id="helpTabLegend" type="button" class="px-3 py-1.5 rounded-lg font-bold transition ${initialTab === 'legend' ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-600'}">颜色图例与术语速查</button>
            <button id="helpTabSwitches" type="button" class="px-3 py-1.5 rounded-lg font-bold transition ${initialTab === 'switches' ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-600'}">这些开关分别做什么</button>
          </div>
          <div id="helpPaneLegend" class="${initialTab === 'legend' ? '' : 'hidden'} space-y-4">
            <div>
              <div class="font-bold text-slate-800 mb-2">两套容易混淆的颜色体系（严格区分）</div>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                  <div class="font-bold text-slate-700">1. 五维属性颜色（角色面板）</div>
                  <div class="flex flex-wrap gap-1.5 text-[11px] font-bold">
                    <span class="px-2 py-0.5 rounded bg-sky-100 text-sky-800">速度（蓝）</span>
                    <span class="px-2 py-0.5 rounded bg-rose-100 text-rose-800">耐力（红）</span>
                    <span class="px-2 py-0.5 rounded bg-amber-100 text-amber-800">力量（黄）</span>
                    <span class="px-2 py-0.5 rounded bg-pink-100 text-pink-800">毅力（粉）</span>
                    <span class="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800">智力（绿）</span>
                  </div>
                </div>
                <div class="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                  <div class="font-bold text-slate-700">2. U.A.F. 竞赛分类颜色（训练等级/大会）</div>
                  <div class="flex flex-wrap gap-1.5 text-[11px] font-bold">
                    <span class="px-2 py-0.5 rounded bg-blue-100 text-blue-800">球类（蓝）</span>
                    <span class="px-2 py-0.5 rounded bg-red-100 text-red-800">搏斗（红）</span>
                    <span class="px-2 py-0.5 rounded bg-amber-100 text-amber-800">自由（黄）</span>
                  </div>
                </div>
              </div>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <div class="p-2.5 rounded-xl bg-white border border-slate-200"><strong>满破 / 借用位 / 借用协助卡 / 友人协助卡</strong><p class="text-[11px] text-slate-500 mt-0.5">满破=4破满级；第6格为借用位（如黄金巨匠=借用协助卡）；都留岐凉花属于「友人协助卡」；目白麦昆属于「借用种马」（只读）。</p></div>
              <div class="p-2.5 rounded-xl bg-white border border-slate-200"><strong>已固定 vs 默认</strong><p class="text-[11px] text-slate-500 mt-0.5">「已固定」表示每次遇到该协助卡事件都强制点指定选项；「默认」交由脚本内置优先级决策。</p></div>
              <div class="p-2.5 rounded-xl bg-white border border-slate-200"><strong>GⅠ / 兜底 / 预约赛 / 目标赛</strong><p class="text-[11px] text-slate-500 mt-0.5">目标赛=剧本必修；预约赛=你在「强制赛程」指定的必跑比赛；GⅠ=顶级重赏；兜底=无 GⅠ 时在低训练分回合跑 GⅡ/GⅢ 补粉丝。</p></div>
              <div class="p-2.5 rounded-xl bg-white border border-slate-200"><strong>安全红线</strong><p class="text-[11px] text-slate-500 mt-0.5">不可关闭的强制保护规则（如终局「培育结束确认」自动停手），防止误点跳过结算或误花资源。</p></div>
            </div>
          </div>
          <div id="helpPaneSwitches" class="${initialTab === 'switches' ? '' : 'hidden'} space-y-2">
            <div class="p-2.5 rounded-xl bg-emerald-50/70 border border-emerald-200"><strong>启用粉丝策略</strong>：仅在存在粉丝目标时生效，达标后立刻回归常规高收益训练。</div>
            <div class="p-2.5 rounded-xl bg-white border border-slate-200"><strong>GⅠ / 兜底训练分阈值</strong>：当回合最高训练分 ≤ 阈值时，改去跑比赛补粉丝（默认 GⅠ ≤100 / 兜底 ≤70）。</div>
            <div class="p-2.5 rounded-xl bg-white border border-slate-200"><strong>隐藏事件优先选场</strong>：仅在脚本「已经决定要比赛」时生效，优先挑选能触发马娘隐藏赛事的场次。</div>
            <div class="p-2.5 rounded-xl bg-white border border-slate-200"><strong>每场大会前暂停</strong>：优先级高于「自动处理 U.A.F.」，打开后会在大会开始前暂停等你确认。</div>
            <div class="p-2.5 rounded-xl bg-white border border-slate-200"><strong>回复 TP（体力药 / 萝卜）</strong>：涉及萝卜时会二次确认并受单次启动上限（1–20 次）保护。</div>
            <div class="p-2.5 rounded-xl bg-rose-50/70 border border-rose-200"><strong>终局培育结束停手（安全红线）</strong>：强制开启且不可关闭；「终局自动学习」当前未实现已禁用，技能 Pt 仅记录不消耗。</div>
          </div>
        </div>
      `);
      const tL = document.getElementById('helpTabLegend');
      const tS = document.getElementById('helpTabSwitches');
      const pL = document.getElementById('helpPaneLegend');
      const pS = document.getElementById('helpPaneSwitches');
      tL.addEventListener('click', () => {
        pL.classList.remove('hidden'); pS.classList.add('hidden');
        tL.className = 'px-3 py-1.5 rounded-lg font-bold transition bg-slate-900 text-white';
        tS.className = 'px-3 py-1.5 rounded-lg font-bold transition bg-slate-100 text-slate-600';
      });
      tS.addEventListener('click', () => {
        pS.classList.remove('hidden'); pL.classList.add('hidden');
        tS.className = 'px-3 py-1.5 rounded-lg font-bold transition bg-slate-900 text-white';
        tL.className = 'px-3 py-1.5 rounded-lg font-bold transition bg-slate-100 text-slate-600';
      });
    }

    // 绑定 v12 新增事件
    document.getElementById('btnUndoEdit').addEventListener('click', () => {
      if (!undoStack.length) { showToast('没有可撤销的修改'); return; }
      const prev = undoStack.pop();
      isRestoringUndo = true;
      state = JSON.parse(prev);
      lastSavedSnapshot = prev;
      try { localStorage.setItem(STORAGE_KEY, prev); } catch (e) {}
      isRestoringUndo = false;
      renderAll();
      updateAutoSaveBadge();
      showToast('已撤销上一步修改');
    });

    document.getElementById('btnResetDefaults').addEventListener('click', () => {
      openConfirmActionModal({
        title: '确认恢复默认设置',
        message: '将重置当前配置及本地保存的偏好为星冕初始默认模板（会先保留在撤销栈中，可一键撤销）。',
        confirmText: '确认恢复默认',
        tone: 'red',
        onConfirm: () => {
          state = createInitialState();
          saveState();
          renderAll();
          showToast('已恢复默认设置', 'wink');
        }
      });
    });

    document.getElementById('btnOpenHelpLegend').addEventListener('click', () => openHelpLegendModal('legend'));

    // 日志工具条
    document.getElementById('btnToggleLogFollow').addEventListener('click', () => {
      logFollowEnabled = !logFollowEnabled;
      document.getElementById('logFollowLabel').textContent = logFollowEnabled ? '实时跟随：开' : '实时跟随：关';
      document.getElementById('logFollowDot').className = logFollowEnabled ? 'w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse' : 'w-1.5 h-1.5 rounded-full bg-slate-400';
      showToast(logFollowEnabled ? '已开启日志实时跟随' : '已切换为手动浏览模式');
    });
    document.getElementById('btnExpandLog').addEventListener('click', () => {
      openFilePreviewModal('完整回合摘要日志（runtime/turns.md）', document.getElementById('turnLogOutput').textContent, 'turns.md');
    });
    document.getElementById('btnCopyLog').addEventListener('click', () => {
      copyText(document.getElementById('turnLogOutput').textContent, '已复制全部日志');
    });
    document.getElementById('btnOpenLogDir').addEventListener('click', () => {
      copyText('runtime/logs/', '浏览器安全限制无法直接打开本地目录，已复制相对路径：runtime/logs/');
    });

    // 结束页快捷操作
    document.getElementById('btnEndViewReport').addEventListener('click', () => {
      const r = RUN_HISTORY[0];
      openFilePreviewModal(`终局报告 · ${r.id}/summary.md`, r.summaryMd, `${r.id}_summary.md`);
    });
    document.getElementById('btnEndViewLog').addEventListener('click', () => {
      const r = RUN_HISTORY[0];
      openFilePreviewModal(`终局日志 · ${r.id}/turns.jsonl`, r.turnsJsonl, `${r.id}_turns.jsonl`);
    });
    document.getElementById('btnEndDownloadArchive').addEventListener('click', () => {
      const r = RUN_HISTORY[0];
      downloadTextFile(`${r.id}_archive.json`, JSON.stringify({ run: r, exportedAt: new Date().toISOString() }, null, 2), 'application/json');
      showToast('已下载本局终局归档包');
    });
    document.getElementById('btnEndNextRun').addEventListener('click', () => {
      document.getElementById('btnStartCareer').click();
    });

    // 桌面提醒 & 红线/未知页介入条
    document.getElementById('btnToggleNotify').addEventListener('click', () => {
      if (!notifyEnabled && 'Notification' in window && Notification.permission === 'default') {
        try {
          Notification.requestPermission().then(p => {
            notifyEnabled = (p === 'granted');
            document.getElementById('btnToggleNotifyText').textContent = notifyEnabled ? '桌面提醒：开' : '桌面提醒：已拒';
          });
          return;
        } catch (e) {}
      }
      notifyEnabled = !notifyEnabled;
      document.getElementById('btnToggleNotifyText').textContent = notifyEnabled ? '桌面提醒：开' : '桌面提醒：关';
      showToast(notifyEnabled ? '已开启桌面通知与停手提示音' : '已关闭桌面通知');
    });
    document.getElementById('btnSimAlertPopup').addEventListener('click', () => {
      const box = document.getElementById('monAlertBox');
      if (box) box.classList.remove('hidden');
      careerRunState = 'paused';
      simState.retryCount = (simState.retryCount || 0) + 1;
      updateCareerControlUI();
      updateGlobalHeaderStatus();
      playAlertBeep();
      triggerDesktopNotify('星冕 · 人工介入提醒', '识别到未知页面或触发安全红线，已自动暂停育成。');
      showToast('模拟告警：已暂停并播放提示音', 'pout');
    });
    document.getElementById('btnAlertResolved').addEventListener('click', () => {
      document.getElementById('monAlertBox').classList.add('hidden');
      careerRunState = 'running';
      updateCareerControlUI();
      updateGlobalHeaderStatus();
      showToast('已标记处理完成，继续育成', 'excited');
    });
    document.getElementById('btnAlertRetry').addEventListener('click', () => {
      simState.retryCount = (simState.retryCount || 0) + 1;
      const elRetry = document.getElementById('monRetryCount');
      if (elRetry) elRetry.textContent = `${simState.retryCount} 次`;
      showToast(`已触发重新识别（累计重试 ${simState.retryCount} 次）`);
    });
    document.getElementById('btnAlertStop').addEventListener('click', () => {
      document.getElementById('monAlertBox').classList.add('hidden');
      careerRunState = 'finished';
      updateCareerControlUI();
      updateGlobalHeaderStatus();
      syncFinishedBanner();
      showToast('已安全停止本局育成');
    });
    document.getElementById('btnPreviewScreen').addEventListener('click', () => {
      openModal('当前游戏画面放大预览（模拟）', `
        <div class="text-center space-y-3 text-xs">
          <div class="inline-flex flex-col items-center justify-center w-64 h-96 rounded-2xl bg-gradient-to-b from-slate-800 via-emerald-950 to-slate-900 border-2 border-emerald-400/50 p-4">
            <img src="assets/asset_03_e209a7291a05.webp" alt="画面预览" class="w-36 h-36 object-contain" />
            <div class="mt-4 text-emerald-300 font-mono text-[11px]">720×1280 · 模拟实时帧</div>
            <div class="text-slate-300 text-[11px] mt-1">当前状态：${careerRunState === 'running' ? '自动育成中' : (careerRunState === 'paused' ? '已暂停待命' : '终局已安全停手')}</div>
          </div>
          <p class="text-slate-500">接入本机桌面代理后，此处将实时显示 ADB 截取的游戏画面。</p>
        </div>
      `);
    });

    // 初始化
    lastSavedSnapshot = JSON.stringify(state);
    renderRunHistoryAndCompare();
    syncFinishedBanner();
    updateAutoSaveBadge();


    // 顶部「配置管理 ▾」下拉菜单交互
    (function setupProfileManageMenu() {
      const wrap = document.getElementById('profileManageMenuWrap');
      const btn = document.getElementById('btnProfileMenuToggle');
      const menu = document.getElementById('profileManageDropdown');
      if (!wrap || !btn || !menu) return;
      const closeMenu = () => {
        menu.classList.add('hidden');
        btn.setAttribute('aria-expanded', 'false');
      };
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const isOpen = !menu.classList.contains('hidden');
        if (isOpen) closeMenu();
        else {
          menu.classList.remove('hidden');
          btn.setAttribute('aria-expanded', 'true');
        }
      });
      menu.querySelectorAll('button[role="menuitem"]').forEach(item => {
        item.addEventListener('click', () => closeMenu());
      });
      document.addEventListener('click', (e) => {
        if (!wrap.contains(e.target)) closeMenu();
      });
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') closeMenu();
      });
    })();


    // ================= v13 剧本卡带切换 + AI 引擎与权重调参 =================
    function ensureAiAndScenarioState() {
      if (!state.env) state.env = { server: 'cn', scenario: 'uaf', device: '127.0.0.1:16384', resolution: '720×1280' };
      if (!state.env.scenario) state.env.scenario = 'uaf';
      if (!state.ai) {
        state.ai = {
          engine: 'custom',
          maxDepth: 16,
          radicalFactor: 3,
          searchSingleMax: 5000,
          weights: {
            statScales: [1.0, 1.0, 1.0, 1.0, 1.0],
            statTargets: [0, 0, 0, 0, 0],
            statTargetPenalty: 2.0,
            skillScoreScale: 1.0,
            ptScoreRateOverride: 0,
            uafAllWinBonus: 600,
            uafWinPerColorBonus: 120
          }
        };
      }
      if (!state.ai.weights) {
        state.ai.weights = {
          statScales: [1.0, 1.0, 1.0, 1.0, 1.0],
          statTargets: [0, 0, 0, 0, 0],
          statTargetPenalty: 2.0,
          skillScoreScale: 1.0,
          ptScoreRateOverride: 0,
          uafAllWinBonus: 600,
          uafWinPerColorBonus: 120
        };
      }
    }

    function applyScenarioVisibility() {
      ensureAiAndScenarioState();
      const sc = state.env.scenario || 'uaf';
      const sel = document.getElementById('headerScenarioSelect');
      if (sel) sel.value = sc;

      document.querySelectorAll('[data-scenario-only]').forEach(el => {
        el.classList.toggle('hidden', el.dataset.scenarioOnly !== sc);
      });

      const sub = document.getElementById('brandSubtitleText');
      if (sub) {
        const srvText = state.env.server === 'tw' ? '台服《賽馬娘Pretty Derby》测试台' : '国服《闪耀！优俊少女》专属智驾育成台';
        const scText = sc === 'uaf' ? 'U.A.F. 卡带' : '预留新剧本卡带';
        sub.textContent = `${srvText} · 通用底座 + ${scText}`;
      }

      const cmdSmoke = document.getElementById('cmdTrainSmoke');
      const cmdFull = document.getElementById('cmdTrainFull');
      if (cmdSmoke) cmdSmoke.textContent = `python tools/train_pipeline.py --smoke`;
      if (cmdFull) cmdFull.textContent = `python tools/train_pipeline.py --selfplay --deploy`;
    }

    function buildWeightConfigPayload() {
      ensureAiAndScenarioState();
      const w = state.ai.weights;
      const pen = Number(w.statTargetPenalty || 0);
      const col = Number(w.uafWinPerColorBonus || 0);
      const ptRaw = Number(w.ptScoreRateOverride ?? -1);
      return {
        fiveStatusWeight: w.statScales.map(Number),
        fiveStatusTarget: w.statTargets.map(v => Math.round(Number(v) || 0)),
        fiveStatusBelowTargetPenalty: [pen, pen, pen, pen, pen],
        skillScoreScale: Number(w.skillScoreScale ?? 1.0),
        ptScoreRateOverride: ptRaw <= 0 ? -1.0 : ptRaw,
        uafAllWinBonus: Number(w.uafAllWinBonus || 0),
        uafWinPerColorBonus: [col, col, col]
      };
    }

    function buildAiConfigPayload() {
      ensureAiAndScenarioState();
      return {
        maxDepth: Number(state.ai.maxDepth || 16),
        radicalFactor: Number(state.ai.radicalFactor ?? 3),
        searchSingleMax: Number(state.ai.searchSingleMax || 5000)
      };
    }

    function renderAiPanel() {
      ensureAiAndScenarioState();
      const ai = state.ai;
      const w = ai.weights;

      // 引擎状态
      const isCustom = ai.engine !== 'official';
      const btnCustom = document.getElementById('btnEngineCustom');
      const btnOfficial = document.getElementById('btnEngineOfficial');
      const badge = document.getElementById('aiEngineBadge');
      const modelPath = document.getElementById('aiModelPath');
      const modelSize = document.getElementById('aiModelSize');
      if (btnCustom && btnOfficial) {
        btnCustom.className = `text-left p-3.5 rounded-xl transition space-y-1 ${isCustom ? 'border-2 border-indigo-500 bg-indigo-50/50' : 'border border-slate-200 bg-white hover:border-slate-300'}`;
        btnOfficial.className = `text-left p-3.5 rounded-xl transition space-y-1 ${!isCustom ? 'border-2 border-indigo-500 bg-indigo-50/50' : 'border border-slate-200 bg-white hover:border-slate-300'}`;
      }
      if (badge) badge.textContent = isCustom ? 'custom' : 'official';
      if (modelPath) modelPath.textContent = isCustom ? 'runtime/umaai_bin/custom/model.onnx' : 'runtime/umaai_bin/official/model.onnx';
      if (modelSize) modelSize.textContent = isCustom ? '48.6 MB（本地自训）' : '36.2 MB（官方基准）';

      // 搜索参数
      const isFast = Number(ai.maxDepth) !== 78;
      const btnFast = document.getElementById('btnDepthFast');
      const btnDirect = document.getElementById('btnDepthDirect');
      const depthBadge = document.getElementById('aiDepthBadge');
      if (btnFast && btnDirect) {
        btnFast.className = `p-3 rounded-xl text-left transition ${isFast ? 'border-2 border-emerald-500 bg-emerald-50/60' : 'border border-slate-200 bg-white hover:border-emerald-300'}`;
        btnDirect.className = `p-3 rounded-xl text-left transition ${!isFast ? 'border-2 border-amber-500 bg-amber-50/70' : 'border border-slate-200 bg-white hover:border-amber-300'}`;
      }
      if (depthBadge) depthBadge.textContent = `maxDepth = ${isFast ? 16 : 78}`;

      const radSlider = document.getElementById('aiRadicalFactor');
      const radNum = document.getElementById('aiRadicalFactorNum');
      if (radSlider && radNum) { radSlider.value = ai.radicalFactor; radNum.value = ai.radicalFactor; }

      const srchSlider = document.getElementById('aiSearchSingleMax');
      const srchNum = document.getElementById('aiSearchSingleMaxNum');
      if (srchSlider && srchNum) { srchSlider.value = Math.min(20000, ai.searchSingleMax); srchNum.value = ai.searchSingleMax; }

      // 五维权重与保底目标
      const grid = document.getElementById('aiFiveStatWeightsGrid');
      if (grid) {
        const meta = [
          { name: '速度', cls: 'text-sky-700 bg-sky-50 border-sky-200' },
          { name: '耐力', cls: 'text-rose-700 bg-rose-50 border-rose-200' },
          { name: '力量', cls: 'text-amber-800 bg-amber-50 border-amber-200' },
          { name: '毅力', cls: 'text-pink-700 bg-pink-50 border-pink-200' },
          { name: '智力', cls: 'text-emerald-700 bg-emerald-50 border-emerald-200' }
        ];
        grid.innerHTML = meta.map((m, i) => `
          <div class="p-2.5 rounded-xl bg-slate-50 border border-slate-200/80 grid grid-cols-12 items-center gap-2">
            <span class="col-span-2 sm:col-span-2 text-center text-[11px] font-bold px-1.5 py-0.5 rounded border ${m.cls}">${m.name}</span>
            <div class="col-span-5 sm:col-span-5 flex items-center gap-2">
              <input data-stat-scale-range="${i}" type="range" min="0" max="3" step="0.05" value="${w.statScales[i]}" class="w-full accent-indigo-600" />
              <input data-stat-scale-num="${i}" type="number" min="0" max="3" step="0.05" value="${w.statScales[i]}" class="w-14 text-right font-mono font-bold bg-white border border-slate-300 rounded px-1 py-0.5 text-[11px]" />
            </div>
            <div class="col-span-5 sm:col-span-5 flex items-center justify-end gap-1.5">
              <span class="text-[10px] text-slate-500 whitespace-nowrap">保底</span>
              <input data-stat-target="${i}" type="number" min="0" max="2000" step="50" value="${w.statTargets[i]}" class="w-20 text-right font-mono font-bold bg-white border border-slate-300 rounded px-1.5 py-0.5 text-[11px]" />
            </div>
          </div>
        `).join('');

        grid.querySelectorAll('[data-stat-scale-range]').forEach(el => {
          el.addEventListener('input', () => {
            const idx = Number(el.dataset.statScaleRange);
            const val = Number(el.value);
            state.ai.weights.statScales[idx] = val;
            const num = grid.querySelector(`[data-stat-scale-num="${idx}"]`);
            if (num) num.value = val;
            saveState();
          });
        });
        grid.querySelectorAll('[data-stat-scale-num]').forEach(el => {
          el.addEventListener('input', () => {
            const idx = Number(el.dataset.statScaleNum);
            const val = Math.max(0, Math.min(3, Number(el.value) || 0));
            state.ai.weights.statScales[idx] = val;
            const rng = grid.querySelector(`[data-stat-scale-range="${idx}"]`);
            if (rng) rng.value = val;
            saveState();
          });
        });
        grid.querySelectorAll('[data-stat-target]').forEach(el => {
          el.addEventListener('input', () => {
            const idx = Number(el.dataset.statTarget);
            state.ai.weights.statTargets[idx] = Math.max(0, Math.min(2000, Number(el.value) || 0));
            saveState();
          });
        });
      }

      const penEl = document.getElementById('aiStatTargetPenalty');
      if (penEl) penEl.value = w.statTargetPenalty ?? 2.0;

      const skRange = document.getElementById('aiSkillScoreScale');
      const skNum = document.getElementById('aiSkillScoreScaleNum');
      if (skRange && skNum) { skRange.value = w.skillScoreScale ?? 1.0; skNum.value = w.skillScoreScale ?? 1.0; }

      const ptEl = document.getElementById('aiPtScoreRateOverride');
      if (ptEl) ptEl.value = w.ptScoreRateOverride ?? 0;

      const uafAll = document.getElementById('aiUafAllWinBonus');
      if (uafAll) uafAll.value = w.uafAllWinBonus ?? 600;
      const uafCol = document.getElementById('aiUafWinPerColorBonus');
      if (uafCol) uafCol.value = w.uafWinPerColorBonus ?? 120;

      applyScenarioVisibility();
    }

    // 绑定剧本切换与 AI 面板事件
    document.getElementById('headerScenarioSelect').addEventListener('change', (e) => {
      ensureAiAndScenarioState();
      state.env.scenario = e.target.value;
      saveState();
      applyScenarioVisibility();
      showToast(state.env.scenario === 'uaf' ? '已切换至剧本卡带：U.A.F. Ready GO!' : '已切换至预留剧本卡带（已隐藏 U.A.F. 专属区）');
    });

    document.getElementById('btnEngineCustom').addEventListener('click', () => {
      ensureAiAndScenarioState();
      state.ai.engine = 'custom';
      saveState();
      renderAiPanel();
      showToast('已切换为自编译本地引擎 (custom)');
    });
    document.getElementById('btnEngineOfficial').addEventListener('click', () => {
      ensureAiAndScenarioState();
      state.ai.engine = 'official';
      saveState();
      renderAiPanel();
      showToast('已切换为官方原版引擎 (official)');
    });
    document.getElementById('btnCopyEngineCmd').addEventListener('click', () => {
      ensureAiAndScenarioState();
      copyText(`python tools/umaai_profile.py --use ${state.ai.engine}`, `已复制引擎切换命令（${state.ai.engine}）`);
    });

    document.getElementById('btnDepthFast').addEventListener('click', () => {
      ensureAiAndScenarioState();
      state.ai.maxDepth = 16;
      saveState();
      renderAiPanel();
      showToast('已切至快速模式（maxDepth = 16）');
    });
    document.getElementById('btnDepthDirect').addEventListener('click', () => {
      ensureAiAndScenarioState();
      state.ai.maxDepth = 78;
      saveState();
      renderAiPanel();
      showToast('已切至权重直生效模式（maxDepth = 78）');
    });

    document.getElementById('aiRadicalFactor').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.radicalFactor = Number(e.target.value);
      document.getElementById('aiRadicalFactorNum').value = state.ai.radicalFactor;
      saveState();
    });
    document.getElementById('aiRadicalFactorNum').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.radicalFactor = Math.max(0, Math.min(15, Number(e.target.value) || 0));
      document.getElementById('aiRadicalFactor').value = state.ai.radicalFactor;
      saveState();
    });

    document.getElementById('aiSearchSingleMax').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.searchSingleMax = Number(e.target.value);
      document.getElementById('aiSearchSingleMaxNum').value = state.ai.searchSingleMax;
      saveState();
    });
    document.getElementById('aiSearchSingleMaxNum').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.searchSingleMax = Math.max(500, Math.min(50000, Number(e.target.value) || 5000));
      document.getElementById('aiSearchSingleMax').value = Math.min(20000, state.ai.searchSingleMax);
      saveState();
    });

    document.getElementById('aiStatTargetPenalty').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.weights.statTargetPenalty = Math.max(0, Number(e.target.value) || 0);
      saveState();
    });
    document.getElementById('aiSkillScoreScale').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.weights.skillScoreScale = Number(e.target.value);
      document.getElementById('aiSkillScoreScaleNum').value = state.ai.weights.skillScoreScale;
      saveState();
    });
    document.getElementById('aiSkillScoreScaleNum').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.weights.skillScoreScale = Math.max(0, Math.min(3, Number(e.target.value) || 0));
      document.getElementById('aiSkillScoreScale').value = state.ai.weights.skillScoreScale;
      saveState();
    });
    document.getElementById('aiPtScoreRateOverride').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.weights.ptScoreRateOverride = Math.max(0, Number(e.target.value) || 0);
      saveState();
    });
    document.getElementById('aiUafAllWinBonus').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.weights.uafAllWinBonus = Math.max(0, Number(e.target.value) || 0);
      saveState();
    });
    document.getElementById('aiUafWinPerColorBonus').addEventListener('input', (e) => {
      ensureAiAndScenarioState();
      state.ai.weights.uafWinPerColorBonus = Math.max(0, Number(e.target.value) || 0);
      saveState();
    });

    document.getElementById('btnResetWeights').addEventListener('click', () => {
      ensureAiAndScenarioState();
      state.ai.weights = {
        statScales: [1.0, 1.0, 1.0, 1.0, 1.0],
        statTargets: [0, 0, 0, 0, 0],
        statTargetPenalty: 2.0,
        skillScoreScale: 1.0,
        ptScoreRateOverride: 0,
        uafAllWinBonus: 600,
        uafWinPerColorBonus: 120
      };
      saveState();
      renderAiPanel();
      showToast('已重置为默认评分权重');
    });

    document.getElementById('btnCopyWeightConfig').addEventListener('click', () => {
      copyText(JSON.stringify(buildWeightConfigPayload(), null, 2), '已复制 weightConfig.json');
    });
    document.getElementById('btnExportWeightConfig').addEventListener('click', () => {
      downloadTextFile('weightConfig.json', JSON.stringify(buildWeightConfigPayload(), null, 2), 'application/json');
      showToast('已导出 weightConfig.json');
    });

    document.getElementById('btnCopyAiConfig').addEventListener('click', () => {
      copyText(JSON.stringify(buildAiConfigPayload(), null, 2), '已复制 aiConfig.json');
    });
    document.getElementById('btnExportAiConfig').addEventListener('click', () => {
      downloadTextFile('aiConfig.json', JSON.stringify(buildAiConfigPayload(), null, 2), 'application/json');
      showToast('已导出 aiConfig.json');
    });

    document.getElementById('btnCopyTrainSmoke').addEventListener('click', () => {
      copyText(`python tools/train_pipeline.py --smoke`, '已复制快速冒烟测试命令');
    });
    document.getElementById('btnCopyTrainFull').addEventListener('click', () => {
      copyText(`python tools/train_pipeline.py --selfplay --deploy`, '已复制正式自博弈训练并部署命令');
    });

    renderAiPanel();

    renderAll();
