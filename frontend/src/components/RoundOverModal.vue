<script setup>
import { computed } from 'vue'
import FlipCard from './FlipCard.vue'
import DiscardStacks from './DiscardStacks.vue'
import { avatarText, isImageAvatar } from '../game/cards'

const props = defineProps({
  open: { type: Boolean, default: false },
  state: { type: Object, required: true },
  viewerIdx: { type: Number, default: null },
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['next', 'open-discard'])

const summary = computed(() => props.state.round_summary || null)
const nextDealer = computed(() => {
  const players = props.state.players || []
  if (!players.length) return null
  return players[(props.state.dealer_idx + 1) % players.length]
})

const reasonIcon = computed(() => {
  const r = summary.value?.reason
  if (r === 'seven') return '✨'
  if (r === 'deck_empty') return '🃏'
  return '🏁'
})

function stateLabel(s) {
  if (s.status === 'busted') return { text: '爆牌', tone: 'bust' }
  if (s.status === 'frozen') return { text: '冻结', tone: 'frozen' }
  if (s.status_reason === 'seven') return { text: '七连翻', tone: 'seven' }
  if (s.status_reason === 'second_chance') return { text: '护盾挡爆', tone: 'shield' }
  if (s.status_reason === 'stay') return { text: '停牌', tone: 'stay' }
  if (s.status_reason === 'deck_empty') return { text: '牌堆耗尽', tone: 'stay' }
  return { text: '锁定', tone: 'stay' }
}

function modText(s) {
  const bd = s.breakdown
  const parts = []
  if (bd.x2) parts.push('×2')
  if (bd.flat) parts.push(`+${bd.flat}`)
  return parts.length ? parts.join(' ') : '—'
}

function onNext() {
  if (props.busy) return
  emit('next')
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="open && summary" class="round-backdrop" role="dialog" aria-modal="true" aria-labelledby="round-title">
        <div class="round-card">
          <div class="round-head">
            <div class="round-heading">
              <span class="round-kicker">ROUND {{ String(summary.round_no).padStart(2, '0') }} · COMPLETE</span>
              <h2 id="round-title">第 {{ summary.round_no }} 轮 · 结算</h2>
            </div>
            <div class="round-meta">
              <span class="meta-chip">本轮翻出 <b>{{ summary.discard_counts.total }}</b> 张牌</span>
              <span class="meta-chip">牌堆还剩 <b>{{ state.deck_count }}</b> 张</span>
            </div>
          </div>

          <div class="round-body">
            <div class="reason-banner" :class="`reason-${summary.reason}`">
              <span class="reason-icon">{{ reasonIcon }}</span>
              <div>
                <b>{{ summary.reason_text }}</b>
                <small v-if="summary.reason === 'seven'">七连翻玩家 +15 分；其他仍在局中的玩家也按当前牌面锁定本轮分数。</small>
                <small v-else-if="summary.reason === 'deck_empty'">最后一张牌已结算，未爆牌的玩家按当前牌面锁定分数，并立刻进入终局排名。</small>
                <small v-else>所有玩家都已停牌或爆牌，本轮得分已计入总分。</small>
              </div>
            </div>

            <div class="sum-table">
              <div class="sum-head">
                <span>玩家</span>
                <span>本轮手牌</span>
                <span class="ta-r">数字和</span>
                <span class="ta-r">修正</span>
                <span class="ta-r">七连翻</span>
                <span class="ta-r">本轮</span>
                <span class="ta-r">累计</span>
              </div>

              <div
                v-for="s in summary.scores"
                :key="s.player_idx"
                class="sum-row"
                :class="{ me: s.player_idx === viewerIdx, busted: s.status === 'busted', seven: s.status_reason === 'seven' }"
              >
                <div class="c-player">
                  <span class="sum-avatar" :class="{ human: !s.is_ai }">
                    <img v-if="isImageAvatar(s.avatar)" :src="s.avatar" :alt="s.name" />
                    <template v-else>{{ avatarText(s.avatar, s.name, s.is_ai) }}</template>
                  </span>
                  <div class="sum-name">
                    <b :title="s.name">{{ s.name }}<em v-if="s.player_idx === viewerIdx">你</em></b>
                    <span class="sum-state" :class="`st-${stateLabel(s).tone}`">{{ stateLabel(s).text }}</span>
                  </div>
                </div>

                <div class="c-hand">
                  <div v-if="s.numbers.length || s.modifiers.length" class="sum-hand">
                    <FlipCard v-for="n in s.numbers" :key="`sn-${n}`" :card="`N${n}`" :size="26" />
                    <FlipCard v-for="m in s.modifiers" :key="`sm-${m}`" :card="m" :size="22" />
                  </div>
                  <span v-else-if="s.status === 'busted'" class="hand-bust">💥 爆牌出局</span>
                  <span v-else class="hand-none">—</span>
                </div>

                <div class="c-num c-base"><span class="m-label">数字和</span><b>{{ s.breakdown.base }}</b></div>
                <div class="c-num c-mod"><span class="m-label">修正</span><b>{{ modText(s) }}</b></div>
                <div class="c-num c-bonus"><span class="m-label">七连翻</span><b :class="{ glow: s.breakdown.bonus }">{{ s.breakdown.bonus ? '+15' : '—' }}</b></div>
                <div class="c-num c-round"><span class="m-label">本轮</span><b class="round-gain" :class="{ zero: s.round_score === 0 }">+{{ s.round_score }}</b></div>
                <div class="c-num c-total"><span class="m-label">累计</span><b class="total-after">{{ s.total_after }}</b></div>
              </div>
            </div>

            <div class="discard-box">
              <div class="discard-copy">
                <b>弃牌区</b>
                <small>收起时只露出最上面最新的一张 · 点击牌堆展开全部</small>
              </div>
              <DiscardStacks :rounds="state.discard_rounds" :size="44" tone="light" @open="emit('open-discard')" />
              <button class="expand-link" type="button" @click="emit('open-discard')">
                查看全部
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7M9 7h8v8" /></svg>
              </button>
            </div>
          </div>

          <div class="round-foot">
            <div class="next-dealer">
              <template v-if="nextDealer">
                <span class="nd-avatar" :class="{ human: !nextDealer.is_ai }">
                  <img v-if="isImageAvatar(nextDealer.avatar)" :src="nextDealer.avatar" :alt="nextDealer.name" />
                  <template v-else>{{ avatarText(nextDealer.avatar, nextDealer.name, nextDealer.is_ai) }}</template>
                </span>
                <span>下一轮由 <b>{{ nextDealer.name }}</b> 坐庄发牌</span>
              </template>
            </div>
            <button class="btn btn-primary next-btn" type="button" :disabled="busy" @click="onNext">
              <span>{{ busy ? '正在发牌…' : '下一轮，继续翻！' }}</span>
              <svg v-if="!busy" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.round-backdrop {
  position: fixed;
  inset: 0;
  z-index: 220;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(4, 6, 20, 0.7);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.round-card {
  display: flex;
  flex-direction: column;
  width: min(100%, 920px);
  max-height: calc(100dvh - 36px);
  overflow: hidden;
  border-radius: 28px;
  background:
    radial-gradient(80% 60% at 100% 0%, rgba(255, 212, 71, 0.12), transparent 55%),
    radial-gradient(70% 50% at 0% 100%, rgba(123, 92, 255, 0.14), transparent 60%),
    linear-gradient(180deg, #1a2454 0%, #0d1334 100%);
  border: 1px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 34px 90px rgba(0, 0, 0, 0.62), inset 0 1px 0 rgba(255, 255, 255, 0.1);
  animation: popIn 0.3s var(--ease-pop);
}

.round-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 14px;
  padding: 22px 26px 14px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  flex-shrink: 0;
}

.round-kicker {
  display: block;
  margin-bottom: 6px;
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.12em;
  color: var(--gold);
}

.round-heading h2 {
  font-family: var(--font-cn);
  font-size: 33px;
  line-height: 1.15;
  color: var(--cream);
  letter-spacing: 0.02em;
}

.round-meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 7px;
}

.meta-chip {
  padding: 5px 10px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.1);
  color: var(--muted);
  font-size: 14px;
  white-space: nowrap;
}

.meta-chip b {
  color: var(--cream);
  font-weight: 800;
}

.round-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 16px 26px 16px;
  overflow-y: auto;
}

.reason-banner {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 11px 14px;
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.reason-banner.reason-seven {
  background: linear-gradient(90deg, rgba(255, 212, 71, 0.2), rgba(255, 159, 28, 0.08));
  border-color: rgba(255, 212, 71, 0.42);
}

.reason-banner.reason-deck_empty {
  background: linear-gradient(90deg, rgba(69, 214, 255, 0.16), rgba(69, 214, 255, 0.04));
  border-color: rgba(69, 214, 255, 0.36);
}

.reason-icon {
  font-size: 26px;
  line-height: 1.2;
  flex-shrink: 0;
}

.reason-banner b {
  display: block;
  font-size: 17px;
  color: var(--cream);
  line-height: 1.45;
}

.reason-banner small {
  display: block;
  margin-top: 2px;
  font-size: 14px;
  line-height: 1.55;
  color: #bcc6e8;
}

/* 结算表 */
.sum-table {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.sum-head,
.sum-row {
  display: grid;
  grid-template-columns: minmax(128px, 1.2fr) minmax(128px, 1.25fr) 46px 64px 52px 64px 58px;
  align-items: center;
  column-gap: 8px;
}

.sum-head {
  padding: 0 12px 2px;
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: var(--muted-2);
}

.ta-r {
  text-align: right;
}

.sum-row {
  padding: 9px 12px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.07);
  transition: background 0.2s, border-color 0.2s;
}

.sum-row.me {
  background: linear-gradient(90deg, rgba(255, 212, 71, 0.12), rgba(255, 255, 255, 0.035));
  border-color: rgba(255, 212, 71, 0.32);
}

.sum-row.busted {
  background: rgba(255, 77, 94, 0.07);
  border-color: rgba(255, 77, 94, 0.2);
}

.sum-row.seven {
  box-shadow: inset 0 0 0 1px rgba(255, 212, 71, 0.36);
}

.c-player {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.sum-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  border-radius: 50%;
  overflow: hidden;
  background: linear-gradient(160deg, #2e3d7d, #1a2454);
  border: 1.5px solid rgba(255, 255, 255, 0.25);
  font-size: 20px;
  line-height: 1;
}

.sum-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.sum-avatar.human {
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 58%, #a44bff);
  color: #fff;
  font-family: var(--font-cn);
  font-size: 17px;
}

.sum-name {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.sum-name b {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 15px;
  color: var(--cream);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sum-name b em {
  font-style: normal;
  padding: 0 5px;
  border-radius: 99px;
  background: var(--gold);
  color: var(--ink);
  font-size: 13px;
  line-height: 1.6;
}

.sum-state {
  align-self: flex-start;
  padding: 1px 6px;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 700;
  line-height: 1.5;
  white-space: nowrap;
}

.st-bust {
  background: rgba(255, 77, 94, 0.2);
  color: #ffb3ba;
}

.st-frozen {
  background: rgba(69, 214, 255, 0.18);
  color: #a6efff;
}

.st-seven {
  background: var(--gold);
  color: var(--ink);
}

.st-shield {
  background: rgba(53, 208, 127, 0.2);
  color: #a4f5c7;
}

.st-stay {
  background: rgba(255, 255, 255, 0.1);
  color: #f4e8cf;
}

.c-hand {
  min-width: 0;
}

.sum-hand {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 3px;
}

.hand-bust {
  font-size: 14px;
  font-weight: 700;
  color: #ff9aa5;
  white-space: nowrap;
}

.hand-none {
  color: var(--muted-2);
  font-size: 14px;
}

.c-num {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  justify-content: center;
  line-height: 1.2;
  min-width: 0;
}

.m-label {
  display: none;
  margin-bottom: 2px;
  font-size: 14px;
  color: var(--muted-2);
  font-weight: 600;
  letter-spacing: 0.03em;
}

.c-num b {
  font-family: var(--font-display);
  font-size: 14px;
  font-weight: 400;
  color: var(--cream);
  white-space: nowrap;
}

.c-num b.glow {
  color: var(--gold);
  text-shadow: 0 0 10px rgba(255, 212, 71, 0.5);
}

.c-num b.round-gain {
  font-family: var(--font-heavy);
  font-size: 21px;
  color: #7ff0b2;
}

.c-num b.round-gain.zero {
  color: #ff9aa5;
}

.c-num b.total-after {
  font-family: var(--font-heavy);
  font-size: 21px;
  color: var(--cream);
}

/* 弃牌展示 */
.discard-box {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 14px;
  border-radius: 17px;
  background: rgba(6, 9, 26, 0.48);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.discard-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.discard-copy b {
  font-family: var(--font-cn);
  font-size: 20px;
  font-weight: 400;
  color: var(--cream);
  letter-spacing: 0.02em;
}

.discard-copy small {
  font-size: 14px;
  line-height: 1.5;
  color: var(--muted-2);
}

.expand-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
  padding: 6px 10px;
  border-radius: 10px;
  color: var(--gold);
  font-size: 14px;
  font-weight: 700;
  background: rgba(255, 212, 71, 0.1);
  border: 1px solid rgba(255, 212, 71, 0.25);
  transition: background 0.18s, color 0.18s;
}

.expand-link:hover {
  background: var(--gold);
  color: var(--ink);
}

.expand-link svg {
  width: 14px;
  height: 14px;
}

/* 底部 */
.round-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 26px 18px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  background: rgba(6, 9, 26, 0.25);
  flex-shrink: 0;
}

.next-dealer {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  color: var(--muted);
}

.next-dealer b {
  color: var(--cream);
}

.nd-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  overflow: hidden;
  background: linear-gradient(160deg, #2e3d7d, #1a2454);
  border: 1.5px solid rgba(255, 255, 255, 0.25);
  font-size: 17px;
  flex-shrink: 0;
}

.nd-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.nd-avatar.human {
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 58%, #a44bff);
  color: #fff;
  font-family: var(--font-cn);
  font-size: 14px;
}

.next-btn {
  padding: 12px 24px;
  font-size: 22px;
  border-radius: 16px;
}

.next-btn svg {
  width: 19px;
  height: 19px;
}

@media (max-width: 760px) {
  .round-backdrop {
    padding: 10px;
    align-items: flex-end;
  }

  .round-card {
    max-height: calc(100dvh - 20px);
    border-radius: 24px;
  }

  .round-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
    padding: 16px 16px 11px;
  }

  .round-heading h2 {
    font-size: 27px;
  }

  .round-meta {
    justify-content: flex-start;
  }

  .round-body {
    padding: 12px 14px;
    gap: 11px;
  }

  .sum-head {
    display: none;
  }

  .sum-table {
    gap: 8px;
  }

  .sum-row {
    grid-template-columns: repeat(4, minmax(0, 1fr));
    grid-template-areas:
      'player player player total'
      'hand hand hand hand'
      'base mod bonus round';
    row-gap: 8px;
    column-gap: 6px;
    padding: 10px 11px;
    align-items: start;
  }

  .c-player {
    grid-area: player;
  }

  .c-hand {
    grid-area: hand;
  }

  .c-base {
    grid-area: base;
  }

  .c-mod {
    grid-area: mod;
  }

  .c-bonus {
    grid-area: bonus;
  }

  .c-round {
    grid-area: round;
  }

  .c-total {
    grid-area: total;
    justify-self: end;
    padding: 3px 7px;
    border-radius: 9px;
    background: rgba(255, 255, 255, 0.07);
  }

  .c-num {
    align-items: flex-start;
  }

  .c-total {
    align-items: flex-end;
  }

  .c-num b.round-gain,
  .c-num b.total-after {
    font-size: 19px;
  }

  .m-label {
    display: block;
  }

  .sum-hand {
    gap: 4px;
  }

  .discard-box {
    flex-wrap: wrap;
    gap: 10px;
    padding: 11px 12px;
  }

  .discard-copy {
    flex: 1 1 100%;
  }

  .discard-box :deep(.discard-stacks) {
    flex: 1;
  }

  .round-foot {
    flex-direction: column;
    align-items: stretch;
    gap: 10px;
    padding: 11px 14px 14px;
  }

  .next-dealer {
    justify-content: center;
  }

  .next-btn {
    width: 100%;
  }
}
</style>
