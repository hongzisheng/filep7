<script setup>
import { computed } from 'vue'
import { characterInfo } from '../game/characters'

const props = defineProps({
  character: { type: String, default: 'cat' },
  status: { type: String, default: 'idle' }, // idle | active | busted | frozen | stayed
  name: { type: String, default: '' },
  showName: { type: Boolean, default: true },
  size: { type: Number, default: 150 }, // 立绘高度 px
  skin: { type: String, default: 'default' }, // default | exclusive
  pose: { type: String, default: 'idle' }, // idle | wave | cheer | proud
  showSkinBadge: { type: Boolean, default: false },
  shield: { type: Boolean, default: false }, // 拥有「第二次机会」时显示保护罩
  shieldBurst: { type: Boolean, default: false }, // 保护罩被炸弹炸掉的动画
})

const info = computed(() => characterInfo(props.character))
const id = computed(() => info.value.id)
const busted = computed(() => props.status === 'busted')
const frozen = computed(() => props.status === 'frozen')
const stayed = computed(() => props.status === 'stayed')
const active = computed(() => props.status === 'active')
const isSkin = computed(() => props.skin === 'exclusive' && !busted.value)

const PALETTES = {
  cat: { skin: '#ffe3c6', hair: '#f4a75c', hair2: '#ffd092', coat: '#3a5a91', coat2: '#233c6b', trim: '#ffd47a', eye: '#3a2b3d', cheek: '#ff9a8b' },
  fox: { skin: '#ffe2c4', hair: '#ff8a4c', hair2: '#ffd3a0', coat: '#7a3b46', coat2: '#532630', trim: '#ffd47a', eye: '#3c2833', cheek: '#ff8d7a' },
  owl: { skin: '#ffe7cf', hair: '#7aa4e8', hair2: '#bfd7ff', coat: '#354b84', coat2: '#22325d', trim: '#f4d47a', eye: '#24304b', cheek: '#f5a896' },
  robot: { skin: '#d8eef2', hair: '#8fd6de', hair2: '#c9f4f7', coat: '#4b6b7a', coat2: '#2d4755', trim: '#ffd166', eye: '#1d4352', cheek: '#8be0e8' },
  bunny: { skin: '#ffe7dc', hair: '#ffd0e4', hair2: '#fff2f8', coat: '#9b5b9e', coat2: '#6c3a72', trim: '#ffe7a3', eye: '#553357', cheek: '#ff9ec4' },
  panda: { skin: '#fff7ec', hair: '#30384f', hair2: '#5c6780', coat: '#2f7d68', coat2: '#1f5749', trim: '#ffd166', eye: '#202434', cheek: '#ff9d9d' },
  dragon: { skin: '#ffe0c0', hair: '#ff6b6b', hair2: '#ffb36b', coat: '#8e2f3f', coat2: '#5e1c2b', trim: '#ffd166', eye: '#3d2028', cheek: '#ff8e7a' },
  knight: { skin: '#ffe5ce', hair: '#dce9ff', hair2: '#ffffff', coat: '#5975ad', coat2: '#344a78', trim: '#ffe08a', eye: '#2a3552', cheek: '#f5a79e' },
  mage: { skin: '#ffe3d1', hair: '#b58df5', hair2: '#e3c9ff', coat: '#4a3480', coat2: '#2e1f5c', trim: '#ffd97a', eye: '#3a2859', cheek: '#ff9ec8' },
  sakura: { skin: '#ffe3d2', hair: '#ff9ec4', hair2: '#ffe0ee', coat: '#b8446f', coat2: '#7e2a4d', trim: '#ffe2a8', eye: '#4a2740', cheek: '#ff85ab' },
  frost: { skin: '#f0fbff', hair: '#b7eaff', hair2: '#e9fbff', coat: '#3d7fba', coat2: '#255587', trim: '#e4fcff', eye: '#24527a', cheek: '#9fddff' },
  joker: { skin: '#ffe2c9', hair: '#ffd166', hair2: '#ff8b8b', coat: '#593a8c', coat2: '#392361', trim: '#ff5d7a', eye: '#2f2248', cheek: '#ff8fa3' },
}

// 满 5 星好感度解锁的专属皮肤配色：每位角色独立设计一套华丽造型
const SKIN_PALETTES = {
  cat: { skin: '#ffe9cf', hair: '#d99a4e', hair2: '#ffe0a8', coat: '#1b2b55', coat2: '#0f1838', trim: '#ffd76a', eye: '#3a2b3d', cheek: '#ff9a8b' },
  fox: { skin: '#ffe2c4', hair: '#ff7b5c', hair2: '#ffd3a0', coat: '#a83352', coat2: '#6b1e36', trim: '#ffdf8a', eye: '#3c2833', cheek: '#ff8d7a' },
  owl: { skin: '#ffe7cf', hair: '#648de0', hair2: '#cfe2ff', coat: '#24366d', coat2: '#142049', trim: '#ffd97a', eye: '#24304b', cheek: '#f5a896' },
  robot: { skin: '#f0fafc', hair: '#ffd166', hair2: '#fff2c4', coat: '#b88936', coat2: '#7a571d', trim: '#fff0a8', eye: '#1d4352', cheek: '#8be0e8' },
  bunny: { skin: '#ffe7dc', hair: '#ffc2e0', hair2: '#fff4fa', coat: '#7a3f92', coat2: '#4d2463', trim: '#ffe7a3', eye: '#553357', cheek: '#ff9ec4' },
  panda: { skin: '#fff7ec', hair: '#242c42', hair2: '#5c6780', coat: '#b8323e', coat2: '#7a1b2a', trim: '#ffd166', eye: '#202434', cheek: '#ff9d9d' },
  dragon: { skin: '#ffe0c0', hair: '#ff5a47', hair2: '#ffc06b', coat: '#b8322e', coat2: '#6e141a', trim: '#ffe28a', eye: '#3d2028', cheek: '#ff8e7a' },
  knight: { skin: '#ffe5ce', hair: '#e7f1ff', hair2: '#ffffff', coat: '#d9e4f7', coat2: '#8fa7d4', trim: '#ffd76a', eye: '#2a3552', cheek: '#f5a79e' },
  mage: { skin: '#ffe3d1', hair: '#9b6ef0', hair2: '#e3c9ff', coat: '#2e1e68', coat2: '#170e3f', trim: '#ffe07a', eye: '#3a2859', cheek: '#ff9ec8' },
  sakura: { skin: '#ffe3d2', hair: '#ff86b8', hair2: '#ffe0ee', coat: '#f2f0ff', coat2: '#d3b6e8', trim: '#ff9ec4', eye: '#4a2740', cheek: '#ff85ab' },
  frost: { skin: '#f0fbff', hair: '#a4e4ff', hair2: '#e9fbff', coat: '#e6f8ff', coat2: '#8cc9f2', trim: '#dff9ff', eye: '#24527a', cheek: '#9fddff' },
  joker: { skin: '#ffe2c9', hair: '#ffd166', hair2: '#ff8b8b', coat: '#c99a2e', coat2: '#8a6314', trim: '#fff2b8', eye: '#2f2248', cheek: '#ff8fa3' },
}

const p = computed(() => (isSkin.value ? SKIN_PALETTES[id.value] : PALETTES[id.value]) || PALETTES.cat)
const charred = computed(() => busted.value ? '#2c2730' : null)
const charred2 = computed(() => busted.value ? '#16141b' : null)

// 姿势：不同好感度解锁的手臂姿态
const pose = computed(() => props.pose || 'idle')
const armLeft = computed(() => {
  if (pose.value === 'cheer') return { d: 'M54 146 Q30 116 30 92', hand: [30, 90] }
  if (pose.value === 'proud') return { d: 'M54 146 Q32 156 46 174', hand: [46, 174] }
  return { d: 'M54 146 Q38 160 42 184', hand: [42, 186] }
})
const armRight = computed(() => {
  if (pose.value === 'cheer') return { d: 'M126 146 Q150 116 150 92', hand: [150, 90] }
  if (pose.value === 'wave') return { d: 'M126 146 Q154 124 152 96', hand: [152, 94] }
  if (pose.value === 'proud') return { d: 'M126 146 Q148 156 134 174', hand: [134, 174] }
  return { d: 'M126 146 Q142 160 138 184', hand: [138, 186] }
})
</script>

<template>
  <div
    class="char-figure"
    :class="[
      `status-${status}`,
      `char-${id}`,
      { 'is-busted': busted, 'is-frozen': frozen, 'is-stayed': stayed, 'is-active': active, 'is-skin': isSkin, 'shield-bursting': shieldBurst, [`pose-${pose}`]: true },
    ]"
    :style="{ '--fig-h': `${size}px`, '--fig-color': info.color }"
    :title="`${info.name}${isSkin ? ' · ' + info.skin_name : ''}${status === 'busted' ? ' · 爆牌焦黑' : status === 'frozen' ? ' · 冻结冰封' : status === 'stayed' ? ' · 停牌' : ''}`"
  >
    <div class="fig-aura" aria-hidden="true"></div>
    <div class="fig-ground" aria-hidden="true"></div>

    <svg class="fig-svg" viewBox="0 0 180 240" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs>
        <linearGradient :id="`coat-${id}-${isSkin ? 'skin' : 'base'}-${status}`" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" :stop-color="charred || p.coat" />
          <stop offset="100%" :stop-color="charred2 || p.coat2" />
        </linearGradient>
        <linearGradient :id="`hair-${id}-${isSkin ? 'skin' : 'base'}-${status}`" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" :stop-color="charred || p.hair" />
          <stop offset="100%" :stop-color="charred2 || p.hair2" />
        </linearGradient>
        <linearGradient id="ice-glass" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#dff9ff" stop-opacity="0.72" />
          <stop offset="55%" stop-color="#79d6ff" stop-opacity="0.42" />
          <stop offset="100%" stop-color="#2f9fe8" stop-opacity="0.66" />
        </linearGradient>
        <radialGradient id="gold-glow">
          <stop offset="0%" stop-color="#ffe680" stop-opacity="0.72" />
          <stop offset="100%" stop-color="#ffb830" stop-opacity="0" />
        </radialGradient>
      </defs>

      <!-- 光环与脚下阴影 -->
      <ellipse v-if="active" cx="90" cy="132" rx="78" ry="88" fill="url(#gold-glow)" />
      <ellipse cx="90" cy="224" rx="52" ry="10" fill="#050a1f" opacity="0.5" />

      <g class="fig-body">
        <!-- 尾巴 / 披风装饰（身后） -->
        <template v-if="id === 'fox' || id === 'sakura'">
          <path d="M128 182 C166 172 170 130 150 116 C158 142 142 150 126 158 Z" :fill="charred || p.hair" />
          <path d="M150 116 C158 142 142 150 126 158 C140 146 148 134 150 116 Z" :fill="charred || '#fff5ee'" />
        </template>
        <template v-if="id === 'cat'">
          <path d="M128 184 C164 180 168 146 152 134 C155 158 142 166 126 170 Z" :fill="charred || p.hair" />
        </template>
        <template v-if="id === 'dragon'">
          <path d="M126 160 L160 134 L156 168 L132 178 Z" :fill="charred || '#ff9b7a'" opacity=".9" />
          <path d="M52 160 L18 134 L22 168 L48 178 Z" :fill="charred || '#ff9b7a'" opacity=".9" />
        </template>
        <template v-if="id === 'frost' || id === 'mage'">
          <path d="M54 146 Q26 176 34 212 L146 212 Q154 176 126 146 Z" :fill="charred || p.coat2" opacity=".82" />
        </template>

        <!-- 腿与鞋 -->
        <rect x="66" y="184" width="17" height="30" rx="7" :fill="charred2 || '#2a2b45'" />
        <rect x="97" y="184" width="17" height="30" rx="7" :fill="charred2 || '#2a2b45'" />
        <ellipse cx="72" cy="216" rx="15" ry="8" :fill="charred2 || p.trim" />
        <ellipse cx="108" cy="216" rx="15" ry="8" :fill="charred2 || p.trim" />

        <!-- 身体 / 外套 -->
        <path d="M52 150 Q52 128 74 124 L106 124 Q128 128 128 150 L134 190 Q90 202 46 190 Z" :fill="`url(#coat-${id}-${isSkin ? 'skin' : 'base'}-${status})`" stroke="#10142b" stroke-width="2.5" />
        <path d="M74 126 L90 150 L106 126" fill="none" :stroke="charred || p.trim" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" />
        <path d="M90 150 L90 194" :stroke="charred || p.trim" stroke-width="3" opacity=".85" />
        <circle cx="90" cy="162" r="4" :fill="charred || p.trim" />
        <circle cx="90" cy="178" r="4" :fill="charred || p.trim" />

        <!-- 手臂（随好感度姿势变化） -->
        <path :d="armLeft.d" class="arm arm-left" fill="none" :stroke="charred || p.coat" stroke-width="15" stroke-linecap="round" />
        <path :d="armRight.d" class="arm arm-right" fill="none" :stroke="charred || p.coat" stroke-width="15" stroke-linecap="round" />
        <circle :cx="armLeft.hand[0]" :cy="armLeft.hand[1]" r="8" :fill="charred || p.skin" class="hand hand-left" />
        <circle :cx="armRight.hand[0]" :cy="armRight.hand[1]" r="8" :fill="charred || p.skin" class="hand hand-right" />

        <!-- 满好感度专属皮肤：金色光环、星芒与礼服腰饰 -->
        <g v-if="isSkin" class="skin-ornaments">
          <ellipse cx="90" cy="76" rx="54" ry="54" fill="none" stroke="#ffe68a" stroke-width="2.5" stroke-dasharray="6 5" opacity=".85" />
          <path d="M52 150 Q90 164 128 150" fill="none" :stroke="p.trim" stroke-width="4" stroke-linecap="round" />
          <circle cx="90" cy="156" r="5" fill="#fff3bf" stroke="#e6b64a" stroke-width="1.5" />
          <text x="26" y="88" font-size="13" fill="#ffe68a" class="skin-spark s1">✦</text>
          <text x="146" y="116" font-size="11" fill="#fff3bf" class="skin-spark s2">✧</text>
          <text x="40" y="142" font-size="10" fill="#ffe68a" class="skin-spark s3">✦</text>
          <path d="M74 42 L90 24 L106 42 Q90 36 74 42 Z" fill="#ffe68a" stroke="#c98e2b" stroke-width="1.5" />
          <circle cx="90" cy="24" r="3.5" fill="#fff6d2" />
        </g>

        <!-- 手中道具 -->
        <template v-if="id === 'mage' || id === 'frost'">
          <path d="M145 186 L154 146" stroke="#e9d9a8" stroke-width="4" stroke-linecap="round" />
          <path d="M154 136 L160 148 L172 150 L162 158 L164 170 L154 163 L144 170 L146 158 L136 150 L148 148 Z" :fill="charred || (id === 'frost' ? '#9de9ff' : '#ffd97a')" />
        </template>
        <template v-else-if="id === 'knight'">
          <path d="M144 190 L158 136" stroke="#dfe8ff" stroke-width="5" stroke-linecap="round" />
          <path d="M144 166 L162 166" stroke="#ffd97a" stroke-width="5" stroke-linecap="round" />
        </template>
        <template v-else-if="id === 'joker'">
          <rect x="132" y="160" width="22" height="30" rx="3" transform="rotate(14 143 175)" fill="#fff4e4" stroke="#593a8c" stroke-width="2" />
          <path d="M138 170 L148 178 M148 170 L138 178" stroke="#ff5d7a" stroke-width="2.5" stroke-linecap="round" />
        </template>

        <!-- 头 -->
        <g class="fig-head">
          <!-- 耳朵 / 头饰（背后） -->
          <template v-if="id === 'cat' || id === 'fox' || id === 'sakura'">
            <path :d="id === 'cat' ? 'M54 74 L48 32 L80 58 Z' : 'M48 76 L38 20 L82 56 Z'" :fill="charred || p.hair" stroke="#10142b" stroke-width="2.5" stroke-linejoin="round" />
            <path :d="id === 'cat' ? 'M126 74 L132 32 L100 58 Z' : 'M132 76 L142 20 L98 56 Z'" :fill="charred || p.hair" stroke="#10142b" stroke-width="2.5" stroke-linejoin="round" />
            <path :d="id === 'cat' ? 'M57 68 L54 44 L72 58 Z' : 'M53 68 L47 34 L74 56 Z'" :fill="charred || p.hair2" />
            <path :d="id === 'cat' ? 'M123 68 L126 44 L108 58 Z' : 'M127 68 L133 34 L106 56 Z'" :fill="charred || p.hair2" />
          </template>
          <template v-else-if="id === 'bunny'">
            <ellipse cx="63" cy="32" rx="11" ry="30" transform="rotate(-12 63 32)" :fill="charred || p.hair" stroke="#10142b" stroke-width="2.5" />
            <ellipse cx="117" cy="32" rx="11" ry="30" transform="rotate(12 117 32)" :fill="charred || p.hair" stroke="#10142b" stroke-width="2.5" />
            <ellipse cx="63" cy="34" rx="5" ry="21" transform="rotate(-12 63 34)" :fill="charred || '#ff9ec4'" />
            <ellipse cx="117" cy="34" rx="5" ry="21" transform="rotate(12 117 34)" :fill="charred || '#ff9ec4'" />
          </template>
          <template v-else-if="id === 'panda'">
            <circle cx="56" cy="54" r="16" :fill="charred || p.hair" />
            <circle cx="124" cy="54" r="16" :fill="charred || p.hair" />
          </template>
          <template v-else-if="id === 'dragon'">
            <path d="M56 60 Q40 34 34 18 Q56 28 68 52 Z" :fill="charred || '#ffd166'" stroke="#10142b" stroke-width="2" />
            <path d="M124 60 Q140 34 146 18 Q124 28 112 52 Z" :fill="charred || '#ffd166'" stroke="#10142b" stroke-width="2" />
          </template>
          <template v-else-if="id === 'robot'">
            <line x1="90" y1="48" x2="90" y2="22" stroke="#9fe3e8" stroke-width="4" />
            <circle cx="90" cy="19" r="7" :fill="charred || '#ffd166'" />
          </template>

          <!-- 脸 -->
          <rect v-if="id === 'robot'" x="48" y="50" width="84" height="72" rx="18" :fill="charred || '#b9dfe4'" stroke="#10142b" stroke-width="2.5" />
          <ellipse v-else cx="90" cy="88" rx="42" ry="44" :fill="charred || p.skin" stroke="#10142b" stroke-width="2.5" />

          <!-- 头发 / 帽子（前） -->
          <template v-if="['cat', 'fox', 'sakura', 'bunny', 'panda', 'dragon'].includes(id)">
            <path d="M48 82 Q46 44 90 42 Q134 44 132 82 Q118 66 104 66 Q90 78 76 66 Q62 66 48 82 Z" :fill="`url(#hair-${id}-${isSkin ? 'skin' : 'base'}-${status})`" stroke="#10142b" stroke-width="2" />
          </template>
          <template v-else-if="id === 'owl'">
            <path d="M48 76 Q52 44 90 42 Q128 44 132 76 L118 62 L90 70 L62 62 Z" :fill="`url(#hair-${id}-${isSkin ? 'skin' : 'base'}-${status})`" stroke="#10142b" stroke-width="2" />
            <circle cx="62" cy="54" r="9" :fill="charred || p.hair" />
            <circle cx="118" cy="54" r="9" :fill="charred || p.hair" />
          </template>
          <template v-else-if="id === 'mage'">
            <path d="M44 62 Q90 72 136 62 Q126 54 116 56 Q90 36 64 56 Z" :fill="charred || p.hair" />
            <path d="M56 56 L92 -4 L126 56 Z" :fill="charred || p.coat" stroke="#10142b" stroke-width="2.5" stroke-linejoin="round" />
            <path d="M52 56 Q90 66 130 56 L130 63 Q90 72 52 63 Z" :fill="charred || p.trim" />
            <text x="92" y="38" font-size="13" fill="#ffd97a" text-anchor="middle">✦</text>
          </template>
          <template v-else-if="id === 'knight'">
            <path d="M50 74 Q50 40 90 40 Q130 40 130 74 Z" :fill="charred || '#b7d7ff'" stroke="#10142b" stroke-width="2.5" />
            <path d="M90 40 Q96 18 116 12 Q104 32 96 44 Z" :fill="charred || '#ff7b8a'" />
            <rect x="62" y="62" width="56" height="10" rx="5" :fill="charred2 || '#344a78'" />
          </template>
          <template v-else-if="id === 'frost'">
            <path d="M48 80 Q46 42 90 42 Q134 42 132 80 Q114 62 90 66 Q66 62 48 80 Z" :fill="`url(#hair-${id}-${isSkin ? 'skin' : 'base'}-${status})`" />
            <path d="M60 52 L72 32 L82 48 L90 24 L98 48 L108 32 L120 52 Z" :fill="charred || '#dff9ff'" stroke="#7fd4ff" stroke-width="2" />
            <circle cx="90" cy="30" r="5" fill="#9de9ff" />
          </template>
          <template v-else-if="id === 'joker'">
            <path d="M52 60 Q60 28 90 46 Q120 28 128 60 Q110 50 90 58 Q70 50 52 60 Z" :fill="charred || '#ff5d7a'" stroke="#10142b" stroke-width="2" />
            <circle cx="52" cy="60" r="7" :fill="charred || '#ffd166'" />
            <circle cx="128" cy="60" r="7" :fill="charred || '#ffd166'" />
            <circle cx="90" cy="40" r="7" :fill="charred || '#9de9ff'" />
          </template>

          <!-- 眼睛 / 表情 -->
          <template v-if="busted">
            <path d="M68 84 L80 96 M80 84 L68 96" stroke="#ff8b4a" stroke-width="4" stroke-linecap="round" />
            <path d="M100 84 L112 96 M112 84 L100 96" stroke="#ff8b4a" stroke-width="4" stroke-linecap="round" />
            <path d="M80 112 Q90 104 100 112" fill="none" stroke="#ff8b4a" stroke-width="3" stroke-linecap="round" />
          </template>
          <template v-else-if="stayed">
            <path d="M66 92 Q74 84 82 92" fill="none" :stroke="charred || p.eye" stroke-width="3.5" stroke-linecap="round" />
            <path d="M98 92 Q106 84 114 92" fill="none" :stroke="charred || p.eye" stroke-width="3.5" stroke-linecap="round" />
            <path d="M82 108 Q90 116 98 108" fill="none" :stroke="charred || p.eye" stroke-width="3" stroke-linecap="round" />
          </template>
          <template v-else-if="id === 'robot'">
            <rect x="60" y="78" width="60" height="24" rx="9" :fill="frozen ? '#8fdcff' : '#1d4352'" />
            <circle cx="76" cy="90" r="5" :fill="frozen ? '#e8fbff' : '#9fe3e8'" />
            <circle cx="104" cy="90" r="5" :fill="frozen ? '#e8fbff' : '#9fe3e8'" />
            <path d="M82 112 L98 112" stroke="#1d4352" stroke-width="3" stroke-linecap="round" />
          </template>
          <template v-else-if="id === 'owl'">
            <circle cx="73" cy="90" r="14" :fill="frozen ? '#dff9ff' : '#fff6e8'" stroke="#24304b" stroke-width="2" />
            <circle cx="107" cy="90" r="14" :fill="frozen ? '#dff9ff' : '#fff6e8'" stroke="#24304b" stroke-width="2" />
            <circle cx="73" cy="90" r="6" :fill="p.eye" />
            <circle cx="107" cy="90" r="6" :fill="p.eye" />
            <path d="M85 104 L95 104 L90 114 Z" :fill="charred || '#ffbe55'" />
          </template>
          <template v-else-if="id === 'panda'">
            <ellipse cx="73" cy="91" rx="13" ry="15" :fill="charred || '#30384f'" transform="rotate(-14 73 91)" />
            <ellipse cx="107" cy="91" rx="13" ry="15" :fill="charred || '#30384f'" transform="rotate(14 107 91)" />
            <circle cx="74" cy="90" r="4" fill="#fff" />
            <circle cx="106" cy="90" r="4" fill="#fff" />
            <ellipse cx="90" cy="107" rx="5" ry="3.5" fill="#30384f" />
          </template>
          <template v-else>
            <ellipse cx="73" cy="91" rx="6.5" ry="8" :fill="charred || p.eye" />
            <ellipse cx="107" cy="91" rx="6.5" ry="8" :fill="charred || p.eye" />
            <circle cx="75" cy="88" r="2.2" fill="#fff" />
            <circle cx="109" cy="88" r="2.2" fill="#fff" />
            <path d="M84 110 Q90 116 96 110" fill="none" :stroke="charred || p.eye" stroke-width="2.8" stroke-linecap="round" />
          </template>
          <ellipse v-if="!busted && !frozen" cx="58" cy="103" rx="7" ry="4" :fill="p.cheek" opacity=".7" />
          <ellipse v-if="!busted && !frozen" cx="122" cy="103" rx="7" ry="4" :fill="p.cheek" opacity=".7" />

          <!-- 樱花 / 小丑点缀 -->
          <template v-if="id === 'sakura' && !busted">
            <text x="122" y="62" font-size="14" fill="#ffe0ee">✿</text>
            <text x="50" y="68" font-size="11" fill="#ffe0ee">✿</text>
          </template>
        </g>
      </g>

      <!-- 爆牌：焦黑裂纹、黑烟与火星 -->
      <g v-if="busted" class="bust-effects">
        <path d="M62 152 L72 166 L64 178 M110 146 L104 162 L116 174" stroke="#ff6a2b" stroke-width="2.5" opacity=".85" fill="none" />
        <circle cx="52" cy="64" r="10" fill="#3b3b48" opacity=".65" class="smoke s1" />
        <circle cx="126" cy="52" r="13" fill="#33323d" opacity=".6" class="smoke s2" />
        <circle cx="98" cy="26" r="9" fill="#464450" opacity=".55" class="smoke s3" />
        <circle cx="60" cy="130" r="2.5" fill="#ff8a3d" class="ember e1" />
        <circle cx="126" cy="118" r="3" fill="#ffd166" class="ember e2" />
        <circle cx="112" cy="40" r="2.5" fill="#ff5a36" class="ember e3" />
      </g>

      <!-- 冻结：整块冰晶罩 + 冰锥 + 雪花 -->
      <g v-if="frozen" class="frozen-effects">
        <path d="M36 196 L32 66 L54 24 L126 24 L148 66 L144 196 Z" fill="url(#ice-glass)" stroke="#c7f4ff" stroke-width="3" stroke-linejoin="round" />
        <path d="M54 24 L68 60 L90 26 L112 60 L126 24 M32 66 L68 82 L110 68 L148 66 M36 196 L60 168 L90 192 L120 164 L144 196" fill="none" stroke="#e8fcff" stroke-width="2" opacity=".85" />
        <path d="M40 68 L46 90 L52 68 M128 64 L134 86 L140 64" fill="#dff9ff" opacity=".9" />
        <text x="34" y="46" font-size="15" fill="#e8fcff" class="snowflake f1">❄</text>
        <text x="140" y="40" font-size="12" fill="#e8fcff" class="snowflake f2">❄</text>
        <text x="146" y="160" font-size="14" fill="#e8fcff" class="snowflake f3">❄</text>
      </g>

      <!-- 停牌：锁定徽标 -->
      <g v-if="stayed" class="stay-effects">
        <circle cx="144" cy="62" r="17" fill="#21355e" stroke="#ffd47a" stroke-width="2.5" />
        <rect x="137" y="59" width="14" height="11" rx="2.5" fill="#ffd47a" />
        <path d="M140 59 V55 A4 4 0 0 1 148 55 V59" fill="none" stroke="#ffd47a" stroke-width="2.5" />
      </g>
    </svg>

    <!-- 第二次机会：角色保护罩 -->
    <div v-if="shield || shieldBurst" class="fig-shield" :class="{ bursting: shieldBurst }" aria-hidden="true">
      <svg viewBox="0 0 180 240" class="shield-svg">
        <defs>
          <radialGradient :id="`shield-dome-${id}`" cx="42%" cy="32%" r="72%">
            <stop offset="0%" stop-color="#e6ffff" stop-opacity="0.44" />
            <stop offset="48%" stop-color="#58d7ff" stop-opacity="0.24" />
            <stop offset="82%" stop-color="#7c8bff" stop-opacity="0.32" />
            <stop offset="100%" stop-color="#b8f4ff" stop-opacity="0.62" />
          </radialGradient>
          <linearGradient :id="`shield-rim-${id}`" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#e9ffff" />
            <stop offset="45%" stop-color="#6fe4ff" />
            <stop offset="100%" stop-color="#b48cff" />
          </linearGradient>
        </defs>
        <ellipse cx="90" cy="126" rx="80" ry="106" :fill="`url(#shield-dome-${id})`" :stroke="`url(#shield-rim-${id})`" stroke-width="3.2" />
        <ellipse cx="90" cy="126" rx="73" ry="99" fill="none" stroke="#ffffff" stroke-opacity="0.42" stroke-width="1.3" stroke-dasharray="9 8" />
        <path d="M42 66 Q66 34 106 32" fill="none" stroke="#ffffff" stroke-opacity="0.75" stroke-width="5" stroke-linecap="round" />
        <path d="M126 206 Q142 194 150 172" fill="none" stroke="#d9fbff" stroke-opacity="0.6" stroke-width="3" stroke-linecap="round" />
        <g class="shield-emblem">
          <path d="M90 12 L110 20 V38 C110 52 101 61 90 66 C79 61 70 52 70 38 V20 Z" fill="#8eeaff" fill-opacity="0.3" stroke="#dffcff" stroke-width="2.2" />
          <path d="m81 38 6.5 6.5L100 31" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" />
        </g>
      </svg>
      <span class="shield-tag">🛡 第二次机会</span>
    </div>

    <!-- 炸弹炸碎保护罩特效 -->
    <div v-if="shieldBurst" class="fig-bomb" aria-hidden="true">
      <div class="bomb-drop">
        <svg viewBox="0 0 80 80">
          <path d="M48 22 Q58 8 68 13" fill="none" stroke="#d9a25b" stroke-width="4" stroke-linecap="round" />
          <circle cx="69" cy="12" r="6" fill="#fff3a0" class="bomb-spark" />
          <circle cx="38" cy="48" r="24" fill="#252735" stroke="#0d0f1a" stroke-width="3" />
          <ellipse cx="29" cy="38" rx="7" ry="4" transform="rotate(-35 29 38)" fill="#6f768f" opacity=".7" />
          <rect x="34" y="20" width="10" height="7" rx="2" fill="#4b5166" />
        </svg>
      </div>
      <div class="bomb-blast"></div>
      <div class="bomb-ring"></div>
      <div class="shield-shards">
        <i v-for="n in 8" :key="n" :style="{ '--i': n }"></i>
      </div>
    </div>

    <span v-if="showName || showSkinBadge" class="fig-name">
      {{ showName ? info.name : '' }}
      <em v-if="showSkinBadge" class="skin-badge" :class="{ locked: !isSkin }">满好感专属</em>
    </span>
  </div>
</template>

<style scoped>
.char-figure {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  width: calc(var(--fig-h) * 0.75);
  height: var(--fig-h);
  pointer-events: auto;
  user-select: none;
  filter: drop-shadow(0 8px 14px rgba(0, 0, 0, 0.42));
}

.fig-svg {
  width: 100%;
  height: 100%;
  overflow: visible;
  position: relative;
  z-index: 1;
}

.fig-body {
  transform-origin: 90px 220px;
  animation: figureIdle 3.2s ease-in-out infinite;
}

.fig-ground {
  position: absolute;
  bottom: 2%;
  width: 62%;
  height: 8%;
  border-radius: 50%;
  background: radial-gradient(ellipse, rgba(4, 10, 30, 0.7), transparent 70%);
}

.fig-aura {
  position: absolute;
  inset: 10% -12% 4%;
  border-radius: 50%;
  opacity: 0;
  background: radial-gradient(circle, rgba(255, 220, 110, 0.4), transparent 66%);
  transition: opacity 0.3s;
}

.is-active .fig-aura {
  opacity: 1;
  animation: auraPulse 1.8s ease-in-out infinite;
}

.is-active .fig-svg {
  filter: drop-shadow(0 0 12px rgba(255, 212, 71, 0.55));
}

.is-busted .fig-body {
  animation: bustShake 0.45s ease-in-out 2;
  filter: saturate(0.28) brightness(0.72);
}

.is-frozen .fig-body {
  animation: freezeShiver 0.22s linear infinite;
  filter: hue-rotate(25deg) saturate(0.75) brightness(1.06);
}

.is-stayed .fig-body {
  animation-duration: 5s;
}

.is-skin .fig-svg {
  filter: drop-shadow(0 0 10px rgba(255, 224, 130, 0.45));
}

.pose-wave .hand-right,
.pose-wave .arm-right {
  transform-origin: 150px 96px;
  animation: handWave 1.1s ease-in-out infinite;
}

.pose-cheer .fig-body {
  animation: figureCheer 1.2s ease-in-out infinite;
}

.pose-proud .fig-head {
  transform-origin: 90px 120px;
  transform: rotate(-5deg);
}

.skin-spark { animation: emberBlink 1.6s ease-in-out infinite; }
.skin-spark.s2 { animation-delay: -0.5s; }
.skin-spark.s3 { animation-delay: -1s; }

.skin-badge {
  display: inline-block;
  margin-left: 4px;
  padding: 1px 5px;
  border-radius: 6px;
  background: linear-gradient(135deg, #ffd76a, #f0a63a);
  color: #3b2609;
  font-size: 9px;
  font-style: normal;
  font-weight: 800;
  letter-spacing: 0;
  vertical-align: middle;
}

.skin-badge.locked {
  background: rgba(255, 255, 255, 0.16);
  color: #d9d4ea;
}

@keyframes handWave {
  0%, 100% { transform: rotate(-8deg); }
  50% { transform: rotate(14deg); }
}

@keyframes figureCheer {
  0%, 100% { transform: translateY(0) rotate(0deg); }
  50% { transform: translateY(-8px) rotate(-1.5deg); }
}

.fig-name {
  position: relative;
  z-index: 2;
  margin-top: -6px;
  padding: 2px 9px;
  border-radius: 99px;
  background: rgba(9, 14, 36, 0.82);
  border: 1px solid rgba(255, 255, 255, 0.22);
  color: #f5ecff;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.03em;
  white-space: nowrap;
  text-shadow: 0 1px 3px #000;
}

.is-busted .fig-name {
  border-color: rgba(255, 110, 70, 0.65);
  color: #ffc0a3;
}

.is-frozen .fig-name {
  border-color: rgba(145, 226, 255, 0.75);
  color: #d6f6ff;
}

.smoke { animation: smokeRise 2.2s ease-out infinite; }
.smoke.s2 { animation-delay: -0.7s; }
.smoke.s3 { animation-delay: -1.4s; }
.ember { animation: emberBlink 1s ease-in-out infinite; }
.ember.e2 { animation-delay: -0.35s; }
.ember.e3 { animation-delay: -0.7s; }
.snowflake { animation: snowFloat 2.4s ease-in-out infinite; }
.snowflake.f2 { animation-delay: -0.8s; }
.snowflake.f3 { animation-delay: -1.5s; }

@keyframes figureIdle {
  0%, 100% { transform: translateY(0) rotate(0deg); }
  50% { transform: translateY(-4px) rotate(0.8deg); }
}

@keyframes auraPulse {
  0%, 100% { opacity: 0.7; transform: scale(0.96); }
  50% { opacity: 1; transform: scale(1.04); }
}

@keyframes bustShake {
  0%, 100% { transform: translateX(0) rotate(0); }
  25% { transform: translateX(-6px) rotate(-3deg); }
  75% { transform: translateX(6px) rotate(3deg); }
}

@keyframes freezeShiver {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-1.4px); }
  75% { transform: translateX(1.4px); }
}

@keyframes smokeRise {
  0% { transform: translateY(10px) scale(0.65); opacity: 0.15; }
  40% { opacity: 0.75; }
  100% { transform: translateY(-34px) scale(1.5); opacity: 0; }
}

@keyframes emberBlink {
  0%, 100% { opacity: 0.2; transform: scale(0.7); }
  50% { opacity: 1; transform: scale(1.3); }
}

@keyframes snowFloat {
  0%, 100% { transform: translateY(0) rotate(0deg); opacity: 0.85; }
  50% { transform: translateY(8px) rotate(22deg); opacity: 1; }
}

/* -------------------------------------------------------- 第二次机会保护罩与炸弹 */
.fig-shield {
  position: absolute;
  left: 50%;
  top: 0;
  width: 116%;
  height: 96%;
  transform: translateX(-50%);
  z-index: 6;
  pointer-events: none;
  animation: shieldFloat 2.8s ease-in-out infinite;
}

.shield-svg {
  width: 100%;
  height: 100%;
  overflow: visible;
  filter: drop-shadow(0 0 10px rgba(110, 228, 255, 0.55));
  animation: shieldAppear 0.45s var(--ease-pop, cubic-bezier(.2,1.3,.4,1)) both;
}

.shield-emblem {
  transform-origin: 90px 40px;
  animation: shieldEmblem 2s ease-in-out infinite;
}

.shield-tag {
  position: absolute;
  left: 50%;
  top: 26%;
  transform: translateX(-50%);
  padding: 2px 8px;
  border-radius: 99px;
  background: rgba(12, 40, 72, 0.78);
  border: 1px solid rgba(160, 240, 255, 0.8);
  color: #dffbff;
  font-size: 10px;
  font-weight: 800;
  white-space: nowrap;
  letter-spacing: 0.02em;
  box-shadow: 0 0 12px rgba(96, 224, 255, 0.45);
}

.fig-shield.bursting {
  animation: shieldShatter 0.95s ease-out 0.42s both;
}

.fig-shield.bursting .shield-tag {
  opacity: 0;
}

.fig-bomb {
  position: absolute;
  inset: 0;
  z-index: 9;
  pointer-events: none;
}

.bomb-drop {
  position: absolute;
  left: 50%;
  top: -14%;
  width: 32%;
  aspect-ratio: 1;
  transform-origin: center;
  animation: bombFall 0.46s cubic-bezier(.55, .05, .9, .6) both;
}

.bomb-drop svg {
  width: 100%;
  height: 100%;
  overflow: visible;
  filter: drop-shadow(0 4px 8px rgba(0, 0, 0, 0.5));
}

.bomb-spark {
  animation: bombSpark 0.16s ease-in-out infinite alternate;
}

.bomb-blast {
  position: absolute;
  left: 50%;
  top: 48%;
  width: 36%;
  height: 30%;
  border-radius: 50%;
  transform: translate(-50%, -50%) scale(0);
  background: radial-gradient(circle, #fff9c8 0%, #ffd15c 24%, #ff7a2f 52%, rgba(255, 70, 40, 0.35) 74%, transparent 100%);
  box-shadow: 0 0 30px rgba(255, 168, 60, 0.9);
  animation: bombBlast 0.62s ease-out 0.42s both;
}

.bomb-ring {
  position: absolute;
  left: 50%;
  top: 48%;
  width: 42%;
  height: 34%;
  border: 4px solid rgba(190, 246, 255, 0.9);
  border-radius: 50%;
  transform: translate(-50%, -50%) scale(0.2);
  box-shadow: 0 0 20px rgba(130, 232, 255, 0.75), inset 0 0 14px rgba(130, 232, 255, 0.5);
  animation: bombShockRing 0.65s ease-out 0.44s both;
}

.shield-shards i {
  position: absolute;
  left: 50%;
  top: 48%;
  width: 12px;
  height: 18px;
  background: linear-gradient(160deg, rgba(235, 255, 255, 0.95), rgba(94, 214, 255, 0.55));
  border: 1px solid rgba(255, 255, 255, 0.9);
  clip-path: polygon(50% 0%, 100% 75%, 20% 100%);
  opacity: 0;
  animation: shieldShard 0.78s ease-out 0.45s both;
}

.shield-shards i:nth-child(1) { --sx: -68px; --sy: -52px; --sr: -120deg; }
.shield-shards i:nth-child(2) { --sx: -42px; --sy: -78px; --sr: -45deg; }
.shield-shards i:nth-child(3) { --sx: 30px; --sy: -82px; --sr: 55deg; }
.shield-shards i:nth-child(4) { --sx: 72px; --sy: -40px; --sr: 130deg; }
.shield-shards i:nth-child(5) { --sx: -74px; --sy: 22px; --sr: -180deg; }
.shield-shards i:nth-child(6) { --sx: 78px; --sy: 24px; --sr: 175deg; }
.shield-shards i:nth-child(7) { --sx: -36px; --sy: 60px; --sr: -90deg; }
.shield-shards i:nth-child(8) { --sx: 44px; --sy: 64px; --sr: 95deg; }

.shield-bursting .fig-svg {
  animation: bombShake 0.55s ease-out 0.42s both;
}

@keyframes shieldAppear {
  0% { opacity: 0; transform: scale(0.55); }
  65% { opacity: 1; transform: scale(1.08); }
  100% { opacity: 1; transform: scale(1); }
}

@keyframes shieldFloat {
  0%, 100% { transform: translateX(-50%) translateY(0); }
  50% { transform: translateX(-50%) translateY(-3px); }
}

@keyframes shieldEmblem {
  0%, 100% { transform: translateY(0) scale(1); opacity: 0.95; }
  50% { transform: translateY(-3px) scale(1.08); opacity: 1; }
}

@keyframes bombFall {
  0% { opacity: 0; transform: translate(-50%, -30px) rotate(-25deg) scale(0.7); }
  18% { opacity: 1; }
  85% { opacity: 1; transform: translate(-50%, 160px) rotate(35deg) scale(1.15); }
  100% { opacity: 0; transform: translate(-50%, 170px) rotate(40deg) scale(1.3); }
}

@keyframes bombSpark {
  0% { transform: scale(0.7); opacity: 0.6; }
  100% { transform: scale(1.45); opacity: 1; }
}

@keyframes bombBlast {
  0% { opacity: 0; transform: translate(-50%, -50%) scale(0.2); }
  22% { opacity: 1; transform: translate(-50%, -50%) scale(1.15); }
  100% { opacity: 0; transform: translate(-50%, -50%) scale(2.6); }
}

@keyframes bombShockRing {
  0% { opacity: 0.95; transform: translate(-50%, -50%) scale(0.25); }
  100% { opacity: 0; transform: translate(-50%, -50%) scale(2.3); }
}

@keyframes shieldShatter {
  0% { opacity: 1; filter: brightness(1); transform: translateX(-50%) scale(1); }
  18% { opacity: 1; filter: brightness(2.4); transform: translateX(-50%) scale(1.12) rotate(2deg); }
  45% { opacity: 0.55; filter: brightness(1.5); transform: translateX(-50%) scale(1.3) rotate(-3deg); }
  100% { opacity: 0; transform: translateX(-50%) scale(1.55) rotate(6deg); }
}

@keyframes shieldShard {
  0% { opacity: 0.95; transform: translate(-50%, -50%) scale(0.6) rotate(0deg); }
  100% { opacity: 0; transform: translate(calc(-50% + var(--sx)), calc(-50% + var(--sy))) scale(0.9) rotate(var(--sr)); }
}

@keyframes bombShake {
  0%, 100% { transform: translateX(0) rotate(0); }
  20% { transform: translateX(-7px) rotate(-3deg); }
  45% { transform: translateX(6px) rotate(2.5deg); }
  70% { transform: translateX(-4px) rotate(-1.5deg); }
}
</style>
