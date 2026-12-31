<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { store, toggleSound, toggleMusic, toggleSpeech, openAuth, doLogout, saveEquipped, toast, handleUnauthorized } from '../store'
import { playSound, MUSIC_SONGS } from '../game/audio'
import { itemsByCategory } from '../game/cosmetics'
import * as api from '../api'

const musicBusy = ref('')
const ownedItems = computed(() => store.user?.owned_items || [])
const equippedMusic = computed(() => store.user?.equipped?.music || 'default')
const musicOptions = computed(() => [
  { id: 'default', name: '经典牌桌配乐', icon: '🎵', owned: true },
  ...itemsByCategory('music').map((m) => ({ ...m, owned: ownedItems.value.includes(m.id) })),
])

async function chooseMusic(id) {
  if (musicBusy.value || id === equippedMusic.value) return
  // 「经典牌桌配乐」为所有玩家默认免费曲目，无需抽卡解锁
  if (id !== 'default' && !ownedItems.value.includes(id)) {
    toast('这首歌曲尚未获得，去星辉祈愿抽取紫阶外观吧', 'info')
    return
  }
  musicBusy.value = id
  playSound('click')
  try {
    const data = await api.equipItem('music', id)
    saveEquipped(data.equipped)
    store.user = data.user
    toast(`已切换背景音乐：${id === 'default' ? '经典牌桌配乐' : (MUSIC_SONGS[id]?.name || '歌曲')}`, 'success')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '切换失败', 'error')
  } finally {
    musicBusy.value = ''
  }
}

function close() {
  playSound('click')
  store.settingsOpen = false
}

function onLogin() {
  playSound('click')
  store.settingsOpen = false
  openAuth('')
}

async function onLogout() {
  playSound('click')
  store.settingsOpen = false
  await doLogout()
}

function onKeydown(event) {
  if (event.key === 'Escape' && store.settingsOpen) close()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="store.settingsOpen" class="modal-backdrop settings-backdrop" @mousedown.self="close">
        <div class="modal-card settings-card" role="dialog" aria-modal="true" aria-labelledby="settings-title">
          <div class="modal-head settings-head">
            <div>
              <span class="settings-kicker">PREFERENCES · 偏好设置</span>
              <h2 id="settings-title" class="modal-title">设置</h2>
            </div>
            <button class="modal-close" type="button" aria-label="关闭设置" @click="close">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
            </button>
          </div>

          <div class="modal-body settings-body">
            <section class="settings-sec">
              <h3>声音与播报</h3>
              <div class="setting-row">
                <div class="setting-copy">
                  <b>🔊 音效</b>
                  <small>翻牌、抽牌、胜负与按钮音效</small>
                </div>
                <button class="switch" :class="{ on: store.soundOn }" type="button" role="switch" :aria-checked="store.soundOn" @click="toggleSound">
                  <span></span>
                </button>
              </div>
              <div class="setting-row">
                <div class="setting-copy">
                  <b>🎵 背景音乐</b>
                  <small>大厅轻松曲与牌桌战斗曲</small>
                </div>
                <button class="switch" :class="{ on: store.musicOn }" type="button" role="switch" :aria-checked="store.musicOn" @click="toggleMusic">
                  <span></span>
                </button>
              </div>
              <div class="setting-row">
                <div class="setting-copy">
                  <b>🗣️ 语音喊牌</b>
                  <small>出牌即时报数字与特殊状态</small>
                </div>
                <button class="switch" :class="{ on: store.speechOn }" type="button" role="switch" :aria-checked="store.speechOn" @click="toggleSpeech">
                  <span></span>
                </button>
              </div>
              <div class="song-picker">
                <div class="song-head">
                  <b>🎶 当前背景音乐</b>
                  <small>紫阶祈愿可解锁更多歌曲</small>
                </div>
                <div class="song-grid">
                  <button
                    v-for="song in musicOptions"
                    :key="song.id"
                    class="song-chip"
                    :class="{ active: equippedMusic === song.id, locked: !song.owned }"
                    type="button"
                    :disabled="!song.owned || !!musicBusy"
                    @click="chooseMusic(song.id)"
                  >
                    <span class="song-icon">{{ song.owned ? song.icon : '🔒' }}</span>
                    <span class="song-name">{{ song.name }}</span>
                    <small v-if="equippedMusic === song.id">使用中</small>
                    <small v-else-if="!song.owned">祈愿解锁</small>
                  </button>
                </div>
              </div>
            </section>

            <section class="settings-sec account-sec">
              <h3>账号</h3>
              <template v-if="store.user">
                <div class="account-line">
                  <span class="account-name">{{ store.user.nickname }}</span>
                  <span class="account-meta">🫘 {{ store.user.beans }} · 💎 {{ store.user.diamonds ?? 0 }}</span>
                </div>
                <button class="logout-btn" type="button" @click="onLogout">退出登录</button>
              </template>
              <button v-else class="login-btn" type="button" @click="onLogin">登录 / 注册</button>
            </section>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.settings-backdrop {
  position: fixed;
  inset: 0;
  z-index: 400;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(5, 8, 22, 0.74);
  backdrop-filter: blur(9px);
}

.settings-card {
  width: min(100%, 560px);
  max-height: min(88vh, 760px);
  display: flex;
  flex-direction: column;
  border-radius: 26px;
  background:
    radial-gradient(90% 55% at 100% 0%, rgba(255, 122, 214, 0.18), transparent 62%),
    radial-gradient(70% 45% at 0% 100%, rgba(69, 214, 255, 0.15), transparent 62%),
    linear-gradient(180deg, #1d285c 0%, #101638 100%);
  border: 1.5px solid rgba(255, 255, 255, 0.18);
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.12);
  color: var(--cream);
  overflow: hidden;
  animation: fadeUp 0.3s var(--ease-out) both;
}

.settings-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 20px 24px 16px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.settings-kicker {
  font-family: var(--font-pixel);
  font-size: 12px;
  letter-spacing: 0.14em;
  color: var(--gold);
}

.settings-body {
  padding: 18px 24px 24px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.settings-sec h3 {
  margin-bottom: 10px;
  font-family: var(--font-cn);
  font-size: 19px;
  color: #ffe9a8;
  letter-spacing: 0.04em;
}

.setting-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 11px 14px;
  margin-bottom: 8px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.055);
  border: 1px solid rgba(255, 255, 255, 0.09);
}

.setting-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.setting-copy b {
  font-size: 16px;
}

.setting-copy small {
  font-size: 13px;
  color: var(--muted-2);
}

.switch {
  position: relative;
  width: 52px;
  height: 30px;
  flex-shrink: 0;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.16);
  transition: background 0.22s, border-color 0.22s;
}

.switch span {
  position: absolute;
  top: 3px;
  left: 3px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #e7eaf8;
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.35);
  transition: transform 0.22s var(--ease-pop), background 0.22s;
}

.switch.on {
  background: linear-gradient(90deg, #ffb347, #ff6b9d 55%, #8b7cff);
  border-color: rgba(255, 255, 255, 0.5);
}

.switch.on span {
  transform: translateX(22px);
  background: #fff;
}

.song-picker {
  margin-top: 12px;
  padding: 12px 14px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.09);
}

.song-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 9px;
}

.song-head b { font-size: 15px; }
.song-head small { font-size: 12px; color: var(--muted-2); }

.song-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 7px;
  max-height: 190px;
  overflow-y: auto;
}

.song-chip {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 7px 9px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.05);
  color: var(--cream);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s, background 0.16s;
}

.song-chip:hover:not(:disabled) {
  border-color: rgba(255, 212, 71, 0.55);
  background: rgba(255, 255, 255, 0.12);
}

.song-chip.active {
  border-color: #ffd447;
  background: linear-gradient(90deg, rgba(255, 212, 71, 0.22), rgba(255, 126, 179, 0.16));
}

.song-chip.locked {
  opacity: 0.48;
  cursor: not-allowed;
}

.song-icon { font-size: 17px; flex-shrink: 0; }
.song-name { flex: 1; font-size: 13px; font-weight: 700; min-width: 0; }
.song-chip small { font-size: 10px; color: #ffe6a0; flex-shrink: 0; }

.account-sec {
  padding-top: 12px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.account-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 14px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.055);
}

.account-name {
  font-size: 17px;
  font-weight: 800;
}

.account-meta {
  font-size: 14px;
  color: #ffe6a0;
  font-weight: 700;
}

.logout-btn,
.login-btn {
  margin-top: 10px;
  width: 100%;
  padding: 10px 14px;
  border-radius: 13px;
  font-size: 16px;
  font-weight: 800;
}

.logout-btn {
  color: #ffb3ba;
  background: rgba(255, 77, 94, 0.14);
  border: 1px solid rgba(255, 77, 94, 0.34);
}

.logout-btn:hover {
  background: rgba(255, 77, 94, 0.26);
}

.login-btn {
  color: #2a1530;
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 2px solid #2a1530;
  box-shadow: 0 3px 0 #a33a1e;
}
</style>
