<script setup>
import { computed, onBeforeUnmount, onMounted } from 'vue'
import FlipCard from './FlipCard.vue'
import { playSound } from '../game/audio'

const props = defineProps({
  open: { type: Boolean, default: false },
  rounds: { type: Array, default: () => [] },
})
const emit = defineEmits(['close'])

const all = computed(() => {
  const numbers = []
  const modifiers = []
  const actions = []
  for (const r of props.rounds) {
    for (const c of r.numbers || []) numbers.push(c)
    for (const c of r.modifiers || []) modifiers.push(c)
    for (const c of r.actions || []) actions.push(c)
  }
  return { numbers, modifiers, actions, total: numbers.length + modifiers.length + actions.length }
})

const latestRound = computed(() => (props.rounds.length ? props.rounds[props.rounds.length - 1].round_no : 0))

function close() {
  playSound('click')
  emit('close')
}

function onKeydown(event) {
  if (event.key === 'Escape' && props.open) close()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="open" class="modal-backdrop discard-backdrop" @mousedown.self="close">
        <div class="modal-card discard-card" role="dialog" aria-modal="true" aria-labelledby="discard-title">
          <div class="modal-head discard-head">
            <div>
              <span class="discard-kicker">DISCARD PILE · 本轮结束后的牌不洗回</span>
              <h2 id="discard-title" class="modal-title">弃牌区 <small>共 {{ all.total }} 张 · 最近结算：第 {{ latestRound }} 轮</small></h2>
            </div>
            <button class="modal-close" type="button" aria-label="关闭弃牌区" @click="close">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
            </button>
          </div>

          <div class="modal-body discard-body">
            <p class="discard-note">
              每轮结束时，本轮翻出的牌按 <b>数字牌</b> 与 <b>修正牌</b> 分摞收起。收起时只露出最上面最新的一张；点开这里就能看到全部。
            </p>

            <div v-if="!all.total" class="discard-empty">
              <span class="ghost-stack"></span>
              <p>第一轮还没结束，弃牌区暂时空空如也。</p>
            </div>

            <template v-else>
              <section class="discard-sec">
                <header class="dsec-head">
                  <h3><i class="dot dot-num"></i>数字牌 <b>{{ all.numbers.length }}</b></h3>
                  <small>最近打出：{{ all.numbers.length ? all.numbers[all.numbers.length - 1].replace('N', '') : '—' }}</small>
                </header>
                <div v-if="all.numbers.length" class="card-cloud">
                  <FlipCard
                    v-for="(c, i) in all.numbers"
                    :key="`n-${i}-${c}`"
                    :card="c"
                    :size="48"
                    class="cloud-card"
                    :class="{ latest: i === all.numbers.length - 1 }"
                    :title="`第 ${all.numbers.length - i} 张翻出的数字牌`"
                  />
                </div>
                <p v-else class="sec-empty">还没有数字牌进入弃牌区。</p>
              </section>

              <section class="discard-sec">
                <header class="dsec-head">
                  <h3><i class="dot dot-mod"></i>分数修正牌 <b>{{ all.modifiers.length }}</b></h3>
                  <small>+2 / +4 / +6 / +8 / +10 / ×2 各 1 张</small>
                </header>
                <div v-if="all.modifiers.length" class="card-cloud">
                  <FlipCard
                    v-for="(c, i) in all.modifiers"
                    :key="`m-${i}-${c}`"
                    :card="c"
                    :size="48"
                    class="cloud-card"
                    :class="{ latest: i === all.modifiers.length - 1 }"
                  />
                </div>
                <p v-else class="sec-empty">还没有修正牌进入弃牌区。</p>
              </section>

              <section class="discard-sec">
                <header class="dsec-head">
                  <h3><i class="dot dot-act"></i>行动牌 <b>{{ all.actions.length }}</b></h3>
                  <small>翻到即用，用完进入弃牌区</small>
                </header>
                <div v-if="all.actions.length" class="card-cloud">
                  <FlipCard
                    v-for="(c, i) in all.actions"
                    :key="`a-${i}-${c}`"
                    :card="c"
                    :size="48"
                    class="cloud-card"
                    :class="{ latest: i === all.actions.length - 1 }"
                  />
                </div>
                <p v-else class="sec-empty">还没有行动牌进入弃牌区。</p>
              </section>
            </template>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.discard-backdrop {
  z-index: 380;
}

.discard-card {
  width: min(100%, 860px);
}

.discard-kicker {
  display: block;
  margin-bottom: 6px;
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.1em;
  color: var(--gold);
}

.discard-head {
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.discard-note {
  padding: 11px 14px;
  border-radius: 13px;
  background: rgba(255, 212, 71, 0.08);
  border: 1px solid rgba(255, 212, 71, 0.2);
  color: #d8dcf2;
  font-size: 15px;
  line-height: 1.7;
}

.discard-note b {
  color: var(--gold);
}

.discard-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding-top: 16px;
}

.discard-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  padding: 38px 10px 28px;
  color: var(--muted);
  font-size: 17px;
}

.ghost-stack {
  width: 58px;
  height: 82px;
  border-radius: 9px;
  border: 2px dashed rgba(255, 255, 255, 0.22);
  background: rgba(255, 255, 255, 0.03);
  box-shadow: 8px 8px 0 -2px rgba(255, 255, 255, 0.05), 16px 16px 0 -4px rgba(255, 255, 255, 0.03);
}

.discard-sec {
  padding: 14px 15px 15px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.035);
  border: 1px solid rgba(255, 255, 255, 0.07);
}

.dsec-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.dsec-head h3 {
  display: flex;
  align-items: center;
  gap: 7px;
  font-family: var(--font-cn);
  font-size: 21px;
  color: var(--cream);
  font-weight: 400;
  letter-spacing: 0.02em;
}

.dsec-head h3 b {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 26px;
  height: 22px;
  padding: 0 7px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.1);
  font-family: var(--font-display);
  font-size: 14px;
  font-weight: 400;
  color: var(--gold);
}

.dsec-head small {
  font-size: 14px;
  color: var(--muted-2);
  text-align: right;
}

.dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
}

.dot-num {
  background: var(--gold);
}

.dot-mod {
  background: var(--pink);
}

.dot-act {
  background: var(--cyan);
}

.card-cloud {
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
  align-items: flex-end;
}

.cloud-card {
  transition: transform 0.18s var(--ease-out);
}

.cloud-card:hover {
  transform: translateY(-4px) rotate(-2deg);
}

.cloud-card.latest {
  box-shadow: 0 0 0 3px var(--gold), 0 8px 16px rgba(0, 0, 0, 0.35);
}

.sec-empty {
  font-size: 15px;
  color: var(--muted-2);
}

@media (max-width: 640px) {
  .dsec-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 3px;
  }

  .dsec-head small {
    text-align: left;
  }

  .card-cloud {
    gap: 7px;
  }
}
</style>
