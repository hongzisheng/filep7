<script setup>
import { computed } from 'vue'
import FlipCard from './FlipCard.vue'
import PlayerAvatar from './PlayerAvatar.vue'
import ChatBubble from './ChatBubble.vue'
import { scoreBreakdownText, statusInfo } from '../game/cards'

const props = defineProps({
  player: { type: Object, required: true },
  viewerIdx: { type: Number, default: null },
  variant: { type: String, default: 'opponent' }, // opponent | viewer
  size: { type: String, default: 'md' }, // sm | md | lg
  hiddenCards: { type: Array, default: () => [] }, // 正在飞入动画中的牌码，落地前不显示
  speech: { type: Object, default: null }, // 该玩家最近一条对局聊天，用于人物说话气泡
  shield: { type: Boolean, default: false }, // 第二次机会保护罩
  shieldBurst: { type: Boolean, default: false }, // 保护罩被炸弹炸掉
})

const hiddenSet = computed(() => new Set(props.hiddenCards || []))
const visibleNumbers = computed(() => (props.player.numbers || []).filter((n) => !hiddenSet.value.has(`N${n}`)))
const visibleModifiers = computed(() => (props.player.modifiers || []).filter((m) => !hiddenSet.value.has(m)))
const incomingNumbers = computed(() => props.hiddenCards.filter((c) => String(c).startsWith('N')))
const incomingModifiers = computed(() => props.hiddenCards.filter((c) => !String(c).startsWith('N')))
const isMe = computed(() => props.viewerIdx !== null && props.player.seat === props.viewerIdx)
const status = computed(() => statusInfo(props.player))
const hasCards = computed(() => props.player.numbers.length > 0 || props.player.modifiers.length > 0 || props.player.second_chance)
const scoreTip = computed(() => {
  if (props.player.status === 'busted') return '已爆牌，本轮得分清零'
  return `本轮牌面：${scoreBreakdownText(props.player.breakdown)} = ${props.player.round_score} 分`
})
</script>

<template>
  <section
    class="player-seat"
    :data-seat="player.seat"
    :class="[
      `variant-${variant}`,
      `size-${size}`,
      `tone-${status.tone}`,
      {
        'is-me': isMe,
        'is-current': player.is_current && player.active,
        'is-busted': player.status === 'busted',
        'is-frozen': player.frozen || player.status === 'frozen',
      },
    ]"
  >
    <div class="seat-body">
      <div class="seat-head">
        <div class="seat-id">
          <div class="avatar-wrap">
            <PlayerAvatar
              :player="player"
              :avatar="player.avatar"
              :name="player.name"
              :seat="player.seat"
              :is-ai="player.is_ai"
              :size="size"
            />
            <span v-if="player.is_dealer" class="dealer-chip" title="本轮发牌员">庄</span>
            <div v-if="shield || shieldBurst" class="avatar-shield" :class="{ bursting: shieldBurst }" aria-hidden="true">
              <span class="as-dome"></span>
              <span v-if="shieldBurst" class="as-bomb">💣</span>
              <span v-if="shieldBurst" class="as-blast"></span>
            </div>
            <div v-if="speech" class="seat-speech">
              <div class="ss-name">{{ speech.sender_name }}</div>
              <ChatBubble :text="speech.text" :bubble="speech.bubble" :mine="false" />
            </div>
          </div>
          <div class="name-block">
            <div class="name-line">
              <b class="pname" :title="player.name">{{ player.name }}</b>
              <span v-if="isMe" class="you-tag">你</span>
              <span v-if="player.is_ai" class="ai-tag">AI</span>
              <span v-if="player.is_dealer" class="role-tag">发牌员</span>
            </div>
            <div class="score-line" :title="scoreTip">
              <span class="total-label">总分</span>
              <b class="total-num">{{ player.total }}</b>
              <span class="round-pill" :class="{ zero: player.round_score === 0, burst: player.status === 'busted' }">
                本轮 +{{ player.round_score }}
              </span>
            </div>
          </div>
        </div>
        <div class="status-stamp" :class="`stamp-${status.tone}`">
          <i v-if="player.is_current && player.active" class="live-dot"></i>
          {{ status.label }}
        </div>
      </div>

      <div class="seat-hand" :class="{ 'is-empty': !hasCards }">
        <template v-if="hasCards">
          <div v-if="visibleModifiers.length || incomingModifiers.length || player.second_chance" class="mods-row">
            <FlipCard
              v-for="(m, i) in visibleModifiers"
              :key="`m-${m}`"
              :card="m"
              size="var(--mod-cw, 38px)"
              class="hand-card mod-card"
              :style="{ '--i': i }"
            />
            <span
              v-for="code in incomingModifiers"
              :key="`land-m-${code}`"
              class="fly-land-marker mod-marker"
              :data-card="code"
              aria-hidden="true"
            ></span>
            <span v-if="player.second_chance" class="sc-chip" title="第二次机会：可挡下一次重复数字，并锁定当前分数">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.6 5 5.4v5.3c0 4.3 2.8 7.4 7 9.7 4.2-2.3 7-5.4 7-9.7V5.4z" fill="currentColor" fill-opacity=".2" /><path d="m8.6 11.6 2.4 2.4 4.4-4.7" /></svg>
              第二次机会
            </span>
          </div>
          <TransitionGroup v-if="visibleNumbers.length || incomingNumbers.length" name="card-in" tag="div" class="nums-row">
            <FlipCard
              v-for="(n, i) in visibleNumbers"
              :key="`n-${n}`"
              :card="`N${n}`"
              size="var(--num-cw, 54px)"
              class="hand-card num-card"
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
          <div v-else-if="variant === 'viewer'" class="mods-only-hint">
            只有修正卡也能停牌计分，翻到数字牌才会计入数字
          </div>
        </template>

        <div v-else class="hand-empty">
          <template v-if="player.status === 'busted'">
            <span class="empty-icon">💥</span>
            <span class="empty-text">爆牌出局 · 本轮 0 分</span>
          </template>
          <template v-else-if="player.frozen || player.status === 'frozen'">
            <span class="empty-icon">❄</span>
            <span class="empty-text">被冻结 · 下次行动跳过</span>
          </template>
          <template v-else>
            <span class="ghost-card" aria-hidden="true"></span>
            <span class="empty-text">{{ player.status === 'active' ? '等待起始牌…' : '本轮没有手牌' }}</span>
          </template>
        </div>
      </div>
    </div>

    <div v-if="variant === 'viewer'" class="seat-controls">
      <slot name="controls"></slot>
    </div>
  </section>
</template>

<style scoped>
.player-seat {
  --num-cw: 54px;
  --mod-cw: 38px;
  position: relative;
  display: flex;
  align-items: stretch;
  gap: 18px;
  padding: 16px 18px;
  border-radius: 22px;
  background: linear-gradient(170deg, rgba(27, 37, 86, 0.92) 0%, rgba(14, 20, 48, 0.94) 100%);
  border: 1.5px solid rgba(255, 255, 255, 0.13);
  box-shadow: 0 14px 32px rgba(0, 0, 0, 0.34), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  transition: border-color 0.25s, box-shadow 0.25s, opacity 0.25s, background 0.25s, transform 0.25s;
  min-width: 0;
}

.player-seat.size-sm {
  --num-cw: 40px;
  --mod-cw: 30px;
  padding: 13px 13px 14px;
  border-radius: 19px;
}

.player-seat.size-lg {
  --num-cw: clamp(46px, 4.3vw, 62px);
  --mod-cw: clamp(33px, 2.9vw, 42px);
  padding: 16px 20px;
  border-radius: 24px;
  background:
    radial-gradient(80% 120% at 0% 0%, rgba(255, 212, 71, 0.1), transparent 50%),
    linear-gradient(170deg, rgba(28, 39, 92, 0.96) 0%, rgba(13, 19, 47, 0.97) 100%);
}

.seat-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.variant-viewer .seat-body {
  flex-direction: row;
  align-items: center;
  gap: 18px;
}

.seat-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.variant-viewer .seat-head {
  flex: 0 0 auto;
  width: 224px;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
}

.seat-id {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.avatar-wrap {
  position: relative;
  flex-shrink: 0;
}

/* 头像保护罩（移动端立绘隐藏时仍能直观看到第二次机会与炸罩效果） */
.avatar-shield {
  position: absolute;
  inset: -5px;
  z-index: 6;
  pointer-events: none;
  display: grid;
  place-items: center;
}

.as-dome {
  position: absolute;
  inset: 0;
  border-radius: 50%;
  border: 2px solid rgba(150, 240, 255, 0.9);
  background: radial-gradient(circle at 35% 30%, rgba(235, 255, 255, 0.36), rgba(90, 210, 255, 0.22) 60%, rgba(140, 130, 255, 0.32));
  box-shadow: 0 0 12px rgba(110, 228, 255, 0.65), inset 0 0 8px rgba(255, 255, 255, 0.35);
  animation: avatarShieldFloat 2.4s ease-in-out infinite;
}

.avatar-shield.bursting .as-dome {
  animation: avatarShieldBurst 0.85s ease-out 0.35s both;
}

.as-bomb {
  position: relative;
  font-size: 22px;
  line-height: 1;
  animation: avatarBombDrop 0.45s ease-in both;
  filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.55));
}

.as-blast {
  position: absolute;
  inset: -10px;
  border-radius: 50%;
  background: radial-gradient(circle, #fff8bf 0%, #ffc14e 28%, #ff6b34 55%, transparent 78%);
  opacity: 0;
  animation: avatarBlast 0.55s ease-out 0.35s both;
}

@keyframes avatarShieldFloat {
  0%, 100% { transform: scale(1); opacity: 0.95; }
  50% { transform: scale(1.04); opacity: 1; }
}

@keyframes avatarBombDrop {
  0% { opacity: 0; transform: translateY(-26px) rotate(-25deg) scale(0.6); }
  70% { opacity: 1; transform: translateY(2px) rotate(15deg) scale(1.15); }
  100% { opacity: 0; transform: translateY(4px) rotate(25deg) scale(1.3); }
}

@keyframes avatarBlast {
  0% { opacity: 0; transform: scale(0.2); }
  25% { opacity: 1; transform: scale(1.1); }
  100% { opacity: 0; transform: scale(2.2); }
}

@keyframes avatarShieldBurst {
  0% { opacity: 1; filter: brightness(2); transform: scale(1); }
  100% { opacity: 0; transform: scale(1.6); }
}

/* 移动端角色立绘隐藏时，说话气泡挂在头像上方，保证任何屏幕都能看到是谁在说话 */
.seat-speech {
  display: none;
  position: absolute;
  left: 50%;
  bottom: calc(100% + 6px);
  transform: translateX(-50%);
  z-index: 60;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  width: max-content;
  max-width: 180px;
  pointer-events: none;
  animation: seatSpeechPop 0.25s var(--ease-pop) both;
}

.ss-name {
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(10, 14, 36, 0.9);
  border: 1px solid rgba(255, 212, 71, 0.4);
  color: #ffe9a8;
  font-size: 10px;
  font-weight: 800;
  white-space: nowrap;
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.seat-speech :deep(.chat-bubble) { padding: 4px 8px; font-size: 12px; line-height: 1.35; }
.seat-speech .chat-bubble-wrap { max-width: 180px; }

@keyframes seatSpeechPop {
  0% { opacity: 0; transform: translateX(-50%) translateY(6px) scale(0.9); }
  100% { opacity: 1; transform: translateX(-50%) translateY(0) scale(1); }
}

@media (max-width: 760px) {
  .seat-speech { display: flex; }
}

.avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  overflow: hidden;
  border: 2px solid rgba(255, 255, 255, 0.3);
  font-size: 25px;
  line-height: 1;
  box-shadow: 0 5px 12px rgba(0, 0, 0, 0.3);
  background: linear-gradient(160deg, #2e3d7d, #1a2454);
}

.avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.avatar.human {
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 58%, #a44bff);
  font-family: var(--font-cn);
  color: #fff;
  font-size: 24px;
}

.variant-viewer .avatar {
  width: 46px;
  height: 46px;
  font-size: 27px;
}

.size-sm .avatar {
  width: 36px;
  height: 36px;
  font-size: 21px;
}

.dealer-chip {
  position: absolute;
  right: -7px;
  top: -6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 21px;
  height: 21px;
  border-radius: 50%;
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  border: 1.5px solid #2a1530;
  color: #2a1530;
  font-family: var(--font-cn);
  font-size: 15px;
  font-weight: 700;
  line-height: 1;
  box-shadow: 0 2px 0 #a33a1e;
  z-index: 2;
}

.name-block {
  min-width: 0;
}

.name-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  row-gap: 3px;
}

.pname {
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 18px;
  font-weight: 800;
  color: var(--cream);
  line-height: 1.2;
}

.you-tag {
  padding: 1px 6px;
  border-radius: 99px;
  background: var(--gold);
  color: var(--ink);
  font-size: 14px;
  font-weight: 800;
  line-height: 1.5;
}

.ai-tag {
  padding: 1px 6px;
  border-radius: 99px;
  background: rgba(69, 214, 255, 0.16);
  border: 1px solid rgba(69, 214, 255, 0.36);
  color: #9feaff;
  font-family: var(--font-display);
  font-size: 13px;
  line-height: 1.5;
}

.role-tag {
  padding: 1px 6px;
  border-radius: 99px;
  background: rgba(255, 212, 71, 0.13);
  border: 1px solid rgba(255, 212, 71, 0.28);
  color: #ffe6a0;
  font-size: 14px;
  font-weight: 700;
  line-height: 1.5;
}

.score-line {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 5px;
}

.total-label {
  font-size: 15px;
  color: var(--muted-2);
  letter-spacing: 0.05em;
}

.total-num {
  font-family: var(--font-heavy);
  font-size: 27px;
  font-weight: 400;
  line-height: 1;
  color: var(--cream);
  letter-spacing: 0.01em;
}

.round-pill {
  margin-left: 3px;
  padding: 2px 8px;
  border-radius: 99px;
  background: rgba(53, 208, 127, 0.14);
  border: 1px solid rgba(53, 208, 127, 0.32);
  color: #8df0ba;
  font-size: 14px;
  font-weight: 800;
  line-height: 1.5;
  white-space: nowrap;
}

.round-pill.zero {
  background: rgba(255, 255, 255, 0.06);
  border-color: rgba(255, 255, 255, 0.13);
  color: var(--muted);
}

.round-pill.burst {
  background: rgba(255, 77, 94, 0.16);
  border-color: rgba(255, 77, 94, 0.36);
  color: #ffb3ba;
}

.status-stamp {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
  padding: 4px 9px;
  border-radius: 9px;
  font-size: 15px;
  font-weight: 800;
  letter-spacing: 0.05em;
  line-height: 1.3;
  border: 1px solid transparent;
  white-space: nowrap;
}

.stamp-active {
  background: var(--gold);
  color: var(--ink);
  border-color: #2a1530;
  box-shadow: 0 3px 0 #a33a1e;
}

.stamp-idle {
  background: rgba(255, 255, 255, 0.06);
  color: var(--muted);
  border-color: rgba(255, 255, 255, 0.1);
}

.stamp-stayed {
  background: rgba(255, 246, 228, 0.1);
  color: #f4e8cf;
  border-color: rgba(255, 246, 228, 0.26);
}

.stamp-frozen {
  background: rgba(69, 214, 255, 0.16);
  color: #a6efff;
  border-color: rgba(69, 214, 255, 0.5);
}

.stamp-busted {
  background: var(--coral);
  color: #fff;
  border-color: #7c1630;
  box-shadow: 0 3px 0 #7c1630;
  transform: rotate(-4deg);
}

.stamp-shielded {
  background: rgba(53, 208, 127, 0.2);
  color: #a4f5c7;
  border-color: rgba(53, 208, 127, 0.5);
}

.stamp-seven {
  background: linear-gradient(180deg, #ffe46b, #ffb52e);
  color: #2a1530;
  border-color: #2a1530;
  box-shadow: 0 3px 0 #a33a1e;
}

.live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #2a1530;
  animation: pulseSoft 1.1s ease-in-out infinite;
}

/* 当前行动者高亮 */
.player-seat.is-current {
  border-color: rgba(255, 212, 71, 0.8);
  box-shadow: 0 0 0 2px rgba(255, 212, 71, 0.22), 0 16px 36px rgba(0, 0, 0, 0.4), 0 0 34px rgba(255, 212, 71, 0.16);
  animation: currentPulse 2s ease-in-out infinite;
}

@keyframes currentPulse {
  0%,
  100% {
    box-shadow: 0 0 0 2px rgba(255, 212, 71, 0.22), 0 16px 36px rgba(0, 0, 0, 0.4), 0 0 30px rgba(255, 212, 71, 0.16);
  }
  50% {
    box-shadow: 0 0 0 4px rgba(255, 212, 71, 0.36), 0 16px 36px rgba(0, 0, 0, 0.4), 0 0 52px rgba(255, 212, 71, 0.34);
  }
}

.player-seat.is-current .avatar {
  border-color: rgba(255, 212, 71, 0.9);
  animation: avatarGlow 1.8s ease-in-out infinite;
}

@keyframes avatarGlow {
  0%,
  100% {
    box-shadow: 0 5px 12px rgba(0, 0, 0, 0.3), 0 0 0 0 rgba(255, 212, 71, 0.5);
  }
  50% {
    box-shadow: 0 5px 12px rgba(0, 0, 0, 0.3), 0 0 0 7px rgba(255, 212, 71, 0);
  }
}

.player-seat.is-current::before {
  content: '';
  position: absolute;
  inset: -1.5px;
  border-radius: inherit;
  pointer-events: none;
  background: linear-gradient(120deg, transparent 20%, rgba(255, 212, 71, 0.22), transparent 80%);
  background-size: 220% 100%;
  animation: currentSweep 2.6s linear infinite;
  z-index: 0;
}

@keyframes currentSweep {
  0% {
    background-position: 120% 0;
  }
  100% {
    background-position: -120% 0;
  }
}

.player-seat > * {
  position: relative;
  z-index: 1;
}

/* 状态弱化 */
.player-seat.is-busted {
  border-color: rgba(255, 77, 94, 0.38);
  background: linear-gradient(170deg, rgba(64, 25, 48, 0.92) 0%, rgba(30, 14, 32, 0.95) 100%);
}

.player-seat.is-busted .seat-hand .hand-empty {
  color: #ffb3ba;
}

.player-seat.is-frozen {
  border-color: rgba(69, 214, 255, 0.42);
  background: linear-gradient(170deg, rgba(20, 48, 82, 0.92) 0%, rgba(12, 25, 52, 0.95) 100%);
  animation: frostSeatPulse 2.2s ease-in-out infinite;
}

@keyframes frostSeatPulse {
  0%,
  100% {
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.34), 0 0 0 0 rgba(69, 214, 255, 0);
  }
  50% {
    box-shadow: 0 14px 32px rgba(0, 0, 0, 0.34), 0 0 24px 2px rgba(69, 214, 255, 0.34);
  }
}

/* 手牌 */
.seat-hand {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.mods-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  min-height: 0;
}

.nums-row {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 6px;
  min-height: 0;
}

.variant-viewer .seat-hand {
  flex: 1;
  gap: 8px;
  justify-content: center;
}

.variant-viewer .nums-row {
  gap: 7px;
}

.hand-card {
  filter: drop-shadow(0 5px 8px rgba(0, 0, 0, 0.24));
  transition: transform 0.22s var(--ease-out), filter 0.22s;
}

/* 飞牌动画落点占位：与真实手牌等尺寸，牌落地后才替换为实牌 */
.fly-land-marker {
  display: inline-block;
  flex-shrink: 0;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px dashed rgba(255, 212, 71, 0.25);
}

.fly-land-marker.num-marker {
  width: var(--num-cw, 54px);
  height: calc(var(--num-cw, 54px) * 1.395);
}

.fly-land-marker.mod-marker {
  width: var(--mod-cw, 38px);
  height: calc(var(--mod-cw, 38px) * 1.395);
}

.num-card:hover,
.mod-card:hover {
  transform: translateY(-6px) rotate(-1.6deg) scale(1.04);
  filter: drop-shadow(0 10px 14px rgba(0, 0, 0, 0.32));
}

.mods-only-hint {
  font-size: 14px;
  color: var(--muted-2);
  line-height: 1.5;
}

/* 空手牌 */
.hand-empty {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 62px;
  padding: 4px 0;
  color: var(--muted-2);
  font-size: 15px;
}

.variant-viewer .hand-empty {
  min-height: 78px;
}

.empty-icon {
  font-size: 27px;
  line-height: 1;
}

.empty-text {
  font-weight: 600;
  letter-spacing: 0.02em;
}

.ghost-card {
  display: inline-block;
  width: 40px;
  height: 56px;
  border-radius: 7px;
  border: 1.5px dashed rgba(255, 255, 255, 0.22);
  background: rgba(255, 255, 255, 0.03);
  flex-shrink: 0;
  animation: pulseSoft 2.4s ease-in-out infinite;
}

/* 第二次机会护盾 */
.sc-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: calc(var(--mod-cw, 38px) * 1.02);
  padding: 0 9px 0 7px;
  border-radius: 9px;
  background: linear-gradient(180deg, rgba(53, 208, 127, 0.24), rgba(20, 140, 95, 0.2));
  border: 1.5px solid rgba(100, 235, 170, 0.55);
  color: #b9f8d2;
  font-size: 15px;
  font-weight: 800;
  letter-spacing: 0.02em;
  white-space: nowrap;
  box-shadow: 0 3px 10px rgba(0, 0, 0, 0.22);
}

.sc-chip svg {
  width: 15px;
  height: 15px;
  color: #7cf0b2;
  flex-shrink: 0;
}

/* 入场动画 */
.card-in-enter-active {
  transition: transform 0.36s var(--ease-pop), opacity 0.26s ease;
  transition-delay: calc(var(--i, 0) * 35ms);
}

.card-in-enter-from {
  opacity: 0;
  transform: translateY(28px) scale(0.68) rotate(-5deg);
}

.card-in-leave-active {
  transition: transform 0.24s ease, opacity 0.2s ease;
  position: absolute;
  opacity: 0;
}

/* 控件插槽 */
.seat-controls {
  flex: 0 1 316px;
  min-width: 280px;
  display: flex;
  align-items: stretch;
}

/* 小尺寸（4 人局左右两侧） */
.size-sm .seat-body {
  gap: 8px;
}

.size-sm .seat-head {
  flex-wrap: wrap;
  gap: 7px;
}

.size-sm .pname {
  max-width: 96px;
  font-size: 17px;
}

.size-sm .total-num {
  font-size: 24px;
}

.size-sm .status-stamp {
  padding: 3px 7px;
  font-size: 14px;
}

.size-sm .seat-hand {
  align-items: center;
}

.size-sm .mods-row {
  justify-content: center;
}

.size-sm .nums-row {
  justify-content: center;
  gap: 5px;
}

.size-sm .hand-empty {
  justify-content: center;
  min-height: 56px;
}

.size-sm .sc-chip {
  height: 26px;
  font-size: 14px;
  padding: 0 7px;
}

@media (max-width: 1220px) {
  .variant-viewer .seat-controls {
    flex-basis: 286px;
    min-width: 250px;
  }

  .variant-viewer .seat-head {
    width: 196px;
  }
}

@media (max-width: 1090px) {
  .variant-viewer {
    flex-wrap: wrap;
  }

  .variant-viewer .seat-body {
    flex: 1 1 100%;
  }

  .variant-viewer .seat-head {
    width: auto;
    flex: 0 0 auto;
    flex-direction: row;
    align-items: center;
  }

  .variant-viewer .seat-controls {
    flex: 1 1 100%;
    min-width: 0;
  }
}

@media (max-width: 820px) {
  .player-seat,
  .player-seat.size-lg {
    --num-cw: 46px;
    --mod-cw: 33px;
    padding: 13px 13px;
    border-radius: 20px;
    gap: 12px;
  }

  .player-seat.size-sm {
    --num-cw: 36px;
    --mod-cw: 27px;
    padding: 11px 10px;
    border-radius: 17px;
  }

  .seat-body {
    gap: 8px;
  }

  .avatar {
    width: 36px;
    height: 36px;
    font-size: 21px;
  }

  .variant-viewer .avatar {
    width: 40px;
    height: 40px;
    font-size: 24px;
  }

  .pname {
    max-width: 110px;
    font-size: 17px;
  }

  .total-num {
    font-size: 24px;
  }

  .variant-viewer .seat-body {
    flex-wrap: wrap;
    gap: 10px;
  }

  .variant-viewer .seat-head {
    flex: 1 1 100%;
    width: auto;
    flex-direction: row;
    justify-content: space-between;
    align-items: center;
  }

  .variant-viewer .seat-hand {
    flex: 1 1 100%;
    justify-content: flex-start;
  }

  .nums-row {
    gap: 5px;
  }

  .variant-viewer .nums-row {
    gap: 5px;
  }

  .hand-empty {
    min-height: 52px;
  }

  .variant-viewer .hand-empty {
    min-height: 64px;
  }
}
</style>
