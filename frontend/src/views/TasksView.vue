<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import SiteHeader from '../components/SiteHeader.vue'
import CloseViewButton from '../components/CloseViewButton.vue'
import { store, openAuth, handleUnauthorized, toast } from '../store'
import { playSound } from '../game/audio'
import * as api from '../api'

const router = useRouter()
const tasksData = ref(null)
const claimBusy = ref('')

const loggedIn = computed(() => !!(store.user && store.token))
const claimedDiamondTotal = computed(() => tasksData.value?.claimed_total ?? 0)
const maxDiamondTotal = computed(() => tasksData.value?.max_diamonds ?? 60)

async function loadTasks() {
  if (!store.token) return
  try {
    tasksData.value = await api.fetchTasks()
    store.user.diamonds = tasksData.value.diamonds
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
  }
}

async function onClaimTask(key) {
  if (claimBusy.value) return
  claimBusy.value = key
  playSound('click')
  try {
    const data = await api.claimTask(key)
    tasksData.value = data.tasks
    store.user.diamonds = data.tasks.diamonds
    toast(`任务完成，+${data.amount} 钻石到账！`, 'success', 3600)
    playSound('bean')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else {
      toast(err.message || '领取失败', 'error')
      playSound('error')
    }
  } finally {
    claimBusy.value = ''
  }
}

function goWish() {
  playSound('click')
  router.push('/wish')
}

onMounted(() => {
  if (store.user) loadTasks()
})

watch(
  () => store.user?.id,
  (id) => {
    if (id) loadTasks()
  },
)
</script>

<template>
  <div class="profile-view">
    <SiteHeader />
    <div class="profile-bg" aria-hidden="true">
      <div class="pb-glow pb-g1"></div>
      <div class="pb-glow pb-g2"></div>
      <div class="pb-grid"></div>
    </div>

    <main class="profile-main">
      <div class="profile-heading">
        <div>
          <span class="pf-kicker">DAILY MISSIONS</span>
          <h1>每日任务</h1>
          <p>每天完成登录与对局任务，最多可领取 60 钻石（北京时间零点刷新）。</p>
        </div>
        <CloseViewButton />
      </div>

      <section v-if="!loggedIn" class="guest-card">
        <div class="guest-copy">
          <span class="pf-kicker">MEMBERS ONLY</span>
          <h2>登录后领取每日钻石</h2>
          <p>登录即送 20 钻石，完成对局任务每天最多可领 60 钻石。</p>
          <button class="btn btn-coral guest-login-btn" type="button" @click="openAuth('登录后即可领取每日任务钻石')">登录 / 注册</button>
        </div>
      </section>

      <div v-else class="feature-panel panel tasks-panel">
        <header class="panel-head">
          <div>
            <span class="pf-kicker">DIAMOND REWARDS</span>
            <h3>今日进度</h3>
          </div>
          <span class="owned-count">今日已领 {{ claimedDiamondTotal }} / {{ maxDiamondTotal }} 💎</span>
        </header>
        <p class="tasks-hint">钻石可在「星辉祈愿」抽取角色，160 钻石一抽，70 抽必得限定 UP 角色。</p>
        <div class="task-list">
          <div v-for="t in tasksData?.tasks || []" :key="t.key" class="task-row" :class="{ done: t.claimed }">
            <div class="task-info">
              <b>{{ t.label }}</b>
              <small>进度 {{ t.progress }} / {{ t.target }}</small>
              <div class="task-bar"><i :style="{ width: `${Math.min(100, t.progress / t.target * 100)}%` }"></i></div>
            </div>
            <div class="task-reward">💎 +{{ t.diamonds }}</div>
            <button
              class="btn btn-sm task-claim"
              :class="{ 'btn-cyan': t.claimable, 'btn-ghost': !t.claimable }"
              type="button"
              :disabled="!t.claimable || claimBusy === t.key"
              @click="onClaimTask(t.key)"
            >
              {{ t.claimed ? '已领取 ✓' : claimBusy === t.key ? '领取中…' : t.claimable ? '领取' : '未完成' }}
            </button>
          </div>
        </div>
        <div class="tasks-footer">
          <button class="btn btn-primary btn-sm" type="button" @click="goWish">去星辉祈愿 →</button>
        </div>
      </div>
    </main>
  </div>
</template>

<style scoped>
.tasks-footer {
  margin-top: 18px;
  display: flex;
  justify-content: flex-end;
}
</style>
