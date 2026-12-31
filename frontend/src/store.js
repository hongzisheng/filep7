import { reactive } from 'vue'
import * as api from './api'
import { playSound, setSoundEnabled, setMusicEnabled, setSpeechEnabled, setMusicSong } from './game/audio'

function loadJSON(key, fallback) {
  try {
    const raw = localStorage.getItem(key)
    return raw ? JSON.parse(raw) : fallback
  } catch (err) {
    return fallback
  }
}

export const store = reactive({
  token: localStorage.getItem('f7_token') || '',
  user: null,
  soundOn: localStorage.getItem('f7_sound') !== 'off',
  musicOn: localStorage.getItem('f7_music') !== 'off',
  speechOn: localStorage.getItem('f7_speech') !== 'off',
  authOpen: false,
  authMessage: '',
  authResolve: null,
  rulesOpen: false,
  leaderboardOpen: false,
  settingsOpen: false,
  unreadChat: { total: 0, friends: {}, games: {} },
  lastGame: loadJSON('f7_last_game', null),
  toasts: [],
})

api.setAuthToken(store.token)
setSoundEnabled(store.soundOn)
setMusicEnabled(store.musicOn)
setSpeechEnabled(store.speechOn)
setMusicSong(localStorage.getItem('f7_music_song') || 'default')

export function applyCosmetics(user) {
  const eq = user?.equipped || {}
  const card = eq.card || localStorage.getItem('f7_card_skin') || 'default'
  const music = eq.music || localStorage.getItem('f7_music_song') || 'default'
  const table = eq.table || localStorage.getItem('f7_table_skin') || 'default'
  try {
    document.documentElement.dataset.cardSkin = card
    document.documentElement.dataset.tableSkin = table
  } catch (err) { /* ignore */ }
  setMusicSong(music)
}

export function saveEquipped(equipped) {
  if (store.user) store.user.equipped = { ...(store.user.equipped || {}), ...equipped }
  try {
    if (equipped?.card) localStorage.setItem('f7_card_skin', equipped.card)
    if (equipped?.music) localStorage.setItem('f7_music_song', equipped.music)
    if (equipped?.table) localStorage.setItem('f7_table_skin', equipped.table)
  } catch (err) { /* ignore */ }
  applyCosmetics(store.user)
}

applyCosmetics(null)

let toastSeq = 0

export function toast(message, type = 'info', duration = 3200) {
  toastSeq += 1
  const id = toastSeq
  store.toasts.push({ id, message, type })
  if (store.toasts.length > 4) store.toasts.shift()
  window.setTimeout(() => dismissToast(id), duration)
  return id
}

export function dismissToast(id) {
  const idx = store.toasts.findIndex((t) => t.id === id)
  if (idx >= 0) store.toasts.splice(idx, 1)
}

export function applySession(token, user) {
  store.token = token
  store.user = user
  api.setAuthToken(token)
  localStorage.setItem('f7_token', token)
  applyCosmetics(user)
}

export function clearLastGame() {
  store.lastGame = null
  localStorage.removeItem('f7_last_game')
}

export function saveLastGame(game) {
  store.lastGame = game
  try {
    localStorage.setItem('f7_last_game', JSON.stringify(game))
  } catch (err) {
    /* 忽略隐私模式下的存储失败 */
  }
}

export function clearSessionLocal({ keepLastGame = false } = {}) {
  store.token = ''
  store.user = null
  store.authOpen = false
  store.authResolve = null
  store.unreadChat = { total: 0, friends: {}, games: {} }
  api.setAuthToken('')
  localStorage.removeItem('f7_token')
  if (!keepLastGame) clearLastGame()
}

export async function initSession() {
  if (!store.token) return
  try {
    const data = await api.fetchMe()
    store.user = data.user
    applyCosmetics(data.user)
  } catch (err) {
    if (err.status === 401) clearSessionLocal()
  }
}

export function openAuth(message = '') {
  store.authMessage = message
  store.authOpen = true
  if (store.authResolve) {
    const prev = store.authResolve
    store.authResolve = null
    prev(false)
  }
  return new Promise((resolve) => {
    store.authResolve = resolve
  })
}

export function finishAuth(success) {
  store.authOpen = false
  const resolve = store.authResolve
  store.authResolve = null
  if (resolve) resolve(!!success)
}

export function closeAuth() {
  finishAuth(false)
}

export async function requireAuth(message = '') {
  if (store.user && store.token) return true
  return openAuth(message || '登录后即可入座，每日首次登录自动到账 200 豆子')
}

export async function submitAuth({ nickname, pin }) {
  const data = await api.login(nickname, pin)
  applySession(data.token, data.user)
  clearLastGame()
  if (data.daily_claimed) {
    toast(`欢迎${data.is_new ? '加入' : '回来'}，${data.user.nickname}！每日豆子 +${data.daily_amount || 200} 已到账`, 'bean', 4200)
    playSound('bean')
  } else {
    toast(`欢迎回来，${data.user.nickname}！`, 'success')
  }
  if (data.diamond_claimed && data.diamond_amount) {
    toast(`今日登录任务 +${data.diamond_amount} 钻石已到账`, 'success', 3800)
  }
  finishAuth(true)
  return data
}

export async function refreshMe() {
  if (!store.token) return null
  try {
    const data = await api.fetchMe()
    store.user = data.user
    applyCosmetics(data.user)
    return data.user
  } catch (err) {
    if (err.status === 401) clearSessionLocal()
    return null
  }
}

export async function claimDaily() {
  if (!store.token) {
    await requireAuth('登录后即可领取每日 200 豆子')
    return null
  }
  try {
    const data = await api.claimDaily()
    store.user = data.user
    if (data.claimed) {
      playSound('bean')
      toast(`每日豆子 +${data.amount} 到账！今天也手气爆棚`, 'bean', 3800)
    } else {
      toast('今天的豆子已经领过啦，明天再来！', 'info')
    }
    return data
  } catch (err) {
    if (err.status === 401) clearSessionLocal()
    else toast(err.message || '领取失败，请稍后再试', 'error')
    return null
  }
}

export async function doLogout() {
  const token = store.token
  if (token) {
    try {
      await api.logout()
    } catch (err) {
      /* 即使网络失败也在本地退出 */
    }
  }
  clearSessionLocal()
  toast('已退出登录，牌桌会一直等你回来', 'info')
}

export async function updateProfile(patch) {
  try {
    const data = await api.updateProfile(patch)
    store.user = data.user
    applyCosmetics(data.user)
    return data.user
  } catch (err) {
    if (err.status === 401) clearSessionLocal()
    throw err
  }
}

export async function uploadAvatar(dataUrl) {
  try {
    const data = await api.uploadAvatar(dataUrl)
    store.user = data.user
    return data.user
  } catch (err) {
    if (err.status === 401) clearSessionLocal()
    throw err
  }
}

export function toggleSound() {
  store.soundOn = !store.soundOn
  setSoundEnabled(store.soundOn)
  try {
    localStorage.setItem('f7_sound', store.soundOn ? 'on' : 'off')
  } catch (err) {
    /* ignore */
  }
  if (store.soundOn) playSound('click')
}

export function toggleMusic() {
  store.musicOn = !store.musicOn
  setMusicEnabled(store.musicOn)
  try {
    localStorage.setItem('f7_music', store.musicOn ? 'on' : 'off')
  } catch (err) {
    /* ignore */
  }
  if (store.musicOn) playSound('click')
}

export function toggleSpeech() {
  store.speechOn = !store.speechOn
  setSpeechEnabled(store.speechOn)
  try {
    localStorage.setItem('f7_speech', store.speechOn ? 'on' : 'off')
  } catch (err) {
    /* ignore */
  }
  playSound('click')
}

export function syncBeans(viewer) {
  if (viewer && store.user) {
    if (typeof viewer.beans === 'number') store.user.beans = viewer.beans
    if (typeof viewer.diamonds === 'number') store.user.diamonds = viewer.diamonds
    if (viewer.character_id) store.user.character_id = viewer.character_id
    if (typeof viewer.calc_active === 'boolean') store.user.calc_active = viewer.calc_active
    if (typeof viewer.calc_expires_at !== 'undefined') store.user.calc_expires_at = viewer.calc_expires_at
  }
}

export function handleUnauthorized() {
  if (store.token || store.user) {
    clearSessionLocal()
    toast('登录状态已失效，请重新登录', 'error')
  }
}
