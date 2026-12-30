<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import SiteHeader from '../components/SiteHeader.vue'
import FlipCard from '../components/FlipCard.vue'
import { store } from '../store'
import { playSound } from '../game/audio'

const router = useRouter()
const homeEl = ref(null)
const sevenRot = ['-5deg', '2.5deg', '-2deg', '-4deg', '5deg']

// 背景星光：位置 / 闪烁时长 / 延迟 / 大小 / 颜色
const stars = [
  { x: '8%', y: '16%', t: '3.2s', d: '0s', s: '3px', c: '#fff3b0' },
  { x: '18%', y: '64%', t: '4.4s', d: '-1.2s', s: '2px', c: '#bfefff' },
  { x: '27%', y: '10%', t: '3.6s', d: '-2.1s', s: '3px', c: '#ffffff' },
  { x: '33%', y: '82%', t: '5s', d: '-0.4s', s: '2px', c: '#ffd447' },
  { x: '44%', y: '6%', t: '4.2s', d: '-2.8s', s: '2px', c: '#ffffff' },
  { x: '56%', y: '90%', t: '3.4s', d: '-1.6s', s: '3px', c: '#bfefff' },
  { x: '63%', y: '12%', t: '4.8s', d: '-3.2s', s: '2px', c: '#ffd447' },
  { x: '71%', y: '70%', t: '3.8s', d: '-0.8s', s: '3px', c: '#ffffff' },
  { x: '79%', y: '22%', t: '4.6s', d: '-2.4s', s: '2px', c: '#ffb0b8' },
  { x: '88%', y: '58%', t: '3.3s', d: '-1.9s', s: '3px', c: '#fff3b0' },
  { x: '92%', y: '34%', t: '5.2s', d: '-0.6s', s: '2px', c: '#ffffff' },
  { x: '13%', y: '40%', t: '4.1s', d: '-3.6s', s: '2px', c: '#ffd447' },
]

const continueGame = computed(() => {
  const g = store.lastGame
  if (!g || !g.id) return null
  return g
})

function onPointerMove(event) {
  if (!homeEl.value) return
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  const rect = homeEl.value.getBoundingClientRect()
  const x = (event.clientX - rect.left) / rect.width - 0.5
  const y = (event.clientY - rect.top) / rect.height - 0.5
  homeEl.value.style.setProperty('--mx', x.toFixed(3))
  homeEl.value.style.setProperty('--my', y.toFixed(3))
}

function resetPointer() {
  if (!homeEl.value) return
  homeEl.value.style.setProperty('--mx', '0')
  homeEl.value.style.setProperty('--my', '0')
}

function onStart() {
  playSound('click')
}

function openRules() {
  playSound('click')
  store.rulesOpen = true
}

function onContinue() {
  playSound('click')
  if (continueGame.value) router.push(`/game/${continueGame.value.id}`)
}
</script>

<template>
  <div ref="homeEl" class="home" @pointermove="onPointerMove" @pointerleave="resetPointer">
    <SiteHeader />

    <!-- 背景：卡牌漩涡 + 光晕 + 网格 -->
    <div class="home-bg" aria-hidden="true">
      <div class="bg-glow g1"></div>
      <div class="bg-glow g2"></div>
      <div class="bg-glow g3"></div>
      <div class="bg-grid"></div>
      <div class="bg-stars">
        <i
          v-for="(st, i) in stars"
          :key="i"
          :style="{ left: st.x, top: st.y, '--t': st.t, '--d': st.d, width: st.s, height: st.s, background: st.c }"
        ></i>
      </div>
      <div class="bg-rings">
        <span class="ring r1"></span>
        <span class="ring r2"></span>
        <span class="ring r3"></span>
      </div>
      <div class="bg-suit suit-1">♠</div>
      <div class="bg-suit suit-2">♥</div>
      <div class="bg-suit suit-3">♦</div>
      <div class="bg-suit suit-4">♣</div>

      <div class="fan-layer fan-left">
        <div class="fan-card lf1"><div class="fan-inner"><FlipCard card="N12" size="clamp(82px, 9vw, 136px)" /></div></div>
        <div class="fan-card lf2"><div class="fan-inner"><FlipCard card="N3" size="clamp(76px, 8.2vw, 122px)" /></div></div>
        <div class="fan-card lf3"><div class="fan-inner"><FlipCard card="FREEZE" size="clamp(86px, 9.4vw, 142px)" /></div></div>
        <div class="fan-card lf4"><div class="fan-inner"><FlipCard card="+6" size="clamp(70px, 7.4vw, 110px)" /></div></div>
        <div class="fan-card lf5"><div class="fan-inner"><FlipCard card="N7" size="clamp(96px, 10.2vw, 152px)" /></div></div>
        <div class="fan-card lf6"><div class="fan-inner"><FlipCard card="SECOND_CHANCE" size="clamp(82px, 8.8vw, 130px)" /></div></div>
        <div class="fan-card lf7"><div class="fan-inner"><FlipCard back size="clamp(82px, 8.8vw, 132px)" /></div></div>
      </div>

      <div class="fan-layer fan-right">
        <div class="fan-card rf1"><div class="fan-inner"><FlipCard card="N9" size="clamp(80px, 8.8vw, 132px)" /></div></div>
        <div class="fan-card rf2"><div class="fan-inner"><FlipCard card="FLIP_THREE" size="clamp(84px, 9vw, 134px)" /></div></div>
        <div class="fan-card rf3"><div class="fan-inner"><FlipCard card="X2" size="clamp(92px, 9.8vw, 146px)" /></div></div>
        <div class="fan-card rf4"><div class="fan-inner"><FlipCard card="+10" size="clamp(70px, 7.4vw, 110px)" /></div></div>
        <div class="fan-card rf5"><div class="fan-inner"><FlipCard card="N5" size="clamp(96px, 10.2vw, 152px)" /></div></div>
        <div class="fan-card rf6"><div class="fan-inner"><FlipCard back size="clamp(82px, 8.8vw, 130px)" /></div></div>
        <div class="fan-card rf7"><div class="fan-inner"><FlipCard card="N11" size="clamp(78px, 8.4vw, 124px)" /></div></div>
      </div>

      <div class="bg-vignette"></div>
    </div>

    <!-- 主视觉 -->
    <main class="hero">
      <div class="hero-kicker">
        <span class="k-dot"></span>
        <span>94 张牌</span><i>·</i><span>2–4 人</span><i>·</i><span>抽光即终局</span>
      </div>

      <h1 class="logo" aria-label="Flip Seven 七连翻">
        <span class="logo-flip" aria-hidden="true">
          <span v-for="(ch, i) in 'FLIP'" :key="i" class="lf-letter" :style="{ '--i': i }">{{ ch }}</span>
        </span>
        <span class="logo-seven" aria-hidden="true">
          <span v-for="(ch, i) in 'SEVEN'" :key="i" class="ls-letter" :style="{ '--i': i, '--rot': sevenRot[i] }">{{ ch }}</span>
          <span class="logo-spark sp1">✦</span>
          <span class="logo-spark sp2">★</span>
          <span class="logo-spark sp3">✦</span>
        </span>
      </h1>

      <div class="hero-cn" aria-hidden="true">
        <span class="cn-line"></span>
        <span class="cn-char">七</span>
        <i class="cn-diamond">◆</i>
        <span class="cn-char">连</span>
        <i class="cn-diamond">◆</i>
        <span class="cn-char">翻</span>
        <span class="cn-line"></span>
      </div>

      <p class="hero-tagline">
        翻牌、叠分、赌一把——集齐七张不同数字，<em>全场为你爆炸。</em>
      </p>

      <div class="hero-cta">
        <RouterLink to="/play" class="btn btn-lg btn-primary start-btn" @click="onStart">
          <span>开始游戏</span>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
        </RouterLink>
        <button class="btn btn-lg btn-ghost rules-btn" type="button" @click="openRules">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z" /><path d="M4 5.5v16M8 7.5h8M8 11h6" /></svg>
          玩法规则
        </button>
      </div>

      <div class="hero-sub">
        <template v-if="!store.user">
          <span class="sub-bean">🫘</span>
          <span>每日首次登录自动领 <b>200</b> 豆子，牌局夺冠再分奖池</span>
        </template>
        <template v-else>
          <span class="sub-bean">🫘</span>
          <span>欢迎回来，<b>{{ store.user.nickname }}</b> · 当前 <b>{{ store.user.beans }}</b> 豆子</span>
        </template>
      </div>

      <button v-if="continueGame" class="continue-link" type="button" @click="onContinue">
        <span class="continue-dot"></span>
        继续上局 · {{ continueGame.label || '未完的对局' }}
        <span class="arr">→</span>
      </button>
    </main>

    <footer class="home-foot" aria-hidden="true">
      <div class="foot-item"><b>94</b><span>张牌 · 不洗回</span></div>
      <i class="foot-sep"></i>
      <div class="foot-item"><b>7</b><span>张不同数字 · +15 分</span></div>
      <i class="foot-sep"></i>
      <div class="foot-item"><b>×2</b><span>只翻倍基础数字</span></div>
      <i class="foot-sep"></i>
      <div class="foot-item"><b>+200</b><span>每日登录豆子</span></div>
    </footer>
  </div>
</template>

<style scoped>
.home {
  --mx: 0;
  --my: 0;
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  min-height: 100dvh;
  padding: 104px 20px 74px;
  overflow: hidden;
  background: #080b20;
  color: var(--cream);
  isolation: isolate;
}

/* ---------------------------------------------------------------- 背景 */
.home-bg {
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  background:
    radial-gradient(ellipse 80% 65% at 50% 42%, #1c2259 0%, #10163b 45%, #070a1e 100%);
}

.bg-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(90px);
  opacity: 0.55;
  animation: glowBreath 9s ease-in-out infinite;
}

.bg-glow.g1 {
  width: 46vw;
  height: 46vw;
  left: -12vw;
  top: -10vw;
  background: radial-gradient(circle, rgba(255, 77, 94, 0.65), transparent 68%);
}

.bg-glow.g2 {
  width: 44vw;
  height: 44vw;
  right: -12vw;
  top: 6vw;
  background: radial-gradient(circle, rgba(69, 214, 255, 0.5), transparent 68%);
}

.bg-glow.g3 {
  width: 56vw;
  height: 34vw;
  left: 22vw;
  bottom: -18vw;
  background: radial-gradient(circle, rgba(123, 92, 255, 0.55), transparent 68%);
  animation-duration: 12s;
  animation-delay: -5s;
}

.bg-glow.g2 {
  animation-duration: 11s;
  animation-delay: -3s;
}

.bg-stars {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.bg-stars i {
  position: absolute;
  border-radius: 50%;
  opacity: 0.25;
  box-shadow: 0 0 10px 2px rgba(255, 255, 255, 0.4);
  animation: starTwinkle var(--t, 4s) ease-in-out var(--d, 0s) infinite;
}

.bg-grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(255, 255, 255, 0.055) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.055) 1px, transparent 1px);
  background-size: 56px 56px;
  mask-image: radial-gradient(ellipse 72% 68% at 50% 48%, black 15%, transparent 78%);
  -webkit-mask-image: radial-gradient(ellipse 72% 68% at 50% 48%, black 15%, transparent 78%);
  opacity: 0.85;
  animation: gridPan 28s linear infinite;
}

@keyframes gridPan {
  to {
    background-position: 56px 56px, 56px 56px;
  }
}

.bg-rings {
  position: absolute;
  left: 50%;
  top: 46%;
  width: min(820px, 78vw);
  aspect-ratio: 1;
  transform: translate(-50%, -50%);
}

.ring {
  position: absolute;
  border-radius: 50%;
  left: 50%;
  top: 50%;
}

.ring.r1 {
  width: 100%;
  height: 100%;
  border: 1px dashed rgba(255, 255, 255, 0.13);
  animation: spinSlow 90s linear infinite;
}

.ring.r2 {
  width: 72%;
  height: 72%;
  transform: translate(-50%, -50%);
  border: 1px solid rgba(255, 212, 71, 0.13);
  box-shadow: 0 0 80px rgba(255, 212, 71, 0.05) inset;
}

.ring.r3 {
  width: 112%;
  height: 112%;
  transform: translate(-50%, -50%);
  border: 1px dashed rgba(69, 214, 255, 0.09);
  animation: spinSlow 130s linear infinite reverse;
}

.bg-suit {
  position: absolute;
  font-size: clamp(70px, 9vw, 130px);
  color: rgba(255, 255, 255, 0.045);
  line-height: 1;
  user-select: none;
  transform: rotate(var(--r, 0deg));
  animation: suitSway 11s ease-in-out infinite;
}

@keyframes suitSway {
  0%,
  100% {
    transform: rotate(var(--r, 0deg)) translateY(0);
  }
  50% {
    transform: rotate(calc(var(--r, 0deg) + 3deg)) translateY(-18px);
  }
}

.suit-1 {
  left: 7%;
  bottom: 8%;
  --r: -18deg;
}

.suit-2 {
  right: 8%;
  bottom: 11%;
  --r: 14deg;
  color: rgba(255, 77, 94, 0.09);
  animation-delay: -3s;
}

.suit-3 {
  left: 40%;
  top: 5%;
  font-size: 64px;
  --r: 9deg;
  color: rgba(255, 212, 71, 0.07);
  animation-duration: 9s;
  animation-delay: -6s;
}

.suit-4 {
  right: 34%;
  bottom: 4%;
  font-size: 71px;
  --r: -12deg;
  animation-delay: -8s;
}

/* 扇形卡牌 */
.fan-layer {
  position: absolute;
  top: 50%;
  width: 38vw;
  max-width: 560px;
  height: 96vh;
  max-height: 940px;
  transform: translate3d(calc(var(--mx) * -22px), calc(-50% + var(--my) * 16px), 0);
  transition: transform 0.35s ease-out;
  will-change: transform;
}

.fan-left {
  left: -5vw;
}

.fan-right {
  right: -5vw;
}

.fan-card {
  position: absolute;
  filter: drop-shadow(0 22px 26px rgba(0, 0, 0, 0.42));
  transition: transform 0.3s var(--ease-out);
}

.fan-right .fan-card {
  transform: translate3d(calc(var(--mx) * 26px), calc(var(--my) * 18px), 0);
}

.fan-left .fan-card {
  transform: translate3d(calc(var(--mx) * 18px), calc(var(--my) * 14px), 0);
}

.fan-inner {
  animation: cardBob 6.4s ease-in-out infinite;
}

@keyframes cardBob {
  0%,
  100% {
    transform: translateY(0) rotate(0.01deg);
  }
  50% {
    transform: translateY(-13px) rotate(-1.2deg);
  }
}

/* 左侧卡牌定位 */
.lf1 {
  left: -18%;
  top: 2%;
  rotate: -17deg;
}

.lf1 .fan-inner {
  animation-delay: -0.6s;
}

.lf2 {
  left: 19%;
  top: -2%;
  rotate: -8deg;
}

.lf2 .fan-inner {
  animation-delay: -2.1s;
  animation-duration: 7.2s;
}

.lf3 {
  left: -11%;
  top: 28%;
  rotate: -15deg;
}

.lf3 .fan-inner {
  animation-delay: -3.4s;
}

.lf4 {
  left: 37%;
  top: 15%;
  rotate: -3deg;
}

.lf4 .fan-inner {
  animation-delay: -1.2s;
  animation-duration: 5.8s;
}

.lf5 {
  left: 7%;
  top: 47%;
  rotate: -7deg;
  z-index: 3;
}

.lf5 .fan-inner {
  animation-delay: -4.1s;
  animation-duration: 7s;
}

.lf6 {
  left: -24%;
  top: 60%;
  rotate: -24deg;
}

.lf6 .fan-inner {
  animation-delay: -2.7s;
}

.lf7 {
  left: 34%;
  top: 58%;
  rotate: 8deg;
}

.lf7 .fan-inner {
  animation-delay: -5s;
  animation-duration: 7.6s;
}

/* 右侧卡牌定位 */
.rf1 {
  right: -15%;
  top: 3%;
  rotate: 16deg;
}

.rf1 .fan-inner {
  animation-delay: -1.4s;
  animation-duration: 6.8s;
}

.rf2 {
  right: 20%;
  top: -2%;
  rotate: 8deg;
}

.rf2 .fan-inner {
  animation-delay: -3s;
}

.rf3 {
  right: -8%;
  top: 28%;
  rotate: 14deg;
}

.rf3 .fan-inner {
  animation-delay: -4.6s;
  animation-duration: 7.4s;
}

.rf4 {
  right: 39%;
  top: 16%;
  rotate: 3deg;
}

.rf4 .fan-inner {
  animation-delay: -2.2s;
  animation-duration: 6s;
}

.rf5 {
  right: 8%;
  top: 48%;
  rotate: 6deg;
  z-index: 3;
}

.rf5 .fan-inner {
  animation-delay: -5.4s;
  animation-duration: 7.2s;
}

.rf6 {
  right: -22%;
  top: 62%;
  rotate: 23deg;
}

.rf6 .fan-inner {
  animation-delay: -0.9s;
}

.rf7 {
  right: 36%;
  top: 61%;
  rotate: -8deg;
}

.rf7 .fan-inner {
  animation-delay: -3.8s;
  animation-duration: 6.6s;
}

.bg-vignette {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse 58% 54% at 50% 46%, rgba(8, 11, 32, 0.72) 0%, rgba(8, 11, 32, 0.28) 55%, transparent 78%),
    linear-gradient(180deg, rgba(8, 11, 32, 0.42) 0%, transparent 22%, transparent 70%, rgba(5, 7, 20, 0.88) 100%);
}

/* ---------------------------------------------------------------- 主内容 */
.hero {
  position: relative;
  z-index: 5;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  width: 100%;
  max-width: 1000px;
  animation: fadeUp 0.7s var(--ease-out) both;
}

.hero-kicker {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 7px 16px;
  border-radius: 999px;
  background: rgba(10, 14, 38, 0.62);
  border: 1px solid rgba(255, 255, 255, 0.14);
  color: #d6dcf6;
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.12em;
  backdrop-filter: blur(10px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.22);
}

.hero-kicker i {
  font-style: normal;
  color: rgba(255, 212, 71, 0.7);
}

.k-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--green);
  box-shadow: 0 0 0 4px rgba(53, 208, 127, 0.2);
  animation: pulseSoft 1.8s ease-in-out infinite;
}

.logo {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-top: clamp(12px, 2.4vh, 26px);
  line-height: 0.8;
  user-select: none;
}

.logo-flip {
  position: relative;
  z-index: 2;
  display: flex;
  gap: clamp(2px, 0.45vw, 7px);
  transform: rotate(-5deg) translateX(-9%);
  font-family: var(--font-display);
  font-size: clamp(2.6rem, 5.4vw, 4.9rem);
  letter-spacing: 0.015em;
  line-height: 1;
}

.lf-letter {
  display: inline-block;
  color: #fff6e4;
  -webkit-text-stroke: clamp(2px, 0.28vw, 4px) #17112d;
  paint-order: stroke fill;
  text-shadow:
    0 0.055em 0 #ffcf5a,
    0 0.105em 0 #17112d,
    0 0.15em 0.26em rgba(0, 0, 0, 0.5);
  animation: letterDrop 0.65s var(--ease-pop) both;
  animation-delay: calc(0.08s + var(--i) * 0.07s);
}

@keyframes letterDrop {
  0% {
    opacity: 0;
    transform: translateY(-34px) rotate(-8deg) scale(0.82);
  }
  100% {
    opacity: 1;
    transform: translateY(0) rotate(0) scale(1);
  }
}

.logo-seven {
  position: relative;
  z-index: 3;
  display: flex;
  align-items: flex-end;
  margin-top: clamp(-14px, -1.3vw, -6px);
  transform: rotate(-3deg);
  padding: 0 0.04em;
  animation: logoGlow 4.6s ease-in-out infinite;
}

@keyframes logoGlow {
  0%,
  100% {
    filter: drop-shadow(0 0 0 rgba(255, 212, 71, 0));
  }
  50% {
    filter: drop-shadow(0 0 24px rgba(255, 212, 71, 0.3));
  }
}

.ls-letter {
  display: inline-block;
  font-family: var(--font-heavy);
  font-size: clamp(5.5rem, 17.8vw, 13.2rem);
  font-weight: 400;
  line-height: 0.82;
  letter-spacing: -0.035em;
  color: #ffd447;
  -webkit-text-stroke: clamp(4px, 0.5vw, 9px) #17112d;
  paint-order: stroke fill;
  text-shadow:
    0 0.035em 0 #ff9a2e,
    0 0.07em 0 #f0445a,
    0 0.1em 0 #a02542,
    0 0.128em 0 #17112d,
    0 0.17em 0.2em rgba(0, 0, 0, 0.5);
  transform: rotate(var(--rot)) translateY(calc((var(--i) * 1%) - 2%));
  animation: sevenPop 0.75s var(--ease-pop) both;
  animation-delay: calc(0.24s + var(--i) * 0.075s);
}

@keyframes sevenPop {
  0% {
    opacity: 0;
    transform: translateY(42px) rotate(0deg) scale(0.72);
  }
  100% {
    opacity: 1;
    transform: rotate(var(--rot)) translateY(calc((var(--i) * 1%) - 2%)) scale(1);
  }
}

.logo-spark {
  position: absolute;
  z-index: 4;
  line-height: 1;
  color: #fff3b0;
  text-shadow: 0 0 18px rgba(255, 212, 71, 0.8);
  animation: sparkTwinkle 2.6s ease-in-out infinite;
}

.logo-spark.sp1 {
  top: -8%;
  right: -12%;
  font-size: clamp(22px, 3.2vw, 44px);
  color: #ffe46b;
}

.logo-spark.sp2 {
  bottom: 2%;
  left: -13%;
  font-size: clamp(18px, 2.6vw, 36px);
  color: #ff8a5c;
  animation-delay: -1.1s;
}

.logo-spark.sp3 {
  top: 14%;
  left: -10%;
  font-size: clamp(14px, 1.9vw, 24px);
  color: #7de7ff;
  animation-delay: -0.5s;
}

@keyframes sparkTwinkle {
  0%,
  100% {
    opacity: 0.35;
    transform: scale(0.82) rotate(0deg);
  }
  50% {
    opacity: 1;
    transform: scale(1.12) rotate(18deg);
  }
}

.hero-cn {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-top: clamp(16px, 2.6vh, 26px);
}

.cn-line {
  width: clamp(40px, 8vw, 110px);
  height: 2px;
  background: linear-gradient(90deg, transparent, rgba(255, 212, 71, 0.8));
  border-radius: 99px;
}

.hero-cn .cn-line:last-child {
  transform: scaleX(-1);
}

.cn-char {
  font-family: var(--font-cn);
  font-size: clamp(22px, 2.4vw, 30px);
  color: #ffe9a8;
  letter-spacing: 0.08em;
  text-shadow: 0 3px 0 rgba(160, 37, 66, 0.65);
}

.cn-diamond {
  font-style: normal;
  font-size: 14px;
  color: var(--coral);
  opacity: 0.9;
  animation: pulseSoft 2.2s ease-in-out infinite;
}

.hero-cn .cn-diamond:last-of-type {
  animation-delay: -1.1s;
}

.hero-tagline {
  max-width: 640px;
  margin-top: clamp(14px, 2vh, 22px);
  font-size: clamp(15px, 1.35vw, 18px);
  line-height: 1.75;
  color: #cfd6f2;
  letter-spacing: 0.02em;
}

.hero-tagline em {
  position: relative;
  z-index: 0;
  font-style: normal;
  color: var(--gold);
  font-weight: 700;
  white-space: nowrap;
}

.hero-tagline em::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 1px;
  height: 6px;
  background: linear-gradient(90deg, rgba(255, 77, 94, 0.45), rgba(255, 212, 71, 0.45));
  border-radius: 99px;
  z-index: -1;
  transform: rotate(-1deg);
  animation: underGlow 2.8s ease-in-out infinite;
}

.hero-cta {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-top: clamp(24px, 3.8vh, 40px);
}

.start-btn {
  animation: ctaGlow 2.8s ease-in-out infinite;
}

@keyframes ctaGlow {
  0%,
  100% {
    filter: drop-shadow(0 0 0 rgba(255, 212, 71, 0));
  }
  50% {
    filter: drop-shadow(0 0 16px rgba(255, 212, 71, 0.38));
  }
}

.start-btn {
  padding: 18px 40px 18px 44px;
  font-size: clamp(21px, 2vw, 26px);
  letter-spacing: 0.08em;
  border-radius: 20px;
  background: linear-gradient(180deg, #ffe873 0%, #ffbe33 55%, #ff9f1c 100%);
  overflow: hidden;
}

.start-btn::before {
  content: '';
  position: absolute;
  top: 0;
  left: -80%;
  width: 55%;
  height: 100%;
  background: linear-gradient(105deg, transparent, rgba(255, 255, 255, 0.55), transparent);
  transform: skewX(-22deg);
  animation: btnShine 3.6s ease-in-out infinite;
  pointer-events: none;
}

@keyframes btnShine {
  0%,
  55% {
    left: -80%;
  }
  85%,
  100% {
    left: 150%;
  }
}

.start-btn svg {
  width: 24px;
  height: 24px;
  position: relative;
  z-index: 1;
  transition: transform 0.2s;
}

.start-btn:hover svg {
  transform: translateX(4px);
}

.start-btn span {
  position: relative;
  z-index: 1;
}

.rules-btn {
  padding: 18px 28px;
  font-size: clamp(17px, 1.5vw, 20px);
  border-radius: 20px;
  backdrop-filter: blur(8px);
}

.rules-btn:hover {
  transform: translateY(-2px) rotate(-0.8deg) scale(1.02);
}

.rules-btn svg {
  width: 21px;
  height: 21px;
}

.hero-sub {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-top: clamp(18px, 2.8vh, 28px);
  padding: 7px 15px;
  border-radius: 999px;
  background: rgba(10, 14, 38, 0.48);
  border: 1px solid rgba(255, 255, 255, 0.09);
  color: #b9c2e6;
  font-size: 15px;
  backdrop-filter: blur(8px);
}

.hero-sub b {
  color: var(--gold);
  font-weight: 800;
}

.sub-bean {
  font-size: 18px;
  display: inline-block;
  animation: softBob 2.6s ease-in-out infinite;
}

.continue-link {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
  padding: 7px 15px;
  border-radius: 999px;
  color: var(--cyan);
  font-size: 15px;
  font-weight: 700;
  background: rgba(69, 214, 255, 0.08);
  border: 1px dashed rgba(69, 214, 255, 0.36);
  transition: background 0.18s, transform 0.18s, color 0.18s;
}

.continue-link:hover {
  background: rgba(69, 214, 255, 0.16);
  transform: translateY(-1px);
  color: #a4ecff;
}

.continue-link .arr {
  transition: transform 0.18s;
}

.continue-link:hover .arr {
  transform: translateX(3px);
}

.continue-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--cyan);
  box-shadow: 0 0 0 4px rgba(69, 214, 255, 0.16);
  animation: pulseSoft 1.6s ease-in-out infinite;
}

/* ---------------------------------------------------------------- 底部数据 */
.home-foot {
  position: absolute;
  left: 50%;
  bottom: 22px;
  z-index: 6;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  gap: clamp(12px, 2.4vw, 30px);
  white-space: nowrap;
}

.foot-item {
  display: flex;
  align-items: baseline;
  gap: 7px;
}

.foot-item b {
  font-family: var(--font-heavy);
  font-size: 24px;
  font-weight: 400;
  color: rgba(255, 214, 100, 0.9);
  letter-spacing: 0.01em;
}

.foot-item span {
  font-size: 14px;
  color: rgba(190, 199, 231, 0.72);
  letter-spacing: 0.04em;
}

.foot-sep {
  width: 1px;
  height: 16px;
  background: rgba(255, 255, 255, 0.16);
}

/* ---------------------------------------------------------------- 响应式 */
@media (max-width: 1180px) {
  .fan-layer {
    width: 42vw;
  }

  .hero {
    max-width: 840px;
  }
}

@media (max-height: 780px) and (min-width: 861px) {
  .home {
    padding-top: 92px;
    padding-bottom: 58px;
  }

  .hero-kicker {
    display: none;
  }

  .logo {
    margin-top: 0;
  }

  .logo-seven {
    margin-top: -12px;
  }

  .hero-cn {
    margin-top: 12px;
  }

  .hero-tagline {
    margin-top: 8px;
  }

  .hero-cta {
    margin-top: 18px;
  }

  .hero-sub {
    margin-top: 14px;
  }

  .home-foot {
    bottom: 12px;
  }
}

@media (max-width: 860px) {
  .home {
    padding: 92px 16px 70px;
    justify-content: flex-start;
    padding-top: 15vh;
  }

  .fan-layer {
    width: 62vw;
    height: 58vh;
    max-width: none;
    opacity: 0.85;
  }

  .fan-left {
    left: -20vw;
    top: 26%;
  }

  .fan-right {
    right: -20vw;
    top: 64%;
  }

  .fan-layer .fan-card {
    scale: 0.72;
    transform-origin: center;
  }

  /* 移动端只保留 4 张卡，避免拥挤 */
  .lf2,
  .lf4,
  .lf6,
  .rf1,
  .rf4,
  .rf7 {
    display: none;
  }

  .lf1 {
    left: -12%;
    top: 0;
  }

  .lf3 {
    left: 18%;
    top: 16%;
  }

  .lf5 {
    left: -4%;
    top: 32%;
  }

  .lf7 {
    left: 34%;
    top: 28%;
  }

  .rf2 {
    right: 20%;
    top: 2%;
  }

  .rf3 {
    right: -6%;
    top: 16%;
  }

  .rf5 {
    right: 22%;
    top: 30%;
  }

  .rf6 {
    right: -12%;
    top: 34%;
  }

  .bg-vignette {
    background:
      radial-gradient(ellipse 68% 46% at 50% 42%, rgba(8, 11, 32, 0.84) 0%, rgba(8, 11, 32, 0.46) 58%, transparent 82%),
      linear-gradient(180deg, rgba(8, 11, 32, 0.3) 0%, transparent 22%, transparent 72%, rgba(5, 7, 20, 0.9) 100%);
  }

  .hero {
    max-width: 620px;
  }

  .logo-seven {
    margin-top: -10px;
  }

  .logo-spark.sp1 {
    right: -6%;
  }

  .logo-spark.sp2 {
    left: -7%;
  }

  .logo-spark.sp3 {
    left: -5%;
  }

  .hero-cta {
    flex-direction: column;
    gap: 18px;
    width: 100%;
    max-width: 340px;
  }

  .start-btn,
  .rules-btn {
    width: 100%;
  }

  .home-foot {
    position: relative;
    left: auto;
    bottom: auto;
    transform: none;
    margin-top: 42px;
    flex-wrap: wrap;
    justify-content: center;
    row-gap: 8px;
    white-space: normal;
  }

  .foot-sep {
    display: none;
  }

  .foot-item:nth-child(n + 3) {
    display: none;
  }
}

@media (max-width: 480px) {
  .home {
    padding-top: 16vh;
    padding-left: 14px;
    padding-right: 14px;
  }

  .hero-kicker {
    font-size: 15px;
    padding: 6px 12px;
    letter-spacing: 0.06em;
  }

  .logo-seven {
    margin-top: -8px;
    transform: rotate(-2.5deg);
  }

  .logo-flip {
    transform: rotate(-4deg) translateX(-7%);
  }

  .hero-cn {
    gap: 9px;
  }

  .cn-line {
    width: 34px;
  }

  .hero-tagline {
    font-size: 17px;
    padding: 0 4px;
  }

  .hero-sub {
    font-size: 14px;
    text-align: center;
    line-height: 1.5;
  }

  .start-btn {
    padding: 16px 28px;
    font-size: 26px;
  }

  .rules-btn {
    padding: 14px 22px;
    font-size: 20px;
  }

  .fan-left {
    top: 24%;
    left: -30vw;
  }

  .fan-right {
    top: 68%;
    right: -28vw;
  }

  .fan-layer {
    opacity: 0.72;
  }
}

@media (max-height: 720px) and (max-width: 860px) {
  .home {
    padding-top: 92px;
  }

  .hero-kicker {
    display: none;
  }
}
</style>
