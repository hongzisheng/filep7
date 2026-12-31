<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import FlipCard from './FlipCard.vue'
import MobilePlayerCard from './MobilePlayerCard.vue'

const props = defineProps({
  state: { type: Object, required: true },
  myIdx: { type: Number, required: true },
  pilesBySeat: { type: Object, default: () => ({}) },
  figures: { type: Array, default: () => [] },
  hiddenBySeat: { type: Object, default: () => ({}) },
  speechesBySeat: { type: Object, default: () => ({}) },
  roundJustEnded: { type: Boolean, default: false },
  isMyTurn: { type: Boolean, default: false },
  canHit: { type: Boolean, default: false },
  canStay: { type: Boolean, default: false },
  calcActive: { type: Boolean, default: false },
  riskPct: { type: Number, default: 0 },
  riskLevel: { type: String, default: 'low' },
  riskLabelText: { type: String, default: '下一张爆牌风险' },
  timerEnabled: { type: Boolean, default: false },
  isMyCountdown: { type: Boolean, default: false },
  waitingCountdown: { type: Boolean, default: false },
  waitingCountdownName: { type: String, default: '' },
  turnSecondsLeft: { type: Number, default: 0 },
  timerProgress: { type: Number, default: 0 },
  myAutoControlled: { type: Boolean, default: false },
  autoStreak: { type: Number, default: 0 },
  autoForfeited: { type: Boolean, default: false },
  autoStreakLimit: { type: Number, default: 3 },
  myStatusHint: { type: String, default: '' },
  turnStatusText: { type: String, default: '' },
  feed: { type: String, default: '' },
  dealerName: { type: String, default: '' },
})

const emit = defineEmits(['hit', 'stay', 'resume-auto', 'open-discard', 'go-bag'])

const FRAMES = ['teal', 'gold', 'violet']
const SELF_EMPTY_SLOTS = 6

const rootEl = ref(null)
const deckEl = ref(null)

// 手牌过多时保持单行：动态压缩牌间距（可重叠），保证每张牌左上角的数字仍可见
const GAP_ITEM_SELECTOR = '.hand-card, .fly-land-marker, .m-empty-slot'
const MIN_VISIBLE_RATIO = 0.36 // 叠放时至少露出牌宽的 36%（左上角数字区域）

function layoutGapRow(el) {
  if (!el || !el.isConnected) return
  const items = Array.from(el.children).filter((c) => c.matches?.(GAP_ITEM_SELECTOR))
  const n = items.length
  const cwVar = el.dataset.gapCw || '--m-hand-cw'
  el.style.removeProperty('--ov-gap')
  el.style.removeProperty(cwVar)
  if (n <= 1) return
  const baseGapRaw = parseFloat(getComputedStyle(el).getPropertyValue('--ov-base'))
  const baseGap = Number.isFinite(baseGapRaw) ? baseGapRaw : 0
  const cw = items[0].getBoundingClientRect().width
  const avail = Math.max(0, el.getBoundingClientRect().width - 0.5)
  if (!cw || !avail) return
  const natural = n * cw + (n - 1) * baseGap
  let gap = baseGap
  if (natural > avail) {
    gap = (avail - n * cw) / (n - 1)
    const minGap = cw * MIN_VISIBLE_RATIO - cw
    if (gap < minGap) {
      // 压到最小可见宽度仍放不下：整行等比缩小牌宽，保证每张牌左上角数字仍可读
      const nextCw = avail / (1 + (n - 1) * MIN_VISIBLE_RATIO)
      el.style.setProperty(cwVar, `${nextCw.toFixed(2)}px`)
      gap = nextCw * MIN_VISIBLE_RATIO - nextCw
    }
  }
  el.style.setProperty('--ov-gap', `${gap.toFixed(2)}px`)
}

function layoutAllGapRows() {
  const root = rootEl.value
  if (!root) return
  root.querySelectorAll('[data-gap-row]').forEach((el) => layoutGapRow(el))
}

let gapRaf = 0
function scheduleGapLayout() {
  if (typeof window === 'undefined') return
  if (gapRaf) cancelAnimationFrame(gapRaf)
  gapRaf = requestAnimationFrame(() => {
    gapRaf = 0
    layoutAllGapRows()
  })
}

const players = computed(() => props.state.players || [])
const playerCount = computed(() => players.value.length)
const me = computed(() => players.value[props.myIdx] || players.value[0] || {})
const opponents = computed(() => {
  const n = players.value.length
  const list = []
  for (let k = 1; k < n; k += 1) {
    const p = players.value[(props.myIdx + k) % n]
    if (p) list.push(p)
  }
  return list
})

const figBySeat = computed(() => {
  const map = {}
  for (const f of props.figures || []) {
    if (f?.player) map[f.player.seat] = f
  }
  return map
})
function figFor(p) { return figBySeat.value[p?.seat] || null }
function speechFor(p) { return props.speechesBySeat?.[p?.seat] || null }
function hiddenFor(p) { return props.hiddenBySeat?.[p?.seat] || [] }
function pilesFor(p) { return props.pilesBySeat?.[p?.seat] || [] }
function frameFor(i) { return FRAMES[i % FRAMES.length] }

const oppFigSize = computed(() => (playerCount.value >= 4 ? 122 : playerCount.value === 3 ? 142 : 156))
const meFigSize = computed(() => (playerCount.value >= 4 ? 134 : 146))

const myPiles = computed(() => pilesFor(me.value))

function visibleNumbersFor(p) {
  const hid = new Set(hiddenFor(p))
  return (p.numbers || []).filter((n) => !hid.has(`N${n}`))
}
function incomingNumbersFor(p) {
  return hiddenFor(p).filter((c) => String(c).startsWith('N'))
}
function visibleModsFor(p) {
  const hid = new Set(hiddenFor(p))
  return (p.modifiers || []).filter((m) => !hid.has(m))
}
function incomingModsFor(p) {
  return hiddenFor(p).filter((c) => !String(c).startsWith('N'))
}

const selfNums = computed(() => (props.roundJustEnded ? [] : visibleNumbersFor(me.value)))
const selfIncomingNums = computed(() => (props.roundJustEnded ? [] : incomingNumbersFor(me.value)))
const selfMods = computed(() => (props.roundJustEnded ? [] : visibleModsFor(me.value)))
const selfIncomingMods = computed(() => (props.roundJustEnded ? [] : incomingModsFor(me.value)))
const selfHasMods = computed(() => selfMods.value.length > 0 || selfIncomingMods.value.length > 0 || !!me.value?.second_chance)
const emptyHandSlots = computed(() => {
  if (props.roundJustEnded) return 0
  return Math.max(0, SELF_EMPTY_SLOTS - selfNums.value.length - selfIncomingNums.value.length)
})

// 手牌数量变化（抽牌/飞牌/新一轮）后重新计算手牌行间距
const handSignature = computed(() => {
  const parts = [selfNums.value.length, selfIncomingNums.value.length, props.roundJustEnded ? 1 : 0]
  for (const op of opponents.value) {
    parts.push(visibleNumbersFor(op).length, incomingNumbersFor(op).length)
  }
  return parts.join('-')
})

let gapRo = null
onMounted(() => {
  nextTick(scheduleGapLayout)
  if (typeof ResizeObserver !== 'undefined' && rootEl.value) {
    gapRo = new ResizeObserver(() => scheduleGapLayout())
    gapRo.observe(rootEl.value)
  }
  window.addEventListener('resize', scheduleGapLayout)
  document.fonts?.ready?.then?.(() => scheduleGapLayout())
})
onBeforeUnmount(() => {
  if (gapRaf) cancelAnimationFrame(gapRaf)
  gapRo?.disconnect()
  gapRo = null
  window.removeEventListener('resize', scheduleGapLayout)
})
watch(handSignature, async () => {
  await nextTick()
  scheduleGapLayout()
})

const discardTotals = computed(() => {
  const numbers = []
  const modifiers = []
  const actions = []
  for (const r of props.state.discard_rounds || []) {
    numbers.push(...(r.numbers || []))
    modifiers.push(...(r.modifiers || []))
    actions.push(...(r.actions || []))
  }
  return {
    numbers,
    modifiers,
    actions,
    topNumber: numbers.length ? numbers[numbers.length - 1] : null,
    topModifier: modifiers.length ? modifiers[modifiers.length - 1] : null,
    total: numbers.length + modifiers.length + actions.length,
  }
})

function openDiscard() {
  emit('open-discard')
}

// 牌堆详情：每位玩家只保留一摞入口（最新一轮），弹窗内可切换查看所有轮次
const detail = ref(null)
const roundTabs = ref(null)
function openPile(player, piles) {
  if (!piles?.length) return
  detail.value = { owner: player.name, piles, pile: piles[piles.length - 1] }
}
watch(
  () => detail.value?.pile,
  async (pile) => {
    if (!pile) return
    await nextTick()
    const wrap = roundTabs.value
    if (!wrap) return
    const active = wrap.querySelector('.m-pm-chip.active')
    if (!active) return
    const wrapRect = wrap.getBoundingClientRect()
    const actRect = active.getBoundingClientRect()
    const delta = (actRect.left - wrapRect.left) - (wrap.clientWidth - actRect.width) / 2
    wrap.scrollLeft = Math.max(0, wrap.scrollLeft + delta)
  },
)
const detailNumbers = computed(() => detail.value?.pile?.numbers || [])
const detailModifiers = computed(() => detail.value?.pile?.modifiers || [])
const roundLabel = computed(() => String(props.state.round_no || 1).padStart(2, '0'))
</script>

<template>
  <div ref="rootEl" class="mobile-table" :class="[`m-players-${playerCount}`, { 'is-my-turn': isMyTurn }]">
    <div class="m-round-chip">
      <span>第 <b>{{ state.round_no }}</b> 轮</span>
      <i aria-hidden="true"></i>
      <span>牌堆 <b>{{ state.deck_count }}</b></span>
    </div>

    <!-- 对手：人物卡 + 手牌/规则牌托盘 -->
    <div class="m-opps">
      <section v-for="(op, idx) in opponents" :key="op.seat" class="player-seat m-opp" :data-seat="op.seat">
        <MobilePlayerCard
          variant="opp"
          :player="op"
          :fig="figFor(op)"
          :speech="speechFor(op)"
          :frame="frameFor(idx)"
          :fig-size="oppFigSize"
          :pile-count="pilesFor(op).length"
          @open-pile="openPile(op, pilesFor(op))"
        />

        <div class="m-tray">
          <div
            class="m-tray-hand"
            :class="{ 'is-empty': !roundJustEnded && !visibleNumbersFor(op).length && !incomingNumbersFor(op).length }"
          >
            <div v-if="!roundJustEnded" class="m-mini-cards nums-row seat-hand" data-gap-row data-gap-cw="--m-mini-cw">
              <FlipCard
                v-for="(n, i) in visibleNumbersFor(op)"
                :key="`on-${op.seat}-${n}-${i}`"
                :card="`N${n}`"
                size="var(--m-mini-cw, 24px)"
                class="hand-card num-card m-mini-card"
              />
              <span
                v-for="code in incomingNumbersFor(op)"
                :key="`onm-${op.seat}-${code}`"
                class="fly-land-marker num-marker m-mini-mark"
                :data-card="code"
                aria-hidden="true"
              ></span>
            </div>
            <span v-else class="m-tray-note">本轮结束</span>
          </div>

          <div class="m-tray-mods" :class="{ 'has-cards': !roundJustEnded && (visibleModsFor(op).length || incomingModsFor(op).length) }">
            <div v-if="!roundJustEnded && (visibleModsFor(op).length || incomingModsFor(op).length)" class="m-mini-mods mods-row">
              <FlipCard
                v-for="(m, i) in visibleModsFor(op)"
                :key="`om-${op.seat}-${m}-${i}`"
                :card="m"
                size="var(--m-mini-mod-cw, 22px)"
                class="hand-card mod-card m-mini-mod"
              />
              <span
                v-for="code in incomingModsFor(op)"
                :key="`omm-${op.seat}-${code}`"
                class="fly-land-marker mod-marker m-mini-mark"
                :data-card="code"
                aria-hidden="true"
              ></span>
            </div>
            <span v-else class="m-tray-tag">规则牌</span>
          </div>
        </div>
      </section>
    </div>

    <!-- 中央牌桌：牌堆 + 弃牌区三类牌堆 -->
    <div class="m-table">
      <div class="m-felt">
        <span class="m-round-plaque">ROUND {{ roundLabel }}</span>
        <span class="m-dealer">发牌员 · {{ dealerName || '—' }}</span>

        <div class="m-felt-body">
          <div class="m-deck-zone">
            <div ref="deckEl" class="m-deck-stack" :class="{ empty: !state.deck_count }">
              <template v-if="state.deck_count > 0">
                <span v-if="state.deck_count > 1" class="m-deck-under u3"></span>
                <span v-if="state.deck_count > 2" class="m-deck-under u2"></span>
                <span v-if="state.deck_count > 3" class="m-deck-under u1"></span>
                <FlipCard back size="var(--m-deck-cw, 52px)" class="m-deck-top" />
              </template>
              <span v-else class="m-deck-empty">F7</span>
            </div>
            <div class="m-deck-label">牌堆 <b>{{ state.deck_count }}</b><span> / 94</span></div>
          </div>

          <div class="m-discard-grid">
            <button
              class="m-slot"
              type="button"
              :disabled="!discardTotals.numbers.length"
              :aria-label="`数字牌弃牌堆，共 ${discardTotals.numbers.length} 张`"
              @click="openDiscard"
            >
              <span class="m-slot-box" :class="{ 'has-cards': discardTotals.numbers.length }">
                <FlipCard v-if="discardTotals.topNumber" :card="discardTotals.topNumber" :size="28" class="m-slot-card" />
                <span v-else class="m-slot-ghost" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="3.5" width="12" height="17" rx="2.5" /><path d="M9 8.5h6M9 12h6M9 15.5h4" /></svg>
                </span>
                <i v-if="discardTotals.numbers.length > 1" class="m-slot-count">{{ discardTotals.numbers.length }}</i>
              </span>
              <b>数字牌</b>
              <small>{{ discardTotals.numbers.length ? '点击查看' : '空' }}</small>
            </button>

            <button
              class="m-slot"
              type="button"
              :disabled="!discardTotals.modifiers.length"
              :aria-label="`修正牌弃牌堆，共 ${discardTotals.modifiers.length} 张`"
              @click="openDiscard"
            >
              <span class="m-slot-box" :class="{ 'has-cards': discardTotals.modifiers.length }">
                <FlipCard v-if="discardTotals.topModifier" :card="discardTotals.topModifier" :size="28" class="m-slot-card" />
                <span v-else class="m-slot-ghost" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M12 5v14M5 12h14" /></svg>
                </span>
                <i v-if="discardTotals.modifiers.length > 1" class="m-slot-count">{{ discardTotals.modifiers.length }}</i>
              </span>
              <b>修正牌</b>
              <small>{{ discardTotals.modifiers.length ? '点击查看' : '空' }}</small>
            </button>

            <button
              class="m-slot m-slot-action"
              type="button"
              :disabled="!discardTotals.actions.length"
              :aria-label="`行动牌弃牌堆，共 ${discardTotals.actions.length} 张`"
              @click="openDiscard"
            >
              <span class="m-action-box" :class="{ 'has-cards': discardTotals.actions.length }">
                <span class="m-action-ic" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="currentColor"><path d="M13.6 1.8 4.3 13.2c-.4.5 0 1.2.6 1.2h5l-1.4 7.4c-.1.7.8 1 1.2.5l9.4-11.6c.4-.5 0-1.2-.6-1.2h-5.2l1.5-7c.1-.7-.7-1.1-1.2-.7Z" /></svg>
                </span>
                <span class="m-action-txt">
                  <b>行动牌</b>
                  <small :class="{ has: discardTotals.actions.length }">{{ discardTotals.actions.length }}</small>
                </span>
              </span>
            </button>
          </div>
        </div>

        <div class="m-felt-foot">弃牌区 · 点击牌堆查看全部</div>
      </div>
    </div>

    <!-- 行动提示 / 最新播报 -->
    <div class="m-status" :class="{ mine: isMyTurn }">
      <div class="m-status-main" :title="turnStatusText">
        <span class="m-status-dot" aria-hidden="true"></span>
        <span>{{ turnStatusText }}</span>
      </div>
      <div class="m-status-feed" :title="feed">
        <span v-if="waitingCountdown" class="m-wait-timer" :class="{ urgent: turnSecondsLeft <= 3 }">⏱ {{ waitingCountdownName }} <b>{{ turnSecondsLeft }}s</b></span>
        <span class="m-feed-text">{{ feed || '牌局开始，祝你好运！' }}</span>
      </div>
    </div>

    <!-- 自己：左侧人物卡 + 右侧手牌 / 规则牌 / 操作面板 -->
    <div class="player-seat m-me" :data-seat="me.seat">
      <MobilePlayerCard
        variant="me"
        :player="me"
        :fig="figFor(me)"
        :speech="speechFor(me)"
        frame="royal"
        :fig-size="meFigSize"
        :is-me="true"
        :pile-count="myPiles.length"
        @open-pile="openPile(me, myPiles)"
      />

      <div class="m-me-right">
        <div class="m-hand-panel">
          <div
            class="m-hand-row seat-hand nums-row"
            data-gap-row
            data-gap-cw="--m-hand-cw"
            :class="{ 'is-empty': !roundJustEnded && !selfNums.length && !selfIncomingNums.length }"
          >
            <template v-if="!roundJustEnded">
              <FlipCard
                v-for="(n, i) in selfNums"
                :key="`mn-${n}-${i}`"
                :card="`N${n}`"
                size="var(--m-hand-cw, 32px)"
                class="hand-card num-card m-hand-card"
                :style="{ '--i': i }"
              />
              <span
                v-for="code in selfIncomingNums"
                :key="`mnm-${code}`"
                class="fly-land-marker num-marker m-hand-mark"
                :data-card="code"
                aria-hidden="true"
              ></span>
              <span v-for="k in emptyHandSlots" :key="`empty-${k}`" class="m-empty-slot" aria-hidden="true"></span>
            </template>
            <span v-else class="m-hand-note">本轮已结束，手牌已归入牌堆</span>
          </div>

          <div class="m-mods-line">
            <span class="m-mods-label">规则牌</span>
            <div v-if="!roundJustEnded" class="m-self-mods mods-row">
              <FlipCard
                v-for="(m, i) in selfMods"
                :key="`mm-${m}-${i}`"
                :card="m"
                size="var(--m-self-mod-cw, 25px)"
                class="hand-card mod-card m-self-mod"
                :style="{ '--i': i }"
              />
              <span
                v-for="code in selfIncomingMods"
                :key="`mmm-${code}`"
                class="fly-land-marker mod-marker m-self-mod-mark"
                :data-card="code"
                aria-hidden="true"
              ></span>
              <span v-if="!selfHasMods" class="m-mods-empty">空</span>
            </div>
            <span v-if="me.second_chance && !roundJustEnded" class="m-sc-chip">🛡 护盾</span>
          </div>
        </div>

        <div class="m-controls" :class="{ 'my-turn': isMyTurn, 'is-auto': myAutoControlled }">
          <div v-if="myAutoControlled" class="m-auto-banner" :class="{ forfaited: autoForfeited }">
            <span v-if="autoForfeited">🤖 托管超 {{ autoStreakLimit }} 次 · 本局无奖励</span>
            <span v-else>🤖 托管中 · 每轮自动停牌（{{ autoStreak }}/{{ autoStreakLimit }}）</span>
            <button type="button" @click.stop="emit('resume-auto')">我来操作</button>
          </div>

          <div v-if="timerEnabled && (isMyCountdown || isMyTurn)" class="m-timer" :class="{ urgent: turnSecondsLeft <= 3 }">
            <span class="m-timer-label">⏱ {{ isMyCountdown ? `${turnSecondsLeft} 秒内未操作将由机器人托管` : '轮到你了，准备操作…' }}</span>
            <span class="m-timer-bar"><i :style="{ width: `${timerProgress}%` }"></i></span>
          </div>

          <div class="m-ctrl-top">
            <div class="m-potential">
              <span>{{ isMyTurn ? '现在停牌可锁定' : '本轮当前' }}</span>
              <b>+{{ me.round_score ?? 0 }}</b>
            </div>

            <div v-if="calcActive" class="m-risk">
              <div class="m-risk-head">
                <span>{{ riskLabelText }}</span>
                <b :class="`lvl-${riskLevel}`">{{ riskPct }}%</b>
              </div>
              <div class="m-risk-bar"><i :class="`lvl-${riskLevel}`" :style="{ width: `${riskPct}%` }"></i></div>
            </div>
            <button v-else class="m-calc-btn" type="button" title="前往背包使用概率计算器道具" @click.stop="emit('go-bag')">
              <span aria-hidden="true">🔒</span> 概率计算器
            </button>
          </div>

          <div class="m-ctrl-buttons">
            <button class="m-act m-hit" type="button" :disabled="!canHit" title="抽一张牌（快捷键 H）" @click="emit('hit')">
              <span class="m-act-ic" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="3" width="12" height="16" rx="2.2" transform="rotate(8 10 11)" /><path d="M16 6.5 19 7a2 2 0 0 1 1.6 2.3L18.5 20" opacity=".65" /></svg>
              </span>
              <span class="m-act-txt"><b>抽牌</b><small>{{ me.has_sc ? '有盾 · H' : 'HIT · H' }}</small></span>
            </button>

            <button class="m-act m-stay" type="button" :disabled="!canStay" title="锁定本轮分数（快捷键 S）" @click="emit('stay')">
              <span class="m-act-txt"><b>停牌</b><small>STAY · S</small></span>
              <span class="m-act-ic" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.8 5.2 5.5v5.1c0 4.2 2.7 7.2 6.8 9.5 4.1-2.3 6.8-5.3 6.8-9.5V5.5z" fill="currentColor" fill-opacity=".2" /><path d="m8.8 11.7 2.3 2.3 4.2-4.5" /></svg>
              </span>
            </button>
          </div>

          <p v-if="!isMyTurn" class="m-hint" :title="myStatusHint"><i aria-hidden="true"></i>{{ myStatusHint }}</p>
        </div>
      </div>
    </div>

    <!-- 牌堆详情弹窗 -->
    <Teleport to="body">
      <div v-if="detail" class="m-pile-mask" @click="detail = null">
        <div class="m-pile-modal" role="dialog" aria-modal="true" :aria-label="`第 ${detail.pile.round_no} 轮牌堆详情`" @click.stop>
          <header class="m-pm-head">
            <div class="m-pm-title">
              <span class="m-pm-round">第 {{ detail.pile.round_no }} 轮牌堆</span>
              <span class="m-pm-owner">{{ detail.owner }}</span>
            </div>
            <button class="m-pm-close" type="button" aria-label="关闭" @click="detail = null">×</button>
          </header>

          <div v-if="detail.piles.length > 1" ref="roundTabs" class="m-pm-rounds" role="tablist" aria-label="选择要查看的轮次">
            <button
              v-for="p in detail.piles"
              :key="p.round_no"
              type="button"
              role="tab"
              class="m-pm-chip"
              :class="{ active: detail.pile.round_no === p.round_no, busted: p.busted }"
              :aria-selected="detail.pile.round_no === p.round_no"
              @click="detail.pile = p"
            >
              第{{ p.round_no }}轮<i v-if="p.busted" aria-hidden="true">💥</i>
            </button>
          </div>

          <div class="m-pm-body">
            <section class="m-pm-section">
              <span class="m-pm-label">数字牌 <b>{{ detailNumbers.length }}</b></span>
              <div v-if="detailNumbers.length" class="m-pm-cards">
                <FlipCard v-for="(n, i) in detailNumbers" :key="`dn-${i}`" :card="`N${n}`" :size="44" class="m-pm-card" />
              </div>
              <span v-else class="m-pm-empty">本轮没有数字牌</span>
            </section>

            <section v-if="detailModifiers.length" class="m-pm-section">
              <span class="m-pm-label">规则牌 <b>{{ detailModifiers.length }}</b></span>
              <div class="m-pm-cards">
                <FlipCard v-for="(m, i) in detailModifiers" :key="`dm-${i}`" :card="m" :size="36" class="m-pm-card" />
              </div>
            </section>
          </div>

          <footer class="m-pm-foot">
            <span class="m-pm-score-label">本轮得分</span>
            <b class="m-pm-score">+{{ detail.pile.score }}</b>
            <span v-if="detail.pile.busted" class="m-pm-busted">💥 爆牌</span>
          </footer>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.mobile-table {
  --m-gap: 6px;
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  gap: var(--m-gap);
  width: 100%;
  max-width: 560px;
  min-height: calc(100vh - 51px);
  min-height: calc(100dvh - 51px);
  margin: 0 auto;
  padding: 6px 10px calc(8px + env(safe-area-inset-bottom, 0px));
  color: #f4efff;
  justify-content: space-between;
}

/* 顶部轮次胶囊 */
.m-round-chip {
  align-self: center;
  display: inline-flex;
  align-items: center;
  gap: 9px;
  height: 31px;
  padding: 0 18px;
  border-radius: 999px;
  background: linear-gradient(180deg, rgba(52, 42, 108, 0.94), rgba(23, 19, 58, 0.96));
  border: 1.5px solid rgba(255, 214, 120, 0.58);
  box-shadow:
    0 4px 12px rgba(0, 0, 0, 0.38),
    inset 0 1px 0 rgba(255, 255, 255, 0.16);
  color: #f1e9ff;
  font-size: 12px;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
}

.m-round-chip b {
  color: #ffd76a;
  font-size: 15px;
  font-weight: 900;
  font-variant-numeric: tabular-nums;
}

.m-round-chip i {
  width: 1px;
  height: 13px;
  background: rgba(255, 255, 255, 0.26);
}

/* 对手卡片区 */
.m-opps {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 7px;
  align-items: start;
  min-width: 0;
}

.mobile-table.m-players-3 .m-opps {
  grid-template-columns: repeat(2, minmax(0, 162px));
  justify-content: center;
  gap: 10px;
}

.mobile-table.m-players-2 .m-opps {
  grid-template-columns: minmax(0, 178px);
  justify-content: center;
}

.m-opp {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.m-opp > :deep(.m-pcard) {
  height: var(--m-opp-h, clamp(168px, 25vh, 212px));
}

/* 对手托盘：迷你手牌 + 规则牌 */
.m-tray {
  display: flex;
  align-items: stretch;
  gap: 3px;
  height: clamp(42px, 5.6vh, 48px);
  min-width: 0;
}

.m-tray-hand {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 3px 4px;
  border-radius: 9px;
  background: linear-gradient(180deg, rgba(48, 40, 100, 0.9), rgba(20, 18, 56, 0.94));
  border: 1px solid rgba(255, 255, 255, 0.14);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.08),
    0 3px 8px rgba(0, 0, 0, 0.26);
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: none;
}

.m-tray-hand::-webkit-scrollbar {
  display: none;
}

.m-tray-hand.is-empty {
  border-style: dashed;
  background: rgba(22, 20, 54, 0.55);
}

.m-mini-cards {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-width: 0;
  margin: 0;
  --ov-base: -6px;
}

.m-mini-cards > * + * {
  margin-left: var(--ov-gap, var(--ov-base));
}

.m-mini-mark {
  flex: 0 0 auto;
  width: var(--m-mini-cw, 24px);
  height: calc(var(--m-mini-cw, 24px) * 1.4);
  border-radius: 3px;
}

.m-tray-note {
  font-size: 8.5px;
  font-weight: 700;
  color: rgba(210, 208, 240, 0.6);
  white-space: nowrap;
}

.m-tray-mods {
  position: relative;
  flex: 0 0 41px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px;
  border-radius: 9px;
  border: 1.5px dashed rgba(190, 205, 255, 0.3);
  background: rgba(255, 255, 255, 0.035);
  overflow: hidden;
}

.m-tray-mods.has-cards {
  border-style: solid;
  border-color: rgba(255, 214, 110, 0.45);
  background: rgba(255, 214, 110, 0.08);
}

.m-tray-tag {
  font-size: 8.5px;
  font-weight: 800;
  color: rgba(200, 210, 248, 0.62);
  letter-spacing: 0;
  white-space: nowrap;
}

.m-mini-mods {
  display: flex;
  align-items: center;
  min-width: min-content;
}

.m-mini-mods > * + * {
  margin-left: -11px;
}

.m-mini-mark.mod-marker {
  flex: 0 0 auto;
  width: var(--m-mini-mod-cw, 22px);
  height: calc(var(--m-mini-mod-cw, 22px) * 1.4);
  border-radius: 3px;
}

/* 中央绿色台面 + 金色外框 */
.m-table {
  position: relative;
  margin-top: 6px;
  padding: 4px;
  border-radius: 25px;
  background: linear-gradient(
    160deg,
    #fbe7ac 0%,
    #d89b3e 16%,
    #8f551b 38%,
    #6d3d11 54%,
    #c98d37 74%,
    #f4d28a 100%
  );
  box-shadow:
    0 10px 22px rgba(0, 0, 0, 0.46),
    0 0 0 1px rgba(18, 9, 4, 0.62),
    inset 0 1px 0 rgba(255, 255, 255, 0.48);
}

.m-felt {
  position: relative;
  padding: 22px 9px 9px;
  border-radius: 21px;
  background:
    radial-gradient(ellipse 88% 100% at 50% 8%, #1f9064 0%, #0f7551 42%, #075540 76%, #063c31 100%);
  box-shadow:
    inset 0 0 0 2px rgba(255, 236, 180, 0.2),
    inset 0 0 26px rgba(0, 0, 0, 0.42);
}

.m-felt::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background-image: radial-gradient(rgba(255, 255, 255, 0.07) 1px, transparent 1.3px);
  background-size: 8px 8px;
  opacity: 0.35;
  pointer-events: none;
}

.m-felt > * {
  position: relative;
  z-index: 1;
}

.m-round-plaque {
  position: absolute;
  z-index: 3;
  top: -16px;
  left: 50%;
  transform: translateX(-50%);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 22px;
  padding: 0 16px;
  border-radius: 7px;
  background: linear-gradient(180deg, #ffe9a6 0%, #f4bd4e 55%, #cc8a2a 100%);
  border: 1.5px solid #6b3c10;
  color: #3a2104;
  font-size: 10.5px;
  font-weight: 900;
  letter-spacing: 0.07em;
  line-height: 1;
  white-space: nowrap;
  box-shadow:
    0 3px 6px rgba(0, 0, 0, 0.38),
    inset 0 1px 0 rgba(255, 255, 255, 0.65);
}

.m-dealer {
  position: absolute;
  z-index: 2;
  top: 5px;
  right: 10px;
  max-width: 46%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 10px;
  font-weight: 700;
  color: rgba(255, 246, 224, 0.86);
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.4);
}

.m-felt-body {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 7px;
  min-width: 0;
}

.m-deck-zone {
  flex: 0 0 62px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  min-width: 0;
}

.m-deck-stack {
  --m-deck-cw: 56px;
  position: relative;
  width: var(--m-deck-cw);
  height: calc(var(--m-deck-cw) * 1.4);
  flex-shrink: 0;
}

.m-deck-under {
  position: absolute;
  inset: 0;
  border-radius: 8px;
  background: linear-gradient(160deg, #e4334f, #a51f3e);
  border: 2px solid #17112d;
  box-shadow: 0 3px 7px rgba(0, 0, 0, 0.32);
}

.m-deck-under.u1 {
  transform: translate(3px, 3px) rotate(2.2deg);
}

.m-deck-under.u2 {
  transform: translate(1px, 1px) rotate(-1.6deg);
}

.m-deck-under.u3 {
  transform: translate(-2px, 1px) rotate(1deg);
  opacity: 0.85;
}

.m-deck-top {
  position: relative;
  z-index: 2;
  animation: mDeckBob 4.6s ease-in-out infinite;
}

@keyframes mDeckBob {
  0%,
  100% {
    translate: 0 0;
  }
  50% {
    translate: 0 -3px;
  }
}

.m-deck-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  width: var(--m-deck-cw);
  height: calc(var(--m-deck-cw) * 1.4);
  border-radius: 8px;
  border: 1.5px dashed rgba(210, 240, 226, 0.35);
  color: rgba(210, 240, 226, 0.55);
  font-size: 12px;
  font-weight: 900;
}

.m-deck-label {
  font-size: 9.5px;
  font-weight: 600;
  color: rgba(255, 242, 214, 0.86);
  white-space: nowrap;
  line-height: 1.15;
}

.m-deck-label b {
  font-size: 12px;
  font-weight: 900;
  color: #ffe27a;
  font-variant-numeric: tabular-nums;
}

.m-deck-label span {
  color: rgba(255, 242, 214, 0.62);
}

.m-discard-grid {
  flex: 1 1 auto;
  min-width: 0;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1.3fr);
  gap: 5px;
  align-items: center;
}

.m-slot {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-width: 0;
  padding: 0;
  border: 0;
  background: none;
  color: #fff;
  font-family: inherit;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.m-slot:disabled {
  cursor: default;
}

.m-slot:not(:disabled):active {
  transform: scale(0.96);
}

.m-slot-box {
  position: relative;
  width: 100%;
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  border: 1.5px dashed rgba(210, 236, 222, 0.32);
  background: rgba(4, 40, 30, 0.3);
  box-shadow: inset 0 1px 6px rgba(0, 0, 0, 0.26);
}

.m-slot-box.has-cards {
  border-style: solid;
  border-color: rgba(255, 231, 170, 0.5);
  background: rgba(4, 40, 30, 0.42);
}

.m-slot-ghost {
  display: inline-flex;
  width: 20px;
  height: 20px;
  color: rgba(224, 246, 234, 0.42);
}

.m-slot-ghost svg {
  width: 100%;
  height: 100%;
}

.m-slot-count {
  position: absolute;
  top: -5px;
  right: -4px;
  min-width: 15px;
  height: 15px;
  padding: 0 3px;
  border-radius: 99px;
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 1px solid #3b2005;
  color: #3b2005;
  font-style: normal;
  font-size: 9px;
  font-weight: 900;
  line-height: 13px;
  text-align: center;
}

.m-slot > b {
  margin-top: 1px;
  font-size: 9.5px;
  font-weight: 800;
  line-height: 1.15;
  color: #f4ffef;
  white-space: nowrap;
}

.m-slot > small {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 8px;
  line-height: 1.1;
  color: rgba(222, 245, 232, 0.6);
  white-space: nowrap;
}

.m-slot-action {
  align-self: center;
}

.m-action-box {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  width: 100%;
  height: 56px;
  padding: 0 4px;
  border-radius: 9px;
  border: 1.5px solid rgba(255, 214, 110, 0.38);
  background: linear-gradient(180deg, rgba(255, 214, 110, 0.12), rgba(8, 30, 24, 0.48));
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.1);
}

.m-action-box.has-cards {
  border-color: rgba(255, 220, 120, 0.68);
  background: linear-gradient(180deg, rgba(255, 214, 110, 0.2), rgba(8, 30, 24, 0.55));
}

.m-slot:disabled .m-action-box {
  opacity: 0.78;
}

.m-action-ic {
  display: inline-flex;
  width: 15px;
  height: 15px;
  flex-shrink: 0;
  color: #ffd65c;
  filter: drop-shadow(0 0 4px rgba(255, 200, 70, 0.45));
}

.m-action-ic svg {
  width: 100%;
  height: 100%;
}

.m-action-txt {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  line-height: 1.05;
  min-width: 0;
}

.m-action-txt b {
  font-size: 9px;
  font-weight: 800;
  color: #f4ffef;
  white-space: nowrap;
}

.m-action-txt small {
  margin-top: 2px;
  font-size: 11px;
  font-weight: 900;
  color: #ffd65c;
  font-variant-numeric: tabular-nums;
}

.m-felt-foot {
  margin-top: 5px;
  text-align: center;
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: rgba(220, 245, 230, 0.58);
  white-space: nowrap;
}

/* 状态与播报 */
.m-status {
  text-align: center;
  padding: 0 4px;
  min-width: 0;
}

.m-status-main {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  max-width: 100%;
  font-size: 14.5px;
  font-weight: 900;
  line-height: 1.25;
  color: #ffe6a6;
  text-shadow: 0 2px 6px rgba(0, 0, 0, 0.45);
}

.m-status-main > span:last-child {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.m-status-dot {
  flex-shrink: 0;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #ffd76a;
  box-shadow: 0 0 8px rgba(255, 215, 106, 0.9);
}

.m-status:not(.mine) .m-status-main {
  font-size: 13px;
  color: #e9e3ff;
}

.m-status:not(.mine) .m-status-dot {
  background: #8ea0ff;
  box-shadow: 0 0 8px rgba(142, 160, 255, 0.75);
}

.m-status-feed {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  margin-top: 2px;
  min-width: 0;
  font-size: 11px;
  font-weight: 500;
  color: rgba(224, 220, 248, 0.7);
}

.m-feed-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.m-wait-timer {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  height: 19px;
  padding: 0 6px;
  border-radius: 99px;
  background: rgba(255, 190, 70, 0.14);
  border: 1px solid rgba(255, 200, 90, 0.42);
  color: #ffe1a3;
  font-size: 9.5px;
  font-weight: 700;
  white-space: nowrap;
}

.m-wait-timer b {
  font-size: 11px;
  font-weight: 900;
  color: #ffd76a;
  font-variant-numeric: tabular-nums;
}

.m-wait-timer.urgent {
  background: rgba(255, 77, 109, 0.18);
  border-color: rgba(255, 120, 140, 0.55);
  color: #ffc2cd;
}

.m-wait-timer.urgent b {
  color: #ff8fa3;
}

/* 自己：人物卡 + 右侧手牌 / 操作 */
.m-me {
  display: grid;
  grid-template-columns: clamp(92px, 26vw, 112px) minmax(0, 1fr);
  gap: 8px;
  align-items: stretch;
  min-width: 0;
  /* 给右侧悬浮坞留出竖排图标栏的位置 */
  padding-right: 44px;
}

.m-me > :deep(.m-pcard) {
  height: 100%;
  min-height: 196px;
}

.m-me-right {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.m-hand-panel {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  padding: 6px 7px 5px;
  border-radius: 15px;
  background: linear-gradient(180deg, rgba(48, 40, 102, 0.94), rgba(22, 19, 58, 0.96));
  border: 1.5px solid rgba(255, 255, 255, 0.14);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.1),
    0 5px 12px rgba(0, 0, 0, 0.3);
}

.m-hand-row {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 0;
  width: 100%;
  min-width: 0;
  min-height: calc(var(--m-hand-cw, 32px) * 1.4);
  --m-hand-cw: clamp(26px, 7.8vw, 36px);
  --ov-base: 3px;
}

.m-hand-row > * + * {
  margin-left: var(--ov-gap, var(--ov-base));
}

.m-hand-mark {
  flex: 0 0 auto;
  width: var(--m-hand-cw, 32px);
  height: calc(var(--m-hand-cw, 32px) * 1.4);
  border-radius: 4px;
}

.m-empty-slot {
  flex: 0 0 auto;
  width: var(--m-hand-cw, 32px);
  height: calc(var(--m-hand-cw, 32px) * 1.4);
  border-radius: 6px;
  border: 1.5px dashed rgba(190, 200, 255, 0.24);
  background: rgba(255, 255, 255, 0.028);
  box-shadow: inset 0 1px 5px rgba(0, 0, 0, 0.25);
}

.m-hand-note {
  font-size: 10px;
  font-weight: 600;
  color: rgba(214, 210, 240, 0.66);
  white-space: nowrap;
}

.m-mods-line {
  display: flex;
  align-items: center;
  gap: 5px;
  min-height: 35px;
  min-width: 0;
}

.m-mods-label {
  flex-shrink: 0;
  font-size: 9px;
  font-weight: 700;
  color: rgba(210, 206, 242, 0.62);
}

.m-self-mods {
  display: flex;
  align-items: center;
  min-width: 0;
  min-height: 35px;
}

.m-self-mods > * + * {
  margin-left: -8px;
}

.m-self-mod-mark {
  flex: 0 0 auto;
  width: var(--m-self-mod-cw, 25px);
  height: calc(var(--m-self-mod-cw, 25px) * 1.4);
  border-radius: 4px;
}

.m-mods-empty {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 22px;
  min-width: 34px;
  padding: 0 8px;
  margin-left: 0;
  border-radius: 7px;
  border: 1px dashed rgba(190, 200, 255, 0.28);
  color: rgba(200, 198, 232, 0.5);
  font-size: 9px;
  font-weight: 700;
}

.m-sc-chip {
  margin-left: auto;
  flex-shrink: 0;
  padding: 1px 5px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.16);
  border: 1px solid rgba(125, 211, 252, 0.48);
  color: #bae6fd;
  font-size: 8.5px;
  font-weight: 800;
  line-height: 1.35;
  white-space: nowrap;
}

/* 操作面板 */
.m-controls {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  padding: 8px 8px 9px;
  border-radius: 15px;
  background: linear-gradient(180deg, #2d225f 0%, #1b1542 100%);
  border: 1.5px solid rgba(255, 255, 255, 0.14);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.1),
    0 6px 14px rgba(0, 0, 0, 0.36);
}

.m-controls.my-turn {
  border-color: rgba(255, 213, 110, 0.45);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.1),
    0 0 0 1px rgba(255, 213, 110, 0.12),
    0 6px 16px rgba(0, 0, 0, 0.38);
}

.m-auto-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 5px;
  padding: 3px 5px;
  border-radius: 8px;
  background: rgba(255, 152, 0, 0.16);
  border: 1px solid rgba(255, 180, 70, 0.42);
  color: #ffe0a6;
  font-size: 9px;
  font-weight: 700;
  line-height: 1.3;
}

.m-auto-banner.forfaited {
  background: rgba(255, 77, 94, 0.18);
  border-color: rgba(255, 140, 152, 0.5);
  color: #ffc2c9;
}

.m-auto-banner button {
  flex-shrink: 0;
  padding: 2px 6px;
  border: 0;
  border-radius: 6px;
  background: #ffd65c;
  color: #3a2200;
  font-family: inherit;
  font-size: 9px;
  font-weight: 900;
  cursor: pointer;
}

.m-timer {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 4px 6px;
  border-radius: 8px;
  background: rgba(255, 77, 109, 0.14);
  border: 1px solid rgba(255, 120, 140, 0.35);
}

.m-timer-label {
  font-size: 9px;
  font-weight: 700;
  line-height: 1.25;
  color: #ffd4dc;
}

.m-timer.urgent .m-timer-label {
  color: #ff8fa3;
}

.m-timer-bar {
  display: block;
  height: 4px;
  border-radius: 99px;
  background: rgba(0, 0, 0, 0.36);
  overflow: hidden;
}

.m-timer-bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #ffd65c, #ff5c7a);
  transition: width 0.2s linear;
}

.m-ctrl-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  min-width: 0;
}

.m-potential {
  display: flex;
  align-items: baseline;
  gap: 4px;
  min-width: 0;
}

.m-potential span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: clamp(9px, 2.7vw, 10.5px);
  font-weight: 700;
  color: #e8e3ff;
}

.m-potential b {
  flex-shrink: 0;
  font-size: clamp(19px, 5.4vw, 23px);
  font-weight: 900;
  line-height: 1;
  color: #ffd65c;
  font-variant-numeric: tabular-nums;
  text-shadow: 0 2px 0 rgba(90, 50, 0, 0.5);
}

.m-calc-btn {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  height: 24px;
  padding: 0 7px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.22);
  background: rgba(255, 255, 255, 0.08);
  color: #ded8ff;
  font-family: inherit;
  font-size: 8.5px;
  font-weight: 700;
  white-space: nowrap;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.m-calc-btn span {
  font-size: 9px;
}

.m-risk {
  flex: 0 0 84px;
  min-width: 0;
}

.m-risk-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 3px;
  font-size: 8px;
  font-weight: 700;
  line-height: 1.2;
  color: #d8d4f4;
}

.m-risk-head span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.m-risk-head b {
  flex-shrink: 0;
  font-size: 10px;
  font-weight: 900;
}

.m-risk-head b.lvl-low {
  color: #6ee7b7;
}

.m-risk-head b.lvl-mid {
  color: #fcd34d;
}

.m-risk-head b.lvl-high {
  color: #ff7a90;
}

.m-risk-bar {
  margin-top: 3px;
  height: 5px;
  border-radius: 99px;
  background: rgba(0, 0, 0, 0.36);
  overflow: hidden;
}

.m-risk-bar i {
  display: block;
  height: 100%;
  border-radius: inherit;
  transition: width 0.2s;
}

.m-risk-bar i.lvl-low {
  background: linear-gradient(90deg, #34d399, #6ee7b7);
}

.m-risk-bar i.lvl-mid {
  background: linear-gradient(90deg, #fbbf24, #fde68a);
}

.m-risk-bar i.lvl-high {
  background: linear-gradient(90deg, #f43f5e, #fb923c);
}

.m-ctrl-buttons {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 7px;
}

.m-act {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-width: 0;
  min-height: clamp(48px, 6.2vh, 55px);
  padding: 5px 5px;
  border-radius: 12px;
  border: 2px solid #2a1606;
  font-family: inherit;
  cursor: pointer;
  transition: transform 0.12s, filter 0.15s, box-shadow 0.12s;
  -webkit-tap-highlight-color: transparent;
}

.m-act:active:not(:disabled) {
  transform: translateY(2px);
}

.m-act:disabled {
  cursor: not-allowed;
  filter: grayscale(0.55) brightness(0.7);
  opacity: 0.72;
}

.m-hit {
  background: linear-gradient(180deg, #ffe47a 0%, #ffc33c 54%, #f39a0c 100%);
  color: #3a2000;
  box-shadow:
    0 4px 0 #8a4a07,
    0 7px 13px rgba(0, 0, 0, 0.36),
    inset 0 2px 0 rgba(255, 255, 255, 0.58);
}

.m-hit:active:not(:disabled) {
  box-shadow:
    0 2px 0 #8a4a07,
    0 4px 8px rgba(0, 0, 0, 0.32),
    inset 0 2px 0 rgba(255, 255, 255, 0.58);
}

.m-stay {
  background: linear-gradient(180deg, #72ecb4 0%, #37c68c 54%, #159a6b 100%);
  color: #052a1d;
  box-shadow:
    0 4px 0 #0b5a3d,
    0 7px 13px rgba(0, 0, 0, 0.36),
    inset 0 2px 0 rgba(255, 255, 255, 0.5);
}

.m-stay:active:not(:disabled) {
  box-shadow:
    0 2px 0 #0b5a3d,
    0 4px 8px rgba(0, 0, 0, 0.32),
    inset 0 2px 0 rgba(255, 255, 255, 0.5);
}

.m-act-ic {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.3);
}

.m-act-ic svg {
  width: 18px;
  height: 18px;
}

.m-act-txt {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  min-width: 0;
  line-height: 1.02;
}

.m-stay .m-act-txt {
  align-items: flex-end;
}

.m-act-txt b {
  font-size: clamp(17px, 5vw, 20px);
  font-weight: 900;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

.m-act-txt small {
  margin-top: 2px;
  font-size: clamp(7.5px, 2.2vw, 8.5px);
  font-weight: 800;
  letter-spacing: 0.03em;
  opacity: 0.82;
  white-space: nowrap;
}

.m-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  margin: 0;
  min-width: 0;
  font-size: 9.5px;
  font-weight: 600;
  color: rgba(224, 220, 248, 0.68);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.m-hint i {
  flex-shrink: 0;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #8ea0ff;
}

/* 牌堆详情弹窗 */
.m-pile-mask {
  position: fixed;
  inset: 0;
  z-index: 420;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(4, 6, 20, 0.72);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
}

.m-pile-modal {
  width: min(100%, 410px);
  max-height: 78vh;
  display: flex;
  flex-direction: column;
  border-radius: 20px;
  background:
    radial-gradient(ellipse 100% 60% at 50% 0%, rgba(92, 70, 170, 0.55), transparent 70%),
    linear-gradient(180deg, #211a4a, #100e2c);
  border: 1.5px solid rgba(255, 214, 120, 0.45);
  box-shadow:
    0 18px 50px rgba(0, 0, 0, 0.6),
    inset 0 1px 0 rgba(255, 255, 255, 0.14);
  overflow: hidden;
}

.m-pm-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 12px 8px 14px;
}

.m-pm-title {
  display: flex;
  align-items: baseline;
  gap: 7px;
  min-width: 0;
}

.m-pm-round {
  font-size: 16px;
  font-weight: 900;
  color: #ffe6a6;
  white-space: nowrap;
}

.m-pm-owner {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  font-weight: 600;
  color: #c8c2ea;
}

.m-pm-close {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.2);
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
  font-size: 20px;
  line-height: 1;
  cursor: pointer;
}

.m-pm-rounds {
  display: flex;
  gap: 6px;
  padding: 0 14px 8px;
  overflow-x: auto;
  scrollbar-width: none;
}

.m-pm-rounds::-webkit-scrollbar {
  display: none;
}

.m-pm-chip {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 28px;
  padding: 0 11px;
  border-radius: 99px;
  border: 1px solid rgba(255, 255, 255, 0.16);
  background: rgba(255, 255, 255, 0.06);
  color: #d6d0f2;
  font-family: inherit;
  font-size: 11.5px;
  font-weight: 800;
  white-space: nowrap;
  cursor: pointer;
}

.m-pm-chip i {
  font-style: normal;
  font-size: 10px;
}

.m-pm-chip.active {
  border-color: #ffd76a;
  background: linear-gradient(180deg, rgba(255, 215, 106, 0.3), rgba(255, 180, 60, 0.16));
  color: #fff2c4;
  box-shadow: 0 0 12px rgba(255, 206, 92, 0.25);
}

.m-pm-chip.busted:not(.active) {
  border-color: rgba(255, 120, 140, 0.4);
  color: #ffc2cd;
}

.m-pm-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 2px 14px 8px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.m-pm-section {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.m-pm-label {
  font-size: 11px;
  font-weight: 700;
  color: #b9b3dc;
}

.m-pm-label b {
  color: #ffe6a6;
  font-size: 12.5px;
  font-weight: 900;
}

.m-pm-cards {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.m-pm-empty {
  font-size: 12px;
  color: rgba(200, 196, 232, 0.6);
  padding: 8px 0;
}

.m-pm-foot {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 7px;
  padding: 10px 14px calc(12px + env(safe-area-inset-bottom, 0px));
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  background: rgba(6, 8, 24, 0.35);
}

.m-pm-score-label {
  font-size: 12px;
  font-weight: 600;
  color: #b9b3dc;
}

.m-pm-score {
  font-size: 24px;
  font-weight: 900;
  line-height: 1;
  color: #ffd76a;
}

.m-pm-busted {
  padding: 2px 7px;
  border-radius: 99px;
  background: rgba(255, 77, 109, 0.2);
  border: 1px solid rgba(255, 120, 140, 0.5);
  color: #ffc2cd;
  font-size: 10.5px;
  font-weight: 800;
}

/* 超窄竖屏 */
@media (max-width: 370px) {
  .mobile-table {
    padding-left: 7px;
    padding-right: 7px;
  }

  .m-opps {
    gap: 5px;
  }

  .m-tray-mods {
    flex-basis: 36px;
  }

  .m-me {
    grid-template-columns: 88px minmax(0, 1fr);
    gap: 6px;
    padding-right: 42px;
  }

  .m-felt {
    padding-left: 7px;
    padding-right: 7px;
  }

  .m-felt-body {
    gap: 6px;
  }

  .m-discard-grid {
    gap: 3px;
  }
}

/* 矮屏竖屏（老款小屏手机）：压缩整体高度，保证操作按钮一屏可见 */
@media (max-height: 700px) and (orientation: portrait) {
  .mobile-table {
    --m-gap: 4px;
    padding: 3px 8px calc(4px + env(safe-area-inset-bottom, 0px));
  }

  .m-round-chip {
    height: 27px;
    font-size: 11px;
  }

  .m-round-chip b {
    font-size: 13.5px;
  }

  .m-opp > :deep(.m-pcard) {
    height: 142px;
  }

  .m-tray {
    height: 37px;
  }

  .m-table {
    margin-top: 5px;
    padding: 3px;
    border-radius: 21px;
  }

  .m-felt {
    padding: 16px 8px 5px;
    border-radius: 18px;
  }

  .m-round-plaque {
    top: -14px;
    height: 19px;
    font-size: 9px;
  }

  .m-dealer {
    top: 3px;
    right: 8px;
    font-size: 9px;
  }

  .m-felt-body {
    margin-top: 2px;
    gap: 6px;
  }

  .m-deck-stack {
    --m-deck-cw: 43px;
  }

  .m-deck-zone {
    flex-basis: 48px;
    gap: 2px;
  }

  .m-deck-label {
    font-size: 8.5px;
  }

  .m-slot-box,
  .m-action-box {
    height: 40px;
  }

  .m-slot-box :deep(.flip-card) {
    --cw: 26px !important;
  }

  .m-slot > small {
    display: none;
  }

  .m-slot > b {
    font-size: 8.5px;
  }

  .m-felt-foot {
    margin-top: 2px;
    font-size: 8px;
  }

  .m-status-main {
    font-size: 13px;
  }

  .m-status-feed {
    margin-top: 1px;
    font-size: 10px;
  }

  .m-me {
    grid-template-columns: 86px minmax(0, 1fr);
    gap: 6px;
    padding-right: 42px;
  }

  .m-me > :deep(.m-pcard) {
    min-height: 168px;
  }

  .m-me-right {
    gap: 4px;
  }

  .m-hand-panel {
    padding: 4px 6px 4px;
    border-radius: 13px;
  }

  .m-hand-row {
    --m-hand-cw: clamp(23px, 6.8vw, 29px);
    --ov-base: 3px;
  }

  .m-mods-line,
  .m-self-mods {
    min-height: 27px;
  }

  .m-self-mods {
    --m-self-mod-cw: 21px;
  }

  .m-mods-label {
    font-size: 8px;
  }

  .m-mods-empty {
    height: 19px;
  }

  .m-controls {
    padding: 6px 7px 7px;
    gap: 4px;
    border-radius: 13px;
  }

  .m-potential b {
    font-size: 18px;
  }

  .m-calc-btn {
    height: 22px;
    font-size: 8px;
  }

  .m-act {
    min-height: 42px;
    padding: 3px 4px;
    border-radius: 11px;
  }

  .m-act-ic {
    width: 22px;
    height: 22px;
  }

  .m-act-ic svg {
    width: 15px;
    height: 15px;
  }

  .m-act-txt b {
    font-size: 16px;
  }

  .m-act-txt small {
    font-size: 7.5px;
  }

  .m-hint {
    font-size: 8.5px;
  }
}
</style>
