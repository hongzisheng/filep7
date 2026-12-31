<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { store, claimDaily, doLogout, toggleSound, openAuth, refreshMe } from '../store'
import { avatarInfo } from '../game/cards'
import { playSound } from '../game/audio'

const route = useRoute()
const menuOpen = ref(false)
const rootEl = ref(null)

const myAvatar = computed(() => avatarInfo(store.user?.avatar, store.user?.nickname))

function openLogin() {
  playSound('click')
  openAuth('')
}

function openRules() {
  playSound('click')
  store.rulesOpen = true
}

async function onClaim() {
  menuOpen.value = false
  await claimDaily()
}

async function onLogout() {
  menuOpen.value = false
  await doLogout()
}

function onDocClick(event) {
  if (menuOpen.value && rootEl.value && !rootEl.value.querySelector('.user-menu-wrap')?.contains(event.target)) {
    menuOpen.value = false
  }
}

async function onOpenMenu() {
  menuOpen.value = !menuOpen.value
  if (menuOpen.value) refreshMe()
}

watch(() => route.fullPath, () => {
  menuOpen.value = false
})

onMounted(() => {
  document.addEventListener('click', onDocClick)
  window.addEventListener('flip7:open-rules', openRules)
})
onBeforeUnmount(() => {
  document.removeEventListener('click', onDocClick)
  window.removeEventListener('flip7:open-rules', openRules)
})
</script>

<template>
  <header ref="rootEl" class="site-header">
    <RouterLink to="/" class="brand" aria-label="Flip Seven 首页" @click="playSound('click')">
      <span class="brand-mark">F<span>7</span></span>
      <span class="brand-text">
        <b>FLIP SEVEN</b>
        <small>七连翻</small>
      </span>
    </RouterLink>

    <div class="header-actions">
      <template v-if="store.user">
        <RouterLink class="icon-btn hide-sm" to="/tasks" title="每日任务 · 领取钻石" aria-label="每日任务" @click="playSound('click')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="4" y="4" width="16" height="16" rx="3" />
            <path d="m8 9.5 1.8 1.8L13 8M8 15.5h8M14 11.3l1.8 1.8L18 10.4" />
          </svg>
        </RouterLink>
      </template>
      <button class="icon-btn" type="button" aria-label="玩法规则" title="玩法规则" @click="openRules">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z" />
          <path d="M4 5.5v16M8 7.5h8M8 11h6" />
        </svg>
      </button>
      <button class="icon-btn hide-xs" type="button" :aria-label="store.soundOn ? '关闭音效' : '开启音效'" :title="store.soundOn ? '音效：开' : '音效：关'" @click="toggleSound">
        <svg v-if="store.soundOn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 9.5v5h3.5L12 18V6L7.5 9.5z" fill="currentColor" />
          <path d="M15.5 9a4.2 4.2 0 0 1 0 6M18.2 6.5a8 8 0 0 1 0 11" />
        </svg>
        <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M4 9.5v5h3.5L12 18V6L7.5 9.5z" fill="currentColor" />
          <path d="m16 9.5 5 5m0-5-5 5" />
        </svg>
      </button>
      <button class="icon-btn hide-xs" type="button" aria-label="排行榜" title="排行榜 · 豆子 / 段位" @click="store.leaderboardOpen = true; playSound('click')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M8 4h8v5a4 4 0 0 1-8 0z" />
          <path d="M8 6H4.5v1.5A3 3 0 0 0 7.5 10.5M16 6h3.5v1.5a3 3 0 0 1-3 3M12 13v4M8.5 21h7M10 17h4" />
        </svg>
      </button>

      <template v-if="store.user">
        <button v-if="!store.user.claimed_today" class="daily-gift" type="button" title="领取今日登录豆子" @click="onClaim">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="4" y="9" width="16" height="11" rx="2" />
            <path d="M4 13h16M12 9v11M12 9c-1.5-3.5-5.5-3.6-5.5-1.3C6.5 9 9 9 12 9Zm0 0c1.5-3.5 5.5-3.6 5.5-1.3C17.5 9 15 9 12 9Z" />
          </svg>
          <span>+200</span>
        </button>
        <div class="beans-pill" title="我的豆子">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M15.5 4.2c3 1.8 4.4 5.4 3 9-1.5 4-6 6.5-10.2 6.1-2.7-.2-4.3-2-4-4.4.3-2.3 2.7-3.2 4.5-2.6.1-2.6 2.2-4.5 4.3-4.9 1-.2 1.8-.1 2.4.2Z" fill="currentColor" fill-opacity=".22" />
            <path d="M8.8 12.3c1.3.7 2.7.8 4.2.3" />
          </svg>
          <b>{{ store.user.beans }}</b>
        </div>
        <RouterLink class="diamond-pill" to="/wish" title="我的钻石 · 去星辉祈愿" @click="playSound('click')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round">
            <path d="M6 3h12l4 6-10 12L2 9z" fill="currentColor" fill-opacity=".28" />
            <path d="M2 9h20M6 3l4 6 2 12M18 3l-4 6-2 12" />
          </svg>
          <b>{{ store.user.diamonds ?? 0 }}</b>
        </RouterLink>
        <div class="user-menu-wrap">
          <button class="user-chip" type="button" :aria-expanded="menuOpen" @click="onOpenMenu">
            <span class="user-avatar">
              <img v-if="myAvatar.kind === 'image'" :src="myAvatar.src" alt="" />
              <template v-else>{{ myAvatar.text }}</template>
            </span>
            <span class="uname">{{ store.user.nickname }}</span>
            <svg class="chev" :class="{ open: menuOpen }" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6" /></svg>
          </button>
          <Transition name="fade">
            <div v-if="menuOpen" class="user-menu">
              <div class="um-head">
                <span class="user-avatar lg">
                  <img v-if="myAvatar.kind === 'image'" :src="myAvatar.src" alt="" />
                  <template v-else>{{ myAvatar.text }}</template>
                </span>
                <div>
                  <strong>{{ store.user.nickname }}</strong>
                  <small>已入座 {{ store.user.games }} 局 · 夺冠 {{ store.user.wins }} 次</small>
                  <small v-if="store.user.rank" class="um-rank">🏅 {{ store.user.rank.label }}</small>
                </div>
              </div>
              <div class="um-beans">
                <span>豆子余额</span>
                <b>{{ store.user.beans }}</b>
              </div>
              <div class="um-beans diamond">
                <span>钻石余额</span>
                <b>💎 {{ store.user.diamonds ?? 0 }}</b>
              </div>
              <RouterLink class="um-action um-profile" to="/profile" @click="menuOpen = false; playSound('click')">个人中心</RouterLink>
              <RouterLink class="um-action" to="/tasks" @click="menuOpen = false; playSound('click')">每日任务</RouterLink>
              <button v-if="!store.user.claimed_today" class="um-action gift" type="button" @click="onClaim">领取今日豆子 +200</button>
              <div v-else class="um-claimed">今日豆子已领取 ✓</div>
              <button class="um-action" type="button" @click="menuOpen = false; store.leaderboardOpen = true">查看排行榜</button>
              <button class="um-action danger" type="button" @click="onLogout">退出登录</button>
            </div>
          </Transition>
        </div>
      </template>
      <template v-else>
        <div class="beans-pill hint" title="每日首次登录自动到账 200 豆子">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M15.5 4.2c3 1.8 4.4 5.4 3 9-1.5 4-6 6.5-10.2 6.1-2.7-.2-4.3-2-4-4.4.3-2.3 2.7-3.2 4.5-2.6.1-2.6 2.2-4.5 4.3-4.9 1-.2 1.8-.1 2.4.2Z" fill="currentColor" fill-opacity=".22" />
            <path d="M8.8 12.3c1.3.7 2.7.8 4.2.3" />
          </svg>
          <span>每日 +200</span>
        </div>
        <button class="btn btn-sm btn-coral login-btn" type="button" @click="openLogin">登录 / 注册</button>
      </template>
    </div>
  </header>
</template>

<style scoped>
.site-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 120;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: calc(16px + env(safe-area-inset-top, 0px))
    calc(clamp(16px, 3vw, 40px) + env(safe-area-inset-right, 0px))
    16px
    calc(clamp(16px, 3vw, 40px) + env(safe-area-inset-left, 0px));
  background: linear-gradient(180deg, rgba(7, 10, 28, 0.86) 0%, rgba(7, 10, 28, 0.38) 62%, transparent 100%);
  pointer-events: none;
}

.site-header > * {
  pointer-events: auto;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 11px;
  flex-shrink: 0;
}

.brand-mark {
  display: inline-flex;
  align-items: baseline;
  justify-content: center;
  width: 50px;
  height: 50px;
  padding-top: 9px;
  border-radius: 13px;
  background: linear-gradient(160deg, #ff6a5e 0%, #e0314b 60%, #b02145 100%);
  border: 2px solid #17112d;
  box-shadow: 0 4px 0 #17112d, inset 0 0 0 2px rgba(255, 233, 198, 0.35);
  color: #ffe8c2;
  font-family: var(--font-heavy);
  font-size: 22px;
  line-height: 1;
  transform: rotate(-4deg);
  transition: transform 0.25s var(--ease-pop);
}

.brand:hover .brand-mark {
  transform: rotate(4deg) scale(1.05);
}

.brand-mark span {
  color: var(--gold);
  margin-left: 1px;
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1;
}

.brand-text b {
  font-family: var(--font-display);
  font-size: 17px;
  letter-spacing: 0.045em;
  color: var(--cream);
}

.brand-text small {
  margin-top: 4px;
  font-family: var(--font-cn);
  font-size: 14px;
  letter-spacing: 0.26em;
  color: var(--gold);
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.header-actions .icon-btn {
  width: 48px;
  height: 48px;
  border-radius: 15px;
}

.header-actions .icon-btn svg {
  width: 24px;
  height: 24px;
}

.beans-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 46px;
  padding: 0 15px;
  border-radius: 999px;
  background: rgba(255, 212, 71, 0.12);
  border: 1px solid rgba(255, 212, 71, 0.38);
  color: var(--gold);
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.beans-pill svg {
  width: 19px;
  height: 19px;
}

.beans-pill b {
  font-size: 19px;
}

.beans-pill.hint {
  color: #ffe6a0;
  background: rgba(255, 255, 255, 0.05);
  border-color: rgba(255, 255, 255, 0.14);
  font-size: 15px;
  font-weight: 700;
}

.diamond-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 46px;
  padding: 0 15px;
  border-radius: 999px;
  background: rgba(122, 214, 255, 0.13);
  border: 1px solid rgba(122, 214, 255, 0.42);
  color: #a9eaff;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  text-decoration: none;
  transition: transform 0.15s, filter 0.15s;
}

.diamond-pill:hover {
  transform: translateY(-2px);
  filter: brightness(1.1);
}

.diamond-pill svg {
  width: 18px;
  height: 18px;
}

.diamond-pill b {
  font-size: 19px;
}

.daily-gift {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 46px;
  padding: 0 14px;
  border-radius: 999px;
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 2px solid #2a1530;
  color: #2a1530;
  font-weight: 900;
  font-size: 17px;
  box-shadow: 0 3px 0 #a33a1e;
  animation: giftBounce 1.6s ease-in-out infinite;
}

.daily-gift svg {
  width: 18px;
  height: 18px;
}

.daily-gift:hover {
  filter: brightness(1.06);
}

@keyframes giftBounce {
  0%,
  100% {
    transform: translateY(0) rotate(-2deg);
  }
  50% {
    transform: translateY(-3px) rotate(2deg);
  }
}

.user-menu-wrap {
  position: relative;
}

.user-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 48px;
  padding: 0 12px 0 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.07);
  border: 1px solid rgba(255, 255, 255, 0.16);
  color: var(--cream);
  font-size: 17px;
  font-weight: 700;
  transition: background 0.18s, border-color 0.18s;
}

.user-chip:hover {
  background: rgba(255, 255, 255, 0.12);
  border-color: rgba(255, 212, 71, 0.45);
}

.user-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  overflow: hidden;
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 55%, #a44bff);
  border: 2px solid rgba(255, 255, 255, 0.35);
  color: #fff;
  font-family: var(--font-cn);
  font-size: 20px;
  font-weight: 700;
  line-height: 1;
  flex-shrink: 0;
}

.user-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.user-avatar.lg {
  width: 42px;
  height: 42px;
  font-size: 25px;
}

.uname {
  max-width: 108px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chev {
  width: 15px;
  height: 15px;
  color: var(--muted);
  transition: transform 0.2s;
}

.chev.open {
  transform: rotate(180deg);
}

.user-menu {
  position: absolute;
  right: 0;
  top: calc(100% + 10px);
  width: 262px;
  padding: 14px;
  border-radius: 18px;
  background: linear-gradient(180deg, #1a2454, #101638);
  border: 1px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 24px 50px rgba(0, 0, 0, 0.5);
  z-index: 130;
}

.um-head {
  display: flex;
  align-items: center;
  gap: 11px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.09);
}

.um-head div {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.um-head strong {
  font-size: 18px;
  color: var(--cream);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.um-head small {
  margin-top: 2px;
  font-size: 14px;
  color: var(--muted);
}

.um-rank {
  color: #ffe6a0 !important;
  font-weight: 700;
}

.um-beans {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 12px 0 10px;
  padding: 9px 12px;
  border-radius: 12px;
  background: rgba(255, 212, 71, 0.1);
  border: 1px solid rgba(255, 212, 71, 0.22);
  color: #ffe6a0;
  font-size: 15px;
}

.um-beans b {
  font-family: var(--font-heavy);
  font-size: 24px;
  color: var(--gold);
  letter-spacing: 0.02em;
}

.um-beans.diamond {
  margin: 0 0 10px;
  background: rgba(122, 214, 255, 0.1);
  border-color: rgba(122, 214, 255, 0.28);
  color: #a9eaff;
}

.um-beans.diamond b {
  color: #a9eaff;
}

.um-action {
  display: block;
  width: 100%;
  padding: 9px 12px;
  margin-top: 6px;
  border-radius: 11px;
  text-align: left;
  color: var(--cream);
  font-size: 17px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.05);
  transition: background 0.18s, color 0.18s;
}

.um-action:hover {
  background: rgba(255, 255, 255, 0.12);
}

.um-action.gift {
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  color: #2a1530;
  font-weight: 800;
  text-align: center;
}

.um-action.danger:hover {
  background: rgba(255, 77, 94, 0.22);
  color: #ffb3ba;
}

.um-claimed {
  margin-top: 6px;
  padding: 9px 12px;
  border-radius: 11px;
  background: rgba(53, 208, 127, 0.1);
  color: #8be6b4;
  font-size: 15px;
  font-weight: 600;
}

@media (max-width: 720px) {
  .site-header {
    padding: calc(10px + env(safe-area-inset-top, 0px))
      calc(12px + env(safe-area-inset-right, 0px))
      10px
      calc(12px + env(safe-area-inset-left, 0px));
    gap: 8px;
  }

  .brand-text small {
    display: none;
  }

  .brand-text b {
    font-size: 15px;
  }

  .brand-mark {
    width: 44px;
    height: 44px;
    font-size: 22px;
    padding-top: 8px;
  }

  .header-actions {
    gap: 6px;
  }

  .header-actions .icon-btn {
    width: 46px;
    height: 46px;
    border-radius: 14px;
  }

  .hide-sm {
    display: none;
  }

  .beans-pill.hint,
  .diamond-pill {
    display: none;
  }

  .uname,
  .chev {
    display: none;
  }

  .user-chip {
    padding: 0 5px;
  }

  .beans-pill {
    height: 44px;
    padding: 0 12px;
    font-size: 16px;
  }

  .beans-pill b {
    font-size: 19px;
  }

  .user-chip {
    height: 46px;
    padding: 0 8px 0 5px;
  }

  .user-avatar {
    width: 36px;
    height: 36px;
    font-size: 21px;
  }

  .login-btn {
    min-height: 44px;
    padding: 9px 14px;
    font-size: 16px;
  }

  .daily-gift {
    height: 44px;
    padding: 0 11px;
  }
}

@media (max-width: 480px) {
  .hide-xs {
    display: none;
  }

  .brand-text {
    display: none;
  }
}
</style>
