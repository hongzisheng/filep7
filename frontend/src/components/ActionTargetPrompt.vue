<script setup>
import { computed } from 'vue'
import FlipCard from './FlipCard.vue'
import { avatarText, getCard, isImageAvatar, statusInfo } from '../game/cards'

const props = defineProps({
  awaiting: { type: Object, required: true },
  state: { type: Object, required: true },
  viewerIdx: { type: Number, required: true },
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['select'])

const meta = computed(() => getCard(props.awaiting.card))
const eligiblePlayers = computed(() =>
  props.awaiting.eligible
    .map((idx) => props.state.players[idx])
    .filter(Boolean),
)

function pick(player) {
  if (props.busy) return
  emit('select', player.seat)
}

function riskLabel(player) {
  return Math.round((player.bust_risk || 0) * 100)
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div class="target-backdrop" role="dialog" aria-modal="true" aria-labelledby="target-title">
        <div class="target-card" :class="`card-${meta.theme || 'freeze'}`">
          <div class="target-head">
            <div class="target-card-preview">
              <FlipCard :card="meta.code" :size="82" />
            </div>
            <div class="target-heading">
              <span class="target-kicker">ACTION CARD · 必须立刻指定目标</span>
              <h2 id="target-title">对谁使用「{{ meta.name }}」？</h2>
              <p>{{ meta.instruction }}</p>
            </div>
          </div>

          <div class="target-hint">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1" /><circle cx="12" cy="12" r="3.2" /></svg>
            <span v-if="awaiting.card === 'SECOND_CHANCE'">只能交给仍在局中、且还没有护盾的玩家（可以给自己）。</span>
            <span v-else-if="awaiting.card === 'FREEZE'">只能指定仍在局中的玩家（可以选自己）；目标下一次行动会被跳过（本次不能抽牌），只跳 1 次、不会出局。</span>
            <span v-else>只能指定仍在局中的玩家，可以选自己；已停牌或爆牌的玩家不可选。</span>
          </div>

          <div class="target-grid">
            <button
              v-for="p in eligiblePlayers"
              :key="p.seat"
              class="target-option"
              type="button"
              :class="{ me: p.seat === viewerIdx, shielded: p.second_chance }"
              :disabled="busy"
              @click="pick(p)"
            >
              <span class="to-avatar" :class="{ human: !p.is_ai }">
                <img v-if="isImageAvatar(p.avatar)" :src="p.avatar" :alt="p.name" />
                <template v-else>{{ avatarText(p.avatar, p.name, p.is_ai) }}</template>
              </span>
              <span class="to-info">
                <span class="to-name">
                  {{ p.name }}
                  <em v-if="p.seat === viewerIdx">你</em>
                  <em v-if="p.is_ai" class="ai">AI</em>
                </span>
                <span class="to-stats">
                  <span>总分 <b>{{ p.total }}</b></span>
                  <i>·</i>
                  <span>本轮 <b>+{{ p.round_score }}</b></span>
                  <i>·</i>
                  <span>{{ p.numbers.length }} 张数字</span>
                </span>
                <span class="to-tags">
                  <span v-if="awaiting.card === 'FLIP_THREE'" class="mini-tag risk">当前爆牌风险 {{ riskLabel(p) }}%</span>
                  <span v-if="p.frozen" class="mini-tag shield">已被冻结 {{ p.skip_turns }} 次</span>
                  <span v-if="p.second_chance" class="mini-tag shield">已有护盾</span>
                  <span v-if="!p.numbers.length && !p.second_chance" class="mini-tag calm">手上没有数字牌</span>
                </span>
              </span>
              <span class="to-go">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
              </span>
            </button>
          </div>

          <p class="target-foot">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 8v5M12 16.5v.2" /><circle cx="12" cy="12" r="9" /></svg>
            点击玩家立即生效，不能取消；选择后其他排队中的行动卡会继续结算。
          </p>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.target-backdrop {
  position: fixed;
  inset: 0;
  z-index: 240;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(4, 6, 20, 0.72);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.target-card {
  --tc: var(--cyan);
  width: min(100%, 680px);
  max-height: calc(100dvh - 40px);
  overflow-y: auto;
  padding: 24px 24px 18px;
  border-radius: 26px;
  background:
    radial-gradient(90% 90% at 0% 0%, color-mix(in srgb, var(--tc) 22%, transparent), transparent 58%),
    linear-gradient(180deg, #1a2454 0%, #0e1436 100%);
  border: 1.5px solid color-mix(in srgb, var(--tc) 50%, transparent);
  box-shadow: 0 30px 80px rgba(0, 0, 0, 0.62), inset 0 1px 0 rgba(255, 255, 255, 0.1);
  animation: popIn 0.28s var(--ease-pop);
}

.target-card.card-freeze {
  --tc: #45c6ff;
}

.target-card.card-flip3 {
  --tc: #ffb02e;
}

.target-card.card-second {
  --tc: #45e09a;
}

.target-head {
  display: flex;
  align-items: center;
  gap: 18px;
}

.target-card-preview {
  flex-shrink: 0;
  transform: rotate(-5deg);
}

.target-heading {
  min-width: 0;
}

.target-kicker {
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.1em;
  color: var(--tc);
}

.target-heading h2 {
  margin-top: 8px;
  font-family: var(--font-cn);
  font-size: clamp(23px, 3vw, 30px);
  line-height: 1.2;
  color: var(--cream);
  letter-spacing: 0.02em;
}

.target-heading p {
  margin-top: 7px;
  font-size: 15px;
  line-height: 1.65;
  color: #c5cdee;
}

.target-hint {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 16px;
  padding: 9px 12px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.055);
  border: 1px solid rgba(255, 255, 255, 0.09);
  color: #c6ceee;
  font-size: 15px;
  line-height: 1.6;
}

.target-hint svg {
  width: 16px;
  height: 16px;
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--tc);
}

.target-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 14px;
}

.target-option {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 12px 12px;
  text-align: left;
  border-radius: 16px;
  color: var(--cream);
  background: rgba(9, 13, 36, 0.62);
  border: 1.5px solid rgba(255, 255, 255, 0.12);
  transition: transform 0.16s var(--ease-out), border-color 0.16s, background 0.16s, box-shadow 0.16s;
}

.target-option:hover:not(:disabled) {
  transform: translateY(-3px);
  border-color: var(--tc);
  background: rgba(255, 255, 255, 0.08);
  box-shadow: 0 10px 22px rgba(0, 0, 0, 0.35), 0 0 0 3px color-mix(in srgb, var(--tc) 18%, transparent);
}

.target-option:active:not(:disabled) {
  transform: translateY(0);
}

.target-option:disabled {
  opacity: 0.55;
  cursor: wait;
}

.target-option.me {
  border-color: color-mix(in srgb, var(--gold) 55%, transparent);
  background: linear-gradient(160deg, rgba(255, 212, 71, 0.12), rgba(9, 13, 36, 0.62));
}

.to-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  border-radius: 50%;
  overflow: hidden;
  font-size: 26px;
  line-height: 1;
  background: linear-gradient(160deg, #2e3d7d, #1a2454);
  border: 2px solid rgba(255, 255, 255, 0.28);
}

.to-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.to-avatar.human {
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 58%, #a44bff);
  font-family: var(--font-cn);
  color: #fff;
  font-size: 22px;
}

.to-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.to-name {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 17px;
  font-weight: 800;
  color: var(--cream);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.to-name em {
  font-style: normal;
  padding: 1px 6px;
  border-radius: 99px;
  background: var(--gold);
  color: var(--ink);
  font-size: 14px;
  line-height: 1.5;
}

.to-name em.ai {
  background: rgba(69, 214, 255, 0.16);
  color: #9feaff;
  font-family: var(--font-display);
  font-size: 13px;
}

.to-stats {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px;
  font-size: 15px;
  color: var(--muted);
  line-height: 1.4;
}

.to-stats b {
  color: #ffe6a0;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.to-stats i {
  font-style: normal;
  opacity: 0.4;
}

.to-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  min-height: 0;
}

.mini-tag {
  padding: 1px 6px;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 700;
  line-height: 1.5;
  white-space: nowrap;
}

.mini-tag.risk {
  background: rgba(255, 159, 28, 0.16);
  color: #ffcf85;
}

.mini-tag.shield {
  background: rgba(53, 208, 127, 0.16);
  color: #9ff2c4;
}

.mini-tag.calm {
  background: rgba(255, 255, 255, 0.08);
  color: var(--muted);
}

.to-go {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.08);
  color: var(--tc);
  transition: background 0.16s, color 0.16s, transform 0.16s;
}

.to-go svg {
  width: 15px;
  height: 15px;
}

.target-option:hover:not(:disabled) .to-go {
  background: var(--tc);
  color: var(--ink);
  transform: translateX(2px);
}

.target-foot {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 14px;
  font-size: 14px;
  line-height: 1.55;
  color: var(--muted-2);
}

.target-foot svg {
  width: 14px;
  height: 14px;
  flex-shrink: 0;
  margin-top: 2px;
}

@media (max-width: 620px) {
  .target-backdrop {
    padding: 12px;
    align-items: flex-end;
  }

  .target-card {
    padding: 18px 16px 14px;
    border-radius: 24px;
    max-height: calc(100dvh - 24px);
  }

  .target-head {
    gap: 13px;
    align-items: flex-start;
  }

  .target-card-preview {
    transform: rotate(-5deg) scale(0.88);
    transform-origin: top left;
    width: 72px;
  }

  .target-grid {
    grid-template-columns: 1fr;
    gap: 8px;
  }

  .target-option {
    padding: 10px 10px;
  }
}
</style>
