<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import PlayerSeat from '../components/PlayerSeat.vue'
import FlipCard from '../components/FlipCard.vue'
import DiscardStacks from '../components/DiscardStacks.vue'
import DiscardModal from '../components/DiscardModal.vue'
import ActionTargetPrompt from '../components/ActionTargetPrompt.vue'
import RoundOverModal from '../components/RoundOverModal.vue'
import GameOverModal from '../components/GameOverModal.vue'
import { store, requireAuth, saveLastGame, clearLastGame, syncBeans, toggleSound, handleUnauthorized, toast } from '../store'
import { avatarText, isImageAvatar, getCard } from '../game/cards'
import { playSound } from '../game/audio'
import * as api from '../api'

const route = useRoute()
const router = useRouter()

const gameId = computed(() => String(route.params.id || ''))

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
const localPaused = ref(false)
const reauthBusy = ref(false)

const fx = reactive({ bust: null, seven: null, freeze: null, skip: null, stay: null, shake: false })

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
const canHit = computed(() => isMyTurn.value && state.value?.phase === 'turns' && state.value?.deck_count > 0 && !actionBusy.value)
const canStay = computed(() => isMyTurn.value && state.value?.phase === 'turns' && !actionBusy.value)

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
const topOpponents = computed(() => {
  const cw = clockwiseOpponents.value
  if (playerCount.value === 3) return [cw[1], cw[0]].filter(Boolean)
  return cw
})
const rightOpp = computed(() => clockwiseOpponents.value[0] || null)
const topOpp = computed(() => clockwiseOpponents.value[1] || null)
const leftOpp = computed(() => clockwiseOpponents.value[2] || null)

const roomHost = computed(() => {
  if (!state.value) return null
  return state.value.players.find((p) => p.user_id === state.value.host_user_id) || null
})

const modeLabel = computed(() => {
  const st = state.value
  if (!st) return ''
  if (st.mode === 'ai') return `人机对战 · ${st.players.length} 人桌`
  if (st.phase === 'waiting') return `真人房 · 最多 ${st.max_players} 人`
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

function handleEvents(fresh) {
  for (const e of fresh) {
    if (e.message) feed.value = e.message
    switch (e.type) {
      case 'draw':
        playSound('draw')
        break
      case 'bust':
        playSound('bust')
        // 只有自己爆牌才铺满全屏；AI / 对手爆牌用音效 + 座位状态呈现，避免打断牌桌节奏
        if (e.player_idx === myIdx.value) triggerBust(e.player_idx)
        break
      case 'freeze':
        playSound('freeze')
        // 自己被冻结时铺全屏提示（只跳过下一次行动，不会出局）
        if (e.target_idx === myIdx.value) triggerFreeze(e.owner_idx)
        break
      case 'freeze_skip':
        playSound('freeze')
        triggerSkip(e.player_idx)
        break
      case 'flip_three':
        playSound('flip3')
        break
      case 'second_chance_given':
      case 'second_chance_used':
        playSound('secondChance')
        break
      case 'seven':
        playSound('seven')
        triggerSeven(e.player_idx)
        break
      case 'stay':
        playSound('stay')
        triggerStay(e.player_idx)
        break
      case 'round_end':
        playSound('roundEnd')
        break
      case 'game_over': {
        const won = (state.value?.settlement?.winners || []).some((w) => w.player_idx === myIdx.value)
        playSound(won ? 'win' : 'lose', 0.22)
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
  viewer.value = data.viewer || null
  if (data.viewer) syncBeans(data.viewer)
  syncLastGame(incoming)

  if (initial) {
    lastEventId = incoming.event_seq ?? 0
    feed.value = incoming.phase === 'waiting' ? '等待朋友入座…' : lastMessageOf(incoming)
    return
  }
  if (incoming.phase === 'waiting') {
    lastEventId = incoming.event_seq ?? lastEventId ?? 0
    return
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
  return actionBusy.value || targetBusy.value || roundBusy.value || rematchBusy.value || startBusy.value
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
  if (err.status === 404 || err.status === 403) {
    loadError.value = err.message || '无法进入这局牌'
    return
  }
  feed.value = '网络不太稳定，正在自动重连…'
}

// ------------------------------------------------------------------ 玩家操作
async function doHit() {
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
  if (targetBusy.value || !pendingTargetForMe.value) return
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

async function doRematch() {
  if (rematchBusy.value || !state.value) return
  rematchBusy.value = true
  playSound('click')
  try {
    let data
    if (state.value.mode === 'ai') {
      const count = state.value.ai_count ?? state.value.players.filter((p) => p.is_ai).length ?? 1
      data = await api.createAiGame(count)
    } else {
      data = await api.createRoom(state.value.max_players || 4)
    }
    if (!data || !data.game_id) return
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
  clearDriveTimer()
  window.clearTimeout(bustTimer)
  window.clearTimeout(sevenTimer)
  window.clearTimeout(freezeTimer)
  window.clearTimeout(skipTimer)
  window.clearTimeout(stayTimer)
  window.clearTimeout(shakeTimer)
  actionBusy.value = false
  targetBusy.value = false
  roundBusy.value = false
  rematchBusy.value = false
  startBusy.value = false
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
    const data = await api.getGame(runId)
    if (!alive || mySession !== session || runId !== gameId.value) return
    if (data.game_id !== runId) return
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
  if (store.rulesOpen || store.authOpen || store.leaderboardOpen || discardOpen.value) return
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

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  initGame()
})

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
  clearDriveTimer()
  window.clearTimeout(bustTimer)
  window.clearTimeout(sevenTimer)
  window.clearTimeout(freezeTimer)
  window.clearTimeout(skipTimer)
  window.clearTimeout(stayTimer)
  window.clearTimeout(shakeTimer)
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div class="game-view" :class="{ 'is-ready': isActiveGame, 'is-waiting': isWaiting }">
    <div class="game-bg" aria-hidden="true">
      <div class="gb-glow gb1"></div>
      <div class="gb-glow gb2"></div>
      <div class="gb-pattern"></div>
      <div class="gb-suit gs1">♠</div>
      <div class="gb-suit gs2">♥</div>
      <div class="gb-suit gs3">♣</div>
      <div class="gb-suit gs4">♦</div>
    </div>

    <!-- 顶栏 -->
    <header v-if="state" class="game-topbar">
      <div class="gt-left">
        <button class="icon-btn" type="button" aria-label="返回首页" title="返回首页" @click="leaveGame">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 6l-6 6 6 6" /></svg>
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
      </div>
      <div v-else-if="isWaiting" class="gt-center">
        <span class="gt-pill">等待入座 <b>{{ state.players.length }}/{{ state.max_players }}</b></span>
      </div>

      <div class="gt-right">
        <div v-if="store.user" class="gt-beans" title="我的豆子">
          <span>🫘</span><b>{{ store.user.beans }}</b>
        </div>
        <button class="icon-btn" type="button" aria-label="玩法规则" title="玩法规则" @click="store.rulesOpen = true; playSound('click')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z" /><path d="M4 5.5v16M8 7.5h8M8 11h6" /></svg>
        </button>
        <button class="icon-btn" type="button" :aria-label="store.soundOn ? '关闭音效' : '开启音效'" :title="store.soundOn ? '音效：开' : '音效：关'" @click="toggleSound">
          <svg v-if="store.soundOn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5v5h3.5L12 18V6L7.5 9.5z" fill="currentColor" /><path d="M15.5 9a4.2 4.2 0 0 1 0 6M18.2 6.5a8 8 0 0 1 0 11" /></svg>
          <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5v5h3.5L12 18V6L7.5 9.5z" fill="currentColor" /><path d="m16 9.5 5 5m0-5-5 5" /></svg>
        </button>
        <button class="btn btn-sm btn-ghost gt-leave" type="button" @click="leaveGame">退出</button>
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
        <p class="w-sub">把房间码发给朋友，人齐后由房主发牌。至少 2 人、最多 {{ state.max_players }} 人。</p>

        <button class="room-code-box" type="button" title="点击复制房间码" @click="copyCode">
          <span class="rc-chars">
            <span v-for="(ch, i) in state.join_code" :key="i" class="rc-char">{{ ch }}</span>
          </span>
          <span class="rc-copy">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="8" width="11" height="12" rx="2" /><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h2" /></svg>
            {{ codeCopied ? '已复制！' : '点击复制房间码' }}
          </span>
        </button>

        <div class="w-seats" :style="{ '--seat-count': state.max_players }">
          <div
            v-for="n in state.max_players"
            :key="n"
            class="w-seat"
            :class="{
              empty: !state.players[n - 1],
              me: state.players[n - 1] && state.players[n - 1].user_id === store.user?.id,
              host: state.players[n - 1] && state.players[n - 1].user_id === state.host_user_id,
            }"
          >
            <template v-if="state.players[n - 1]">
              <span class="w-avatar">
                <img v-if="isImageAvatar(state.players[n - 1].avatar)" :src="state.players[n - 1].avatar" :alt="state.players[n - 1].name" />
                <template v-else>{{ avatarText(state.players[n - 1].avatar, state.players[n - 1].name, state.players[n - 1].is_ai) }}</template>
              </span>
              <b :title="state.players[n - 1].name">{{ state.players[n - 1].name }}</b>
              <small>
                {{ state.players[n - 1].user_id === state.host_user_id ? '房主' : '已入座' }}
                <template v-if="state.players[n - 1].user_id === store.user?.id"> · 你</template>
              </small>
            </template>
            <template v-else>
              <span class="w-empty-plus">+</span>
              <b>等待加入</b>
              <small>席位 {{ n }}</small>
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
          <button class="btn btn-ghost w-leave-btn" type="button" @click="leaveGame">先离开一下</button>
        </div>

        <p class="w-tip">💡 朋友只需打开首页 → 开始游戏 → 与真人对战 → 输入上方房间码即可入座</p>
      </section>
    </main>

    <!-- 牌桌主界面 -->
    <div v-else-if="isActiveGame && state" class="game-stage-shell">
      <div class="table-stage" :class="[`players-${playerCount}`, { 'is-shaking': fx.shake }]">
        <!-- 4 人：麻将桌位 -->
        <template v-if="playerCount === 4">
          <div v-if="leftOpp" class="slot slot-left">
            <PlayerSeat :player="leftOpp" :viewer-idx="myIdx" size="sm" />
          </div>
          <div v-if="topOpp" class="slot slot-top">
            <PlayerSeat :player="topOpp" :viewer-idx="myIdx" />
          </div>
          <div v-if="rightOpp" class="slot slot-right">
            <PlayerSeat :player="rightOpp" :viewer-idx="myIdx" size="sm" />
          </div>
        </template>

        <!-- 2 / 3 人：对面 / 斗地主式 -->
        <template v-else>
          <div class="top-row" :class="`count-${playerCount}`">
            <PlayerSeat v-for="p in topOpponents" :key="p.seat" :player="p" :viewer-idx="myIdx" />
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
                  <div class="deck-stack" :class="{ empty: state.deck_count === 0 }">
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

        <!-- 自己 -->
        <div class="slot slot-me">
          <PlayerSeat :player="myPlayer" :viewer-idx="myIdx" variant="viewer" size="lg">
            <template #controls>
              <div class="controls-card" :class="{ 'my-turn': isMyTurn }">
                <div class="ctrl-top">
                  <div class="ctrl-potential">
                    <span>{{ isMyTurn ? '现在停牌可锁定' : '本轮当前' }}</span>
                    <b>+{{ myPlayer?.round_score ?? 0 }}</b>
                  </div>
                  <div class="ctrl-risk">
                    <div class="risk-head">
                      <span>{{ riskLabelText }}</span>
                      <b :class="`lvl-${riskLevel}`">{{ riskPct }}%</b>
                    </div>
                    <div class="risk-bar">
                      <i :class="`lvl-${riskLevel}`" :style="{ width: `${riskPct}%` }"></i>
                    </div>
                  </div>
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
          </PlayerSeat>
        </div>
      </div>
    </div>

    <!-- 行动卡选目标 -->
    <ActionTargetPrompt
      v-if="state && pendingTargetForMe"
      :awaiting="pendingTarget"
      :state="state"
      :viewer-idx="myIdx"
      :busy="targetBusy"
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
  opacity: 0.72;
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

.w-leave-btn {
  padding: 8px 18px;
  font-size: 15px;
  border-radius: 11px;
}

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

.table-stage.players-2,
.table-stage.players-3 {
  grid-template-areas:
    'top'
    'center'
    'me';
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

/* 4 人麻将位 */
.table-stage.players-4 {
  grid-template-columns: minmax(196px, 262px) minmax(0, 1fr) minmax(196px, 262px);
  grid-template-rows: auto minmax(0, 1fr) auto;
  grid-template-areas:
    'left top right'
    'left center right'
    'me me me';
  column-gap: clamp(9px, 1.5vw, 20px);
  row-gap: 4px;
}

.players-4 .slot-left {
  grid-area: left;
  align-self: center;
  min-width: 0;
}

.players-4 .slot-top {
  grid-area: top;
  justify-self: center;
  width: 100%;
  max-width: 520px;
  min-width: 0;
}

.players-4 .slot-right {
  grid-area: right;
  align-self: center;
  min-width: 0;
}

.players-4 .slot-me {
  grid-area: me;
  max-width: 1080px;
}

.players-4 .center-table {
  width: min(100%, 520px);
}

.players-3 .center-table {
  width: min(100%, 640px);
}

.players-2 .center-table {
  width: min(100%, 660px);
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

  .deck-stack {
    --deck-cw: 56px;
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

/* 移动端与平板：自然滚动布局 */
@media (max-width: 900px) {
  .game-topbar {
    position: sticky;
    top: 0;
    height: 54px;
    padding: 0 10px;
  }

  .gt-center {
    order: 3;
    flex: 1 1 100%;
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
  .table-stage.players-4 {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
    padding: 10px 10px 20px;
    max-width: 680px;
    margin: 0 auto;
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

  .players-4 .slot-top {
    order: 1;
    max-width: none;
  }

  .players-4 .slot-left {
    order: 2;
  }

  .players-4 .slot-right {
    order: 3;
  }

  .players-4 .slot-left,
  .players-4 .slot-right {
    width: 100%;
  }

  .slot-center {
    order: 4;
    width: 100%;
  }

  .slot-me {
    order: 5;
    max-width: none;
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
    gap: 16px;
    margin-top: 8px;
  }

  .felt-status {
    margin-top: 8px;
    padding-top: 7px;
  }

  .controls-card {
    padding: 11px 12px 10px;
  }

  .act-btn {
    min-height: 50px;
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
    padding: 10px 10px 9px;
  }

  .felt-main {
    gap: 10px;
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
</style>
