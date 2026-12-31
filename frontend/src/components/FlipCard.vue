<script setup>
import { computed } from 'vue'
import { getCard } from '../game/cards'
import { store } from '../store'

const props = defineProps({
  card: { type: String, default: 'N7' },
  size: { type: [Number, String], default: 84 },
  back: { type: Boolean, default: false },
  skin: { type: String, default: '' },
})

const meta = computed(() => getCard(props.card))
const skinKey = computed(() => {
  const id = props.skin || store.user?.equipped?.card || 'default'
  return id.startsWith('card_') ? id.slice(5) : 'default'
})
const cardStyle = computed(() => ({
  '--cw': typeof props.size === 'number' ? `${props.size}px` : props.size,
  '--accent': meta.value.accent || '#ffd447',
}))

const pips = computed(() => {
  if (meta.value.type !== 'number') return 0
  if (meta.value.value === 0) return 1
  return Math.min(meta.value.value, 7)
})
</script>

<template>
  <div
    class="flip-card"
    :class="[
      back ? 'is-back' : `is-${meta.type}`,
      !back && meta.theme ? `theme-${meta.theme}` : '',
      skinKey !== 'default' ? `skin-${skinKey}` : '',
      { 'is-lucky': meta.code === 'N7' && !back },
    ]"
    :style="cardStyle"
    role="img"
    :aria-label="back ? 'Flip Seven 牌背' : `${meta.name}牌`"
  >
    <!-- 牌背 -->
    <template v-if="back">
      <div class="fc-back-pattern"></div>
      <div class="fc-back-frame">
        <span class="fc-back-mark">F<span>7</span></span>
        <i class="fc-back-diamond d1"></i>
        <i class="fc-back-diamond d2"></i>
        <i class="fc-back-diamond d3"></i>
        <i class="fc-back-diamond d4"></i>
      </div>
    </template>

    <!-- 数字牌 -->
    <template v-else-if="meta.type === 'number'">
      <span class="fc-band"></span>
      <span class="fc-corner tl">{{ meta.label }}</span>
      <span class="fc-corner br">{{ meta.label }}</span>
      <span class="fc-big">{{ meta.label }}</span>
      <span class="fc-en">{{ meta.en }}</span>
      <span class="fc-pips" aria-hidden="true">
        <i v-for="n in pips" :key="n"></i>
      </span>
      <template v-if="meta.code === 'N7'">
        <span class="fc-spark s1">★</span>
        <span class="fc-spark s2">★</span>
        <span class="fc-spark s3">✦</span>
      </template>
    </template>

    <!-- 分数修正牌 -->
    <template v-else-if="meta.type === 'modifier'">
      <span class="fc-mod-glow"></span>
      <span class="fc-corner tl mod">+</span>
      <span class="fc-corner br mod">+</span>
      <span class="fc-mod-label">{{ meta.en }}</span>
      <span class="fc-mod-text" :class="{ 'is-wide': meta.text.length >= 3 }">{{ meta.text }}</span>
      <span class="fc-mod-star st1">✦</span>
      <span class="fc-mod-star st2">✦</span>
      <span class="fc-mod-rule"></span>
    </template>

    <!-- 行动牌 -->
    <template v-else>
      <span class="fc-action-en">{{ meta.en }}</span>
      <span class="fc-action-icon">
        <svg v-if="meta.code === 'FREEZE'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 2v20M3.3 7l17.4 10M20.7 7 3.3 17" />
          <path d="m9.5 3.5 2.5 2 2.5-2M9.5 20.5l2.5-2 2.5 2M3.2 10.8l3.1-.6-.6-3.1M20.8 13.2l-3.1.6.6 3.1M3.2 13.2l3.1.6-.6 3.1M20.8 10.8l-3.1-.6.6-3.1" />
        </svg>
        <svg v-else-if="meta.code === 'FLIP_THREE'" viewBox="0 0 24 24" fill="currentColor">
          <path d="M13.6 1.6 4.1 13.4c-.4.5 0 1.2.6 1.2h5.2l-1.5 7.6c-.1.7.8 1 1.2.5l9.6-11.9c.4-.5 0-1.2-.6-1.2h-5.3l1.5-7.3c.1-.7-.7-1.1-1.2-.7Z" />
        </svg>
        <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 2.2 4.5 5.2v5.6c0 4.8 3.1 8.2 7.5 10.9 4.4-2.7 7.5-6.1 7.5-10.9V5.2L12 2.2Z" fill="currentColor" fill-opacity=".16" />
          <path d="m8.3 11.8 2.6 2.7 4.8-5.1" stroke-width="2.4" />
        </svg>
      </span>
      <span class="fc-action-cn" :class="{ 'is-long': meta.code === 'SECOND_CHANCE', 'is-three': meta.code === 'FLIP_THREE' }">
        <template v-if="meta.code === 'SECOND_CHANCE'"><span>第二次</span><span>机会</span></template>
        <template v-else>{{ meta.label }}</template>
      </span>
      <span class="fc-action-rule"></span>
    </template>
  </div>
</template>

<style scoped>
.flip-card {
  --cw: 84px;
  --accent: #ffd447;
  position: relative;
  flex: 0 0 auto;
  width: var(--cw);
  height: calc(var(--cw) * 1.4);
  border-radius: calc(var(--cw) * 0.105);
  border: calc(var(--cw) * 0.038) solid #17112d;
  overflow: hidden;
  user-select: none;
  isolation: isolate;
  background: #fff7e8;
  color: #17112d;
  box-shadow:
    0 calc(var(--cw) * 0.035) 0 rgba(5, 6, 18, 0.35),
    0 calc(var(--cw) * 0.09) calc(var(--cw) * 0.16) rgba(5, 6, 18, 0.26);
  transition: transform 0.2s var(--ease-out), box-shadow 0.2s var(--ease-out), filter 0.2s;
}

.flip-card::after {
  content: '';
  position: absolute;
  inset: calc(var(--cw) * 0.045);
  border-radius: calc(var(--cw) * 0.058);
  border: calc(var(--cw) * 0.018) solid var(--accent);
  opacity: 0.9;
  pointer-events: none;
  z-index: 4;
}

/* ---------------------------------------------------------------- 数字牌 */
.flip-card.is-number {
  background:
    radial-gradient(circle at 50% 42%, #fffdf6 0%, #fff7e8 52%, #fcebc9 100%);
  color: #17112d;
}

.fc-band {
  position: absolute;
  inset: 0 0 auto 0;
  height: 10.5%;
  background:
    repeating-linear-gradient(115deg, rgba(255, 255, 255, 0.24) 0 7%, transparent 7% 14%),
    var(--accent);
  z-index: 1;
}

.fc-corner {
  position: absolute;
  z-index: 3;
  font-family: var(--font-heavy);
  font-size: calc(var(--cw) * 0.2);
  line-height: 1;
  letter-spacing: -0.02em;
}

.fc-corner.tl {
  top: 14.5%;
  left: 9.5%;
}

.fc-corner.br {
  right: 9.5%;
  bottom: 9%;
  transform: rotate(180deg);
}

.fc-big {
  position: absolute;
  z-index: 2;
  top: 48%;
  left: 50%;
  transform: translate(-50%, -50%) rotate(-2deg);
  font-family: var(--font-heavy);
  font-size: calc(var(--cw) * 0.6);
  line-height: 1;
  color: var(--accent);
  -webkit-text-stroke: calc(var(--cw) * 0.022) #17112d;
  paint-order: stroke fill;
  text-shadow: calc(var(--cw) * 0.034) calc(var(--cw) * 0.04) 0 rgba(23, 17, 45, 0.2);
  letter-spacing: -0.04em;
}

.flip-card.is-lucky {
  background:
    radial-gradient(circle at 50% 42%, #fffdf3 0%, #ffefa9 50%, #ffd66b 100%);
}

.flip-card.is-lucky .fc-band {
  background:
    repeating-linear-gradient(115deg, rgba(255, 255, 255, 0.28) 0 7%, transparent 7% 14%),
    var(--accent);
}

.fc-en {
  position: absolute;
  z-index: 3;
  top: 71.5%;
  left: 50%;
  transform: translateX(-50%);
  width: 82%;
  text-align: center;
  font-family: var(--font-display);
  font-size: calc(var(--cw) * 0.066);
  letter-spacing: 0.11em;
  line-height: 1;
  color: rgba(23, 17, 45, 0.62);
  white-space: nowrap;
}

.fc-pips {
  position: absolute;
  z-index: 3;
  left: 50%;
  bottom: 10.5%;
  transform: translateX(-50%);
  display: flex;
  gap: calc(var(--cw) * 0.036);
  align-items: center;
  justify-content: center;
}

.fc-pips i {
  width: calc(var(--cw) * 0.05);
  height: calc(var(--cw) * 0.05);
  border-radius: 50%;
  background: var(--accent);
  border: calc(var(--cw) * 0.011) solid #17112d;
}

.fc-spark {
  position: absolute;
  z-index: 3;
  font-family: var(--font-display);
  line-height: 1;
  color: var(--accent);
  text-shadow: 0 0 calc(var(--cw) * 0.08) rgba(240, 68, 90, 0.5);
}

.fc-spark.s1 {
  top: 15%;
  right: 11%;
  font-size: calc(var(--cw) * 0.12);
  transform: rotate(14deg);
}

.fc-spark.s2 {
  left: 10%;
  bottom: 29%;
  font-size: calc(var(--cw) * 0.085);
  transform: rotate(-18deg);
}

.fc-spark.s3 {
  right: 10%;
  bottom: 27%;
  font-size: calc(var(--cw) * 0.11);
}

/* ---------------------------------------------------------------- 修正牌 */
.flip-card.is-modifier {
  background:
    radial-gradient(circle at 50% 44%, #5a3bb8 0%, #34217a 42%, #1b1248 78%, #110b30 100%);
  color: #ffe37a;
  border-color: #17112d;
}

.flip-card.is-modifier::after {
  border-color: rgba(255, 221, 116, 0.78);
  opacity: 0.95;
}

.fc-mod-glow {
  position: absolute;
  inset: -30%;
  background: repeating-conic-gradient(from 0deg at 50% 46%, rgba(255, 221, 116, 0.13) 0deg 9deg, transparent 9deg 18deg);
  z-index: 0;
}

.fc-corner.mod {
  color: #ffd447;
  font-size: calc(var(--cw) * 0.24);
  opacity: 0.85;
  -webkit-text-stroke: 0;
}

.fc-mod-label {
  position: absolute;
  z-index: 3;
  top: 14%;
  left: 50%;
  transform: translateX(-50%);
  font-family: var(--font-display);
  font-size: calc(var(--cw) * 0.064);
  letter-spacing: 0.18em;
  color: #ffeaa0;
  text-shadow: 0 calc(var(--cw) * 0.02) 0 rgba(0, 0, 0, 0.45);
  white-space: nowrap;
}

.fc-mod-text {
  position: absolute;
  z-index: 3;
  top: 46%;
  left: 50%;
  transform: translate(-50%, -50%) rotate(-4deg);
  font-family: var(--font-heavy);
  font-size: calc(var(--cw) * 0.49);
  line-height: 1;
  letter-spacing: -0.03em;
  color: #ffe05c;
  -webkit-text-stroke: calc(var(--cw) * 0.024) #2a0d3c;
  paint-order: stroke fill;
  text-shadow:
    calc(var(--cw) * 0.034) calc(var(--cw) * 0.04) 0 #c2331f,
    0 0 calc(var(--cw) * 0.2) rgba(255, 196, 60, 0.45);
  white-space: nowrap;
}

.fc-mod-text.is-wide {
  font-size: calc(var(--cw) * 0.385);
}

.fc-mod-star {
  position: absolute;
  z-index: 3;
  color: #ffe37a;
  line-height: 1;
  font-size: calc(var(--cw) * 0.15);
  opacity: 0.9;
}

.fc-mod-star.st1 {
  top: 22%;
  right: 12%;
}

.fc-mod-star.st2 {
  bottom: 21%;
  left: 12%;
  font-size: calc(var(--cw) * 0.11);
}

.fc-mod-rule {
  position: absolute;
  z-index: 3;
  left: 50%;
  bottom: 12.5%;
  width: 28%;
  height: calc(var(--cw) * 0.022);
  transform: translateX(-50%);
  border-radius: 99px;
  background: rgba(255, 227, 122, 0.75);
}

.flip-card.theme-x2 {
  background:
    radial-gradient(circle at 50% 44%, #ff4fb2 0%, #aa2396 38%, #4d1670 78%, #220b3d 100%);
}

.flip-card.theme-x2::after {
  border-color: rgba(255, 232, 122, 0.9);
}

.flip-card.theme-x2 .fc-mod-glow {
  background: repeating-conic-gradient(from 0deg at 50% 46%, rgba(255, 244, 180, 0.18) 0deg 9deg, transparent 9deg 18deg);
}

.flip-card.theme-x2 .fc-mod-text {
  color: #fff3a6;
  -webkit-text-stroke-color: #3c0d55;
  text-shadow:
    calc(var(--cw) * 0.034) calc(var(--cw) * 0.04) 0 #8a1b6f,
    0 0 calc(var(--cw) * 0.22) rgba(255, 150, 230, 0.6);
}

.flip-card.theme-x2 .fc-mod-star,
.flip-card.theme-x2 .fc-corner.mod,
.flip-card.theme-x2 .fc-mod-rule {
  color: #bfefff;
  background-color: currentColor;
}

.flip-card.theme-x2 .fc-mod-star,
.flip-card.theme-x2 .fc-corner.mod {
  background: none;
}

/* ---------------------------------------------------------------- 行动牌 */
.flip-card.is-action::after {
  border-color: currentColor;
  opacity: 0.32;
}

.fc-action-en {
  position: absolute;
  z-index: 3;
  top: 11%;
  left: 50%;
  transform: translateX(-50%);
  width: 88%;
  text-align: center;
  font-family: var(--font-display);
  font-size: calc(var(--cw) * 0.06);
  letter-spacing: 0.09em;
  line-height: 1;
  opacity: 0.82;
  white-space: nowrap;
}

.fc-action-icon {
  position: absolute;
  z-index: 2;
  top: 41%;
  left: 50%;
  width: calc(var(--cw) * 0.44);
  height: calc(var(--cw) * 0.44);
  transform: translate(-50%, -50%) rotate(-5deg);
  opacity: 0.92;
  filter: drop-shadow(calc(var(--cw) * 0.025) calc(var(--cw) * 0.035) 0 rgba(0, 0, 0, 0.18));
}

.fc-action-icon svg {
  width: 100%;
  height: 100%;
}

.fc-action-cn {
  position: absolute;
  z-index: 3;
  left: 50%;
  bottom: 16%;
  transform: translateX(-50%) rotate(-2deg);
  width: 92%;
  text-align: center;
  font-family: var(--font-cn);
  font-size: calc(var(--cw) * 0.27);
  line-height: 1;
  letter-spacing: 0.02em;
  white-space: nowrap;
  text-shadow: calc(var(--cw) * 0.025) calc(var(--cw) * 0.03) 0 rgba(255, 255, 255, 0.35);
}

.fc-action-cn.is-three {
  font-size: calc(var(--cw) * 0.245);
}

.fc-action-cn.is-long {
  bottom: 10.5%;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: calc(var(--cw) * 0.015);
  font-size: calc(var(--cw) * 0.21);
  line-height: 1;
  letter-spacing: 0.04em;
}

.fc-action-rule {
  position: absolute;
  left: 12%;
  right: 12%;
  bottom: 7.5%;
  height: calc(var(--cw) * 0.03);
  border-radius: 99px;
  background: currentColor;
  opacity: 0.22;
  z-index: 2;
}

.theme-freeze {
  background:
    radial-gradient(circle at 50% 38%, #f4fdff 0%, #b9ecff 42%, #6ac9f6 100%);
  color: #083a66;
}

.theme-flip3 {
  background:
    radial-gradient(circle at 50% 38%, #fff7c4 0%, #ffd052 46%, #ff9a27 100%);
  color: #43210a;
}

.theme-second {
  background:
    radial-gradient(circle at 50% 38%, #e9fff2 0%, #96efba 46%, #35c586 100%);
  color: #0a3f2c;
}

.theme-freeze .fc-action-icon {
  color: #0b7fbd;
}

.theme-flip3 .fc-action-icon {
  color: #d84a13;
}

.theme-second .fc-action-icon {
  color: #0c7d56;
}

/* ---------------------------------------------------------------- 牌背 */
.flip-card.is-back {
  background:
    radial-gradient(circle at 50% 34%, #ff745f 0%, #e4334f 48%, #a51f3e 100%);
  border-color: #17112d;
  color: #ffe9c6;
  box-shadow:
    0 calc(var(--cw) * 0.035) 0 rgba(5, 6, 18, 0.4),
    0 calc(var(--cw) * 0.09) calc(var(--cw) * 0.16) rgba(5, 6, 18, 0.28);
}

.flip-card.is-back::after {
  display: none;
}

.fc-back-pattern {
  position: absolute;
  inset: 0;
  background-image:
    repeating-linear-gradient(45deg, rgba(255, 255, 255, 0.09) 0 2px, transparent 2px 8px),
    repeating-linear-gradient(-45deg, rgba(20, 6, 26, 0.12) 0 2px, transparent 2px 8px);
}

.fc-back-frame {
  position: absolute;
  inset: 7.5%;
  display: flex;
  align-items: center;
  justify-content: center;
  border: calc(var(--cw) * 0.024) solid rgba(255, 233, 198, 0.9);
  border-radius: calc(var(--cw) * 0.065);
  background:
    radial-gradient(circle at 50% 50%, rgba(255, 212, 71, 0.34) 0%, rgba(255, 212, 71, 0.06) 42%, transparent 64%);
  box-shadow: inset 0 0 0 calc(var(--cw) * 0.02) rgba(70, 10, 36, 0.42);
}

.fc-back-mark {
  display: flex;
  align-items: baseline;
  font-family: var(--font-heavy);
  font-size: calc(var(--cw) * 0.4);
  line-height: 1;
  letter-spacing: -0.06em;
  color: #ffe8b8;
  text-shadow:
    calc(var(--cw) * 0.028) calc(var(--cw) * 0.032) 0 #77142f,
    0 0 calc(var(--cw) * 0.1) rgba(255, 212, 71, 0.35);
  transform: rotate(-7deg);
}

.fc-back-mark span {
  color: #ffd447;
  margin-left: calc(var(--cw) * 0.025);
}

.fc-back-diamond {
  position: absolute;
  width: calc(var(--cw) * 0.062);
  height: calc(var(--cw) * 0.062);
  background: #ffe2a6;
  transform: rotate(45deg);
  opacity: 0.8;
}

.fc-back-diamond.d1 {
  top: 7%;
  left: 7%;
}

.fc-back-diamond.d2 {
  top: 7%;
  right: 7%;
}

.fc-back-diamond.d3 {
  bottom: 7%;
  left: 7%;
}

.fc-back-diamond.d4 {
  bottom: 7%;
  right: 7%;
}
</style>
