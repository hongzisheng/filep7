<script setup>
import { onBeforeUnmount, onMounted } from 'vue'
import { store } from '../store'
import FlipCard from './FlipCard.vue'
import { playSound } from '../game/audio'

function close() {
  playSound('click')
  store.rulesOpen = false
}

function onKeydown(event) {
  if (event.key === 'Escape' && store.rulesOpen) close()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="fade">
      <div v-if="store.rulesOpen" class="modal-backdrop rules-backdrop" @mousedown.self="close">
        <div class="modal-card rules-card" role="dialog" aria-modal="true" aria-labelledby="rules-title">
          <div class="modal-head rules-head">
            <div>
              <span class="rules-kicker">HOW TO PLAY · 3 分钟上手</span>
              <h2 id="rules-title" class="modal-title">玩法规则</h2>
            </div>
            <button class="modal-close" type="button" aria-label="关闭规则" @click="close">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
            </button>
          </div>

          <div class="modal-body rules-body">
            <!-- 目标 -->
            <section class="rule-hero">
              <div>
                <span class="sec-no">01</span>
                <h3>目标：比谁更敢翻，也比谁更会停</h3>
                <p>
                  整局只用一副 <b>94 张</b> 的牌。每轮按顺时针轮流翻牌：轮到你时，可以翻<b>一张</b>牌，也可以「停牌」锁定本轮分数；
                  翻完这一张就轮到下一位。当整副牌被抽光，<b>累计总分最高</b>的玩家获胜，并赢走豆子奖池。
                </p>
              </div>
              <div class="deck-chips">
                <div class="deck-chip"><b>94</b><span>总牌数</span></div>
                <div class="deck-chip"><b>79</b><span>数字牌</span></div>
                <div class="deck-chip"><b>9</b><span>行动牌</span></div>
                <div class="deck-chip"><b>6</b><span>修正牌</span></div>
              </div>
            </section>

            <!-- 牌组 -->
            <section class="rule-sec">
              <span class="sec-no">02</span>
              <h3>牌组构成</h3>
              <div class="deck-showcase">
                <div class="showcase-item">
                  <div class="mini-deck-row">
                    <FlipCard card="N0" :size="52" />
                    <FlipCard card="N1" :size="52" />
                    <FlipCard card="N7" :size="52" />
                    <FlipCard card="N12" :size="52" />
                  </div>
                  <p><b>数字牌 79 张</b>：0 和 1 各 1 张，2 有 2 张……12 有 12 张。数字越大，牌堆里同数字的牌越多，也越容易撞车爆牌。</p>
                </div>
                <div class="showcase-item">
                  <div class="mini-deck-row">
                    <FlipCard card="FREEZE" :size="52" />
                    <FlipCard card="FLIP_THREE" :size="52" />
                    <FlipCard card="SECOND_CHANCE" :size="52" />
                  </div>
                  <p><b>行动牌 9 张</b>：冻结、翻三张、第二次机会各 3 张。翻到后必须立刻指定一名玩家（可以是自己）执行效果。</p>
                </div>
                <div class="showcase-item">
                  <div class="mini-deck-row">
                    <FlipCard card="+2" :size="52" />
                    <FlipCard card="+4" :size="52" />
                    <FlipCard card="+10" :size="52" />
                    <FlipCard card="X2" :size="52" />
                  </div>
                  <p><b>修正牌 6 张</b>：+2、+4、+6、+8、+10 与 ×2 各 1 张。修正牌不会让人爆牌，抽到就直接放进自己面前。</p>
                </div>
              </div>
            </section>

            <!-- 一轮流程 -->
            <section class="rule-sec">
              <span class="sec-no">03</span>
              <h3>一轮怎么进行</h3>
              <ol class="flow-list">
                <li>
                  <span class="flow-num">1</span>
                  <div><b>发牌员发起始牌</b><p>第一轮随机选一位发牌员，之后每轮由下一位玩家坐庄。发牌员从自己开始，按顺时针给每位仍在局中的玩家发 1 张牌；起始牌若是行动卡，立刻结算。</p></div>
                </li>
                <li>
                  <span class="flow-num">2</span>
                  <div><b>轮流选择「翻一张」或「停牌」</b><p>从发牌员开始按顺时针轮流。轮到你时，可以翻 <b>1 张</b>牌，也可以停牌锁定本轮分数；<b>每次行动后立刻轮到下一位活跃玩家</b>，不能由同一个人连续翻牌。翻到与面前重复的数字立刻 <b>爆牌</b>：本轮得分清零，面前所有牌进入弃牌区。</p></div>
                </li>
                <li>
                  <span class="flow-num">3</span>
                  <div><b>行动卡立刻用，修正卡直接放</b><p>翻到冻结 / 翻三张 / 第二次机会，必须马上选择目标；修正卡自动归你，不影响继续翻牌。</p></div>
                </li>
                <li>
                  <span class="flow-num">4</span>
                  <div><b>七连翻！</b><p>成功集齐 <b>7 张不同数字</b>，本轮立刻结束：所有仍在局中的玩家按当前牌面锁定分数，你额外获得 <b>+15 分</b>，不再继续翻牌。</p></div>
                </li>
                <li>
                  <span class="flow-num">5</span>
                  <div><b>结算并进入下一轮</b><p>所有玩家都停牌或爆牌后本轮结束。用过的牌按「数字牌」「修正牌」（以及行动牌）分摞放进弃牌区，<b>不洗回牌堆</b>；下一位玩家成为新发牌员。</p></div>
                </li>
              </ol>
            </section>

            <!-- 行动卡 -->
            <section class="rule-sec">
              <span class="sec-no">04</span>
              <h3>行动卡详解</h3>
              <div class="action-grid">
                <article class="action-card">
                  <FlipCard card="FREEZE" :size="64" />
                  <div>
                    <h4>冻结 <small>FREEZE ×3</small></h4>
                    <p>指定一名仍在局中的玩家：目标下一次轮到他行动时跳过本次行动（<b>本次不能抽牌</b>）。只跳过 1 次，不会出局，已抽到的数字牌、修正卡和分数都保留，再下一次轮到他即可正常抽牌或停牌。可以被连续冻结，连续跳过多次。也可对自己使用。</p>
                  </div>
                </article>
                <article class="action-card">
                  <FlipCard card="FLIP_THREE" :size="64" />
                  <div>
                    <h4>翻三张 <small>FLIP THREE ×3</small></h4>
                    <p>目标玩家必须连续翻三张牌（唯一能连续翻牌的例外）。这三张中翻到的其他行动卡先放在一边，等三张全部翻完后再依次结算；若中途爆牌，三张立即停止，未结算的行动卡全部作废。三张结算完后，轮到该目标的下一位活跃玩家。</p>
                  </div>
                </article>
                <article class="action-card">
                  <FlipCard card="SECOND_CHANCE" :size="64" />
                  <div>
                    <h4>第二次机会 <small>SECOND CHANCE ×3</small></h4>
                    <p>交给一名还没有护盾的活跃玩家（每人最多 1 张）。持有者翻到重复数字时，弃掉此卡与重复牌避免爆牌，<b>保留当前分数并立刻停牌</b>退出本轮争夺。</p>
                  </div>
                </article>
              </div>
            </section>

            <!-- 计分 -->
            <section class="rule-sec">
              <span class="sec-no">05</span>
              <h3>计分公式</h3>
              <div class="formula">
                <span>基础数字和</span><i>×2（若有 ×2 卡）</i><span>+ 所有 +N 修正</span><span class="hl">+ 15（七连翻）</span>
              </div>
              <p class="formula-note">注意：<b>×2 只翻倍数字牌总和</b>，不会翻倍 +N 修正卡，也不会翻倍七连翻的 15 分奖励。</p>
              <div class="score-example">
                <div class="ex-cards">
                  <FlipCard card="N7" :size="50" />
                  <FlipCard card="N5" :size="50" />
                  <FlipCard card="N3" :size="50" />
                  <span class="ex-op">+</span>
                  <FlipCard card="X2" :size="44" />
                  <FlipCard card="+4" :size="44" />
                  <FlipCard card="+6" :size="44" />
                </div>
                <div class="ex-math">
                  <div><span>数字和</span><b>7 + 5 + 3 = 15</b></div>
                  <div><span>应用 ×2</span><b>15 × 2 = 30</b></div>
                  <div><span>加上修正</span><b>30 + 4 + 6 = 40</b></div>
                  <div class="total"><span>本轮得分</span><b>40 分</b></div>
                </div>
              </div>
            </section>

            <!-- 本站规则 -->
            <section class="rule-sec">
              <span class="sec-no">06</span>
              <h3>牌桌与豆子</h3>
              <div class="site-rules">
                <div class="site-rule"><span>🃏</span><p><b>一副牌打到底</b>：94 张牌抽光即终局；最后一张牌结算完毕后，仍在局中的玩家按当前牌面锁定分数并开始终局排名。</p></div>
                <div class="site-rule"><span>🥇</span><p><b>奖池 = 100 × 对手数</b>：2 人局 100 豆子、3 人局 200、4 人局 300。并列第一平分奖池（向下取整），只有真人玩家能领到豆子。</p></div>
                <div class="site-rule"><span>🫘</span><p><b>每日 +200 豆子</b>：每天首次登录自动到账；若跨天后仍停留在页面，点击右上角礼物按钮即可补领。</p></div>
                <div class="site-rule"><span>👥</span><p><b>对战模式</b>：AI 对战可选择 1–3 名对手；真人房最多 4 人、至少 2 人，把 6 位房间码发给朋友即可入座。</p></div>
                <div class="site-rule"><span>🗂️</span><p><b>弃牌区</b>：每轮结束时打过的牌按数字牌、修正牌分摞。收起时只看最上面最新的一张，点击牌堆即可展开查看全部。</p></div>
                <div class="site-rule"><span>⌨️</span><p><b>快捷键</b>：轮到你时按 <kbd>H</kbd> 抽牌、<kbd>S</kbd> 停牌；随时可以开启或关闭右上角音效。</p></div>
              </div>
            </section>
          </div>

          <div class="rules-foot">
            <button class="btn btn-primary" type="button" @click="close">看懂了，去翻牌！</button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.rules-backdrop {
  z-index: 360;
}

.rules-card {
  width: min(100%, 880px);
}

.rules-head {
  padding-bottom: 14px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.rules-kicker {
  display: block;
  margin-bottom: 6px;
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.14em;
  color: var(--gold);
}

.rules-body {
  display: flex;
  flex-direction: column;
  gap: 24px;
  padding-top: 20px;
}

.rule-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 22px;
  padding: 20px;
  border-radius: 20px;
  background:
    radial-gradient(90% 120% at 100% 0%, rgba(255, 212, 71, 0.18), transparent 55%),
    linear-gradient(135deg, rgba(255, 77, 94, 0.16), rgba(123, 92, 255, 0.12));
  border: 1px solid rgba(255, 212, 71, 0.22);
}

.rule-hero h3 {
  margin-top: 8px;
  font-family: var(--font-cn);
  font-size: 26px;
  line-height: 1.3;
  color: var(--cream);
}

.rule-hero p {
  margin-top: 8px;
  font-size: 17px;
  line-height: 1.75;
  color: #cdd5f3;
}

.rule-hero p b {
  color: var(--gold);
}

.deck-chips {
  display: grid;
  grid-template-columns: repeat(2, minmax(74px, 1fr));
  gap: 8px;
  flex-shrink: 0;
}

.deck-chip {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 10px 8px;
  border-radius: 13px;
  background: rgba(7, 10, 28, 0.55);
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.deck-chip b {
  font-family: var(--font-heavy);
  font-size: 28px;
  line-height: 1;
  color: var(--gold);
}

.deck-chip span {
  margin-top: 4px;
  font-size: 15px;
  color: var(--muted);
}

.rule-sec > h3 {
  margin-top: 6px;
  font-family: var(--font-cn);
  font-size: 25px;
  color: var(--cream);
  letter-spacing: 0.02em;
}

.sec-no {
  display: inline-block;
  font-family: var(--font-pixel);
  font-size: 13px;
  letter-spacing: 0.1em;
  color: var(--coral);
}

.deck-showcase {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 12px;
}

.showcase-item {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 12px 14px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.07);
}

.mini-deck-row {
  display: flex;
  gap: 7px;
  flex-shrink: 0;
}

.showcase-item p {
  font-size: 15px;
  line-height: 1.7;
  color: #c3ccec;
}

.showcase-item p b {
  color: var(--cream);
}

.flow-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 12px;
}

.flow-list li {
  display: flex;
  gap: 14px;
  padding: 13px 15px;
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.07);
}

.flow-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border-radius: 10px;
  background: var(--gold);
  color: var(--ink);
  font-family: var(--font-heavy);
  font-size: 19px;
  box-shadow: 0 3px 0 #a33a1e;
}

.flow-list b {
  font-size: 18px;
  color: var(--cream);
}

.flow-list p {
  margin-top: 3px;
  font-size: 15px;
  line-height: 1.7;
  color: #bcc6e8;
}

.flow-list p b {
  color: #ffd98a;
  font-size: inherit;
}

.action-grid {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 12px;
}

.action-card {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 13px 15px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.07);
}

.action-card h4 {
  font-family: var(--font-cn);
  font-size: 21px;
  color: var(--cream);
  line-height: 1.3;
}

.action-card h4 small {
  margin-left: 6px;
  font-family: var(--font-pixel);
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--gold);
  vertical-align: middle;
}

.action-card p {
  margin-top: 4px;
  font-size: 15px;
  line-height: 1.7;
  color: #bcc6e8;
}

.action-card p b {
  color: #ffd98a;
}

.formula {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  padding: 14px 16px;
  border-radius: 16px;
  background: rgba(7, 10, 28, 0.55);
  border: 1px dashed rgba(255, 212, 71, 0.35);
  font-family: var(--font-cn);
  font-size: 20px;
  color: var(--cream);
}

.formula span {
  padding: 5px 10px;
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.07);
}

.formula i {
  font-style: normal;
  font-size: 17px;
  color: var(--cyan);
  padding: 5px 9px;
  border-radius: 9px;
  background: rgba(69, 214, 255, 0.1);
  border: 1px solid rgba(69, 214, 255, 0.25);
}

.formula .hl {
  background: rgba(255, 212, 71, 0.16);
  color: var(--gold);
  border: 1px solid rgba(255, 212, 71, 0.3);
}

.formula-note {
  margin-top: 8px;
  font-size: 15px;
  color: var(--muted);
  line-height: 1.65;
}

.formula-note b {
  color: #ffd98a;
}

.score-example {
  display: grid;
  grid-template-columns: auto 1fr;
  align-items: center;
  gap: 20px;
  margin-top: 12px;
  padding: 16px;
  border-radius: 18px;
  background: linear-gradient(135deg, rgba(31, 200, 169, 0.09), rgba(123, 92, 255, 0.09));
  border: 1px solid rgba(255, 255, 255, 0.09);
}

.ex-cards {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.ex-op {
  font-family: var(--font-heavy);
  font-size: 26px;
  color: var(--muted);
  margin: 0 2px;
}

.ex-math {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ex-math div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 15px;
}

.ex-math span {
  color: var(--muted);
}

.ex-math b {
  font-family: var(--font-display);
  font-size: 15px;
  color: var(--cream);
  letter-spacing: 0.02em;
}

.ex-math .total {
  background: rgba(255, 212, 71, 0.13);
  margin-top: 2px;
}

.ex-math .total span,
.ex-math .total b {
  color: var(--gold);
}

.ex-math .total b {
  font-family: var(--font-cn);
  font-size: 22px;
}

.site-rules {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 12px;
}

.site-rule {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 14px;
  border-radius: 15px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.07);
}

.site-rule > span {
  font-size: 24px;
  line-height: 1.3;
  flex-shrink: 0;
}

.site-rule p {
  font-size: 15px;
  line-height: 1.65;
  color: #bcc6e8;
}

.site-rule b {
  color: var(--cream);
}

.site-rule kbd {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 5px;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.2);
  font-family: var(--font-display);
  font-size: 15px;
  color: var(--gold);
}

.rules-foot {
  display: flex;
  justify-content: center;
  padding: 14px 24px 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  flex-shrink: 0;
}

@media (max-width: 700px) {
  .rule-hero {
    flex-direction: column;
    align-items: stretch;
    gap: 14px;
  }

  .deck-chips {
    grid-template-columns: repeat(4, 1fr);
  }

  .showcase-item {
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
  }

  .score-example {
    grid-template-columns: 1fr;
    gap: 12px;
  }

  .site-rules {
    grid-template-columns: 1fr;
  }

  .action-card {
    gap: 12px;
  }

  .formula {
    font-size: 18px;
    gap: 6px;
  }
}
</style>
