<script setup>
import { useRouter } from 'vue-router'
import { playSound } from '../game/audio'

const router = useRouter()

function close() {
  playSound('click')
  // 优先回到来源页面（例如房间内跳转好友页后回到原房间），无站内历史才回首页
  const back = window.history?.state?.back
  if (back) router.back()
  else router.push('/')
}
</script>

<template>
  <button class="close-view-btn" type="button" aria-label="关闭" title="关闭" @click="close">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M6 6l12 12M18 6 6 18" />
    </svg>
  </button>
</template>

<style scoped>
.close-view-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  padding: 0;
  flex-shrink: 0;
  border-radius: 50%;
  border: 1.5px solid rgba(255, 255, 255, 0.22);
  background: rgba(255, 255, 255, 0.08);
  color: var(--cream, #fff6e5);
  cursor: pointer;
  transition: transform 0.16s var(--ease-pop, ease), background 0.16s, border-color 0.16s;
  -webkit-tap-highlight-color: transparent;
}

.close-view-btn:hover {
  background: rgba(255, 255, 255, 0.18);
  border-color: rgba(255, 255, 255, 0.42);
  transform: scale(1.08);
}

.close-view-btn:active {
  transform: scale(0.92);
}

.close-view-btn svg {
  width: 19px;
  height: 19px;
}
</style>
