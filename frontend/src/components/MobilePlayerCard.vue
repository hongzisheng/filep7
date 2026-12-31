<script setup>
import { computed } from 'vue'
import TableFigure from './TableFigure.vue'
import { statusInfo } from '../game/cards'

const props = defineProps({
  player: { type: Object, required: true },
  fig: { type: Object, default: null },
  speech: { type: Object, default: null },
  variant: { type: String, default: 'opp' }, // opp | me
  frame: { type: String, default: 'gold' }, // teal | gold | violet | royal
  figSize: { type: Number, default: 124 },
  isMe: { type: Boolean, default: false },
  pileCount: { type: Number, default: 0 },
})

const emit = defineEmits(['open-pile'])

const status = computed(() => statusInfo(props.player))
const isCurrent = computed(() => !!props.player.is_current && !!props.player.active)
const isBusted = computed(() => props.player.status === 'busted')
const isFrozen = computed(() => !!props.player.frozen || props.player.status === 'frozen')
const initial = computed(() => (props.player.name || '?').trim().slice(0, 1).toUpperCase())
</script>

<template>
  <div
    class="m-pcard"
    :class="[
      `m-card-${variant}`,
      `frame-${frame}`,
      `tone-${status.tone}`,
      { 'is-current': isCurrent, 'is-me': isMe, 'is-busted': isBusted, 'is-frozen': isFrozen },
    ]"
  >
    <div class="m-pcard-art">
      <span class="m-status-badge">
        <i v-if="isCurrent" class="m-live-dot" aria-hidden="true"></i>{{ status.label }}
      </span>
      <span v-if="player.is_dealer" class="m-dealer-badge" title="本轮发牌员">庄</span>

      <TableFigure v-if="fig" :fig="fig" :speech="speech" :size="figSize" :show-name="false" />
      <span v-else class="m-fig-fallback" aria-hidden="true">{{ initial }}</span>

      <span class="m-skin-badge">✦ 皮肤</span>
    </div>

    <div class="m-pcard-plate">
      <div class="m-name-row">
        <b class="m-pname" :title="player.name">{{ player.name }}</b>
        <span v-if="isMe" class="m-tag you">你</span>
        <span v-if="player.is_ai" class="m-tag ai">AI</span>
      </div>
      <div class="m-score-row">
        <span>总分 <b>{{ player.total }}</b></span>
        <i aria-hidden="true"></i>
        <span>本轮 <b class="gain">+{{ player.round_score ?? 0 }}</b></span>
      </div>
    </div>

    <button
      v-if="pileCount"
      class="m-pile-chip"
      type="button"
      :title="`共 ${pileCount} 轮牌堆，点击查看每一轮`"
      :aria-label="`${player.name} 共 ${pileCount} 轮牌堆，点击查看每一轮`"
      @click.stop="emit('open-pile')"
    >
      <span class="m-pile-stack" aria-hidden="true"><i></i><i></i><i></i></span>
      <span class="m-pile-chip-label">{{ pileCount }}轮</span>
    </button>
  </div>
</template>

<style scoped>
.m-pcard {
  --frame-1: #ffe7a8;
  --frame-2: #d89b3f;
  --frame-mid: #8a5218;
  --art-1: #4a2d5c;
  --art-2: #1b1438;
  --glow: rgba(255, 198, 92, 0.3);
  position: relative;
  display: flex;
  flex-direction: column;
  width: 100%;
  min-width: 0;
  padding: 3px;
  border-radius: 17px;
  background: linear-gradient(
    150deg,
    var(--frame-1) 0%,
    var(--frame-2) 20%,
    var(--frame-mid) 42%,
    var(--frame-1) 62%,
    var(--frame-2) 82%,
    var(--frame-mid) 100%
  );
  box-shadow:
    0 8px 18px rgba(4, 6, 22, 0.5),
    0 0 0 1px rgba(8, 8, 24, 0.72),
    inset 0 1px 0 rgba(255, 255, 255, 0.55);
}

.m-pcard::before {
  content: '';
  position: absolute;
  inset: 3px;
  z-index: 0;
  border-radius: 14px;
  background:
    radial-gradient(ellipse 82% 62% at 50% 24%, var(--glow) 0%, transparent 64%),
    radial-gradient(circle at 82% 18%, rgba(255, 255, 255, 0.16) 0 1px, transparent 2px),
    radial-gradient(circle at 16% 36%, rgba(255, 255, 255, 0.12) 0 1px, transparent 2px),
    linear-gradient(180deg, var(--art-1) 0%, var(--art-2) 100%);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.15),
    inset 0 0 20px rgba(0, 0, 0, 0.42);
  pointer-events: none;
}

.m-pcard > * {
  position: relative;
  z-index: 1;
}

.frame-teal {
  --frame-1: #d9f5e6;
  --frame-2: #52b79a;
  --frame-mid: #1c6b63;
  --art-1: #174355;
  --art-2: #0b1b3a;
  --glow: rgba(56, 214, 190, 0.34);
}

.frame-gold {
  --frame-1: #ffeab4;
  --frame-2: #dfa245;
  --frame-mid: #8f5519;
  --art-1: #51305c;
  --art-2: #1d1438;
  --glow: rgba(255, 198, 92, 0.34);
}

.frame-violet {
  --frame-1: #f6d4ff;
  --frame-2: #b276ec;
  --frame-mid: #5b2d99;
  --art-1: #4d2378;
  --art-2: #1d1140;
  --glow: rgba(200, 128, 255, 0.34);
}

.frame-royal {
  --frame-1: #fff2c2;
  --frame-2: #e4a338;
  --frame-mid: #7d480f;
  --art-1: #6a4318;
  --art-2: #24132f;
  --glow: rgba(255, 206, 96, 0.4);
}

.m-pcard.is-current {
  box-shadow:
    0 8px 20px rgba(4, 6, 22, 0.5),
    0 0 0 2px rgba(255, 224, 130, 0.85),
    0 0 20px rgba(255, 206, 92, 0.45),
    inset 0 1px 0 rgba(255, 255, 255, 0.6);
  animation: mCardGlow 2.4s ease-in-out infinite;
}

@keyframes mCardGlow {
  0%,
  100% {
    filter: brightness(1);
  }
  50% {
    filter: brightness(1.06);
  }
}

.m-pcard.is-busted {
  filter: saturate(0.62) brightness(0.86);
}

.m-pcard-art {
  position: relative;
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding-top: 18px;
}

.m-pcard-art :deep(.table-figure) {
  position: absolute;
  left: 50%;
  bottom: 1px;
  transform: translateX(-50%);
  max-width: 100%;
}

.m-pcard-art :deep(.char-figure) {
  filter: drop-shadow(0 4px 8px rgba(0, 0, 0, 0.5));
}

.m-pcard.is-frozen .m-pcard-art :deep(.char-figure) {
  filter: drop-shadow(0 4px 8px rgba(0, 0, 0, 0.5)) saturate(0.7) hue-rotate(165deg) brightness(1.08);
}

.m-pcard-art :deep(.cf-speech) {
  max-width: 126px;
  z-index: 30;
}

.m-pcard-art :deep(.cf-speech .chat-bubble) {
  padding: 4px 6px;
  font-size: 10px;
  line-height: 1.3;
}

.m-pcard-art :deep(.cfs-name) {
  padding: 1px 5px;
  font-size: 9px;
}

.m-fig-fallback {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 72px;
  height: 72px;
  margin-bottom: 12px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.12);
  border: 2px solid rgba(255, 255, 255, 0.3);
  color: #fff;
  font-size: 30px;
  font-weight: 900;
}

.m-status-badge {
  position: absolute;
  z-index: 12;
  top: 5px;
  left: 5px;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 18px;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(8, 11, 34, 0.8);
  border: 1px solid rgba(255, 255, 255, 0.24);
  color: #dbe4ff;
  font-size: 9.5px;
  font-weight: 800;
  line-height: 1;
  white-space: nowrap;
  backdrop-filter: blur(4px);
  -webkit-backdrop-filter: blur(4px);
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.3);
}

.m-live-dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: currentColor;
  box-shadow: 0 0 5px currentColor;
  animation: mLivePulse 1s ease-in-out infinite;
}

@keyframes mLivePulse {
  50% {
    opacity: 0.35;
  }
}

.tone-active .m-status-badge {
  background: linear-gradient(180deg, #ffe580, #f5b638);
  border-color: #fff3c4;
  color: #3a2200;
}

.tone-busted .m-status-badge {
  background: linear-gradient(180deg, #a1263c, #70162a);
  border-color: rgba(255, 150, 164, 0.7);
  color: #ffe4e8;
}

.tone-frozen .m-status-badge {
  background: linear-gradient(180deg, #2b7fb8, #16527f);
  border-color: rgba(150, 220, 255, 0.7);
  color: #e6f6ff;
}

.tone-stayed .m-status-badge {
  background: linear-gradient(180deg, #2c9f86, #166a60);
  border-color: rgba(140, 240, 210, 0.65);
  color: #e3fff7;
}

.tone-shielded .m-status-badge,
.tone-seven .m-status-badge {
  background: linear-gradient(180deg, #8b5cf6, #5b21b6);
  border-color: rgba(216, 190, 255, 0.75);
  color: #f5eeff;
}

.m-dealer-badge {
  position: absolute;
  z-index: 13;
  top: 4px;
  right: 4px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 19px;
  height: 19px;
  border-radius: 50%;
  background: linear-gradient(180deg, #ffe98c, #f0a92a);
  border: 1.5px solid #6b3c0e;
  color: #3d2100;
  font-size: 11px;
  font-weight: 900;
  line-height: 1;
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.6);
}

.m-pcard.m-card-me .m-dealer-badge {
  top: -6px;
  right: -5px;
  width: 25px;
  height: 25px;
  font-size: 14px;
  border-width: 2px;
  z-index: 14;
}

.m-skin-badge {
  position: absolute;
  z-index: 12;
  right: 5px;
  bottom: 3px;
  display: inline-flex;
  align-items: center;
  height: 16px;
  padding: 0 5px;
  border-radius: 999px;
  background: rgba(9, 10, 30, 0.78);
  border: 1px solid rgba(255, 214, 110, 0.4);
  color: #ffe6a6;
  font-size: 8px;
  font-weight: 800;
  line-height: 1;
  white-space: nowrap;
}

.m-pcard.m-card-me .m-skin-badge {
  right: 6px;
  bottom: 5px;
  height: 17px;
  padding: 0 6px;
  font-size: 8.5px;
}

.m-pcard-plate {
  position: relative;
  z-index: 2;
  padding: 4px 4px 6px;
  text-align: center;
  background: linear-gradient(180deg, rgba(6, 8, 26, 0) 0%, rgba(6, 8, 26, 0.72) 34%, rgba(5, 7, 22, 0.93) 100%);
  border-radius: 0 0 12px 12px;
}

.m-name-row {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  min-width: 0;
  max-width: 100%;
}

.m-pname {
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: clamp(11px, 3vw, 13px);
  font-weight: 900;
  line-height: 1.25;
  color: #fff;
  letter-spacing: 0.01em;
  text-shadow: 0 1px 3px rgba(0, 0, 0, 0.85);
}

.m-pcard.m-card-me .m-pname {
  font-size: clamp(12px, 3.3vw, 14.5px);
}

.m-tag {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  height: 15px;
  padding: 0 4px;
  border-radius: 4px;
  font-size: 8px;
  font-weight: 900;
  line-height: 1;
  white-space: nowrap;
}

.m-tag.ai {
  background: linear-gradient(180deg, #5da7ff, #2d6fe0);
  border: 1px solid rgba(190, 224, 255, 0.7);
  color: #fff;
}

.m-tag.you {
  background: linear-gradient(180deg, #ffe27a, #f2ad32);
  border: 1px solid #7c4a10;
  color: #3d2100;
}

.m-score-row {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  margin-top: 2px;
  font-size: clamp(8.5px, 2.4vw, 9.5px);
  font-weight: 600;
  line-height: 1.2;
  color: #c9c6ec;
  white-space: nowrap;
}

.m-score-row span {
  display: inline-flex;
  align-items: baseline;
  gap: 2px;
}

.m-score-row b {
  font-size: clamp(10.5px, 2.9vw, 12.5px);
  font-weight: 900;
  color: #fff;
  font-variant-numeric: tabular-nums;
}

.m-score-row b.gain {
  color: #7ddcff;
}

.m-score-row i {
  width: 1px;
  height: 9px;
  background: rgba(255, 255, 255, 0.24);
  flex-shrink: 0;
}

.m-pcard.m-card-me .m-pcard-plate {
  padding-left: 2px;
  padding-right: 2px;
}

.m-pcard.m-card-me .m-score-row {
  gap: 2px;
  font-size: 8.5px;
}

.m-pcard.m-card-me .m-score-row b {
  font-size: 10.5px;
}

.m-pcard.m-card-me .m-score-row i {
  height: 8px;
}

.m-pile-chip {
  position: absolute;
  z-index: 13;
  left: 5px;
  bottom: 46px;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  height: 17px;
  padding: 0 5px 0 3px;
  border-radius: 999px;
  background: rgba(8, 10, 30, 0.84);
  border: 1px solid rgba(255, 214, 110, 0.52);
  color: #ffe4a0;
  font-family: inherit;
  font-size: 8px;
  font-weight: 800;
  line-height: 1;
  white-space: nowrap;
  cursor: pointer;
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.42);
  -webkit-tap-highlight-color: transparent;
}

.m-pile-chip::after {
  content: '';
  position: absolute;
  inset: -7px;
}

.m-pile-chip:active {
  transform: scale(0.94);
}

.m-pile-stack {
  position: relative;
  display: inline-block;
  width: 11px;
  height: 10px;
  flex-shrink: 0;
}

.m-pile-stack i {
  position: absolute;
  left: 0;
  top: 0;
  width: 7px;
  height: 9px;
  border-radius: 2px;
  background: linear-gradient(160deg, #ff7a88, #c92a4a);
  border: 1px solid #ffe6b0;
}

.m-pile-stack i:nth-child(2) {
  left: 2px;
  top: 1px;
}

.m-pile-stack i:nth-child(3) {
  left: 4px;
  top: 2px;
}

.m-pcard.m-card-me .m-pile-chip {
  left: 6px;
  bottom: 50px;
  height: 18px;
  font-size: 8.5px;
}

/* 自己：更大的立绘、金色行动光环 */
.m-pcard.m-card-me .m-pcard-art {
  padding-top: 22px;
}

.m-pcard.m-card-me.is-current::before {
  background:
    radial-gradient(ellipse 85% 66% at 50% 26%, rgba(255, 208, 96, 0.48) 0%, transparent 66%),
    radial-gradient(circle at 84% 16%, rgba(255, 255, 255, 0.2) 0 1px, transparent 2px),
    radial-gradient(circle at 14% 34%, rgba(255, 255, 255, 0.16) 0 1px, transparent 2px),
    linear-gradient(180deg, #6a4318 0%, #24132f 100%);
}
</style>
