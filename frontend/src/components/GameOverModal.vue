<script setup>
import { computed } from 'vue'
import { avatarText, isImageAvatar } from '../game/cards'

const props = defineProps({
  open: { type: Boolean, default: false },
  state: { type: Object, required: true },
  viewerIdx: { type: Number, default: null },
  viewer: { type: Object, default: null },
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['rematch', 'home'])

const COLORS = ['#ffd447', '#ff4d5e', '#45d6ff', '#35d07f', '#ff4fa3', '#9b6bff', '#ff9f1c']
const confetti = Array.from({ length: 34 }, (_, i) => ({
  id: i,
  left: `${(i * 37 + 11) % 100}%`,
  delay: `${((i * 13) % 40) / 10}s`,
  duration: `${3.2 + ((i * 7) % 25) / 10}s`,
  color: COLORS[i % COLORS.length],
  rot: `${(i * 47) % 360}deg`,
  round: i % 3 === 0,
  size: 6 + (i % 4) * 2,
}))

const settlement = computed(() => props.state.settlement || { winners: [], prize_pool: 0, prize_per_winner: 0, awarded: [] })
const winners = computed(() => settlement.value.winners || [])
const anyAiWinner = computed(() => winners.value.some((w) => w.is_ai))
const viewerWon = computed(() => winners.value.some((w) => w.player_idx === props.viewerIdx))
const viewerAward = computed(() => (settlement.value.awarded || []).find((a) => a.player_idx === props.viewerIdx) || null)
const viewerRank = computed(() => (settlement.value.rank_changes || []).find((c) => c.player_idx === props.viewerIdx) || null)
const viewerPlayer = computed(() => props.state.players?.[props.viewerIdx] || null)
const winnerNames = computed(() => winners.value.map((w) => w.name).join('、'))
const totalHumans = computed(() => (props.state.players || []).filter((p) => !p.is_ai).length)
const hasAi = computed(() => (props.state.players || []).some((p) => p.is_ai))
const signed = (n) => (n > 0 ? `+${n}` : n < 0 ? `${n}` : '0')

const headline = computed(() => {
  if (viewerWon.value) return winners.value.length > 1 ? '并列冠军，豆子平分！' : '你赢了！全场为你爆炸！'
  if (anyAiWinner.value && totalHumans.value === 1) return 'AI 略胜一筹，下局翻回来！'
  if (winnerNames.value) return `${winnerNames.value} 拿下本局`
  return '终局结算'
})

const subline = computed(() => {
  if (viewerAward.value?.forfeited) return '连续托管超过 3 次，本局豆子、胜点、胜场与好感度均不结算。'
  if (hasAi.value) return '本局有 AI 参与，豆子与段位均不发生变化。'
  if (viewerAward.value) return `豆子 ${signed(viewerAward.value.amount)}，胜点 ${viewerRank.value ? signed(viewerRank.value.gain) : '0'}，已结算。`
  if (viewerPlayer.value) return `你以 ${viewerPlayer.value.total} 分结束本局。`
  return ''
})

const standings = computed(() => {
  const list = [...(props.state.players || [])]
  list.sort((a, b) => b.total - a.total || a.seat - b.seat)
  let lastScore = null
  let lastRank = 0
  return list.map((p, i) => {
    let rank = i + 1
    if (p.total === lastScore) rank = lastRank
    else {
      lastScore = p.total
      lastRank = rank
    }
    const awarded = (settlement.value.awarded || []).find((a) => a.player_idx === p.seat)
    return { ...p, rank, isWinner: p.total === settlement.value.winning_score, awarded }
  })
})

function rankLabel(rank) {
  if (rank === 1) return '🥇'
  if (rank === 2) return '🥈'
  if (rank === 3) return '🥉'
  return `#${rank}`
}

function avatarFor(p) {
  return avatarText(p.avatar, p.name, p.is_ai)
}

function hasAvatarImage(p) {
  return isImageAvatar(p.avatar)
}
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="open" class="go-backdrop" role="dialog" aria-modal="true" aria-labelledby="go-title">
        <div class="go-card" :class="{ won: viewerWon }">
          <div class="confetti-layer" aria-hidden="true">
            <i
              v-for="c in confetti"
              :key="c.id"
              class="confetti-piece"
              :class="{ round: c.round }"
              :style="{ left: c.left, width: c.size + 'px', height: (c.round ? c.size : c.size * 2) + 'px', background: c.color, animationDelay: c.delay, animationDuration: c.duration, '--rot': c.rot }"
            ></i>
          </div>

          <div class="go-hero">
            <span class="go-kicker">DECK EMPTY · FINAL RESULT</span>
            <div class="go-crown" :class="{ glow: viewerWon }">
              <svg viewBox="0 0 64 48" fill="none" aria-hidden="true">
                <path d="M7 15l11 10L32 6l14 19 11-10-5 25H12L7 15Z" fill="#ffd447" stroke="#2a1530" stroke-width="4" stroke-linejoin="round" />
                <rect x="12" y="37" width="40" height="7" rx="3" fill="#ffb52e" stroke="#2a1530" stroke-width="4" />
                <circle cx="7" cy="13" r="4.5" fill="#ff4d5e" stroke="#2a1530" stroke-width="3" />
                <circle cx="57" cy="13" r="4.5" fill="#45d6ff" stroke="#2a1530" stroke-width="3" />
                <circle cx="32" cy="5" r="4.5" fill="#ff4fa3" stroke="#2a1530" stroke-width="3" />
              </svg>
            </div>
            <h2 id="go-title">{{ headline }}</h2>
            <p class="go-sub">{{ subline }}</p>
            <div v-if="viewerAward?.forfeited" class="go-forfeit-note">
              ⚠️ 托管惩罚：连续 AI 托管超过 3 次操作，本局奖励作废
            </div>
            <div v-if="viewerRank" class="go-rank-strip" :class="{ promoted: viewerRank.promoted, won: viewerRank.won }">
              <span class="grs-icon">🏅</span>
              <span class="grs-copy">
                <b>排位胜点 {{ signed(viewerRank.gain) }}</b>
                <small v-if="viewerRank.promoted">晋级至 {{ viewerRank.after }}！</small>
                <small v-else-if="viewerRank.demoted">降至 {{ viewerRank.after }}</small>
                <small v-else-if="viewerRank.won">{{ viewerRank.streak }} 连胜</small>
                <small v-else>连胜中断</small>
              </span>
              <span class="grs-tier">{{ viewerRank.after }}</span>
            </div>

            <div class="go-winners">
              <div v-for="w in winners" :key="w.player_idx" class="go-winner">
                <span class="gw-avatar" :class="{ ai: w.is_ai }">
                  <img v-if="hasAvatarImage(w)" :src="w.avatar" :alt="w.name" />
                  <template v-else>{{ avatarFor(w) }}</template>
                </span>
                <span class="gw-text">
                  <b>{{ w.name }}<em v-if="w.player_idx === viewerIdx">你</em></b>
                  <small>冠军 · 总分 <strong>{{ w.total }}</strong></small>
                </span>
              </div>
            </div>

            <div class="prize-strip">
              <div class="ps-item">
                <span>结算方式</span>
                <b>{{ hasAi ? '含 AI' : '纯真人' }}</b>
                <small>{{ hasAi ? '豆子与段位不变' : '盈亏严格零和' }}</small>
              </div>
              <span class="ps-divider"></span>
              <div class="ps-item">
                <span>发放总额</span>
                <b><i class="bean-ico">🫘</i>{{ settlement.prize_pool }}</b>
                <small>{{ hasAi ? '本局不发放' : '与扣分总额相等' }}</small>
              </div>
              <span class="ps-divider"></span>
              <div class="ps-item highlight" :class="{ muted: !viewerAward?.amount }">
                <span>我的豆子</span>
                <b><i class="bean-ico">🫘</i>{{ viewerAward ? signed(viewerAward.amount) : '0' }}</b>
                <small v-if="viewerAward?.forfeited">托管超次，本局无奖励</small>
                <small v-else-if="hasAi">AI 参与不计豆子</small>
                <small v-else>已结算到账</small>
              </div>
            </div>
          </div>

          <div class="go-standings">
            <div class="gs-head">
              <h3>终局排名</h3>
              <span>共 {{ state.round_no }} 轮 · 94 张牌全部抽完</span>
            </div>
            <div class="gs-list">
              <div
                v-for="p in standings"
                :key="p.seat"
                class="gs-row"
                :class="{ me: p.seat === viewerIdx, winner: p.isWinner }"
              >
                <span class="gs-rank">{{ rankLabel(p.rank) }}</span>
                <span class="gs-avatar" :class="{ human: !p.is_ai }">
                  <img v-if="hasAvatarImage(p)" :src="p.avatar" :alt="p.name" />
                  <template v-else>{{ avatarFor(p) }}</template>
                </span>
                <div class="gs-who">
                  <b>{{ p.name }}<em v-if="p.seat === viewerIdx">你</em><em v-if="p.is_ai" class="ai">AI</em></b>
                  <small v-if="p.isWinner">冠军 · 本轮奖池赢家</small>
                  <small v-else>第 {{ p.rank }} 名</small>
                </div>
                <div class="gs-score">
                  <b>{{ p.total }}</b>
                  <small>总分</small>
                </div>
                <div class="gs-award" :class="{ yes: p.awarded?.amount > 0, neg: p.awarded?.amount < 0, no: p.awarded?.amount === 0 || !p.awarded }">
                  <template v-if="p.awarded?.forfeited">
                    <b>托管超次</b>
                    <small>本局无奖励</small>
                  </template>
                  <template v-else-if="p.awarded && !hasAi">
                    <b>{{ signed(p.awarded.amount) }} 🫘</b>
                    <small v-if="settlement.rank_changes?.find((c) => c.player_idx === p.seat)">
                      {{ signed(settlement.rank_changes.find((c) => c.player_idx === p.seat).gain) }} 胜点
                    </small>
                  </template>
                  <template v-else-if="p.is_ai">AI 不计分</template>
                  <template v-else>0 🫘</template>
                </div>
              </div>
            </div>
          </div>

          <div class="go-foot">
            <button class="btn btn-primary go-rematch" type="button" :disabled="busy" @click="emit('rematch')">
              <svg v-if="!busy" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11a8 8 0 1 0-2.2 6.3M20 5v6h-6" /></svg>
              <span>{{ busy ? '正在开新桌…' : (state.mode === 'online' ? '再开一桌' : '再来一局') }}</span>
            </button>
            <button class="btn btn-ghost go-home" type="button" @click="emit('home')">返回首页</button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.go-backdrop {
  position: fixed;
  inset: 0;
  z-index: 260;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(4, 6, 20, 0.8);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
}

.go-card {
  position: relative;
  width: min(100%, 800px);
  max-height: calc(100dvh - 36px);
  overflow-y: auto;
  overflow-x: hidden;
  border-radius: 30px;
  background:
    radial-gradient(85% 65% at 50% 0%, rgba(255, 77, 94, 0.22), transparent 62%),
    radial-gradient(60% 50% at 100% 100%, rgba(123, 92, 255, 0.2), transparent 65%),
    linear-gradient(180deg, #1b2558 0%, #0d1334 100%);
  border: 1.5px solid rgba(255, 255, 255, 0.17);
  box-shadow: 0 40px 100px rgba(0, 0, 0, 0.7), inset 0 1px 0 rgba(255, 255, 255, 0.12);
  animation: popIn 0.36s var(--ease-pop);
}

.go-card.won {
  background:
    radial-gradient(85% 65% at 50% 0%, rgba(255, 212, 71, 0.28), transparent 62%),
    radial-gradient(60% 50% at 100% 100%, rgba(255, 77, 94, 0.22), transparent 65%),
    linear-gradient(180deg, #202a62 0%, #0e1438 100%);
  border-color: rgba(255, 212, 71, 0.45);
}

.confetti-layer {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
  z-index: 0;
}

.confetti-piece {
  position: absolute;
  top: -24px;
  border-radius: 2px;
  opacity: 0;
  animation-name: confettiFall;
  animation-timing-function: linear;
  animation-iteration-count: infinite;
}

.confetti-piece.round {
  border-radius: 50%;
}

@keyframes confettiFall {
  0% {
    transform: translateY(-10px) rotate(var(--rot));
    opacity: 0;
  }
  8% {
    opacity: 0.9;
  }
  85% {
    opacity: 0.85;
  }
  100% {
    transform: translateY(760px) translateX(36px) rotate(calc(var(--rot) + 540deg));
    opacity: 0;
  }
}

.go-hero {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 24px 28px 18px;
}

.go-kicker {
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.15em;
  color: var(--gold);
}

.go-crown {
  width: 64px;
  margin-top: 10px;
  transform: rotate(-4deg);
  filter: drop-shadow(0 8px 14px rgba(0, 0, 0, 0.35));
}

.go-crown.glow {
  animation: crownFloat 3s ease-in-out infinite;
}

@keyframes crownFloat {
  0%,
  100% {
    transform: rotate(-4deg) translateY(0);
  }
  50% {
    transform: rotate(2deg) translateY(-5px);
  }
}

.go-hero h2 {
  margin-top: 10px;
  font-family: var(--font-cn);
  font-size: clamp(28px, 4vw, 42px);
  line-height: 1.15;
  color: var(--cream);
  letter-spacing: 0.02em;
  text-shadow: 0 4px 0 rgba(0, 0, 0, 0.28);
}

.go-card.won .go-hero h2 {
  color: #ffe889;
}

.go-sub {
  margin-top: 8px;
  font-size: 16px;
  line-height: 1.65;
  color: #c6ceee;
  max-width: 540px;
}

.go-forfeit-note {
  margin-top: 8px;
  padding: 6px 14px;
  border-radius: 99px;
  font-size: 13px;
  font-weight: 800;
  color: #ffc2c9;
  background: rgba(255, 77, 94, 0.16);
  border: 1px solid rgba(255, 130, 145, 0.45);
}

.go-rank-strip {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin-top: 12px;
  padding: 8px 14px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.07);
  border: 1px solid rgba(255, 255, 255, 0.16);
  text-align: left;
}

.go-rank-strip.won {
  background: linear-gradient(90deg, rgba(255, 212, 71, 0.16), rgba(255, 122, 84, 0.12));
  border-color: rgba(255, 212, 71, 0.42);
}

.go-rank-strip.promoted {
  box-shadow: 0 0 18px rgba(255, 212, 71, 0.35);
}

.grs-icon { font-size: 22px; }
.grs-copy { display: flex; flex-direction: column; line-height: 1.25; }
.grs-copy b { font-size: 15px; color: #ffe8a8; }
.grs-copy small { font-size: 12px; color: #c6ceee; }
.grs-tier {
  padding: 4px 9px;
  border-radius: 99px;
  font-size: 13px;
  font-weight: 800;
  color: #fff3c4;
  background: rgba(255, 212, 71, 0.18);
  border: 1px solid rgba(255, 212, 71, 0.34);
}

.go-winners {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 9px;
  margin-top: 14px;
}

.go-winner {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 6px 14px 6px 6px;
  border-radius: 999px;
  background: rgba(255, 212, 71, 0.13);
  border: 1px solid rgba(255, 212, 71, 0.42);
  box-shadow: 0 5px 16px rgba(0, 0, 0, 0.22);
}

.gw-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  overflow: hidden;
  background: linear-gradient(160deg, #2e3d7d, #1a2454);
  border: 2px solid rgba(255, 255, 255, 0.3);
  font-size: 24px;
  flex-shrink: 0;
}

.gw-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.gw-avatar.ai {
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 58%, #a44bff);
  font-family: var(--font-cn);
  color: #fff;
  font-size: 20px;
}

.gw-text {
  display: flex;
  flex-direction: column;
  text-align: left;
  line-height: 1.25;
}

.gw-text b {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 17px;
  color: var(--cream);
}

.gw-text b em {
  font-style: normal;
  font-size: 13px;
  padding: 0 5px;
  border-radius: 99px;
  background: var(--gold);
  color: var(--ink);
}

.gw-text small {
  font-size: 15px;
  color: #d8cfa8;
}

.gw-text strong {
  color: var(--gold);
  font-family: var(--font-display);
  font-size: 15px;
}

.prize-strip {
  display: grid;
  grid-template-columns: 1fr auto 1fr auto 1fr;
  align-items: stretch;
  gap: 10px;
  width: 100%;
  margin-top: 16px;
  padding: 11px 10px;
  border-radius: 18px;
  background: rgba(6, 9, 26, 0.52);
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.ps-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  padding: 3px 6px;
}

.ps-item > span {
  font-size: 14px;
  color: var(--muted);
  letter-spacing: 0.04em;
  font-weight: 600;
}

.ps-item b {
  display: flex;
  align-items: baseline;
  gap: 4px;
  font-family: var(--font-heavy);
  font-size: 30px;
  font-weight: 400;
  color: var(--gold);
  line-height: 1.1;
  text-shadow: 0 3px 0 rgba(163, 58, 30, 0.55);
}

.bean-ico {
  font-style: normal;
  font-size: 19px;
  text-shadow: none;
}

.ps-item small {
  font-size: 14px;
  color: var(--muted-2);
  text-align: center;
}

.ps-item.highlight {
  border-radius: 12px;
  background: rgba(53, 208, 127, 0.12);
  border: 1px solid rgba(53, 208, 127, 0.3);
}

.ps-item.highlight b {
  color: #8df0ba;
  text-shadow: 0 3px 0 rgba(14, 92, 60, 0.6);
}

.ps-item.highlight.muted {
  background: rgba(255, 255, 255, 0.04);
  border-color: rgba(255, 255, 255, 0.08);
}

.ps-item.highlight.muted b {
  color: var(--muted);
  text-shadow: none;
}

.ps-divider {
  width: 1px;
  background: rgba(255, 255, 255, 0.1);
  margin: 6px 0;
}

/* 排名 */
.go-standings {
  position: relative;
  z-index: 1;
  padding: 4px 28px 0;
}

.gs-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.gs-head h3 {
  font-family: var(--font-cn);
  font-size: 22px;
  font-weight: 400;
  color: var(--cream);
  letter-spacing: 0.03em;
}

.gs-head span {
  font-size: 14px;
  color: var(--muted-2);
}

.gs-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.gs-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.07);
}

.gs-row.winner {
  background: linear-gradient(90deg, rgba(255, 212, 71, 0.13), rgba(255, 255, 255, 0.03));
  border-color: rgba(255, 212, 71, 0.28);
}

.gs-row.me {
  box-shadow: inset 0 0 0 1.5px rgba(69, 214, 255, 0.55);
}

.gs-rank {
  width: 32px;
  flex-shrink: 0;
  text-align: center;
  font-family: var(--font-heavy);
  font-size: 19px;
  color: var(--muted);
}

.gs-row.winner .gs-rank {
  font-size: 25px;
}

.gs-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  border-radius: 50%;
  overflow: hidden;
  background: linear-gradient(160deg, #2e3d7d, #1a2454);
  border: 1.5px solid rgba(255, 255, 255, 0.25);
  font-size: 21px;
  line-height: 1;
}

.gs-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.gs-avatar.human {
  background: linear-gradient(150deg, #ff8a5c, #ff4d7a 58%, #a44bff);
  color: #fff;
  font-family: var(--font-cn);
  font-size: 17px;
}

.gs-who {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.gs-who b {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 16px;
  color: var(--cream);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.gs-who b em {
  font-style: normal;
  padding: 0 5px;
  border-radius: 99px;
  background: var(--gold);
  color: var(--ink);
  font-size: 13px;
  line-height: 1.6;
}

.gs-who b em.ai {
  background: rgba(69, 214, 255, 0.16);
  color: #9feaff;
  font-family: var(--font-display);
  font-size: 11px;
}

.gs-who small {
  font-size: 14px;
  color: var(--muted-2);
}

.gs-score {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  line-height: 1.1;
  flex-shrink: 0;
  min-width: 44px;
}

.gs-score b {
  font-family: var(--font-heavy);
  font-size: 25px;
  font-weight: 400;
  color: var(--cream);
}

.gs-row.winner .gs-score b {
  color: var(--gold);
}

.gs-score small {
  font-size: 14px;
  color: var(--muted-2);
}

.gs-award {
  flex-shrink: 0;
  min-width: 80px;
  padding: 4px 9px;
  border-radius: 9px;
  text-align: center;
  font-size: 14px;
  font-weight: 800;
  white-space: nowrap;
}

.gs-award.yes {
  background: rgba(53, 208, 127, 0.16);
  border: 1px solid rgba(53, 208, 127, 0.36);
  color: #8df0ba;
}

.gs-award.no {
  background: rgba(255, 255, 255, 0.045);
  color: var(--muted-2);
  font-weight: 600;
}

.gs-award.neg {
  background: rgba(255, 77, 94, 0.12);
  border: 1px solid rgba(255, 77, 94, 0.32);
  color: #ff9aa5;
}

.gs-award small {
  display: block;
  margin-top: 2px;
  font-size: 10px;
  font-weight: 600;
  opacity: 0.85;
}

.go-foot {
  position: relative;
  z-index: 1;
  display: flex;
  justify-content: center;
  gap: 12px;
  padding: 18px 28px 22px;
}

.go-rematch {
  padding: 13px 28px;
  font-size: 24px;
  border-radius: 17px;
}

.go-rematch svg {
  width: 20px;
  height: 20px;
}

.go-home {
  padding: 13px 22px;
  font-size: 20px;
  border-radius: 17px;
  box-shadow: 0 6px 0 rgba(0, 0, 0, 0.32);
}

@media (max-width: 720px) {
  .go-backdrop {
    padding: 10px;
    align-items: flex-end;
  }

  .go-card {
    max-height: calc(100dvh - 20px);
    border-radius: 24px;
  }

  .go-hero {
    padding: 18px 16px 14px;
  }

  .go-crown {
    width: 50px;
    margin-top: 7px;
  }

  .go-hero h2 {
    font-size: 31px;
  }

  .prize-strip {
    grid-template-columns: 1fr 1fr 1fr;
    gap: 4px;
    padding: 9px 6px;
  }

  .ps-divider {
    display: none;
  }

  .ps-item b {
    font-size: 25px;
  }

  .ps-item small {
    font-size: 14px;
  }

  .go-standings {
    padding: 2px 14px 0;
  }

  .gs-head {
    flex-direction: column;
    gap: 1px;
    margin-bottom: 7px;
  }

  .gs-row {
    gap: 7px;
    padding: 7px 8px;
  }

  .gs-award {
    min-width: 64px;
    padding: 4px 6px;
    font-size: 14px;
  }

  .gs-score {
    min-width: 34px;
  }

  .gs-score b {
    font-size: 21px;
  }

  .go-foot {
    padding: 12px 14px 16px;
    flex-direction: column;
  }

  .go-rematch,
  .go-home {
    width: 100%;
  }
}
</style>
