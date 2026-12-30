<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { store } from '../store'
import { fetchLeaderboard } from '../api'
import { avatarText, isImageAvatar } from '../game/cards'
import { playSound } from '../game/audio'

const leaders = ref([])
const loading = ref(false)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchLeaderboard()
    leaders.value = data.leaders || []
  } catch (err) {
    error.value = err.message || '榜单暂时走丢了'
  } finally {
    loading.value = false
  }
}

watch(
  () => store.leaderboardOpen,
  (open) => {
    if (open) load()
  },
)

function close() {
  playSound('click')
  store.leaderboardOpen = false
}

function isMe(item) {
  if (!store.user) return false
  return item.id ? item.id === store.user.id : item.nickname === store.user.nickname
}

function onKeydown(event) {
  if (event.key === 'Escape' && store.leaderboardOpen) close()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="store.leaderboardOpen" class="modal-backdrop lb-backdrop" @mousedown.self="close">
        <div class="modal-card lb-card" role="dialog" aria-modal="true" aria-labelledby="lb-title">
          <div class="modal-head">
            <div>
              <span class="lb-kicker">BEAN RANKING</span>
              <h2 id="lb-title" class="modal-title">豆子排行榜</h2>
            </div>
            <button class="modal-close" type="button" aria-label="关闭排行榜" @click="close">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
            </button>
          </div>
          <div class="modal-body lb-body">
            <p class="lb-desc">每天登录 +200 豆子，牌局夺冠再赢奖池。看看谁是最会“翻”的人。</p>

            <div v-if="loading" class="lb-state"><i class="spinner"></i>正在翻看账本…</div>
            <div v-else-if="error" class="lb-state error">
              {{ error }}
              <button class="btn btn-sm btn-ghost" type="button" @click="load">重试</button>
            </div>
            <div v-else-if="!leaders.length" class="lb-state">榜单还空着，第一位豆子大亨就是你！</div>
            <ol v-else class="lb-list">
              <li v-for="item in leaders" :key="item.rank" class="lb-row" :class="[`top-${item.rank}`, { me: isMe(item) }]">
                <span class="lb-rank">
                  <template v-if="item.rank === 1">🥇</template>
                  <template v-else-if="item.rank === 2">🥈</template>
                  <template v-else-if="item.rank === 3">🥉</template>
                  <template v-else>{{ item.rank }}</template>
                </span>
                <span class="lb-avatar">
                  <img v-if="isImageAvatar(item.avatar)" :src="item.avatar" :alt="item.nickname" />
                  <template v-else>{{ avatarText(item.avatar, item.nickname) }}</template>
                </span>
                <div class="lb-who">
                  <b>{{ item.nickname }}<em v-if="isMe(item)">我</em></b>
                  <small>已玩 {{ item.games }} 局 · 夺冠 {{ item.wins }} 次</small>
                </div>
                <div class="lb-beans">
                  <strong>{{ item.beans }}</strong>
                  <small>豆子</small>
                </div>
              </li>
            </ol>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.lb-backdrop {
  z-index: 350;
}

.lb-card {
  width: min(100%, 560px);
}

.lb-kicker {
  display: block;
  margin-bottom: 6px;
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.14em;
  color: var(--gold);
}

.lb-desc {
  font-size: 15px;
  line-height: 1.65;
  color: var(--muted);
}

.lb-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 44px 12px;
  color: var(--muted);
  font-size: 17px;
}

.lb-state .spinner {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  border: 3px solid rgba(255, 255, 255, 0.16);
  border-top-color: var(--gold);
  animation: spinSlow 0.8s linear infinite;
}

.lb-state.error {
  color: #ffb3ba;
}

.lb-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 16px;
}

.lb-row {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 9px 12px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.07);
}

.lb-row.top-1 {
  background: linear-gradient(90deg, rgba(255, 212, 71, 0.16), rgba(255, 212, 71, 0.03));
  border-color: rgba(255, 212, 71, 0.35);
}

.lb-row.top-2 {
  background: linear-gradient(90deg, rgba(197, 208, 232, 0.12), rgba(197, 208, 232, 0.02));
}

.lb-row.top-3 {
  background: linear-gradient(90deg, rgba(226, 147, 92, 0.12), rgba(226, 147, 92, 0.02));
}

.lb-row.me {
  box-shadow: inset 0 0 0 1px rgba(69, 214, 255, 0.55);
}

.lb-rank {
  width: 28px;
  text-align: center;
  font-family: var(--font-heavy);
  font-size: 19px;
  color: var(--muted);
  flex-shrink: 0;
}

.lb-row.top-1 .lb-rank,
.lb-row.top-2 .lb-rank,
.lb-row.top-3 .lb-rank {
  font-size: 25px;
}

.lb-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  overflow: hidden;
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 55%, #a44bff);
  border: 2px solid rgba(255, 255, 255, 0.3);
  color: #fff;
  font-family: var(--font-cn);
  font-size: 20px;
  flex-shrink: 0;
}

.lb-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.lb-who {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.lb-who b {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 17px;
  color: var(--cream);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lb-who b em {
  font-style: normal;
  font-size: 14px;
  padding: 1px 6px;
  border-radius: 99px;
  background: var(--cyan);
  color: #062037;
  font-weight: 800;
}

.lb-who small {
  margin-top: 1px;
  font-size: 14px;
  color: var(--muted-2);
}

.lb-beans {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  line-height: 1.1;
  flex-shrink: 0;
}

.lb-beans strong {
  font-family: var(--font-heavy);
  font-size: 22px;
  color: var(--gold);
  font-weight: 400;
  letter-spacing: 0.02em;
}

.lb-beans small {
  font-size: 14px;
  color: var(--muted-2);
  margin-top: 2px;
}
</style>
