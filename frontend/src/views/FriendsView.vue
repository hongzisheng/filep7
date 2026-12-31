<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import SiteHeader from '../components/SiteHeader.vue'
import CloseViewButton from '../components/CloseViewButton.vue'
import RankBadge from '../components/RankBadge.vue'
import ChatPanel from '../components/ChatPanel.vue'
import { store, requireAuth, updateProfile, handleUnauthorized, toast } from '../store'
import { avatarInfo } from '../game/cards'
import { playSound } from '../game/audio'
import * as api from '../api'

const router = useRouter()

const loading = ref(false)
const loadError = ref('')
const me = ref(null)
const friends = ref([])
const incoming = ref([])
const outgoing = ref([])
const onlineCount = ref(0)

const tab = ref('list')
const query = ref('')
const searching = ref(false)
const searchResults = ref([])
const searchDone = ref(false)
const searchError = ref('')
const busyId = ref('')
const sigDraft = ref('')
const sigBusy = ref(false)
const sigError = ref('')
const chatFriend = ref(null)

const loggedIn = computed(() => !!(store.user && store.token))
const myAvatar = computed(() => avatarInfo(store.user?.avatar, store.user?.nickname))
const sigDirty = computed(() => sigDraft.value.trim() !== (store.user?.signature || ''))
const sigTooLong = computed(() => sigDraft.value.trim().length > 60)

function friendAvatar(person) {
  return avatarInfo(person.avatar, person.nickname)
}

function onError(err, fallback) {
  if (err?.status === 401) handleUnauthorized()
  else toast(err?.message || fallback, 'error')
  playSound('error')
}

async function loadFriends(silent = false) {
  if (!store.token) return
  if (!silent) loading.value = true
  loadError.value = ''
  try {
    const data = await api.fetchFriends()
    me.value = data.me
    friends.value = data.friends || []
    incoming.value = data.incoming || []
    outgoing.value = data.outgoing || []
    onlineCount.value = data.online_count || 0
    if (store.user) {
      store.user.signature = data.me?.signature || ''
      store.user.rank = data.me?.rank || store.user.rank
    }
  } catch (err) {
    if (!silent) onError(err, '好友列表加载失败')
    else loadError.value = err?.message || ''
  } finally {
    loading.value = false
  }
}

async function saveSignature() {
  if (sigBusy.value || !sigDirty.value) return
  const text = sigDraft.value.trim()
  if (text.length > 60) {
    sigError.value = '个性签名最多 60 个字'
    return
  }
  sigBusy.value = true
  sigError.value = ''
  playSound('click')
  try {
    const user = await updateProfile({ signature: text })
    sigDraft.value = user.signature || ''
    toast('个性签名已更新', 'success')
  } catch (err) {
    if (err?.status === 401) handleUnauthorized()
    else {
      sigError.value = err?.message || '签名保存失败'
      playSound('error')
    }
  } finally {
    sigBusy.value = false
  }
}

async function onSearch() {
  const q = query.value.trim()
  if (!q) {
    searchResults.value = []
    searchDone.value = false
    searchError.value = ''
    return
  }
  searching.value = true
  searchError.value = ''
  playSound('click')
  try {
    const data = await api.searchFriends(q)
    searchResults.value = data.results || []
    searchDone.value = true
    if (!searchResults.value.length) searchError.value = '没有找到匹配的玩家，试试输入对方的牌桌 ID'
  } catch (err) {
    onError(err, '搜索失败，请稍后再试')
  } finally {
    searching.value = false
  }
}

async function act(key, userId, fn, successMsg) {
  if (busyId.value) return
  busyId.value = key
  playSound('click')
  try {
    await fn(userId)
    toast(successMsg, 'success')
    if (searchDone.value) await onSearch()
    await loadFriends(true)
  } catch (err) {
    onError(err, '操作失败，请稍后再试')
  } finally {
    busyId.value = ''
  }
}

function onLoginClick() {
  playSound('click')
  requireAuth('登录后即可添加好友、查看在线状态并邀请好友入座')
}

function openChat(person) {
  playSound('click')
  chatFriend.value = person
}

function friendUnread(id) {
  return store.unreadChat?.friends?.[String(id)] || 0
}

let pollTimer = null

watch(() => store.user?.id, (id, old) => {
  if (id) {
    sigDraft.value = store.user?.signature || ''
    if (id !== old) loadFriends()
  } else {
    me.value = null
    friends.value = []
    incoming.value = []
    outgoing.value = []
    searchResults.value = []
    searchDone.value = false
  }
})

onMounted(() => {
  if (store.user) {
    sigDraft.value = store.user.signature || ''
    loadFriends()
  }
  pollTimer = window.setInterval(() => loadFriends(true), 20000)
})

onBeforeUnmount(() => window.clearInterval(pollTimer))
</script>

<template>
  <div class="friends-view">
    <SiteHeader />
    <div class="fr-bg" aria-hidden="true">
      <div class="fr-glow g1"></div>
      <div class="fr-glow g2"></div>
      <div class="fr-dots"></div>
    </div>

    <main class="fr-main">
      <div class="fr-heading">
        <div>
          <span class="fr-kicker">FRIENDS & RANKED</span>
          <h1>好友</h1>
          <p>按 ID 找到牌友，看看在线状态和个性签名，开房时一键邀请入座。</p>
        </div>
        <div class="fr-head-actions">
          <CloseViewButton />
          <button class="btn btn-ink btn-sm" type="button" @click="loadFriends(); playSound('click')">
            刷新状态
          </button>
        </div>
      </div>

      <section v-if="!loggedIn" class="guest-card">
        <div class="guest-icon" aria-hidden="true">🤝</div>
        <h2>登录后开启好友列表</h2>
        <p>输入昵称和 4 位口令即可登录，和好友一起开真人房、攒排位胜点。</p>
        <button class="btn btn-coral" type="button" @click="onLoginClick">登录 / 注册</button>
      </section>

      <template v-else>
        <div class="fr-grid">
          <!-- 左：我的名片 + 添加好友 -->
          <div class="fr-left">
            <section class="fr-panel me-panel">
              <header class="fr-panel-head">
                <span class="fr-kicker">MY CARD</span>
                <h3>我的名片</h3>
              </header>
              <div class="me-row">
                <span class="me-avatar">
                  <img v-if="myAvatar.kind === 'image'" :src="myAvatar.src" :alt="store.user.nickname" />
                  <template v-else>{{ myAvatar.text }}</template>
                </span>
                <div class="me-info">
                  <div class="me-name-row">
                    <b>{{ store.user.nickname }}</b>
                    <span class="me-id">ID {{ store.user.id }}</span>
                  </div>
                  <RankBadge :rank="store.user.rank" :size="46" show-label />
                  <p class="me-sig">{{ store.user.signature || '还没有设置个性签名' }}</p>
                </div>
              </div>
              <div class="sig-form">
                <label class="sig-label" for="friend-signature">个性签名</label>
                <div class="sig-input-row">
                  <input
                    id="friend-signature"
                    v-model="sigDraft"
                    class="text-input"
                    type="text"
                    maxlength="60"
                    placeholder="写一句你的牌桌宣言…"
                    @keyup.enter="saveSignature"
                  />
                  <button class="btn btn-sm btn-primary" type="button" :disabled="sigBusy || !sigDirty || sigTooLong" @click="saveSignature">
                    {{ sigBusy ? '保存中…' : '保存' }}
                  </button>
                </div>
                <small class="sig-count" :class="{ over: sigTooLong }">{{ sigDraft.trim().length }}/60</small>
                <p v-if="sigError" class="inline-error">{{ sigError }}</p>
              </div>
            </section>

            <section class="fr-panel add-panel">
              <header class="fr-panel-head">
                <span class="fr-kicker">ADD FRIEND</span>
                <h3>添加好友</h3>
              </header>
              <p class="fr-hint">输入对方的牌桌 ID（如 <b>3</b>）精确查找，也可以输入昵称搜索。</p>
              <form class="search-row" novalidate @submit.prevent="onSearch">
                <input
                  v-model="query"
                  class="text-input"
                  type="text"
                  maxlength="20"
                  placeholder="输入玩家 ID 或昵称"
                  @input="searchDone = false; searchError = ''"
                />
                <button class="btn btn-sm btn-cyan" type="submit" :disabled="searching">
                  {{ searching ? '查找中…' : '搜索' }}
                </button>
              </form>
              <p v-if="searchError" class="fr-empty-search">{{ searchError }}</p>
              <div v-if="searchResults.length" class="result-list">
                <div v-for="p in searchResults" :key="p.id" class="person-row">
                  <span class="p-avatar" :class="{ online: p.online }">
                    <img v-if="friendAvatar(p).kind === 'image'" :src="friendAvatar(p).src" :alt="p.nickname" />
                    <template v-else>{{ friendAvatar(p).text }}</template>
                    <i class="online-dot" :class="{ on: p.online }"></i>
                  </span>
                  <div class="p-info">
                    <div class="p-name-row">
                      <b>{{ p.nickname }}</b>
                      <small class="p-id">ID {{ p.id }}</small>
                      <span class="status-tag" :class="{ on: p.online }">{{ p.online ? '在线' : '离线' }}</span>
                    </div>
                    <p class="p-sig">{{ p.signature || '这家伙很懒，没留下签名' }}</p>
                    <RankBadge :rank="p.rank" :size="26" show-label />
                  </div>
                  <button
                    v-if="p.relation === 'none'"
                    class="btn btn-sm btn-primary p-act"
                    type="button"
                    :disabled="!!busyId"
                    @click="act(`req-${p.id}`, p.id, api.sendFriendRequest, '好友申请已发送')"
                  >加好友</button>
                  <button
                    v-else-if="p.relation === 'incoming'"
                    class="btn btn-sm btn-primary p-act"
                    type="button"
                    :disabled="!!busyId"
                    @click="act(`acc-${p.id}`, p.id, api.acceptFriendRequest, '已添加为好友')"
                  >接受</button>
                  <span v-else class="p-rel">{{ { friend: '已是好友', outgoing: '申请中', self: '我自己' }[p.relation] || '' }}</span>
                </div>
              </div>
            </section>
          </div>

          <!-- 右：好友列表 & 申请 -->
          <section class="fr-panel list-panel">
            <div class="list-head">
              <div class="tabs" role="tablist">
                <button
                  class="tab-btn"
                  :class="{ active: tab === 'list' }"
                  type="button"
                  role="tab"
                  :aria-selected="tab === 'list'"
                  @click="tab = 'list'; playSound('click')"
                >
                  好友 <b>{{ friends.length }}</b>
                  <em class="online-count">{{ onlineCount }} 在线</em>
                </button>
                <button
                  class="tab-btn"
                  :class="{ active: tab === 'requests' }"
                  type="button"
                  role="tab"
                  :aria-selected="tab === 'requests'"
                  @click="tab = 'requests'; playSound('click')"
                >
                  好友申请 <b>{{ incoming.length + outgoing.length }}</b>
                </button>
              </div>
            </div>

            <div v-if="loading && !friends.length" class="fr-state"><i class="spinner"></i>正在读取好友名单…</div>
            <div v-else-if="loadError" class="fr-state error">{{ loadError }}</div>

            <template v-else-if="tab === 'list'">
              <div v-if="!friends.length" class="fr-state">
                <span class="fr-state-icon">🫶</span>
                <b>还没有好友</b>
                <p>在左侧输入朋友的牌桌 ID 搜索并添加，开真人房时就能直接邀请啦。</p>
              </div>
              <div v-else class="person-list">
                <div v-for="p in friends" :key="p.id" class="person-row">
                  <span class="p-avatar" :class="{ online: p.online }">
                    <img v-if="friendAvatar(p).kind === 'image'" :src="friendAvatar(p).src" :alt="p.nickname" />
                    <template v-else>{{ friendAvatar(p).text }}</template>
                    <i class="online-dot" :class="{ on: p.online }"></i>
                  </span>
                  <div class="p-info">
                    <div class="p-name-row">
                      <b>{{ p.nickname }}</b>
                      <small class="p-id">ID {{ p.id }}</small>
                      <span class="status-tag" :class="{ on: p.online }">{{ p.online ? '在线' : '离线' }}</span>
                    </div>
                    <p class="p-sig">{{ p.signature || '还没有个性签名' }}</p>
                    <RankBadge :rank="p.rank" :size="26" show-label />
                  </div>
                  <div class="p-actions">
                    <button class="btn btn-sm btn-cyan p-chat" type="button" @click="openChat(p)">
                      💬 聊天<i v-if="friendUnread(p.id)" class="p-unread">{{ friendUnread(p.id) }}</i>
                    </button>
                    <button
                      class="btn btn-sm btn-ghost p-remove"
                      type="button"
                      :disabled="!!busyId"
                      title="删除好友"
                      @click="act(`rm-${p.id}`, p.id, api.removeFriend, '已删除好友')"
                    >删除</button>
                  </div>
                </div>
              </div>
            </template>

            <template v-else>
              <div v-if="!incoming.length && !outgoing.length" class="fr-state">
                <span class="fr-state-icon">✉️</span>
                <b>暂无待处理的好友申请</b>
                <p>添加好友后，对方确认即可互加。</p>
              </div>
              <div v-else class="person-list">
                <div v-for="p in incoming" :key="`in-${p.id}`" class="person-row">
                  <span class="p-avatar" :class="{ online: p.online }">
                    <img v-if="friendAvatar(p).kind === 'image'" :src="friendAvatar(p).src" :alt="p.nickname" />
                    <template v-else>{{ friendAvatar(p).text }}</template>
                    <i class="online-dot" :class="{ on: p.online }"></i>
                  </span>
                  <div class="p-info">
                    <div class="p-name-row">
                      <b>{{ p.nickname }}</b>
                      <small class="p-id">ID {{ p.id }}</small>
                      <span class="req-tag">申请加你为好友</span>
                    </div>
                    <p class="p-sig">{{ p.signature || '还没有个性签名' }}</p>
                  </div>
                  <div class="p-actions">
                    <button class="btn btn-sm btn-primary" type="button" :disabled="!!busyId"
                      @click="act(`acc-${p.id}`, p.id, api.acceptFriendRequest, '已添加为好友')">接受</button>
                    <button class="btn btn-sm btn-ghost" type="button" :disabled="!!busyId"
                      @click="act(`rej-${p.id}`, p.id, api.rejectFriendRequest, '已忽略申请')">拒绝</button>
                  </div>
                </div>
                <div v-for="p in outgoing" :key="`out-${p.id}`" class="person-row">
                  <span class="p-avatar" :class="{ online: p.online }">
                    <img v-if="friendAvatar(p).kind === 'image'" :src="friendAvatar(p).src" :alt="p.nickname" />
                    <template v-else>{{ friendAvatar(p).text }}</template>
                    <i class="online-dot" :class="{ on: p.online }"></i>
                  </span>
                  <div class="p-info">
                    <div class="p-name-row">
                      <b>{{ p.nickname }}</b>
                      <small class="p-id">ID {{ p.id }}</small>
                      <span class="req-tag out">等待对方确认</span>
                    </div>
                    <p class="p-sig">{{ p.signature || '还没有个性签名' }}</p>
                  </div>
                  <button class="btn btn-sm btn-ghost p-remove" type="button" :disabled="!!busyId"
                    @click="act(`can-${p.id}`, p.id, api.cancelFriendRequest, '已撤销申请')">撤销</button>
                </div>
              </div>
            </template>
          </section>
        </div>
      </template>
    </main>

    <Teleport to="body">
      <div v-if="chatFriend" class="chat-drawer-backdrop" @mousedown.self="chatFriend = null">
        <ChatPanel
          scope="friend"
          :room-key="chatFriend.id"
          :title="chatFriend.nickname"
          :avatar="chatFriend.avatar"
          :online="chatFriend.online"
          @close="chatFriend = null"
        />
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.friends-view {
  position: relative;
  min-height: 100vh;
  overflow: clip;
  background: #080b20;
  color: var(--cream);
}

.fr-bg {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background: radial-gradient(ellipse 70% 55% at 50% 0%, #1c2358 0%, #0d1234 48%, #070a1e 100%);
}

.fr-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(100px);
  opacity: 0.42;
}
.fr-glow.g1 { width: 42vw; height: 42vw; left: -12vw; top: 10vh; background: radial-gradient(circle, rgba(255, 94, 152, 0.5), transparent 68%); }
.fr-glow.g2 { width: 42vw; height: 42vw; right: -12vw; top: -6vw; background: radial-gradient(circle, rgba(69, 214, 255, 0.46), transparent 68%); }
.fr-dots {
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255, 255, 255, 0.09) 1px, transparent 1.4px);
  background-size: 22px 22px;
  mask-image: radial-gradient(ellipse 75% 65% at 50% 38%, black, transparent 78%);
  -webkit-mask-image: radial-gradient(ellipse 75% 65% at 50% 38%, black, transparent 78%);
}

.fr-main {
  position: relative;
  z-index: 2;
  width: min(100%, 1120px);
  margin: 0 auto;
  padding: 104px 24px 48px;
}

.fr-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 22px;
}
.fr-head-actions {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
}
.fr-kicker {
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.14em;
  color: var(--gold);
}
.fr-heading h1 {
  margin-top: 6px;
  font-family: var(--font-cn);
  font-size: clamp(32px, 3.6vw, 44px);
}
.fr-heading p {
  margin-top: 6px;
  font-size: 16px;
  color: var(--muted);
}

.guest-card {
  max-width: 520px;
  margin: 60px auto;
  padding: 40px 32px;
  border-radius: 26px;
  text-align: center;
  background: linear-gradient(180deg, rgba(27, 37, 86, 0.94), rgba(14, 20, 48, 0.96));
  border: 1px solid rgba(255, 255, 255, 0.14);
}
.guest-icon { font-size: 56px; }
.guest-card h2 { margin-top: 12px; font-size: 28px; font-family: var(--font-cn); }
.guest-card p { margin: 10px 0 22px; color: var(--muted); font-size: 16px; line-height: 1.6; }

.fr-grid {
  display: grid;
  grid-template-columns: minmax(330px, 0.9fr) minmax(0, 1.2fr);
  gap: 18px;
  align-items: start;
}
.fr-left {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.fr-panel {
  padding: 20px 22px;
  border-radius: 22px;
  background: linear-gradient(180deg, rgba(27, 37, 86, 0.94), rgba(14, 20, 48, 0.96));
  border: 1px solid rgba(255, 255, 255, 0.14);
  box-shadow: 0 18px 42px rgba(0, 0, 0, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.08);
}
.fr-panel-head h3 {
  margin-top: 3px;
  font-family: var(--font-cn);
  font-size: 22px;
}
.fr-hint {
  margin: 10px 0 12px;
  font-size: 14px;
  line-height: 1.6;
  color: var(--muted);
}
.fr-hint b { color: var(--gold); }

.me-row {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-top: 14px;
}
.me-avatar,
.p-avatar {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 58px;
  height: 58px;
  border-radius: 18px;
  overflow: visible;
  flex-shrink: 0;
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 55%, #a44bff);
  border: 2px solid rgba(255, 255, 255, 0.35);
  color: #fff;
  font-size: 32px;
  font-weight: 800;
  box-shadow: 0 6px 14px rgba(0, 0, 0, 0.3);
}
.me-avatar img,
.p-avatar img {
  width: 100%;
  height: 100%;
  border-radius: 16px;
  object-fit: cover;
}
.p-avatar { width: 46px; height: 46px; border-radius: 14px; font-size: 25px; }
.p-avatar img { border-radius: 12px; }
.p-avatar.online { border-color: #5be3a0; }
.online-dot {
  position: absolute;
  right: -3px;
  bottom: -3px;
  width: 13px;
  height: 13px;
  border-radius: 50%;
  background: #6d768f;
  border: 2px solid #131a3e;
}
.online-dot.on {
  background: #45e39b;
  box-shadow: 0 0 8px rgba(69, 227, 155, 0.7);
}
.me-info { min-width: 0; display: flex; flex-direction: column; gap: 5px; }
.me-name-row, .p-name-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}
.me-name-row b, .p-name-row b { font-size: 18px; }
.me-id, .p-id {
  padding: 2px 7px;
  border-radius: 8px;
  font-size: 12px;
  color: #c4cef0;
  background: rgba(255, 255, 255, 0.08);
  font-variant-numeric: tabular-nums;
}
.me-sig, .p-sig {
  font-size: 14px;
  color: var(--muted);
  line-height: 1.45;
  word-break: break-word;
}
.status-tag {
  padding: 2px 7px;
  border-radius: 99px;
  font-size: 12px;
  font-weight: 800;
  color: #aeb8d4;
  background: rgba(255, 255, 255, 0.07);
}
.status-tag.on { color: #8bf0ba; background: rgba(53, 208, 127, 0.16); }
.req-tag {
  padding: 2px 7px;
  border-radius: 99px;
  font-size: 12px;
  font-weight: 800;
  color: #ffe3a0;
  background: rgba(255, 212, 71, 0.14);
}
.req-tag.out { color: #b9c6e8; background: rgba(255, 255, 255, 0.07); }

.sig-form { margin-top: 14px; padding-top: 12px; border-top: 1px dashed rgba(255, 255, 255, 0.12); }
.sig-label { display: block; margin-bottom: 6px; font-size: 14px; font-weight: 700; color: #d8def7; }
.sig-input-row, .search-row { display: flex; gap: 8px; }
.sig-input-row .text-input, .search-row .text-input { flex: 1; min-width: 0; padding: 9px 12px; height: 42px; }
.sig-count { display: block; margin-top: 4px; text-align: right; font-size: 12px; color: var(--muted-2); }
.sig-count.over { color: #ff8e98; }
.inline-error { margin-top: 5px; font-size: 13px; color: #ff9ea7; }

.search-row { margin-top: 4px; }
.fr-empty-search { margin-top: 10px; font-size: 14px; color: var(--muted); }
.result-list, .person-list { display: flex; flex-direction: column; gap: 9px; margin-top: 12px; }
.person-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 11px 12px;
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.045);
  border: 1px solid rgba(255, 255, 255, 0.09);
}
.p-info { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.p-act, .p-remove, .p-actions { flex-shrink: 0; }
.p-actions { display: flex; gap: 6px; }
.p-rel { flex-shrink: 0; font-size: 13px; color: var(--muted-2); font-weight: 700; }

.list-head { margin-bottom: 10px; }
.tabs { display: flex; gap: 8px; flex-wrap: wrap; }
.tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 9px 14px;
  border-radius: 12px;
  color: var(--muted);
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.09);
  font-size: 15px;
  font-weight: 700;
  transition: background 0.18s, color 0.18s;
}
.tab-btn.active {
  color: var(--ink);
  background: var(--gold);
  border-color: var(--gold);
}
.tab-btn b { font-variant-numeric: tabular-nums; }
.online-count {
  font-style: normal;
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 99px;
  background: rgba(53, 208, 127, 0.16);
  color: #8bf0ba;
}
.tab-btn.active .online-count { background: rgba(20, 30, 60, 0.18); color: #1b2547; }

.fr-state {
  padding: 42px 20px;
  text-align: center;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.fr-state-icon { font-size: 42px; }
.fr-state b { color: var(--cream); font-size: 18px; }
.fr-state p { margin: 0; font-size: 14px; line-height: 1.6; max-width: 340px; }
.fr-state.error { color: #ff9ea7; }

.chat-drawer-backdrop {
  position: fixed;
  inset: 0;
  z-index: 410;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  padding: 20px clamp(14px, 4vw, 44px);
  background: rgba(4, 7, 20, 0.55);
  backdrop-filter: blur(4px);
}

.p-chat {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.p-unread {
  font-style: normal;
  min-width: 17px;
  height: 17px;
  padding: 0 4px;
  border-radius: 99px;
  background: #ff4d6d;
  color: #fff;
  font-size: 10px;
  line-height: 17px;
  text-align: center;
}

@media (max-width: 900px) {
  .fr-grid { grid-template-columns: 1fr; }
}
@media (max-width: 600px) {
  .fr-main { padding: 90px 14px 36px; }
  .fr-heading { flex-direction: column; align-items: flex-start; }
  .person-row { flex-wrap: wrap; }
  .p-name-row b { font-size: 16px; }
}
</style>
