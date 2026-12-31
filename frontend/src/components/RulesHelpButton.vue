<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { playSound } from '../game/audio'

const props = defineProps({
  label: { type: String, default: '抽取规则' },
})

const open = ref(false)

function toggle() {
  playSound('click')
  open.value = !open.value
}

function close() {
  playSound('click')
  open.value = false
}

function onKeydown(event) {
  if (event.key === 'Escape' && open.value) close()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <button
    class="rules-help-btn"
    type="button"
    :aria-label="props.label"
    :title="props.label"
    @click="toggle"
  >?</button>

  <Teleport to="body">
    <Transition name="fade">
      <div v-if="open" class="modal-backdrop rules-backdrop" @mousedown.self="close">
        <div class="modal-card rules-card help-card" role="dialog" aria-modal="true" aria-labelledby="wish-rules-title">
          <div class="modal-head rules-head">
            <div>
              <span class="rules-kicker">WISH GUIDE</span>
              <h2 id="wish-rules-title" class="modal-title">{{ props.label }}</h2>
            </div>
            <button class="modal-close" type="button" aria-label="关闭" @click="close">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18" /></svg>
            </button>
          </div>

          <div class="modal-body rules-body help-body">
            <section class="help-sec">
              <h3>祈愿与卡池</h3>
              <p>每次祈愿消耗 <b>160 钻石</b>，可单抽或十连。当期有 <b>3 个独立的限定 UP 卡池</b>，可上下滑动切换，三个卡池<b>共享保底计数</b>。</p>
            </section>

            <section class="help-sec">
              <h3>出货概率与保底</h3>
              <ul>
                <li>第 1–55 抽：角色出货概率 <b>0.1%</b></li>
                <li>第 56–60 抽：概率 <b>0.5% → 2.5%</b> 逐步提升</li>
                <li>第 61–69 抽：概率 <b>8% → 36%</b> 快速提升</li>
                <li>第 <b>70 抽必出</b>：必定获得当前所选卡池的限定 UP 角色</li>
                <li>抽到角色即重置保底；重复角色返还 <b>80 钻石</b></li>
              </ul>
            </section>

            <section class="help-sec">
              <h3>礼物与好感度</h3>
              <ul>
                <li>每抽至少获得 <b>1 份蓝色礼物</b>（好感 +25），十连至少获得 <b>1 份紫色礼物</b>（好感 +100）</li>
                <li>礼物可在「角色管理」赠送给已拥有的角色，提升好感度</li>
                <li>好感度 <b>2★ / 3★ / 4★</b> 依次解锁姿势与专属语音</li>
                <li>好感度 <b>5★</b> 解锁该角色的<b>满好感度专属皮肤</b></li>
                <li>每完成一局对战，当前出战角色好感 <b>+30</b>，获胜再额外 <b>+20</b></li>
              </ul>
            </section>

            <section class="help-sec">
              <h3>钻石获取</h3>
              <p>每日登录 <b>+20</b>、完成 1 局 <b>+20</b>、完成 2 局 <b>+20</b>，每日最多可领取 <b>60 钻石</b>；重复角色也会返还钻石。</p>
            </section>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.rules-help-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  border-radius: 50%;
  border: 1.5px solid rgba(255, 226, 160, 0.55);
  background: rgba(255, 255, 255, 0.07);
  color: #ffe6a0;
  font-family: var(--font-heavy, sans-serif);
  font-size: 17px;
  font-weight: 900;
  line-height: 1;
  cursor: pointer;
  transition: transform 0.16s, background 0.16s, border-color 0.16s;
}

.rules-help-btn:hover {
  transform: translateY(-1px) scale(1.06);
  background: rgba(255, 209, 102, 0.18);
  border-color: #ffd166;
}

.help-card {
  max-width: 640px;
}

.help-body {
  max-height: min(72vh, 620px);
  overflow-y: auto;
}

.help-sec {
  padding: 12px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.help-sec:last-child {
  border-bottom: none;
}

.help-sec h3 {
  margin: 0 0 8px;
  font-size: 17px;
  color: #ffe6a0;
}

.help-sec p,
.help-sec li {
  margin: 0;
  font-size: 15px;
  line-height: 1.75;
  color: #dcd6ef;
}

.help-sec ul {
  margin: 0;
  padding-left: 20px;
}

.help-sec li + li {
  margin-top: 4px;
}

.help-sec b {
  color: #fff;
}
</style>
