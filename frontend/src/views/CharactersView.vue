<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import SiteHeader from '../components/SiteHeader.vue'
import CloseViewButton from '../components/CloseViewButton.vue'
import CharacterFigure from '../components/CharacterFigure.vue'
import RulesHelpButton from '../components/RulesHelpButton.vue'
import { store, openAuth, updateProfile, handleUnauthorized, toast } from '../store'
import {
  CHARACTERS, POSES, AFFINITY_LEVELS, MAX_AFFINITY_LEVEL, EXCLUSIVE_SKIN_LABEL,
  characterInfo, affinityLevel, voiceForLevel,
} from '../game/characters'
import { playSound, speakStatus } from '../game/audio'
import * as api from '../api'

const router = useRouter()
const loading = ref(false)
const busying = ref('')
const details = ref([])
const gifts = ref([])
const selectedId = ref('cat')

const loggedIn = computed(() => !!(store.user && store.token))
const ownedIds = computed(() => details.value.map((c) => c.id))
const selected = computed(() => details.value.find((c) => c.id === selectedId.value) || details.value[0] || null)
const selectedInfo = computed(() => characterInfo(selected.value?.id || 'cat'))
const equipped = computed(() => store.user?.character_id === selected.value?.id)
const totalGifts = computed(() => gifts.value.reduce((s, g) => s + g.qty, 0))
const nextThreshold = computed(() => {
  const c = selected.value
  if (!c || c.level >= MAX_AFFINITY_LEVEL) return null
  return AFFINITY_LEVELS[c.level]
})
const affinityPercent = computed(() => {
  const c = selected.value
  if (!c) return 0
  if (c.level >= MAX_AFFINITY_LEVEL) return 100
  const from = AFFINITY_LEVELS[c.level - 1] || 0
  const to = AFFINITY_LEVELS[c.level]
  return Math.min(100, Math.max(0, Math.round(((c.affinity - from) / (to - from)) * 100)))
})

async function loadCharacters() {
  if (!store.token) return
  loading.value = true
  try {
    const data = await api.fetchCharacters()
    details.value = data.owned
    gifts.value = data.gifts
    store.user.diamonds = data.diamonds
    if (!details.value.some((c) => c.id === selectedId.value)) {
      selectedId.value = details.value[0]?.id || 'cat'
    }
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
  } finally {
    loading.value = false
  }
}

function selectCharacter(cid) {
  selectedId.value = cid
  playSound('click')
}

async function equipCharacter() {
  if (!selected.value || equipped.value || busying.value) return
  busying.value = 'equip'
  playSound('click')
  try {
    const user = await updateProfile({ character_id: selected.value.id })
    toast(`已切换为「${characterInfo(user.character_id).name}」，牌桌形象已更新`, 'success')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '切换角色失败', 'error')
  } finally {
    busying.value = ''
  }
}

async function sendGift(gift) {
  if (!selected.value || !gift.qty || busying.value) return
  busying.value = gift.id
  playSound('click')
  try {
    const before = selected.value.level
    const data = await api.giveGift(selected.value.id, gift.id)
    const idx = details.value.findIndex((c) => c.id === selected.value.id)
    if (idx >= 0) details.value[idx] = data.character
    gifts.value = data.gifts
    playSound('bean')
    if (data.character.level > before) {
      toast(`好感度升级到 ${data.character.level} 星！解锁了新的语音与姿势`, 'success', 4200)
      if (data.character.level >= MAX_AFFINITY_LEVEL) {
        toast(`已解锁「${data.character.skin_name}」· ${EXCLUSIVE_SKIN_LABEL}！`, 'bean', 5200)
      }
    } else {
      toast(`送出${gift.name}，好感度 +${gift.affinity}`, 'success', 2600)
    }
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '赠送失败', 'error')
  } finally {
    busying.value = ''
  }
}

async function choosePose(poseId) {
  if (!selected.value || busying.value) return
  busying.value = 'pose'
  playSound('click')
  try {
    const data = await api.setCharacterPose(selected.value.id, poseId)
    const idx = details.value.findIndex((c) => c.id === selected.value.id)
    if (idx >= 0) details.value[idx] = data.character
    toast(`已切换姿势：${POSES.find((p) => p.id === poseId)?.name}`, 'success', 2200)
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '切换姿势失败', 'error')
  } finally {
    busying.value = ''
  }
}

async function chooseSkin(skin) {
  if (!selected.value || busying.value) return
  busying.value = 'skin'
  playSound('click')
  try {
    const data = await api.setCharacterSkin(selected.value.id, skin)
    const idx = details.value.findIndex((c) => c.id === selected.value.id)
    if (idx >= 0) details.value[idx] = data.character
    toast(skin === 'exclusive' ? `已换上专属皮肤「${data.character.skin_name}」` : '已换回默认造型', 'success')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '切换皮肤失败', 'error')
  } finally {
    busying.value = ''
  }
}

function playVoice(level) {
  if (!selected.value || level > selected.value.level) return
  playSound('click')
  speakStatus(voiceForLevel(selected.value.id, level))
}

function goWish() {
  playSound('click')
  router.push('/wish')
}

onMounted(() => {
  if (store.user) loadCharacters()
})

watch(
  () => store.user?.id,
  (id) => {
    if (id) loadCharacters()
    else {
      details.value = []
      gifts.value = []
    }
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
          <span class="pf-kicker">CHARACTER ROSTER</span>
          <h1>角色管理 <RulesHelpButton /></h1>
        </div>
        <CloseViewButton />
      </div>

      <section v-if="!loggedIn" class="guest-card">
        <div class="guest-copy">
          <span class="pf-kicker">MEMBERS ONLY</span>
          <h2>登录后管理角色</h2>
          <button class="btn btn-coral guest-login-btn" type="button" @click="openAuth('登录后即可管理并切换牌桌角色')">登录 / 注册</button>
        </div>
      </section>

      <template v-else-if="selected">
        <div class="feature-panel panel detail-panel">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">CHARACTER DETAIL</span>
              <h3>{{ selected.name }} · 好感度 {{ selected.level }} ★</h3>
            </div>
            <div class="detail-actions">
              <span class="owned-count">已解锁 {{ ownedIds.length }} / {{ CHARACTERS.length }}</span>
              <button v-if="!equipped" class="btn btn-sm btn-cyan" type="button" :disabled="!!busying" @click="equipCharacter">设为出战</button>
              <span v-else class="equipped-tag">牌桌出战中</span>
            </div>
          </header>

          <div class="detail-body">
            <div class="detail-figure">
              <CharacterFigure
                :character="selected.id"
                :status="equipped ? 'active' : 'idle'"
                :skin="selected.skin"
                :pose="selected.pose"
                :size="220"
                :show-name="true"
                :show-skin-badge="true"
              />
              <div class="figure-skin-name">
                {{ selected.skin === 'exclusive' ? `✨ ${selected.skin_name}` : selectedInfo.title }}
              </div>
            </div>

            <div class="detail-info">
              <div class="aff-block">
                <div class="aff-head">
                  <span>好感度</span>
                  <b>{{ selected.affinity }} <small v-if="nextThreshold">/ {{ nextThreshold }}</small></b>
                </div>
                <div class="aff-stars">
                  <span v-for="n in MAX_AFFINITY_LEVEL" :key="n" :class="{ lit: n <= selected.level }">★</span>
                </div>
                <div class="aff-bar"><i :style="{ width: affinityPercent + '%' }"></i></div>
                <p class="aff-hint">
                  <template v-if="nextThreshold">再获得 <b>{{ nextThreshold - selected.affinity }}</b> 点好感度升至 {{ selected.level + 1 }} 星</template>
                  <template v-else>已满好感度 · 专属皮肤已解锁</template>
                </p>
              </div>

              <div class="detail-section">
                <h4>姿势</h4>
                <div class="pose-row">
                  <button
                    v-for="p in POSES"
                    :key="p.id"
                    class="pose-chip"
                    :class="{ active: selected.pose === p.id, locked: selected.level < p.unlock_level }"
                    type="button"
                    :disabled="selected.level < p.unlock_level || !!busying"
                    :title="p.desc"
                    @click="choosePose(p.id)"
                  >
                    {{ selected.level < p.unlock_level ? '🔒 ' : '' }}{{ p.name }}
                    <small>{{ p.unlock_level }}★</small>
                  </button>
                </div>
              </div>

              <div class="detail-section">
                <h4>语音 <small>点击试听</small></h4>
                <div class="voice-list">
                  <button
                    v-for="lv in MAX_AFFINITY_LEVEL"
                    :key="lv"
                    class="voice-row"
                    :class="{ locked: selected.level < lv }"
                    type="button"
                    :disabled="selected.level < lv"
                    @click="playVoice(lv)"
                  >
                    <span class="vr-star">{{ lv }}★</span>
                    <span class="vr-text">{{ selected.level >= lv ? voiceForLevel(selected.id, lv) : '未解锁' }}</span>
                    <span class="vr-play">{{ selected.level >= lv ? '▶' : '🔒' }}</span>
                  </button>
                </div>
              </div>

              <div class="detail-section skin-section">
                <h4>{{ EXCLUSIVE_SKIN_LABEL }}</h4>
                <div class="skin-row" :class="{ unlocked: selected.skin_unlocked }">
                  <div class="skin-copy">
                    <b>{{ selected.skin_name }}</b>
                    <small v-if="selected.skin_unlocked">专属皮肤已解锁，可随时切换穿戴</small>
                    <small v-else>未解锁</small>
                  </div>
                  <button
                    class="btn btn-sm"
                    :class="selected.skin === 'exclusive' ? 'btn-primary' : 'btn-cyan'"
                    type="button"
                    :disabled="!selected.skin_unlocked || !!busying"
                    @click="chooseSkin(selected.skin === 'exclusive' ? 'default' : 'exclusive')"
                  >
                    {{ !selected.skin_unlocked ? '🔒 未解锁' : selected.skin === 'exclusive' ? '换回默认' : '穿戴皮肤' }}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="feature-panel panel gift-box">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">GIFT INVENTORY</span>
              <h3>给 {{ selected.name }} 送礼物</h3>
            </div>
            <div class="pool-links">
              <span class="owned-count">礼物共 {{ totalGifts }} 份</span>
              <button class="btn btn-sm btn-ink" type="button" @click="goWish">去祈愿获取更多 →</button>
            </div>
          </header>
          <div class="send-gift-grid">
            <button
              v-for="g in gifts"
              :key="g.id"
              class="send-gift-card"
              :class="[g.tier, { empty: !g.qty }]"
              type="button"
              :disabled="!g.qty || !!busying"
              @click="sendGift(g)"
            >
              <span class="sg-icon">{{ g.icon }}</span>
              <b>{{ g.name }}</b>
              <small>{{ g.tier === 'blue' ? '蓝色品阶' : '紫色品阶' }} · 好感 +{{ g.affinity }}</small>
              <span class="sg-qty">× {{ g.qty }}</span>
            </button>
          </div>
        </div>

        <div class="feature-panel panel roster-panel">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">ALL CHARACTERS</span>
              <h3>我的角色</h3>
            </div>
            <span v-if="loading" class="saving-tag">同步中…</span>
          </header>
          <div class="roster-grid">
            <button
              v-for="c in CHARACTERS"
              :key="c.id"
              class="roster-card"
              :class="{
                owned: ownedIds.includes(c.id),
                equipped: store.user.character_id === c.id,
                selected: selected.id === c.id,
                up: c.up,
              }"
              type="button"
              @click="ownedIds.includes(c.id) ? selectCharacter(c.id) : goWish()"
            >
              <span class="rc-rarity flat">{{ c.up ? '限定 UP' : c.free ? '免费赠送' : '常驻' }}</span>
              <span v-if="store.user.character_id === c.id" class="rc-equipped">使用中</span>
              <span v-else-if="!ownedIds.includes(c.id)" class="rc-lock">🔒</span>
              <CharacterFigure
                :character="c.id"
                :skin="details.find((d) => d.id === c.id)?.skin || 'default'"
                :pose="details.find((d) => d.id === c.id)?.pose || 'idle'"
                :size="118"
                :show-name="false"
              />
              <b class="rc-name">{{ c.name }}</b>
              <small class="rc-title">
                {{ ownedIds.includes(c.id) ? `${details.find((d) => d.id === c.id)?.level || 1}★ 好感 · ${c.skin_name}` : '祈愿获得' }}
              </small>
            </button>
          </div>
        </div>
      </template>
    </main>
  </div>
</template>

<style scoped>
.roster-panel,
.gift-box {
  margin-top: 20px;
}

.detail-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.equipped-tag {
  padding: 6px 12px;
  border-radius: 9px;
  background: rgba(53, 208, 127, 0.15);
  border: 1px solid rgba(53, 208, 127, 0.4);
  color: #a6f5cb;
  font-size: 13px;
  font-weight: 700;
}

.detail-body {
  display: grid;
  grid-template-columns: 250px minmax(0, 1fr);
  gap: 22px;
  padding: 0 20px 22px;
}

.detail-figure {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  border-radius: 18px;
  background: radial-gradient(circle at 50% 65%, rgba(255, 214, 120, 0.16), rgba(255, 255, 255, 0.03) 65%);
  border: 1px solid rgba(255, 255, 255, 0.1);
  padding: 14px 10px;
}

.figure-skin-name {
  margin-top: 6px;
  font-size: 13px;
  color: #ffe2a0;
  font-weight: 700;
  text-align: center;
}

.detail-info {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.aff-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  font-size: 14px;
  color: #d9d2ec;
}

.aff-head b {
  color: #ffe08a;
  font-size: 18px;
}

.aff-head small {
  color: #9f98b8;
  font-size: 12px;
}

.aff-stars {
  display: flex;
  gap: 6px;
  margin: 6px 0;
  font-size: 22px;
  color: rgba(255, 255, 255, 0.18);
}

.aff-stars .lit {
  color: #ffd76a;
  text-shadow: 0 0 10px rgba(255, 215, 106, 0.55);
}

.aff-bar {
  height: 8px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.1);
  overflow: hidden;
}

.aff-bar i {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, #ffb86c, #ffe08a);
  transition: width 0.35s;
}

.aff-hint {
  margin: 6px 0 0;
  font-size: 12px;
  color: #b4accb;
}

.detail-section h4 {
  margin: 0 0 8px;
  font-size: 15px;
  color: #fff;
}

.detail-section h4 small {
  margin-left: 6px;
  font-size: 11px;
  font-weight: 500;
  color: #a79fc1;
}

.pose-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pose-chip {
  padding: 8px 12px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  background: rgba(255, 255, 255, 0.05);
  color: #efe9ff;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.pose-chip small {
  margin-left: 4px;
  color: #ffd76a;
  font-size: 11px;
}

.pose-chip.active {
  border-color: #ffd76a;
  background: rgba(255, 215, 106, 0.18);
  color: #ffe8ad;
}

.pose-chip.locked {
  opacity: 0.45;
  cursor: not-allowed;
}

.voice-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.voice-row {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 8px 12px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.04);
  color: #f0ebff;
  text-align: left;
  font-size: 13px;
  cursor: pointer;
}

.voice-row:not(.locked):hover {
  border-color: rgba(255, 215, 106, 0.5);
  background: rgba(255, 215, 106, 0.1);
}

.voice-row.locked {
  opacity: 0.45;
  cursor: not-allowed;
}

.vr-star {
  color: #ffd76a;
  font-weight: 800;
  white-space: nowrap;
}

.vr-text {
  flex: 1;
  min-width: 0;
}

.vr-play {
  color: #9fe3e8;
}

.skin-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px dashed rgba(255, 255, 255, 0.24);
  background: rgba(255, 255, 255, 0.03);
}

.skin-row.unlocked {
  border-style: solid;
  border-color: rgba(255, 215, 106, 0.6);
  background: linear-gradient(120deg, rgba(255, 215, 106, 0.15), rgba(255, 158, 196, 0.08));
}

.skin-copy {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.skin-copy b {
  color: #ffe6a0;
  font-size: 14px;
}

.skin-copy small {
  color: #b9b1d0;
  font-size: 12px;
}

.send-gift-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(148px, 1fr));
  gap: 10px;
  padding: 0 0 20px;
}

.send-gift-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 12px 10px;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.15);
  background: rgba(255, 255, 255, 0.04);
  color: #fff;
  cursor: pointer;
  transition: transform 0.15s, border-color 0.15s;
}

.send-gift-card:not(:disabled):hover {
  transform: translateY(-2px);
  border-color: #ffd76a;
}

.send-gift-card.blue {
  border-color: rgba(111, 182, 255, 0.42);
  background: rgba(70, 135, 220, 0.12);
}

.send-gift-card.purple {
  border-color: rgba(192, 139, 255, 0.48);
  background: rgba(142, 82, 220, 0.14);
}

.send-gift-card.empty {
  opacity: 0.42;
  cursor: not-allowed;
}

.sg-icon { font-size: 28px; }
.sg-qty { position: absolute; top: 8px; right: 9px; color: #ffe68a; font-size: 13px; font-weight: 800; }

:deep(.rc-rarity.flat) {
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.24);
  color: #f3f0ff;
  font-size: 11px;
  padding: 4px 8px;
  letter-spacing: 0.02em;
}

:deep(.roster-card.up .rc-rarity.flat) {
  background: rgba(255, 158, 196, 0.22);
  border-color: rgba(255, 158, 196, 0.5);
  color: #ffd7e8;
}

:deep(.roster-card.selected) {
  border-color: #ffd76a;
  box-shadow: 0 0 0 1px rgba(255, 215, 106, 0.5);
}

.profile-heading h1 {
  display: flex;
  align-items: center;
  gap: 10px;
}

@media (max-width: 860px) {
  .detail-body {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
