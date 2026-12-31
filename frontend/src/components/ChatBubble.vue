<script setup>
import { computed } from 'vue'
import { cosmeticInfo } from '../game/cosmetics'

const props = defineProps({
  text: { type: String, default: '' },
  bubble: { type: String, default: 'default' },
  mine: { type: Boolean, default: false },
})

const key = computed(() => {
  const allowed = ['default', 'bubble_line_dog', 'bubble_cat', 'bubble_vampire', 'bubble_bat', 'bubble_ghost', 'bubble_star']
  return allowed.includes(props.bubble) ? props.bubble : 'default'
})
const label = computed(() => cosmeticInfo(key.value, 'bubble').name)
</script>

<template>
  <div class="chat-bubble-wrap" :class="[`style-${key}`, { mine }]">
    <span v-if="key === 'bubble_line_dog'" class="cb-deco dog-ears" aria-hidden="true"></span>
    <span v-if="key === 'bubble_cat'" class="cb-deco cat-ears" aria-hidden="true"></span>
    <span v-if="key === 'bubble_vampire'" class="cb-deco fangs" aria-hidden="true"></span>
    <span v-if="key === 'bubble_bat'" class="cb-deco bat-wings" aria-hidden="true"></span>
    <span v-if="key === 'bubble_ghost'" class="cb-deco ghost-tail" aria-hidden="true"></span>
    <span v-if="key === 'bubble_star'" class="cb-deco star-spark" aria-hidden="true">✦</span>
    <div class="chat-bubble" :title="label">
      <span class="cb-text">{{ text }}</span>
      <span v-if="key === 'bubble_line_dog'" class="cb-stamp" aria-hidden="true">🐾</span>
      <span v-else-if="key === 'bubble_cat'" class="cb-stamp" aria-hidden="true">🐾</span>
      <span v-else-if="key === 'bubble_vampire'" class="cb-stamp" aria-hidden="true">🧛</span>
      <span v-else-if="key === 'bubble_bat'" class="cb-stamp" aria-hidden="true">🦇</span>
      <span v-else-if="key === 'bubble_ghost'" class="cb-stamp" aria-hidden="true">👻</span>
      <span v-else-if="key === 'bubble_star'" class="cb-stamp" aria-hidden="true">✨</span>
    </div>
  </div>
</template>

<style scoped>
.chat-bubble-wrap {
  position: relative;
  display: inline-block;
  max-width: min(82%, 320px);
  isolation: isolate;
}

.chat-bubble {
  position: relative;
  padding: 8px 12px;
  border-radius: 14px;
  font-size: 14px;
  line-height: 1.45;
  word-break: break-word;
  white-space: pre-wrap;
  background: linear-gradient(135deg, rgba(79, 92, 168, 0.92), rgba(52, 62, 120, 0.92));
  border: 1.5px solid rgba(255, 255, 255, 0.24);
  color: #fff;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.22);
}

/* 仅默认气泡对本人做区分色；装备的皮肤气泡一律按玩家装备样式呈现 */
.chat-bubble-wrap.mine.style-default .chat-bubble {
  background: linear-gradient(135deg, #6d5ce7, #b865e8);
  border-color: rgba(255, 232, 255, 0.42);
}

.cb-text {
  position: relative;
  z-index: 2;
}

.cb-stamp {
  position: absolute;
  right: 7px;
  bottom: -7px;
  font-size: 13px;
  opacity: 0.9;
  line-height: 1;
  z-index: 3;
  filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.45));
}

.cb-deco {
  position: absolute;
  pointer-events: none;
  z-index: 1;
}

/* 线条小狗：黑白手绘描边 + 垂耳 */
.style-bubble_line_dog .chat-bubble {
  background: #fffdf8;
  border: 2.4px solid #221d28;
  border-radius: 18px 18px 18px 6px;
  color: #221d28;
  box-shadow: 2px 3px 0 #221d28;
}
.chat-bubble-wrap.mine.style-bubble_line_dog .chat-bubble {
  border-radius: 18px 18px 6px 18px;
}
.dog-ears::before,
.dog-ears::after {
  content: '';
  position: absolute;
  top: -8px;
  width: 16px;
  height: 18px;
  border: 2.2px solid #221d28;
  background: #fffdf8;
  border-radius: 2px 12px 6px 10px;
}
.dog-ears::before { left: 5px; transform: rotate(-22deg); }
.dog-ears::after { right: 5px; transform: rotate(22deg) scaleX(-1); }

/* 软萌猫猫：奶油色 + 猫耳与胡须 */
.style-bubble_cat .chat-bubble {
  background: linear-gradient(180deg, #fff8ec, #ffe8cf);
  border: 2px solid #e2a476;
  border-radius: 18px;
  color: #5a3928;
}
.cat-ears::before,
.cat-ears::after {
  content: '';
  position: absolute;
  top: -10px;
  width: 0;
  height: 0;
  border-left: 9px solid transparent;
  border-right: 9px solid transparent;
  border-bottom: 14px solid #ffd0a4;
  filter: drop-shadow(0 -1px 0 #e2a476);
}
.cat-ears::before { left: 8px; transform: rotate(-12deg); }
.cat-ears::after { right: 8px; transform: rotate(12deg); }

/* 暗夜吸血鬼：黑红披风与尖牙 */
.style-bubble_vampire .chat-bubble {
  background: linear-gradient(150deg, #2a0818, #5d0f2a 60%, #1a0410);
  border: 1.8px solid #d94c6a;
  border-radius: 14px 14px 4px 4px;
  color: #ffe9ee;
  box-shadow: 0 4px 16px rgba(150, 20, 50, 0.42);
}
.fangs::before,
.fangs::after {
  content: '';
  position: absolute;
  bottom: -7px;
  width: 0;
  height: 0;
  border-left: 5px solid transparent;
  border-right: 5px solid transparent;
  border-top: 9px solid #fff4f4;
}
.fangs::before { left: 28%; }
.fangs::after { right: 28%; }

/* 蝙蝠伯爵：紫黑哥特与双翼 */
.style-bubble_bat .chat-bubble {
  background: linear-gradient(145deg, #1b1235, #3b2063 60%, #120c26);
  border: 1.8px solid #a97cff;
  border-radius: 14px;
  color: #efe4ff;
  box-shadow: 0 4px 16px rgba(120, 70, 220, 0.35);
}
.bat-wings::before,
.bat-wings::after {
  content: '';
  position: absolute;
  top: 12px;
  width: 18px;
  height: 16px;
  background: #a97cff;
  clip-path: polygon(100% 0, 0 0, 30% 40%, 0 70%, 45% 60%, 30% 100%, 100% 60%);
  opacity: 0.85;
}
.bat-wings::before { left: -15px; }
.bat-wings::after { right: -15px; transform: scaleX(-1); }

/* 幽灵夜话：半透明幽蓝与波浪尾 */
.style-bubble_ghost .chat-bubble {
  background: linear-gradient(160deg, rgba(182, 228, 255, 0.88), rgba(125, 170, 240, 0.72));
  border: 1.8px solid rgba(214, 242, 255, 0.85);
  border-radius: 18px 18px 18px 18px / 18px 18px 16px 16px;
  color: #162a56;
  backdrop-filter: blur(4px);
}
.ghost-tail {
  left: 18px;
  bottom: -8px;
  width: 26px;
  height: 10px;
  background: rgba(150, 195, 245, 0.85);
  clip-path: polygon(0 0, 100% 0, 80% 100%, 55% 35%, 28% 100%);
}

/* 星愿信笺：星尘渐变 */
.style-bubble_star .chat-bubble {
  background: linear-gradient(135deg, #49318f, #8b4fd8 55%, #d977b8);
  border: 1.8px solid #ffe28a;
  border-radius: 16px;
  color: #fff7e8;
  box-shadow: 0 0 14px rgba(255, 212, 71, 0.28);
}
.star-spark {
  top: -8px;
  right: -6px;
  font-size: 15px;
  color: #ffe28a;
  text-shadow: 0 0 8px rgba(255, 226, 138, 0.9);
}
</style>
