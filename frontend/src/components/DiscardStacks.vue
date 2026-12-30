<script setup>
import { computed } from 'vue'
import FlipCard from './FlipCard.vue'

const props = defineProps({
  rounds: { type: Array, default: () => [] },
  size: { type: Number, default: 42 },
  tone: { type: String, default: 'dark' }, // dark: 牌桌用 / light: 浅底弹窗
})

const emit = defineEmits(['open'])

const totals = computed(() => {
  const numbers = []
  const modifiers = []
  const actions = []
  for (const r of props.rounds) {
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
    topAction: actions.length ? actions[actions.length - 1] : null,
    total: numbers.length + modifiers.length + actions.length,
  }
})

const cardStyle = computed(() => ({
  width: `${props.size}px`,
  height: `${Math.round(props.size * 1.4)}px`,
}))

function open(type) {
  if (totals.value.total > 0) emit('open', type)
}
</script>

<template>
  <div class="discard-stacks" :class="[`tone-${tone}`, { 'is-empty-all': totals.total === 0 }]">
    <button
      class="pile pile-main"
      type="button"
      :disabled="!totals.numbers.length"
      :aria-label="`数字牌弃牌堆，共 ${totals.numbers.length} 张，点击查看全部`"
      :title="totals.numbers.length ? '点击展开弃牌区全部卡牌' : '还没有数字牌进入弃牌区'"
      @click="open('numbers')"
    >
      <span class="pile-cards">
        <span v-if="totals.numbers.length > 1" class="pile-under u1" :style="cardStyle"></span>
        <span v-if="totals.numbers.length > 2" class="pile-under u2" :style="cardStyle"></span>
        <FlipCard v-if="totals.topNumber" :card="totals.topNumber" :size="size" class="pile-top" />
        <span v-else class="pile-ghost" :style="cardStyle">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M7 4h10v16H7zM10 9h4M10 13h4" /></svg>
        </span>
        <span v-if="totals.numbers.length" class="pile-count">{{ totals.numbers.length }}</span>
      </span>
      <span class="pile-meta">
        <b>数字牌</b>
        <small>{{ totals.numbers.length ? '点击展开' : '空' }}</small>
      </span>
    </button>

    <button
      class="pile pile-main"
      type="button"
      :disabled="!totals.modifiers.length"
      :aria-label="`分数修正牌弃牌堆，共 ${totals.modifiers.length} 张，点击查看全部`"
      :title="totals.modifiers.length ? '点击展开弃牌区全部卡牌' : '还没有修正牌进入弃牌区'"
      @click="open('modifiers')"
    >
      <span class="pile-cards">
        <span v-if="totals.modifiers.length > 1" class="pile-under u1" :style="cardStyle"></span>
        <FlipCard v-if="totals.topModifier" :card="totals.topModifier" :size="size" class="pile-top" />
        <span v-else class="pile-ghost" :style="cardStyle">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M12 5v14M5 12h14" /></svg>
        </span>
        <span v-if="totals.modifiers.length" class="pile-count">{{ totals.modifiers.length }}</span>
      </span>
      <span class="pile-meta">
        <b>修正牌</b>
        <small>{{ totals.modifiers.length ? '点击展开' : '空' }}</small>
      </span>
    </button>

    <button
      class="pile pile-action"
      type="button"
      :disabled="!totals.actions.length"
      :aria-label="`行动牌弃牌堆，共 ${totals.actions.length} 张，点击查看全部`"
      :title="totals.actions.length ? '点击展开弃牌区全部卡牌' : '还没有行动牌进入弃牌区'"
      @click="open('actions')"
    >
      <span class="pile-action-badge">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M13 2.5 5.5 13H11l-1 8.5L18.5 10H13z" /></svg>
      </span>
      <span class="pile-action-text">
        <b>行动牌</b>
        <small>{{ totals.actions.length }}</small>
      </span>
    </button>
  </div>
</template>

<style scoped>
.discard-stacks {
  display: flex;
  align-items: flex-end;
  gap: 10px;
}

.pile {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  color: var(--cream);
  transition: transform 0.2s var(--ease-out), opacity 0.2s;
}

.pile:disabled {
  cursor: default;
}

.pile-main:not(:disabled):hover {
  transform: translateY(-5px);
}

.pile-main:not(:disabled):hover .pile-top {
  box-shadow: 0 0 0 3px rgba(255, 212, 71, 0.45), 0 10px 18px rgba(0, 0, 0, 0.4);
}

.pile-cards {
  position: relative;
  display: block;
}

.pile-under {
  position: absolute;
  inset: 0;
  border-radius: 9px;
  border: 2px solid #17112d;
  background: #f6ead1;
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.25);
}

.pile-under.u1 {
  transform: translate(3px, 3px) rotate(2.5deg);
  opacity: 0.7;
}

.pile-under.u2 {
  transform: translate(5px, 5px) rotate(-2.5deg);
  opacity: 0.45;
}

.pile-top {
  position: relative;
  z-index: 2;
  transition: box-shadow 0.2s, transform 0.2s;
}

.pile-ghost {
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
  border: 1.5px dashed rgba(255, 255, 255, 0.24);
  background: rgba(255, 255, 255, 0.03);
  color: rgba(255, 255, 255, 0.3);
}

.pile-ghost svg {
  width: 20px;
  height: 20px;
}

.pile-count {
  position: absolute;
  z-index: 5;
  top: -7px;
  right: -8px;
  min-width: 21px;
  height: 21px;
  padding: 0 5px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 99px;
  background: var(--gold);
  border: 1.5px solid #2a1530;
  color: var(--ink);
  font-family: var(--font-display);
  font-size: 13px;
  line-height: 1;
  box-shadow: 0 2px 0 rgba(0, 0, 0, 0.3);
}

.pile-meta {
  display: flex;
  flex-direction: column;
  align-items: center;
  line-height: 1.25;
}

.pile-meta b {
  font-size: 15px;
  font-weight: 700;
  color: rgba(255, 246, 228, 0.92);
  letter-spacing: 0.02em;
}

.pile-meta small {
  font-size: 14px;
  color: rgba(255, 246, 228, 0.52);
}

.pile-action {
  flex-direction: row;
  gap: 6px;
  align-self: center;
  margin-left: 2px;
  padding: 6px 9px 6px 7px;
  border-radius: 11px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.pile-action:not(:disabled):hover {
  background: rgba(255, 255, 255, 0.12);
  transform: translateY(-2px);
}

.pile-action:disabled {
  opacity: 0.45;
}

.pile-action-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 8px;
  background: rgba(255, 159, 28, 0.2);
  color: #ffbf5c;
}

.pile-action-badge svg {
  width: 14px;
  height: 14px;
}

.pile-action-text {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  line-height: 1.2;
}

.pile-action-text b {
  font-size: 14px;
  color: rgba(255, 246, 228, 0.85);
  font-weight: 700;
  white-space: nowrap;
}

.pile-action-text small {
  font-family: var(--font-display);
  font-size: 13px;
  color: var(--gold);
}

/* 浅色背景（结算弹窗中） */
.tone-light .pile-meta b {
  color: #e7edff;
}

.tone-light .pile-meta small {
  color: var(--muted-2);
}

.tone-light .pile-ghost {
  border-color: rgba(255, 255, 255, 0.18);
}

.tone-light .pile-action {
  background: rgba(255, 255, 255, 0.06);
}

@media (max-width: 520px) {
  .discard-stacks {
    gap: 8px;
  }
}
</style>
