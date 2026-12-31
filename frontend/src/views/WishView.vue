<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import SiteHeader from '../components/SiteHeader.vue'
import CloseViewButton from '../components/CloseViewButton.vue'
import CharacterFigure from '../components/CharacterFigure.vue'
import RulesHelpButton from '../components/RulesHelpButton.vue'
import { store, openAuth, handleUnauthorized, toast } from '../store'
import { WISH_POOL, PULL_COST, UP_HARD_PITY, characterInfo } from '../game/characters'
import { COSMETIC_ITEMS, COSMETIC_CATEGORIES, CATEGORY_MAP } from '../game/cosmetics'
import { playSound } from '../game/audio'
import * as api from '../api'

const router = useRouter()
const gacha = ref(null)
const pullBusy = ref(false)
const pullResults = ref(null)
const activeBanner = ref('')
const wheelLock = ref(false)
const touchStartY = ref(0)

const loggedIn = computed(() => !!(store.user && store.token))
const owned = computed(() => store.user?.owned_characters || WISH_POOL.filter((c) => c.free).map((c) => c.id))
const banners = computed(() => gacha.value?.banners || [])
const activeIndex = computed(() => {
  const i = banners.value.findIndex((b) => b.featured === activeBanner.value)
  return i >= 0 ? i : 0
})
const bannerCharacter = computed(() => characterInfo(activeBanner.value || banners.value[0]?.featured || 'sakura'))
const canPullOne = computed(() => !pullBusy.value && (store.user?.diamonds ?? 0) >= PULL_COST)
const canPullTen = computed(() => !pullBusy.value && (store.user?.diamonds ?? 0) >= PULL_COST * 10)

async function loadGacha() {
  if (!store.token) return
  try {
    const data = await api.fetchGacha()
    gacha.value = data
    if (!data.banners?.some((b) => b.featured === activeBanner.value)) {
      activeBanner.value = data.banners?.[0]?.featured || 'sakura'
    }
    store.user.diamonds = data.diamonds
    store.user.character_id = data.character_id
    store.user.owned_characters = data.owned
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
  }
}

function switchBanner(delta) {
  if (!banners.value.length) return
  const next = (activeIndex.value + delta + banners.value.length) % banners.value.length
  if (next === activeIndex.value) return
  activeBanner.value = banners.value[next].featured
  playSound('click')
}

function onWheel(event) {
  if (banners.value.length < 2 || wheelLock.value) return
  const delta = event.deltaY > 0 ? 1 : -1
  if (!delta) return
  wheelLock.value = true
  switchBanner(delta)
  window.setTimeout(() => { wheelLock.value = false }, 260)
}

function onTouchStart(event) {
  touchStartY.value = event.touches?.[0]?.clientY ?? 0
}

function onTouchEnd(event) {
  const y = event.changedTouches?.[0]?.clientY ?? 0
  const diff = touchStartY.value - y
  if (Math.abs(diff) > 32) switchBanner(diff > 0 ? 1 : -1)
}

async function doPull(count) {
  if (pullBusy.value || !activeBanner.value) return
  pullBusy.value = true
  playSound('click')
  try {
    const data = await api.gachaPull(count, activeBanner.value)
    pullResults.value = data.results
    gacha.value = data.gacha
    store.user.diamonds = data.gacha.diamonds
    store.user.character_id = data.gacha.character_id
    store.user.owned_characters = data.gacha.owned
    const chars = data.results.map((r) => r.character).filter(Boolean)
    if (chars.length) playSound('seven')
    else if (data.results.some((r) => r.purple)) playSound('secondChance')
    else playSound('click')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else {
      toast(err.message || '祈愿失败，请稍后再试', 'error')
      playSound('error')
      await loadGacha()
    }
  } finally {
    pullBusy.value = false
  }
}

function goCharacters() {
  playSound('click')
  router.push('/characters')
}

function goBag() {
  playSound('click')
  router.push('/bag')
}

onMounted(() => {
  if (store.user) loadGacha()
})

watch(
  () => store.user?.id,
  (id) => {
    if (id) loadGacha()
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
        <div class="heading-title">
          <span class="pf-kicker">STARLIGHT WISH</span>
          <h1>星辉祈愿 <RulesHelpButton /></h1>
        </div>
        <CloseViewButton />
      </div>

      <section v-if="!loggedIn" class="guest-card">
        <div class="guest-copy">
          <span class="pf-kicker">MEMBERS ONLY</span>
          <h2>登录后开启星辉祈愿</h2>
          <button class="btn btn-coral guest-login-btn" type="button" @click="openAuth('登录后即可使用钻石祈愿角色')">登录 / 注册</button>
        </div>
      </section>

      <template v-else>
        <div class="feature-panel panel wish-panel">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">LIMITED BANNER</span>
              <h3>{{ gacha?.banner?.name || '星辉祈愿 · 限定 UP' }}</h3>
            </div>
            <div class="wish-head-actions">
              <button class="btn btn-sm btn-ghost" type="button" @click="goBag">背包</button>
              <div class="wish-diamond"><span>💎</span> <b>{{ store.user.diamonds ?? 0 }}</b></div>
            </div>
          </header>

          <div class="wish-layout">
            <div
              class="banner-switcher"
              @wheel.prevent="onWheel"
              @touchstart="onTouchStart"
              @touchend="onTouchEnd"
            >
              <button class="bs-arrow" type="button" aria-label="上一个卡池" :disabled="banners.length < 2" @click="switchBanner(-1)">▲</button>
              <div class="bs-list">
                <button
                  v-for="(b, i) in banners"
                  :key="b.featured"
                  class="bs-item"
                  :class="{ active: i === activeIndex }"
                  type="button"
                  @click="activeBanner = b.featured; playSound('click')"
                >
                  <CharacterFigure :character="b.featured" :size="78" :show-name="false" />
                  <span>{{ characterInfo(b.featured).name }}</span>
                  <small v-if="owned.includes(b.featured)">已拥有</small>
                  <small v-else>限定 UP</small>
                </button>
              </div>
              <button class="bs-arrow" type="button" aria-label="下一个卡池" :disabled="banners.length < 2" @click="switchBanner(1)">▼</button>
            </div>

            <div class="wish-banner">
              <div class="wb-glow"></div>
              <div class="wb-figure" :key="bannerCharacter.id">
                <CharacterFigure :character="bannerCharacter.id" status="active" :size="210" :show-name="false" />
              </div>
              <div class="wb-copy">
                <span class="wb-up-tag">★ 限定 UP</span>
                <h4>{{ bannerCharacter.name }}</h4>
                <div class="wb-pity">
                  <span>距离保底 <b>{{ gacha?.until_up_pity ?? UP_HARD_PITY }}</b> 抽</span>
                  <span>累计祈愿 <b>{{ gacha?.total_pulls ?? 0 }}</b> 次</span>
                </div>
                <div class="wb-actions">
                  <button class="btn btn-cyan pull-btn" type="button" :disabled="!canPullOne" @click="doPull(1)">
                    {{ pullBusy ? '祈愿中…' : `祈愿 1 次 · 💎 ${PULL_COST}` }}
                  </button>
                  <button class="btn btn-primary pull-btn" type="button" :disabled="!canPullTen" @click="doPull(10)">
                    {{ pullBusy ? '祈愿中…' : `十连祈愿 · 💎 ${PULL_COST * 10}` }}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div class="feature-panel panel wish-pool">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">WISH POOL</span>
              <h3>常驻角色</h3>
            </div>
            <div class="pool-links">
              <button class="btn btn-sm btn-cyan" type="button" @click="goCharacters">角色管理</button>
            </div>
          </header>
          <div class="pool-row compact">
            <div v-for="c in WISH_POOL.filter((x) => !x.up)" :key="c.id" class="pool-chip" :class="{ owned: owned.includes(c.id) }">
              <CharacterFigure :character="c.id" :size="64" :show-name="false" />
              <span>{{ c.name }}</span>
              <small>{{ owned.includes(c.id) ? '已拥有' : '常驻' }}</small>
            </div>
          </div>
        </div>

        <div class="feature-panel panel wish-pool">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">PURPLE COLLECTIBLES</span>
              <h3>紫阶外观与道具 · 十连必出</h3>
            </div>
            <span class="gift-tally purple">🟣 与紫阶礼物共享概率</span>
          </header>
          <div class="cosmetic-cats">
            <div v-for="cat in COSMETIC_CATEGORIES" :key="cat.id" class="cosmetic-cat">
              <b>{{ cat.icon }} {{ cat.name }}</b>
              <div class="cosmetic-chips">
                <span v-for="item in COSMETIC_ITEMS.filter((i) => i.category === cat.id)" :key="item.id" class="cosmetic-chip" :title="item.desc">
                  <em>{{ item.icon }}</em>{{ item.name }}
                </span>
              </div>
            </div>
            <div class="cosmetic-cat">
              <b>🧮 概率计算器</b>
              <div class="cosmetic-chips">
                <span class="cosmetic-chip"><em>📐</em>1 / 2 / 3 / 7 天 · 蓝阶</span>
                <span class="cosmetic-chip purple"><em>🧮</em>30 天 · 紫阶</span>
              </div>
            </div>
          </div>
        </div>
      </template>
    </main>

    <!-- 抽卡结果 -->
    <div v-if="pullResults" class="pull-overlay" @click.self="pullResults = null">
      <div class="pull-modal">
        <span class="pf-kicker">WISH RESULT</span>
        <h3>祈愿结果</h3>
        <div class="pull-grid" :class="{ ten: pullResults.length > 1 }">
          <div v-for="(r, i) in pullResults" :key="i" class="pull-card" :class="{ up: !!r.character, purple: !!r.purple }">
            <template v-if="r.character">
              <span class="pc-rarity flat">{{ r.is_featured ? '限定 UP · 角色' : '角色' }}</span>
              <CharacterFigure :character="r.character.id" :size="114" :show-name="false" />
              <b>{{ r.character.name }}</b>
              <small v-if="r.is_new" class="pc-new">NEW!</small>
              <small v-else-if="r.character.bonus_diamonds" class="pc-dup">重复返还 💎 +{{ r.character.bonus_diamonds }}</small>
            </template>
            <template v-else-if="r.cosmetic">
              <span class="pc-rarity flat purple">紫阶 · {{ CATEGORY_MAP[r.cosmetic.category]?.name }}</span>
              <div class="pc-cosmetic-icon">{{ r.cosmetic.icon }}</div>
              <b>{{ r.cosmetic.name }}</b>
              <small v-if="r.cosmetic.is_new" class="pc-new">NEW!</small>
              <small v-else class="pc-dup">重复返还 💎 +{{ r.cosmetic.bonus_diamonds }}</small>
              <small class="pc-gift-note">背包中更换使用</small>
            </template>
            <template v-else-if="r.calculator">
              <span class="pc-rarity flat" :class="r.calculator.tier">{{ r.calculator.tier === 'purple' ? '紫阶道具' : '蓝阶道具' }}</span>
              <div class="pc-cosmetic-icon">{{ r.calculator.icon }}</div>
              <b>{{ r.calculator.name }}</b>
              <small class="pc-gift-note">背包中点击使用</small>
            </template>
            <template v-else>
              <span class="pc-rarity flat" :class="r.gifts.some((g) => g.tier === 'purple') ? 'purple' : 'blue'">
                {{ r.gifts.some((g) => g.tier === 'purple') ? '紫阶礼物' : '蓝阶礼物' }}
              </span>
              <div class="pc-gifts">
                <span v-for="(g, gi) in r.gifts" :key="gi" class="pc-gift" :class="g.tier" :title="`${g.name} · 好感 +${g.affinity}`">{{ g.icon }}</span>
              </div>
              <b>{{ r.gifts.map((g) => g.name).join('、') }}</b>
              <small class="pc-gift-note">好感 +{{ r.gifts.reduce((s, g) => s + g.affinity, 0) }}</small>
            </template>
          </div>
        </div>
        <button class="btn btn-primary" type="button" @click="pullResults = null">收下结果</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.heading-title {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.heading-title h1 {
  display: flex;
  align-items: center;
  gap: 10px;
}

.wish-head-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.wish-layout {
  display: flex;
  align-items: stretch;
  gap: 14px;
  padding: 0 20px 20px;
}

.banner-switcher {
  width: 138px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 8px;
  border-radius: 18px;
  background: rgba(12, 16, 40, 0.62);
  border: 1px solid rgba(255, 190, 226, 0.22);
  overflow-y: auto;
  scroll-snap-type: y mandatory;
}

.bs-arrow {
  align-self: center;
  border: none;
  background: transparent;
  color: #ffd166;
  font-size: 12px;
  cursor: pointer;
  padding: 2px 10px;
  opacity: 0.8;
}

.bs-arrow:hover { opacity: 1; }
.bs-arrow:disabled { opacity: 0.25; cursor: default; }

.bs-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  overflow-y: auto;
  scroll-snap-type: y mandatory;
}

.bs-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 6px 4px;
  border-radius: 12px;
  border: 1.5px solid transparent;
  background: rgba(255, 255, 255, 0.04);
  color: #e8e0f8;
  cursor: pointer;
  scroll-snap-align: center;
  transition: background 0.16s, border-color 0.16s, transform 0.16s;
}

.bs-item:hover {
  background: rgba(255, 255, 255, 0.1);
}

.bs-item.active {
  border-color: #ff9ec4;
  background: linear-gradient(180deg, rgba(255, 158, 196, 0.22), rgba(123, 92, 255, 0.16));
  box-shadow: 0 0 16px rgba(255, 158, 196, 0.24);
  transform: translateX(2px);
}

.bs-item span {
  font-size: 12px;
  font-weight: 800;
  white-space: nowrap;
}

.bs-item small {
  font-size: 10px;
  color: #ffd166;
}

.wish-banner {
  flex: 1;
  min-width: 0;
}

.wish-pool {
  margin-top: 20px;
}

.pool-links {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

:deep(.pc-rarity.flat) {
  position: static;
  margin-bottom: 4px;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.24);
  color: #f3f0ff;
  font-size: 11px;
  padding: 4px 8px;
}

:deep(.pc-rarity.flat.blue) {
  background: rgba(111, 182, 255, 0.2);
  border-color: rgba(111, 182, 255, 0.5);
  color: #cbe6ff;
}

:deep(.pc-rarity.flat.purple) {
  background: rgba(192, 139, 255, 0.2);
  border-color: rgba(192, 139, 255, 0.55);
  color: #e9d4ff;
}

:deep(.pull-card.up) {
  border-color: rgba(255, 158, 196, 0.65);
  box-shadow: 0 0 24px rgba(255, 158, 196, 0.28);
}

:deep(.pull-card.purple:not(.up)) {
  border-color: rgba(192, 139, 255, 0.6);
  box-shadow: 0 0 18px rgba(192, 139, 255, 0.2);
}

.pc-gifts {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 114px;
}

.pc-gift {
  font-size: 34px;
  padding: 8px;
  border-radius: 12px;
}

.pc-gift.blue {
  background: rgba(111, 182, 255, 0.18);
  border: 1px solid rgba(111, 182, 255, 0.5);
}

.pc-gift.purple {
  background: rgba(192, 139, 255, 0.2);
  border: 1px solid rgba(192, 139, 255, 0.6);
}

.pc-gift-note {
  color: #9fe3e8;
  font-size: 11px;
}

.pc-cosmetic-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 114px;
  width: 100%;
  font-size: 54px;
  border-radius: 14px;
  background: radial-gradient(circle, rgba(192, 139, 255, 0.28), rgba(255, 158, 196, 0.1));
}

.gift-tally.purple {
  font-size: 13px;
  font-weight: 700;
  padding: 5px 10px;
  border-radius: 9px;
  background: rgba(192, 139, 255, 0.16);
  border: 1px solid rgba(192, 139, 255, 0.45);
  color: #e2c6ff;
}

.cosmetic-cats {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 0 20px 20px;
}

.cosmetic-cat b {
  display: block;
  margin-bottom: 7px;
  font-size: 14px;
  color: #ffe6a0;
}

.cosmetic-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.cosmetic-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border-radius: 99px;
  font-size: 12px;
  font-weight: 700;
  color: #eee7ff;
  background: rgba(192, 139, 255, 0.14);
  border: 1px solid rgba(192, 139, 255, 0.35);
}

.cosmetic-chip.purple { border-color: rgba(192, 139, 255, 0.55); color: #e2c4ff; }
.cosmetic-chip em { font-style: normal; font-size: 15px; }

@media (max-width: 760px) {
  .wish-layout {
    flex-direction: column;
    padding: 0 12px 16px;
  }

  .banner-switcher {
    width: 100%;
  }

  .bs-list {
    flex-direction: row;
    overflow-x: auto;
    scroll-snap-type: x mandatory;
  }

  .bs-item {
    min-width: 108px;
    scroll-snap-align: start;
  }
}
</style>
