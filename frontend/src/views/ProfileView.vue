<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import SiteHeader from '../components/SiteHeader.vue'
import CloseViewButton from '../components/CloseViewButton.vue'
import FlipCard from '../components/FlipCard.vue'
import RankBadge from '../components/RankBadge.vue'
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
const signatureDraft = ref('')
const signatureBusy = ref(false)
const signatureError = ref('')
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
const trimmedSig = computed(() => signatureDraft.value.trim())
const sigDirty = computed(() => trimmedSig.value !== (store.user?.signature || ''))
const sigLengthOk = computed(() => trimmedSig.value.length <= 60)
const canSaveSignature = computed(() => sigDirty.value && sigLengthOk.value && !signatureBusy.value)
const rankProgress = computed(() => {
  const r = store.user?.rank
  if (!r) return 0
  if (r.next_points == null) return 100
  return Math.max(0, Math.min(100, Math.round(r.lp / 100 * 100)))
})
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
    signatureDraft.value = data.user.signature || ''
    nickError.value = ''
    signatureError.value = ''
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
      signatureDraft.value = ''
    }
  },
)

watch(
  () => store.user?.nickname,
  (name) => {
    if (name && !nickDirty.value) nicknameDraft.value = name
  },
)

watch(
  () => store.user?.signature,
  (sig) => {
    if (sig !== undefined && !sigDirty.value) signatureDraft.value = sig || ''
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

async function saveSignature() {
  if (signatureBusy.value || !sigDirty.value) return
  signatureError.value = ''
  if (!sigLengthOk.value) {
    signatureError.value = '个性签名最多 60 个字'
    return
  }
  signatureBusy.value = true
  playSound('click')
  try {
    const user = await updateProfile({ signature: trimmedSig.value })
    signatureDraft.value = user.signature || ''
    toast('个性签名已更新，好友可见', 'success')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else {
      signatureError.value = err.message || '签名保存失败，请稍后再试'
      playSound('error')
    }
  } finally {
    signatureBusy.value = false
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
        <CloseViewButton />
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
            <p class="hero-signature">{{ store.user.signature || '点下方「个性签名」写一句牌桌宣言吧' }}</p>
            <div class="hero-rank">
              <RankBadge :rank="store.user.rank" :size="58" show-label show-lp />
              <span v-if="store.user.rank_streak > 0" class="streak-chip">🔥 {{ store.user.rank_streak }} 连胜中</span>
            </div>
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
            <RouterLink class="hero-diamond-btn" to="/wish" @click="playSound('click')">
              <span aria-hidden="true">💎</span>
              <b>{{ store.user.diamonds ?? 0 }}</b>
              <small>钻石 · 去祈愿</small>
            </RouterLink>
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
              <label class="block-title" for="profile-signature">个性签名</label>
              <p class="block-hint">好友列表与好友申请中可见，最多 60 个字。</p>
              <form class="nick-form" novalidate @submit.prevent="saveSignature">
                <div class="nick-input-wrap">
                  <input
                    id="profile-signature"
                    v-model="signatureDraft"
                    class="text-input nick-input"
                    type="text"
                    maxlength="60"
                    placeholder="写一句你的牌桌宣言…"
                    :disabled="signatureBusy"
                  />
                  <span class="nick-count" :class="{ over: !sigLengthOk }">{{ trimmedSig.length }}/60</span>
                </div>
                <button class="btn btn-sm btn-primary save-nick-btn" type="submit" :disabled="!canSaveSignature">
                  {{ signatureBusy ? '保存中…' : '保存签名' }}
                </button>
              </form>
              <p v-if="signatureError" class="inline-error" role="alert">{{ signatureError }}</p>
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

            <section class="panel ranked-panel">
              <header class="panel-head">
                <div>
                  <span class="pf-kicker">RANKED · 排位</span>
                  <h3>段位与胜点</h3>
                </div>
                <span class="panel-emoji" aria-hidden="true">🏅</span>
              </header>
              <div class="ranked-hero">
                <RankBadge :rank="store.user.rank" :size="78" show-label show-lp />
                <span v-if="store.user.rank_streak > 0" class="streak-chip">🔥 {{ store.user.rank_streak }} 连胜</span>
              </div>
              <div class="lp-track" :title="`当前段位进度 ${rankProgress}%`">
                <i :style="{ width: rankProgress + '%' }"></i>
              </div>
              <div class="ranked-metrics">
                <div><b>{{ store.user.ranked_wins ?? 0 }}</b><small>排位胜场</small></div>
                <div><b>{{ store.user.ranked_games ?? 0 }}</b><small>排位场次</small></div>
                <div><b>{{ store.user.rank_streak ?? 0 }}</b><small>当前连胜</small></div>
              </div>
              <p class="account-tip">真人房至少 2 位真人入座时计入排位：获胜 +25 胜点，连胜额外 +5 / +10 / +15 / +20，失败不掉胜点。段位：黑铁 → 青铜 → 白银 → 黄金 → 铂金 → 钻石 → 大师 → 宗师 → 王者。</p>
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
