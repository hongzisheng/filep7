<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import SiteHeader from '../components/SiteHeader.vue'
import CloseViewButton from '../components/CloseViewButton.vue'
import CharacterFigure from '../components/CharacterFigure.vue'
import ChatBubble from '../components/ChatBubble.vue'
import FlipCard from '../components/FlipCard.vue'
import RulesHelpButton from '../components/RulesHelpButton.vue'
import { store, openAuth, handleUnauthorized, toast, saveEquipped } from '../store'
import { CHARACTERS, characterInfo } from '../game/characters'
import { COSMETIC_CATEGORIES, COSMETIC_ITEMS, itemsByCategory, cosmeticInfo, tableThemeClass } from '../game/cosmetics'
import { playSound, MUSIC_SONGS } from '../game/audio'
import * as api from '../api'

const router = useRouter()
const tab = ref('gifts')
const data = ref(null)
const bag = ref(null)
const loading = ref(false)
const equipBusy = ref('')
const useBusy = ref('')

const loggedIn = computed(() => !!(store.user && store.token))
const gifts = computed(() => data.value?.gifts || [])
const details = computed(() => data.value?.owned || [])
const owned = computed(() => details.value.map((c) => c.id))
const blueCount = computed(() => gifts.value.filter((g) => g.tier === 'blue').reduce((s, g) => s + g.qty, 0))
const purpleCount = computed(() => gifts.value.filter((g) => g.tier === 'purple').reduce((s, g) => s + g.qty, 0))
const totalGifts = computed(() => blueCount.value + purpleCount.value)

const ownedItems = computed(() => bag.value?.owned_items || store.user?.owned_items || [])
const equipped = computed(() => bag.value?.equipped || store.user?.equipped || {})
const cosmeticCount = computed(() => ownedItems.value.length)
const calcItems = computed(() => bag.value?.calc_items || [])
const calcStock = computed(() => {
  const map = {}
  for (const item of bag.value?.calculators || []) map[item.id] = { ...item, qty: 0 }
  for (const owned of calcItems.value) {
    if (map[owned.item_id]) map[owned.item_id].qty += 1
  }
  return Object.values(map)
})
const calcCount = computed(() => calcItems.value.length)
const calcActive = computed(() => !!bag.value?.calc_active)
const calcExpiryText = computed(() => {
  if (!bag.value?.calc_expires_at || !calcActive.value) return ''
  const d = new Date(bag.value.calc_expires_at)
  if (Number.isNaN(d.getTime())) return ''
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
})
const activeCategory = computed(() => COSMETIC_CATEGORIES.find((c) => c.id === tab.value) || null)
const activeOptions = computed(() => {
  if (!activeCategory.value) return []
  const cat = activeCategory.value
  return [
    { id: 'default', category: cat.id, name: cat.default_name, icon: cat.icon, desc: '当前默认样式', owned: true },
    ...itemsByCategory(cat.id).map((i) => ({ ...i, owned: ownedItems.value.includes(i.id) })),
  ]
})

async function loadBag() {
  if (!store.token) return
  loading.value = true
  try {
    const [characters, items] = await Promise.all([api.fetchCharacters(), api.fetchBag()])
    data.value = characters
    bag.value = items
    store.user.diamonds = characters.diamonds
    store.user.owned_characters = owned.value
    store.user.owned_items = items.owned_items || []
    store.user.equipped = items.equipped || {}
    store.user.calc_active = !!items.calc_active
    store.user.calc_expires_at = items.calc_expires_at || null
    saveEquipped(items.equipped || {})
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '背包加载失败', 'error')
  } finally {
    loading.value = false
  }
}

function setTab(next) {
  tab.value = next
  playSound('click')
}

async function equip(category, itemId) {
  if (equipBusy.value || equipped.value[category] === itemId) return
  if (itemId !== 'default' && !ownedItems.value.includes(itemId)) {
    toast('尚未获得这个道具，去星辉祈愿抽取紫阶外观吧', 'info')
    return
  }
  equipBusy.value = `${category}:${itemId}`
  playSound('click')
  try {
    const res = await api.equipItem(category, itemId)
    bag.value = { ...(bag.value || {}), equipped: res.equipped, owned_items: res.bag?.owned_items || ownedItems.value }
    saveEquipped(res.equipped)
    store.user = res.user
    toast(`已更换${cosmeticInfo(itemId, category).name}`, 'success')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '更换失败', 'error')
  } finally {
    equipBusy.value = ''
  }
}

async function useTool(itemId) {
  if (useBusy.value) return
  useBusy.value = itemId
  playSound('click')
  try {
    const res = await api.useCalculator(itemId)
    bag.value = res.bag
    store.user = res.user
    toast(`已使用「${res.used.name}」，爆牌概率显示至 ${calcExpiryText.value}`, 'success')
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '使用失败', 'error')
  } finally {
    useBusy.value = ''
  }
}

function goCharacters() {
  playSound('click')
  router.push('/characters')
}

function goWish() {
  playSound('click')
  router.push('/wish')
}

onMounted(() => {
  if (store.user) loadBag()
})

watch(
  () => store.user?.id,
  (id) => { if (id) loadBag() },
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
          <span class="pf-kicker">INVENTORY</span>
          <h1>背包</h1>
        </div>
        <CloseViewButton />
      </div>

      <section v-if="!loggedIn" class="guest-card">
        <div class="guest-copy">
          <span class="pf-kicker">MEMBERS ONLY</span>
          <h2>登录后查看背包</h2>
          <button class="btn btn-coral guest-login-btn" type="button" @click="openAuth('登录后即可查看礼物、角色与外观道具')">登录 / 注册</button>
        </div>
      </section>

      <template v-else>
        <div class="bag-tabs">
          <button class="bag-tab" :class="{ active: tab === 'gifts' }" type="button" @click="setTab('gifts')">礼物 <b>{{ totalGifts }}</b></button>
          <button class="bag-tab" :class="{ active: tab === 'characters' }" type="button" @click="setTab('characters')">角色 <b>{{ owned.length }}</b></button>
          <button class="bag-tab" :class="{ active: tab === 'tools' }" type="button" @click="setTab('tools')">道具 <b>{{ calcCount }}</b></button>
          <button
            v-for="cat in COSMETIC_CATEGORIES"
            :key="cat.id"
            class="bag-tab"
            :class="{ active: tab === cat.id }"
            type="button"
            @click="setTab(cat.id)"
          >{{ cat.icon }} {{ cat.name }} <b>{{ ownedItems.filter((id) => COSMETIC_ITEMS.find((i) => i.id === id)?.category === cat.id).length }}</b></button>
          <RulesHelpButton />
        </div>

        <!-- 礼物 -->
        <div v-if="tab === 'gifts'" class="feature-panel panel bag-panel">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">GIFT INVENTORY</span>
              <h3>礼物</h3>
            </div>
            <div class="pool-links">
              <span class="gift-tally blue">🔵 蓝色 × {{ blueCount }}</span>
              <span class="gift-tally purple">🟣 紫色 × {{ purpleCount }}</span>
              <button class="btn btn-sm btn-cyan" type="button" @click="goCharacters">去赠送礼物 →</button>
            </div>
          </header>

          <div v-if="!gifts.some((g) => g.qty > 0)" class="bag-empty">
            <span>🎁</span>
            <p>还没有礼物，去祈愿可以获得</p>
            <button class="btn btn-sm btn-primary" type="button" @click="goWish">前往祈愿</button>
          </div>
          <div v-else class="gift-grid">
            <div v-for="g in gifts.filter((x) => x.qty > 0)" :key="g.id" class="gift-item" :class="g.tier">
              <span class="gi-icon">{{ g.icon }}</span>
              <span class="gi-name">{{ g.name }}</span>
              <small class="gi-tier">{{ g.tier === 'blue' ? '蓝色品阶' : '紫色品阶' }} · 好感 +{{ g.affinity }}</small>
              <b class="gi-qty">× {{ g.qty }}</b>
            </div>
          </div>
        </div>

        <!-- 角色 -->
        <div v-else-if="tab === 'characters'" class="feature-panel panel bag-panel">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">MY CHARACTERS</span>
              <h3>角色</h3>
            </div>
            <div class="pool-links">
              <button class="btn btn-sm btn-cyan" type="button" @click="goCharacters">角色管理</button>
            </div>
          </header>
          <div class="bag-chars">
            <div v-for="c in details" :key="c.id" class="bag-char" :class="{ equipped: store.user.character_id === c.id }">
              <CharacterFigure :character="c.id" :skin="c.skin" :size="96" :show-name="false" />
              <b>{{ characterInfo(c.id).name }}</b>
              <small>{{ c.level }}★ 好感 · {{ c.skin === 'exclusive' ? c.skin_name : '默认造型' }}</small>
              <span v-if="store.user.character_id === c.id" class="bag-equipped">出战中</span>
            </div>
          </div>
        </div>

        <!-- 道具：爆牌概率计算器 -->
        <div v-else-if="tab === 'tools'" class="feature-panel panel bag-panel">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">CONSUMABLE TOOLS</span>
              <h3>道具 · 爆牌概率计算器</h3>
            </div>
            <div class="pool-links">
              <span class="gift-tally blue">🔵 1/2/3/7 天 · 🟣 30 天</span>
              <button class="btn btn-sm btn-primary" type="button" @click="goWish">祈愿更多 →</button>
            </div>
          </header>

          <div class="calc-status" :class="{ active: calcActive }">
            <span>{{ calcActive ? '✅ 计算器生效中' : '🔒 计算器未激活' }}</span>
            <b v-if="calcActive">有效期至 {{ calcExpiryText }}</b>
            <small v-else>使用道具后，对局中才会显示下一张爆牌概率</small>
          </div>

          <div class="calc-grid">
            <div v-for="item in calcStock" :key="item.id" class="calc-card" :class="item.tier">
              <span class="cc-icon">{{ item.icon }}</span>
              <b>{{ item.name }}</b>
              <small>{{ item.tier === 'blue' ? '蓝色道具' : '紫色道具' }} · {{ item.desc }}</small>
              <span class="cc-qty">持有 × {{ item.qty }}</span>
              <button
                class="btn btn-sm"
                :class="item.qty > 0 ? 'btn-cyan' : 'btn-ghost'"
                type="button"
                :disabled="item.qty <= 0 || !!useBusy"
                @click="useTool(item.id)"
              >{{ item.qty > 0 ? (useBusy === item.id ? '使用中…' : '点击使用') : '祈愿解锁' }}</button>
            </div>
          </div>
        </div>

        <!-- 紫阶外观：音乐 / 牌面 / 气泡 -->
        <div v-else class="feature-panel panel bag-panel">
          <header class="panel-head">
            <div>
              <span class="pf-kicker">PURPLE COLLECTIBLES</span>
              <h3>{{ activeCategory?.icon }} {{ activeCategory?.name }}</h3>
            </div>
            <div class="pool-links">
              <span class="gift-tally purple">🟣 已收集 {{ cosmeticCount }} / {{ COSMETIC_ITEMS.length }}</span>
              <button class="btn btn-sm btn-primary" type="button" @click="goWish">祈愿更多 →</button>
            </div>
          </header>

          <div class="cosmetic-grid">
            <div
              v-for="item in activeOptions"
              :key="item.id"
              class="cosmetic-card"
              :class="{ owned: item.owned, active: equipped[item.category] === item.id }"
            >
              <span v-if="equipped[item.category] === item.id" class="cosmetic-using">使用中</span>
              <div class="cosmetic-preview">
                <template v-if="item.category === 'card'">
                  <FlipCard card="N7" size="66" :skin="item.id" />
                  <FlipCard card="N7" size="66" back :skin="item.id" />
                </template>
                <template v-else-if="item.category === 'table'">
                  <div class="tp-scene" :class="tableThemeClass(item.id)">
                    <span class="tp-felt">
                      <span class="tp-felt-in">
                        <i class="tp-card"></i>
                        <i class="tp-card"></i>
                        <i class="tp-card back"></i>
                        <i class="tp-card"></i>
                      </span>
                    </span>
                    <span class="tp-orb">{{ item.icon }}</span>
                    <span v-if="!item.owned" class="tp-lock">🔒</span>
                  </div>
                </template>
                <template v-else-if="item.category === 'bubble'">
                  <ChatBubble :bubble="item.id" text="今晚手气一定旺！" :mine="true" />
                </template>
                <template v-else>
                  <span class="music-orb" :class="{ locked: !item.owned }">{{ item.owned ? item.icon : '🔒' }}</span>
                  <small v-if="item.owned && MUSIC_SONGS[item.id]">{{ MUSIC_SONGS[item.id].name }}</small>
                </template>
              </div>
              <b>{{ item.name }}</b>
              <small>{{ item.desc }}</small>
              <button
                class="btn btn-sm"
                :class="equipped[item.category] === item.id ? 'btn-ghost' : 'btn-cyan'"
                type="button"
                :disabled="!item.owned || equipped[item.category] === item.id || !!equipBusy"
                @click="equip(item.category, item.id)"
              >
                {{ equipped[item.category] === item.id ? '已装备' : item.owned ? '更换使用' : '祈愿解锁' }}
              </button>
            </div>
          </div>
        </div>
      </template>
    </main>
  </div>
</template>

<style scoped>
.bag-tabs {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 18px;
  flex-wrap: wrap;
}

.bag-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 9px 15px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.16);
  background: rgba(255, 255, 255, 0.05);
  color: #dcd6ef;
  font-size: 14px;
  font-weight: 800;
  cursor: pointer;
}

.bag-tab.active {
  background: linear-gradient(135deg, rgba(255, 158, 196, 0.26), rgba(123, 92, 255, 0.24));
  border-color: rgba(255, 158, 196, 0.6);
  color: #fff;
}

.bag-tab b {
  font-size: 12px;
  color: #ffd166;
}

.bag-panel {
  margin-top: 2px;
}

.pool-links {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.gift-tally {
  font-size: 13px;
  font-weight: 700;
  padding: 5px 10px;
  border-radius: 9px;
}

.gift-tally.blue {
  background: rgba(111, 182, 255, 0.16);
  border: 1px solid rgba(111, 182, 255, 0.42);
  color: #b9dcff;
}

.gift-tally.purple {
  background: rgba(192, 139, 255, 0.16);
  border: 1px solid rgba(192, 139, 255, 0.45);
  color: #e2c6ff;
}

.gift-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 10px;
  padding: 0 0 20px;
}

.gift-item {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 12px 10px;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.04);
}

.gift-item.blue {
  border-color: rgba(111, 182, 255, 0.4);
  background: rgba(70, 135, 220, 0.12);
}

.gift-item.purple {
  border-color: rgba(192, 139, 255, 0.45);
  background: rgba(142, 82, 220, 0.14);
}

.gi-icon { font-size: 28px; }
.gi-name { font-size: 14px; font-weight: 700; color: #fff; }
.gi-tier { font-size: 11px; color: #cfc7e4; }
.gi-qty { position: absolute; top: 8px; right: 9px; font-size: 13px; color: #ffe68a; }

.bag-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 48px 20px;
  color: #b9b2d0;
}

.bag-empty span { font-size: 44px; }
.bag-empty p { margin: 0; font-size: 15px; }

.bag-chars {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 12px;
  padding-bottom: 20px;
}

.bag-char {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 12px 8px;
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.04);
}

.bag-char.equipped,
.cosmetic-card.active {
  border-color: rgba(255, 209, 102, 0.7);
  box-shadow: 0 0 18px rgba(255, 209, 102, 0.16);
}

.bag-char b { font-size: 14px; color: #fff; }
.bag-char small { font-size: 11px; color: #cfc7e4; text-align: center; }

.bag-equipped,
.cosmetic-using {
  position: absolute;
  top: 7px;
  right: 7px;
  font-size: 10px;
  font-weight: 800;
  padding: 2px 6px;
  border-radius: 6px;
  background: rgba(255, 209, 102, 0.22);
  color: #ffe6a0;
}

.cosmetic-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(195px, 1fr));
  gap: 12px;
  padding: 4px 0 16px;
}

.cosmetic-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 14px 10px;
  border-radius: 15px;
  border: 1px solid rgba(255, 255, 255, 0.13);
  background: rgba(255, 255, 255, 0.04);
  text-align: center;
}

.cosmetic-card.owned {
  border-color: rgba(192, 139, 255, 0.42);
  background: linear-gradient(180deg, rgba(142, 82, 220, 0.12), rgba(255, 255, 255, 0.04));
}

.cosmetic-card:not(.owned) {
  opacity: 0.68;
}

.cosmetic-preview {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 100px;
  width: 100%;
  padding: 8px 4px;
  border-radius: 12px;
  background: rgba(9, 13, 34, 0.5);
}

.music-orb {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 60px;
  height: 60px;
  border-radius: 50%;
  font-size: 30px;
  background: radial-gradient(circle at 35% 30%, #b487ff, #5b3cbf 65%, #2f1c6e);
  box-shadow: 0 0 18px rgba(180, 135, 255, 0.35);
}
.music-orb.locked { background: rgba(255, 255, 255, 0.1); box-shadow: none; }

.cosmetic-card b { font-size: 14px; color: #fff; }
.cosmetic-card > small { font-size: 11px; color: #cfc7e4; line-height: 1.4; min-height: 30px; }

.calc-status {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
  padding: 10px 14px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.12);
  color: #cfc7e4;
  font-size: 13px;
}
.calc-status.active {
  background: rgba(69, 214, 255, 0.1);
  border-color: rgba(69, 214, 255, 0.42);
  color: #bfefff;
}
.calc-status b { color: #fff; }
.calc-status small { color: #9c95b8; }

.calc-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 12px;
}
.calc-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 7px;
  padding: 16px 12px;
  border-radius: 16px;
  background: rgba(20, 26, 58, 0.72);
  border: 1.5px solid rgba(111, 182, 255, 0.35);
  text-align: center;
}
.calc-card.purple { border-color: rgba(192, 139, 255, 0.45); }
.cc-icon { font-size: 30px; }
.calc-card b { font-size: 14px; color: #fff; }
.calc-card > small { font-size: 11px; color: #cfc7e4; line-height: 1.4; min-height: 30px; }
.cc-qty { font-size: 12px; font-weight: 800; color: #ffe484; }
</style>
