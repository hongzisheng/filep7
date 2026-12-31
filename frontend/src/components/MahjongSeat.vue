<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import FlipCard from './FlipCard.vue'
import TableFigure from './TableFigure.vue'
import { statusInfo } from '../game/cards'

const props = defineProps({
  player: { type: Object, required: true },
  viewerIdx: { type: Number, default: null },
  orientation: { type: String, default: 'top' }, // top | left | right | bottom
  fig: { type: Object, default: null },
  piles: { type: Array, default: () => [] }, // 已完成轮次的牌堆：[{ round_no, numbers, modifiers, score, busted }]
  hiddenCards: { type: Array, default: () => [] }, // 正在飞入动画中的牌码，落地前不显示
  speech: { type: Object, default: null }, // 该玩家最近一条对局聊天
  hideHand: { type: Boolean, default: false }, // 本轮已结束，当前手牌已归入牌堆
  figureSize: { type: Number, default: 0 }, // 可选：覆盖角色小人尺寸（0 表示按朝向取默认值）
})

const hiddenSet = computed(() => new Set(props.hiddenCards || []))
const visibleNumbers = computed(() => (props.player.numbers || []).filter((n) => !hiddenSet.value.has(`N${n}`)))
const visibleModifiers = computed(() => (props.player.modifiers || []).filter((m) => !hiddenSet.value.has(m)))
const incomingNumbers = computed(() => (props.hiddenCards || []).filter((c) => String(c).startsWith('N')))
const incomingModifiers = computed(() => (props.hiddenCards || []).filter((c) => !String(c).startsWith('N')))
const isMe = computed(() => props.viewerIdx !== null && props.player.seat === props.viewerIdx)
const status = computed(() => statusInfo(props.player))
const showHand = computed(() => !props.hideHand)
const hasNumbers = computed(() => showHand.value && (visibleNumbers.value.length > 0 || incomingNumbers.value.length > 0))
const hasMods = computed(() => showHand.value && (
  visibleModifiers.value.length > 0 || incomingModifiers.value.length > 0 || !!props.player.second_chance
))
const figurePx = computed(() => props.figureSize || ({ top: 98, left: 104, right: 104, bottom: 128 }[props.orientation] || 98))
const latestPile = computed(() => props.piles[props.piles.length - 1] || null)

const detailPile = ref(null)
const roundTabs = ref(null)
function openPile(pile) {
  detailPile.value = pile
}

// 打开/切换轮次时，把当前选中的轮次标签滚动到可见区域中间
watch(detailPile, async (pile) => {
  if (!pile) return
  await nextTick()
  const wrap = roundTabs.value
  if (!wrap) return
  const active = wrap.querySelector('.pm-round-chip.active')
  if (!active) return
  const wrapRect = wrap.getBoundingClientRect()
  const actRect = active.getBoundingClientRect()
  const delta = (actRect.left - wrapRect.left) - (wrap.clientWidth - actRect.width) / 2
  wrap.scrollLeft = Math.max(0, wrap.scrollLeft + delta)
})
const detailNumbers = computed(() => detailPile.value?.numbers || [])
const detailModifiers = computed(() => detailPile.value?.modifiers || [])

function pilePreview(pile) {
  // 直接展示整摞牌（最多 8 张，实战一轮最多 7 张数字牌），不再只截 3 张显示 ×N
  const nums = pile.numbers || []
  return nums.length > 8 ? nums.slice(-8) : nums
}
function pileScale(pile) {
  return (pile.numbers || []).length
}
function pileStackStyle(pile) {
  return { '--pn': Math.max(pilePreview(pile).length - 1, 2) }
}
function pileTitle(pile) {
  const nums = (pile.numbers || []).join('、') || '无数字牌'
  const mods = (pile.modifiers || []).length
  return `第 ${pile.round_no} 轮：${nums}｜规则牌 ${mods} 张｜得分 ${pile.score}${pile.busted ? '（爆牌）' : ''}`
}

// 牌堆只排一行、超出时横向滚动：轮次再多也不会换行叠高把下面的玩家挡住
const pilesScroll = ref(null)
const canPrevPile = ref(false)
const canNextPile = ref(false)
const PILE_OVERFLOW_TOLERANCE = 6 // 负 margin 会让 scrollWidth 多出几个像素，忽略这点误差
let pilesObserver = null

function pilesOverflow(el) {
  return !!el && el.scrollWidth > el.clientWidth + PILE_OVERFLOW_TOLERANCE
}

function updatePileArrows() {
  const el = pilesScroll.value
  if (!el) {
    canPrevPile.value = false
    canNextPile.value = false
    return
  }
  const overflow = pilesOverflow(el)
  el.dataset.overflow = overflow ? '1' : '0'
  canPrevPile.value = overflow && el.scrollLeft > PILE_OVERFLOW_TOLERANCE
  canNextPile.value = overflow && el.scrollLeft + el.clientWidth < el.scrollWidth - PILE_OVERFLOW_TOLERANCE
}

// 默认滚到最右（最新一轮），旧轮次向左翻看
function scrollPilesToEnd() {
  const el = pilesScroll.value
  if (!el) return
  if (pilesOverflow(el)) el.scrollLeft = el.scrollWidth
  updatePileArrows()
}

function scrollPiles(dir) {
  const el = pilesScroll.value
  if (!el || !pilesOverflow(el)) return
  const step = Math.max(72, Math.round(el.clientWidth * 0.72))
  const max = el.scrollWidth - el.clientWidth
  el.scrollLeft = Math.min(max, Math.max(0, el.scrollLeft + dir * step))
  updatePileArrows()
}

// 鼠标滚轮在牌堆上滚动时转为横向翻看各轮牌堆（不滚动整页）
function onPilesWheel(e) {
  const el = pilesScroll.value
  if (!el || !pilesOverflow(el)) return
  if (Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return
  const before = el.scrollLeft
  el.scrollLeft += e.deltaY
  if (el.scrollLeft !== before && e.cancelable) e.preventDefault()
}

watch(
  () => props.piles.length,
  async (n, old) => {
    await nextTick()
    if (n > (old || 0)) scrollPilesToEnd()
    else updatePileArrows()
  }
)

onMounted(async () => {
  await nextTick()
  scrollPilesToEnd()
  window.addEventListener('resize', updatePileArrows)
  // 样式/字体加载或窗口变化导致牌堆首次溢出时，也自动对齐到最新一轮
  if (typeof ResizeObserver !== 'undefined') {
    const el = pilesScroll.value
    if (el) {
      pilesObserver = new ResizeObserver(() => {
        const overflow = pilesOverflow(el)
        if (overflow && el.dataset.overflow !== '1') el.scrollLeft = el.scrollWidth
        updatePileArrows()
      })
      pilesObserver.observe(el)
    }
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', updatePileArrows)
  if (pilesObserver) {
    pilesObserver.disconnect()
    pilesObserver = null
  }
})
</script>

<template>
  <section
    class="player-seat mj-seat"
    :data-seat="player.seat"
    :class="[
      `mj-${orientation}`,
      `tone-${status.tone}`,
      {
        'is-me': isMe,
        'is-current': player.is_current && player.active,
        'is-busted': player.status === 'busted',
        'is-frozen': player.frozen || player.status === 'frozen',
      },
    ]"
  >
    <!-- 头像位：麻将式玩家位显示角色小人 + 名牌 -->
    <div class="mj-id">
      <div class="mj-figure">
        <TableFigure v-if="fig" :fig="fig" :speech="speech" :size="figurePx" :show-name="false" />
        <span v-if="player.is_dealer" class="mj-dealer" title="本轮发牌员">庄</span>
        <span class="mj-status" :class="`stamp-${status.tone}`">
          <i v-if="player.is_current && player.active" class="live-dot"></i>{{ status.label }}
        </span>
      </div>
      <div class="mj-plate" :title="`本轮牌面得分：${player.round_score} 分`">
        <div class="mj-name-line">
          <b class="mj-name" :title="player.name">{{ player.name }}</b>
          <span v-if="isMe" class="mj-tag you">你</span>
          <span v-if="player.is_ai" class="mj-tag ai">AI</span>
        </div>
        <div class="mj-score-line">
          <span class="mj-total-label">总分</span>
          <b class="mj-total">{{ player.total }}</b>
          <span class="mj-round" :class="{ zero: !player.round_score, burst: player.status === 'busted' }">本轮 +{{ player.round_score }}</span>
        </div>
      </div>
    </div>

    <div class="mj-board">
      <!-- 轮次牌堆：每一轮结束获得的牌形成一摞（第 1 轮 1 摞、第 2 轮 2 摞） -->
      <div v-if="piles.length" class="mj-zones mj-zones-piles">
        <div class="mj-piles-wrap">
          <button
            v-if="canPrevPile"
            type="button"
            class="mj-piles-nav prev"
            aria-label="查看更早的轮次牌堆"
            title="更早的轮次"
            @click.stop="scrollPiles(-1)"
          >‹</button>
          <div
            ref="pilesScroll"
            class="mj-piles-scroll"
            :class="{ 'has-prev': canPrevPile, 'has-next': canNextPile }"
            @scroll.passive="updatePileArrows"
            @wheel="onPilesWheel"
          >
            <div class="mj-piles">
              <button
                v-for="pile in piles"
                :key="pile.round_no"
                type="button"
                class="mj-pile"
                :class="{ busted: pile.busted }"
                :title="`${pileTitle(pile)}（点击查看牌堆详情）`"
                @click.stop="openPile(pile)"
              >
                <div class="mj-pile-stack" :style="pileStackStyle(pile)">
                  <FlipCard
                    v-for="(n, i) in pilePreview(pile)"
                    :key="`${pile.round_no}-${i}`"
                    :card="`N${n}`"
                    size="var(--mj-pile-cw, 24px)"
                    class="mj-pile-card"
                    :style="{ '--pi': i, zIndex: i + 1 }"
                  />
                  <span v-if="pileScale(pile) > pilePreview(pile).length" class="mj-pile-more">×{{ pileScale(pile) }}</span>
                </div>
                <span class="mj-pile-label">第{{ pile.round_no }}轮</span>
              </button>
            </div>
          </div>
          <button
            v-if="canNextPile"
            type="button"
            class="mj-piles-nav next"
            aria-label="查看更晚的轮次牌堆"
            title="更晚的轮次"
            @click.stop="scrollPiles(1)"
          >›</button>
        </div>
        <!-- 竖屏手机：只保留一摞牌堆，点击后弹出可切换轮次的详情 -->
        <button
          v-if="latestPile"
          type="button"
          class="mj-pile-single"
          :title="`共 ${piles.length} 轮牌堆，点击查看每一轮`"
          @click.stop="openPile(latestPile)"
        >
          <div class="mj-pile-stack" :style="pileStackStyle(latestPile)">
            <FlipCard
              v-for="(n, i) in pilePreview(latestPile)"
              :key="`latest-${i}`"
              :card="`N${n}`"
              size="var(--mj-pile-cw, 23px)"
              class="mj-pile-card"
              :style="{ '--pi': i, zIndex: i + 1 }"
            />
            <span v-if="pileScale(latestPile) > pilePreview(latestPile).length" class="mj-pile-more">×{{ pileScale(latestPile) }}</span>
          </div>
          <span class="mj-pile-single-label">{{ piles.length }}轮</span>
        </button>
      </div>

      <!-- 当前手牌（数字牌）：上下家横放，左右家斜放 -->
      <div class="mj-zones mj-zones-hand">
        <div class="mj-hand-wrap seat-hand" :class="{ 'is-empty': !hasNumbers }">
          <TransitionGroup
            v-if="hasNumbers"
            name="card-in"
            tag="div"
            class="mj-hand nums-row"
          >
            <FlipCard
              v-for="(n, i) in visibleNumbers"
              :key="`n-${n}`"
              :card="`N${n}`"
              size="var(--mj-num-cw, 42px)"
              class="hand-card num-card mj-card"
              :style="{ '--i': i }"
            />
            <span
              v-for="code in incomingNumbers"
              :key="`land-n-${code}`"
              class="fly-land-marker num-marker"
              :data-card="code"
              aria-hidden="true"
            ></span>
          </TransitionGroup>
          <div v-else class="mj-hand-empty">
            <template v-if="player.status === 'busted'">
              <span class="empty-icon">💥</span><span>爆牌出局 · 本轮 0 分</span>
            </template>
            <template v-else-if="player.frozen || player.status === 'frozen'">
              <span class="empty-icon">❄</span><span>被冻结 · 下次行动跳过</span>
            </template>
            <template v-else>
              <span class="ghost-card" aria-hidden="true"></span>
              <span>{{ player.status === 'active' ? '等待起始牌…' : '本轮没有手牌' }}</span>
            </template>
          </div>
        </div>
      </div>

      <!-- 规则牌（修正牌）独立区域：放在该玩家自身视角的右侧 -->
      <div class="mj-zones mj-zones-mods" :class="{ 'has-mods': !hasMods }">
        <div v-if="hasMods" class="mj-mods-row mods-row">
          <FlipCard
            v-for="(m, i) in visibleModifiers"
            :key="`m-${m}`"
            :card="m"
            size="var(--mj-mod-cw, 30px)"
            class="hand-card mod-card mj-card"
            :style="{ '--i': i }"
          />
          <span
            v-for="code in incomingModifiers"
            :key="`land-m-${code}`"
            class="fly-land-marker mod-marker"
            :data-card="code"
            aria-hidden="true"
          ></span>
          <span v-if="player.second_chance" class="mj-sc-chip" title="第二次机会：可挡下一次重复数字，并锁定当前分数">🛡 护盾</span>
        </div>
        <span v-else class="mj-mods-empty" aria-hidden="true">—</span>
        <span class="mj-zone-tag">规则牌</span>
      </div>
    </div>

    <div v-if="isMe" class="mj-controls">
      <slot name="controls"></slot>
    </div>

    <!-- 牌堆详情：点击任意一轮牌堆，查看该轮所有数字牌与规则牌 -->
    <Teleport to="body">
      <div v-if="detailPile" class="pile-modal-mask" @click="detailPile = null">
        <div
          class="pile-modal"
          role="dialog"
          aria-modal="true"
          :aria-label="`第 ${detailPile.round_no} 轮牌堆详情`"
          @click.stop
        >
          <header class="pm-head">
            <div class="pm-title">
              <span class="pm-round">第 {{ detailPile.round_no }} 轮牌堆</span>
              <span class="pm-owner">{{ player.name }}</span>
            </div>
            <button class="pm-close" type="button" aria-label="关闭" @click="detailPile = null">×</button>
          </header>

          <div v-if="piles.length > 1" ref="roundTabs" class="pm-rounds" role="tablist" aria-label="选择要查看的轮次">
            <button
              v-for="p in piles"
              :key="p.round_no"
              type="button"
              role="tab"
              class="pm-round-chip"
              :class="{ active: detailPile.round_no === p.round_no, busted: p.busted }"
              :aria-selected="detailPile.round_no === p.round_no"
              @click="detailPile = p"
            >
              第{{ p.round_no }}轮<i v-if="p.busted" aria-hidden="true">💥</i>
            </button>
          </div>

          <div class="pm-body">
            <div class="pm-section">
              <span class="pm-label">数字牌 <b>{{ detailNumbers.length }}</b></span>
              <div v-if="detailNumbers.length" class="pm-cards">
                <FlipCard
                  v-for="(n, i) in detailNumbers"
                  :key="`dn-${i}`"
                  :card="`N${n}`"
                  size="52px"
                  class="pm-card"
                />
              </div>
              <span v-else class="pm-empty">本轮没有数字牌</span>
            </div>

            <div v-if="detailModifiers.length" class="pm-section">
              <span class="pm-label">规则牌 <b>{{ detailModifiers.length }}</b></span>
              <div class="pm-cards">
                <FlipCard
                  v-for="(m, i) in detailModifiers"
                  :key="`dm-${i}`"
                  :card="m"
                  size="40px"
                  class="pm-card"
                />
              </div>
            </div>
          </div>

          <footer class="pm-foot">
            <span class="pm-score-label">本轮得分</span>
            <b class="pm-score">+{{ detailPile.score }}</b>
            <span v-if="detailPile.busted" class="pm-busted">💥 爆牌</span>
          </footer>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.mj-seat {
  --mj-num-cw: 66px;
  --mj-mod-cw: 48px;
  --mj-pile-cw: 44px;
  position: relative;
  min-width: 0;
  color: var(--cream);
  transition: opacity 0.25s;
}

/* ---------------------------------------------------------------- 小人 + 名牌 */
.mj-id {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  flex-shrink: 0;
}

.mj-figure {
  position: relative;
  display: flex;
  justify-content: center;
  align-items: flex-end;
}

.mj-dealer {
  position: absolute;
  right: -8px;
  top: 0;
  z-index: 6;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 21px;
  height: 21px;
  border-radius: 50%;
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 1.5px solid #2a1530;
  color: #2a1530;
  font-size: 13px;
  font-weight: 800;
  line-height: 1;
  box-shadow: 0 2px 0 #a33a1e;
}

/* 状态牌钉在小人左上角，像麻将头像旁的标记 */
.mj-figure > .mj-status {
  position: absolute;
  left: -22px;
  top: -8px;
  z-index: 7;
  box-shadow: 0 3px 8px rgba(0, 0, 0, 0.38);
}

.mj-figure {
  padding-top: 4px;
}

.mj-plate {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 5px 14px 7px;
  border-radius: 14px;
  background: rgba(8, 12, 32, 0.82);
  border: 1px solid rgba(255, 255, 255, 0.14);
  box-shadow: 0 6px 14px rgba(0, 0, 0, 0.3);
  max-width: 240px;
  transition: border-color 0.25s, box-shadow 0.25s;
}

.mj-seat.is-current .mj-plate {
  border-color: rgba(255, 212, 71, 0.8);
  box-shadow: 0 0 0 2px rgba(255, 212, 71, 0.2), 0 0 22px rgba(255, 212, 71, 0.26);
}

.mj-name-line {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 4px;
  row-gap: 2px;
}

.mj-name {
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 16px;
  font-weight: 800;
  line-height: 1.25;
  color: var(--cream);
}

.mj-tag {
  padding: 0 7px;
  border-radius: 99px;
  font-size: 13px;
  font-weight: 800;
  line-height: 1.55;
}

.mj-tag.you {
  background: var(--gold);
  color: var(--ink);
}

.mj-tag.ai {
  background: rgba(69, 214, 255, 0.16);
  border: 1px solid rgba(69, 214, 255, 0.36);
  color: #9feaff;
  font-family: var(--font-display);
}

.mj-status {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 8px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 800;
  line-height: 1.45;
  letter-spacing: 0.02em;
  border: 1px solid transparent;
  white-space: nowrap;
}

.mj-status.stamp-active {
  background: var(--gold);
  color: var(--ink);
  border-color: #2a1530;
  box-shadow: 0 2px 0 #a33a1e;
}

.mj-status.stamp-idle {
  background: rgba(255, 255, 255, 0.06);
  color: var(--muted);
  border-color: rgba(255, 255, 255, 0.1);
}

.mj-status.stamp-stayed {
  background: rgba(255, 246, 228, 0.1);
  color: #f4e8cf;
  border-color: rgba(255, 246, 228, 0.26);
}

.mj-status.stamp-frozen {
  background: rgba(69, 214, 255, 0.16);
  color: #a6efff;
  border-color: rgba(69, 214, 255, 0.5);
}

.mj-status.stamp-busted {
  background: var(--coral);
  color: #fff;
  border-color: #7c1630;
}

.mj-status.stamp-shielded {
  background: rgba(53, 208, 127, 0.2);
  color: #a4f5c7;
  border-color: rgba(53, 208, 127, 0.5);
}

.mj-status.stamp-seven {
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  color: #2a1530;
  border-color: #2a1530;
  box-shadow: 0 2px 0 #a33a1e;
}

.live-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #2a1530;
  animation: mjPulse 1.1s ease-in-out infinite;
}

@keyframes mjPulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.35; }
}

.mj-score-line {
  display: flex;
  align-items: baseline;
  justify-content: center;
  flex-wrap: wrap;
  gap: 4px;
}

.mj-total-label {
  font-size: 13px;
  color: var(--muted-2);
  letter-spacing: 0.05em;
}

.mj-total {
  font-family: var(--font-heavy);
  font-size: 25px;
  font-weight: 400;
  line-height: 1;
  color: var(--cream);
}

.mj-round {
  padding: 2px 8px;
  border-radius: 99px;
  background: rgba(53, 208, 127, 0.14);
  border: 1px solid rgba(53, 208, 127, 0.32);
  color: #8df0ba;
  font-size: 13px;
  font-weight: 800;
  line-height: 1.45;
  white-space: nowrap;
}

.mj-round.zero {
  background: rgba(255, 255, 255, 0.06);
  border-color: rgba(255, 255, 255, 0.13);
  color: var(--muted);
}

.mj-round.burst {
  background: rgba(255, 77, 94, 0.16);
  border-color: rgba(255, 77, 94, 0.36);
  color: #ffb3ba;
}

/* ---------------------------------------------------------------- 桌面牌区 */
.mj-board {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  min-width: 0;
}

.mj-zones {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  min-width: 0;
}

.mj-zone-tag {
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: rgba(244, 232, 207, 0.78);
  white-space: nowrap;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.45);
}

/* 轮次牌堆：始终单行，轮次多时横向滚动，绝不换行叠高 */
.mj-piles-wrap {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  max-width: 100%;
  min-width: 0;
}

.mj-piles-scroll {
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  padding: 4px 0 1px;
  margin-top: -4px;
  scrollbar-width: none;
  -ms-overflow-style: none;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-x: contain;
}

.mj-piles-scroll::-webkit-scrollbar {
  display: none;
}

.mj-piles-scroll.has-prev {
  -webkit-mask-image: linear-gradient(90deg, transparent 0, #000 20px);
  mask-image: linear-gradient(90deg, transparent 0, #000 20px);
}

.mj-piles-scroll.has-next {
  -webkit-mask-image: linear-gradient(270deg, transparent 0, #000 20px);
  mask-image: linear-gradient(270deg, transparent 0, #000 20px);
}

.mj-piles-scroll.has-prev.has-next {
  -webkit-mask-image: linear-gradient(90deg, transparent 0, #000 20px, #000 calc(100% - 20px), transparent 100%);
  mask-image: linear-gradient(90deg, transparent 0, #000 20px, #000 calc(100% - 20px), transparent 100%);
}

.mj-piles {
  display: flex;
  align-items: flex-end;
  width: max-content;
  margin: 0 auto;
  gap: 8px;
}

.mj-left .mj-piles-wrap,
.mj-right .mj-piles-wrap,
.mj-bottom .mj-piles-wrap,
.mj-left .mj-piles-scroll,
.mj-right .mj-piles-scroll,
.mj-bottom .mj-piles-scroll {
  width: 100%;
}

.mj-piles-nav {
  position: absolute;
  top: 42%;
  z-index: 8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  padding: 0 0 2px;
  border-radius: 50%;
  border: 1px solid rgba(255, 212, 71, 0.55);
  background: rgba(8, 12, 32, 0.94);
  color: #ffe08a;
  font-size: 17px;
  font-weight: 800;
  line-height: 1;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.5);
  transition: background 0.2s, transform 0.2s;
}

.mj-piles-nav:hover {
  background: rgba(255, 212, 71, 0.22);
  transform: scale(1.08);
}

.mj-piles-nav.prev { left: -5px; }
.mj-piles-nav.next { right: -5px; }

.mj-pile {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 3px 4px;
  margin: -3px -4px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  transition: background 0.2s, transform 0.2s;
}

.mj-pile:hover {
  background: rgba(255, 212, 71, 0.1);
  transform: translateY(-2px);
}

.mj-pile:focus-visible {
  outline: 2px solid rgba(255, 212, 71, 0.75);
  outline-offset: 2px;
}

.mj-pile-stack {
  position: relative;
  width: calc(var(--mj-pile-cw, 40px) + var(--pn, 2) * 4px + 2px);
  height: calc(var(--mj-pile-cw, 40px) * 1.395 + var(--pn, 2) * 4px + 2px);
}

.mj-pile-card {
  position: absolute;
  left: calc(var(--pi, 0) * 4px);
  bottom: calc(var(--pi, 0) * 4px);
  filter: drop-shadow(0 4px 6px rgba(0, 0, 0, 0.4));
}

.mj-pile.busted .mj-pile-stack {
  opacity: 0.66;
}

.mj-pile-more {
  position: absolute;
  right: 0;
  bottom: -6px;
  z-index: 9;
  padding: 0 6px;
  border-radius: 99px;
  background: rgba(8, 12, 32, 0.94);
  border: 1px solid rgba(255, 212, 71, 0.55);
  color: #ffe9a8;
  font-size: 14px;
  font-weight: 800;
  line-height: 1.5;
}

/* 竖屏简版牌堆：桌面端隐藏，竖屏手机显示一摞 */
.mj-pile-single {
  display: none;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 2px;
  margin: -2px;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
  transition: transform 0.16s var(--ease-out);
}

.mj-pile-single:active {
  transform: scale(0.94);
}

.mj-pile-single .mj-pile-stack {
  width: calc(var(--mj-pile-cw, 23px) + var(--pn, 2) * 3px + 2px);
  height: calc(var(--mj-pile-cw, 23px) * 1.395 + var(--pn, 2) * 3px + 2px);
}

.mj-pile-single .mj-pile-card {
  position: absolute;
  left: calc(var(--pi, 0) * 3px);
  bottom: calc(var(--pi, 0) * 3px);
  filter: drop-shadow(0 3px 5px rgba(0, 0, 0, 0.4));
}

.mj-pile-single .mj-pile-more {
  right: 0;
  bottom: -4px;
  padding: 0 4px;
  font-size: 10px;
  line-height: 1.45;
}

.mj-pile-single-label {
  padding: 0 5px;
  border-radius: 99px;
  background: rgba(8, 12, 32, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.12);
  font-size: 9px;
  font-weight: 800;
  line-height: 1.5;
  color: #f7ecd6;
  white-space: nowrap;
}

.mj-pile-label {
  padding: 1px 8px;
  border-radius: 99px;
  background: rgba(8, 12, 32, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.1);
  font-size: 16px;
  font-weight: 800;
  line-height: 1.35;
  color: #f7ecd6;
  white-space: nowrap;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.5);
}

/* 手牌 */
.mj-hand-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 0;
}

.mj-hand {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: center;
  gap: 4px;
}

.mj-card {
  transition: transform 0.22s var(--ease-out), filter 0.22s;
}

.mj-hand-empty {
  display: flex;
  align-items: center;
  gap: 6px;
  min-height: 44px;
  color: var(--muted-2);
  font-size: 14px;
  white-space: nowrap;
}

.empty-icon {
  font-size: 18px;
  line-height: 1;
}

.ghost-card {
  display: inline-block;
  width: 24px;
  height: 34px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px dashed rgba(255, 255, 255, 0.18);
}

/* 飞牌落点占位 */
.mj-seat .num-marker {
  display: inline-block;
  flex-shrink: 0;
  width: var(--mj-num-cw, 42px);
  height: calc(var(--mj-num-cw, 42px) * 1.395);
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px dashed rgba(255, 212, 71, 0.25);
}

.mj-seat .mod-marker {
  display: inline-block;
  flex-shrink: 0;
  width: var(--mj-mod-cw, 30px);
  height: calc(var(--mj-mod-cw, 30px) * 1.395);
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px dashed rgba(255, 212, 71, 0.25);
}

/* 规则牌 */
.mj-mods-row {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 5px;
  max-width: 220px;
}

.mj-mods-empty {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 40px;
  height: 24px;
  padding: 0 9px;
  border-radius: 8px;
  border: 1px dashed rgba(255, 255, 255, 0.16);
  color: var(--muted-2);
  font-size: 12px;
}

.mj-sc-chip {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 1px 5px;
  border-radius: 7px;
  background: rgba(53, 208, 127, 0.16);
  border: 1px solid rgba(53, 208, 127, 0.45);
  color: #a4f5c7;
  font-size: 10px;
  font-weight: 800;
  line-height: 1.5;
  white-space: nowrap;
}

/* 入场动画 */
.card-in-enter-active {
  transition: transform 0.36s var(--ease-pop), opacity 0.26s ease;
  transition-delay: calc(var(--i, 0) * 35ms);
}

.card-in-enter-from {
  opacity: 0;
  transform: translateY(22px) scale(0.7) rotate(-5deg);
}

.card-in-leave-active {
  transition: transform 0.24s ease, opacity 0.2s ease;
  position: absolute;
  opacity: 0;
}

/* ---------------------------------------------------------------- 上方玩家：手牌横放 */
.mj-top {
  display: flex;
  flex-direction: row-reverse;
  align-items: center;
  justify-content: center;
  gap: 24px;
  width: 100%;
  --mj-num-cw: 72px;
  --mj-mod-cw: 50px;
  --mj-pile-cw: 44px;
}

/* 上方玩家的自身右侧 = 屏幕左侧：牌堆/规则牌放到手牌左边 */
.mj-top .mj-board {
  flex-direction: row-reverse;
  gap: 18px;
}

.mj-top .mj-zones-piles {
  max-width: min(46vw, 640px);
  min-width: 0;
}

.mj-top .mj-figure {
  padding-top: 0;
}

.mj-top .mj-plate {
  padding: 3px 12px 4px;
  gap: 1px;
}

.mj-top .mj-name {
  font-size: 15px;
}

.mj-top .mj-total {
  font-size: 22px;
}

/* ---------------------------------------------------------------- 左侧玩家：手牌斜放 */
.mj-left {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  grid-template-rows: minmax(0, auto) auto;
  grid-template-areas:
    'id hand'
    'id hand'
    'mods piles';
  align-items: center;
  justify-items: center;
  column-gap: 6px;
  row-gap: 6px;
  width: 100%;
  --mj-num-cw: 60px;
  --mj-mod-cw: 42px;
  --mj-pile-cw: 42px;
}

.mj-left .mj-board {
  display: contents;
}

.mj-left .mj-id { grid-area: id; }
.mj-left .mj-zones-hand { grid-area: hand; }
.mj-left .mj-zones-mods { grid-area: mods; }
.mj-left .mj-zones-piles { grid-area: piles; }

.mj-left .mj-hand-wrap {
  width: 232px;
  height: 194px;
  display: grid;
  place-items: center;
}

.mj-left .mj-hand {
  flex-wrap: nowrap;
  transform: rotate(48deg);
  transform-origin: center center;
  gap: 0;
}

.mj-left .mj-hand > * + * {
  margin-left: -14px;
}

.mj-left .mj-zones-piles,
.mj-right .mj-zones-piles {
  width: 100%;
  max-width: 100%;
  min-width: 0;
}

.mj-left .mj-piles,
.mj-right .mj-piles {
  gap: 6px;
}

/* ---------------------------------------------------------------- 右侧玩家：手牌斜放 */
.mj-right {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  grid-template-rows: minmax(0, auto) auto;
  grid-template-areas:
    'hand id'
    'hand id'
    'piles mods';
  align-items: center;
  justify-items: center;
  column-gap: 6px;
  row-gap: 6px;
  width: 100%;
  --mj-num-cw: 60px;
  --mj-mod-cw: 42px;
  --mj-pile-cw: 42px;
}

.mj-right .mj-board {
  display: contents;
}

.mj-right .mj-id { grid-area: id; }
.mj-right .mj-zones-hand { grid-area: hand; }
.mj-right .mj-zones-mods { grid-area: mods; }
.mj-right .mj-zones-piles { grid-area: piles; }

.mj-right .mj-hand-wrap {
  width: 232px;
  height: 194px;
  display: grid;
  place-items: center;
}

.mj-right .mj-hand {
  flex-wrap: nowrap;
  transform: rotate(-48deg);
  transform-origin: center center;
  gap: 0;
}

.mj-right .mj-hand > * + * {
  margin-left: -14px;
}


/* 两侧玩家手牌较少/空手时，旋转区域里的提示不旋转 */
.mj-left .mj-hand-empty,
.mj-right .mj-hand-empty {
  flex-direction: column;
  white-space: normal;
  text-align: center;
  max-width: 110px;
}

.mj-left .mj-plate,
.mj-right .mj-plate {
  max-width: 192px;
  padding: 4px 10px 5px;
}

.mj-left .mj-mods-row,
.mj-right .mj-mods-row {
  max-width: 240px;
}

.mj-left .mj-name,
.mj-right .mj-name {
  max-width: 128px;
  font-size: 15px;
}

.mj-left .mj-total,
.mj-right .mj-total {
  font-size: 23px;
}

/* ---------------------------------------------------------------- 下方玩家（本人） */
.mj-bottom {
  /* 固定槽位：左翼（角色+名牌、牌堆）与右翼（规则牌列）等宽，中列（手牌+操作面板）永远居中对齐中央牌桌 */
  --mj-id-col: 174px;
  --mj-piles-col: 176px;
  --mj-wing-gap: 14px;
  --mj-wing: calc(var(--mj-id-col) + var(--mj-piles-col) + var(--mj-wing-gap));
  display: grid;
  grid-template-columns: var(--mj-id-col) var(--mj-piles-col) minmax(0, 1fr) var(--mj-wing);
  grid-template-rows: auto auto;
  grid-template-areas:
    'id piles hand mods'
    'id piles controls mods';
  align-items: center;
  justify-items: center;
  column-gap: var(--mj-wing-gap);
  row-gap: 10px;
  width: 100%;
  max-width: 1580px;
  margin: 0 auto;
  --mj-num-cw: clamp(66px, 4.5vw, 80px);
  --mj-mod-cw: clamp(46px, 3.2vw, 56px);
  --mj-pile-cw: 46px;
}

.mj-bottom .mj-board {
  display: contents;
}

.mj-bottom.is-me .mj-id { grid-area: id; width: var(--mj-id-col); max-width: 100%; }
.mj-bottom .mj-zones-piles { grid-area: piles; }
.mj-bottom .mj-zones-hand { grid-area: hand; align-self: end; }
.mj-bottom .mj-zones-mods { grid-area: mods; justify-self: start; align-self: center; }
.mj-bottom .mj-controls {
  grid-area: controls;
  width: 100%;
  max-width: 780px;
  justify-self: center;
  align-self: start;
}

.mj-bottom .mj-figure {
  padding-top: 0;
}

.mj-bottom .mj-zones-piles {
  width: 100%;
  max-width: 100%;
}

.mj-bottom .mj-mods-row {
  flex-wrap: wrap;
  max-width: 240px;
}

.mj-bottom.is-me .mj-id .mj-plate {
  max-width: 100%;
}

/* ---------------------------------------------------------------- 响应式 */
@media (max-width: 1420px) {
  .mj-bottom {
    --mj-id-col: 150px;
    --mj-piles-col: 160px;
    --mj-wing-gap: 12px;
  }

  .mj-left,
  .mj-right {
    --mj-num-cw: 48px;
    --mj-mod-cw: 35px;
    --mj-pile-cw: 36px;
  }

  .mj-left .mj-hand-wrap,
  .mj-right .mj-hand-wrap {
    width: 204px;
    height: 174px;
  }

  .mj-left .mj-hand > * + *,
  .mj-right .mj-hand > * + * {
    margin-left: -12px;
  }

  .mj-top {
    --mj-num-cw: 60px;
    --mj-mod-cw: 43px;
    --mj-pile-cw: 38px;
  }
}

@media (max-width: 1160px) {
  .mj-bottom {
    --mj-id-col: 134px;
    --mj-piles-col: 146px;
    --mj-wing-gap: 10px;
  }

  .mj-left,
  .mj-right {
    --mj-num-cw: 40px;
    --mj-mod-cw: 29px;
    --mj-pile-cw: 30px;
  }

  .mj-left .mj-hand-wrap,
  .mj-right .mj-hand-wrap {
    width: 176px;
    height: 150px;
  }

  .mj-top {
    --mj-num-cw: 50px;
    --mj-mod-cw: 37px;
    --mj-pile-cw: 34px;
  }
}

@media (max-width: 760px) {
  .mj-figure {
    display: none;
  }

  .mj-seat .mj-id {
    gap: 0;
  }
}

/* 较矮窗口：仅收一点本人手牌，保证整桌一屏显示 */
@media (max-height: 780px) {
  .mj-bottom {
    --mj-num-cw: clamp(58px, 4.2vw, 70px);
    --mj-mod-cw: clamp(42px, 3vw, 48px);
    --mj-pile-cw: 40px;
  }
}

@media (max-height: 740px) {
  .mj-bottom {
    --mj-num-cw: 56px;
    --mj-mod-cw: 40px;
    --mj-pile-cw: 34px;
  }
}

/* 竖屏 / 窄屏窗口：左右玩家改为横向紧凑排列，手牌恢复水平（横屏手机走桌面网格，不适用） */
@media (max-width: 900px) and (orientation: portrait), (max-width: 900px) and (min-height: 561px) {
  .mj-left,
  .mj-right {
    display: flex;
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    width: 100%;
    --mj-num-cw: 34px;
    --mj-mod-cw: 24px;
    --mj-pile-cw: 20px;
  }

  .mj-left .mj-board,
  .mj-right .mj-board {
    display: flex;
    flex-direction: row;
    flex-wrap: wrap;
    flex: 1;
    gap: 8px;
  }

  .mj-left .mj-hand-wrap,
  .mj-right .mj-hand-wrap {
    width: auto;
    height: auto;
    display: flex;
  }

  .mj-left .mj-hand,
  .mj-right .mj-hand {
    transform: none;
    flex-wrap: wrap;
    gap: 4px;
  }

  .mj-left .mj-hand > * + *,
  .mj-right .mj-hand > * + * {
    margin-left: 0;
  }

  .mj-left .mj-hand-empty,
  .mj-right .mj-hand-empty {
    max-width: none;
    flex-direction: row;
  }

  .mj-top {
    flex-wrap: wrap;
    gap: 8px;
  }

  .mj-piles-nav {
    width: 18px;
    height: 18px;
    font-size: 14px;
  }

  .mj-top .mj-board {
    flex-wrap: wrap;
  }

  .mj-bottom {
    grid-template-columns: auto minmax(0, 1fr);
    grid-template-areas:
      'id piles'
      'hand hand'
      'mods mods'
      'controls controls';
    column-gap: 8px;
    --mj-num-cw: 40px;
    --mj-mod-cw: 27px;
  }

  .mj-bottom .mj-zones-mods {
    justify-self: center;
  }

  .mj-bottom .mj-controls {
    max-width: none;
  }
}

/* 横屏手机：压缩尺寸，隐藏立绘（名牌保留），尽量一屏展示 */
@media (max-width: 1000px) and (orientation: landscape) and (max-height: 560px) {
  .mj-figure {
    display: none;
  }

  .mj-top {
    gap: 6px;
    --mj-num-cw: 24px;
    --mj-mod-cw: 17px;
    --mj-pile-cw: 14px;
  }

  .mj-top .mj-board {
    gap: 8px;
  }

  .mj-left,
  .mj-right {
    column-gap: 2px;
    row-gap: 3px;
    --mj-num-cw: 16px;
    --mj-mod-cw: 12px;
    --mj-pile-cw: 11px;
  }

  .mj-left .mj-hand-wrap,
  .mj-right .mj-hand-wrap {
    width: 108px;
    height: 102px;
  }

  .mj-left .mj-hand > * + *,
  .mj-right .mj-hand > * + * {
    margin-left: -4px;
  }

  .mj-pile-label {
    font-size: 10px;
    padding: 0 4px;
  }

  .mj-pile-more {
    font-size: 10px;
    padding: 0 3px;
  }

  .mj-zone-tag {
    font-size: 9px;
  }

  .mj-left .mj-hand {
    transform: rotate(48deg);
    gap: 2px;
  }

  .mj-right .mj-hand {
    transform: rotate(-48deg);
    gap: 2px;
  }

  .mj-left .mj-piles,
  .mj-right .mj-piles,
  .mj-top .mj-piles {
    gap: 5px;
  }

  .mj-piles-nav {
    width: 16px;
    height: 16px;
    font-size: 12px;
    border-width: 1px;
  }

  .mj-plate {
    padding: 1px 6px 2px;
    border-radius: 9px;
  }

  .mj-name {
    font-size: 10px;
    max-width: 82px;
  }

  .mj-total {
    font-size: 14px;
  }

  .mj-total-label,
  .mj-status,
  .mj-round,
  .mj-zone-tag,
  .mj-pile-label,
  .mj-hand-empty {
    font-size: 8px;
  }

  .mj-zones {
    gap: 2px;
  }

  .mj-mods-row {
    gap: 2px;
    max-width: 110px;
  }

  .mj-sc-chip {
    font-size: 8px;
    padding: 0 3px;
  }

  .mj-bottom {
    column-gap: 6px;
    row-gap: 2px;
    --mj-id-col: 96px;
    --mj-piles-col: 108px;
    --mj-wing-gap: 6px;
    --mj-num-cw: 26px;
    --mj-mod-cw: 18px;
    --mj-pile-cw: 13px;
  }

  .mj-bottom .mj-controls {
    max-width: 520px;
  }

  .mj-empty,
  .mj-mods-empty {
    height: 16px;
    min-width: 24px;
    font-size: 8px;
  }
}

/* 大屏（1760 以上）：整体再放大一档，充分利用宽屏空间 */
@media (min-width: 1760px) {
  .mj-left,
  .mj-right {
    --mj-num-cw: 76px;
    --mj-mod-cw: 54px;
    --mj-pile-cw: 52px;
  }

  .mj-left .mj-hand-wrap,
  .mj-right .mj-hand-wrap {
    width: 300px;
    height: 252px;
  }

  .mj-left .mj-hand > * + *,
  .mj-right .mj-hand > * + * {
    margin-left: -18px;
  }

  .mj-left .mj-piles,
  .mj-right .mj-piles {
    max-width: 286px;
  }

  .mj-top {
    --mj-num-cw: 88px;
    --mj-mod-cw: 62px;
    --mj-pile-cw: 56px;
  }

  .mj-bottom {
    max-width: 1820px;
    --mj-id-col: 196px;
    --mj-piles-col: 256px;
    --mj-wing-gap: 20px;
    --mj-num-cw: clamp(84px, 4.8vw, 98px);
    --mj-mod-cw: 64px;
    --mj-pile-cw: 56px;
  }

  .mj-bottom .mj-controls {
    max-width: 880px;
  }

  .mj-bottom .mj-mods-row {
    max-width: 280px;
  }

  .mj-pile-label {
    font-size: 18px;
    padding: 2px 10px;
  }

  .mj-pile-more {
    font-size: 16px;
  }

  .mj-zone-tag {
    font-size: 15px;
  }

  .mj-name {
    font-size: 18px;
    max-width: 170px;
  }

  .mj-total {
    font-size: 28px;
  }

  .mj-round,
  .mj-total-label {
    font-size: 15px;
  }
}

/* ---------------------------------------------------------------- 牌堆详情弹窗 */
.pile-modal-mask {
  position: fixed;
  inset: 0;
  z-index: 220;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(4, 7, 20, 0.68);
  backdrop-filter: blur(4px);
  animation: pmFadeIn 0.18s ease both;
}

.pile-modal {
  width: min(100%, 520px);
  max-height: min(88vh, 640px);
  overflow: auto;
  padding: 18px 20px 16px;
  border-radius: 22px;
  background: linear-gradient(170deg, rgba(30, 42, 96, 0.98) 0%, rgba(13, 19, 48, 0.99) 100%);
  border: 1.5px solid rgba(255, 212, 71, 0.35);
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  color: var(--cream);
  animation: pmPop 0.22s var(--ease-pop, cubic-bezier(0.2, 1.3, 0.4, 1)) both;
}

@keyframes pmFadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes pmPop {
  from { opacity: 0; transform: translateY(14px) scale(0.94); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}

.pm-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.pm-title {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}

.pm-round {
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 800;
  color: #ffe08a;
  letter-spacing: 0.02em;
}

.pm-owner {
  font-size: 13px;
  font-weight: 700;
  color: var(--muted);
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pm-close {
  flex-shrink: 0;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.18);
  background: rgba(255, 255, 255, 0.07);
  color: var(--cream);
  font-size: 22px;
  line-height: 1;
  cursor: pointer;
  transition: background 0.2s, border-color 0.2s;
}

.pm-close:hover {
  background: rgba(255, 255, 255, 0.15);
  border-color: rgba(255, 212, 71, 0.55);
}

.pm-rounds {
  display: flex;
  gap: 6px;
  margin-top: 12px;
  padding-bottom: 2px;
  overflow-x: auto;
  scrollbar-width: none;
  -webkit-overflow-scrolling: touch;
}

.pm-rounds::-webkit-scrollbar {
  display: none;
}

.pm-round-chip {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 4px 11px;
  border-radius: 99px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.05);
  color: var(--muted);
  font-size: 13px;
  font-weight: 800;
  line-height: 1.3;
  cursor: pointer;
  transition: background 0.2s, color 0.2s, border-color 0.2s;
  -webkit-tap-highlight-color: transparent;
}

.pm-round-chip i {
  font-style: normal;
  font-size: 11px;
}

.pm-round-chip.active {
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border-color: #2a1530;
  color: #2a1530;
  box-shadow: 0 2px 0 #a33a1e;
}

.pm-round-chip.busted:not(.active) {
  border-color: rgba(255, 77, 94, 0.4);
  color: #ffb3ba;
}

.pm-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin-top: 14px;
}

.pm-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pm-label {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--muted-2);
}

.pm-label b {
  color: #ffe08a;
  font-size: 13px;
}

.pm-cards {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pm-card {
  filter: drop-shadow(0 5px 8px rgba(0, 0, 0, 0.3));
}

.pm-empty {
  font-size: 13px;
  color: var(--muted-2);
}

.pm-foot {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.pm-score-label {
  font-size: 12px;
  color: var(--muted-2);
}

.pm-score {
  font-family: var(--font-heavy);
  font-size: 28px;
  font-weight: 400;
  line-height: 1;
  color: #8df0ba;
}

.pm-busted {
  margin-left: auto;
  padding: 2px 9px;
  border-radius: 99px;
  background: rgba(255, 77, 94, 0.18);
  border: 1px solid rgba(255, 77, 94, 0.45);
  color: #ffb3ba;
  font-size: 12px;
  font-weight: 800;
}

/* ================================================================
   竖屏手机 / 竖屏平板：卡片式玩家座位
   每名玩家一张横向卡片：小人+名牌 | 紧凑牌堆 | 手牌 | 规则牌
   ================================================================ */
@media (max-width: 900px) and (orientation: portrait) {
  .mj-seat.mj-seat {
    display: grid;
    grid-template-columns: 80px 40px minmax(0, 1fr) 48px;
    grid-template-rows: auto;
    grid-template-areas: 'id piles hand mods';
    align-items: center;
    justify-items: stretch;
    column-gap: 5px;
    row-gap: 0;
    width: 100%;
    max-width: none;
    margin: 0;
    padding: 5px 6px 5px 4px;
    border-radius: 15px;
    background: linear-gradient(180deg, rgba(37, 45, 92, 0.92), rgba(17, 23, 54, 0.95));
    border: 1.5px solid rgba(255, 255, 255, 0.12);
    box-shadow: 0 5px 14px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.06);
    --mj-num-cw: clamp(27px, 8.2vw, 36px);
    --mj-mod-cw: 21px;
    --mj-pile-cw: 25px;
  }

  .mj-seat.mj-seat.is-current {
    border-color: rgba(255, 212, 71, 0.72);
    box-shadow: 0 0 0 1px rgba(255, 212, 71, 0.22), 0 8px 18px rgba(0, 0, 0, 0.32);
  }

  .mj-seat .mj-board,
  .mj-left .mj-board,
  .mj-right .mj-board {
    display: contents;
  }

  /* 小人 + 名牌：竖向头像位 */
  .mj-seat .mj-id,
  .mj-top .mj-id,
  .mj-left .mj-id,
  .mj-right .mj-id,
  .mj-bottom.is-me .mj-id {
    grid-area: id;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0;
    width: auto;
    max-width: 100%;
    min-width: 0;
    align-self: center;
  }

  .mj-seat .mj-figure,
  .mj-top .mj-figure,
  .mj-bottom .mj-figure {
    display: flex;
    justify-content: center;
    padding-top: 0;
    position: relative;
  }

  .mj-seat .mj-figure :deep(.char-figure) {
    --fig-h: 44px !important;
    filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.42));
  }

  .mj-seat.mj-bottom .mj-figure :deep(.char-figure) {
    --fig-h: 50px !important;
  }

  /* 小人缩小后隐藏护盾上的大字标签，用规则牌区域的“护盾”小标签表达 */
  .mj-seat .mj-figure :deep(.shield-tag) {
    display: none;
  }

  .mj-seat .mj-figure > .mj-status {
    left: -18px;
    top: -6px;
    padding: 1px 5px;
    border-radius: 6px;
    font-size: 9px;
    line-height: 1.35;
    gap: 2px;
    box-shadow: 0 2px 5px rgba(0, 0, 0, 0.35);
  }

  .mj-seat .live-dot {
    width: 4px;
    height: 4px;
  }

  .mj-seat .mj-dealer {
    right: -5px;
    top: -2px;
    width: 15px;
    height: 15px;
    font-size: 10px;
    border-width: 1px;
    box-shadow: 0 1px 0 #a33a1e;
  }

  .mj-seat .mj-plate,
  .mj-top .mj-plate,
  .mj-left .mj-plate,
  .mj-right .mj-plate,
  .mj-bottom.is-me .mj-id .mj-plate {
    width: 100%;
    max-width: 100%;
    padding: 0;
    gap: 1px;
    border: 0;
    border-radius: 0;
    background: transparent;
    box-shadow: none;
  }

  .mj-seat.is-current .mj-plate {
    border-color: transparent;
    box-shadow: none;
  }

  .mj-seat .mj-name-line {
    flex-wrap: nowrap;
    gap: 2px;
    row-gap: 0;
    max-width: 100%;
  }

  .mj-seat .mj-name,
  .mj-top .mj-name,
  .mj-left .mj-name,
  .mj-right .mj-name {
    max-width: 58px;
    font-size: 11px;
    line-height: 1.2;
  }

  .mj-seat .mj-tag {
    padding: 0 4px;
    font-size: 8px;
    line-height: 1.45;
  }

  .mj-seat .mj-score-line {
    flex-wrap: wrap;
    justify-content: center;
    gap: 0 3px;
  }

  .mj-seat .mj-total-label {
    font-size: 8px;
    letter-spacing: 0;
  }

  .mj-seat .mj-total,
  .mj-top .mj-total,
  .mj-left .mj-total,
  .mj-right .mj-total {
    font-size: 13px;
    line-height: 1.05;
  }

  .mj-seat .mj-round {
    padding: 0 4px;
    font-size: 8px;
    line-height: 1.45;
  }

  /* 手牌：横排不旋转，牌多时轻微叠压 */
  .mj-seat .mj-zones-hand,
  .mj-left .mj-zones-hand,
  .mj-right .mj-zones-hand {
    grid-area: hand;
    align-self: center;
    justify-self: center;
    width: 100%;
    max-width: 100%;
    min-width: 0;
  }

  .mj-seat .mj-hand-wrap,
  .mj-left .mj-hand-wrap,
  .mj-right .mj-hand-wrap {
    display: flex;
    width: 100%;
    height: auto;
    justify-content: center;
  }

  .mj-seat .mj-hand {
    flex-wrap: nowrap;
    justify-content: center;
    gap: 0;
    transform: none;
    max-width: 100%;
  }

  .mj-seat .mj-hand > * + *,
  .mj-left .mj-hand > * + *,
  .mj-right .mj-hand > * + * {
    margin-left: -8px;
  }

  .mj-seat .mj-hand-empty,
  .mj-left .mj-hand-empty,
  .mj-right .mj-hand-empty {
    flex-direction: column;
    gap: 1px;
    min-height: 38px;
    max-width: 100%;
    white-space: normal;
    text-align: center;
    font-size: 10px;
    line-height: 1.25;
  }

  .mj-seat .empty-icon {
    font-size: 14px;
  }

  .mj-seat .ghost-card {
    width: 16px;
    height: 22px;
    border-radius: 4px;
  }

  /* 规则牌：右侧虚线框 */
  .mj-seat .mj-zones-mods,
  .mj-left .mj-zones-mods,
  .mj-right .mj-zones-mods,
  .mj-bottom .mj-zones-mods {
    grid-area: mods;
    justify-self: stretch;
    align-self: center;
    justify-content: center;
    gap: 2px;
    width: 100%;
    min-height: 52px;
    padding: 3px 2px;
    border: 1.5px dashed rgba(255, 255, 255, 0.22);
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.035);
  }

  .mj-seat.is-current .mj-zones-mods {
    border-color: rgba(255, 212, 71, 0.42);
  }

  .mj-seat .mj-mods-row,
  .mj-left .mj-mods-row,
  .mj-right .mj-mods-row,
  .mj-bottom .mj-mods-row {
    flex-wrap: nowrap;
    justify-content: center;
    align-items: center;
    gap: 0;
    max-width: 100%;
  }

  /* 多张规则牌轻微叠压成一小把，避免撑高卡片 */
  .mj-seat .mj-mods-row > .flip-card + .flip-card {
    margin-left: -10px;
  }

  .mj-seat .mj-mods-empty {
    display: none;
  }

  .mj-seat .mj-zone-tag {
    font-size: 9px;
    letter-spacing: 0;
  }

  /* 护盾状态由小人身上的蓝色保护罩表达，竖屏卡片里不再额外占一行 */
  .mj-seat .mj-sc-chip {
    display: none;
  }

  /* 轮次牌堆：竖屏只保留一摞，点击查看各轮详情 */
  .mj-seat .mj-zones-piles,
  .mj-left .mj-zones-piles,
  .mj-right .mj-zones-piles,
  .mj-bottom .mj-zones-piles {
    grid-area: piles;
    justify-self: center;
    align-self: center;
    width: 100%;
    max-width: 100%;
    min-width: 0;
  }

  .mj-seat .mj-piles-wrap {
    display: none;
  }

  .mj-seat .mj-pile-single {
    display: flex;
  }

  /* 本人座位：卡片第一行 + 操作面板第二行 */
  .mj-seat.mj-bottom.is-me {
    grid-template-columns: 80px 40px minmax(0, 1fr) 48px;
    grid-template-rows: auto auto;
    grid-template-areas:
      'id piles hand mods'
      'controls controls controls controls';
    row-gap: 6px;
    column-gap: 5px;
  }

  .mj-bottom.is-me .mj-controls {
    grid-area: controls;
    justify-self: stretch;
    width: 100%;
    max-width: none;
  }

  /* 对家座位（复用底部样式类）在竖屏也按单行卡片展示 */
  .mj-seat.mj-duel {
    grid-template-columns: 80px 40px minmax(0, 1fr) 48px;
    grid-template-rows: auto;
    grid-template-areas: 'id piles hand mods';
    column-gap: 5px;
    row-gap: 0;
  }

  .mj-seat.mj-duel .mj-id,
  .mj-seat.mj-duel .mj-id .mj-plate {
    width: auto;
    max-width: 100%;
  }

  /* 聊天气泡缩小，避免遮挡相邻卡片 */
  .mj-seat :deep(.cf-speech) {
    max-width: 150px;
  }

  .mj-seat :deep(.cf-speech .chat-bubble) {
    padding: 4px 7px;
    font-size: 11px;
    line-height: 1.35;
  }

  .mj-seat :deep(.cfs-name) {
    font-size: 10px;
    padding: 1px 6px;
  }
}

/* 超窄竖屏（360 及以下）进一步压缩列宽 */
@media (max-width: 370px) and (orientation: portrait) {
  .mj-seat.mj-seat,
  .mj-seat.mj-bottom.is-me,
  .mj-seat.mj-duel {
    grid-template-columns: 70px 32px minmax(0, 1fr) 44px;
    column-gap: 4px;
    padding: 4px 5px 4px 3px;
    --mj-num-cw: clamp(25px, 7.8vw, 30px);
    --mj-pile-cw: 21px;
  }

  .mj-seat .mj-hand > * + *,
  .mj-left .mj-hand > * + *,
  .mj-right .mj-hand > * + * {
    margin-left: -8px;
  }

  .mj-seat .mj-name,
  .mj-top .mj-name,
  .mj-left .mj-name,
  .mj-right .mj-name {
    max-width: 52px;
    font-size: 10px;
  }

  .mj-seat .mj-tag {
    padding: 0 3px;
    font-size: 7px;
  }
}

</style>
