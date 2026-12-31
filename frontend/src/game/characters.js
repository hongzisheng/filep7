// 角色图鉴与祈愿规则（与后端 app.py CHARACTERS 保持一致；所有角色不分星级）
export const PULL_COST = 160
export const UP_HARD_PITY = 70
export const DUPLICATE_REFUND = 80
export const EXCLUSIVE_SKIN_LABEL = '满好感度专属皮肤'

// 好感度 1~5 星阈值，2/3/4 星解锁姿势与语音，5 星解锁专属皮肤
export const AFFINITY_LEVELS = [0, 60, 160, 320, 560]
export const MAX_AFFINITY_LEVEL = 5

export const POSES = [
  { id: 'idle', name: '待机', unlock_level: 1, desc: '安静地站在牌桌旁' },
  { id: 'wave', name: '挥手', unlock_level: 2, desc: '抬起一只手向你打招呼' },
  { id: 'cheer', name: '欢呼', unlock_level: 3, desc: '双手高举，为好运喝彩' },
  { id: 'proud', name: '得意', unlock_level: 4, desc: '叉腰扬眉，自信满满' },
]

export const GIFTS = [
  { id: 'blue_macaron', tier: 'blue', name: '星辉马卡龙', icon: '🍬', affinity: 25, color: '#6fb6ff' },
  { id: 'blue_tea', tier: 'blue', name: '午后红茶', icon: '🍵', affinity: 25, color: '#6fb6ff' },
  { id: 'blue_ticket', tier: 'blue', name: '游园票根', icon: '🎟️', affinity: 25, color: '#6fb6ff' },
  { id: 'blue_charm', tier: 'blue', name: '祈愿护符', icon: '🔮', affinity: 25, color: '#6fb6ff' },
  { id: 'purple_cake', tier: 'purple', name: '绯月蛋糕', icon: '🎂', affinity: 100, color: '#c08bff' },
  { id: 'purple_bouquet', tier: 'purple', name: '月光花束', icon: '💐', affinity: 100, color: '#c08bff' },
  { id: 'purple_crystal', tier: 'purple', name: '紫晶胸针', icon: '💎', affinity: 100, color: '#c08bff' },
]

export const BLUE_GIFTS = GIFTS.filter((g) => g.tier === 'blue')
export const PURPLE_GIFTS = GIFTS.filter((g) => g.tier === 'purple')
export const GIFT_MAP = Object.fromEntries(GIFTS.map((g) => [g.id, g]))

export const CHARACTERS = [
  {
    id: 'cat', name: '猫咪侍者', title: '免费常驻', free: true, up: false, color: '#ffb86c', accent: '#ffdf9e',
    skin_name: '星夜管家礼服',
    voices: ['欢迎光临，今天也要抽到好牌喵～', '喵，专为端茶倒水练了一手好发牌！', '七连翻的话，我请你喝热牛奶哦！', '哼，这桌的礼仪我可是最拿手的喵～', '换上礼服了，今晚由我陪你打到天亮～'],
  },
  {
    id: 'fox', name: '狐狸老师', title: '免费常驻', free: true, up: false, color: '#ff8a4c', accent: '#ffd07a',
    skin_name: '绯樱祭典和服',
    voices: ['来啦，先听听今天的牌桌小课堂吧。', '别急，算清楚风险再抽牌哦。', '漂亮！这一手连我都想记进教案里。', '想赢我，还得多练几轮呢～', '祭典和服穿好了，今晚陪你慢慢复盘。'],
  },
  {
    id: 'owl', name: '猫头鹰博士', title: '免费常驻', free: true, up: false, color: '#8ab6ff', accent: '#d5e6ff',
    skin_name: '星象学院长袍',
    voices: ['根据牌堆分布，今天适合稳扎稳打。', '咕咕，我把风险模型带过来了。', '数据表明，你这一手赢得很漂亮！', '嗯……我的推算可从未出错。', '穿上星象长袍，替你观测下一轮牌运。'],
  },
  {
    id: 'robot', name: '铁皮机器人', title: '免费常驻', free: true, up: false, color: '#9fe3e8', accent: '#d6fbfd',
    skin_name: '镀金典藏机身',
    voices: ['协议启动，牌局辅助模式已就绪。', '检测到友好信号，执行挥手指令。', '胜利概率上升，正在播放庆贺程序。', '运算完成，本机制胜率维持高位。', '镀金外壳安装完毕，您好，主人。'],
  },
  {
    id: 'bunny', name: '月兔发牌官', title: '常驻', free: false, up: false, color: '#ffd9ec', accent: '#fff2f8',
    skin_name: '月光圆舞礼裙',
    voices: ['发牌交给我吧，保证每张都整整齐齐～', '嘿咻，给你递上一张好运牌！', '哇，连着翻出好牌，太厉害啦！', '发牌官的直觉可是很准的哦～', '月光礼裙准备好了，要不要跳支舞？'],
  },
  {
    id: 'panda', name: '熊猫拳师', title: '常驻', free: false, up: false, color: '#e9f2ff', accent: '#30384f',
    skin_name: '锦绣武道战袍',
    voices: ['嘿！上桌先活动活动手腕。', '来，给你鼓鼓劲，别怕爆牌！', '好拳法！这一局打得漂亮！', '我的牌风，讲究一个稳准狠。', '新战袍上身，今日必定连胜！'],
  },
  {
    id: 'dragon', name: '赤龙炼金师', title: '常驻', free: false, up: false, color: '#ff6b6b', accent: '#ffd166',
    skin_name: '赤金龙鳞长袍',
    voices: ['把好运投进坩埚，煮沸它！', '来，让我替你把牌运点石成金。', '轰！这一手炸得漂亮！', '炼金术的奥义，就是敢赌敢赢。', '龙鳞长袍已披，火候正好。'],
  },
  {
    id: 'knight', name: '银月骑士', title: '常驻', free: false, up: false, color: '#b7d7ff', accent: '#f0f6ff',
    skin_name: '月辉圣骑士铠',
    voices: ['我为你守着这一桌，放心出牌。', '举盾致敬，愿好运与你同在。', '胜负已定，这一仗打得堂堂正正！', '骑士的承诺，绝不会临阵退缩。', '月辉铠甲加身，请随我冲锋。'],
  },
  {
    id: 'mage', name: '星辉魔女', title: '常驻', free: false, up: false, color: '#c3a0ff', accent: '#ffd9f5',
    skin_name: '银河占星长裙',
    voices: ['星象说，今晚你会遇上好牌。', '我替你施一个不爆牌的小咒语～', '看吧，星星都站到你这边了！', '哼哼，魔法可不只是花架子哦。', '银河长裙铺开，今夜星光尽归你。'],
  },
  {
    id: 'sakura', name: '樱狐·绯月', title: '限定 UP', free: false, up: true, color: '#ff9ec4', accent: '#fff0f6',
    skin_name: '绯月花嫁振袖',
    voices: ['绯月下相见，好运都为你转动～', '樱花落下的方向，就是好运的方向。', '这一手，连月色都为你喝彩呢。', '想让我多夸你两句？再赢一局吧～', '花嫁振袖已换上，今晚只陪你一人。'],
  },
  {
    id: 'frost', name: '冰晶公主·雪音', title: '限定 UP', free: false, up: true, color: '#9de9ff', accent: '#e6fbff',
    skin_name: '极光冰雪礼冠',
    voices: ['雪落无声，愿你牌运清朗。', '别怕冻结，有我在替你暖着牌桌。', '冰晶映出胜利，你做得很好。', '冷静一些，答案就藏在下一张牌里。', '极光礼冠加冕，雪夜从此为你而亮。'],
  },
  {
    id: 'joker', name: '诡牌小丑·杰克', title: '限定 UP', free: false, up: true, color: '#ffd166', accent: '#ff7b8a',
    skin_name: '黄金王牌礼装',
    voices: ['嘿！让牌局热闹起来吧～', '王牌？我手里永远还藏着一张！', '漂亮！全场最会玩牌的就是你啦！', '规则？偶尔打破才更有趣嘛～', '黄金礼装登场，今晚的庄家是我！'],
  },
]

export const CHARACTER_MAP = Object.fromEntries(CHARACTERS.map((c) => [c.id, c]))
export const UP_IDS = CHARACTERS.filter((c) => c.up).map((c) => c.id)
export const WISH_POOL = CHARACTERS.filter((c) => !c.free)

export function characterInfo(id) {
  return CHARACTER_MAP[id] || CHARACTER_MAP.cat
}

export function affinityLevel(affinity) {
  return AFFINITY_LEVELS.filter((th) => (affinity || 0) >= th).length
}

export function voiceForLevel(id, level) {
  const c = characterInfo(id)
  return c.voices[Math.max(0, Math.min(c.voices.length - 1, (level || 1) - 1))]
}
