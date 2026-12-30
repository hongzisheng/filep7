// 与 Flask 后端通信的统一封装

let authToken = ''

export function setAuthToken(token) {
  authToken = token || ''
}

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request(path, { method = 'GET', body, auth = true } = {}) {
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth && authToken) headers.Authorization = `Bearer ${authToken}`
  let resp
  try {
    resp = await fetch(`/api${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch (err) {
    throw new ApiError('网络开小差了，请检查连接后再试', 0)
  }
  let payload = null
  try {
    payload = await resp.json()
  } catch (err) {
    payload = null
  }
  if (!resp.ok) {
    const message = (payload && payload.error) || `请求失败（${resp.status}）`
    throw new ApiError(message, resp.status)
  }
  return payload
}

// 账户
export const login = (nickname, pin) => request('/auth/login', { method: 'POST', body: { nickname, pin }, auth: false })
export const fetchMe = () => request('/auth/me')
export const claimDaily = () => request('/auth/daily-claim', { method: 'POST', body: {} })
export const logout = () => request('/auth/logout', { method: 'POST', body: {} })
export const fetchLeaderboard = () => request('/leaderboard', { auth: false })

// 个人中心
export const fetchProfile = () => request('/profile')
export const updateProfile = (patch) => request('/profile', { method: 'PATCH', body: patch })
export const uploadAvatar = (image) => request('/profile/avatar', { method: 'POST', body: { image } })

// 对局
export const createAiGame = (aiCount) => request('/games/ai', { method: 'POST', body: { ai_count: aiCount } })
export const getGame = (id) => request(`/games/${id}`)
export const gameHit = (id) => request(`/games/${id}/hit`, { method: 'POST', body: {} })
export const gameStay = (id) => request(`/games/${id}/stay`, { method: 'POST', body: {} })
export const gameTarget = (id, targetIdx) => request(`/games/${id}/target`, { method: 'POST', body: { target_idx: targetIdx } })
export const gameAdvance = (id) => request(`/games/${id}/advance`, { method: 'POST', body: {} })
export const gameNextRound = (id) => request(`/games/${id}/next-round`, { method: 'POST', body: {} })

// 在线房间
export const createRoom = (maxPlayers = 4) => request('/rooms', { method: 'POST', body: { max_players: maxPlayers } })
export const joinRoom = (code) => request('/rooms/join', { method: 'POST', body: { code } })
export const startRoom = (id) => request(`/games/${id}/start`, { method: 'POST', body: {} })
