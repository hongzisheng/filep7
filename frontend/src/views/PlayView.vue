<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import SiteHeader from '../components/SiteHeader.vue'
import { store, requireAuth, saveLastGame, toast } from '../store'
import { avatarInfo } from '../game/cards'
import { playSound } from '../game/audio'
import * as api from '../api'

const router = useRouter()

const AI_PROFILES = [
  { name: '狐狸老师', avatar: '🦊' },
  { name: '猫头鹰博士', avatar: '🦉' },
  { name: '铁皮机器人', avatar: '🤖' },
]

const AI_DIFFICULTIES = [
  { id: 'beginner', name: '入门级', icon: '🌱', desc: '保守易紧张，新手也能轻松取胜' },
  { id: 'skilled', name: '熟练级', icon: '🎯', desc: '会根据爆牌概率判断进退' },
  { id: 'master', name: '大师级', icon: '👑', desc: '精算风险与分数，招式老练' },
]
const DIFF_KEY = 'f7_ai_difficulty'
const savedDifficulty = (() => {
  try {
    const v = localStorage.getItem(DIFF_KEY)
    return AI_DIFFICULTIES.some((d) => d.id === v) ? v : 'skilled'
  } catch (err) {
    return 'skilled'
  }
})()

const selectedMode = ref(null)
const aiCount = ref(1)
const aiDifficulty = ref(savedDifficulty)
const joinCode = ref('')
const error = ref('')
const startingAI = ref(false)
const creatingRoom = ref(false)
const joiningRoom = ref(false)

const activeDifficulty = computed(() => AI_DIFFICULTIES.find((d) => d.id === aiDifficulty.value) || AI_DIFFICULTIES[1])
const activeAiProfiles = computed(() => AI_PROFILES.slice(0, aiCount.value))
const myAvatar = computed(() => (store.user ? avatarInfo(store.user.avatar, store.user.nickname) : { kind: 'text', src: '', text: '你' }))
const prizePool = computed(() => 100 * aiCount.value)
const pausedGame = ref(null)

onMounted(async () => {
  if (!store.token) return
  try {
    const data = await api.fetchResumableGame()
    if (data?.game?.id) pausedGame.value = data.game
  } catch (err) { /* 忽略，保持可正常开新局 */ }
})

function resumePaused() {
  playSound('click')
  if (!pausedGame.value?.id) return
  const g = pausedGame.value
  pausedGame.value = null
  saveLastGame({ id: g.id, mode: 'ai', label: g.label || '人机 · 暂离中' })
  router.push(`/game/${g.id}`)
}

function pick(mode) {
  if (selectedMode.value === mode) return
  playSound('click')
  selectedMode.value = mode
  error.value = ''
}

function changeAi(delta) {
  const next = Math.min(3, Math.max(1, aiCount.value + delta))
  if (next === aiCount.value) return
  playSound('click')
  aiCount.value = next
  error.value = ''
}

function pickDifficulty(id) {
  if (aiDifficulty.value === id) return
  playSound('click')
  aiDifficulty.value = id
  try { localStorage.setItem(DIFF_KEY, id) } catch (err) { /* 忽略隐私模式写入失败 */ }
  error.value = ''
}

function onCodeInput(event) {
  joinCode.value = String(event.target.value || '')
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, '')
    .slice(0, 6)
  event.target.value = joinCode.value
  error.value = ''
}

function handleError(err) {
  error.value = err?.message || '出了点小状况，请稍后再试'
  playSound('error')
  if (err?.status === 401) {
    error.value = '登录已失效，请重新登录后再试'
  }
}

async function startAI() {
  if (startingAI.value) return
  error.value = ''
  const ok = await requireAuth('登录后即可开始人机对战，每日首次登录自动到账 200 豆子')
  if (!ok) return
  startingAI.value = true
  playSound('click')
  try {
    const data = await api.createAiGame(aiCount.value, aiDifficulty.value)
    saveLastGame({ id: data.game_id, mode: 'ai', label: `人机 · ${aiCount.value + 1} 人桌 · ${activeDifficulty.value.name}` })
    playSound('draw')
    router.push(`/game/${data.game_id}`)
  } catch (err) {
    handleError(err)
  } finally {
    startingAI.value = false
  }
}

async function createRoom() {
  if (creatingRoom.value) return
  error.value = ''
  const ok = await requireAuth('登录后即可创建真人房间，把房间码发给朋友一起玩')
  if (!ok) return
  creatingRoom.value = true
  playSound('click')
  try {
    const data = await api.createRoom(4, 0)
    saveLastGame({ id: data.game_id, mode: 'online', label: '真人房 · 等待入座' })
    playSound('draw')
    router.push(`/game/${data.game_id}`)
  } catch (err) {
    handleError(err)
  } finally {
    creatingRoom.value = false
  }
}

async function joinRoom() {
  if (joiningRoom.value) return
  error.value = ''
  if (joinCode.value.length !== 6) {
    error.value = '请输入完整的 6 位房间码'
    playSound('error')
    return
  }
  const ok = await requireAuth('登录后即可加入朋友的房间')
  if (!ok) return
  joiningRoom.value = true
  playSound('click')
  try {
    const data = await api.joinRoom(joinCode.value)
    saveLastGame({ id: data.game_id, mode: 'online', label: `真人房 · ${joinCode.value}` })
    playSound('draw')
    router.push(`/game/${data.game_id}`)
  } catch (err) {
    handleError(err)
    if (err?.status === 404) error.value = '没有找到这个房间，检查一下房间码，或者牌局已经开始了'
    if (err?.status === 409) error.value = err.message || '房间已经坐满啦'
  } finally {
    joiningRoom.value = false
  }
}
</script>

<template>
  <div class="play-view">
    <SiteHeader />
    <div class="play-bg" aria-hidden="true">
      <div class="pb-glow pb1"></div>
      <div class="pb-glow pb2"></div>
      <div class="pb-dots"></div>
      <div class="pb-card pb-card-a">7</div>
      <div class="pb-card pb-card-b">+</div>
      <div class="pb-suit pb-suit-a">♠</div>
      <div class="pb-suit pb-suit-b">♦</div>
    </div>

    <main class="play-main">
      <header class="play-head">
        <span class="play-kicker">CHOOSE YOUR TABLE</span>
        <h1>今天想和谁 <em>翻</em>？</h1>
        <p>选一种对战方式，立刻入座。一个人练手，或者拉上朋友一起上头。</p>
      </header>

      <section class="mode-grid" aria-label="选择对战模式">
        <!-- 真人 -->
        <button
          type="button"
          class="mode-card online"
          :class="{ selected: selectedMode === 'online' }"
          :aria-pressed="selectedMode === 'online'"
          @click="pick('online')"
        >
          <span class="mode-top">
            <span class="mode-badge"><i class="bd-dot"></i>真人房 · ONLINE</span>
            <span class="mode-radio"><svg v-if="selectedMode === 'online'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7" /></svg></span>
          </span>

          <span class="mode-visual" aria-hidden="true">
            <span class="stage-glow sg-coral"></span>
            <span class="duel-player dp-left"><span class="dp-avatar">🙂</span><span class="dp-tag">你</span></span>
            <span class="deco-card dc-left"><b>7</b><i>FLIP</i></span>
            <span class="deco-card dc-mid"><b>♠</b><i>F7</i></span>
            <span class="duel-vs">VS</span>
            <span class="duel-player dp-right"><span class="dp-avatar">😎</span><span class="dp-tag">朋友</span></span>
            <span class="deco-card dc-right"><b>12</b><i>NUMBER</i></span>
          </span>

          <span class="mode-title">与真人对战</span>
          <span class="mode-desc">开一间 4 人私人牌桌，把 6 位房间码发给朋友，或直接邀请在线好友入座。真人场获胜可累积排位胜点。</span>
          <span class="mode-tags"><span>默认 4 人</span><span>好友邀请</span><span>排位胜点</span></span>
          <span class="mode-cta">
            <span>{{ selectedMode === 'online' ? '已选择 · 真人房' : '开一桌真人局' }}</span>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
          </span>
        </button>

        <!-- AI -->
        <button
          type="button"
          class="mode-card ai"
          :class="{ selected: selectedMode === 'ai' }"
          :aria-pressed="selectedMode === 'ai'"
          @click="pick('ai')"
        >
          <span class="mode-top">
            <span class="mode-badge"><i class="bd-dot"></i>AI 对战 · SOLO</span>
            <span class="mode-radio"><svg v-if="selectedMode === 'ai'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7" /></svg></span>
          </span>

          <span class="mode-visual" aria-hidden="true">
            <span class="stage-glow sg-cyan"></span>
            <span class="duel-player dp-left"><span class="dp-avatar">🙂</span><span class="dp-tag">你</span></span>
            <span class="ai-bot bot-1">🦊</span>
            <span class="ai-bot bot-2">🦉</span>
            <span class="ai-bot bot-3">🤖</span>
            <span class="deco-card dc-left"><b>×2</b><i>DOUBLE</i></span>
            <span class="deco-card dc-right"><b>7</b><i>LUCKY</i></span>
          </span>

          <span class="mode-title">与 AI 对战</span>
          <span class="mode-desc">一个人也能立刻开局。挑 1–3 个 AI 对手陪你练手，赢了照样拿豆子奖池。</span>
          <span class="mode-tags"><span>1–3 个 AI</span><span>即点即玩</span><span>奖池 100×对手数</span></span>
          <span class="mode-cta">
            <span>{{ selectedMode === 'ai' ? '已选择 · AI 对战' : '选 AI 对手' }}</span>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
          </span>
        </button>
      </section>

      <Transition name="tray">
        <!-- AI 设置 -->
        <section v-if="selectedMode === 'ai'" key="ai-tray" class="tray tray-ai" aria-live="polite">
          <button v-if="pausedGame" type="button" class="ai-resume-bar" @click="resumePaused">
            <span class="arb-icon">⏸</span>
            <span class="arb-text"><b>有一局暂离的人机对战</b><small>{{ pausedGame.label || '保留进度中' }} · 点击继续</small></span>
            <span class="arb-go">继续 →</span>
          </button>
          <div class="counter-block">
            <span class="tray-label">AI 对手人数</span>
            <div class="counter-row">
              <button class="counter-arrow" type="button" :disabled="aiCount <= 1" aria-label="减少一位 AI 对手" @click="changeAi(-1)">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7" /></svg>
              </button>
              <div :key="aiCount" class="counter-num">
                <b>{{ aiCount }}</b>
                <small>位 AI 对手</small>
              </div>
              <button class="counter-arrow" type="button" :disabled="aiCount >= 3" aria-label="增加一位 AI 对手" @click="changeAi(1)">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m9 5 7 7-7 7" /></svg>
              </button>
            </div>
            <div class="counter-pips" aria-hidden="true">
              <i v-for="n in 3" :key="n" :class="{ on: n <= aiCount }"></i>
              <span>{{ aiCount + 1 }} 人桌</span>
            </div>
            <div class="diff-block">
              <span class="tray-label">AI 难度</span>
              <div class="diff-seg" role="group" aria-label="AI 难度">
                <button
                  v-for="d in AI_DIFFICULTIES"
                  :key="d.id"
                  type="button"
                  class="diff-btn"
                  :class="{ active: aiDifficulty === d.id }"
                  :aria-pressed="aiDifficulty === d.id"
                  @click="pickDifficulty(d.id)"
                >
                  <span class="diff-ico">{{ d.icon }}</span>
                  <b>{{ d.name }}</b>
                </button>
              </div>
              <small class="diff-desc">{{ activeDifficulty.icon }} {{ activeDifficulty.desc }}</small>
            </div>
          </div>

          <div class="preview-block">
            <span class="tray-label">本桌阵容</span>
            <div class="pv-players">
              <div class="pv-player me">
                <span class="pv-avatar">
                  <img v-if="myAvatar.kind === 'image'" :src="myAvatar.src" :alt="`${store.user?.nickname || '你'} 的头像`" />
                  <template v-else>{{ myAvatar.text }}</template>
                </span>
                <span class="pv-name">{{ store.user ? store.user.nickname : '你' }}</span>
              </div>
              <template v-for="p in activeAiProfiles" :key="p.name">
                <span class="pv-plus">+</span>
                <div class="pv-player ai">
                  <span class="pv-avatar">{{ p.avatar }}</span>
                  <span class="pv-name">{{ p.name }}</span>
                </div>
              </template>
            </div>
            <div class="prize-line">
              <span class="prize-tag">冠军奖池</span>
              <span class="prize-num"><b>{{ prizePool }}</b> 豆子</span>
              <small>100 × {{ aiCount }} 位对手，并列第一平分</small>
            </div>
          </div>

          <div class="tray-action">
            <button class="btn btn-lg btn-primary ai-start-btn" type="button" :disabled="startingAI" @click="startAI">
              <span>{{ startingAI ? '正在洗牌…' : '发牌，开始！' }}</span>
              <svg v-if="!startingAI" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
            </button>
            <small v-if="!store.user" class="tray-hint">点击后登录 / 注册，首次登录自动到账 200 豆子</small>
            <small v-else class="tray-hint">你将以 <b>{{ store.user.nickname }}</b> 入座，对手全是 AI</small>
          </div>
        </section>

        <!-- 真人房设置 -->
        <section v-else-if="selectedMode === 'online'" key="online-tray" class="tray tray-online" aria-live="polite">
          <div class="online-col">
            <span class="tray-label">我是房主</span>
            <h3>开一间 4 人私人牌桌</h3>
            <p>创建后把 6 位房间码发给朋友，或直接从好友列表邀请在线好友一起玩。</p>
            <button class="btn btn-coral online-main-btn" type="button" :disabled="creatingRoom" @click="createRoom">
              <span>{{ creatingRoom ? '正在摆桌…' : '创建房间' }}</span>
              <svg v-if="!creatingRoom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14" /></svg>
            </button>
          </div>

          <div class="online-divider" aria-hidden="true"><span>或</span></div>

          <div class="online-col">
            <span class="tray-label">我有房间码</span>
            <h3>加入朋友的牌桌</h3>
            <p>输入 6 位房间码，人齐后由房主开始发牌。</p>
            <div class="join-row">
              <input
                :value="joinCode"
                class="text-input code-input"
                type="text"
                maxlength="6"
                placeholder="A7K9QX"
                autocomplete="off"
                autocapitalize="characters"
                spellcheck="false"
                aria-label="6 位房间码"
                @input="onCodeInput"
                @keyup.enter="joinRoom"
              />
              <button class="btn btn-cyan online-main-btn" type="button" :disabled="joiningRoom" @click="joinRoom">
                <span>{{ joiningRoom ? '入座中…' : '加入房间' }}</span>
              </button>
            </div>
            <small class="tray-hint left">至少 2 人才能开局 · 房间最多 4 人</small>
          </div>
        </section>
      </Transition>

      <Transition name="fade">
        <p v-if="error" class="play-error" role="alert">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="12" r="9" /><path d="M12 7.5v5.5M12 16.4v.2" /></svg>
          {{ error }}
        </p>
      </Transition>

      <p class="play-foot">
        每日首次登录自动领 <b>200</b> 豆子
      </p>
    </main>
  </div>
</template>

<style scoped>
.play-view {
  position: relative;
  min-height: 100vh;
  min-height: 100dvh;
  /* clip 而不是 hidden：装饰元素超出边界时也不会把整页变成可滚动容器，避免点击/聚焦时画面被横向带偏 */
  overflow: clip;
  background: #080b20;
  color: var(--cream);
}

.play-bg {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background:
    radial-gradient(ellipse 70% 55% at 50% 0%, #1c2358 0%, #0d1234 48%, #070a1e 100%);
}

.pb-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(100px);
  opacity: 0.5;
  animation: glowBreath 11s ease-in-out infinite;
}

.pb2 {
  animation-duration: 9.5s;
  animation-delay: -4s;
}

.pb1 {
  width: 44vw;
  height: 44vw;
  left: -12vw;
  top: 14vh;
  background: radial-gradient(circle, rgba(255, 77, 94, 0.55), transparent 68%);
}

.pb2 {
  width: 46vw;
  height: 46vw;
  right: -14vw;
  top: -6vw;
  background: radial-gradient(circle, rgba(69, 214, 255, 0.48), transparent 68%);
}

.pb-dots {
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255, 255, 255, 0.1) 1px, transparent 1.4px);
  background-size: 22px 22px;
  mask-image: radial-gradient(ellipse 75% 65% at 50% 38%, black, transparent 78%);
  -webkit-mask-image: radial-gradient(ellipse 75% 65% at 50% 38%, black, transparent 78%);
  opacity: 0.55;
}

.pb-card {
  position: absolute;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 150px;
  height: 210px;
  border-radius: 16px;
  border: 5px solid #17112d;
  font-family: var(--font-heavy);
  font-size: 109px;
  color: #fff6e4;
  opacity: 0.11;
  filter: blur(0.4px);
}

.pb-card-a {
  left: -38px;
  top: 24%;
  background: linear-gradient(160deg, #ff4d5e, #9f1d3a);
  transform: rotate(-18deg);
  box-shadow: 0 0 0 8px rgba(255, 255, 255, 0.06);
  animation: pbSway 12s ease-in-out infinite;
}

.pb-card-b {
  right: -42px;
  bottom: 8%;
  background: linear-gradient(160deg, #7b5cff, #33207e);
  transform: rotate(15deg);
  box-shadow: 0 0 0 8px rgba(255, 255, 255, 0.06);
  animation: pbSway 14s ease-in-out -5s infinite reverse;
}

@keyframes pbSway {
  0%,
  100% {
    translate: 0 0;
  }
  50% {
    translate: 0 -22px;
  }
}

.pb-suit {
  position: absolute;
  font-size: 142px;
  line-height: 1;
  opacity: 0.05;
  animation: softBob 9s ease-in-out infinite;
}

.pb-suit-b {
  animation-delay: -4s;
}

.pb-suit-a {
  left: 5%;
  bottom: 6%;
  transform: rotate(-16deg);
}

.pb-suit-b {
  right: 7%;
  top: 16%;
  transform: rotate(14deg);
  color: #ff4d5e;
  opacity: 0.07;
}

.play-main {
  position: relative;
  z-index: 2;
  width: min(100%, 1140px);
  margin: 0 auto;
  padding: 106px 24px 40px;
}

.play-head {
  text-align: center;
  animation: fadeUp 0.55s var(--ease-out) both;
}

.play-kicker {
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.16em;
  color: var(--gold);
}

.play-head h1 {
  margin-top: 12px;
  font-family: var(--font-cn);
  font-size: clamp(32px, 4.4vw, 50px);
  line-height: 1.15;
  letter-spacing: 0.02em;
  color: var(--cream);
  text-shadow: 0 4px 0 rgba(0, 0, 0, 0.25);
}

.play-head h1 em {
  position: relative;
  display: inline-block;
  font-style: normal;
  color: var(--gold);
  transform: rotate(-6deg) translateY(-2px);
  margin: 0 4px;
  text-shadow: 0 4px 0 var(--coral-deep);
  animation: emWobble 2.8s ease-in-out infinite;
}

@keyframes emWobble {
  0%,
  100% {
    transform: rotate(-8deg) translateY(-2px) scale(1);
  }
  50% {
    transform: rotate(-2deg) translateY(-4px) scale(1.08);
  }
}

.play-head p {
  margin-top: 12px;
  font-size: 18px;
  color: var(--muted);
  line-height: 1.7;
}

/* ---------------------------------------------------------------- 模式卡 */
.mode-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 22px;
  margin-top: 30px;
}

.mode-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  text-align: left;
  padding: 22px 24px 20px;
  border-radius: 26px;
  color: var(--cream);
  background: linear-gradient(165deg, #1a2457 0%, #11183c 58%, #0c1230 100%);
  border: 2px solid rgba(255, 255, 255, 0.12);
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  overflow: hidden;
  transition: transform 0.24s var(--ease-out), border-color 0.24s, box-shadow 0.24s, background 0.24s;
  animation: fadeUp 0.55s var(--ease-out) both;
}

.mode-card:nth-child(1) {
  animation-delay: 0.08s;
}

.mode-card:nth-child(2) {
  animation-delay: 0.16s;
}

.mode-card::before {
  content: '';
  position: absolute;
  inset: 0;
  opacity: 0;
  transition: opacity 0.28s;
  pointer-events: none;
}

.mode-card.online::before {
  background: radial-gradient(80% 62% at 12% 0%, rgba(255, 77, 94, 0.28), transparent 65%);
}

.mode-card.ai::before {
  background: radial-gradient(80% 62% at 88% 0%, rgba(69, 214, 255, 0.26), transparent 65%);
}

.mode-card:hover {
  transform: translateY(-5px);
  border-color: rgba(255, 255, 255, 0.26);
  box-shadow: 0 24px 52px rgba(0, 0, 0, 0.44), inset 0 1px 0 rgba(255, 255, 255, 0.12);
}

.mode-card:hover::before,
.mode-card.selected::before {
  opacity: 1;
}

.mode-card.online.selected {
  border-color: var(--coral);
  box-shadow: 0 0 0 4px rgba(255, 77, 94, 0.18), 0 24px 52px rgba(0, 0, 0, 0.46);
  transform: translateY(-5px);
  animation: shadowPulseCoral 2.8s ease-in-out infinite;
}

.mode-card.ai.selected {
  border-color: var(--cyan);
  box-shadow: 0 0 0 4px rgba(69, 214, 255, 0.18), 0 24px 52px rgba(0, 0, 0, 0.46);
  transform: translateY(-5px);
  animation: shadowPulseCyan 2.8s ease-in-out infinite;
}

@keyframes shadowPulseCoral {
  0%,
  100% {
    box-shadow: 0 0 0 4px rgba(255, 77, 94, 0.18), 0 24px 52px rgba(0, 0, 0, 0.46);
  }
  50% {
    box-shadow: 0 0 0 9px rgba(255, 77, 94, 0.04), 0 24px 52px rgba(0, 0, 0, 0.46);
  }
}

@keyframes shadowPulseCyan {
  0%,
  100% {
    box-shadow: 0 0 0 4px rgba(69, 214, 255, 0.18), 0 24px 52px rgba(0, 0, 0, 0.46);
  }
  50% {
    box-shadow: 0 0 0 9px rgba(69, 214, 255, 0.04), 0 24px 52px rgba(0, 0, 0, 0.46);
  }
}

.mode-card > span {
  position: relative;
  z-index: 1;
}

.mode-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.mode-badge {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 11px;
  border-radius: 999px;
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.1em;
  color: #d7def8;
  background: rgba(255, 255, 255, 0.07);
  border: 1px solid rgba(255, 255, 255, 0.12);
}

.bd-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--coral);
  box-shadow: 0 0 0 3px rgba(255, 77, 94, 0.22);
}

.mode-card.ai .bd-dot {
  background: var(--cyan);
  box-shadow: 0 0 0 3px rgba(69, 214, 255, 0.22);
}

.mode-radio {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.25);
  color: var(--ink);
  transition: background 0.2s, border-color 0.2s, transform 0.2s var(--ease-pop);
}

.mode-radio svg {
  width: 16px;
  height: 16px;
}

.mode-card.online.selected .mode-radio {
  background: var(--coral);
  border-color: var(--coral);
  color: #fff;
  transform: scale(1.08);
}

.mode-card.ai.selected .mode-radio {
  background: var(--cyan);
  border-color: var(--cyan);
  transform: scale(1.08);
}

.mode-visual {
  position: relative;
  display: block;
  height: 122px;
  margin: 12px 0 10px;
  border-radius: 18px;
  overflow: hidden;
  background: rgba(6, 9, 26, 0.5);
  border: 1px solid rgba(255, 255, 255, 0.07);
}

.stage-glow {
  position: absolute;
  width: 180px;
  height: 180px;
  border-radius: 50%;
  filter: blur(34px);
  opacity: 0.45;
  animation: glowBreath 4.8s ease-in-out infinite;
}

.sg-coral {
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  background: radial-gradient(circle, #ff4d5e, transparent 68%);
}

.sg-cyan {
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  background: radial-gradient(circle, #45d6ff, transparent 68%);
}

.duel-player {
  position: absolute;
  top: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  transform: translateY(-50%);
  z-index: 3;
}

.dp-left {
  left: 7%;
}

.dp-right {
  right: 7%;
}

.dp-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  border-radius: 50%;
  font-size: 30px;
  background: linear-gradient(160deg, #2b3978, #18214c);
  border: 2px solid rgba(255, 255, 255, 0.25);
  box-shadow: 0 6px 14px rgba(0, 0, 0, 0.3);
  animation: softBob 3.6s ease-in-out infinite;
}

.dp-tag {
  padding: 2px 8px;
  border-radius: 99px;
  font-size: 15px;
  font-weight: 700;
  color: var(--cream);
  background: rgba(255, 255, 255, 0.1);
}

.deco-card {
  position: absolute;
  left: 50%;
  top: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 58px;
  height: 82px;
  border-radius: 8px;
  border: 2.5px solid #17112d;
  background: linear-gradient(160deg, #fff9ec, #ffeccb);
  color: #17112d;
  box-shadow: 0 7px 14px rgba(0, 0, 0, 0.35);
  line-height: 1;
  animation: decoBob 4.4s ease-in-out infinite;
}

.dc-mid {
  animation-delay: -1.3s;
  animation-duration: 5.2s;
}

.dc-right {
  animation-delay: -2.6s;
}

@keyframes decoBob {
  0%,
  100% {
    translate: 0 0;
  }
  50% {
    translate: 0 -7px;
  }
}

.deco-card b {
  font-family: var(--font-heavy);
  font-size: 30px;
  font-weight: 400;
  color: #f0445a;
}

.deco-card i {
  margin-top: 5px;
  font-family: var(--font-display);
  font-style: normal;
  font-size: 11px;
  letter-spacing: 0.08em;
  opacity: 0.65;
}

.dc-left {
  margin-left: -92px;
  margin-top: -8px;
  transform: translate(-50%, -50%) rotate(-13deg);
  z-index: 2;
}

.dc-mid {
  margin-top: -2px;
  transform: translate(-50%, -50%) rotate(-2deg);
  z-index: 4;
  width: 62px;
  height: 88px;
  background: radial-gradient(circle at 50% 35%, #ff6a5e, #d12b48 65%, #9f1d3a);
  color: #ffe8c2;
}

.dc-mid b {
  color: #ffe8c2;
  font-size: 26px;
}

.dc-left b,
.dc-right b {
  color: #f0445a;
}

.mode-card.ai .dc-left b {
  color: #b034d0;
  font-size: 26px;
}

.dc-right {
  margin-left: 94px;
  margin-top: 6px;
  transform: translate(-50%, -50%) rotate(12deg);
  z-index: 2;
}

.duel-vs {
  position: absolute;
  left: 50%;
  top: 50%;
  z-index: 5;
  transform: translate(-50%, -50%) rotate(-6deg) translateX(70px);
  font-family: var(--font-heavy);
  font-size: 22px;
  color: var(--gold);
  -webkit-text-stroke: 2px #17112d;
  paint-order: stroke fill;
  text-shadow: 0 3px 0 #17112d;
  letter-spacing: 0.02em;
}

.ai-bot {
  position: absolute;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 46px;
  height: 46px;
  border-radius: 50%;
  font-size: 28px;
  background: linear-gradient(160deg, #29387a, #18214c);
  border: 2px solid rgba(255, 255, 255, 0.22);
  box-shadow: 0 6px 14px rgba(0, 0, 0, 0.3);
  z-index: 3;
}

.bot-1 {
  left: 24%;
  top: 13%;
  animation: floatY 3.8s ease-in-out infinite;
}

.bot-2 {
  left: 37%;
  top: 48%;
  animation: floatY 4.4s ease-in-out -1.4s infinite;
}

.bot-3 {
  right: 21%;
  top: 14%;
  animation: floatY 4s ease-in-out -0.6s infinite;
}

.mode-title {
  display: block;
  font-family: var(--font-cn);
  font-size: clamp(24px, 2.2vw, 29px);
  line-height: 1.2;
  color: var(--cream);
  letter-spacing: 0.02em;
}

.mode-desc {
  display: block;
  margin-top: 7px;
  font-size: 17px;
  line-height: 1.68;
  color: #bcc6e8;
  min-height: 47px;
}

.mode-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 12px;
}

.mode-tags span {
  padding: 4px 10px;
  border-radius: 99px;
  font-size: 14px;
  font-weight: 600;
  color: #d8def7;
  background: rgba(255, 255, 255, 0.07);
  border: 1px solid rgba(255, 255, 255, 0.09);
}

.mode-card.online .mode-tags span {
  color: #ffd3c9;
  background: rgba(255, 77, 94, 0.1);
  border-color: rgba(255, 77, 94, 0.22);
}

.mode-card.ai .mode-tags span {
  color: #c4f2ff;
  background: rgba(69, 214, 255, 0.09);
  border-color: rgba(69, 214, 255, 0.2);
}

.mode-cta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed rgba(255, 255, 255, 0.12);
  font-family: var(--font-cn);
  font-size: 19px;
  color: var(--gold);
  letter-spacing: 0.03em;
}

.mode-cta svg {
  width: 20px;
  height: 20px;
  transition: transform 0.2s;
}

.mode-card:hover .mode-cta svg {
  transform: translateX(4px);
}

.mode-card.online.selected .mode-cta {
  color: #ffb4a8;
}

.mode-card.ai.selected .mode-cta {
  color: #9feaff;
}

/* ---------------------------------------------------------------- 设置托盘 */
.tray {
  position: relative;
  margin-top: 20px;
  padding: 22px 26px;
  border-radius: 26px;
  background:
    radial-gradient(90% 140% at 100% 0%, rgba(255, 212, 71, 0.08), transparent 52%),
    linear-gradient(180deg, rgba(27, 37, 86, 0.94), rgba(14, 20, 48, 0.96));
  border: 1px solid rgba(255, 255, 255, 0.14);
  box-shadow: 0 22px 50px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(14px);
}

.tray-ai {
  display: grid;
  grid-template-columns: minmax(230px, 0.82fr) minmax(0, 1.25fr) minmax(210px, 0.8fr);
  align-items: center;
  gap: 24px;
}

.ai-resume-bar {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 10px 16px;
  border-radius: 14px;
  border: 1.5px solid rgba(120, 215, 255, 0.42);
  background: linear-gradient(120deg, rgba(34, 86, 132, 0.5), rgba(24, 42, 88, 0.6));
  color: #eaf4ff;
  cursor: pointer;
  text-align: left;
  transition: border-color 0.18s, transform 0.18s;
}
.ai-resume-bar:hover { border-color: #7ed8ff; transform: translateY(-1px); }
.arb-icon { font-size: 20px; }
.arb-text { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.arb-text b { font-size: 14px; }
.arb-text small { font-size: 12px; color: #a8c4e4; }
.arb-go { font-size: 13px; font-weight: 800; color: #ffd447; white-space: nowrap; }

.tray-label {
  display: inline-block;
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.12em;
  color: var(--gold);
  margin-bottom: 8px;
}

.counter-block {
  padding-right: 22px;
  border-right: 1px dashed rgba(255, 255, 255, 0.14);
}

.counter-row {
  display: flex;
  align-items: center;
  gap: 14px;
}

.counter-arrow {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 46px;
  height: 46px;
  border-radius: 15px;
  color: var(--ink);
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 2.5px solid #2a1530;
  box-shadow: 0 4px 0 #a33a1e;
  transition: transform 0.14s, box-shadow 0.14s, filter 0.14s, opacity 0.14s;
  flex-shrink: 0;
}

.counter-arrow svg {
  width: 22px;
  height: 22px;
}

.counter-arrow:hover:not(:disabled) {
  transform: translateY(-2px) scale(1.07) rotate(-3deg);
  box-shadow: 0 6px 0 #a33a1e;
  filter: brightness(1.06);
}

.counter-arrow:active:not(:disabled) {
  transform: translateY(3px) scale(0.94);
  box-shadow: 0 1px 0 #a33a1e;
}

.counter-arrow:disabled {
  opacity: 0.3;
  cursor: not-allowed;
  filter: grayscale(0.4);
}

.counter-num {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-width: 96px;
  line-height: 1;
  animation: numPop 0.24s var(--ease-pop);
}

@keyframes numPop {
  0% {
    transform: scale(0.72);
    opacity: 0.3;
  }
  100% {
    transform: scale(1);
    opacity: 1;
  }
}

.counter-num b {
  font-family: var(--font-heavy);
  font-size: 57px;
  font-weight: 400;
  color: var(--gold);
  text-shadow: 0 4px 0 #a33a1e, 0 7px 14px rgba(0, 0, 0, 0.35);
}

.counter-num small {
  margin-top: 6px;
  font-size: 14px;
  color: var(--muted);
  letter-spacing: 0.06em;
  white-space: nowrap;
}

.counter-pips {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 11px;
  padding-left: 4px;
}

.counter-pips i {
  width: 22px;
  height: 6px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.12);
  transition: background 0.2s, box-shadow 0.2s;
}

.counter-pips i.on {
  background: var(--cyan);
  box-shadow: 0 0 10px rgba(69, 214, 255, 0.55);
}

.counter-pips span {
  margin-left: 4px;
  font-size: 14px;
  color: var(--muted-2);
  font-weight: 600;
}

.diff-block {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed rgba(255, 255, 255, 0.14);
}

.diff-seg {
  display: flex;
  gap: 6px;
}

.diff-btn {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 6px 4px;
  border-radius: 12px;
  border: 1.5px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.05);
  color: var(--cream);
  cursor: pointer;
  transition: border-color 0.16s, background 0.16s, transform 0.16s;
}

.diff-btn:hover {
  border-color: rgba(255, 212, 71, 0.5);
  background: rgba(255, 255, 255, 0.1);
}

.diff-btn.active {
  border-color: #ffd447;
  background: linear-gradient(180deg, rgba(255, 212, 71, 0.26), rgba(255, 126, 179, 0.14));
  box-shadow: 0 0 0 1px rgba(255, 212, 71, 0.35), 0 6px 14px rgba(0, 0, 0, 0.25);
  transform: translateY(-1px);
}

.diff-ico {
  font-size: 17px;
  line-height: 1.1;
}

.diff-btn b {
  font-size: 13px;
  white-space: nowrap;
}

.diff-desc {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--muted-2);
}

.preview-block {
  min-width: 0;
}

.pv-players {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
}

.pv-player {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px 4px 4px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.11);
  max-width: 100%;
}

.pv-player.me {
  border-color: rgba(255, 212, 71, 0.38);
  background: rgba(255, 212, 71, 0.09);
}

.pv-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  overflow: hidden;
  font-size: 18px;
  background: linear-gradient(150deg, #34488f, #1e2a60);
  flex-shrink: 0;
}

.pv-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.pv-player.me .pv-avatar {
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 60%, #a44bff);
  font-family: var(--font-cn);
  color: #fff;
}

.pv-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--cream);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 92px;
}

.pv-plus {
  color: var(--muted-2);
  font-weight: 800;
  font-size: 15px;
}

.prize-line {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.prize-tag {
  font-size: 14px;
  font-weight: 700;
  color: var(--muted);
  letter-spacing: 0.04em;
}

.prize-num {
  font-size: 18px;
  color: #ffe6a0;
  font-weight: 700;
}

.prize-num b {
  font-family: var(--font-heavy);
  font-size: 31px;
  font-weight: 400;
  color: var(--gold);
  margin-right: 2px;
  text-shadow: 0 3px 0 rgba(163, 58, 30, 0.65);
}

.prize-line small {
  width: 100%;
  font-size: 14px;
  color: var(--muted-2);
}

.tray-action {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 9px;
  padding-left: 22px;
  border-left: 1px dashed rgba(255, 255, 255, 0.14);
}

.ai-start-btn {
  width: 100%;
  padding: 15px 18px;
  font-size: 26px;
  border-radius: 18px;
}

.ai-start-btn svg {
  width: 22px;
  height: 22px;
}

.tray-hint {
  font-size: 14px;
  line-height: 1.5;
  color: var(--muted-2);
  text-align: center;
}

.tray-hint b {
  color: #ffe6a0;
}

.tray-hint.left {
  text-align: left;
  margin-top: 9px;
}

/* 真人房托盘 */
.tray-online {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 40px minmax(0, 1fr);
  align-items: stretch;
  gap: 18px;
}

.online-col {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.online-col h3 {
  font-family: var(--font-cn);
  font-size: 27px;
  line-height: 1.25;
  color: var(--cream);
}

.online-col p {
  margin-top: 5px;
  font-size: 15px;
  line-height: 1.65;
  color: var(--muted);
}

.online-main-btn {
  margin-top: 14px;
  padding: 11px 24px;
  font-size: 21px;
  border-radius: 14px;
}

.online-main-btn svg {
  width: 19px;
  height: 19px;
}

.online-divider {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
}

.online-divider::before {
  content: '';
  position: absolute;
  top: 8%;
  bottom: 8%;
  left: 50%;
  width: 1px;
  background: repeating-linear-gradient(180deg, rgba(255, 255, 255, 0.2) 0 5px, transparent 5px 11px);
}

.online-divider span {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: #151d46;
  border: 1px solid rgba(255, 255, 255, 0.16);
  color: var(--muted);
  font-size: 14px;
  font-weight: 700;
}

.join-row {
  display: flex;
  align-items: stretch;
  gap: 9px;
  width: 100%;
  margin-top: 12px;
}

.code-input {
  flex: 1;
  min-width: 0;
  padding: 11px 14px;
  font-family: var(--font-display);
  font-size: 20px;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  height: 50px;
}

.code-input::placeholder {
  letter-spacing: 0.22em;
  color: rgba(168, 179, 217, 0.35);
  font-size: 18px;
}

.join-row .online-main-btn {
  margin-top: 0;
  height: 50px;
  flex-shrink: 0;
}

.play-error {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 14px;
  padding: 11px 16px;
  border-radius: 14px;
  background: rgba(255, 77, 94, 0.14);
  border: 1px solid rgba(255, 77, 94, 0.36);
  color: #ffb7bd;
  font-size: 16px;
  font-weight: 600;
}

.play-error svg {
  width: 18px;
  height: 18px;
  flex-shrink: 0;
}

.play-foot {
  margin-top: 24px;
  text-align: center;
  font-size: 15px;
  color: var(--muted-2);
}

.play-foot button {
  color: var(--gold);
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.play-foot button:hover {
  color: #ffe792;
}

.play-foot span {
  margin: 0 6px;
  opacity: 0.5;
}

.play-foot b {
  color: var(--gold);
}

.tray-enter-active,
.tray-leave-active {
  transition: opacity 0.28s ease, transform 0.32s var(--ease-pop);
}

.tray-enter-from,
.tray-leave-to {
  opacity: 0;
  transform: translateY(16px) scale(0.985);
}

/* 矮屏桌面（1440×900、1366×768 等）：压缩纵向留白，让设置托盘尽量完整落在首屏 */
@media (min-width: 901px) and (max-height: 950px) {
  .play-main {
    padding-top: 76px;
    padding-bottom: 14px;
  }

  .play-kicker {
    display: none;
  }

  .play-head h1 {
    margin-top: 0;
  }

  .play-head p {
    margin-top: 8px;
    line-height: 1.55;
  }

  .mode-grid {
    margin-top: 14px;
  }

  .mode-card {
    padding: 12px 20px 11px;
  }

  .mode-visual {
    margin: 6px 0;
  }

  .mode-desc {
    margin-top: 5px;
    line-height: 1.6;
  }

  .mode-tags {
    margin-top: 9px;
  }

  .mode-cta {
    margin-top: 11px;
    padding-top: 10px;
  }

  .tray {
    margin-top: 10px;
    padding: 12px 22px;
  }

  .tray-label {
    margin-bottom: 2px;
  }

  .online-col p {
    margin-top: 3px;
    line-height: 1.5;
  }

  .online-main-btn {
    margin-top: 10px;
    padding: 9px 22px;
  }

  .play-foot {
    margin-top: 6px;
  }
}

/* ---------------------------------------------------------------- 响应式 */
@media (max-width: 1020px) {
  .tray-ai {
    grid-template-columns: minmax(210px, 0.9fr) minmax(0, 1.1fr);
  }

  .counter-block {
    border-right: 0;
    padding-right: 0;
  }

  .tray-action {
    grid-column: 1 / -1;
    padding-left: 0;
    padding-top: 16px;
    border-left: 0;
    border-top: 1px dashed rgba(255, 255, 255, 0.14);
    flex-direction: row;
    align-items: center;
    gap: 16px;
  }

  .tray-action .ai-start-btn {
    width: auto;
    min-width: 240px;
    flex-shrink: 0;
  }

  .tray-hint {
    text-align: left;
  }
}

@media (max-width: 820px) {
  .play-main {
    padding: 92px 16px 32px;
  }

  .mode-grid {
    grid-template-columns: 1fr;
    gap: 14px;
    margin-top: 22px;
  }

  .mode-card {
    padding: 16px 16px 16px;
    border-radius: 22px;
  }

  .mode-visual {
    height: 108px;
    margin: 10px 0 9px;
  }

  .mode-desc {
    min-height: 0;
    font-size: 16px;
  }

  .mode-title {
    font-size: 28px;
  }

  .mode-cta {
    margin-top: 12px;
    padding-top: 11px;
    font-size: 18px;
  }

  .tray {
    padding: 18px 16px;
    border-radius: 22px;
  }

  .tray-ai {
    grid-template-columns: 1fr;
    gap: 16px;
  }

  .counter-block {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
  }

  .counter-row {
    justify-content: center;
  }

  .diff-block {
    width: 100%;
  }

  .diff-desc {
    text-align: center;
  }

  .preview-block {
    padding-top: 14px;
    border-top: 1px dashed rgba(255, 255, 255, 0.14);
    width: 100%;
  }

  .pv-players {
    justify-content: center;
  }

  .prize-line {
    justify-content: center;
    text-align: center;
  }

  .tray-action {
    flex-direction: column;
    align-items: stretch;
    gap: 9px;
  }

  .tray-action .ai-start-btn {
    width: 100%;
  }

  .tray-hint {
    text-align: center;
  }

  .tray-online {
    grid-template-columns: 1fr;
    gap: 16px;
  }

  .online-divider {
    height: 22px;
  }

  .online-divider::before {
    top: 50%;
    bottom: auto;
    left: 0;
    right: 0;
    width: auto;
    height: 1px;
    background: repeating-linear-gradient(90deg, rgba(255, 255, 255, 0.2) 0 5px, transparent 5px 11px);
  }

  .join-row {
    flex-direction: column;
  }

  .join-row .online-main-btn {
    width: 100%;
  }

  .online-main-btn {
    width: 100%;
  }
}

@media (max-width: 480px) {
  .play-head h1 {
    font-size: 35px;
  }

  .play-head p {
    font-size: 16px;
  }

  .dc-left {
    margin-left: -76px;
  }

  .dc-right {
    margin-left: 78px;
  }

  .duel-vs {
    transform: translate(-50%, -50%) rotate(-6deg) translateX(52px);
    font-size: 19px;
  }

  .ai-bot {
    width: 40px;
    height: 40px;
    font-size: 25px;
  }

  .bot-1 {
    left: 22%;
  }

  .bot-3 {
    right: 19%;
  }

  .mode-tags span:nth-child(3) {
    display: none;
  }
}
</style>
