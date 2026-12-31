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
export const heartbeat = () => request('/heartbeat', { method: 'POST', body: {} })
export const fetchLeaderboard = (type = 'beans') => request(`/leaderboard?type=${encodeURIComponent(type)}`, { auth: false })

// 个人中心
export const fetchProfile = () => request('/profile')
// 用 POST 兼容内网穿透代理（部分代理会直接断开 PATCH 请求）
export const updateProfile = (patch) => request('/profile', { method: 'POST', body: patch })
export const uploadAvatar = (image) => request('/profile/avatar', { method: 'POST', body: { image } })

// 好友与房间邀请
export const fetchFriends = () => request('/friends')
export const searchFriends = (query) => request('/friends/search', { method: 'POST', body: { query } })
export const sendFriendRequest = (userId) => request('/friends/request', { method: 'POST', body: { user_id: userId } })
export const acceptFriendRequest = (userId) => request('/friends/accept', { method: 'POST', body: { user_id: userId } })
export const rejectFriendRequest = (userId) => request('/friends/reject', { method: 'POST', body: { user_id: userId } })
export const cancelFriendRequest = (userId) => request('/friends/cancel', { method: 'POST', body: { user_id: userId } })
export const removeFriend = (userId) => request('/friends/remove', { method: 'POST', body: { user_id: userId } })
export const fetchRoomInvites = () => request('/rooms/invites')
export const inviteFriendToRoom = (gameId, friendId) =>
  request(`/rooms/${gameId}/invite`, { method: 'POST', body: { friend_id: friendId } })
export const respondRoomInvite = (inviteId, accept) =>
  request(`/rooms/invites/${inviteId}/respond`, { method: 'POST', body: { accept } })

// 角色祈愿与每日任务
export const fetchGacha = () => request('/gacha')
export const gachaPull = (count, banner) => request('/gacha/pull', { method: 'POST', body: { count, banner } })
export const fetchTasks = () => request('/tasks')
export const claimTask = (taskKey) => request('/tasks/claim', { method: 'POST', body: { task_key: taskKey } })
export const fetchCharacters = () => request('/characters')
export const giveGift = (characterId, giftId) => request('/characters/gift', { method: 'POST', body: { character_id: characterId, gift_id: giftId } })
export const setCharacterPose = (characterId, pose) => request('/characters/pose', { method: 'POST', body: { character_id: characterId, pose } })
export const setCharacterSkin = (characterId, skin) => request('/characters/skin', { method: 'POST', body: { character_id: characterId, skin } })

// 紫阶外观背包与装备
export const fetchBag = () => request('/bag')
export const equipItem = (category, itemId) =>
  request('/bag/equip', { method: 'POST', body: { category, item_id: itemId } })
export const useCalculator = (itemId) =>
  request('/bag/use', { method: 'POST', body: { item_id: itemId } })

// 聊天：好友私聊与对局聊天
export const sendChat = (scope, payload) =>
  request('/chat/send', { method: 'POST', body: { scope, ...payload } })
export const fetchFriendChat = (friendId, after = 0) =>
  request(`/chat/friend/${friendId}?after=${after}`)
export const fetchGameChat = (gameId, after = 0) =>
  request(`/chat/game/${gameId}?after=${after}`)
export const fetchChatUnread = () => request('/chat/unread')
export const markChatRead = (scope, roomKey) =>
  request('/chat/read', { method: 'POST', body: { scope, room_key: roomKey } })

// 对局
export const createAiGame = (aiCount, difficulty = 'skilled') => request('/games/ai', { method: 'POST', body: { ai_count: aiCount, difficulty } })
export const getGame = (id) => request(`/games/${id}`)
export const gameHit = (id) => request(`/games/${id}/hit`, { method: 'POST', body: {} })
export const gameStay = (id) => request(`/games/${id}/stay`, { method: 'POST', body: {} })
export const gameTarget = (id, targetIdx) => request(`/games/${id}/target`, { method: 'POST', body: { target_idx: targetIdx } })
export const gameAdvance = (id) => request(`/games/${id}/advance`, { method: 'POST', body: {} })
export const gameNextRound = (id) => request(`/games/${id}/next-round`, { method: 'POST', body: {} })
export const gameResume = (id) => request(`/games/${id}/resume`, { method: 'POST', body: {} })
export const gamePause = (id) => request(`/games/${id}/pause`, { method: 'POST', body: {} })
export const gameQuit = (id) => request(`/games/${id}/quit`, { method: 'POST', body: {} })
export const fetchResumableGame = () => request('/games/resumable')

// 在线房间
export const createRoom = (maxPlayers = 4, aiCount = 0, difficulty = 'skilled') => request('/rooms', { method: 'POST', body: { max_players: maxPlayers, ai_count: aiCount, difficulty } })
export const joinRoom = (code) => request('/rooms/join', { method: 'POST', body: { code } })
export const startRoom = (id) => request(`/games/${id}/start`, { method: 'POST', body: {} })
export const dismissRoom = (id) => request(`/rooms/${id}/dismiss`, { method: 'POST', body: {} })
export const setRoomAiSeats = (id, aiCount, difficulty) => request(`/rooms/${id}/ai-seats`, {
  method: 'POST',
  body: difficulty ? { ai_count: aiCount, difficulty } : { ai_count: aiCount },
})
