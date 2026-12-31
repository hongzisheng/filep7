<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import MahjongSeat from '../components/MahjongSeat.vue'
import MobileGameTable from '../components/MobileGameTable.vue'
import FlipCard from '../components/FlipCard.vue'
import DiscardStacks from '../components/DiscardStacks.vue'
import DiscardModal from '../components/DiscardModal.vue'
import ActionTargetPrompt from '../components/ActionTargetPrompt.vue'
import RoundOverModal from '../components/RoundOverModal.vue'
import GameOverModal from '../components/GameOverModal.vue'
import { store, requireAuth, saveLastGame, clearLastGame, syncBeans, toggleSound, handleUnauthorized, toast } from '../store'
import PlayerAvatar from '../components/PlayerAvatar.vue'
import RankBadge from '../components/RankBadge.vue'
import ChatPanel from '../components/ChatPanel.vue'
import { getCard, avatarInfo } from '../game/cards'
import { COSMETIC_MAP, tableThemeClass } from '../game/cosmetics'
import { playSound, setMusicTrack, speakCard, speakStatus, cancelSpeech } from '../game/audio'
import * as api from '../api'

const route = useRoute()
const router = useRouter()

const gameId = computed(() => String(route.params.id || ''))

const AI_DIFFICULTIES = [
  { id: 'beginner', name: '入门级', icon: '🌱' },
  { id: 'skilled', name: '熟练级', icon: '🎯' },
  { id: 'master', name: '大师级', icon: '👑' },
]
const AUTO_STREAK_LIMIT = 3
function aiDifficultyMeta(id) {
  return AI_DIFFICULTIES.find((d) => d.id === id) || AI_DIFFICULTIES[1]
}

// 已装备的紫阶牌桌背景（默认经典牌桌）
const tableSkin = computed(() => {
  const id = store.user?.equipped?.table || 'default'
  return COSMETIC_MAP[id]?.category === 'table' ? id : 'default'
})
const tableThemeCls = computed(() => tableThemeClass(tableSkin.value))

const state = ref(null)
const viewer = ref(null)
const loading = ref(true)
const loadError = ref('')
const feed = ref('')
const discardOpen = ref(false)
const codeCopied = ref(false)
const actionBusy = ref(false)
const targetBusy = ref(false)
const roundBusy = ref(false)
const rematchBusy = ref(false)
const startBusy = ref(false)
const dismissBusy = ref(false)
const dismissArmed = ref(false)
const aiBusy = ref(false)
const inviteOpen = ref(false)
const gameChatOpen = ref(false)
const inviteLoading = ref(false)
const inviteList = ref([])
const inviteBusy = ref('')
const invitedIds = ref([])
const localPaused = ref(false)
const leaveModalOpen = ref(false)
const leaveBusy = ref('')
const quitArmed = ref(false)
const reauthBusy = ref(false)
const nowMs = ref(Date.now())
const clockOffset = ref(0)
const resumeBusy = ref(false)
// 人物说话气泡：按 user_id 记录最近一条对局聊天，几秒后自动消失
const speechBubbles = ref({})
const SPEECH_TTL_MS = 8000
let chatPollTimer = null
let lastChatId = 0
let chatPollInit = false

const fx = reactive({ bust: null, seven: null, freeze: null, skip: null, stay: null, shake: false })
// 第二次机会：护罩被炸弹炸碎的临时特效（按席位索引）
const shieldFx = ref({})
const shieldTimers = new Map()
const deckEl = ref(null)
// 竖屏移动端（≤900px）改用卡片式牌桌组件，桌面/横屏仍走原来的麻将式牌桌
const mobilePortraitMq = window.matchMedia('(max-width: 900px) and (orientation: portrait)')
const isMobilePortrait = ref(mobilePortraitMq.matches)
function onMobilePortraitChange(e) {
  isMobilePortrait.value = e.matches
}
const drawFly = ref(null)
// 正在飞向手牌的牌：未落地前先从手牌中隐藏，落地后才显现，且下一家不能操作
const inFlightCards = ref([])
const dealAnimating = computed(() => inFlightCards.value.length > 0 || !!drawFly.value)

let flyTimer = null
let flyRunning = false
const flyQueue = []

let alive = false
let session = 0
let lastEventId = null
let driverTimer = null
let bustTimer = null
let sevenTimer = null
let freezeTimer = null
let skipTimer = null
let stayTimer = null
let shakeTimer = null
let localBusySession = -1
let onlineBusySession = -1
let clockTimer = null
let resumeCooldown = 0
let deadlineCheckAt = 0

const sparks = Array.from({ length: 18 }, (_, i) => ({
  i,
  style: {
    '--ang': `${i * 20 + (i % 3) * 6}deg`,
    '--dist': `${150 + (i % 5) * 34}px`,
    '--delay': `${(i % 4) * 0.035}s`,
    '--sz': `${8 + (i % 3) * 5}px`,
    '--hue': ['#ffd447', '#ff7a3d', '#ff4d5e', '#fff3b0'][i % 4],
  },
}))

// ------------------------------------------------------------------ 派生状态
const players = computed(() => state.value?.players || [])
const playerCount = computed(() => players.value.length)
const myIdx = computed(() => (viewer.value ? viewer.value.player_idx : -1))
const myPlayer = computed(() => players.value[myIdx.value] || null)
const awaiting = computed(() => state.value?.awaiting || null)
const isWaiting = computed(() => state.value?.phase === 'waiting')
const isActiveGame = computed(() => !!state.value && state.value.phase !== 'waiting')
const isOnline = computed(() => state.value?.mode === 'online')
const isLocal = computed(() => state.value?.mode === 'ai')
const isMyTurn = computed(() => awaiting.value?.type === 'turn' && awaiting.value.player_idx === myIdx.value)
const pendingTarget = computed(() => (awaiting.value?.type === 'action_target' ? awaiting.value : null))
const pendingTargetForMe = computed(() => !!pendingTarget.value && pendingTarget.value.owner_idx === myIdx.value)
const pendingTargetForOther = computed(() => !!pendingTarget.value && pendingTarget.value.owner_idx !== myIdx.value)
const canHit = computed(() => isMyTurn.value && state.value?.phase === 'turns' && state.value?.deck_count > 0 && !actionBusy.value && !dealAnimating.value)
const canStay = computed(() => isMyTurn.value && state.value?.phase === 'turns' && !actionBusy.value && !dealAnimating.value)

// 真人房 15 秒操作倒计时与机器人托管
const TURN_SECONDS = 15
const timerEnabled = computed(() => !!state.value?.timer_enabled && isOnline.value && isActiveGame.value)
const myAutoControlled = computed(() => !!store.user && (state.value?.auto_players || []).includes(store.user.id))
const turnOwnerId = computed(() => state.value?.turn_owner ?? null)
const turnDeadlineMs = computed(() => (typeof state.value?.turn_deadline === 'number' ? state.value.turn_deadline * 1000 : 0))
const turnSecondsLeft = computed(() =>
  timerEnabled.value && turnDeadlineMs.value > 0
    ? Math.max(0, Math.ceil((turnDeadlineMs.value - nowMs.value) / 1000))
    : 0,
)
const isMyCountdown = computed(() => timerEnabled.value && !!store.user && turnOwnerId.value === store.user.id && turnSecondsLeft.value > 0)
const waitingCountdown = computed(() =>
  timerEnabled.value && turnOwnerId.value && (!store.user || turnOwnerId.value !== store.user.id) && turnSecondsLeft.value > 0,
)
const waitingCountdownName = computed(() => {
  if (!waitingCountdown.value) return ''
  const p = players.value.find((item) => item.user_id === turnOwnerId.value)
  return p?.name || '对手'
})
const timerProgress = computed(() => Math.max(0, Math.min(100, (turnSecondsLeft.value / TURN_SECONDS) * 100)))
// 爆牌概率计算器道具：未激活时不显示任何概率
const calcActive = computed(() => {
  const u = store.user
  if (!u) return false
  if (typeof u.calc_active === 'boolean') return u.calc_active
  return !!(u.calc_expires_at && new Date(u.calc_expires_at).getTime() > Date.now())
})

const clockwiseOpponents = computed(() => {
  const n = playerCount.value
  if (myIdx.value < 0 || n < 2) return []
  const arr = []
  for (let k = 1; k < n; k += 1) {
    const p = players.value[(myIdx.value + k) % n]
    if (p) arr.push(p)
  }
  return arr
})
const rightOpp = computed(() => clockwiseOpponents.value[0] || null)
const duelOpp = computed(() => clockwiseOpponents.value[0] || null)
const topOpp = computed(() => clockwiseOpponents.value[1] || null)
const leftOpp = computed(() => clockwiseOpponents.value[2] || null)

// 牌桌旁站立的角色立绘（对应红圈位置：左中、右中、左下）
function figureStatus(p) {
  if (!p) return 'idle'
  if (p.status === 'busted') return 'busted'
  if (p.frozen) return 'frozen'
  if (p.status === 'stayed') return 'stayed'
  if (p.is_current) return 'active'
  return 'idle'
}

const stageFigures = computed(() => {
  const n = playerCount.value
  const cw = clockwiseOpponents.value
  const me = myPlayer.value
  if (n < 2 || !me) return []
  const list = []
  if (n === 2) {
    // 两人对局：对手立绘站在正对面（上方居中），自己仍在左下侧
    list.push({ player: cw[0], pos: 'top' }, { player: me, pos: 'me' })
  } else if (n === 3) {
    list.push({ player: cw[1], pos: 'left' }, { player: cw[0], pos: 'right' }, { player: me, pos: 'me' })
  } else {
    // 四人：麻将式四边站位（左、上、右、己）
    list.push({ player: cw[2], pos: 'left' }, { player: cw[0], pos: 'right' },
      { player: cw[1], pos: 'top' }, { player: me, pos: 'me' })
  }
  return list.filter((item) => item.player).map((item) => ({
    ...item,
    status: figureStatus(item.player),
    character: item.player.character || 'cat',
    skin: item.player.character_skin || 'default',
    pose: item.player.character_pose || 'idle',
    shield: !!item.player.has_sc || !!shieldFx.value[item.player.seat],
    shieldBurst: !!shieldFx.value[item.player.seat],
    key: `${item.player.seat ?? item.player.id}-${item.pos}`,
  }))
})

const figureByPos = computed(() => Object.fromEntries(stageFigures.value.map((f) => [f.pos, f])))

// 四人场麻将式布局：每位玩家已结束轮次的牌堆（第 1 轮 1 摞、第 2 轮 2 摞）
const pilesBySeat = computed(() => {
  const st = state.value
  const map = {}
  if (!st) return map
  const rounds = st.history || []
  for (const p of st.players || []) {
    const piles = []
    for (const r of rounds) {
      const row = (r.scores || []).find((x) => x.player_idx === p.seat)
      if (!row) continue
      piles.push({
        round_no: r.round_no,
        numbers: row.numbers || [],
        modifiers: row.modifiers || [],
        score: row.round_score ?? 0,
        busted: row.status === 'busted',
      })
    }
    map[p.seat] = piles
  }
  return map
})

// 轮次结算 / 终局时，当前手牌已归入牌堆，手牌区不再重复显示
const roundJustEnded = computed(() => {
  const st = state.value
  return !!st && (st.phase === 'round_over' || st.phase === 'game_over')
})

const roomHost = computed(() => {
  if (!state.value) return null
  return state.value.players.find((p) => p.user_id === state.value.host_user_id) || null
})

// 移动端：按席位分发正在飞入的牌与聊天气泡
const hiddenBySeat = computed(() => {
  const map = {}
  for (const card of inFlightCards.value) {
    if (!map[card.playerIdx]) map[card.playerIdx] = []
    map[card.playerIdx].push(card.code)
  }
  return map
})
const speechesBySeat = computed(() => Object.fromEntries(players.value.map((p) => [p.seat, activeSpeech(p)])))

const humanCount = computed(() => (state.value?.players || []).filter((p) => !p.is_ai).length)
const roomAiCount = computed(() => state.value?.ai_count ?? (state.value?.players || []).filter((p) => p.is_ai).length)
const maxAiCount = computed(() => Math.max(0, (state.value?.max_players || 4) - humanCount.value))
const roomAiDifficulty = computed(() => {
  const id = state.value?.ai_difficulty
  return AI_DIFFICULTIES.some((d) => d.id === id) ? id : 'skilled'
})
// 托管连续操作次数与“本局无奖励”标记
const myAutoStreak = computed(() => {
  const uid = store.user?.id
  if (!uid) return 0
  const ops = state.value?.auto_ops
  return (ops && Number(ops[String(uid)] || 0)) || 0
})
const myAutoForfeited = computed(() => {
  const uid = store.user?.id
  if (!uid) return false
  const list = state.value?.auto_forfeit || []
  return list.some((x) => Number(x) === Number(uid))
})

const modeLabel = computed(() => {
  const st = state.value
  if (!st) return ''
  if (st.mode === 'ai') {
    const diff = st.ai_difficulty && AI_DIFFICULTIES.some((d) => d.id === st.ai_difficulty)
      ? aiDifficultyMeta(st.ai_difficulty) : null
    return `人机对战 · ${st.players.length} 人桌${diff ? ` · ${diff.icon} ${diff.name}` : ''}`
  }
  if (st.phase === 'waiting') return `真人房 · ${st.max_players} 人桌`
  return `真人房 · ${st.players.length} 人`
})

const myStatusHint = computed(() => {
  const st = state.value
  if (!st) return ''
  const aw = awaiting.value
  if (pendingTargetForMe.value) return `请为「${getCard(aw.card).name}」选择目标`
  if (pendingTargetForOther.value) return `等待 ${playerName(aw.owner_idx)} 选择「${getCard(aw.card).name}」的目标…`
  if (outWaitingText.value) return outWaitingText.value
  if (myFrozenHint.value) return myFrozenHint.value
  if (st.forced) {
    if (st.forced.waiting_second_chance) return `${playerName(st.forced.target_idx)} 正在决定「第二次机会」的归属…`
    return `翻三张：${playerName(st.forced.target_idx)} 还需翻 ${st.forced.remaining} 张…`
  }
  if (aw?.type === 'turn') {
    const p = st.players[aw.player_idx]
    if (aw.player_idx === myIdx.value) return '轮到你行动'
    return p?.is_ai ? `${p.name} 正在思考…` : `等待 ${p?.name || '对手'} 行动…`
  }
  const curP = st.phase === 'turns' && st.current_idx != null ? st.players[st.current_idx] : null
  if (curP?.is_ai) return curP.skip_turns > 0 ? `❄ ${curP.name} 被冻结，本次行动跳过…` : `${curP.name} 正在行动…`
  if (st.phase === 'opening') return '发牌员正在发起始牌…'
  if (st.phase === 'round_over') return '本轮结束，等待结算'
  if (st.phase === 'game_over') return '牌局结束'
  return '正在结算…'
})

const turnStatusText = computed(() => {
  const st = state.value
  if (!st) return ''
  if (st.phase === 'round_over') return '本轮结束，等待结算'
  if (st.phase === 'game_over') return '牌堆抽空，终局结算'
  const aw = awaiting.value
  if (pendingTargetForMe.value) return `请选择「${getCard(aw.card).name}」的目标`
  if (pendingTargetForOther.value) return `等待 ${playerName(aw.owner_idx)} 选择「${getCard(aw.card).name}」的目标…`
  if (outWaitingText.value) return outWaitingText.value
  if (myFrozenHint.value) return myFrozenHint.value
  if (st.forced) {
    if (st.forced.waiting_second_chance) return `${playerName(st.forced.target_idx)} 翻到「第二次机会」，正在选择归属…`
    return `翻三张：${playerName(st.forced.target_idx)} 还需翻 ${st.forced.remaining} 张…`
  }
  if (aw?.type === 'turn') {
    const p = st.players[aw.player_idx]
    if (aw.player_idx === myIdx.value) return '轮到你行动：抽牌，还是停牌？'
    return p?.is_ai ? `${p.name} 正在思考…` : `轮到 ${p?.name || '对手'} 行动…`
  }
  const curP = st.phase === 'turns' && st.current_idx != null ? st.players[st.current_idx] : null
  if (curP?.is_ai) return curP.skip_turns > 0 ? `❄ ${curP.name} 被冻结，本次行动跳过…` : `${curP.name} 正在行动…`
  if (st.phase === 'opening') return '发牌员正在依次发起始牌…'
  if (st.can_auto) return '正在结算行动卡…'
  return '等待下一步…'
})

const riskPct = computed(() => Math.round((myPlayer.value?.bust_risk || 0) * 100))
const riskLevel = computed(() => {
  const pct = riskPct.value
  if (pct >= 30) return 'high'
  if (pct >= 15) return 'mid'
  return 'low'
})
const riskLabelText = computed(() => (myPlayer.value?.has_sc ? '下一张重复概率' : '下一张爆牌风险'))

const isModalOpen = computed(() => !!fx.bust || !!fx.seven || !!fx.freeze || !!fx.skip || !!fx.stay)
// 停牌 / 冻结跳过的大字动画播放期间，先让结算弹窗等一会儿再出现，避免直接盖住动画提示
const settleFxHold = computed(() => !!fx.stay || !!fx.skip)

// 自己已被冻结 / 停牌 / 爆牌，但本轮仍有其他玩家在局中：明确提示「为什么还在继续、你在等谁」
const outWaitingText = computed(() => {
  const st = state.value
  const me = myPlayer.value
  if (!st || !me) return ''
  if (st.phase !== 'turns' && st.phase !== 'opening') return ''
  if (me.status === 'active') return ''
  if (st.forced || pendingTarget.value) return ''
  const others = st.players.filter((p) => p.status === 'active' && p.seat !== myIdx.value)
  if (!others.length) return ''
  const who = others.map((p) => p.name).join('、')
  if (me.status === 'stayed') return `你已停牌，本轮锁定 ${me.round_score} 分 · 等待 ${who} 完成本轮…`
  if (me.status === 'busted') return `💥 你已爆牌，本轮 0 分 · 等待 ${who} 完成本轮…`
  return ''
})

// 自己被冻结（下一次行动将被跳过）时的提示
const myFrozenHint = computed(() => {
  const st = state.value
  const me = myPlayer.value
  if (!st || !me) return ''
  if (st.phase !== 'turns' || me.status !== 'active' || !(me.skip_turns > 0)) return ''
  if (me.skip_turns > 1) return `❄ 你被冻结：接下来 ${me.skip_turns} 次轮到你时都将跳过行动`
  if (st.current_idx === myIdx.value) return '❄ 你被冻结，本次行动跳过（不能抽牌），下一次恢复正常…'
  return '❄ 你被冻结：下一次轮到你时跳过本次行动（只跳过 1 次）'
})

const freezeInfo = computed(() => {
  const f = fx.freeze
  if (!f) return null
  const owner = state.value?.players?.[f.ownerIdx]
  return { ownerName: owner?.name || '对手' }
})

const skipInfo = computed(() => {
  const f = fx.skip
  if (!f) return null
  const p = state.value?.players?.[f.idx]
  return { name: p?.name || '玩家', isMe: f.idx === myIdx.value }
})

const stayInfo = computed(() => {
  const f = fx.stay
  if (!f) return null
  const p = state.value?.players?.[f.idx]
  return { name: p?.name || '玩家', isMe: f.idx === myIdx.value, score: p?.round_score ?? 0 }
})

function playerName(idx) {
  const p = state.value?.players?.[idx]
  return p ? p.name : '…'
}

function lastMessageOf(st) {
  const events = st?.events || []
  for (let i = events.length - 1; i >= 0; i -= 1) {
    if (events[i].message) return events[i].message
  }
  return ''
}

// ------------------------------------------------------------------ 状态应用与事件
function syncLastGame(st) {
  const gid = gameId.value
  if (!st || !gid) return
  if (st.phase === 'game_over') {
    if (store.lastGame && store.lastGame.id === gid) clearLastGame()
    return
  }
  let label = '牌局进行中'
  if (st.phase === 'waiting') label = `真人房 · ${st.join_code || ''} 等待入座`
  else if (st.mode === 'ai') label = `人机 · ${st.players.length} 人桌`
  else label = `真人房 · ${st.join_code || ''}`
  if (!store.lastGame || store.lastGame.id !== gid || store.lastGame.label !== label) {
    saveLastGame({ id: gid, mode: st.mode, label })
  }
}

function triggerBust(idx) {
  window.clearTimeout(bustTimer)
  const key = `${Date.now()}-${Math.random()}`
  fx.bust = { idx, key }
  bustTimer = window.setTimeout(() => {
    if (fx.bust && fx.bust.key === key) fx.bust = null
  }, 1380)
  fx.shake = false
  nextTick(() => {
    fx.shake = true
    window.clearTimeout(shakeTimer)
    shakeTimer = window.setTimeout(() => {
      fx.shake = false
    }, 560)
  })
}

function triggerSeven(idx) {
  window.clearTimeout(sevenTimer)
  const key = `${Date.now()}-${Math.random()}`
  fx.seven = { idx, key }
  sevenTimer = window.setTimeout(() => {
    if (fx.seven && fx.seven.key === key) fx.seven = null
  }, 1750)
}

// 自己被「冻结」时铺一次全屏冰封提示：明确告诉玩家「下一次行动会被跳过（本次不能抽牌）」
function triggerFreeze(ownerIdx) {
  window.clearTimeout(freezeTimer)
  const key = `${Date.now()}-${Math.random()}`
  fx.freeze = { ownerIdx, key }
  freezeTimer = window.setTimeout(() => {
    if (fx.freeze && fx.freeze.key === key) fx.freeze = null
  }, 1500)
}

// 冻结生效、某位玩家本次行动被跳过时的大字提示
function triggerSkip(idx) {
  window.clearTimeout(skipTimer)
  const key = `${Date.now()}-${Math.random()}`
  fx.skip = { idx, key }
  skipTimer = window.setTimeout(() => {
    if (fx.skip && fx.skip.key === key) fx.skip = null
  }, 1350)
}

// 有玩家选择停牌时的大字提示（对方停牌也一眼能看到「谁停了、锁了多少分」）
function triggerStay(idx) {
  window.clearTimeout(stayTimer)
  const key = `${Date.now()}-${Math.random()}`
  fx.stay = { idx, key }
  stayTimer = window.setTimeout(() => {
    if (fx.stay && fx.stay.key === key) fx.stay = null
  }, 1350)
}

// ------------------------------------------------------------------ 抽牌飞入动画：牌堆 → 屏幕中央放大停留 → 缩入手牌
function rectCenter(el) {
  if (!el) return null
  const r = el.getBoundingClientRect()
  if (!r.width || !r.height) return null
  return { x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width, h: r.height }
}

function handTargetRect(playerIdx, code) {
  const seat = document.querySelector(`.player-seat[data-seat="${playerIdx}"]`)
  if (!seat) return null
  // 手牌中的落点占位符与实际牌等宽等高，飞牌动画精准落在将要出现的位置
  const marker = seat.querySelector(`.fly-land-marker[data-card="${String(code || '').replace(/"/g, '')}"]`)
  if (marker) return rectCenter(marker)
  const row = String(code || '').startsWith('N') ? '.nums-row' : '.mods-row'
  const card = seat.querySelector(`${row} .hand-card:last-child`)
  return rectCenter(card || seat.querySelector('.seat-hand'))
}

async function startNextFly() {
  if (flyRunning || !flyQueue.length || !alive) return
  flyRunning = true
  // 等 Vue 把落点占位符渲染出来，再读取目标坐标，确保牌精准落入手牌位置
  await nextTick()
  if (!alive || !flyQueue.length) {
    flyRunning = false
    return
  }
  const job = flyQueue.shift()
  const CW = 76
  const CH = 106
  const center = { x: window.innerWidth / 2, y: window.innerHeight / 2, w: CW, h: CH }
  const from = rectCenter((deckEl.value && deckEl.value.isConnected ? deckEl.value : null) || document.querySelector('.mobile-table .m-deck-stack')) || center
  const to = handTargetRect(job.playerIdx, job.code) || { x: center.x, y: window.innerHeight * 0.82, w: 54, h: 76 }
  const pos = (p) => ({ x: p.x - CW / 2, y: p.y - CH / 2 })
  const pFrom = pos(from)
  const pMid = pos(center)
  const pTo = pos(to)
  drawFly.value = {
    id: job.id,
    code: job.code,
    style: {
      '--from-x': `${pFrom.x}px`,
      '--from-y': `${pFrom.y}px`,
      '--mid-x': `${pMid.x}px`,
      '--mid-y': `${pMid.y}px`,
      '--to-x': `${pTo.x}px`,
      '--to-y': `${pTo.y}px`,
      '--to-scale': String(Math.max(0.45, Math.min(1.1, to.w / CW))),
    },
  }
  playSound('draw')
  flyTimer = window.setTimeout(() => {
    // 动画落地与手牌显现同一帧完成，避免出现「手里先有牌」或闪烁
    drawFly.value = null
    inFlightCards.value = inFlightCards.value.filter((c) => c.id !== job.id)
    flyRunning = false
    startNextFly()
  }, 1120)
}

function queueDrawFly(playerIdx, code) {
  if (!code || !alive) return
  const job = { playerIdx, code, id: `${Date.now()}-${Math.random()}` }
  flyQueue.push(job)
  inFlightCards.value = [...inFlightCards.value, job]
  if (flyQueue.length > 6) {
    const dropped = flyQueue.shift()
    inFlightCards.value = inFlightCards.value.filter((c) => c.id !== dropped.id)
  }
  startNextFly()
}

function clearFly() {
  window.clearTimeout(flyTimer)
  flyTimer = null
  flyQueue.length = 0
  flyRunning = false
  drawFly.value = null
  inFlightCards.value = []
}

function hiddenCardsFor(seat) {
  return inFlightCards.value.filter((c) => c.playerIdx === seat).map((c) => c.code)
}

function triggerShieldBurst(idx) {
  if (idx == null) return
  const prev = shieldTimers.get(idx)
  if (prev) window.clearTimeout(prev)
  shieldFx.value = { ...shieldFx.value, [idx]: true }
  const t = window.setTimeout(() => {
    const next = { ...shieldFx.value }
    delete next[idx]
    shieldFx.value = next
    shieldTimers.delete(idx)
  }, 1500)
  shieldTimers.set(idx, t)
}

function clearShieldFx() {
  for (const t of shieldTimers.values()) window.clearTimeout(t)
  shieldTimers.clear()
  shieldFx.value = {}
}

function handleEvents(fresh) {
  // 同一批事件中若既有抽牌又有状态变化，状态喊话优先，杜绝播报滞后
  const statuses = fresh.filter((e) => ['bust', 'freeze', 'freeze_skip', 'flip_three', 'second_chance_given', 'second_chance_used', 'seven', 'stay', 'game_over'].includes(e.type))
  if (statuses.length) cancelSpeech()
  for (const e of fresh) {
    if (e.message) feed.value = e.message
    switch (e.type) {
      case 'draw':
        queueDrawFly(e.player_idx, e.code)
        if (!statuses.length) speakCard(e.code)
        break
      case 'bust':
        playSound('bust')
        speakStatus('爆牌')
        // 只有自己爆牌才铺满全屏；AI / 对手爆牌用音效 + 座位状态呈现，避免打断牌桌节奏
        if (e.player_idx === myIdx.value) triggerBust(e.player_idx)
        break
      case 'freeze':
        playSound('ice')
        speakStatus('冻结')
        // 自己被冻结时铺全屏提示（只跳过下一次行动，不会出局）
        if (e.target_idx === myIdx.value) triggerFreeze(e.owner_idx)
        break
      case 'freeze_skip':
        playSound('ice')
        speakStatus('冻结')
        triggerSkip(e.player_idx)
        break
      case 'flip_three':
        playSound('flip3')
        speakStatus('翻三张')
        break
      case 'second_chance_given':
        playSound('secondChance')
        speakStatus('第二次机会')
        break
      case 'second_chance_used':
        playSound('shieldBomb')
        speakStatus('第二次机会')
        triggerShieldBurst(e.player_idx)
        break
      case 'seven':
        playSound('seven')
        speakStatus('七连翻')
        triggerSeven(e.player_idx)
        break
      case 'stay':
        playSound('stay')
        speakStatus('停牌')
        triggerStay(e.player_idx)
        break
      case 'round_end':
        playSound('roundEnd')
        break
      case 'game_over': {
        const won = (state.value?.settlement?.winners || []).some((w) => w.player_idx === myIdx.value)
        setMusicTrack(null)
        playSound(won ? 'win' : 'lose', 0.22)
        speakStatus(won ? '胜利' : '失败')
        break
      }
      default:
        break
    }
  }
}

function applyState(data, { initial = false } = {}) {
  if (!data || !data.state) return
  if (data.game_id && data.game_id !== gameId.value) return
  const incoming = data.state
  const cur = state.value
  if (!initial && cur && cur.phase !== 'waiting' && incoming.phase !== 'waiting') {
    if (typeof incoming.event_seq === 'number' && typeof cur.event_seq === 'number' && incoming.event_seq < cur.event_seq) {
      return
    }
  }
  state.value = incoming
  if (typeof data.server_now === 'number') {
    clockOffset.value = data.server_now * 1000 - Date.now()
  }
  nowMs.value = Date.now() + clockOffset.value
  viewer.value = data.viewer || null
  if (data.viewer) syncBeans(data.viewer)
  syncLastGame(incoming)

  if (initial) {
    lastEventId = incoming.event_seq ?? 0
    feed.value = incoming.phase === 'waiting' ? '等待朋友入座…' : lastMessageOf(incoming)
    return
  }
  if (incoming.phase === 'waiting') {
    cancelSpeech()
    lastEventId = incoming.event_seq ?? lastEventId ?? 0
    return
  }
  // 新一轮 / 新牌局开始时立刻清掉上一轮遗留的语音，保证实时播报
  if (cur && (cur.round_no !== incoming.round_no || cur.phase !== incoming.phase)) {
    cancelSpeech()
  }
  const events = incoming.events || []
  const baseId = lastEventId ?? 0
  const fresh = events.filter((e) => e.id > baseId)
  const seq = incoming.event_seq ?? baseId
  if (fresh.length) {
    lastEventId = seq
    handleEvents(fresh)
  } else if (seq > baseId) {
    lastEventId = seq
  }
}

// ------------------------------------------------------------------ 驱动：本地 AI / 在线轮询
function clearDriveTimer() {
  window.clearTimeout(driverTimer)
  driverTimer = null
}

function scheduleLocal(delay = 560) {
  clearDriveTimer()
  if (!alive) return
  driverTimer = window.setTimeout(localDrive, delay)
}

function scheduleOnline(delay = 900) {
  clearDriveTimer()
  if (!alive) return
  driverTimer = window.setTimeout(onlineTick, delay)
}

function isActionBusy() {
  return actionBusy.value || targetBusy.value || roundBusy.value || rematchBusy.value || startBusy.value || dealAnimating.value
}

function resumeLoop(delay) {
  const st = state.value
  if (!st || !alive) return
  if (st.mode === 'ai') {
    if (st.can_auto) scheduleLocal(delay ?? 500)
  } else if (st.mode === 'online') {
    scheduleOnline(delay ?? (st.phase === 'waiting' ? 900 : st.can_auto ? 320 : 850))
  }
}

async function localDrive() {
  if (!alive) return
  const st = state.value
  if (!st || st.mode !== 'ai' || !st.can_auto) return
  if (localBusySession === session || isActionBusy()) {
    scheduleLocal(280)
    return
  }
  // 弹窗阅读或爆炸特效播放期间，稍后继续，不打断体验
  if (localPaused.value || store.rulesOpen || store.authOpen || isModalOpen.value) {
    scheduleLocal(isModalOpen.value ? 400 : 300)
    return
  }
  const mySession = session
  localBusySession = mySession
  const runId = gameId.value
  try {
    const data = await api.gameAdvance(runId)
    if (!alive || mySession !== session || runId !== gameId.value) return
    applyState(data)
  } catch (err) {
    if (alive && mySession === session) handleActionError(err)
  } finally {
    if (localBusySession === mySession) localBusySession = -1
  }
  if (!alive || mySession !== session) return
  const now = state.value
  if (now && now.mode === 'ai' && now.can_auto) scheduleLocal(560)
}

const sleep = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms))

async function onlineTick() {
  if (!alive) return
  const st = state.value
  if (!st || st.mode !== 'online') return
  if (onlineBusySession === session || isActionBusy()) {
    scheduleOnline(320)
    return
  }
  const mySession = session
  onlineBusySession = mySession
  const runId = gameId.value
  try {
    const data = await api.getGame(runId)
    if (!alive || mySession !== session || runId !== gameId.value) return
    applyState(data)
    const cur = state.value
    if (cur && cur.mode === 'online' && cur.phase !== 'waiting' && cur.can_auto) {
      await sleep(230)
      if (!alive || mySession !== session || isActionBusy()) {
        // 下一轮 tick 会继续推进
      } else {
        const adv = await api.gameAdvance(runId)
        if (!alive || mySession !== session || runId !== gameId.value) return
        applyState(adv)
      }
    }
  } catch (err) {
    if (alive && mySession === session) handlePollError(err)
  } finally {
    if (onlineBusySession === mySession) onlineBusySession = -1
  }
  if (!alive || mySession !== session) return
  const now = state.value
  if (!now) return
  if (now.phase === 'waiting') scheduleOnline(1000)
  else if (now.can_auto) scheduleOnline(360)
  else if (isModalOpen.value) scheduleOnline(750)
  else scheduleOnline(880)
}

// ------------------------------------------------------------------ 对局聊天：人物说话气泡
function activeSpeech(player) {
  if (!player || !player.user_id) return null
  const b = speechBubbles.value[player.user_id]
  if (!b || nowMs.value - b.at > SPEECH_TTL_MS) return null
  return b
}

async function pollGameChat() {
  if (!alive || !isOnline.value || !gameId.value) return
  try {
    const data = await api.fetchGameChat(gameId.value, lastChatId)
    const rows = data.messages || []
    if (!chatPollInit) {
      chatPollInit = true
      lastChatId = rows.reduce((m, r) => Math.max(m, r.id || 0), 0)
      return
    }
    if (!rows.length) return
    const updates = { ...speechBubbles.value }
    for (const m of rows) {
      lastChatId = Math.max(lastChatId, m.id || 0)
      updates[m.sender_id] = {
        text: m.text,
        bubble: m.sender_bubble || 'default',
        sender_name: m.sender_name || '玩家',
        at: Date.now() + clockOffset.value,
      }
    }
    speechBubbles.value = updates
  } catch (err) {
    /* 聊天轮询失败静默重试，不影响牌局 */
  }
}

// ------------------------------------------------------------------ 错误处理
async function reauth() {
  if (reauthBusy.value) return
  reauthBusy.value = true
  clearDriveTimer()
  handleUnauthorized()
  const ok = await requireAuth('登录已过期，重新登录后继续这局牌')
  reauthBusy.value = false
  if (ok) await initGame()
  else router.replace('/play')
}

async function refreshFromServer() {
  const runId = gameId.value
  if (!runId) return
  try {
    const data = await api.getGame(runId)
    if (data.game_id !== runId) return
    applyState(data)
    resumeLoop(600)
  } catch (err) {
    /* 忽略一次刷新失败，后续轮询兜底 */
  }
}

function handleActionError(err) {
  if (!err) return
  if (err.status === 401) {
    reauth()
    return
  }
  if (err.status === 404) {
    loadError.value = err.message || '牌局不存在'
    return
  }
  toast(err.message || '操作失败，请稍后再试', 'error')
  playSound('error')
  if (err.status === 409) refreshFromServer()
}

function handlePollError(err) {
  if (!err) return
  if (err.status === 401) {
    reauth()
    return
  }
  if (err.status === 410) {
    clearLastGame()
    clearDriveTimer()
    loadError.value = err.message || '房间已被房主解散'
    return
  }
  if (err.status === 404 || err.status === 403) {
    loadError.value = err.message || '无法进入这局牌'
    return
  }
  feed.value = '网络不太稳定，正在自动重连…'
}

// ------------------------------------------------------------------ 玩家操作
async function maybeResumeAuto(force = false) {
  if (!alive || !isOnline.value || isWaiting.value || !myAutoControlled.value || resumeBusy.value) return
  const ts = Date.now()
  if (!force && ts - resumeCooldown < 700) return
  resumeCooldown = ts
  resumeBusy.value = true
  try {
    const data = await api.gameResume(gameId.value)
    if (!alive || data.game_id !== gameId.value) return
    applyState(data)
    toast('已回来，解除机器人托管', 'success')
    resumeLoop(400)
  } catch (err) {
    if (alive) handleActionError(err)
  } finally {
    resumeBusy.value = false
  }
}

async function doHit() {
  if (myAutoControlled.value) await maybeResumeAuto(true)
  if (!canHit.value) return
  actionBusy.value = true
  playSound('click')
  const runId = gameId.value
  try {
    const data = await api.gameHit(runId)
    if (!alive || runId !== gameId.value) return
    applyState(data)
  } catch (err) {
    if (alive) handleActionError(err)
  } finally {
    actionBusy.value = false
  }
  if (alive && runId === gameId.value) resumeLoop(520)
}

async function doStay() {
  if (myAutoControlled.value) await maybeResumeAuto(true)
  if (!canStay.value) return
  actionBusy.value = true
  playSound('click')
  const runId = gameId.value
  try {
    const data = await api.gameStay(runId)
    if (!alive || runId !== gameId.value) return
    applyState(data)
  } catch (err) {
    if (alive) handleActionError(err)
  } finally {
    actionBusy.value = false
  }
  if (alive && runId === gameId.value) resumeLoop(560)
}

async function doTarget(targetIdx) {
  if (myAutoControlled.value) await maybeResumeAuto(true)
  if (targetBusy.value || dealAnimating.value || !pendingTargetForMe.value) return
  targetBusy.value = true
  playSound('click')
  const runId = gameId.value
  try {
    const data = await api.gameTarget(runId, targetIdx)
    if (!alive || runId !== gameId.value) return
    applyState(data)
  } catch (err) {
    if (alive) handleActionError(err)
  } finally {
    targetBusy.value = false
  }
  if (alive && runId === gameId.value) resumeLoop(520)
}

async function doNextRound() {
  if (roundBusy.value) return
  roundBusy.value = true
  playSound('click')
  const runId = gameId.value
  try {
    const data = await api.gameNextRound(runId)
    if (!alive || runId !== gameId.value) return
    applyState(data)
  } catch (err) {
    if (alive) handleActionError(err)
  } finally {
    roundBusy.value = false
  }
  if (alive && runId === gameId.value) resumeLoop(360)
}

async function startRoom() {
  if (startBusy.value || !viewer.value?.is_host || !state.value || state.value.players.length < 2) return
  startBusy.value = true
  playSound('click')
  const runId = gameId.value
  try {
    const data = await api.startRoom(runId)
    if (!alive || runId !== gameId.value) return
    applyState(data)
    resumeLoop(260)
  } catch (err) {
    if (alive) handleActionError(err)
  } finally {
    startBusy.value = false
  }
}

// 房主调整真人房空位 AI 数量
async function setAiSeats(count) {
  if (aiBusy.value || !viewer.value?.is_host || !isWaiting.value) return
  const target = Math.max(0, Math.min(3, Number(count) || 0))
  if (target === roomAiCount.value) return
  aiBusy.value = true
  playSound('click')
  const runId = gameId.value
  try {
    const data = await api.setRoomAiSeats(runId, target)
    if (!alive || runId !== gameId.value) return
    applyState(data)
  } catch (err) {
    if (alive) toast(err.message || '调整 AI 席位失败，请稍后重试', 'error')
    playSound('error')
  } finally {
    aiBusy.value = false
  }
}

// 房主调整真人房 AI 难度
async function setAiDifficulty(id) {
  if (aiBusy.value || !viewer.value?.is_host || !isWaiting.value) return
  if (!AI_DIFFICULTIES.some((d) => d.id === id) || id === roomAiDifficulty.value) return
  aiBusy.value = true
  playSound('click')
  const runId = gameId.value
  try {
    const data = await api.setRoomAiSeats(runId, roomAiCount.value, id)
    if (!alive || runId !== gameId.value) return
    applyState(data)
  } catch (err) {
    if (alive) toast(err.message || '调整 AI 难度失败，请稍后重试', 'error')
    playSound('error')
  } finally {
    aiBusy.value = false
  }
}

// 房主邀请好友入座
async function loadInviteFriends() {
  inviteLoading.value = true
  try {
    const data = await api.fetchFriends()
    inviteList.value = data.friends || []
  } catch (err) {
    if (err?.status === 401) handleUnauthorized()
    else toast(err?.message || '好友列表加载失败', 'error')
  } finally {
    inviteLoading.value = false
  }
}

async function toggleInvitePanel() {
  inviteOpen.value = !inviteOpen.value
  playSound('click')
  if (inviteOpen.value) await loadInviteFriends()
}

async function inviteFriend(f) {
  if (inviteBusy.value || !f.online || !viewer.value?.is_host) return
  inviteBusy.value = f.id
  playSound('click')
  try {
    await api.inviteFriendToRoom(gameId.value, f.id)
    if (!invitedIds.value.includes(f.id)) invitedIds.value.push(f.id)
    toast(`已邀请 ${f.nickname}，对方确认后自动入座`, 'success')
  } catch (err) {
    if (err?.status === 401) handleUnauthorized()
    else toast(err?.message || '邀请失败，请稍后再试', 'error')
    playSound('error')
  } finally {
    inviteBusy.value = ''
  }
}

// 房主解散尚未开局的真人房（二次点击确认，防止误触）
async function doDismissRoom() {
  if (dismissBusy.value || !viewer.value?.is_host || !isWaiting.value) return
  if (!dismissArmed.value) {
    dismissArmed.value = true
    playSound('click')
    window.setTimeout(() => { dismissArmed.value = false }, 4000)
    return
  }
  dismissBusy.value = true
  playSound('click')
  const runId = gameId.value
  try {
    await api.dismissRoom(runId)
    if (!alive) return
    clearDriveTimer()
    clearLastGame()
    toast('房间已解散', 'success')
    router.replace('/')
  } catch (err) {
    if (alive) toast(err.message || '解散房间失败，请稍后重试', 'error')
    playSound('error')
  } finally {
    dismissBusy.value = false
    dismissArmed.value = false
  }
}

async function doRematch() {
  if (rematchBusy.value || !state.value) return
  rematchBusy.value = true
  playSound('click')
  try {
    let data
    if (state.value.mode === 'ai') {
      const count = state.value.ai_count ?? state.value.players.filter((p) => p.is_ai).length ?? 1
      const diff = AI_DIFFICULTIES.some((d) => d.id === state.value.ai_difficulty) ? state.value.ai_difficulty : 'skilled'
      data = await api.createAiGame(count, diff)
    } else {
      data = await api.createRoom(4, 0)
    }
    if (!data || !data.game_id) return
    cancelSpeech()
    clearDriveTimer()
    router.replace(`/game/${data.game_id}`)
  } catch (err) {
    toast(err.message || '创建新牌局失败，请稍后再试', 'error')
    playSound('error')
  } finally {
    rematchBusy.value = false
  }
}

function goHome() {
  playSound('click')
  router.push('/')
}

function leaveGame() {
  playSound('click')
  router.push('/')
}

// 人机对战：离开时提供「暂离（可再进入）」与「退出游戏（直接结束）」两个选项
function requestLeave() {
  playSound('click')
  if (state.value?.mode === 'ai' && state.value.phase !== 'game_over' && !isWaiting.value) {
    leaveModalOpen.value = true
    quitArmed.value = false
    return
  }
  leaveGame()
}

async function doPauseGame() {
  if (leaveBusy.value) return
  leaveBusy.value = 'pause'
  playSound('click')
  const runId = gameId.value
  try {
    await api.gamePause(runId)
    if (!alive) return
    leaveModalOpen.value = false
    clearDriveTimer()
    toast('已暂离，可随时从首页「继续上局」回到本场对局', 'success', 4200)
    router.replace('/')
  } catch (err) {
    if (alive) toast(err.message || '暂离失败，请稍后重试', 'error')
    playSound('error')
  } finally {
    leaveBusy.value = ''
  }
}

async function doQuitGame() {
  if (leaveBusy.value) return
  if (!quitArmed.value) {
    quitArmed.value = true
    playSound('click')
    window.setTimeout(() => { quitArmed.value = false }, 4000)
    return
  }
  leaveBusy.value = 'quit'
  playSound('click')
  const runId = gameId.value
  try {
    await api.gameQuit(runId)
    if (!alive) return
    leaveModalOpen.value = false
    clearDriveTimer()
    if (store.lastGame && store.lastGame.id === runId) clearLastGame()
    toast('已退出本场对局', 'info')
    router.replace('/')
  } catch (err) {
    if (alive) toast(err.message || '退出失败，请稍后重试', 'error')
    playSound('error')
  } finally {
    leaveBusy.value = ''
    quitArmed.value = false
  }
}

async function copyCode() {
  const code = state.value?.join_code
  if (!code) return
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(code)
    } else {
      const ta = document.createElement('textarea')
      ta.value = code
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
    }
    codeCopied.value = true
    toast(`房间码已复制：${code}`, 'success')
    playSound('click')
    window.setTimeout(() => {
      codeCopied.value = false
    }, 1800)
  } catch (err) {
    toast(`复制失败，请手动记下房间码：${code}`, 'info')
  }
}

// ------------------------------------------------------------------ 生命周期
function resetRuntime() {
  cancelSpeech()
  clearFly()
  clearDriveTimer()
  window.clearTimeout(bustTimer)
  window.clearTimeout(sevenTimer)
  window.clearTimeout(freezeTimer)
  window.clearTimeout(skipTimer)
  window.clearTimeout(stayTimer)
  window.clearTimeout(shakeTimer)
  clearShieldFx()
  speechBubbles.value = {}
  lastChatId = 0
  chatPollInit = false
  actionBusy.value = false
  targetBusy.value = false
  roundBusy.value = false
  rematchBusy.value = false
  startBusy.value = false
  leaveModalOpen.value = false
  leaveBusy.value = ''
  quitArmed.value = false
  discardOpen.value = false
  codeCopied.value = false
  loading.value = true
  loadError.value = ''
  state.value = null
  viewer.value = null
  feed.value = ''
  fx.bust = null
  fx.seven = null
  fx.freeze = null
  fx.skip = null
  fx.stay = null
  fx.shake = false
  lastEventId = null
  localBusySession = -1
  onlineBusySession = -1
}

async function initGame() {
  alive = false
  session += 1
  resetRuntime()
  alive = true
  const mySession = session
  const runId = gameId.value
  if (!runId) {
    router.replace('/play')
    return
  }
  if (!store.token || !store.user) {
    const ok = await requireAuth('登录后即可进入牌局，继续你的翻牌之旅')
    if (!ok) {
      router.replace('/play')
      return
    }
  }
  if (mySession !== session) return
  loading.value = true
  try {
    let data = await api.getGame(runId)
    if (!alive || mySession !== session || runId !== gameId.value) return
    if (data.game_id !== runId) return
    if (data.paused && data.state?.mode === 'ai') {
      try {
        data = await api.gameResume(runId)
      } catch (err) { /* 恢复标记失败也不影响继续牌局 */ }
      if (!alive || mySession !== session) return
    }
    applyState(data, { initial: true })
    loading.value = false
    if (data.state.phase === 'waiting') scheduleOnline(900)
    else if (data.state.mode === 'ai' && data.state.can_auto) scheduleLocal(420)
    else if (data.state.mode === 'online') scheduleOnline(600)
  } catch (err) {
    if (!alive || mySession !== session) return
    if (err.status === 401) {
      const ok = await requireAuth('登录已过期，重新登录后继续这局牌')
      if (ok) {
        initGame()
      } else {
        router.replace('/play')
      }
      return
    }
    loading.value = false
    loadError.value = err.message || '牌桌加载失败，请稍后再试'
    if ((err.status === 404 || err.status === 403) && store.lastGame && store.lastGame.id === runId) {
      clearLastGame()
    }
  }
}

function onKeydown(event) {
  if (!alive || !state.value || isWaiting.value) return
  if (event.repeat || event.ctrlKey || event.metaKey || event.altKey) return
  const tag = (event.target?.tagName || '').toLowerCase()
  if (tag === 'input' || tag === 'textarea' || tag === 'select') return
  if (store.rulesOpen || store.authOpen || store.leaderboardOpen || discardOpen.value || leaveModalOpen.value) return
  if (state.value.phase !== 'turns' || pendingTarget.value) return
  if (event.key === 'h' || event.key === 'H') {
    if (canHit.value) {
      event.preventDefault()
      doHit()
    }
  } else if (event.key === 's' || event.key === 'S') {
    if (canStay.value) {
      event.preventDefault()
      doStay()
    }
  }
}

// 仅进行中的竖屏牌局才把右下角悬浮坞展开成右侧图标栏（等待房不遮挡卡片）
function syncPortraitGameClass() {
  document.body.classList.toggle('f7-portrait-game', isMobilePortrait.value && isActiveGame.value)
}

watch([isMobilePortrait, isActiveGame], syncPortraitGameClass)

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  syncPortraitGameClass()
  if (mobilePortraitMq.addEventListener) mobilePortraitMq.addEventListener('change', onMobilePortraitChange)
  else if (mobilePortraitMq.addListener) mobilePortraitMq.addListener(onMobilePortraitChange)
  clockTimer = window.setInterval(() => {
    nowMs.value = Date.now() + clockOffset.value
    // 倒计时归零时主动拉取一次，让超时托管立刻生效，无需等下一次轮询
    if (timerEnabled.value && turnDeadlineMs.value > 0 && nowMs.value >= turnDeadlineMs.value
        && Date.now() - deadlineCheckAt > 900) {
      deadlineCheckAt = Date.now()
      const runId = gameId.value
      api.getGame(runId).then((data) => {
        if (alive && data.game_id === runId) applyState(data)
      }).catch(() => {})
    }
  }, 250)
  chatPollTimer = window.setInterval(pollGameChat, 2000)
  initGame()
})

// 等候阶段播放轻快背景音乐，进入对局切换为战斗配乐；终局交由胜负乐曲接管
watch(
  () => state.value?.phase,
  (phase) => {
    if (!alive || phase === 'game_over') return
    setMusicTrack(phase === 'waiting' || !phase ? 'lobby' : 'battle')
  },
  { immediate: true },
)

watch(
  () => route.params.id,
  (newId, oldId) => {
    if (newId && newId !== oldId) {
      initGame()
    }
  },
)

onBeforeUnmount(() => {
  alive = false
  session += 1
  window.clearInterval(chatPollTimer)
  clearFly()
  cancelSpeech()
  setMusicTrack(null)
  clearDriveTimer()
  window.clearTimeout(bustTimer)
  window.clearTimeout(sevenTimer)
  window.clearTimeout(freezeTimer)
  window.clearTimeout(skipTimer)
  window.clearTimeout(stayTimer)
  window.clearTimeout(shakeTimer)
  clearShieldFx()
  if (clockTimer) window.clearInterval(clockTimer)
  window.removeEventListener('keydown', onKeydown)
  if (mobilePortraitMq.removeEventListener) mobilePortraitMq.removeEventListener('change', onMobilePortraitChange)
  else if (mobilePortraitMq.removeListener) mobilePortraitMq.removeListener(onMobilePortraitChange)
  document.body.classList.remove('f7-portrait-game')
})
</script>

<template>
  <div class="game-view" :class="[tableThemeCls, { 'is-ready': isActiveGame, 'is-waiting': isWaiting }]" @pointerdown="maybeResumeAuto()">
    <div class="game-bg" aria-hidden="true">
      <div class="gb-glow gb1"></div>
      <div class="gb-glow gb2"></div>
      <div class="gb-pattern"></div>
      <div class="gb-suit gs1">♠</div>
      <div class="gb-suit gs2">♥</div>
      <div class="gb-suit gs3">♣</div>
      <div class="gb-suit gs4">♦</div>
      <!-- 牌桌背景主题的环境特效（花瓣 / 萤火 / 气泡 / 流光 / 星点 / 金烬） -->
      <div class="gb-fx">
        <i v-for="n in 14" :key="n" :style="{ '--i': n }"></i>
      </div>
      <!-- 四神兽 / 星穹神殿主题的徽记与法阵 -->
      <div class="gb-emblem">
        <span class="ge-ring"></span>
        <span class="ge-const">✦</span>
        <span class="ge-beast b1">青龙</span>
        <span class="ge-beast b2">白虎</span>
        <span class="ge-beast b3">朱雀</span>
        <span class="ge-beast b4">玄武</span>
      </div>
    </div>

    <!-- 顶栏 -->
    <header v-if="state" class="game-topbar" :class="{ 'is-active-game': isActiveGame }">
      <div class="gt-left">
        <button class="icon-btn" type="button" aria-label="关闭牌桌" title="离开牌桌" @click="requestLeave">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6l12 12M18 6 6 18" /></svg>
        </button>
        <RouterLink to="/" class="gt-brand" aria-label="Flip Seven 首页">
          <span class="gt-mark">F<span>7</span></span>
          <span class="gt-name">FLIP SEVEN<small>{{ modeLabel }}</small></span>
        </RouterLink>
      </div>

      <div v-if="isActiveGame" class="gt-center">
        <span class="gt-pill">第 <b>{{ state.round_no }}</b> 轮</span>
        <span class="gt-pill">牌堆 <b>{{ state.deck_count }}</b></span>
        <span v-if="isOnline && state.join_code" class="gt-pill gt-room">
          房间 <b>{{ state.join_code }}</b>
          <button type="button" title="复制房间码" @click="copyCode">{{ codeCopied ? '已复制' : '复制' }}</button>
        </span>
        <span v-if="waitingCountdown" class="gt-pill gt-timer" :class="{ urgent: turnSecondsLeft <= 3 }">
          ⏱ {{ waitingCountdownName }} <b>{{ turnSecondsLeft }}s</b>
        </span>
      </div>
      <div v-else-if="isWaiting" class="gt-center">
        <span class="gt-pill">等待入座 <b>{{ humanCount }}/{{ state.max_players }}</b></span>
        <span v-if="roomAiCount" class="gt-pill">AI 补位 <b>{{ roomAiCount }}</b></span>
      </div>

      <div class="gt-right">
        <div v-if="store.user" class="gt-beans" title="我的豆子">
          <span>🫘</span><b>{{ store.user.beans }}</b>
        </div>
        <button
          v-if="isOnline"
          class="icon-btn gt-chat-btn"
          type="button"
          :aria-label="gameChatOpen ? '关闭聊天' : '打开聊天'"
          title="牌桌聊天"
          @click="gameChatOpen = !gameChatOpen; playSound('click')"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5c-1 0-2-.2-2.9-.5L4 20l1.4-4.1A7.5 7.5 0 1 1 20 11.5Z" /><path d="M8.5 11.5h7M8.5 8.5h4" /></svg>
          <i v-if="store.unreadChat?.games?.[gameId]" class="gt-chat-badge">{{ store.unreadChat.games[gameId] }}</i>
        </button>
        <button class="icon-btn gt-rules-btn" type="button" aria-label="玩法规则" title="玩法规则" @click="store.rulesOpen = true; playSound('click')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z" /><path d="M4 5.5v16M8 7.5h8M8 11h6" /></svg>
        </button>
        <button class="icon-btn gt-sound-btn" type="button" :aria-label="store.soundOn ? '关闭音效' : '开启音效'" :title="store.soundOn ? '音效：开' : '音效：关'" @click="toggleSound">
          <svg v-if="store.soundOn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5v5h3.5L12 18V6L7.5 9.5z" fill="currentColor" /><path d="M15.5 9a4.2 4.2 0 0 1 0 6M18.2 6.5a8 8 0 0 1 0 11" /></svg>
          <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5v5h3.5L12 18V6L7.5 9.5z" fill="currentColor" /><path d="m16 9.5 5 5m0-5-5 5" /></svg>
        </button>
        <button class="btn btn-sm btn-ghost gt-leave" type="button" @click="requestLeave">退出</button>
      </div>
    </header>

    <!-- 加载中 -->
    <div v-if="loading" class="game-center-state">
      <div class="loader-cards">
        <span class="lc-card lc1"></span><span class="lc-card lc2"></span><span class="lc-card lc3"></span>
      </div>
      <h2>正在摆好牌桌…</h2>
      <p>洗牌、发牌、给每位玩家倒好运气。</p>
    </div>

    <!-- 加载失败 -->
    <div v-else-if="loadError" class="game-center-state error-state">
      <div class="err-icon">🃏</div>
      <h2>这张牌桌暂时进不去</h2>
      <p>{{ loadError }}</p>
      <div class="err-actions">
        <button class="btn btn-primary" type="button" @click="initGame">重新加载</button>
        <button class="btn btn-ghost" type="button" @click="leaveGame">返回牌桌大厅</button>
      </div>
    </div>

    <!-- 在线等待房间 -->
    <main v-else-if="isWaiting && state" class="waiting-main">
      <section class="waiting-card">
        <span class="w-kicker">PRIVATE TABLE · 真人房</span>
        <h1>等朋友入座</h1>
        <p class="w-sub">把房间码发给朋友，默认 {{ state.max_players }} 人桌；空位可随时设为 AI，凑够 2 席就能开局。</p>

        <button class="room-code-box" type="button" title="点击复制房间码" @click="copyCode">
          <span class="rc-chars">
            <span v-for="(ch, i) in state.join_code" :key="i" class="rc-char">{{ ch }}</span>
          </span>
          <span class="rc-copy">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="8" width="11" height="12" rx="2" /><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h2" /></svg>
            {{ codeCopied ? '已复制！' : '点击复制房间码' }}
          </span>
        </button>

        <div class="w-invite-bar">
          <button class="btn btn-sm btn-cyan w-invite-btn" type="button" @click="toggleInvitePanel">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="8" r="3.2" /><path d="M3 19c.5-3.2 2.8-5 6-5s5.5 1.8 6 5M16 5.5a3 3 0 0 1 0 5.6M17.5 14.5c2 .5 3.2 2 3.5 4.5" /></svg>
            {{ inviteOpen ? '收起好友列表' : viewer?.is_host ? '邀请好友入座' : '查看好友列表' }}
          </button>
        </div>

        <Transition name="fade">
          <div v-if="inviteOpen" class="w-invite-panel">
            <div class="wip-head">
              <b>好友列表</b>
              <small>{{ viewer?.is_host ? '在线好友接受邀请后自动入座' : '在线与离线好友' }}</small>
            </div>
            <div v-if="inviteLoading" class="wip-empty"><i class="spinner"></i>正在读取好友…</div>
            <div v-else-if="!inviteList.length" class="wip-empty">还没有好友，点右下角「好友」图标按 ID 添加吧</div>
            <div v-else class="wip-list">
              <div v-for="f in inviteList" :key="f.id" class="wip-row" :class="{ offline: !f.online }">
                <span class="wip-avatar">
                  <img v-if="avatarInfo(f.avatar, f.nickname).kind === 'image'" :src="avatarInfo(f.avatar, f.nickname).src" :alt="f.nickname" />
                  <template v-else>{{ avatarInfo(f.avatar, f.nickname).text }}</template>
                  <i class="wip-dot" :class="{ on: f.online }"></i>
                </span>
                <div class="wip-info">
                  <div class="wip-name-row">
                    <b>{{ f.nickname }}</b>
                    <span class="wip-status" :class="{ on: f.online }">{{ f.online ? '在线' : '离线' }}</span>
                    <RankBadge :rank="f.rank" :size="20" />
                  </div>
                  <small>{{ f.signature || '还没有个性签名' }}</small>
                </div>
                <button
                  v-if="viewer?.is_host"
                  class="wip-btn"
                  type="button"
                  :disabled="!f.online || !!inviteBusy || invitedIds.includes(f.id) || state.players.some((p) => p.user_id === f.id)"
                  @click="inviteFriend(f)"
                >
                  {{ invitedIds.includes(f.id) ? '已邀请' : state.players.some((p) => p.user_id === f.id) ? '已入座' : '邀请' }}
                </button>
              </div>
            </div>
          </div>
        </Transition>

        <div v-if="viewer?.is_host" class="w-ai-bar">
          <span class="w-ai-label">🤖 空位补 AI</span>
          <div class="w-ai-seg" role="group" aria-label="空位 AI 数量">
            <button
              v-for="n in 4"
              :key="n - 1"
              type="button"
              :class="{ active: roomAiCount === n - 1 }"
              :disabled="aiBusy || n - 1 > maxAiCount"
              @click="setAiSeats(n - 1)"
            >{{ n - 1 }} 个</button>
          </div>
          <small>真人入座后 AI 会自动让位</small>
        </div>
        <div v-if="viewer?.is_host && roomAiCount > 0" class="w-ai-bar w-ai-diff">
          <span class="w-ai-label">🎚 AI 难度</span>
          <div class="w-ai-seg" role="group" aria-label="AI 难度">
            <button
              v-for="d in AI_DIFFICULTIES"
              :key="d.id"
              type="button"
              :class="{ active: roomAiDifficulty === d.id }"
              :disabled="aiBusy"
              @click="setAiDifficulty(d.id)"
            >{{ d.icon }} {{ d.name }}</button>
          </div>
          <small>调整后立即生效，开局时应用到全部 AI</small>
        </div>

        <div class="w-seats" :style="{ '--seat-count': state.max_players }">
          <div
            v-for="n in state.max_players"
            :key="n"
            class="w-seat"
            :class="{
              empty: !state.players[n - 1],
              ai: state.players[n - 1] && state.players[n - 1].is_ai,
              me: state.players[n - 1] && state.players[n - 1].user_id === store.user?.id,
              host: state.players[n - 1] && state.players[n - 1].user_id === state.host_user_id,
            }"
          >
            <template v-if="state.players[n - 1]">
              <PlayerAvatar
                :avatar="state.players[n - 1].avatar"
                :name="state.players[n - 1].name"
                :seat="state.players[n - 1].seat"
                :is-ai="state.players[n - 1].is_ai"
                size="sm"
              />
              <b :title="state.players[n - 1].name">{{ state.players[n - 1].name }}</b>
              <small v-if="state.players[n - 1].is_ai">
                AI 对手 · {{ aiDifficultyMeta(state.players[n - 1].difficulty).name }}
                <button
                  v-if="viewer?.is_host"
                  class="w-seat-toggle"
                  type="button"
                  :disabled="aiBusy"
                  title="移除该 AI 席位"
                  @click="setAiSeats(roomAiCount - 1)"
                >移除</button>
              </small>
              <small v-else>
                {{ state.players[n - 1].user_id === state.host_user_id ? '房主' : '已入座' }}
                <template v-if="state.players[n - 1].user_id === store.user?.id"> · 你</template>
              </small>
            </template>
            <template v-else>
              <span class="w-empty-plus">+</span>
              <b>等待加入</b>
              <small>席位 {{ n }}</small>
              <button
                v-if="viewer?.is_host"
                class="w-seat-toggle"
                type="button"
                :disabled="aiBusy || roomAiCount >= maxAiCount"
                title="把这个席位设为 AI"
                @click="setAiSeats(roomAiCount + 1)"
              >设为 AI</button>
            </template>
          </div>
        </div>

        <div class="w-actions">
          <button
            v-if="viewer?.is_host"
            class="btn btn-lg btn-primary w-start-btn"
            type="button"
            :disabled="startBusy || state.players.length < 2"
            @click="startRoom"
          >
            <span>{{ startBusy ? '正在洗牌…' : state.players.length < 2 ? '至少 2 人才能开局' : '开始发牌' }}</span>
            <svg v-if="!startBusy && state.players.length >= 2" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
          </button>
          <div v-else class="w-wait-host">
            <i class="spinner"></i>
            <span>等待房主 <b>{{ state.host_name || '房主' }}</b> 开始游戏…</span>
          </div>
          <div class="w-secondary-actions">
            <button
              v-if="viewer?.is_host"
              class="btn btn-ghost w-dismiss-btn"
              :class="{ armed: dismissArmed }"
              type="button"
              :disabled="dismissBusy"
              @click="doDismissRoom"
            >{{ dismissBusy ? '正在解散…' : dismissArmed ? '再次点击确认解散' : '解散房间' }}</button>
            <button class="btn btn-ghost w-leave-btn" type="button" @click="leaveGame">先离开一下</button>
          </div>
        </div>

        <p class="w-tip">💡 朋友只需打开首页 → 开始游戏 → 与真人对战 → 输入上方房间码即可入座</p>
      </section>
    </main>

    <!-- 牌桌主界面 -->
    <div v-else-if="isActiveGame && state" class="game-stage-shell">
      <!-- 竖屏移动端：卡片式牌桌（对手人物卡 + 中央绿台面 + 自己人物卡/操作面板） -->
      <MobileGameTable
        v-if="isMobilePortrait"
        :state="state"
        :my-idx="myIdx"
        :piles-by-seat="pilesBySeat"
        :figures="stageFigures"
        :hidden-by-seat="hiddenBySeat"
        :speeches-by-seat="speechesBySeat"
        :round-just-ended="roundJustEnded"
        :is-my-turn="isMyTurn"
        :can-hit="canHit"
        :can-stay="canStay"
        :calc-active="calcActive"
        :risk-pct="riskPct"
        :risk-level="riskLevel"
        :risk-label-text="riskLabelText"
        :timer-enabled="timerEnabled"
        :is-my-countdown="isMyCountdown"
        :waiting-countdown="waitingCountdown"
        :waiting-countdown-name="waitingCountdownName"
        :turn-seconds-left="turnSecondsLeft"
        :timer-progress="timerProgress"
        :my-auto-controlled="myAutoControlled"
        :auto-streak="myAutoStreak"
        :auto-forfeited="myAutoForfeited"
        :auto-streak-limit="AUTO_STREAK_LIMIT"
        :my-status-hint="myStatusHint"
        :turn-status-text="turnStatusText"
        :feed="feed"
        :dealer-name="playerName(state.dealer_idx)"
        @hit="doHit"
        @stay="doStay"
        @resume-auto="maybeResumeAuto(true)"
        @open-discard="discardOpen = true"
        @go-bag="router.push('/bag')"
      />

      <div v-else class="table-stage" :class="[`players-${playerCount}`, { 'is-shaking': fx.shake }]">
        <!-- 2 人：对家在正上方，角色+名牌与本人座位同款放在左侧，手牌与轮次牌堆横向排布 -->
        <template v-if="playerCount === 2">
          <div v-if="duelOpp" class="mj-slot mj-slot-duel">
            <MahjongSeat
              class="mj-duel"
              :player="duelOpp"
              :viewer-idx="myIdx"
              orientation="bottom"
              :fig="figureByPos.top"
              :figure-size="104"
              :piles="pilesBySeat[duelOpp.seat] || []"
              :hidden-cards="hiddenCardsFor(duelOpp.seat)"
              :speech="activeSpeech(duelOpp)"
              :hide-hand="roundJustEnded"
            />
          </div>
        </template>

        <!-- 3 人：左右两位对手沿用四人场的左右座位样式（角色+名牌、斜放手牌、轮次牌堆），中间为牌桌 -->
        <template v-else-if="playerCount === 3">
          <div v-if="topOpp" class="mj-slot mj-slot-left">
            <MahjongSeat
              :player="topOpp"
              :viewer-idx="myIdx"
              orientation="left"
              :fig="figureByPos.left"
              :piles="pilesBySeat[topOpp.seat] || []"
              :hidden-cards="hiddenCardsFor(topOpp.seat)"
              :speech="activeSpeech(topOpp)"
              :hide-hand="roundJustEnded"
            />
          </div>
          <div v-if="rightOpp" class="mj-slot mj-slot-right">
            <MahjongSeat
              :player="rightOpp"
              :viewer-idx="myIdx"
              orientation="right"
              :fig="figureByPos.right"
              :piles="pilesBySeat[rightOpp.seat] || []"
              :hidden-cards="hiddenCardsFor(rightOpp.seat)"
              :speech="activeSpeech(rightOpp)"
              :hide-hand="roundJustEnded"
            />
          </div>
        </template>

        <!-- 4 人：麻将式牌桌。上下家手牌横放，左右家手牌斜放；轮次牌堆成摞；规则牌在各自视角右侧；头像位放角色小人 -->
        <template v-else>
          <div v-if="topOpp" class="mj-slot mj-slot-top">
            <MahjongSeat
              :player="topOpp"
              :viewer-idx="myIdx"
              orientation="top"
              :fig="figureByPos.top"
              :piles="pilesBySeat[topOpp.seat] || []"
              :hidden-cards="hiddenCardsFor(topOpp.seat)"
              :speech="activeSpeech(topOpp)"
              :hide-hand="roundJustEnded"
            />
          </div>
          <div v-if="leftOpp" class="mj-slot mj-slot-left">
            <MahjongSeat
              :player="leftOpp"
              :viewer-idx="myIdx"
              orientation="left"
              :fig="figureByPos.left"
              :piles="pilesBySeat[leftOpp.seat] || []"
              :hidden-cards="hiddenCardsFor(leftOpp.seat)"
              :speech="activeSpeech(leftOpp)"
              :hide-hand="roundJustEnded"
            />
          </div>
          <div v-if="rightOpp" class="mj-slot mj-slot-right">
            <MahjongSeat
              :player="rightOpp"
              :viewer-idx="myIdx"
              orientation="right"
              :fig="figureByPos.right"
              :piles="pilesBySeat[rightOpp.seat] || []"
              :hidden-cards="hiddenCardsFor(rightOpp.seat)"
              :speech="activeSpeech(rightOpp)"
              :hide-hand="roundJustEnded"
            />
          </div>
        </template>

        <!-- 中央牌桌 -->
        <div class="slot slot-center">
          <div class="center-table">
            <div class="felt">
              <div class="felt-head">
                <span class="felt-round">ROUND {{ String(state.round_no).padStart(2, '0') }}</span>
                <span class="felt-dealer">发牌员 · {{ playerName(state.dealer_idx) }}</span>
              </div>

              <div class="felt-main">
                <div class="deck-zone">
                  <div ref="deckEl" class="deck-stack" :class="{ empty: state.deck_count === 0 }">
                    <template v-if="state.deck_count > 0">
                      <span v-if="state.deck_count > 1" class="deck-under u3"></span>
                      <span v-if="state.deck_count > 2" class="deck-under u2"></span>
                      <span v-if="state.deck_count > 3" class="deck-under u1"></span>
                      <FlipCard back size="var(--deck-cw, 66px)" class="deck-top" />
                      <span class="deck-count">{{ state.deck_count }}</span>
                    </template>
                    <template v-else>
                      <span class="deck-ghost"><i></i><small>EMPTY</small></span>
                      <span class="deck-count">0</span>
                    </template>
                  </div>
                  <span class="zone-label">牌堆 <b>{{ state.deck_count }}</b> / 94</span>
                </div>

                <div class="felt-divider" aria-hidden="true"></div>

                <div class="discard-zone">
                  <DiscardStacks :rounds="state.discard_rounds" :size="40" @open="discardOpen = true" />
                  <span class="zone-label subtle">弃牌区 · 点击牌堆查看全部</span>
                </div>
              </div>

              <div class="felt-status">
                <div class="status-primary" :class="{ active: isMyTurn, waiting: !isMyTurn }">
                  <span class="sp-dot"></span>
                  <span>{{ turnStatusText }}</span>
                </div>
                <div class="status-feed" :key="feed" :title="feed">{{ feed || '牌局开始，祝你好运！' }}</div>
              </div>
            </div>
          </div>
        </div>

        <!-- 自己：所有人数统一使用麻将式牌桌底部布局（角色+名牌在左，牌堆、手牌、规则牌、操作面板） -->
        <div class="mj-slot mj-slot-me">
          <MahjongSeat
            :player="myPlayer"
            :viewer-idx="myIdx"
            orientation="bottom"
            :fig="figureByPos.me"
            :piles="pilesBySeat[myPlayer.seat] || []"
            :hidden-cards="hiddenCardsFor(myPlayer.seat)"
            :speech="activeSpeech(myPlayer)"
            :hide-hand="roundJustEnded"
          >
            <template #controls>
              <div class="controls-card" :class="{ 'my-turn': isMyTurn, 'is-auto': myAutoControlled }">
                <div v-if="myAutoControlled" class="auto-banner" :class="{ forfaited: myAutoForfeited }">
                  <span v-if="myAutoForfeited">🤖 托管中 · 连续托管已超 {{ AUTO_STREAK_LIMIT }} 次，本局无奖励 · 点击牌桌接管</span>
                  <span v-else>🤖 托管中 · 每轮发牌后自动停牌（连续 {{ myAutoStreak }}/{{ AUTO_STREAK_LIMIT }}）· 点击牌桌接管</span>
                  <button type="button" @click.stop="maybeResumeAuto(true)">我来操作</button>
                </div>
                <div v-if="timerEnabled && (isMyCountdown || isMyTurn)" class="turn-timer" :class="{ urgent: turnSecondsLeft <= 3 }">
                  <span class="tt-label">⏱ {{ isMyCountdown ? `${turnSecondsLeft} 秒内未操作将由机器人托管` : '轮到你了，准备操作…' }}</span>
                  <span class="tt-bar"><i :style="{ width: `${timerProgress}%` }"></i></span>
                </div>
                <div class="ctrl-top">
                  <div class="ctrl-potential">
                    <span>{{ isMyTurn ? '现在停牌可锁定' : '本轮当前' }}</span>
                    <b>+{{ myPlayer?.round_score ?? 0 }}</b>
                  </div>
                  <div v-if="calcActive" class="ctrl-risk">
                    <div class="risk-head">
                      <span>{{ riskLabelText }}</span>
                      <b :class="`lvl-${riskLevel}`">{{ riskPct }}%</b>
                    </div>
                    <div class="risk-bar">
                      <i :class="`lvl-${riskLevel}`" :style="{ width: `${riskPct}%` }"></i>
                    </div>
                  </div>
                  <button v-else class="calc-lock-btn" type="button" title="前往背包使用概率计算器道具" @click.stop="router.push('/bag')">
                    🔒 概率计算器
                  </button>
                </div>

                <div class="ctrl-buttons">
                  <button class="act-btn hit-btn" type="button" :disabled="!canHit" title="抽一张牌（快捷键 H）" @click="doHit">
                    <span class="ab-icon">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="3" width="12" height="16" rx="2.2" transform="rotate(8 10 11)" /><path d="M16 6.5 19 7a2 2 0 0 1 1.6 2.3L18.5 20" opacity=".65" /></svg>
                    </span>
                    <span class="ab-text"><b>抽牌</b><small>{{ myPlayer?.has_sc ? '有护盾，放心翻' : 'HIT · H' }}</small></span>
                  </button>
                  <button class="act-btn stay-btn" type="button" :disabled="!canStay" title="锁定本轮分数（快捷键 S）" @click="doStay">
                    <span class="ab-text"><b>停牌</b><small>STAY · S</small></span>
                    <span class="ab-icon">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.8 5.2 5.5v5.1c0 4.2 2.7 7.2 6.8 9.5 4.1-2.3 6.8-5.3 6.8-9.5V5.5z" fill="currentColor" fill-opacity=".2" /><path d="m8.8 11.7 2.3 2.3 4.2-4.5" /></svg>
                    </span>
                  </button>
                </div>

                <p v-if="!isMyTurn" class="ctrl-hint">
                  <i class="hint-dot"></i>{{ myStatusHint }}
                </p>
              </div>
            </template>
          </MahjongSeat>
        </div>
      </div>
    </div>

    <!-- 行动卡选目标 -->
    <div v-if="pendingTargetForMe && isMyCountdown" class="target-timer" :class="{ urgent: turnSecondsLeft <= 3 }">
      ⏱ {{ turnSecondsLeft }} 秒内未选择目标，将由机器人代为选择并托管
    </div>
    <ActionTargetPrompt
      v-if="state && pendingTargetForMe"
      :awaiting="pendingTarget"
      :state="state"
      :viewer-idx="myIdx"
      :busy="targetBusy || dealAnimating"
      @select="doTarget"
    />

    <!-- 本轮结算 -->
    <RoundOverModal
      v-if="state && state.phase !== 'waiting'"
      :open="state.phase === 'round_over' && !settleFxHold"
      :state="state"
      :viewer-idx="myIdx"
      :busy="roundBusy"
      @next="doNextRound"
      @open-discard="discardOpen = true"
    />

    <!-- 终局结算 -->
    <GameOverModal
      v-if="state && state.phase === 'game_over'"
      :open="state.phase === 'game_over' && !settleFxHold"
      :state="state"
      :viewer-idx="myIdx"
      :viewer="viewer"
      :busy="rematchBusy"
      @rematch="doRematch"
      @home="goHome"
    />

    <!-- 人机对战离开选项 -->
    <Transition name="fade">
      <div v-if="leaveModalOpen" class="leave-mask" @click.self="leaveModalOpen = false">
        <div class="leave-dialog" role="dialog" aria-modal="true" aria-label="离开对局">
          <div class="ld-head">
            <span class="ld-icon">🚪</span>
            <h2>要怎么离开这局？</h2>
            <p>人机对战可以暂离保留进度，也可以直接结束本场对局。</p>
          </div>
          <div class="ld-options">
            <button class="ld-option pause" type="button" :disabled="!!leaveBusy" @click="doPauseGame">
              <span class="ldo-icon">⏸</span>
              <span class="ldo-body">
                <b>{{ leaveBusy === 'pause' ? '正在保存…' : '暂离一下' }}</b>
                <small>保留当前牌局与进度，稍后可从首页「继续上局」回到这张牌桌</small>
              </span>
              <span class="ldo-arrow">→</span>
            </button>
            <button class="ld-option quit" :class="{ armed: quitArmed }" type="button" :disabled="!!leaveBusy" @click="doQuitGame">
              <span class="ldo-icon">🚫</span>
              <span class="ldo-body">
                <b>{{ leaveBusy === 'quit' ? '正在结束…' : quitArmed ? '再次点击确认退出' : '退出游戏' }}</b>
                <small>直接结束本场对局，不再保留进度（人机局不影响豆子和段位）</small>
              </span>
              <span class="ldo-arrow">→</span>
            </button>
          </div>
          <button class="btn btn-ghost ld-cancel" type="button" :disabled="!!leaveBusy" @click="leaveModalOpen = false">继续打牌</button>
        </div>
      </div>
    </Transition>

    <!-- 弃牌区展开 -->
    <DiscardModal :open="discardOpen" :rounds="state?.discard_rounds || []" @close="discardOpen = false" />

    <!-- 爆牌特效 -->
    <div v-if="fx.bust" :key="fx.bust.key" class="fx-layer bust-layer" aria-hidden="true">
      <div class="fx-wrap">
        <span class="bust-rays"></span>
        <span class="bust-burst"></span>
        <div class="bust-copy">
          <span class="bust-word">BUST!</span>
          <span class="bust-sub">💥 {{ playerName(fx.bust.idx) }} 爆牌出局 · 本轮清零</span>
        </div>
        <span v-for="s in sparks" :key="s.i" class="fx-spark" :style="s.style"></span>
      </div>
    </div>

    <!-- 自己被冻结特效（只跳过下一次行动，不会出局） -->
    <div v-if="fx.freeze && freezeInfo" :key="fx.freeze.key" class="fx-layer freeze-layer" aria-hidden="true">
      <div class="fx-wrap freeze-wrap">
        <span class="freeze-rays"></span>
        <div class="freeze-copy">
          <span class="freeze-kicker">FROZEN</span>
          <span class="freeze-word">FREEZE!</span>
          <span class="freeze-sub">❄ 你被 {{ freezeInfo.ownerName }} 冻结了 · 下一次行动跳过（本次不能抽牌）</span>
          <span class="freeze-tip">只跳过 1 次，不会出局；牌和分数都保留，下一次轮到你即可正常抽牌</span>
        </div>
      </div>
    </div>

    <!-- 冻结生效：某位玩家本次行动被跳过 -->
    <div v-if="fx.skip && skipInfo" :key="fx.skip.key" class="fx-layer skip-layer" aria-hidden="true">
      <div class="fx-wrap skip-wrap">
        <span class="skip-rays"></span>
        <div class="skip-copy">
          <span class="skip-kicker">FROZEN · SKIP TURN</span>
          <span class="skip-word">跳过!</span>
          <span class="skip-sub">❄ {{ skipInfo.name }} 被冻结，本次行动跳过（不能抽牌）</span>
          <span class="skip-tip">{{ skipInfo.isMe ? '只跳过这一次，下一次轮到你就能正常抽牌或停牌' : '只跳过这一次，下一次轮到他/她仍可正常行动' }}</span>
        </div>
      </div>
    </div>

    <!-- 停牌特效：对手选择停牌也能一眼看到 -->
    <div v-if="fx.stay && stayInfo" :key="fx.stay.key" class="fx-layer stay-layer" aria-hidden="true">
      <div class="fx-wrap stay-wrap">
        <span class="stay-rays"></span>
        <div class="stay-copy">
          <span class="stay-kicker">STAND · LOCKED IN</span>
          <span class="stay-word">停牌!</span>
          <span class="stay-sub">🛑 {{ stayInfo.name }} 选择停牌 · 锁定本轮 {{ stayInfo.score }} 分</span>
          <span class="stay-tip">{{ stayInfo.isMe ? '本轮不再翻牌，等待其他玩家完成本轮' : `${stayInfo.name} 本轮不再翻牌，分数已保留` }}</span>
        </div>
      </div>
    </div>

    <!-- 七连翻特效 -->
    <div v-if="fx.seven" :key="fx.seven.key" class="fx-layer seven-layer" aria-hidden="true">
      <div class="fx-wrap">
        <span class="seven-glow"></span>
        <span class="seven-rays"></span>
        <div class="seven-copy">
          <span class="seven-kicker">★ FLIP SEVEN ★</span>
          <span class="seven-word">七连翻！</span>
          <span class="seven-sub">{{ playerName(fx.seven.idx) }} 集齐七张不同数字 · 额外 +15 分</span>
        </div>
        <span v-for="s in sparks" :key="s.i" class="fx-spark gold" :style="s.style"></span>
      </div>
    </div>

    <!-- 抽牌飞入动画：牌堆 → 屏幕中央放大停留 → 缩入手牌 -->
    <Teleport to="body">
      <div v-if="drawFly" class="draw-fly-layer" aria-hidden="true">
        <FlipCard
          :key="drawFly.id"
          :card="drawFly.code"
          :size="76"
          class="draw-fly-card"
          :style="drawFly.style"
        />
      </div>
    </Teleport>

    <!-- 牌桌聊天 -->
    <Teleport to="body">
      <div v-if="gameChatOpen && isOnline" class="game-chat-float">
        <ChatPanel
          scope="game"
          :room-key="gameId"
          title="牌桌聊天"
          :subtitle="`房间 ${state?.join_code || ''} · 实时消息`"
          @close="gameChatOpen = false"
        />
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.game-view {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  min-height: 100dvh;
  color: var(--cream);
  background: #070a1c;
  isolation: isolate;
}

.game-bg {
  position: fixed;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  background:
    radial-gradient(ellipse 85% 62% at 50% 44%, #14384a 0%, #0d1c3d 42%, #080b22 100%);
  overflow: hidden;
}

.gb-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(110px);
  opacity: 0.5;
  animation: glowBreath 10s ease-in-out infinite;
}

.gb1 {
  width: 46vw;
  height: 46vw;
  left: -14vw;
  top: 10vh;
  background: radial-gradient(circle, rgba(255, 77, 94, 0.42), transparent 68%);
}

.gb2 {
  width: 48vw;
  height: 48vw;
  right: -16vw;
  top: -8vw;
  background: radial-gradient(circle, rgba(31, 200, 169, 0.46), transparent 68%);
  animation-duration: 12s;
  animation-delay: -4s;
}

.gb-pattern {
  position: absolute;
  inset: 0;
  background-image:
    radial-gradient(rgba(255, 255, 255, 0.085) 1px, transparent 1.4px);
  background-size: 24px 24px;
  mask-image: radial-gradient(ellipse 80% 75% at 50% 46%, black 10%, transparent 80%);
  -webkit-mask-image: radial-gradient(ellipse 80% 75% at 50% 46%, black 10%, transparent 80%);
  opacity: 0.55;
  animation: patternDrift 30s linear infinite;
}

@keyframes patternDrift {
  to {
    background-position: 24px 24px;
  }
}

.gb-suit {
  position: absolute;
  font-size: clamp(90px, 12vw, 190px);
  line-height: 1;
  color: rgba(255, 255, 255, 0.032);
  animation: suitFloat 10s ease-in-out infinite;
}

@keyframes suitFloat {
  0%,
  100% {
    translate: 0 0;
  }
  50% {
    translate: 0 -20px;
  }
}

.gs1 {
  left: 2%;
  bottom: 4%;
  transform: rotate(-16deg);
}

.gs2 {
  right: 3%;
  bottom: 8%;
  color: rgba(255, 77, 94, 0.055);
  transform: rotate(12deg);
}

.gs3 {
  left: 6%;
  top: 10%;
  transform: rotate(9deg);
}

.gs4 {
  right: 7%;
  top: 12%;
  color: rgba(255, 212, 71, 0.045);
  transform: rotate(-8deg);
}

/* ---------------------------------------------------------------- 顶栏 */
.game-topbar {
  position: relative;
  z-index: 100;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  height: 58px;
  padding: 0 clamp(12px, 2.2vw, 28px);
  background: rgba(7, 10, 28, 0.72);
  border-bottom: 1px solid rgba(255, 255, 255, 0.09);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
}

.gt-left,
.gt-right {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}

.gt-chat-btn { position: relative; }
.gt-chat-badge {
  position: absolute;
  top: -4px;
  right: -4px;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 99px;
  background: #ff4d6d;
  color: #fff;
  font-style: normal;
  font-size: 10px;
  font-weight: 800;
  line-height: 16px;
  text-align: center;
}

.game-chat-float {
  position: fixed;
  right: calc(clamp(14px, 2.5vw, 28px) + env(safe-area-inset-right, 0px));
  top: calc(78px + env(safe-area-inset-top, 0px));
  z-index: 300;
  pointer-events: auto;
}

.gt-brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}

.gt-mark {
  display: inline-flex;
  align-items: baseline;
  justify-content: center;
  width: 36px;
  height: 36px;
  padding-top: 7px;
  border-radius: 10px;
  background: linear-gradient(160deg, #ff6a5e, #e0314b 60%, #b02145);
  border: 2px solid #17112d;
  box-shadow: 0 3px 0 #17112d;
  color: #ffe8c2;
  font-family: var(--font-heavy);
  font-size: 19px;
  line-height: 1;
  transform: rotate(-3deg);
  flex-shrink: 0;
}

.gt-mark span {
  color: var(--gold);
  margin-left: 1px;
}

.gt-name {
  display: flex;
  flex-direction: column;
  font-family: var(--font-display);
  font-size: 18px;
  line-height: 1.1;
  letter-spacing: 0.04em;
  color: var(--cream);
  white-space: nowrap;
}

.gt-name small {
  margin-top: 3px;
  font-family: var(--font-body);
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.03em;
  color: var(--muted);
}

.gt-center {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.gt-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 34px;
  padding: 0 13px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.055);
  border: 1px solid rgba(255, 255, 255, 0.11);
  color: var(--muted);
  font-size: 16px;
  font-weight: 600;
  white-space: nowrap;
}

.gt-pill b {
  color: var(--cream);
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.gt-room {
  border-color: rgba(255, 212, 71, 0.32);
  background: rgba(255, 212, 71, 0.08);
  color: #ffe6a0;
}

.gt-room b {
  font-family: var(--font-display);
  font-size: 14px;
  letter-spacing: 0.1em;
  color: var(--gold);
}

.gt-room button {
  margin-left: 4px;
  padding: 2px 8px;
  border-radius: 7px;
  background: rgba(255, 212, 71, 0.18);
  color: var(--gold);
  font-size: 15px;
  font-weight: 700;
}

.gt-room button:hover {
  background: var(--gold);
  color: var(--ink);
}

.gt-beans {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 34px;
  padding: 0 11px;
  border-radius: 99px;
  background: rgba(255, 212, 71, 0.1);
  border: 1px solid rgba(255, 212, 71, 0.32);
  color: var(--gold);
  font-weight: 800;
  font-size: 17px;
  font-variant-numeric: tabular-nums;
}

.gt-beans span {
  font-size: 17px;
}

.game-topbar .icon-btn {
  width: 36px;
  height: 36px;
  border-radius: 10px;
}

.gt-leave {
  padding: 6px 13px;
  font-size: 15px;
  border-radius: 10px;
}

/* ---------------------------------------------------------------- 加载 / 错误 */
.game-center-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 40px 20px;
  gap: 8px;
}

.loader-cards {
  position: relative;
  width: 90px;
  height: 90px;
  margin-bottom: 12px;
}

.lc-card {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 42px;
  height: 59px;
  margin: -29px 0 0 -21px;
  border-radius: 7px;
  border: 2.5px solid #17112d;
  background: linear-gradient(160deg, #ff6a5e, #c92a47);
  box-shadow: 0 5px 12px rgba(0, 0, 0, 0.35);
  animation: loaderFan 1.5s ease-in-out infinite;
}

.lc-card.lc1 {
  animation-delay: 0s;
}

.lc-card.lc2 {
  animation-delay: 0.18s;
  background: linear-gradient(160deg, #ffe46b, #ffb52e);
}

.lc-card.lc3 {
  animation-delay: 0.36s;
  background: linear-gradient(160deg, #7de7ff, #2cb7e6);
}

@keyframes loaderFan {
  0%,
  100% {
    transform: translateX(0) rotate(0deg);
  }
  35% {
    transform: translateX(-30px) rotate(-18deg);
  }
  70% {
    transform: translateX(30px) rotate(18deg);
  }
}

.game-center-state h2 {
  font-family: var(--font-cn);
  font-size: 31px;
  color: var(--cream);
  letter-spacing: 0.02em;
}

.game-center-state p {
  font-size: 17px;
  color: var(--muted);
}

.error-state .err-icon {
  font-size: 61px;
  margin-bottom: 6px;
}

.err-actions {
  display: flex;
  gap: 12px;
  margin-top: 16px;
  flex-wrap: wrap;
  justify-content: center;
}

/* ---------------------------------------------------------------- 等待房间 */
.waiting-main {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 26px 18px 42px;
  overflow-y: auto;
}

.waiting-card {
  width: min(100%, 780px);
  padding: 32px 34px 26px;
  text-align: center;
  border-radius: 30px;
  background:
    radial-gradient(85% 65% at 50% 0%, rgba(255, 77, 94, 0.2), transparent 60%),
    radial-gradient(65% 55% at 100% 100%, rgba(123, 92, 255, 0.2), transparent 65%),
    linear-gradient(180deg, #1a2454 0%, #0d1334 100%);
  border: 1.5px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 34px 80px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.1);
  animation: fadeUp 0.45s var(--ease-out) both;
}

.w-kicker {
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.15em;
  color: var(--gold);
}

.waiting-card h1 {
  margin-top: 12px;
  font-family: var(--font-cn);
  font-size: clamp(30px, 4.6vw, 44px);
  line-height: 1.15;
  color: var(--cream);
  letter-spacing: 0.03em;
  text-shadow: 0 4px 0 rgba(0, 0, 0, 0.25);
}

.w-sub {
  margin: 10px auto 0;
  max-width: 470px;
  font-size: 17px;
  line-height: 1.7;
  color: var(--muted);
}

.room-code-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  margin: 22px auto 0;
  padding: 14px 26px 11px;
  border-radius: 22px;
  background: rgba(6, 9, 26, 0.58);
  border: 1.5px dashed rgba(255, 212, 71, 0.5);
  color: var(--cream);
  transition: border-color 0.2s, transform 0.2s var(--ease-out), background 0.2s;
}

.room-code-box:hover {
  transform: translateY(-2px);
  border-color: var(--gold);
  background: rgba(255, 212, 71, 0.08);
}

.rc-chars {
  display: flex;
  gap: clamp(5px, 1.1vw, 10px);
}

.rc-char {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: clamp(38px, 6.2vw, 54px);
  height: clamp(48px, 7.6vw, 66px);
  border-radius: 12px;
  background: linear-gradient(180deg, #fff9ec, #ffe9c4);
  border: 2.5px solid #17112d;
  box-shadow: 0 5px 0 rgba(0, 0, 0, 0.32);
  color: #17112d;
  font-family: var(--font-heavy);
  font-size: clamp(25px, 4.2vw, 36px);
  line-height: 1;
  transform: rotate(-1.5deg);
  animation: rcBob 2.8s ease-in-out infinite;
}

@keyframes rcBob {
  0%,
  100% {
    translate: 0 0;
  }
  50% {
    translate: 0 -5px;
  }
}

.rc-char:nth-child(even) {
  transform: rotate(1.5deg) translateY(2px);
  color: #e0314b;
  animation-delay: -1.1s;
}

.rc-char:nth-child(3n) {
  animation-delay: -1.9s;
}

.rc-copy {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 14px;
  font-weight: 700;
  color: var(--gold);
  letter-spacing: 0.03em;
}

.rc-copy svg {
  width: 14px;
  height: 14px;
}

.w-invite-bar {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  flex-wrap: wrap;
  margin-top: 14px;
}

.w-invite-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.w-invite-btn svg { width: 17px; height: 17px; }

.w-invite-panel {
  margin: 12px auto 0;
  padding: 12px 14px;
  border-radius: 16px;
  background: rgba(9, 14, 38, 0.72);
  border: 1px solid rgba(105, 210, 255, 0.22);
  text-align: left;
}
.wip-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.wip-head b { font-size: 15px; color: #d8f2ff; }
.wip-head small { font-size: 12px; color: var(--muted-2); }
.wip-empty { padding: 14px 6px; text-align: center; font-size: 14px; color: var(--muted); }
.wip-list { display: flex; flex-direction: column; gap: 7px; max-height: 240px; overflow-y: auto; }
.wip-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 9px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.08);
}
.wip-row.offline { opacity: 0.62; }
.wip-avatar {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  flex-shrink: 0;
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 55%, #a44bff);
  font-size: 19px;
  font-weight: 800;
  overflow: visible;
}
.wip-avatar img { width: 100%; height: 100%; border-radius: 10px; object-fit: cover; }
.wip-dot {
  position: absolute;
  right: -2px;
  bottom: -2px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #6d768f;
  border: 2px solid #101638;
}
.wip-dot.on { background: #45e39b; box-shadow: 0 0 7px rgba(69, 227, 155, 0.65); }
.wip-info { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.wip-name-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.wip-name-row b { font-size: 14px; }
.wip-status {
  padding: 1px 6px;
  border-radius: 99px;
  font-size: 11px;
  font-weight: 800;
  color: #aab5d2;
  background: rgba(255, 255, 255, 0.08);
}
.wip-status.on { color: #8bf0ba; background: rgba(53, 208, 127, 0.16); }
.wip-info small {
  font-size: 12px;
  color: var(--muted-2);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.wip-btn {
  flex-shrink: 0;
  padding: 5px 12px;
  border-radius: 9px;
  font-size: 13px;
  font-weight: 800;
  color: #0c1838;
  background: linear-gradient(180deg, #8ceaff, #45c3ff);
  border: 1.5px solid rgba(255, 255, 255, 0.45);
}
.wip-btn:disabled { opacity: 0.38; cursor: not-allowed; filter: grayscale(0.5); }

.w-ai-bar {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px;
}

.w-ai-diff {
  margin-top: 8px;
}

.w-ai-label {
  font-size: 16px;
  font-weight: 800;
  color: #c7f0ff;
}

.w-ai-seg {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  border-radius: 13px;
  background: rgba(6, 9, 26, 0.6);
  border: 1px solid rgba(105, 210, 255, 0.28);
}

.w-ai-seg button {
  padding: 5px 13px;
  border-radius: 9px;
  color: var(--muted);
  font-size: 15px;
  font-weight: 700;
  transition: background 0.18s, color 0.18s;
}

.w-ai-seg button:hover:not(:disabled) {
  color: var(--cream);
}

.w-ai-seg button.active {
  background: linear-gradient(180deg, #7de7ff, #45c3ff);
  color: #0c1838;
  box-shadow: 0 2px 0 #1d6a9c;
}

.w-ai-seg button:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}

.w-ai-bar small {
  font-size: 14px;
  color: var(--muted-2);
}

.w-seats {
  display: grid;
  grid-template-columns: repeat(var(--seat-count, 4), minmax(0, 1fr));
  gap: 10px;
  margin-top: 22px;
}

.w-seat {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 13px 8px 11px;
  border-radius: 17px;
  background: rgba(255, 255, 255, 0.055);
  border: 1.5px solid rgba(255, 255, 255, 0.12);
  min-width: 0;
}

.w-seat.me {
  border-color: rgba(69, 214, 255, 0.5);
  background: rgba(69, 214, 255, 0.08);
}

.w-seat.host:not(.me) {
  border-color: rgba(255, 212, 71, 0.38);
}

.w-seat.empty {
  border-style: dashed;
  background: rgba(255, 255, 255, 0.025);
  opacity: 0.85;
}

.w-seat.ai {
  border-color: rgba(125, 231, 255, 0.45);
  background: rgba(69, 214, 255, 0.08);
}

.w-seat-toggle {
  margin-top: 4px;
  padding: 3px 9px;
  border-radius: 99px;
  font-size: 13px;
  font-weight: 800;
  color: #c7f0ff;
  background: rgba(69, 214, 255, 0.14);
  border: 1px solid rgba(125, 231, 255, 0.4);
  transition: background 0.16s, transform 0.16s;
}

.w-seat-toggle:hover:not(:disabled) {
  background: rgba(69, 214, 255, 0.28);
  transform: translateY(-1px);
}

.w-seat-toggle:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.w-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  overflow: hidden;
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 58%, #a44bff);
  border: 2px solid rgba(255, 255, 255, 0.32);
  color: #fff;
  font-family: var(--font-cn);
  font-size: 22px;
  line-height: 1;
}

.w-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.w-empty-plus {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  border: 1.5px dashed rgba(255, 255, 255, 0.28);
  color: var(--muted-2);
  font-size: 26px;
  line-height: 1;
}

.w-seat b {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 15px;
  color: var(--cream);
}

.w-seat.empty b {
  color: var(--muted-2);
  font-weight: 600;
}

.w-seat small {
  font-size: 14px;
  color: var(--muted-2);
}

.w-seat.host small {
  color: var(--gold);
}

.w-actions {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  margin-top: 22px;
}

.w-start-btn {
  min-width: 250px;
  padding: 15px 34px;
  font-size: 27px;
}

.w-start-btn svg {
  width: 22px;
  height: 22px;
}

.w-wait-host {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 12px 20px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
  font-size: 17px;
  color: #d3daf5;
}

.w-wait-host b {
  color: var(--gold);
}

.spinner {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 2.5px solid rgba(255, 255, 255, 0.18);
  border-top-color: var(--gold);
  animation: spinSlow 0.8s linear infinite;
}

.w-secondary-actions {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
}

.w-leave-btn {
  padding: 8px 18px;
  font-size: 15px;
  border-radius: 11px;
}

.w-dismiss-btn {
  padding: 8px 18px;
  font-size: 15px;
  border-radius: 11px;
  color: #ffb3ba;
  border-color: rgba(255, 77, 94, 0.38);
}

.w-dismiss-btn.armed {
  color: #fff;
  background: rgba(220, 38, 38, 0.88);
  border-color: #ff6b6b;
}

/* 人机对战离开弹窗 */
.leave-mask {
  position: fixed;
  inset: 0;
  z-index: 900;
  display: grid;
  place-items: center;
  padding: 18px;
  background: rgba(4, 7, 20, 0.72);
  backdrop-filter: blur(8px);
}

.leave-dialog {
  width: min(100%, 470px);
  padding: 24px;
  border-radius: 24px;
  background: linear-gradient(165deg, rgba(28, 39, 92, 0.98), rgba(11, 16, 40, 0.98));
  border: 1.5px solid rgba(255, 212, 71, 0.32);
  box-shadow: 0 28px 70px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.1);
  animation: ldPop 0.24s var(--ease-pop) both;
}

@keyframes ldPop {
  from { opacity: 0; transform: translateY(14px) scale(0.94); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}

.ld-head { text-align: center; margin-bottom: 18px; }
.ld-icon { font-size: 30px; line-height: 1; }
.ld-head h2 { margin: 8px 0 6px; font-size: 22px; color: #fff4cf; }
.ld-head p { margin: 0; font-size: 13px; color: var(--muted-2, #a8b4d8); line-height: 1.5; }

.ld-options { display: flex; flex-direction: column; gap: 10px; }

.ld-option {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 14px 16px;
  text-align: left;
  border-radius: 16px;
  border: 1.5px solid rgba(120, 215, 255, 0.3);
  background: linear-gradient(135deg, rgba(36, 82, 128, 0.45), rgba(20, 36, 74, 0.65));
  color: #eaf4ff;
  cursor: pointer;
  transition: transform 0.18s, border-color 0.18s, background 0.18s;
}

.ld-option:hover:not(:disabled) { transform: translateY(-1px); border-color: rgba(120, 215, 255, 0.75); }
.ld-option.quit {
  border-color: rgba(255, 107, 107, 0.34);
  background: linear-gradient(135deg, rgba(110, 36, 56, 0.4), rgba(44, 20, 44, 0.65));
}
.ld-option.quit:hover:not(:disabled),
.ld-option.quit.armed { border-color: #ff6b6b; background: rgba(166, 38, 48, 0.72); }
.ld-option:disabled { opacity: 0.6; cursor: wait; }
.ldo-icon { font-size: 22px; flex-shrink: 0; }
.ldo-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.ldo-body b { font-size: 16px; color: #fff; }
.ldo-body small { font-size: 12px; line-height: 1.45; color: #c2cce8; }
.ldo-arrow { font-size: 18px; color: #ffd447; flex-shrink: 0; }
.ld-cancel { width: 100%; margin-top: 14px; }

.w-tip {
  margin-top: 16px;
  font-size: 15px;
  line-height: 1.6;
  color: var(--muted-2);
}

/* ---------------------------------------------------------------- 牌桌布局 */
.game-stage-shell {
  flex: 1;
  display: flex;
  min-height: 0;
}

.table-stage {
  position: relative;
  flex: 1;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-rows: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  width: 100%;
  max-width: 1400px;
  margin: 0 auto;
  padding: 12px clamp(12px, 2.2vw, 28px) 14px;
  min-height: 0;
}

.character-stage {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 4;
}

.cf-slot {
  --cf-scale: 1;
  position: absolute;
  pointer-events: none;
  transform: scale(var(--cf-scale));
  transform-origin: bottom center;
  transition: filter 0.25s;
}

/* 人物本体说话气泡：紧贴角色头部上方，显示发言者姓名与装备的气泡皮肤 */
.cf-speech {
  position: absolute;
  left: 50%;
  bottom: calc(100% - 14px);
  transform: translateX(-50%);
  z-index: 40;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  width: max-content;
  max-width: 220px;
  pointer-events: none;
  animation: speechPop 0.28s var(--ease-pop) both;
}

.cf-speech.pos-left { left: 60%; bottom: calc(100% - 24px); align-items: flex-start; }
.cf-speech.pos-right { left: 40%; bottom: calc(100% - 24px); align-items: flex-end; }
.cf-speech.pos-me { left: 62%; bottom: calc(100% - 18px); align-items: flex-start; }

.cfs-name {
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(10, 14, 36, 0.86);
  border: 1px solid rgba(255, 212, 71, 0.4);
  color: #ffe9a8;
  font-size: 12px;
  font-weight: 800;
  white-space: nowrap;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cf-speech .chat-bubble-wrap {
  max-width: 220px;
}

.cf-speech :deep(.chat-bubble) {
  padding: 6px 10px;
  font-size: 13px;
  line-height: 1.4;
}

@keyframes speechPop {
  0% { opacity: 0; transform: translateX(-50%) translateY(8px) scale(0.86); }
  100% { opacity: 1; transform: translateX(-50%) translateY(0) scale(1); }
}

.cf-slot.pos-left {
  left: clamp(2px, 1.4vw, 28px);
  top: 19%;
}

.cf-slot.pos-right {
  right: clamp(2px, 1.4vw, 28px);
  top: 19%;
}

.cf-slot.pos-me {
  left: clamp(2px, 1.8vw, 34px);
  bottom: 1%;
}

.cf-slot.pos-top {
  left: 50%;
  top: 0;
  transform: translateX(-50%) scale(0.72);
  transform-origin: top center;
  z-index: 5;
}

@media (max-width: 1100px) {
  .cf-slot { --cf-scale: 0.82; }
}

@media (max-width: 760px) {
  .character-stage { display: none; }
  .players-4 .table-figure { display: none; }
}

/* 4 人：麻将式牌桌，上下手牌横放、左右手牌斜放，整体留出顶部空间 */
.table-stage.players-4 {
  max-width: 1680px;
  padding-top: 10px;
}

/* 2 人：对家在正上方。与本人座位共用同一套四列栅格（人物靠左、牌堆在右、手牌居中、规则牌在右翼），
   人物与下方本人对齐在画面左侧，不再把整组内容居中挤在中间 */
.table-stage.players-2 {
  max-width: 1680px;
  padding-top: 10px;
  grid-template-columns: minmax(0, 1fr);
  grid-template-rows: auto minmax(0, 1fr) auto;
  grid-template-areas:
    'top'
    'center'
    'me';
  row-gap: 8px;
}

.mj-slot-duel {
  grid-area: top;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-width: 0;
}

.mj-seat.mj-duel {
  width: 100%;
  max-width: 1580px;
  margin: 0 auto;
  /* 首列至少与本人人物列同宽（保证上下人物对齐），名牌略宽时按内容放宽，避免窄列把名牌折成多行 */
  grid-template-columns: minmax(var(--mj-id-col), max-content) var(--mj-piles-col) minmax(0, 1fr) var(--mj-wing);
  grid-template-rows: auto;
  grid-template-areas: 'id piles hand mods';
  justify-content: stretch;
  column-gap: var(--mj-wing-gap);
  row-gap: 0;
}

.mj-seat.mj-duel .mj-id {
  grid-area: id;
  max-width: 100%;
}

.mj-seat.mj-duel .mj-id .mj-plate {
  max-width: 100%;
}

.top-row {
  grid-area: top;
  display: flex;
  justify-content: center;
  align-items: stretch;
  gap: clamp(10px, 1.8vw, 20px);
  width: 100%;
  max-width: 1060px;
  margin: 0 auto;
}

.top-row.count-2 > * {
  flex: 1 1 0;
  max-width: 500px;
}

.top-row.count-3 > * {
  flex: 1 1 0;
  max-width: 500px;
}

.slot-center {
  grid-area: center;
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 0;
  min-width: 0;
}

.slot-me {
  grid-area: me;
  width: 100%;
  max-width: 1120px;
  margin: 0 auto;
}

/* 4 人麻将式牌桌：顶部上方玩家占整行；中间左右斜放手牌夹着中央牌桌；底部本人横放手牌 */
.table-stage.players-4 {
  grid-template-columns: minmax(400px, 450px) minmax(0, 1fr) minmax(400px, 450px);
  grid-template-rows: auto minmax(0, 1fr) auto;
  grid-template-areas:
    'top top top'
    'left center right'
    'me me me';
  column-gap: clamp(6px, 1vw, 14px);
  row-gap: 8px;
}

.mj-slot {
  display: flex;
  min-width: 0;
  min-height: 0;
}

.mj-slot-top {
  grid-area: top;
  align-items: center;
  justify-content: center;
  width: 100%;
}

.mj-slot-left {
  grid-area: left;
  align-items: center;
  justify-content: center;
}

.mj-slot-right {
  grid-area: right;
  align-items: center;
  justify-content: center;
}

.mj-slot-me {
  grid-area: me;
  align-items: stretch;
  justify-content: center;
}

.table-stage.players-4 .slot-center {
  align-items: center;
}

.players-4 .center-table {
  width: min(100%, 500px);
}

@media (max-width: 1420px) {
  .table-stage.players-4 {
    grid-template-columns: minmax(356px, 404px) minmax(0, 1fr) minmax(356px, 404px);
  }

  .players-4 .center-table {
    width: min(100%, 430px);
  }
}

@media (max-width: 1100px) {
  .table-stage.players-4 {
    grid-template-columns: minmax(304px, 348px) minmax(0, 1fr) minmax(304px, 348px);
  }

  .players-4 .center-table {
    width: min(100%, 370px);
  }
}

@media (min-width: 1760px) {
  .table-stage.players-4 {
    max-width: 1920px;
    grid-template-columns: minmax(510px, 640px) minmax(0, 1fr) minmax(510px, 640px);
  }

  .players-4 .mj-slot-right {
    justify-content: flex-start;
    padding-right: 140px;
  }

  .players-4 .center-table {
    width: min(100%, 600px);
  }
}

@media (min-width: 1760px) {
  .table-stage.players-4 {
    max-width: 1920px;
    grid-template-columns: minmax(510px, 640px) minmax(0, 1fr) minmax(510px, 640px);
  }

  .players-4 .mj-slot-right {
    justify-content: flex-start;
    padding-right: 140px;
  }

  .players-4 .center-table {
    width: min(100%, 600px);
  }
}

/* 3 人：左右两位对手沿用四人场的左右座位样式（角色+名牌、斜放手牌、轮次牌堆），中间为牌桌，本人在底部 */
.table-stage.players-3 {
  max-width: 1680px;
  padding-top: 10px;
  grid-template-columns: minmax(400px, 450px) minmax(0, 1fr) minmax(400px, 450px);
  grid-template-rows: minmax(0, 1fr) auto;
  grid-template-areas:
    'left center right'
    'me me me';
  column-gap: clamp(6px, 1vw, 14px);
  row-gap: 8px;
}

.players-3 .center-table {
  width: min(100%, 520px);
}

@media (max-width: 1420px) {
  .table-stage.players-3 {
    grid-template-columns: minmax(356px, 404px) minmax(0, 1fr) minmax(356px, 404px);
  }

  .players-3 .center-table {
    width: min(100%, 450px);
  }
}

@media (max-width: 1100px) {
  .table-stage.players-3 {
    grid-template-columns: minmax(304px, 348px) minmax(0, 1fr) minmax(304px, 348px);
  }

  .players-3 .center-table {
    width: min(100%, 390px);
  }
}

@media (min-width: 1760px) {
  .table-stage.players-3 {
    max-width: 1920px;
    grid-template-columns: minmax(510px, 640px) minmax(0, 1fr) minmax(510px, 640px);
  }

  .players-3 .mj-slot-right {
    justify-content: flex-start;
    padding-right: 140px;
  }

  .players-3 .center-table {
    width: min(100%, 600px);
  }
}

.players-2 .center-table {
  width: min(100%, 560px);
}

@media (max-width: 1420px) {
  .players-2 .center-table {
    width: min(100%, 470px);
  }
}

@media (max-width: 1100px) {
  .players-2 .center-table {
    width: min(100%, 400px);
  }
}

@media (min-width: 1760px) {
  .mj-seat.mj-duel {
    max-width: 1820px;
  }

  .players-2 .center-table {
    width: min(100%, 620px);
  }
}

/* 中央牌桌 */
.center-table {
  width: min(100%, 580px);
  filter: drop-shadow(0 20px 28px rgba(0, 0, 0, 0.4));
  animation: centerPulse 4.8s ease-in-out infinite;
}

@keyframes centerPulse {
  0%,
  100% {
    filter: drop-shadow(0 20px 28px rgba(0, 0, 0, 0.4)) drop-shadow(0 0 0 rgba(255, 212, 71, 0));
  }
  50% {
    filter: drop-shadow(0 20px 28px rgba(0, 0, 0, 0.4)) drop-shadow(0 0 22px rgba(255, 212, 71, 0.22));
  }
}

.felt {
  position: relative;
  padding: 12px 20px 11px;
  border-radius: 38px;
  background:
    radial-gradient(ellipse 85% 100% at 50% 12%, #1d7a68 0%, #0f5a52 42%, #083c40 78%, #062f36 100%);
  border: 2px solid rgba(255, 212, 71, 0.55);
  box-shadow:
    inset 0 0 0 6px rgba(4, 32, 34, 0.52),
    inset 0 0 42px rgba(0, 0, 0, 0.35),
    0 16px 34px rgba(0, 0, 0, 0.38);
}

.felt::before {
  content: '';
  position: absolute;
  inset: 9px;
  border-radius: 30px;
  border: 1px dashed rgba(255, 233, 178, 0.2);
  pointer-events: none;
}

.felt::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background-image: radial-gradient(rgba(255, 255, 255, 0.06) 1px, transparent 1.3px);
  background-size: 9px 9px;
  opacity: 0.4;
  pointer-events: none;
  mask-image: radial-gradient(ellipse at center, black 30%, transparent 85%);
  -webkit-mask-image: radial-gradient(ellipse at center, black 30%, transparent 85%);
}

.felt > * {
  position: relative;
  z-index: 1;
}

.felt-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.felt-round {
  font-family: var(--font-display);
  font-size: 15px;
  letter-spacing: 0.12em;
  color: #ffe6a0;
  padding: 3px 9px;
  border-radius: 99px;
  background: rgba(4, 26, 28, 0.5);
  border: 1px solid rgba(255, 233, 178, 0.2);
}

.felt-dealer {
  font-size: 16px;
  font-weight: 600;
  color: rgba(255, 246, 228, 0.82);
  letter-spacing: 0.02em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.felt-main {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: clamp(12px, 2.6vw, 28px);
  margin-top: 6px;
}

.felt-divider {
  width: 1px;
  align-self: stretch;
  margin: 12px 0 6px;
  background: linear-gradient(180deg, transparent, rgba(255, 233, 178, 0.24), transparent);
}

.deck-zone,
.discard-zone {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.deck-stack {
  --deck-cw: 62px;
  position: relative;
  width: var(--deck-cw);
  height: calc(var(--deck-cw) * 1.4);
  flex-shrink: 0;
}

.deck-under {
  position: absolute;
  inset: 0;
  border-radius: 9px;
  background: linear-gradient(160deg, #e4334f, #a51f3e);
  border: 2px solid #17112d;
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.3);
}

.deck-under.u1 {
  transform: translate(4px, 4px) rotate(2.2deg);
}

.deck-under.u2 {
  transform: translate(2px, 2px) rotate(-1.4deg);
}

.deck-under.u3 {
  transform: translate(-2px, 1px) rotate(1deg);
  opacity: 0.85;
}

.deck-top {
  position: relative;
  z-index: 2;
  animation: deckBob 4.6s ease-in-out infinite;
  transition: transform 0.24s var(--ease-out), filter 0.24s;
}

@keyframes deckBob {
  0%,
  100% {
    translate: 0 0;
  }
  50% {
    translate: 0 -4px;
  }
}

.deck-stack:hover .deck-top {
  transform: translateY(-5px) rotate(-2deg);
  filter: brightness(1.08);
}

.deck-count {
  position: absolute;
  z-index: 5;
  right: -13px;
  bottom: -7px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 34px;
  height: 28px;
  padding: 0 7px;
  border-radius: 99px;
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 2px solid #2a1530;
  color: #2a1530;
  font-family: var(--font-heavy);
  font-size: 18px;
  line-height: 1;
  box-shadow: 0 3px 0 rgba(0, 0, 0, 0.3);
}

.deck-stack.empty .deck-count {
  background: #27324f;
  color: var(--muted);
  border-color: #0d1226;
}

.deck-ghost {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  width: 100%;
  height: 100%;
  border-radius: 9px;
  border: 1.5px dashed rgba(255, 233, 178, 0.3);
  background: rgba(4, 26, 28, 0.35);
  color: rgba(255, 233, 178, 0.45);
}

.deck-ghost small {
  font-family: var(--font-pixel);
  font-size: 12px;
  letter-spacing: 0.08em;
}

.zone-label {
  font-size: 15px;
  font-weight: 600;
  color: rgba(255, 246, 228, 0.8);
  letter-spacing: 0.03em;
  white-space: nowrap;
}

.zone-label b {
  color: #ffe6a0;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.zone-label.subtle {
  color: rgba(255, 246, 228, 0.62);
  font-size: 14px;
}

.discard-zone :deep(.discard-stacks) {
  min-height: 64px;
}

.felt-status {
  margin-top: 7px;
  padding-top: 7px;
  border-top: 1px solid rgba(255, 233, 178, 0.16);
  text-align: center;
  min-width: 0;
}

.status-primary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 19px;
  font-weight: 700;
  color: rgba(255, 246, 228, 0.88);
  line-height: 1.4;
}

.status-primary.active {
  color: #ffe46b;
  animation: statusPulse 1.9s ease-in-out infinite;
}

@keyframes statusPulse {
  0%,
  100% {
    text-shadow: 0 0 0 rgba(255, 228, 107, 0);
  }
  50% {
    text-shadow: 0 0 14px rgba(255, 228, 107, 0.55);
  }
}

.status-primary .sp-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  flex-shrink: 0;
  animation: pulseSoft 1.5s ease-in-out infinite;
}

.status-feed {
  margin-top: 3px;
  font-size: 16px;
  color: rgba(255, 246, 228, 0.78);
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  animation: feedIn 0.42s var(--ease-out) both;
}

@keyframes feedIn {
  0% {
    opacity: 0;
    transform: translateY(6px);
  }
  100% {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ---------------------------------------------------------------- 玩家控制台 */
.controls-card {
  display: flex;
  flex-direction: column;
  gap: 9px;
  width: 100%;
  padding: 12px 13px 11px;
  border-radius: 18px;
  background: rgba(7, 11, 30, 0.62);
  border: 1.5px solid rgba(255, 255, 255, 0.11);
  transition: border-color 0.25s, box-shadow 0.25s, background 0.25s;
}

.controls-card.my-turn {
  border-color: rgba(255, 212, 71, 0.55);
  background: linear-gradient(170deg, rgba(48, 38, 44, 0.72), rgba(11, 14, 36, 0.72));
  box-shadow: 0 0 26px rgba(255, 212, 71, 0.13), inset 0 1px 0 rgba(255, 255, 255, 0.08);
}

.controls-card.is-auto {
  border-color: rgba(130, 180, 255, 0.5);
}

.gt-timer {
  border-color: rgba(255, 212, 71, 0.45);
  color: #ffe484;
}

.gt-timer.urgent {
  border-color: rgba(255, 96, 109, 0.75);
  color: #ff9aa5;
  animation: timerPulse 0.8s ease-in-out infinite;
}

.turn-timer {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 6px 10px 7px;
  border-radius: 11px;
  background: rgba(255, 212, 71, 0.1);
  border: 1px solid rgba(255, 212, 71, 0.3);
}

.turn-timer.urgent {
  background: rgba(255, 88, 105, 0.14);
  border-color: rgba(255, 88, 105, 0.48);
}

.tt-label {
  font-size: 13px;
  font-weight: 700;
  color: #ffe484;
  letter-spacing: 0.02em;
}

.turn-timer.urgent .tt-label {
  color: #ff9aa5;
  animation: timerPulse 0.8s ease-in-out infinite;
}

.tt-bar {
  display: block;
  height: 5px;
  border-radius: 99px;
  overflow: hidden;
  background: rgba(255, 255, 255, 0.12);
}

.tt-bar i {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, #ffbe33, #ffe873);
  transition: width 0.25s linear;
}

.turn-timer.urgent .tt-bar i {
  background: linear-gradient(90deg, #ff4d6d, #ff9aa5);
}

@keyframes timerPulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.55; }
}

.auto-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 9px;
  border-radius: 10px;
  background: rgba(94, 168, 255, 0.14);
  border: 1px solid rgba(120, 185, 255, 0.4);
  font-size: 12px;
  font-weight: 700;
  color: #bfe0ff;
}

.auto-banner button {
  flex-shrink: 0;
  padding: 4px 10px;
  border-radius: 8px;
  border: 1px solid rgba(160, 210, 255, 0.6);
  background: rgba(94, 168, 255, 0.3);
  color: #fff;
  font-size: 12px;
  font-weight: 800;
  cursor: pointer;
}

.auto-banner.forfaited {
  background: rgba(255, 77, 94, 0.16);
  border-color: rgba(255, 130, 145, 0.55);
  color: #ffc2c9;
}

.target-timer {
  position: fixed;
  top: 64px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 245;
  padding: 7px 14px;
  border-radius: 99px;
  background: rgba(24, 18, 44, 0.92);
  border: 1px solid rgba(255, 212, 71, 0.5);
  color: #ffe484;
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
}

.target-timer.urgent {
  border-color: rgba(255, 88, 105, 0.7);
  color: #ff9aa5;
}

.ctrl-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.ctrl-potential {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
  flex-shrink: 0;
}

.ctrl-potential span {
  font-size: 15px;
  color: var(--muted);
  font-weight: 600;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.ctrl-potential b {
  font-family: var(--font-heavy);
  font-size: 28px;
  font-weight: 400;
  color: var(--gold);
  text-shadow: 0 3px 0 rgba(163, 58, 30, 0.55);
  line-height: 1.1;
}

.ctrl-risk {
  flex: 1;
  min-width: 0;
  max-width: 150px;
}

.calc-lock-btn {
  padding: 6px 10px;
  border-radius: 9px;
  border: 1px dashed rgba(255, 255, 255, 0.2);
  background: rgba(255, 255, 255, 0.04);
  color: rgba(190, 199, 231, 0.6);
  font-size: 12px;
  cursor: pointer;
  white-space: nowrap;
  -webkit-tap-highlight-color: transparent;
}
.calc-lock-btn:hover {
  color: #ffe484;
  border-color: rgba(255, 212, 71, 0.45);
}

.risk-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 4px;
}

.risk-head span {
  font-size: 15px;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.risk-head b {
  font-family: var(--font-display);
  font-size: 15px;
  flex-shrink: 0;
}

.lvl-low {
  color: #7ff0b2;
}

.lvl-mid {
  color: #ffd447;
}

.lvl-high {
  color: #ff7b88;
}

.risk-bar {
  height: 6px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.1);
  overflow: hidden;
}

.risk-bar i {
  display: block;
  height: 100%;
  border-radius: 99px;
  min-width: 3px;
  transition: width 0.35s var(--ease-out), background 0.25s;
}

.risk-bar i.lvl-low {
  background: linear-gradient(90deg, #1fa866, #6fe6a5);
}

.risk-bar i.lvl-mid {
  background: linear-gradient(90deg, #ffb52e, #ffe46b);
}

.risk-bar i.lvl-high {
  background: linear-gradient(90deg, #f0445a, #ff8a5c);
}

.ctrl-buttons {
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 8px;
}

.act-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 48px;
  padding: 7px 10px;
  border-radius: 13px;
  border: 2.5px solid #2a1530;
  transition: transform 0.14s var(--ease-out), box-shadow 0.14s, filter 0.14s, opacity 0.14s;
  -webkit-tap-highlight-color: transparent;
}

.act-btn:not(:disabled):hover {
  transform: translateY(-2px);
  filter: brightness(1.05);
}

.act-btn:not(:disabled):active {
  transform: translateY(2px);
}

.act-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
  filter: grayscale(0.45);
}

.hit-btn {
  background: linear-gradient(180deg, #ffe873 0%, #ffbe33 55%, #ff9f1c 100%);
  color: #2a1530;
  box-shadow: 0 5px 0 #a33a1e, 0 8px 16px rgba(0, 0, 0, 0.25);
}

.controls-card.my-turn .hit-btn:not(:disabled) {
  animation: hitPulse 1.9s ease-in-out infinite;
}

@keyframes hitPulse {
  0%,
  100% {
    box-shadow: 0 5px 0 #a33a1e, 0 8px 16px rgba(0, 0, 0, 0.25), 0 0 0 0 rgba(255, 224, 120, 0.55);
  }
  50% {
    box-shadow: 0 5px 0 #a33a1e, 0 8px 16px rgba(0, 0, 0, 0.25), 0 0 0 10px rgba(255, 224, 120, 0);
  }
}

.act-btn:not(:disabled):hover .ab-icon {
  animation: iconWiggle 0.5s ease-in-out infinite alternate;
}

.hit-btn:not(:disabled):active {
  box-shadow: 0 2px 0 #a33a1e;
}

.stay-btn {
  background: linear-gradient(180deg, #43dfa0 0%, #1fb57c 100%);
  color: #062a1e;
  box-shadow: 0 5px 0 #0c6b4a, 0 8px 16px rgba(0, 0, 0, 0.25);
}

.stay-btn:not(:disabled):active {
  box-shadow: 0 2px 0 #0c6b4a;
}

.ab-text {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  line-height: 1.1;
  text-align: left;
}

.act-btn .ab-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 27px;
  height: 27px;
  border-radius: 9px;
  background: rgba(42, 21, 48, 0.14);
  flex-shrink: 0;
}

.ab-icon svg {
  width: 19px;
  height: 19px;
}

.ab-text b {
  font-family: var(--font-cn);
  font-size: 22px;
  letter-spacing: 0.06em;
  line-height: 1.15;
}

.ab-text small {
  font-family: var(--font-display);
  font-size: 13px;
  letter-spacing: 0.07em;
  opacity: 0.72;
  margin-top: 2px;
  white-space: nowrap;
}

.ctrl-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  font-size: 15px;
  line-height: 1.4;
  color: var(--muted);
  text-align: center;
  min-height: 15px;
}

.hint-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--gold);
  flex-shrink: 0;
  animation: pulseSoft 1.4s ease-in-out infinite;
}

/* 仅大屏锁高度 */
@media (min-width: 1100px) and (min-height: 830px) {
  .game-view.is-ready {
    height: 100vh;
    height: 100dvh;
    overflow: hidden;
  }
}

@media (min-width: 1100px) and (max-height: 900px) {
  .felt {
    padding: 10px 18px 9px;
  }

  .felt-main {
    margin-top: 4px;
  }

  .felt-status {
    margin-top: 5px;
    padding-top: 5px;
  }

  .table-stage {
    padding-top: 8px;
    padding-bottom: 10px;
    gap: 4px;
  }

  .table-stage.players-4 {
    padding-top: 8px;
    padding-bottom: 4px;
    row-gap: 6px;
  }

  .deck-stack {
    --deck-cw: 56px;
  }
}

/* 极矮横屏窗口：适度回收顶部留白，避免面板被挤出视口 */
@media (min-width: 1100px) and (max-height: 780px) {
  .table-stage.players-4,
  .table-stage.players-3,
  .table-stage.players-2 { padding-top: 2px; }
}

@media (min-width: 1100px) and (max-height: 740px) {
  .table-stage.players-4,
  .table-stage.players-3,
  .table-stage.players-2 {
    padding-top: 0;
    padding-bottom: 2px;
    row-gap: 2px;
  }

  .players-4 .controls-card,
  .players-3 .controls-card,
  .players-2 .controls-card {
    gap: 4px;
    padding: 6px 12px 6px;
  }

  .players-4 .act-btn,
  .players-3 .act-btn,
  .players-2 .act-btn {
    min-height: 38px;
    padding: 4px 8px;
  }

  .players-4 .ctrl-potential b,
  .players-3 .ctrl-potential b,
  .players-2 .ctrl-potential b {
    font-size: 23px;
  }

  .players-4 .mj-bottom,
  .players-3 .mj-bottom,
  .players-2 .mj-bottom {
    row-gap: 4px;
  }
}


@media (max-width: 1280px) {
  .gt-name small {
    max-width: 150px;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .felt {
    padding-left: 16px;
    padding-right: 16px;
  }

  .felt-main {
    gap: 12px;
  }
}

/* 竖屏移动端与窄高窗口：自然滚动布局（横屏手机走紧凑桌面网格） */
@media (max-width: 900px) and (orientation: portrait), (max-width: 900px) and (min-height: 561px) {
  .game-topbar {
    position: sticky;
    top: 0;
    height: auto;
    min-height: 50px;
    padding: calc(6px + env(safe-area-inset-top, 0px))
      calc(10px + env(safe-area-inset-right, 0px))
      6px
      calc(10px + env(safe-area-inset-left, 0px));
    flex-wrap: wrap;
    row-gap: 4px;
    column-gap: 8px;
  }

  .gt-center {
    order: 3;
    flex: 1 1 100%;
    justify-content: center;
  }

  .gt-pill {
    height: 28px;
    padding: 0 9px;
    font-size: 15px;
  }

  .gt-name {
    font-size: 15px;
  }

  .gt-beans {
    height: 32px;
    padding: 0 9px;
    font-size: 15px;
  }

  .gt-leave {
    display: none;
  }

  .game-stage-shell {
    display: block;
  }

  .table-stage,
  .table-stage.players-2,
  .table-stage.players-3,
  .table-stage.players-4 {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 12px;
    padding: 12px 12px 28px;
    max-width: 680px;
    margin: 0 auto;
  }

  .mj-slot-duel {
    order: 1;
    width: 100%;
  }

  /* 窄屏（≤900）：对家改为「人物+牌堆 / 手牌 / 规则牌」三行，避免四列挤在一行溢出 */
  .mj-seat.mj-duel {
    max-width: none;
    grid-template-columns: var(--mj-id-col) minmax(0, 1fr);
    grid-template-rows: auto auto auto;
    grid-template-areas:
      'id piles'
      'hand hand'
      'mods mods';
    column-gap: 10px;
    row-gap: 8px;
  }

  .top-row {
    order: 1;
    gap: 8px;
  }

  .top-row.count-2,
  .top-row.count-3 {
    max-width: none;
  }

  .top-row.count-3 > * {
    flex: 1 1 0;
    max-width: none;
  }

  .mj-slot-top {
    order: 1;
    max-width: none;
  }

  .mj-slot-left {
    order: 2;
  }

  .mj-slot-right {
    order: 3;
  }

  .mj-slot-left,
  .mj-slot-right {
    width: 100%;
  }

  .slot-center {
    order: 4;
    width: 100%;
  }

  .slot-me,
  .mj-slot-me {
    order: 5;
    max-width: none;
    width: 100%;
  }

  .center-table,
  .players-4 .center-table,
  .players-3 .center-table,
  .players-2 .center-table {
    width: 100%;
    max-width: none;
  }

  .felt {
    border-radius: 26px;
    padding: 12px 14px 10px;
  }

  .felt::before {
    border-radius: 20px;
    inset: 6px;
  }

  .deck-stack {
    --deck-cw: 56px;
  }

  .felt-main {
    gap: 12px;
    margin-top: 10px;
  }

  .felt-status {
    margin-top: 8px;
    padding-top: 7px;
  }

  .controls-card {
    padding: 12px 13px 11px;
  }

  .act-btn {
    min-height: 52px;
  }

  .waiting-main {
    padding: 16px 12px 30px;
    align-items: flex-start;
  }

  .waiting-card {
    padding: 24px 16px 20px;
    border-radius: 24px;
  }

  .w-seats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .w-actions {
    gap: 10px;
  }

  .w-start-btn {
    width: 100%;
  }

  .target-timer {
    top: 98px;
  }
}

@media (max-width: 560px) {
  .gt-name {
    display: none;
  }

  .gt-center {
    gap: 5px;
  }

  .gt-pill {
    padding: 0 8px;
    font-size: 14px;
  }

  .gt-room button {
    display: none;
  }

  .top-row {
    flex-direction: column;
  }

  .top-row > * {
    max-width: none;
  }

  .felt {
    padding: 10px 8px 9px;
  }

  .felt-main {
    gap: 8px;
  }

  .deck-stack {
    --deck-cw: 48px;
  }

  .ctrl-top {
    flex-wrap: wrap;
    gap: 8px;
  }

  .ctrl-risk {
    max-width: none;
  }

  .tt-label {
    font-size: 12px;
  }

  .auto-banner {
    flex-wrap: wrap;
    font-size: 11px;
  }

  .target-timer {
    max-width: calc(100vw - 20px);
    white-space: normal;
    text-align: center;
    font-size: 12px;
  }

  .zone-label.subtle {
    font-size: 13px;
  }

  .felt-dealer {
    max-width: 150px;
  }
}

/* ---------------------------------------------------------------- 特效层 */
.fx-layer {
  position: fixed;
  inset: 0;
  z-index: 235;
  display: flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
  overflow: hidden;
}

.fx-wrap {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
}

.bust-layer .fx-wrap {
  animation: bustWrap 1.38s cubic-bezier(0.2, 1.2, 0.3, 1) both;
}

@keyframes bustWrap {
  0% {
    opacity: 0;
    transform: scale(0.25) rotate(-10deg);
  }
  12% {
    opacity: 1;
    transform: scale(1.1) rotate(3deg);
  }
  22% {
    transform: scale(0.98) rotate(-1.5deg);
  }
  32% {
    transform: scale(1.02) rotate(0.8deg);
  }
  72% {
    opacity: 1;
    transform: scale(1.03) rotate(0deg);
  }
  100% {
    opacity: 0;
    transform: scale(1.16) rotate(1deg);
  }
}

.bust-rays {
  position: absolute;
  width: min(150vw, 1400px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: repeating-conic-gradient(from 0deg, rgba(255, 212, 71, 0.5) 0deg 5deg, transparent 5deg 14deg, rgba(255, 77, 94, 0.38) 14deg 18deg, transparent 18deg 30deg);
  -webkit-mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.75) 38%, transparent 68%);
  mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.75) 38%, transparent 68%);
  animation: raysSpin 12s linear infinite;
}

.bust-rays::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(255, 77, 94, 0.3) 0%, transparent 55%);
}

@keyframes raysSpin {
  to {
    transform: rotate(360deg);
  }
}

.bust-burst {
  position: absolute;
  width: min(74vw, 640px);
  aspect-ratio: 1;
  background: radial-gradient(circle, #fff7c2 0%, #ffe04d 26%, #ffb52e 46%, #ff5a36 68%, #d92446 86%, #a3163a 100%);
  clip-path: polygon(
    50% 0%, 57% 14%, 67% 7%, 68% 23%, 82% 17%, 77% 32%, 93% 31%, 82% 43%, 100% 50%,
    84% 56%, 94% 70%, 78% 68%, 76% 85%, 63% 74%, 56% 91%, 50% 100%, 44% 86%, 34% 95%,
    32% 78%, 17% 86%, 22% 70%, 5% 69%, 17% 56%, 0% 50%, 16% 44%, 5% 30%, 22% 33%,
    20% 16%, 36% 25%, 43% 8%
  );
  filter: drop-shadow(0 16px 0 rgba(60, 10, 24, 0.65)) drop-shadow(0 26px 44px rgba(0, 0, 0, 0.5));
  animation: burstThrob 0.55s ease-in-out infinite alternate;
}

@keyframes burstThrob {
  from {
    transform: scale(0.97) rotate(-1.5deg);
  }
  to {
    transform: scale(1.03) rotate(1.5deg);
  }
}

.bust-copy {
  position: relative;
  z-index: 3;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  transform: rotate(-6deg);
  padding: 0 12px;
}

.bust-word {
  font-family: var(--font-heavy);
  font-size: clamp(74px, 14vw, 168px);
  font-weight: 400;
  line-height: 0.9;
  letter-spacing: -0.02em;
  color: #fff3a8;
  -webkit-text-stroke: clamp(5px, 0.8vw, 12px) #2a0b1a;
  paint-order: stroke fill;
  text-shadow:
    0 0.035em 0 #ff7a1c,
    0 0.07em 0 #d92446,
    0 0.1em 0 #2a0b1a,
    0 0.14em 0.18em rgba(0, 0, 0, 0.45);
}

.bust-sub {
  margin-top: 14px;
  padding: 6px 16px;
  border-radius: 99px;
  background: rgba(20, 6, 16, 0.8);
  border: 1.5px solid rgba(255, 222, 120, 0.55);
  color: #ffe6a0;
  font-family: var(--font-cn);
  font-size: clamp(15px, 2.2vw, 22px);
  letter-spacing: 0.04em;
  white-space: nowrap;
  box-shadow: 0 5px 0 rgba(0, 0, 0, 0.3);
}

.fx-spark {
  position: absolute;
  left: 50%;
  top: 50%;
  width: var(--sz);
  height: calc(var(--sz) * 0.46);
  margin: calc(var(--sz) * -0.23) 0 0 calc(var(--sz) * -0.5);
  border-radius: 2px;
  background: var(--hue);
  box-shadow: 0 0 10px var(--hue);
  animation: sparkFly 0.9s cubic-bezier(0.15, 0.7, 0.3, 1) var(--delay) both;
}

@keyframes sparkFly {
  0% {
    opacity: 0;
    transform: rotate(var(--ang)) translateY(0) scale(0.4);
  }
  15% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: rotate(var(--ang)) translateY(calc(var(--dist) * -1.65)) rotate(420deg) scale(1);
  }
}

/* 自己被冻结特效 */
.freeze-layer {
  z-index: 214;
  background: radial-gradient(circle at 50% 48%, rgba(140, 235, 255, 0.32), rgba(40, 120, 220, 0.15) 42%, transparent 72%);
  animation: freezeFade 1.5s ease both;
}

@keyframes freezeFade {
  0% {
    opacity: 0;
  }
  10%,
  74% {
    opacity: 1;
  }
  100% {
    opacity: 0;
  }
}

.freeze-wrap {
  animation: freezePop 1.5s cubic-bezier(0.2, 1.2, 0.3, 1) both;
}

@keyframes freezePop {
  0% {
    opacity: 0;
    transform: scale(1.32) rotate(-4deg);
    filter: blur(10px);
  }
  14% {
    opacity: 1;
    transform: scale(0.96) rotate(1.6deg);
    filter: blur(0);
  }
  26% {
    transform: scale(1.02) rotate(-0.8deg);
  }
  74% {
    opacity: 1;
    transform: scale(1) rotate(0deg);
  }
  100% {
    opacity: 0;
    transform: scale(0.95) rotate(0deg);
  }
}

.freeze-rays {
  position: absolute;
  width: min(130vw, 1200px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: repeating-conic-gradient(from 0deg, rgba(170, 240, 255, 0.42) 0deg 2.4deg, transparent 2.4deg 15deg);
  -webkit-mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.65) 36%, transparent 66%);
  mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.65) 36%, transparent 66%);
  animation: raysSpin 22s linear infinite reverse;
}

.freeze-copy {
  position: relative;
  z-index: 3;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 0 14px;
  transform: rotate(-3deg);
}

.freeze-kicker {
  font-family: var(--font-display);
  font-size: clamp(11px, 1.4vw, 17px);
  letter-spacing: 0.24em;
  color: #06304e;
  background: linear-gradient(180deg, #f2fdff, #8fe6ff);
  padding: 6px 16px;
  border-radius: 99px;
  border: 2.5px solid #082a4a;
  box-shadow: 0 4px 0 #1f6fb5;
}

.freeze-word {
  margin-top: 12px;
  font-family: var(--font-heavy);
  font-size: clamp(66px, 12.5vw, 154px);
  font-weight: 400;
  line-height: 0.9;
  letter-spacing: -0.01em;
  color: #f2fdff;
  -webkit-text-stroke: clamp(5px, 0.8vw, 12px) #0a2748;
  paint-order: stroke fill;
  text-shadow:
    0 0.035em 0 #7fdcff,
    0 0.07em 0 #2b8fe0,
    0 0.1em 0 #0a2748,
    0 0.15em 0.2em rgba(0, 12, 34, 0.55);
}

.freeze-sub {
  margin-top: 16px;
  padding: 7px 18px;
  border-radius: 99px;
  background: rgba(4, 22, 44, 0.82);
  border: 1.5px solid rgba(140, 232, 255, 0.6);
  color: #d6f6ff;
  font-family: var(--font-cn);
  font-size: clamp(15px, 2.1vw, 21px);
  letter-spacing: 0.03em;
  white-space: nowrap;
  box-shadow: 0 5px 0 rgba(0, 0, 0, 0.32);
}

.freeze-tip {
  margin-top: 10px;
  color: rgba(214, 246, 255, 0.86);
  font-size: 15px;
  letter-spacing: 0.04em;
  text-shadow: 0 2px 6px rgba(0, 10, 30, 0.6);
}

/* 冻结生效：跳过本次行动 */
.skip-layer {
  z-index: 214;
  background: radial-gradient(circle at 50% 48%, rgba(120, 215, 255, 0.26), rgba(30, 90, 200, 0.14) 44%, transparent 72%);
  animation: skipFade 1.35s ease both;
}

@keyframes skipFade {
  0% {
    opacity: 0;
  }
  10%,
  72% {
    opacity: 1;
  }
  100% {
    opacity: 0;
  }
}

.skip-wrap {
  animation: skipPop 1.35s cubic-bezier(0.2, 1.2, 0.3, 1) both;
}

@keyframes skipPop {
  0% {
    opacity: 0;
    transform: translateY(26px) scale(0.8) rotate(-3deg);
  }
  14% {
    opacity: 1;
    transform: translateY(0) scale(1.05) rotate(1.4deg);
  }
  26% {
    transform: translateY(0) scale(0.99) rotate(-0.8deg);
  }
  72% {
    opacity: 1;
    transform: translateY(0) scale(1) rotate(0deg);
  }
  100% {
    opacity: 0;
    transform: translateY(-16px) scale(1.04) rotate(0deg);
  }
}

.skip-rays {
  position: absolute;
  width: min(120vw, 1100px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: repeating-conic-gradient(from 0deg, rgba(150, 232, 255, 0.34) 0deg 2deg, transparent 2deg 16deg);
  -webkit-mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.6) 34%, transparent 64%);
  mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.6) 34%, transparent 64%);
  animation: raysSpin 26s linear infinite reverse;
}

.skip-copy {
  position: relative;
  z-index: 3;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 0 14px;
}

.skip-kicker {
  font-family: var(--font-display);
  font-size: clamp(11px, 1.3vw, 16px);
  letter-spacing: 0.22em;
  color: #e6f9ff;
  background: rgba(8, 36, 66, 0.78);
  padding: 6px 16px;
  border-radius: 99px;
  border: 2px solid rgba(140, 232, 255, 0.6);
  box-shadow: 0 4px 0 rgba(8, 24, 52, 0.7);
}

.skip-word {
  margin-top: 12px;
  font-family: var(--font-cn);
  font-size: clamp(60px, 11vw, 132px);
  line-height: 1;
  letter-spacing: 0.03em;
  color: #f2fdff;
  -webkit-text-stroke: clamp(5px, 0.7vw, 10px) #0a2748;
  paint-order: stroke fill;
  text-shadow:
    0 0.045em 0 #6fd4ff,
    0 0.09em 0 #2477c9,
    0 0.125em 0 #0a2748,
    0 0.17em 0.2em rgba(0, 12, 34, 0.5);
  white-space: nowrap;
}

.skip-sub {
  margin-top: 16px;
  padding: 7px 18px;
  border-radius: 99px;
  background: rgba(4, 22, 44, 0.82);
  border: 1.5px solid rgba(140, 232, 255, 0.55);
  color: #d6f6ff;
  font-family: var(--font-cn);
  font-size: clamp(16px, 2.1vw, 22px);
  letter-spacing: 0.03em;
  white-space: nowrap;
  box-shadow: 0 5px 0 rgba(0, 0, 0, 0.32);
}

.skip-tip {
  margin-top: 10px;
  color: rgba(214, 246, 255, 0.86);
  font-size: 15px;
  letter-spacing: 0.04em;
  text-shadow: 0 2px 6px rgba(0, 10, 30, 0.6);
}

/* 停牌特效：谁停牌、锁了多少分，一眼可见 */
.stay-layer {
  z-index: 214;
  background: radial-gradient(circle at 50% 48%, rgba(255, 226, 140, 0.24), rgba(120, 70, 14, 0.22) 44%, rgba(4, 6, 18, 0.38) 78%);
  animation: stayFade 1.35s ease both;
}

@keyframes stayFade {
  0% {
    opacity: 0;
  }
  9%,
  72% {
    opacity: 1;
  }
  100% {
    opacity: 0;
  }
}

.stay-wrap {
  animation: stayPop 1.35s cubic-bezier(0.2, 1.25, 0.3, 1) both;
}

@keyframes stayPop {
  0% {
    opacity: 0;
    transform: scale(1.5) rotate(-5deg);
  }
  14% {
    opacity: 1;
    transform: scale(0.94) rotate(2deg);
  }
  26% {
    transform: scale(1.03) rotate(-1deg);
  }
  72% {
    opacity: 1;
    transform: scale(1) rotate(0deg);
  }
  100% {
    opacity: 0;
    transform: scale(0.92) translateY(14px);
  }
}

.stay-rays {
  position: absolute;
  width: min(125vw, 1140px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: repeating-conic-gradient(from 0deg, rgba(255, 214, 110, 0.32) 0deg 2.2deg, transparent 2.2deg 16deg);
  -webkit-mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.55) 34%, transparent 64%);
  mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.55) 34%, transparent 64%);
  animation: raysSpin 24s linear infinite;
}

.stay-copy {
  position: relative;
  z-index: 3;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 0 14px;
}

.stay-kicker {
  font-family: var(--font-display);
  font-size: clamp(11px, 1.3vw, 16px);
  letter-spacing: 0.24em;
  color: #3a1c06;
  background: linear-gradient(180deg, #fff3b8, #ffc84a);
  padding: 6px 16px;
  border-radius: 99px;
  border: 2.5px solid #2a1530;
  box-shadow: 0 4px 0 #a33a1e;
}

.stay-word {
  margin-top: 12px;
  font-family: var(--font-cn);
  font-size: clamp(64px, 11.5vw, 140px);
  line-height: 1;
  letter-spacing: 0.02em;
  color: #fff3c4;
  -webkit-text-stroke: clamp(5px, 0.72vw, 11px) #2a1530;
  paint-order: stroke fill;
  text-shadow:
    0 0.045em 0 #ffb52e,
    0 0.09em 0 #e06a1c,
    0 0.125em 0 #2a1530,
    0 0.17em 0.22em rgba(0, 0, 0, 0.45);
  white-space: nowrap;
}

.stay-sub {
  margin-top: 16px;
  padding: 7px 20px;
  border-radius: 99px;
  background: rgba(26, 12, 4, 0.82);
  border: 1.5px solid rgba(255, 212, 71, 0.66);
  color: #ffe6a0;
  font-family: var(--font-cn);
  font-size: clamp(16px, 2.2vw, 23px);
  letter-spacing: 0.03em;
  white-space: nowrap;
  box-shadow: 0 5px 0 rgba(0, 0, 0, 0.32);
}

.stay-tip {
  margin-top: 10px;
  color: rgba(255, 236, 190, 0.86);
  font-size: 15px;
  letter-spacing: 0.04em;
  text-shadow: 0 2px 6px rgba(0, 0, 0, 0.55);
}

/* 七连翻特效 */
.seven-layer {
  background: radial-gradient(circle at 50% 50%, rgba(255, 212, 71, 0.28), rgba(255, 122, 28, 0.16) 42%, transparent 72%);
  animation: sevenFade 1.75s ease both;
}

@keyframes sevenFade {
  0% {
    opacity: 0;
  }
  10%,
  72% {
    opacity: 1;
  }
  100% {
    opacity: 0;
  }
}

.seven-glow {
  position: absolute;
  width: min(82vw, 760px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(255, 244, 180, 0.55) 0%, rgba(255, 196, 60, 0.22) 38%, transparent 68%);
  filter: blur(8px);
}

.seven-rays {
  position: absolute;
  width: min(130vw, 1200px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: repeating-conic-gradient(from 0deg, rgba(255, 224, 92, 0.4) 0deg 3.5deg, transparent 3.5deg 13deg);
  -webkit-mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.6) 38%, transparent 66%);
  mask-image: radial-gradient(circle, black 0%, rgba(0, 0, 0, 0.6) 38%, transparent 66%);
  animation: raysSpin 18s linear infinite reverse;
}

.seven-copy {
  position: relative;
  z-index: 3;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 0 14px;
  animation: sevenPop 1.75s cubic-bezier(0.2, 1.25, 0.3, 1) both;
}

@keyframes sevenPop {
  0% {
    opacity: 0;
    transform: scale(0.5) rotate(-6deg);
  }
  12% {
    opacity: 1;
    transform: scale(1.08) rotate(2deg);
  }
  24% {
    transform: scale(1) rotate(-1deg);
  }
  75% {
    opacity: 1;
    transform: scale(1.02) rotate(0deg);
  }
  100% {
    opacity: 0;
    transform: scale(1.1) translateY(-14px);
  }
}

.seven-kicker {
  font-family: var(--font-display);
  font-size: clamp(11px, 1.5vw, 18px);
  letter-spacing: 0.22em;
  color: #5a2000;
  background: linear-gradient(180deg, #fff3a8, #ffd447);
  padding: 6px 16px;
  border-radius: 99px;
  border: 2.5px solid #2a1530;
  box-shadow: 0 4px 0 #a33a1e;
}

.seven-word {
  margin-top: 10px;
  font-family: var(--font-cn);
  font-size: clamp(56px, 10vw, 124px);
  line-height: 1;
  color: #ffe46b;
  -webkit-text-stroke: clamp(4px, 0.6vw, 9px) #2a1530;
  paint-order: stroke fill;
  text-shadow:
    0 0.045em 0 #ff9a1f,
    0 0.09em 0 #d92446,
    0 0.125em 0 #2a1530,
    0 0.17em 0.2em rgba(0, 0, 0, 0.4);
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.seven-sub {
  margin-top: 16px;
  padding: 6px 16px;
  border-radius: 99px;
  background: rgba(20, 10, 4, 0.78);
  border: 1.5px solid rgba(255, 222, 120, 0.55);
  color: #ffe6a0;
  font-family: var(--font-cn);
  font-size: clamp(13px, 1.7vw, 19px);
  letter-spacing: 0.03em;
  white-space: nowrap;
  box-shadow: 0 5px 0 rgba(0, 0, 0, 0.3);
}

/* 屏幕震动 */
.table-stage.is-shaking {
  animation: stageShake 0.52s cubic-bezier(0.36, 0.07, 0.19, 0.97) both;
}

@keyframes stageShake {
  0%,
  100% {
    transform: translate(0, 0) rotate(0);
  }
  10% {
    transform: translate(-9px, 4px) rotate(-0.5deg);
  }
  22% {
    transform: translate(8px, -6px) rotate(0.45deg);
  }
  36% {
    transform: translate(-7px, 3px) rotate(-0.3deg);
  }
  50% {
    transform: translate(6px, -3px) rotate(0.3deg);
  }
  65% {
    transform: translate(-4px, 2px) rotate(-0.18deg);
  }
  80% {
    transform: translate(3px, -1px) rotate(0.1deg);
  }
}

@media (max-width: 900px) {
  .fx-layer {
    position: fixed;
  }

  .bust-burst {
    width: min(94vw, 520px);
  }

  .bust-word {
    font-size: clamp(68px, 20vw, 130px);
  }

  .seven-word {
    font-size: clamp(52px, 16vw, 100px);
  }

  .freeze-word {
    font-size: clamp(58px, 18vw, 120px);
  }

  .freeze-sub {
    white-space: normal;
    max-width: 88vw;
    line-height: 1.5;
  }

  .skip-word {
    font-size: clamp(56px, 17vw, 116px);
  }

  .stay-word {
    font-size: clamp(58px, 17vw, 120px);
  }

  .skip-sub,
  .stay-sub {
    white-space: normal;
    max-width: 88vw;
    line-height: 1.5;
  }
}

/* 抽牌飞入动画：牌堆抽出 → 屏幕中央放大停留 → 缩入手牌 */
.draw-fly-layer {
  position: fixed;
  inset: 0;
  z-index: 480;
  pointer-events: none;
  overflow: hidden;
}

.draw-fly-card {
  position: fixed;
  left: 0;
  top: 0;
  width: 76px;
  height: 106px;
  transform-origin: center center;
  will-change: transform, opacity;
  filter: drop-shadow(0 18px 28px rgba(0, 0, 0, 0.6)) drop-shadow(0 0 22px rgba(255, 212, 71, 0.38));
  animation: drawCardFlight 1.12s cubic-bezier(0.24, 0.82, 0.28, 1) both;
}

@keyframes drawCardFlight {
  0% {
    transform: translate(var(--from-x), var(--from-y)) scale(0.72) rotate(-14deg);
    opacity: 0.85;
  }
  24% {
    transform: translate(var(--mid-x), var(--mid-y)) scale(1.95) rotate(3deg);
    opacity: 1;
  }
  62% {
    transform: translate(var(--mid-x), var(--mid-y)) scale(2.05) rotate(-2deg);
    opacity: 1;
  }
  100% {
    transform: translate(var(--to-x), var(--to-y)) scale(var(--to-scale, 0.72)) rotate(0deg);
    opacity: 1;
  }
}

/* 横屏手机：保留桌面牌桌网格，压缩留白与字号，避免上下堆叠导致拥挤 */
@media (max-width: 1000px) and (orientation: landscape) and (max-height: 560px) {
  .game-topbar {
    height: 48px;
    min-height: 48px;
    padding: 0 calc(8px + env(safe-area-inset-right, 0px)) 0 calc(8px + env(safe-area-inset-left, 0px));
    flex-wrap: nowrap;
    column-gap: 6px;
  }

  .gt-left,
  .gt-right { gap: 5px; }
  .gt-center { order: 0; flex: 0 1 auto; justify-content: flex-start; gap: 4px; }
  .gt-pill { height: 24px; padding: 0 7px; font-size: 12px; }
  .gt-pill:not(.gt-room):not(.gt-timer) { display: none; }
  .gt-name { display: none; }
  .gt-beans { height: 26px; padding: 0 7px; font-size: 12px; }
  .game-topbar .icon-btn { width: 40px; height: 40px; border-radius: 12px; }
  .game-topbar .icon-btn svg { width: 21px; height: 21px; }
  .gt-leave { display: none; }

  .character-stage,
  .players-4 .table-figure { display: none; }
  .table-stage,
  .table-stage.players-2,
  .table-stage.players-3,
  .table-stage.players-4 {
    padding-top: 4px;
    padding-bottom: 6px;
    gap: 4px;
  }
  .table-stage.players-4 {
    grid-template-columns: minmax(170px, 214px) minmax(0, 1fr) minmax(170px, 214px);
    padding-top: 2px;
  }
  .table-stage.players-2 {
    padding-top: 2px;
    row-gap: 2px;
  }
  .table-stage.players-3 {
    grid-template-columns: minmax(190px, 240px) minmax(0, 1fr) minmax(190px, 240px);
    padding-top: 2px;
  }
  .table-stage.players-4 .center-table,
  .table-stage.players-3 .center-table {
    width: min(100%, 340px);
  }
  .table-stage.players-2 .center-table {
    width: min(100%, 420px);
  }
  .felt-head { margin-bottom: 2px; }
  .felt-round,
  .felt-dealer { font-size: 10px; padding: 1px 6px; }
  .felt-main { margin-top: 2px; gap: 6px; }
  .deck-stack { --deck-cw: 32px; }
  .zone-label { font-size: 10px; }
  .zone-label.subtle { display: none; }
  .discard-zone :deep(.discard-stacks) { zoom: 0.7; }
  .felt-status { margin-top: 2px; padding-top: 2px; }
  .status-primary { font-size: 11px; padding: 2px 8px; }
  .status-feed { font-size: 10px; margin-top: 1px; }
  .mj-slot-me {
    width: 100%;
  }
  .top-row { gap: 6px; }
  .felt { padding: 6px 10px 6px; border-radius: 16px; }
  .deck-stack { --deck-cw: 42px; }
  .felt-main { margin-top: 4px; gap: 8px; }
  .felt-status { margin-top: 4px; padding-top: 4px; }
  .controls-card { padding: 4px 7px; gap: 3px; border-radius: 14px; }
  .ctrl-buttons { gap: 5px; }
  .act-btn { min-height: 32px; padding: 2px 6px; }
  .ab-icon { width: 19px; height: 19px; }
  .ab-icon svg { width: 13px; height: 13px; }
  .ab-text b { font-size: 14px; }
  .ab-text small { font-size: 9px; }
  .ctrl-hint { font-size: 10px; min-height: 0; }
  .ctrl-potential span { font-size: 10px; }
  .ctrl-potential b { font-size: 16px; }
  .calc-lock-btn { font-size: 10px; padding: 3px 7px; }
  .risk-head span, .risk-head b { font-size: 10px; }
  .turn-timer { padding: 2px 6px; gap: 3px; }
  .tt-label { font-size: 10px; }
  .auto-banner { padding: 2px 5px; font-size: 9px; }
  .target-timer { top: 48px; font-size: 11px; padding: 4px 10px; }
}

/* ================================================================
   竖屏手机（≤900px）：顶栏 / 深紫背景 / 舞台容器
   牌桌主体改由 MobileGameTable.vue 渲染（人物卡 + 绿色台面 + 操作面板）
   ================================================================ */
@media (max-width: 900px) and (orientation: portrait) {
  .game-bg {
    background:
      radial-gradient(ellipse 96% 52% at 50% 0%, #322a6e 0%, #1b1848 36%, #0e0d2c 72%, #07071a 100%);
  }

  .gb1 {
    width: 86vw;
    height: 86vw;
    left: -34vw;
    top: 4vh;
    background: radial-gradient(circle, rgba(124, 92, 255, 0.4), transparent 68%);
  }

  .gb2 {
    width: 78vw;
    height: 78vw;
    right: -30vw;
    top: 22vh;
    background: radial-gradient(circle, rgba(255, 77, 140, 0.28), transparent 68%);
  }

  .gb-pattern {
    opacity: 0.34;
  }

  .gb-suit {
    font-size: 104px;
    color: rgba(255, 255, 255, 0.04);
  }

  .gs1 { left: -4%; top: 12%; }
  .gs2 { right: -3%; top: 44%; }
  .gs3 { left: 8%; bottom: 10%; }
  .gs4 { right: 6%; bottom: 4%; }

  /* 顶栏：× + F7 标识 + 标题 + 豆子 + 聊天/音效 + 退出，单行排布 */
  .game-topbar.is-active-game {
    height: 51px;
    min-height: 51px;
    padding: calc(5px + env(safe-area-inset-top, 0px)) calc(8px + env(safe-area-inset-right, 0px)) 5px calc(8px + env(safe-area-inset-left, 0px));
    flex-wrap: nowrap;
    gap: 5px;
    background: linear-gradient(180deg, rgba(17, 15, 46, 0.96), rgba(14, 12, 40, 0.86));
    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
  }

  .game-topbar.is-active-game .gt-left {
    flex: 1 1 auto;
    gap: 5px;
    min-width: 0;
  }

  .game-topbar.is-active-game .gt-left .icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    width: 28px;
    height: 28px;
    min-width: 0;
    min-height: 0;
    padding: 0;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.2);
    color: #fff;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12);
  }

  .game-topbar.is-active-game .gt-left .icon-btn svg {
    width: 15px;
    height: 15px;
  }

  .game-topbar.is-active-game .gt-brand {
    gap: 6px;
    min-width: 0;
  }

  .game-topbar.is-active-game .gt-mark {
    flex-shrink: 0;
    width: 33px;
    height: 33px;
    padding-top: 6px;
    border-radius: 9px;
    border-width: 1.5px;
    box-shadow: 0 2px 0 #17112d;
    font-size: 16px;
    transform: rotate(-4deg);
  }

  .game-topbar.is-active-game .gt-name {
    display: flex;
    min-width: 0;
    font-size: clamp(13.5px, 3.9vw, 16px);
    line-height: 1.02;
    letter-spacing: 0.03em;
    text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45);
  }

  .game-topbar.is-active-game .gt-name small {
    display: block;
    max-width: 100%;
    margin-top: 2px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: clamp(8.5px, 2.5vw, 10px);
    font-weight: 600;
    letter-spacing: 0.01em;
    color: #cfc8f0;
  }

  .game-topbar.is-active-game .gt-center {
    display: none;
  }

  .game-topbar.is-active-game .gt-right {
    flex-shrink: 0;
    gap: 4px;
  }

  .game-topbar.is-active-game .gt-beans {
    height: 28px;
    padding: 0 8px;
    gap: 3px;
    border-radius: 999px;
    background: rgba(255, 208, 96, 0.12);
    border: 1.5px solid rgba(255, 208, 96, 0.46);
    color: #ffd76a;
    font-size: 12.5px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.1);
  }

  .game-topbar.is-active-game .gt-beans span {
    font-size: 12px;
  }

  .game-topbar.is-active-game .gt-right .icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    min-width: 0;
    min-height: 0;
    padding: 0;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.18);
    color: #fff;
  }

  .game-topbar.is-active-game .gt-right .icon-btn svg {
    width: 15px;
    height: 15px;
  }

  .game-topbar.is-active-game .gt-rules-btn {
    display: none;
  }

  .game-topbar.is-active-game .gt-leave {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    height: 28px;
    min-height: 0;
    padding: 0 10px;
    border-radius: 9px;
    border: 1.5px solid #7c1f35;
    background: linear-gradient(180deg, #d64760 0%, #a32745 100%);
    color: #ffe9e4;
    font-size: 11.5px;
    font-weight: 800;
    line-height: 1;
    box-shadow: 0 2px 0 #571428;
  }

  .game-topbar.is-active-game .gt-leave:active {
    transform: translateY(2px);
    box-shadow: none;
  }

  .game-stage-shell {
    display: block;
    min-height: 0;
  }

  .target-timer {
    top: 56px;
    padding: 5px 12px;
    font-size: 11px;
  }
}

@media (max-width: 370px) and (orientation: portrait) {
  .game-topbar.is-active-game .gt-left {
    gap: 4px;
  }

  .game-topbar.is-active-game .gt-brand {
    gap: 4px;
  }

  .game-topbar.is-active-game .gt-mark {
    width: 30px;
    height: 30px;
    padding-top: 5px;
    font-size: 14.5px;
  }

  .game-topbar.is-active-game .gt-beans {
    padding: 0 6px;
    font-size: 11.5px;
  }

  .game-topbar.is-active-game .gt-leave {
    padding: 0 8px;
    font-size: 11px;
  }
}

</style>
