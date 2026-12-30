// 卡牌元数据：所有卡面、规则提示与数值都在这里统一维护

export const NUMBER_COLORS = [
  '#64748b', // 0
  '#0ea5a5', // 1
  '#1d8fe1', // 2
  '#4169f2', // 3
  '#6a5ae0', // 4
  '#9a4fe0', // 5
  '#c94bc2', // 6
  '#f0445a', // 7
  '#f56a1c', // 8
  '#d99a0b', // 9
  '#8cab1f', // 10
  '#20a55a', // 11
  '#0e7f8c', // 12
]

export const CARD_META = {}

for (let n = 0; n <= 12; n += 1) {
  const code = `N${n}`
  CARD_META[code] = {
    code,
    type: 'number',
    value: n,
    label: String(n),
    name: `数字 ${n}`,
    en: n === 7 ? 'LUCKY SEVEN' : 'NUMBER',
    accent: NUMBER_COLORS[n],
    copies: n === 0 ? 1 : n,
    instruction: n === 7
      ? '幸运数字 7。集齐 7 张不同数字即可触发七连翻，本轮立刻结束并 +15 分。'
      : `数字牌，牌堆中共有 ${n === 0 ? 1 : n} 张。翻到与面前重复的数字会爆牌。`,
  }
}

Object.assign(CARD_META, {
  FREEZE: {
    code: 'FREEZE', type: 'action', theme: 'freeze', label: '冻结', en: 'FREEZE', name: '冻结',
    copies: 3, accent: '#34b6f5',
    instruction: '指定一名仍在局中的玩家：目标下一次轮到他行动时跳过本次行动（不能抽牌）。只跳过 1 次，不会出局，已抽到的牌和分数都保留。',
  },
  FLIP_THREE: {
    code: 'FLIP_THREE', type: 'action', theme: 'flip3', label: '翻三张', en: 'FLIP THREE', name: '翻三张',
    copies: 3, accent: '#ff9f1c',
    instruction: '指定一名仍在局中的玩家连续翻三张牌。其中翻到的行动卡，要等三张翻完后才结算；若中途爆牌则全部作废。',
  },
  SECOND_CHANCE: {
    code: 'SECOND_CHANCE', type: 'action', theme: 'second', label: '第二次机会', en: 'SECOND CHANCE', name: '第二次机会',
    copies: 3, accent: '#26c281',
    instruction: '交给一名还没有护盾的活跃玩家。持有者翻到重复数字时，弃掉此卡与重复牌，锁定当前分数并结束本轮。每人最多持有一张。',
  },
  '+2': {
    code: '+2', type: 'modifier', theme: 'plus', label: '+2', text: '+2', en: 'BONUS', name: '+2 修正',
    copies: 1, accent: '#ffd447', instruction: '本轮分数 +2（在 ×2 结算之后另加）。',
  },
  '+4': {
    code: '+4', type: 'modifier', theme: 'plus', label: '+4', text: '+4', en: 'BONUS', name: '+4 修正',
    copies: 1, accent: '#ffd447', instruction: '本轮分数 +4（在 ×2 结算之后另加）。',
  },
  '+6': {
    code: '+6', type: 'modifier', theme: 'plus', label: '+6', text: '+6', en: 'BONUS', name: '+6 修正',
    copies: 1, accent: '#ffd447', instruction: '本轮分数 +6（在 ×2 结算之后另加）。',
  },
  '+8': {
    code: '+8', type: 'modifier', theme: 'plus', label: '+8', text: '+8', en: 'BONUS', name: '+8 修正',
    copies: 1, accent: '#ffd447', instruction: '本轮分数 +8（在 ×2 结算之后另加）。',
  },
  '+10': {
    code: '+10', type: 'modifier', theme: 'plus', label: '+10', text: '+10', en: 'BONUS', name: '+10 修正',
    copies: 1, accent: '#ffd447', instruction: '本轮分数 +10（在 ×2 结算之后另加）。',
  },
  X2: {
    code: 'X2', type: 'modifier', theme: 'x2', label: '×2', text: '×2', en: 'DOUBLE', name: '×2 翻倍',
    copies: 1, accent: '#ff5fd2', instruction: '只把基础数字总和翻倍；+N 修正卡与七连翻的 15 分奖励不会被翻倍。',
  },
})

export function getCard(code) {
  return CARD_META[code] || {
    code, type: 'number', value: 0, label: '?', name: code, en: '', accent: '#64748b', instruction: '',
  }
}

export const NUMBER_DECK_TOTAL = 79

export const STATUS_META = {
  active: { label: '行动中', tone: 'active' },
  waiting: { label: '等待', tone: 'idle' },
  stay: { label: '停牌', tone: 'stayed' },
  freeze: { label: '冻结', tone: 'frozen' },
  bust: { label: '爆牌', tone: 'busted' },
  second_chance: { label: '护盾挡爆', tone: 'shielded' },
  seven: { label: '七连翻', tone: 'seven' },
  round_end: { label: '本轮结束', tone: 'stayed' },
  deck_empty: { label: '牌堆耗尽', tone: 'stayed' },
  ended: { label: '已锁定', tone: 'stayed' },
}

export function statusInfo(player) {
  if (!player) return STATUS_META.waiting
  if (player.status === 'busted') return STATUS_META.bust
  if (player.status === 'frozen') return STATUS_META.freeze
  if (player.status === 'stayed') return STATUS_META[player.status_reason] || STATUS_META.stay
  if (player.status === 'active') {
    if (player.skip_turns > 0) {
      return { label: player.skip_turns > 1 ? `冻结 ×${player.skip_turns}` : '冻结 · 跳过', tone: 'frozen' }
    }
    return player.is_current ? STATUS_META.active : STATUS_META.waiting
  }
  return STATUS_META.waiting
}

export function avatarInitial(name) {
  return (name || '?').trim().slice(0, 1).toUpperCase()
}

// 头像规则：上传头像存为 /api/avatars/... 地址；预设头像与 AI 头像存为 emoji；空值回退到昵称首字母。
export function isImageAvatar(avatar) {
  return typeof avatar === 'string' && /^(\/api\/avatars\/|https?:\/\/|data:image\/)/.test(avatar)
}

export function avatarText(avatar, name, isAi = false) {
  if (isImageAvatar(avatar)) return ''
  if (avatar && avatar !== 'human') return avatar
  if (isAi) return '🤖'
  return avatarInitial(name)
}

export function avatarInfo(avatar, name, isAi = false) {
  if (isImageAvatar(avatar)) return { kind: 'image', src: avatar, text: '' }
  return { kind: 'text', src: '', text: avatarText(avatar, name, isAi) }
}

export function formatSigned(n) {
  const v = Number(n) || 0
  return v > 0 ? `+${v}` : String(v)
}

export function riskPercent(player) {
  if (!player) return 0
  return Math.round((player.bust_risk || 0) * 100)
}

export function scoreBreakdownText(bd) {
  if (!bd) return ''
  const parts = [`${bd.base}`]
  if (bd.x2) parts.push('×2')
  if (bd.flat) parts.push(`+${bd.flat}`)
  if (bd.bonus) parts.push(`+${bd.bonus}`)
  return parts.join(' ')
}
