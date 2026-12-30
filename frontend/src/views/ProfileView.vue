<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import SiteHeader from '../components/SiteHeader.vue'
import FlipCard from '../components/FlipCard.vue'
import { store, openAuth, claimDaily, doLogout, updateProfile, uploadAvatar, handleUnauthorized, toast } from '../store'
import { avatarInfo } from '../game/cards'
import { playSound } from '../game/audio'
import * as api from '../api'

const router = useRouter()

const FALLBACK_PRESETS = [
  '🦊', '🐱', '🐼', '🐸', '🐯', '🦁', '🐵', '🐰', '🐻', '🐨', '🐧', '🐲',
  '🦄', '🐙', '🦉', '🐳', '🤖', '😎', '🤠', '🧙', '🦸', '👑', '🍀', '🎲',
]
const GENDER_OPTIONS = [
  { value: 'male', label: '男', symbol: '♂' },
  { value: 'female', label: '女', symbol: '♀' },
  { value: 'secret', label: '保密', symbol: '✦' },
]
const GENDER_LABELS = { male: '男', female: '女', secret: '保密' }

const loading = ref(false)
const loadError = ref('')
const stats = ref(null)
const presets = ref(FALLBACK_PRESETS)
const nicknameDraft = ref('')
const nicknameBusy = ref(false)
const nickError = ref('')
const genderBusy = ref('')
const avatarBusy = ref('')
const uploading = ref(false)
const claiming = ref(false)
const fileInput = ref(null)

const loggedIn = computed(() => !!(store.user && store.token))
const heroAvatar = computed(() => avatarInfo(store.user?.avatar, store.user?.nickname))
const genderLabel = computed(() => GENDER_LABELS[store.user?.gender] || '未设置')
const isPresetActive = computed(() => presets.value.includes(store.user?.avatar || ''))
const trimmedNick = computed(() => nicknameDraft.value.trim())
const nickDirty = computed(() => trimmedNick.value !== (store.user?.nickname || ''))
const nickLengthOk = computed(() => trimmedNick.value.length >= 2 && trimmedNick.value.length <= 12)
const nickHasSpace = computed(() => /\s/.test(trimmedNick.value))
const canSaveNick = computed(() => nickDirty.value && nickLengthOk.value && !nickHasSpace.value && !nicknameBusy.value)
const memberSince = computed(() => {
  const raw = store.user?.created_at
  if (!raw) return '—'
  const d = new Date(raw)
  if (Number.isNaN(d.getTime())) return '—'
  return `${d.getFullYear()} 年 ${d.getMonth() + 1} 月 ${d.getDate()} 日`
})

function genderText(value) {
  return GENDER_LABELS[value] || '未设置'
}

async function loadProfile() {
  if (!store.token) return
  loading.value = true
  loadError.value = ''
  try {
    const data = await api.fetchProfile()
    store.user = data.user
    stats.value = data.stats
    if (Array.isArray(data.avatar_presets) && data.avatar_presets.length) presets.value = data.avatar_presets
    nicknameDraft.value = data.user.nickname
    nickError.value = ''
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else loadError.value = err.message || '个人资料加载失败，请稍后再试'
  } finally {
    loading.value = false
  }
}

function onLoginClick() {
  playSound('click')
  openAuth('登录后即可查看个人资料、更换头像、设置性别并领取每日豆子')
}

watch(
  () => store.user?.id,
  (id, oldId) => {
    if (id) {
      if (id !== oldId) loadProfile()
    } else {
      stats.value = null
      loadError.value = ''
      nicknameDraft.value = ''
    }
  },
)

watch(
  () => store.user?.nickname,
  (name) => {
    if (name && !nickDirty.value) nicknameDraft.value = name
  },
)

onMounted(() => {
  if (store.user) loadProfile()
})

function onNickInput(event) {
  nicknameDraft.value = String(event.target.value || '').slice(0, 12)
  event.target.value = nicknameDraft.value
  nickError.value = ''
}

async function saveNickname() {
  if (nicknameBusy.value) return
  nickError.value = ''
  if (!nickLengthOk.value) {
    nickError.value = '昵称需为 2–12 个字符'
    return
  }
  if (nickHasSpace.value) {
    nickError.value = '昵称不能包含空格'
    return
  }
  if (!nickDirty.value) return
  nicknameBusy.value = true
  playSound('click')
  try {
    const user = await updateProfile({ nickname: trimmedNick.value })
    nicknameDraft.value = user.nickname
    toast('昵称已更新，下次登录请使用新昵称', 'success')
  } catch (err) {
    if (err.status === 401) {
      handleUnauthorized()
    } else {
      nickError.value = err.message || '昵称保存失败，请稍后再试'
      playSound('error')
    }
  } finally {
    nicknameBusy.value = false
  }
}

async function chooseGender(value) {
  if (genderBusy.value || !store.user || store.user.gender === value) return
  genderBusy.value = value
  playSound('click')
  try {
    await updateProfile({ gender: value })
    toast(`性别已更新为「${genderText(value)}」`, 'success')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else {
      toast(err.message || '性别保存失败，请稍后再试', 'error')
      playSound('error')
    }
  } finally {
    genderBusy.value = ''
  }
}

async function choosePreset(emoji) {
  if (avatarBusy.value || uploading.value || !store.user || store.user.avatar === emoji) return
  avatarBusy.value = emoji
  playSound('click')
  try {
    await updateProfile({ avatar: emoji })
    toast('头像已更新', 'success')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else {
      toast(err.message || '头像保存失败，请稍后再试', 'error')
      playSound('error')
    }
  } finally {
    avatarBusy.value = ''
  }
}

async function resetAvatar() {
  if (avatarBusy.value || uploading.value || !store.user || !store.user.avatar) return
  avatarBusy.value = 'reset'
  playSound('click')
  try {
    await updateProfile({ avatar: '' })
    toast('已恢复为昵称首字母头像', 'success')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else {
      toast(err.message || '头像保存失败，请稍后再试', 'error')
      playSound('error')
    }
  } finally {
    avatarBusy.value = ''
  }
}

function pickFile() {
  if (uploading.value) return
  playSound('click')
  fileInput.value?.click()
}

function compressImage(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = () => reject(new Error('图片读取失败，请重试'))
    reader.onload = () => {
      const img = new Image()
      img.onerror = () => reject(new Error('这张图片无法识别，换一张试试'))
      img.onload = () => {
        try {
          const size = 256
          const canvas = document.createElement('canvas')
          canvas.width = size
          canvas.height = size
          const ctx = canvas.getContext('2d')
          if (!ctx) {
            reject(new Error('浏览器不支持图片处理，请换一个浏览器'))
            return
          }
          // 透明区域用品牌深蓝填充，避免转成 JPEG 后发黑
          ctx.fillStyle = '#18214c'
          ctx.fillRect(0, 0, size, size)
          const side = Math.min(img.naturalWidth, img.naturalHeight)
          const sx = (img.naturalWidth - side) / 2
          const sy = (img.naturalHeight - side) / 2
          ctx.drawImage(img, sx, sy, side, side, 0, 0, size, size)
          resolve(canvas.toDataURL('image/jpeg', 0.86))
        } catch (err) {
          reject(new Error('图片处理失败，请换一张图片'))
        }
      }
      img.src = String(reader.result || '')
    }
    reader.readAsDataURL(file)
  })
}

async function onFileChange(event) {
  const input = event.target
  const file = input.files && input.files[0]
  input.value = ''
  if (!file) return
  if (!/^image\/(jpeg|jpg|png|webp)$/i.test(file.type)) {
    toast('请选择 JPG、PNG 或 WebP 格式的图片', 'error')
    playSound('error')
    return
  }
  if (file.size > 8 * 1024 * 1024) {
    toast('图片太大啦，请选择 8MB 以内的图片', 'error')
    playSound('error')
    return
  }
  uploading.value = true
  try {
    const dataUrl = await compressImage(file)
    await uploadAvatar(dataUrl)
    toast('头像照片已更新', 'success')
    playSound('click')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else {
      toast(err.message || '头像上传失败，请稍后再试', 'error')
      playSound('error')
    }
  } finally {
    uploading.value = false
  }
}

async function onClaim() {
  if (claiming.value) return
  claiming.value = true
  playSound('click')
  try {
    await claimDaily()
  } finally {
    claiming.value = false
  }
}

async function onLogout() {
  playSound('click')
  await doLogout()
}

function goPlay() {
  playSound('click')
  router.push('/play')
}

function openLeaderboard() {
  playSound('click')
  store.leaderboardOpen = true
}
</script>

<template>
  <div class="profile-view">
    <SiteHeader />

    <div class="profile-bg" aria-hidden="true">
      <div class="pb-glow pb-g1"></div>
      <div class="pb-glow pb-g2"></div>
      <div class="pb-grid"></div>
      <div class="pb-card pb-card-1"><FlipCard card="N7" :size="92" /></div>
      <div class="pb-card pb-card-2"><FlipCard card="X2" :size="78" /></div>
      <div class="pb-card pb-card-3"><FlipCard card="SECOND_CHANCE" :size="82" /></div>
    </div>

    <main class="profile-main">
      <div class="profile-heading">
        <div>
          <span class="pf-kicker">PLAYER CENTER</span>
          <h1>个人中心</h1>
          <p>管理你的牌桌身份、头像和豆子账户。</p>
        </div>
        <button class="btn btn-ink btn-sm pf-back-btn" type="button" @click="router.push('/')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 6l-6 6 6 6" /></svg>
          返回首页
        </button>
      </div>

      <!-- 未登录 -->
      <section v-if="!loggedIn" class="guest-card">
        <div class="guest-art" aria-hidden="true">
          <div class="guest-art-card c1"><FlipCard card="N7" :size="84" /></div>
          <div class="guest-art-card c2"><FlipCard card="SECOND_CHANCE" :size="78" /></div>
          <div class="guest-art-card c3"><FlipCard back :size="72" /></div>
        </div>
        <div class="guest-copy">
          <span class="pf-kicker">MEMBERS ONLY</span>
          <h2>登录后查看个人中心</h2>
          <p>输入昵称和 4 位口令即可登录；第一次使用的昵称会自动注册，并立刻到账 200 豆子。</p>
          <ul class="guest-list">
            <li>自定义头像（24 个预设图案或上传自己的照片）</li>
            <li>修改昵称与性别，查看豆子余额和豆子榜排名</li>
            <li>每个账号的豆子、战绩、资料都保存在服务器数据库</li>
          </ul>
          <button class="btn btn-coral guest-login-btn" type="button" @click="onLoginClick">登录 / 注册</button>
        </div>
      </section>

      <!-- 已登录 -->
      <template v-else>
        <section class="hero-card">
          <div class="hero-deco" aria-hidden="true"></div>
          <div class="hero-avatar-wrap">
            <span class="hero-avatar">
              <img v-if="heroAvatar.kind === 'image'" :src="heroAvatar.src" :alt="`${store.user.nickname} 的头像`" />
              <template v-else>{{ heroAvatar.text }}</template>
            </span>
            <span class="hero-avatar-badge">我的头像</span>
          </div>
          <div class="hero-id">
            <div class="hero-name-row">
              <h2>{{ store.user.nickname }}</h2>
              <span class="hero-gender" :class="`g-${store.user.gender || 'none'}`">{{ genderLabel }}</span>
            </div>
            <p class="hero-meta">
              <span>牌桌 ID · {{ store.user.id }}</span>
              <i></i>
              <span>{{ memberSince }} 入座</span>
            </p>
            <div class="hero-tags">
              <span class="hero-tag gold">已玩 {{ store.user.games }} 局</span>
              <span class="hero-tag green">夺冠 {{ store.user.wins }} 次</span>
              <span v-if="stats" class="hero-tag cyan">豆子榜 #{{ stats.rank }}</span>
            </div>
          </div>
          <div class="hero-beans">
            <span class="hb-label">豆子余额</span>
            <div class="hb-value">
              <span class="bean-ico" aria-hidden="true">🫘</span>
              <b>{{ store.user.beans }}</b>
            </div>
            <button
              v-if="!store.user.claimed_today"
              class="hero-claim-btn"
              type="button"
              :disabled="claiming"
              @click="onClaim"
            >
              {{ claiming ? '领取中…' : '领取今日 +200' }}
            </button>
            <span v-else class="hero-claimed">今日豆子已领取 ✓</span>
          </div>
        </section>

        <div v-if="loadError" class="load-error" role="alert">
          <span>{{ loadError }}</span>
          <button class="btn btn-sm btn-ghost" type="button" @click="loadProfile">重试</button>
        </div>

        <div class="profile-grid">
          <!-- 左：编辑资料 -->
          <section class="panel edit-panel">
            <header class="panel-head">
              <div>
                <span class="pf-kicker">EDIT PROFILE</span>
                <h3>编辑资料</h3>
              </div>
              <span v-if="loading" class="saving-tag"><i class="spinner"></i>同步中…</span>
            </header>

            <div class="edit-block">
              <span class="block-title">头像</span>
              <p class="block-hint">选一个喜欢的图案，或上传自己的照片（会自动裁成方形并压缩）。</p>
              <div class="preset-grid" role="group" aria-label="预设头像">
                <button
                  v-for="emoji in presets"
                  :key="emoji"
                  class="preset-btn"
                  :class="{ active: store.user.avatar === emoji, busy: avatarBusy === emoji }"
                  type="button"
                  :aria-label="`选择头像 ${emoji}`"
                  :aria-pressed="store.user.avatar === emoji"
                  :disabled="!!avatarBusy || uploading"
                  @click="choosePreset(emoji)"
                >
                  {{ emoji }}
                </button>
              </div>
              <div class="avatar-actions">
                <button class="btn btn-sm btn-cyan upload-btn" type="button" :disabled="uploading || !!avatarBusy" @click="pickFile">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V5M7.5 9.5 12 5l4.5 4.5M5 16.5v1.5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-1.5" /></svg>
                  {{ uploading ? '上传中…' : '上传图片' }}
                </button>
                <button
                  class="btn btn-sm btn-ghost reset-btn"
                  type="button"
                  :disabled="!!avatarBusy || uploading || !store.user.avatar"
                  @click="resetAvatar"
                >
                  用回首字母
                </button>
                <input
                  ref="fileInput"
                  class="sr-only"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  aria-label="上传头像图片"
                  @change="onFileChange"
                />
              </div>
              <p class="avatar-tip">支持 JPG / PNG / WebP，最大 8MB{{ isPresetActive ? ' · 当前使用预设头像' : store.user.avatar ? '' : ' · 当前使用昵称首字母' }}</p>
            </div>

            <div class="edit-block">
              <label class="block-title" for="profile-nickname">昵称</label>
              <p class="block-hint">昵称同时是你的登录账号，2–12 个字符且不能有空格；修改后下次请用新昵称登录。</p>
              <form class="nick-form" novalidate @submit.prevent="saveNickname">
                <div class="nick-input-wrap">
                  <input
                    id="profile-nickname"
                    class="text-input nick-input"
                    type="text"
                    maxlength="12"
                    autocomplete="nickname"
                    :value="nicknameDraft"
                    :disabled="nicknameBusy"
                    @input="onNickInput"
                  />
                  <span class="nick-count" :class="{ over: trimmedNick.length > 12 || (nickDirty && !nickLengthOk) }">{{ trimmedNick.length }}/12</span>
                </div>
                <button class="btn btn-sm btn-primary save-nick-btn" type="submit" :disabled="!canSaveNick">
                  {{ nicknameBusy ? '保存中…' : '保存昵称' }}
                </button>
              </form>
              <p v-if="nickError" class="inline-error" role="alert">{{ nickError }}</p>
              <p v-else-if="nickDirty && !nickLengthOk" class="inline-error">昵称需为 2–12 个字符</p>
              <p v-else-if="nickDirty && nickHasSpace" class="inline-error">昵称不能包含空格</p>
            </div>

            <div class="edit-block">
              <span class="block-title">性别</span>
              <p class="block-hint">点击即可保存，仅用于展示你的个人资料。</p>
              <div class="gender-options" role="group" aria-label="性别">
                <button
                  v-for="opt in GENDER_OPTIONS"
                  :key="opt.value"
                  class="gender-btn"
                  :class="{ active: store.user.gender === opt.value, busy: genderBusy === opt.value }"
                  type="button"
                  :aria-pressed="store.user.gender === opt.value"
                  :disabled="!!genderBusy"
                  @click="chooseGender(opt.value)"
                >
                  <span class="gender-symbol">{{ genderBusy === opt.value ? '…' : opt.symbol }}</span>
                  <span>{{ opt.label }}</span>
                </button>
              </div>
            </div>
          </section>

          <!-- 右：账户与战绩 -->
          <aside class="side-col">
            <section class="panel account-panel">
              <header class="panel-head">
                <div>
                  <span class="pf-kicker">BEAN ACCOUNT</span>
                  <h3>豆子账户</h3>
                </div>
                <span class="panel-emoji" aria-hidden="true">🫘</span>
              </header>
              <div class="bean-balance">
                <span>当前余额</span>
                <b>{{ store.user.beans }}</b>
                <small>豆子</small>
              </div>
              <button
                v-if="!store.user.claimed_today"
                class="btn btn-block bean-claim-btn"
                type="button"
                :disabled="claiming"
                @click="onClaim"
              >
                {{ claiming ? '领取中…' : '领取今日豆子 +200' }}
              </button>
              <div v-else class="claimed-box">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9" /><path d="m8 12.3 2.7 2.7L16 9.5" /></svg>
                今日豆子已领取，明天再来
              </div>
              <p class="account-tip">每人每天首次登录自动到账 200 豆子，按北京时间零点刷新。牌局冠军可赢得 100 × 对手数 的奖池。</p>
            </section>

            <section class="panel stats-panel">
              <header class="panel-head">
                <div>
                  <span class="pf-kicker">CAREER</span>
                  <h3>牌桌战绩</h3>
                </div>
              </header>
              <div class="stats-grid">
                <div class="stat-tile rank">
                  <span class="stat-label">豆子榜排名</span>
                  <b v-if="stats">#{{ stats.rank }}</b>
                  <b v-else>—</b>
                  <small v-if="stats">共 {{ stats.total_players }} 位玩家</small>
                  <small v-else>加载中…</small>
                </div>
                <div class="stat-tile">
                  <span class="stat-label">已入座</span>
                  <b>{{ store.user.games }}</b>
                  <small>局</small>
                </div>
                <div class="stat-tile">
                  <span class="stat-label">夺冠</span>
                  <b>{{ store.user.wins }}</b>
                  <small>次</small>
                </div>
                <div class="stat-tile">
                  <span class="stat-label">胜率</span>
                  <b v-if="stats">{{ stats.win_rate }}<em>%</em></b>
                  <b v-else>—</b>
                  <small>按已结束牌局</small>
                </div>
              </div>
              <div class="side-actions">
                <button class="btn btn-sm btn-primary go-play-btn" type="button" @click="goPlay">去牌桌开局</button>
                <button class="btn btn-sm btn-ghost lb-btn" type="button" @click="openLeaderboard">查看豆子榜</button>
              </div>
            </section>

            <section class="panel misc-panel">
              <div class="misc-row">
                <div>
                  <b>账号与数据</b>
                  <small>资料、豆子、战绩都保存在服务器数据库，换设备登录同一昵称即可找回。</small>
                </div>
              </div>
              <button class="btn btn-sm btn-ghost logout-btn" type="button" @click="onLogout">退出登录</button>
            </section>
          </aside>
        </div>
      </template>
    </main>
  </div>
</template>

<style scoped>
.profile-view {
  position: relative;
  min-height: 100vh;
  min-height: 100dvh;
  overflow: clip;
  background: #080b20;
  color: var(--cream);
}

.profile-bg {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
}

.pb-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(70px);
  opacity: 0.55;
}

.pb-g1 {
  width: 560px;
  height: 560px;
  left: -160px;
  top: -180px;
  background: radial-gradient(circle, rgba(123, 92, 255, 0.55), transparent 68%);
}

.pb-g2 {
  width: 620px;
  height: 620px;
  right: -200px;
  top: 120px;
  background: radial-gradient(circle, rgba(255, 77, 94, 0.35), transparent 68%);
}

.pb-grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(255, 255, 255, 0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.035) 1px, transparent 1px);
  background-size: 56px 56px;
  mask-image: linear-gradient(180deg, black, transparent 80%);
}

.pb-card {
  position: absolute;
  opacity: 0.5;
  filter: saturate(0.85);
  animation: floatY 6.5s ease-in-out infinite;
}

.pb-card-1 {
  left: 3%;
  top: 34%;
  transform: rotate(-14deg);
}

.pb-card-2 {
  right: 3%;
  top: 20%;
  transform: rotate(12deg);
  animation-delay: -2.2s;
}

.pb-card-3 {
  right: 6%;
  bottom: 6%;
  transform: rotate(-7deg);
  animation-delay: -4s;
}

.profile-main {
  position: relative;
  z-index: 1;
  width: min(100% - 40px, 1160px);
  margin: 0 auto;
  padding: 108px 0 56px;
}

.profile-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 18px;
  margin-bottom: 22px;
  animation: fadeUp 0.45s var(--ease-out);
}

.pf-kicker {
  display: block;
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.16em;
  color: var(--gold);
}

.profile-heading h1 {
  margin-top: 8px;
  font-family: var(--font-cn);
  font-size: clamp(30px, 4vw, 42px);
  line-height: 1.1;
  letter-spacing: 0.03em;
  color: var(--cream);
  text-shadow: 0 3px 0 rgba(0, 0, 0, 0.32);
}

.profile-heading p {
  margin-top: 8px;
  font-size: 17px;
  color: var(--muted);
}

.pf-back-btn svg {
  width: 17px;
  height: 17px;
}

/* ---------------------------------------------------------------- 未登录 */
.guest-card {
  display: grid;
  grid-template-columns: 0.85fr 1.15fr;
  overflow: hidden;
  border-radius: 28px;
  background:
    radial-gradient(90% 80% at 100% 0%, rgba(255, 212, 71, 0.12), transparent 55%),
    linear-gradient(180deg, #18214c 0%, #0e1434 100%);
  border: 1px solid rgba(255, 255, 255, 0.15);
  box-shadow: 0 30px 70px rgba(0, 0, 0, 0.45);
  animation: popIn 0.4s var(--ease-pop);
}

.guest-art {
  position: relative;
  min-height: 360px;
  overflow: hidden;
  background:
    radial-gradient(80% 60% at 30% 20%, rgba(255, 196, 71, 0.32), transparent 60%),
    radial-gradient(80% 70% at 90% 100%, rgba(255, 77, 94, 0.42), transparent 65%),
    linear-gradient(155deg, #3c1a58 0%, #6b1c4f 52%, #a4283f 100%);
  border-right: 1px solid rgba(255, 255, 255, 0.1);
}

.guest-art::before {
  content: '';
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255, 255, 255, 0.14) 1px, transparent 1.4px);
  background-size: 16px 16px;
  opacity: 0.5;
}

.guest-art-card {
  position: absolute;
  filter: drop-shadow(0 14px 18px rgba(0, 0, 0, 0.4));
  animation: floatY 4.8s ease-in-out infinite;
}

.guest-art-card.c1 {
  left: 10%;
  top: 16%;
  transform: rotate(-16deg);
}

.guest-art-card.c2 {
  left: 34%;
  top: 36%;
  z-index: 2;
  transform: rotate(4deg);
  animation-delay: -1.6s;
}

.guest-art-card.c3 {
  right: 8%;
  top: 14%;
  transform: rotate(14deg);
  animation-delay: -3s;
}

.guest-copy {
  padding: 42px 44px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: flex-start;
}

.guest-copy h2 {
  margin-top: 10px;
  font-family: var(--font-cn);
  font-size: clamp(26px, 3vw, 34px);
  color: var(--cream);
}

.guest-copy p {
  margin-top: 10px;
  max-width: 480px;
  font-size: 17px;
  line-height: 1.7;
  color: var(--muted);
}

.guest-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 16px;
}

.guest-list li {
  position: relative;
  padding-left: 18px;
  font-size: 16px;
  color: #e6def8;
}

.guest-list li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 8px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--gold);
  box-shadow: 0 0 0 3px rgba(255, 212, 71, 0.18);
}

.guest-login-btn {
  margin-top: 24px;
}

/* ---------------------------------------------------------------- 顶部资料卡 */
.hero-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 22px;
  overflow: hidden;
  padding: 24px 28px;
  border-radius: 26px;
  background:
    radial-gradient(90% 160% at 100% 0%, rgba(123, 92, 255, 0.38), transparent 52%),
    radial-gradient(70% 140% at 0% 100%, rgba(255, 77, 94, 0.24), transparent 58%),
    linear-gradient(150deg, #1d2a5f 0%, #121a40 58%, #0d1330 100%);
  border: 1.5px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 22px 48px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.1);
  animation: fadeUp 0.4s var(--ease-out);
}

.hero-deco {
  position: absolute;
  right: -70px;
  top: -110px;
  width: 320px;
  height: 320px;
  border-radius: 50%;
  border: 38px solid rgba(255, 212, 71, 0.08);
  pointer-events: none;
}

.hero-avatar-wrap {
  position: relative;
  flex-shrink: 0;
}

.hero-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 108px;
  height: 108px;
  border-radius: 50%;
  overflow: hidden;
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 55%, #a44bff);
  border: 4px solid rgba(255, 255, 255, 0.32);
  box-shadow: 0 12px 26px rgba(0, 0, 0, 0.38), 0 0 0 6px rgba(255, 212, 71, 0.12);
  color: #fff;
  font-family: var(--font-cn);
  font-size: 54px;
  line-height: 1;
}

.hero-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.hero-avatar-badge {
  position: absolute;
  left: 50%;
  bottom: -10px;
  transform: translateX(-50%);
  padding: 2px 10px;
  border-radius: 99px;
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 2px solid #2a1530;
  color: #2a1530;
  font-size: 14px;
  font-weight: 800;
  white-space: nowrap;
  box-shadow: 0 3px 0 #a33a1e;
}

.hero-id {
  flex: 1;
  min-width: 0;
}

.hero-name-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.hero-name-row h2 {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: var(--font-cn);
  font-size: clamp(24px, 3vw, 32px);
  line-height: 1.2;
  color: var(--cream);
}

.hero-gender {
  padding: 2px 10px;
  border-radius: 99px;
  font-size: 14px;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.hero-gender.g-male {
  background: rgba(69, 214, 255, 0.16);
  border: 1px solid rgba(69, 214, 255, 0.44);
  color: #b6f0ff;
}

.hero-gender.g-female {
  background: rgba(255, 79, 163, 0.18);
  border: 1px solid rgba(255, 79, 163, 0.46);
  color: #ffc0df;
}

.hero-gender.g-secret {
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.2);
  color: var(--muted);
}

.hero-gender.g-none {
  background: rgba(255, 255, 255, 0.06);
  border: 1px dashed rgba(255, 255, 255, 0.24);
  color: var(--muted-2);
}

.hero-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
  font-size: 15px;
  color: var(--muted);
}

.hero-meta i {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: var(--muted-2);
}

.hero-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 12px;
}

.hero-tag {
  padding: 3px 10px;
  border-radius: 99px;
  font-size: 14px;
  font-weight: 800;
  line-height: 1.5;
}

.hero-tag.gold {
  background: rgba(255, 212, 71, 0.14);
  border: 1px solid rgba(255, 212, 71, 0.34);
  color: #ffe6a0;
}

.hero-tag.green {
  background: rgba(53, 208, 127, 0.14);
  border: 1px solid rgba(53, 208, 127, 0.34);
  color: #9ff0c3;
}

.hero-tag.cyan {
  background: rgba(69, 214, 255, 0.13);
  border: 1px solid rgba(69, 214, 255, 0.34);
  color: #aeeeff;
}

.hero-beans {
  position: relative;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 8px;
  padding-left: 22px;
  border-left: 1px solid rgba(255, 255, 255, 0.12);
}

.hb-label {
  font-size: 14px;
  letter-spacing: 0.08em;
  color: var(--muted);
}

.hb-value {
  display: flex;
  align-items: center;
  gap: 7px;
}

.hb-value .bean-ico {
  font-size: 31px;
  line-height: 1;
}

.hb-value b {
  font-family: var(--font-heavy);
  font-size: clamp(32px, 4vw, 42px);
  line-height: 1;
  font-weight: 400;
  color: var(--gold);
  text-shadow: 0 3px 0 rgba(0, 0, 0, 0.3);
  font-variant-numeric: tabular-nums;
}

.hero-claim-btn {
  padding: 7px 14px;
  border-radius: 11px;
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 2px solid #2a1530;
  color: #2a1530;
  font-size: 15px;
  font-weight: 800;
  box-shadow: 0 3px 0 #a33a1e;
  transition: transform 0.14s, filter 0.14s;
}

.hero-claim-btn:hover:not(:disabled) {
  transform: translateY(-2px);
  filter: brightness(1.05);
}

.hero-claim-btn:disabled {
  opacity: 0.6;
}

.hero-claimed {
  padding: 6px 12px;
  border-radius: 11px;
  background: rgba(53, 208, 127, 0.12);
  border: 1px solid rgba(53, 208, 127, 0.32);
  color: #9ff0c3;
  font-size: 15px;
  font-weight: 700;
}

.load-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 16px;
  padding: 12px 16px;
  border-radius: 14px;
  background: rgba(255, 77, 94, 0.12);
  border: 1px solid rgba(255, 77, 94, 0.36);
  color: #ffb3ba;
  font-size: 16px;
  font-weight: 600;
}

/* ---------------------------------------------------------------- 面板 */
.profile-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.18fr) minmax(0, 0.82fr);
  gap: 20px;
  margin-top: 20px;
  align-items: start;
}

.panel {
  padding: 24px 26px;
  border-radius: 24px;
  background: linear-gradient(175deg, rgba(26, 36, 82, 0.94) 0%, rgba(13, 19, 46, 0.96) 100%);
  border: 1.5px solid rgba(255, 255, 255, 0.13);
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.32), inset 0 1px 0 rgba(255, 255, 255, 0.07);
  animation: fadeUp 0.45s var(--ease-out) both;
}

.edit-panel {
  animation-delay: 0.05s;
}

.side-col {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.side-col .panel:nth-child(1) {
  animation-delay: 0.1s;
}

.side-col .panel:nth-child(2) {
  animation-delay: 0.15s;
}

.side-col .panel:nth-child(3) {
  animation-delay: 0.2s;
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.panel-head h3 {
  margin-top: 6px;
  font-family: var(--font-cn);
  font-size: 26px;
  line-height: 1.2;
  color: var(--cream);
  letter-spacing: 0.02em;
}

.panel-emoji {
  font-size: 33px;
  line-height: 1;
}

.saving-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: var(--muted);
}

.saving-tag .spinner {
  width: 13px;
  height: 13px;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.2);
  border-top-color: var(--gold);
  animation: spinSlow 0.7s linear infinite;
}

.edit-block {
  padding: 18px 0 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}

.edit-block:first-of-type {
  border-top: 0;
  padding-top: 2px;
}

.block-title {
  display: block;
  font-size: 17px;
  font-weight: 800;
  letter-spacing: 0.06em;
  color: var(--cream);
}

.block-hint {
  margin-top: 6px;
  font-size: 15px;
  line-height: 1.6;
  color: var(--muted);
}

.preset-grid {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 8px;
  margin-top: 12px;
}

.preset-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  aspect-ratio: 1;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.05);
  border: 2px solid rgba(255, 255, 255, 0.1);
  font-size: 26px;
  line-height: 1;
  transition: transform 0.15s var(--ease-pop), border-color 0.16s, background 0.16s, box-shadow 0.16s;
}

.preset-btn:hover:not(:disabled) {
  transform: translateY(-2px) scale(1.05);
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 212, 71, 0.5);
}

.preset-btn.active {
  background: rgba(255, 212, 71, 0.18);
  border-color: var(--gold);
  box-shadow: 0 0 0 3px rgba(255, 212, 71, 0.16), 0 5px 12px rgba(0, 0, 0, 0.28);
  transform: translateY(-1px) scale(1.04);
}

.preset-btn.busy {
  opacity: 0.55;
}

.preset-btn:disabled {
  cursor: not-allowed;
}

.avatar-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 14px;
}

.avatar-actions .btn svg {
  width: 17px;
  height: 17px;
}

.avatar-tip {
  margin-top: 10px;
  font-size: 14px;
  color: var(--muted-2);
}

.nick-form {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
}

.nick-input-wrap {
  position: relative;
  flex: 1;
  min-width: 0;
}

.nick-input {
  padding-right: 58px;
  font-size: 19px;
}

.nick-count {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 14px;
  color: var(--muted-2);
  font-variant-numeric: tabular-nums;
  pointer-events: none;
}

.nick-count.over {
  color: #ff9aa6;
}

.save-nick-btn {
  flex-shrink: 0;
}

.inline-error {
  margin-top: 8px;
  font-size: 15px;
  font-weight: 600;
  color: #ffb3ba;
}

.gender-options {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 12px;
}

.gender-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 11px 10px;
  border-radius: 13px;
  background: rgba(255, 255, 255, 0.05);
  border: 2px solid rgba(255, 255, 255, 0.11);
  color: var(--muted);
  font-size: 17px;
  font-weight: 700;
  transition: all 0.16s;
}

.gender-btn:hover:not(:disabled) {
  color: var(--cream);
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 212, 71, 0.42);
}

.gender-btn.active {
  background: rgba(255, 212, 71, 0.16);
  border-color: var(--gold);
  color: #ffe6a0;
  box-shadow: 0 0 0 3px rgba(255, 212, 71, 0.12);
}

.gender-btn:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

.gender-symbol {
  font-size: 19px;
  line-height: 1;
}

/* ---------------------------------------------------------------- 右栏 */
.bean-balance {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 7px;
  padding: 16px 18px;
  border-radius: 16px;
  background:
    radial-gradient(100% 140% at 100% 0%, rgba(255, 212, 71, 0.2), transparent 60%),
    rgba(255, 212, 71, 0.07);
  border: 1px solid rgba(255, 212, 71, 0.3);
}

.bean-balance span {
  font-size: 15px;
  color: #ffe6a0;
  letter-spacing: 0.05em;
}

.bean-balance b {
  font-family: var(--font-heavy);
  font-size: 47px;
  font-weight: 400;
  line-height: 1;
  color: var(--gold);
  letter-spacing: 0.01em;
  font-variant-numeric: tabular-nums;
  text-shadow: 0 3px 0 rgba(0, 0, 0, 0.3);
}

.bean-balance small {
  font-size: 15px;
  color: #ffdf8d;
}

.bean-claim-btn {
  margin-top: 14px;
}

.claimed-box {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-top: 14px;
  padding: 11px 14px;
  border-radius: 14px;
  background: rgba(53, 208, 127, 0.1);
  border: 1px solid rgba(53, 208, 127, 0.32);
  color: #9ff0c3;
  font-size: 16px;
  font-weight: 700;
}

.claimed-box svg {
  width: 18px;
  height: 18px;
  flex-shrink: 0;
}

.account-tip {
  margin-top: 12px;
  font-size: 14px;
  line-height: 1.65;
  color: var(--muted-2);
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.stat-tile {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  padding: 13px 14px;
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.045);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.stat-tile.rank {
  background:
    radial-gradient(110% 130% at 100% 0%, rgba(69, 214, 255, 0.16), transparent 62%),
    rgba(255, 255, 255, 0.045);
  border-color: rgba(69, 214, 255, 0.26);
}

.stat-label {
  font-size: 14px;
  letter-spacing: 0.04em;
  color: var(--muted);
}

.stat-tile b {
  font-family: var(--font-heavy);
  font-size: 31px;
  font-weight: 400;
  line-height: 1.15;
  color: var(--cream);
  font-variant-numeric: tabular-nums;
}

.stat-tile.rank b {
  color: #9feaff;
}

.stat-tile b em {
  font-style: normal;
  font-family: var(--font-body);
  font-size: 15px;
  color: var(--muted);
  margin-left: 2px;
}

.stat-tile small {
  font-size: 15px;
  color: var(--muted-2);
}

.side-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 16px;
}

.side-actions .btn {
  flex: 1 1 120px;
}

.misc-panel {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 18px 22px;
}

.misc-row b {
  display: block;
  font-size: 16px;
  color: var(--cream);
}

.misc-row small {
  display: block;
  margin-top: 3px;
  font-size: 14px;
  line-height: 1.55;
  color: var(--muted-2);
}

.logout-btn {
  flex-shrink: 0;
}

@media (max-width: 980px) {
  .profile-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .pb-card {
    display: none;
  }
}

@media (max-width: 760px) {
  .profile-main {
    width: min(100% - 24px, 1160px);
    padding: 84px 0 40px;
  }

  .profile-heading {
    align-items: flex-start;
    margin-bottom: 16px;
  }

  .pf-back-btn {
    padding: 7px 10px;
    font-size: 15px;
  }

  .guest-card {
    grid-template-columns: 1fr;
  }

  .guest-art {
    min-height: 170px;
    border-right: 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  }

  .guest-art-card.c1 {
    left: 8%;
    top: 18%;
    transform: rotate(-16deg) scale(0.78);
  }

  .guest-art-card.c2 {
    left: 34%;
    top: 22%;
    transform: rotate(4deg) scale(0.82);
  }

  .guest-art-card.c3 {
    right: 8%;
    top: 16%;
    transform: rotate(14deg) scale(0.78);
  }

  .guest-copy {
    padding: 24px 20px 26px;
  }

  .guest-list {
    display: none;
  }

  .hero-card {
    flex-wrap: wrap;
    gap: 16px;
    padding: 20px 18px;
  }

  .hero-avatar {
    width: 84px;
    height: 84px;
    font-size: 42px;
  }

  .hero-name-row h2 {
    font-size: 28px;
  }

  .hero-beans {
    flex: 1 1 100%;
    flex-direction: row;
    align-items: center;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 10px;
    padding: 14px 0 0;
    border-left: 0;
    border-top: 1px solid rgba(255, 255, 255, 0.12);
  }

  .hb-label {
    flex: 1 1 100%;
  }

  .panel {
    padding: 18px 16px;
    border-radius: 20px;
  }

  .preset-grid {
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 7px;
  }

  .preset-btn {
    font-size: 25px;
    border-radius: 12px;
  }

  .nick-form {
    flex-wrap: wrap;
  }

  .save-nick-btn {
    flex: 1 1 100%;
  }

  .misc-panel {
    flex-direction: column;
    align-items: stretch;
  }

  .logout-btn {
    align-self: flex-start;
  }
}

@media (max-width: 420px) {
  .profile-heading p {
    display: none;
  }

  .preset-grid {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }

  .preset-btn {
    font-size: 22px;
  }

  .hero-avatar-wrap {
    flex: 0 0 auto;
  }
}
</style>
