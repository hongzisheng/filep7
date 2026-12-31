<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { store } from '../store'
import { playSound } from '../game/audio'

const route = useRoute()
const router = useRouter()

const inGame = computed(() => route.path.startsWith('/game/'))
const dockOpen = ref(false)

watch(() => route.fullPath, () => { dockOpen.value = false })

function closeOnBackdrop() {
  if (dockOpen.value) dockOpen.value = false
}

const items = [
  {
    key: 'friends',
    label: '好友',
    to: '/friends',
    cls: 'dock-friends',
    tip: '好友 · 按 ID 添加、在线状态与签名',
  },
  {
    key: 'bag',
    label: '背包',
    to: '/bag',
    cls: 'dock-bag',
    tip: '礼物背包 · 查看蓝紫礼物',
  },
  {
    key: 'characters',
    label: '角色',
    to: '/characters',
    cls: 'dock-characters',
    tip: '角色管理 · 送礼与皮肤',
  },
  {
    key: 'wish',
    label: '祈愿',
    to: '/wish',
    cls: 'dock-wish',
    tip: '星辉祈愿 · 抽取角色',
  },
]

function go(item) {
  playSound('click')
  dockOpen.value = false
  router.push(item.to)
}

function openSettings() {
  playSound('click')
  dockOpen.value = false
  store.settingsOpen = true
}

function toggleOpen() {
  playSound('click')
  dockOpen.value = !dockOpen.value
}

</script>

<template>
  <nav class="corner-dock" :class="{ compact: inGame, open: dockOpen }" aria-label="快捷入口">
    <div v-if="dockOpen" class="dock-backdrop" @click="closeOnBackdrop"></div>
    <div class="dock-items">
    <button
      v-for="item in items"
      :key="item.key"
      class="dock-btn"
      :class="[item.cls, { active: route.path === item.to }]"
      type="button"
      :title="item.tip"
      :aria-label="item.label"
      @click="go(item)"
    >
      <span class="dock-icon" aria-hidden="true">
        <svg v-if="item.key === 'friends'" viewBox="0 0 28 28" fill="none">
          <circle cx="10" cy="9.5" r="4" fill="rgba(255,255,255,.24)" stroke="currentColor" stroke-width="2.2" />
          <path d="M3.2 23c.6-4.1 3.2-6.3 6.8-6.3s6.2 2.2 6.8 6.3" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" />
          <path d="M18.5 6.6a3.4 3.4 0 0 1 0 6.5M19.4 17.4c2.7.5 4.3 2.3 4.7 5.6" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" />
          <path d="m21.5 5.2 1 2 2 1-2 1-1 2-1-2-2-1 2-1 1-2Z" fill="currentColor" />
        </svg>
        <svg v-else-if="item.key === 'bag'" viewBox="0 0 28 28" fill="none">
          <path d="M6 10h16l1.6 13.2a2 2 0 0 1-2 2.2H6.4a2 2 0 0 1-2-2.2L6 10Z" fill="rgba(255,255,255,.22)" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" />
          <path d="M10 10V7.5a4 4 0 0 1 8 0V10" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" />
          <path d="M10.5 15.5h7M14 13.5v6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" />
        </svg>
        <svg v-else-if="item.key === 'characters'" viewBox="0 0 28 28" fill="none">
          <circle cx="14" cy="9" r="4.2" fill="rgba(255,255,255,.22)" stroke="currentColor" stroke-width="2.2" />
          <path d="M5.5 24c.8-4.4 4-6.7 8.5-6.7s7.7 2.3 8.5 6.7" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" />
          <path d="m9.5 7.5 1.3-3 1.8 1.7M18.5 7.5l-1.3-3-1.8 1.7" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" />
        </svg>
        <svg v-else viewBox="0 0 28 28" fill="none">
          <path d="m14 2.6 3.1 7.6 8.1.6-6.2 5.3 1.9 8-6.9-4.1-6.9 4.1 1.9-8-6.2-5.3 8.1-.6L14 2.6Z" fill="rgba(255,255,255,.24)" stroke="currentColor" stroke-width="2" stroke-linejoin="round" />
          <circle cx="14" cy="13.5" r="2.3" fill="currentColor" />
        </svg>
      </span>
      <span class="dock-label">{{ item.label }}</span>
      <i v-if="item.key === 'friends' && store.unreadChat?.total" class="dock-unread">{{ store.unreadChat.total > 99 ? '99+' : store.unreadChat.total }}</i>
    </button>

    <button
      class="dock-btn dock-settings"
      :class="{ active: store.settingsOpen }"
      type="button"
      title="设置"
      aria-label="设置"
      @click="openSettings"
    >
      <span class="dock-icon" aria-hidden="true">
        <svg viewBox="0 0 28 28" fill="none">
          <path d="M12 2.8h4l.7 2.9c.7.2 1.4.5 2 .9l2.7-1.3 2.8 2.8-1.3 2.7c.4.6.7 1.3.9 2l2.9.7v4l-2.9.7c-.2.7-.5 1.4-.9 2l1.3 2.7-2.8 2.8-2.7-1.3c-.6.4-1.3.7-2 .9l-.7 2.9h-4l-.7-2.9c-.7-.2-1.4-.5-2-.9l-2.7 1.3-2.8-2.8 1.3-2.7c-.4-.6-.7-1.3-.9-2L2.8 16v-4l2.9-.7c.2-.7.5-1.4.9-2l-1.3-2.7 2.8-2.8 2.7 1.3c.6-.4 1.3-.7 2-.9L12 2.8Z" fill="rgba(255,255,255,.18)" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round" />
          <circle cx="14" cy="14" r="3.6" fill="currentColor" fill-opacity=".45" stroke="currentColor" stroke-width="2" />
        </svg>
      </span>
      <span class="dock-label">设置</span>
    </button>
    </div>

    <button
      class="dock-toggle"
      type="button"
      :aria-expanded="dockOpen"
      aria-label="展开快捷入口"
      :title="dockOpen ? '收起快捷入口' : '展开快捷入口'"
      @click="toggleOpen"
    >
      <svg v-if="!dockOpen" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <circle cx="6" cy="6" r="1.6" fill="currentColor" /><circle cx="12" cy="6" r="1.6" fill="currentColor" /><circle cx="18" cy="6" r="1.6" fill="currentColor" />
        <circle cx="6" cy="12" r="1.6" fill="currentColor" /><circle cx="12" cy="12" r="1.6" fill="currentColor" /><circle cx="18" cy="12" r="1.6" fill="currentColor" />
        <circle cx="6" cy="18" r="1.6" fill="currentColor" /><circle cx="12" cy="18" r="1.6" fill="currentColor" /><circle cx="18" cy="18" r="1.6" fill="currentColor" />
      </svg>
      <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true">
        <path d="M6 6l12 12M18 6 6 18" />
      </svg>
      <i v-if="!dockOpen && store.unreadChat?.total" class="dock-unread">{{ store.unreadChat.total > 99 ? '99+' : store.unreadChat.total }}</i>
    </button>
  </nav>
</template>

<style scoped>
.corner-dock {
  position: fixed;
  right: calc(clamp(12px, 2vw, 26px) + env(safe-area-inset-right, 0px));
  bottom: calc(clamp(12px, 2vh, 24px) + env(safe-area-inset-bottom, 0px));
  z-index: 150;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 0;
  pointer-events: none;
}

.dock-items {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 9px;
}

.dock-toggle {
  display: none;
}

.dock-btn {
  position: relative;
  pointer-events: auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  width: 64px;
  height: 64px;
  border-radius: 20px;
  color: #fff;
  border: 2px solid rgba(255, 255, 255, 0.55);
  box-shadow:
    0 6px 0 rgba(10, 12, 32, 0.65),
    0 12px 24px rgba(0, 0, 0, 0.36),
    inset 0 2px 0 rgba(255, 255, 255, 0.42);
  transition: transform 0.2s var(--ease-pop), box-shadow 0.2s, filter 0.2s;
  overflow: hidden;
  isolation: isolate;
}

.dock-btn::before {
  content: '';
  position: absolute;
  inset: -40%;
  background: conic-gradient(from 0deg, rgba(255, 255, 255, 0.55), transparent 28%, rgba(255, 255, 255, 0.18) 55%, transparent 80%, rgba(255, 255, 255, 0.55));
  opacity: 0.32;
  animation: dockSpin 8s linear infinite;
  z-index: -1;
}

.dock-btn:hover {
  transform: translateY(-4px) scale(1.07) rotate(-3deg);
  filter: brightness(1.1) saturate(1.15);
  box-shadow:
    0 9px 0 rgba(10, 12, 32, 0.65),
    0 18px 30px rgba(0, 0, 0, 0.45),
    0 0 22px rgba(255, 255, 255, 0.3);
}

.dock-btn:active {
  transform: translateY(2px) scale(0.96);
  box-shadow: 0 2px 0 rgba(10, 12, 32, 0.65), 0 6px 14px rgba(0, 0, 0, 0.3);
}

.dock-btn.active {
  outline: 2px solid #ffe873;
  outline-offset: 2px;
}

.dock-icon {
  display: inline-flex;
  width: 34px;
  height: 34px;
  filter: drop-shadow(0 2px 3px rgba(0, 0, 0, 0.32));
}

.dock-icon svg {
  width: 100%;
  height: 100%;
}

.dock-label {
  font-family: var(--font-cn);
  font-size: 11px;
  font-weight: 800;
  line-height: 1;
  letter-spacing: 0.08em;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.5);
}

.dock-unread {
  position: absolute;
  top: -4px;
  right: -4px;
  min-width: 20px;
  height: 20px;
  padding: 0 5px;
  border-radius: 99px;
  background: #ff4d6d;
  border: 2px solid rgba(255, 255, 255, 0.9);
  color: #fff;
  font-style: normal;
  font-size: 11px;
  font-weight: 900;
  line-height: 16px;
  text-align: center;
  z-index: 2;
  box-shadow: 0 2px 8px rgba(255, 77, 109, 0.5);
}

.dock-friends {
  background: linear-gradient(145deg, #7dffb2 0%, #2ee6a8 48%, #0ea5b7 100%);
}

.dock-bag {
  background: linear-gradient(145deg, #ffb347 0%, #ff6b6b 52%, #e6398e 100%);
}

.dock-characters {
  background: linear-gradient(145deg, #ff8ad4 0%, #b56cff 52%, #6c5ce7 100%);
}

.dock-wish {
  background: linear-gradient(145deg, #5ee7ff 0%, #45a8ff 48%, #7b5cff 100%);
}

.dock-settings {
  margin-top: 3px;
  background: linear-gradient(145deg, #ffd166 0%, #ff7b54 33%, #d946ef 68%, #5ee7ff 100%);
}

.dock-settings::before {
  animation-duration: 5.5s;
  opacity: 0.42;
}

@keyframes dockSpin {
  to {
    transform: rotate(360deg);
  }
}

.corner-dock.compact .dock-items {
  gap: 6px;
}

.corner-dock.compact .dock-btn {
  width: 48px;
  height: 48px;
  border-radius: 15px;
}

.corner-dock.compact .dock-icon {
  width: 27px;
  height: 27px;
}

.corner-dock.compact .dock-label {
  display: none;
}

/* 移动端 / 触屏：默认收起为右下角小圆钮，点击展开横排快捷入口，避免遮挡牌桌 */
@media (max-width: 760px), (pointer: coarse) {
  .corner-dock {
    right: 10px;
    bottom: calc(10px + env(safe-area-inset-bottom, 0px));
  }

  .dock-toggle {
    display: flex;
    align-items: center;
    justify-content: center;
    position: relative;
    pointer-events: auto;
    width: 46px;
    height: 46px;
    padding: 0;
    border-radius: 50%;
    color: #fff;
    border: 2px solid rgba(255, 255, 255, 0.65);
    background: linear-gradient(145deg, #ffd166 0%, #ff7b54 36%, #b56cff 72%, #5ee7ff 100%);
    box-shadow: 0 5px 0 rgba(10, 12, 32, 0.6), 0 10px 22px rgba(0, 0, 0, 0.38);
    -webkit-tap-highlight-color: transparent;
  }

  .dock-toggle svg {
    width: 22px;
    height: 22px;
    filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.35));
  }

  .dock-toggle:active {
    transform: translateY(2px) scale(0.95);
  }

  .dock-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    z-index: -1;
    background: rgba(4, 7, 20, 0.42);
    pointer-events: auto;
  }

  .dock-items,
  .corner-dock.compact .dock-items {
    display: none;
    position: absolute;
    right: 0;
    bottom: 56px;
    flex-direction: row;
    align-items: center;
    gap: 7px;
    pointer-events: auto;
  }

  .corner-dock.open .dock-items {
    display: flex;
  }

  .corner-dock.open .dock-btn,
  .corner-dock.compact.open .dock-btn {
    width: 44px;
    height: 44px;
    border-radius: 14px;
    box-shadow: 0 4px 0 rgba(10, 12, 32, 0.55), 0 8px 16px rgba(0, 0, 0, 0.3);
  }

  .corner-dock.open .dock-icon,
  .corner-dock.compact.open .dock-icon {
    width: 23px;
    height: 23px;
  }

  .dock-label,
  .corner-dock.compact .dock-label {
    display: none;
  }
}
</style>

<!-- 仅竖屏进行中的牌局（GameView 会给 body 加 f7-portrait-game）：悬浮坞展开成右侧竖排图标栏 -->
<style>
@media (max-width: 900px) and (orientation: portrait) {
  body.f7-portrait-game .corner-dock.compact {
    right: calc(5px + env(safe-area-inset-right, 0px));
    bottom: calc(12px + env(safe-area-inset-bottom, 0px));
    z-index: 160;
  }

  body.f7-portrait-game .corner-dock.compact .dock-toggle {
    display: none;
  }

  body.f7-portrait-game .corner-dock.compact .dock-items,
  body.f7-portrait-game .corner-dock.compact.open .dock-items {
    position: static;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 6px;
    pointer-events: auto;
  }

  body.f7-portrait-game .corner-dock.compact .dock-btn,
  body.f7-portrait-game .corner-dock.compact.open .dock-btn {
    width: 36px;
    height: 36px;
    border-radius: 12px;
    border-width: 1.5px;
    gap: 0;
    box-shadow:
      0 3px 0 rgba(10, 12, 32, 0.6),
      0 6px 12px rgba(0, 0, 0, 0.34),
      inset 0 1px 0 rgba(255, 255, 255, 0.38);
  }

  body.f7-portrait-game .corner-dock.compact .dock-btn::before {
    opacity: 0.24;
  }

  body.f7-portrait-game .corner-dock.compact .dock-btn:hover,
  body.f7-portrait-game .corner-dock.compact .dock-btn:active {
    transform: none;
  }

  body.f7-portrait-game .corner-dock.compact .dock-btn:active {
    transform: scale(0.93);
  }

  body.f7-portrait-game .corner-dock.compact .dock-icon,
  body.f7-portrait-game .corner-dock.compact.open .dock-icon {
    width: 21px;
    height: 21px;
  }

  body.f7-portrait-game .corner-dock.compact .dock-label {
    display: none;
  }

  body.f7-portrait-game .corner-dock.compact .dock-settings {
    margin-top: 2px;
  }

  body.f7-portrait-game .corner-dock.compact .dock-unread {
    top: -4px;
    right: -4px;
    min-width: 16px;
    height: 16px;
    padding: 0 4px;
    border-width: 1.5px;
    font-size: 9px;
    line-height: 13px;
  }
}
</style>
