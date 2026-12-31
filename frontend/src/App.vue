<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import AuthModal from './components/AuthModal.vue'
import RulesModal from './components/RulesModal.vue'
import LeaderboardModal from './components/LeaderboardModal.vue'
import CornerDock from './components/CornerDock.vue'
import SettingsModal from './components/SettingsModal.vue'
import { store, dismissToast, toast, saveLastGame, handleUnauthorized } from './store'
import { unlockAudio, setMusicTrack, playSound } from './game/audio'
import * as api from './api'

const route = useRoute()
const router = useRouter()
const roomInvites = ref([])
const inviteBusy = ref(false)
let pollTimer = null
// 大厅/非对局页面播放轻松背景音乐；牌桌由 GameView 按阶段切换战斗音乐
watch(() => route.path, (path) => {
  setMusicTrack(path.startsWith('/game/') ? null : 'lobby')
}, { immediate: true })

function unlock() {
  unlockAudio()
  window.removeEventListener('pointerdown', unlock)
  window.removeEventListener('keydown', unlock)
}

async function pollInvites() {
  if (!store.token || !store.user) {
    roomInvites.value = []
    return
  }
  try {
    const [data, unread] = await Promise.all([api.fetchRoomInvites(), api.fetchChatUnread()])
    roomInvites.value = data.invites || []
    store.unreadChat = unread || { total: 0, friends: {}, games: {} }
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
  }
}

async function respondInvite(inv, accept) {
  if (inviteBusy.value) return
  inviteBusy.value = true
  playSound('click')
  try {
    const data = await api.respondRoomInvite(inv.id, accept)
    roomInvites.value = roomInvites.value.filter((x) => x.id !== inv.id)
    if (accept) {
      saveLastGame({ id: data.game_id, mode: 'online', label: `真人房 · ${data.state.join_code}` })
      toast(`已加入 ${inv.host_name} 的房间`, 'success')
      router.push(`/game/${data.game_id}`)
    } else {
      toast('已忽略房间邀请', 'info')
    }
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '处理邀请失败', 'error')
    pollInvites()
  } finally {
    inviteBusy.value = false
  }
}

function detectIos() {
  const ua = navigator.userAgent || ''
  const ios = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  document.documentElement.classList.toggle('is-ios', ios)
  document.documentElement.classList.toggle('is-touch', window.matchMedia('(pointer: coarse)').matches)
}

onMounted(() => {
  detectIos()
  window.addEventListener('pointerdown', unlock)
  window.addEventListener('keydown', unlock)
  pollInvites()
  pollTimer = window.setInterval(() => {
    if (store.token && store.user) {
      api.heartbeat().catch(() => {})
      pollInvites()
    }
  }, 20000)
})

onBeforeUnmount(() => {
  window.removeEventListener('pointerdown', unlock)
  window.removeEventListener('keydown', unlock)
  window.clearInterval(pollTimer)
})
</script>

<template>
  <div class="app-root">
    <RouterView v-slot="{ Component }">
      <component :is="Component" />
    </RouterView>

    <AuthModal />
    <RulesModal />
    <LeaderboardModal />
    <SettingsModal />
    <CornerDock />

    <Teleport to="body">
      <div v-if="roomInvites.length" class="invite-host" aria-live="polite">
        <div v-for="inv in roomInvites" :key="inv.id" class="invite-card" role="status">
          <span class="invite-icon" aria-hidden="true">🃏</span>
          <div class="invite-copy">
            <b>{{ inv.host_name }} 邀请你入座</b>
            <small>真人房 · 房间码 {{ inv.join_code }}</small>
          </div>
          <button class="invite-accept" type="button" :disabled="inviteBusy" @click="respondInvite(inv, true)">加入</button>
          <button class="invite-dismiss" type="button" :disabled="inviteBusy" title="忽略邀请" @click="respondInvite(inv, false)">×</button>
        </div>
      </div>

      <div class="toast-host" :class="{ 'has-invites': roomInvites.length }" aria-live="polite" aria-atomic="false">
        <TransitionGroup name="toast">
          <div v-for="t in store.toasts" :key="t.id" class="toast-item" :class="`toast-${t.type}`" role="status">
            <span class="toast-icon" aria-hidden="true">
              <template v-if="t.type === 'bean'">🫘</template>
              <template v-else-if="t.type === 'success'">✓</template>
              <template v-else-if="t.type === 'error'">!</template>
              <template v-else>✦</template>
            </span>
            <span class="toast-msg">{{ t.message }}</span>
            <button class="toast-close" type="button" aria-label="关闭提示" @click="dismissToast(t.id)">×</button>
          </div>
        </TransitionGroup>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.app-root {
  min-height: 100vh;
}

.invite-host {
  position: fixed;
  top: 74px;
  left: 50%;
  z-index: 480;
  transform: translateX(-50%);
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: min(92vw, 460px);
  pointer-events: none;
}

.invite-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 16px;
  pointer-events: auto;
  background: linear-gradient(135deg, rgba(42, 33, 82, 0.98), rgba(16, 22, 54, 0.98));
  border: 1.5px solid rgba(255, 212, 71, 0.55);
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5), 0 0 18px rgba(255, 212, 71, 0.18);
  color: var(--cream);
  animation: fadeUp 0.3s var(--ease-out) both;
}

.invite-icon { font-size: 24px; }
.invite-copy { flex: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.3; }
.invite-copy b { font-size: 16px; }
.invite-copy small { font-size: 13px; color: #ffe6a0; }

.invite-accept {
  flex-shrink: 0;
  padding: 7px 15px;
  border-radius: 11px;
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 2px solid #2a1530;
  color: #2a1530;
  font-weight: 900;
  font-size: 15px;
  box-shadow: 0 3px 0 #a33a1e;
}
.invite-accept:hover { filter: brightness(1.07); }
.invite-accept:disabled { opacity: 0.6; }

.invite-dismiss {
  flex-shrink: 0;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  color: var(--muted);
  font-size: 20px;
  line-height: 1;
}
.invite-dismiss:hover { color: var(--cream); background: rgba(255, 255, 255, 0.12); }

.toast-host {
  position: fixed;
  top: 74px;
  left: 50%;
  z-index: 500;
  transform: translateX(-50%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  width: min(92vw, 480px);
  pointer-events: none;
  transition: top 0.25s ease;
}

.toast-host.has-invites {
  top: 146px;
}

.toast-item {
  display: flex;
  align-items: center;
  gap: 9px;
  max-width: 100%;
  padding: 9px 10px 9px 11px;
  border-radius: 14px;
  background: rgba(13, 19, 46, 0.96);
  border: 1.5px solid rgba(255, 255, 255, 0.18);
  color: var(--cream);
  font-size: 16px;
  font-weight: 600;
  line-height: 1.45;
  box-shadow: 0 14px 34px rgba(0, 0, 0, 0.45);
  backdrop-filter: blur(12px);
  pointer-events: auto;
}

.toast-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 8px;
  flex-shrink: 0;
  background: rgba(255, 255, 255, 0.1);
  font-size: 15px;
  line-height: 1;
  font-weight: 900;
}

.toast-msg {
  flex: 1;
  min-width: 0;
}

.toast-close {
  flex-shrink: 0;
  width: 24px;
  height: 24px;
  border-radius: 7px;
  color: var(--muted);
  font-size: 21px;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.toast-close:hover {
  color: var(--cream);
  background: rgba(255, 255, 255, 0.12);
}

.toast-bean {
  border-color: rgba(255, 212, 71, 0.48);
  background: linear-gradient(180deg, rgba(46, 37, 40, 0.97), rgba(20, 18, 34, 0.97));
}

.toast-bean .toast-icon {
  background: rgba(255, 212, 71, 0.2);
}

.toast-success {
  border-color: rgba(53, 208, 127, 0.45);
}

.toast-success .toast-icon {
  background: rgba(53, 208, 127, 0.2);
  color: #8df0ba;
}

.toast-error {
  border-color: rgba(255, 77, 94, 0.5);
}

.toast-error .toast-icon {
  background: rgba(255, 77, 94, 0.22);
  color: #ffb3ba;
}

.toast-info .toast-icon {
  color: var(--gold);
  background: rgba(255, 212, 71, 0.16);
}

.toast-enter-active {
  transition: opacity 0.25s ease, transform 0.3s var(--ease-pop);
}

.toast-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.toast-enter-from {
  opacity: 0;
  transform: translateY(-12px) scale(0.94);
}

.toast-leave-to {
  opacity: 0;
  transform: translateY(-8px) scale(0.96);
}

@media (max-width: 720px) {
  .invite-host { top: 62px; }
  .toast-host { top: 62px; }
  .toast-host.has-invites { top: 134px; }
  .toast-item { font-size: 15px; }
}
</style>
