<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { store, submitAuth, closeAuth } from '../store'
import FlipCard from './FlipCard.vue'
import { playSound } from '../game/audio'

const nickname = ref('')
const pin = ref('')
const showPin = ref(false)
const error = ref('')
const loading = ref(false)
const nickInput = ref(null)

watch(
  () => store.authOpen,
  (open) => {
    if (open) {
      error.value = ''
      pin.value = ''
      showPin.value = false
      loading.value = false
      nextTick(() => nickInput.value?.focus())
    }
  },
)

function close() {
  if (loading.value) return
  playSound('click')
  closeAuth()
}

function onPinInput(event) {
  pin.value = String(event.target.value || '').replace(/\D/g, '').slice(0, 4)
  event.target.value = pin.value
}

async function submit() {
  if (loading.value) return
  error.value = ''
  const nick = nickname.value.trim()
  if (nick.length < 2 || nick.length > 12) {
    error.value = '昵称需为 2–12 个字符'
    return
  }
  if (/\s/.test(nick)) {
    error.value = '昵称不能包含空格'
    return
  }
  if (!/^\d{4}$/.test(pin.value)) {
    error.value = '口令需为 4 位数字'
    return
  }
  loading.value = true
  playSound('click')
  try {
    await submitAuth({ nickname: nick, pin: pin.value })
  } catch (err) {
    error.value = err.message || '登录失败，请稍后再试'
    playSound('error')
  } finally {
    loading.value = false
  }
}

function onKeydown(event) {
  if (event.key === 'Escape' && store.authOpen) close()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="store.authOpen" class="modal-backdrop auth-backdrop" @mousedown.self="close">
        <div class="auth-card" role="dialog" aria-modal="true" aria-labelledby="auth-title">
          <button class="modal-close auth-close" type="button" aria-label="关闭" @click="close">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
          </button>

          <div class="auth-art" aria-hidden="true">
            <div class="art-glow"></div>
            <div class="art-cards">
              <div class="art-card c1"><FlipCard card="N12" :size="72" /></div>
              <div class="art-card c2"><FlipCard card="X2" :size="88" /></div>
              <div class="art-card c3"><FlipCard card="N7" :size="104" /></div>
              <div class="art-card c4"><FlipCard card="SECOND_CHANCE" :size="74" /></div>
              <div class="art-card c5"><FlipCard back :size="68" /></div>
            </div>
            <div class="art-copy">
              <span class="art-kicker">MEMBERS ONLY</span>
              <h2>入座，<br />开翻！</h2>
              <ul>
                <li><i></i>每日首次登录自动到账 200 豆子</li>
                <li><i></i>豆子随对局结算，冠军拿得更多</li>
                <li><i></i>换设备也能找回昵称与战绩</li>
              </ul>
            </div>
          </div>

          <div class="auth-form-panel">
            <div class="auth-heading">
              <span class="auth-kicker">WELCOME TO THE TABLE</span>
              <h2 id="auth-title">登录 / 注册</h2>
              <p v-if="store.authMessage" class="auth-context">{{ store.authMessage }}</p>
              <p v-else class="auth-sub">输入昵称与 4 位口令。首次使用的昵称会自动注册。</p>
            </div>

            <form class="auth-form" novalidate @submit.prevent="submit">
              <label class="field">
                <span class="field-label">昵称</span>
                <div class="input-wrap">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <circle cx="12" cy="8" r="4" /><path d="M4.5 20c.8-4 3.8-6 7.5-6s6.7 2 7.5 6" />
                  </svg>
                  <input
                    ref="nickInput"
                    v-model="nickname"
                    class="text-input"
                    type="text"
                    maxlength="12"
                    placeholder="例如：牌桌小王子"
                    autocomplete="nickname"
                    :disabled="loading"
                  />
                </div>
              </label>

              <label class="field">
                <span class="field-label">4 位口令</span>
                <div class="input-wrap">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <rect x="4.5" y="10" width="15" height="10" rx="2.5" /><path d="M8 10V7.5a4 4 0 0 1 8 0V10M12 14v2.5" />
                  </svg>
                  <input
                    :value="pin"
                    class="text-input pin-input"
                    :type="showPin ? 'text' : 'password'"
                    inputmode="numeric"
                    maxlength="4"
                    placeholder="••••"
                    autocomplete="current-password"
                    :disabled="loading"
                    @input="onPinInput"
                  />
                  <button class="pin-eye" type="button" :aria-label="showPin ? '隐藏口令' : '显示口令'" @click="showPin = !showPin">
                    <svg v-if="showPin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M2.5 12S6 5.8 12 5.8 21.5 12 21.5 12 18 18.2 12 18.2 2.5 12 2.5 12Z" /><circle cx="12" cy="12" r="3" />
                    </svg>
                    <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                      <path d="M4 4l16 16M10 6.1c.6-.2 1.3-.3 2-.3 6 0 9.5 6.2 9.5 6.2a17 17 0 0 1-3 3.8M6.2 7.9A16.6 16.6 0 0 0 2.5 12S6 18.2 12 18.2c1.2 0 2.3-.2 3.3-.6" />
                    </svg>
                  </button>
                </div>
              </label>

              <Transition name="fade">
                <p v-if="error" class="auth-error" role="alert">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="12" r="9" /><path d="M12 7.5v5.5M12 16.4v.2" /></svg>
                  {{ error }}
                </p>
              </Transition>

              <button class="btn btn-lg btn-coral auth-submit" type="submit" :disabled="loading">
                <span v-if="!loading">入座开玩</span>
                <span v-else class="loading-label"><i class="spinner"></i>正在入座…</span>
                <svg v-if="!loading" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
              </button>

              <p class="auth-note">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 5 6v5c0 4.4 2.8 7.6 7 10 4.2-2.4 7-5.6 7-10V6z" /><path d="m9 12 2.2 2.2L15.2 10" /></svg>
                首次登录自动领取每日 200 豆子 · 口令仅用于本地牌局账户
              </p>
            </form>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.auth-backdrop {
  z-index: 420;
}

.auth-card {
  position: relative;
  display: grid;
  grid-template-columns: 0.9fr 1.1fr;
  width: min(100%, 840px);
  max-height: calc(100dvh - 44px);
  overflow: hidden;
  border-radius: 28px;
  background: linear-gradient(180deg, #18214c 0%, #0e1434 100%);
  border: 1px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 36px 90px rgba(0, 0, 0, 0.65);
  animation: popIn 0.3s var(--ease-pop);
}

.auth-close {
  position: absolute;
  top: 16px;
  right: 16px;
  z-index: 5;
}

.auth-art {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 540px;
  padding: 28px;
  overflow: hidden;
  background:
    radial-gradient(90% 60% at 30% 10%, rgba(255, 196, 71, 0.3), transparent 60%),
    radial-gradient(80% 70% at 90% 100%, rgba(255, 77, 94, 0.4), transparent 65%),
    linear-gradient(155deg, #3c1a58 0%, #6b1c4f 52%, #a4283f 100%);
  border-right: 1px solid rgba(255, 255, 255, 0.1);
}

.auth-art::before {
  content: '';
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255, 255, 255, 0.14) 1px, transparent 1.4px);
  background-size: 16px 16px;
  opacity: 0.55;
  mask-image: linear-gradient(180deg, black, transparent 72%);
}

.art-glow {
  position: absolute;
  width: 260px;
  height: 260px;
  left: 50%;
  top: 34%;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  background: radial-gradient(circle, rgba(255, 212, 71, 0.36) 0%, transparent 68%);
  filter: blur(4px);
}

.art-cards {
  position: relative;
  height: 300px;
  margin-top: 8px;
}

.art-card {
  position: absolute;
  filter: drop-shadow(0 14px 18px rgba(0, 0, 0, 0.38));
  animation: floatY 4.6s ease-in-out infinite;
}

.art-card.c1 {
  left: 2%;
  top: 46px;
  transform: rotate(-18deg);
  animation-delay: -0.8s;
}

.art-card.c2 {
  right: 3%;
  top: 62px;
  transform: rotate(14deg);
  animation-delay: -1.9s;
}

.art-card.c3 {
  left: 50%;
  top: 92px;
  margin-left: -52px;
  z-index: 3;
  animation-delay: -0.2s;
  filter: drop-shadow(0 18px 24px rgba(0, 0, 0, 0.45));
}

.art-card.c4 {
  left: 13%;
  top: 164px;
  transform: rotate(-7deg);
  z-index: 2;
  animation-delay: -2.6s;
}

.art-card.c5 {
  right: 13%;
  top: 172px;
  transform: rotate(9deg);
  z-index: 2;
  animation-delay: -3.4s;
}

.art-copy {
  position: relative;
  z-index: 3;
}

.art-kicker {
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.16em;
  color: rgba(255, 231, 170, 0.85);
}

.art-copy h2 {
  margin-top: 10px;
  font-family: var(--font-cn);
  font-size: 42px;
  line-height: 1.12;
  color: var(--cream);
  text-shadow: 0 4px 0 rgba(60, 10, 40, 0.5);
}

.art-copy ul {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 18px;
  font-size: 15px;
  color: rgba(255, 244, 225, 0.9);
}

.art-copy li {
  display: flex;
  align-items: center;
  gap: 8px;
}

.art-copy li i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--gold);
  box-shadow: 0 0 0 3px rgba(255, 212, 71, 0.2);
  flex-shrink: 0;
}

.auth-form-panel {
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 44px 40px 34px;
  overflow-y: auto;
}

.auth-heading .auth-kicker {
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.14em;
  color: var(--gold);
}

.auth-heading h2 {
  margin-top: 10px;
  font-family: var(--font-cn);
  font-size: 38px;
  line-height: 1.15;
  color: var(--cream);
  letter-spacing: 0.02em;
}

.auth-sub,
.auth-context {
  margin-top: 9px;
  font-size: 17px;
  line-height: 1.65;
  color: var(--muted);
}

.auth-context {
  padding: 9px 12px;
  border-radius: 11px;
  background: rgba(255, 212, 71, 0.1);
  border: 1px solid rgba(255, 212, 71, 0.25);
  color: #ffe6a0;
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 24px;
}

.input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.input-wrap > svg {
  position: absolute;
  left: 14px;
  width: 20px;
  height: 20px;
  color: var(--muted-2);
  pointer-events: none;
  z-index: 2;
}

.input-wrap .text-input {
  padding-left: 44px;
}

.pin-input {
  letter-spacing: 0.5em;
  font-family: var(--font-display);
  font-size: 21px;
  padding-right: 50px;
}

.pin-input::placeholder {
  letter-spacing: 0.25em;
}

.pin-eye {
  position: absolute;
  right: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: 10px;
  color: var(--muted);
  transition: color 0.18s, background 0.18s;
}

.pin-eye:hover {
  color: var(--gold);
  background: rgba(255, 255, 255, 0.08);
}

.pin-eye svg {
  width: 19px;
  height: 19px;
}

.auth-error {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: -4px 0 0;
  padding: 9px 12px;
  border-radius: 11px;
  background: rgba(255, 77, 94, 0.14);
  border: 1px solid rgba(255, 77, 94, 0.35);
  color: #ffb3ba;
  font-size: 15px;
  font-weight: 600;
}

.auth-error svg {
  width: 17px;
  height: 17px;
  flex-shrink: 0;
}

.auth-submit {
  width: 100%;
  margin-top: 4px;
}

.auth-submit svg {
  width: 21px;
  height: 21px;
}

.loading-label {
  display: inline-flex;
  align-items: center;
  gap: 9px;
}

.spinner {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 3px solid rgba(42, 21, 48, 0.25);
  border-top-color: #2a1530;
  animation: spinSlow 0.7s linear infinite;
}

.auth-note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  font-size: 14px;
  line-height: 1.55;
  color: var(--muted-2);
}

.auth-note svg {
  width: 16px;
  height: 16px;
  flex-shrink: 0;
  margin-top: 1px;
  color: var(--teal);
}

@media (max-width: 760px) {
  .auth-card {
    grid-template-columns: 1fr;
    width: 100%;
    max-height: calc(100dvh - 24px);
    overflow-y: auto;
    border-radius: 24px;
  }

  .auth-art {
    min-height: 0;
    height: 160px;
    padding: 18px 20px;
    border-right: 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  }

  .art-cards {
    position: absolute;
    right: -12px;
    top: -18px;
    width: 210px;
    height: 200px;
    transform: scale(0.62);
    transform-origin: top right;
  }

  .art-card.c3 {
    margin-left: -52px;
  }

  .art-copy {
    margin-top: auto;
  }

  .art-copy h2 {
    font-size: 31px;
  }

  .art-copy h2 br {
    display: none;
  }

  .art-copy ul {
    display: none;
  }

  .auth-form-panel {
    padding: 22px 20px 22px;
    overflow: visible;
  }

  .auth-heading h2 {
    font-size: 30px;
  }

  .auth-form {
    margin-top: 16px;
    gap: 13px;
  }

  .auth-close {
    top: 10px;
    right: 10px;
  }
}
</style>
