<script setup>
import { onMounted } from 'vue'
import { RouterView } from 'vue-router'
import AuthModal from './components/AuthModal.vue'
import RulesModal from './components/RulesModal.vue'
import LeaderboardModal from './components/LeaderboardModal.vue'
import { store, dismissToast } from './store'
import { unlockAudio } from './game/audio'

function unlock() {
  unlockAudio()
  window.removeEventListener('pointerdown', unlock)
  window.removeEventListener('keydown', unlock)
}

onMounted(() => {
  window.addEventListener('pointerdown', unlock)
  window.addEventListener('keydown', unlock)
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

    <Teleport to="body">
      <div class="toast-host" aria-live="polite" aria-atomic="false">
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
  .toast-host {
    top: 62px;
  }

  .toast-item {
    font-size: 15px;
  }
}
</style>
