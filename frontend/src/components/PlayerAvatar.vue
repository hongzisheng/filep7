<script setup>
import { computed } from 'vue'
import { isImageAvatar, avatarText } from '../game/cards'

const props = defineProps({
  player: { type: Object, default: null },
  avatar: { type: String, default: '' },
  name: { type: String, default: '?' },
  seat: { type: Number, default: 0 },
  isAi: { type: Boolean, default: false },
  size: { type: String, default: 'md' }, // sm | md | lg
})

const rawAvatar = computed(() => props.avatar ?? props.player?.avatar ?? '')
const photo = computed(() => isImageAvatar(rawAvatar.value))
const label = computed(() => avatarText(rawAvatar.value, props.name || props.player?.name, props.isAi || props.player?.is_ai))

// 按座位分配 4 套斗地主风格 Q 版角色，保证同桌形象不重复
const CHARACTERS = [
  { key: 'joker', bg1: '#ff7a6b', bg2: '#c92a5d', shirt: '#4c6ef5', hair: '#2b2345', trim: '#ffd447', hat: 'joker' },
  { key: 'cowboy', bg1: '#f2a65a', bg2: '#b45309', shirt: '#e11d48', hair: '#4a2c1a', trim: '#fde68a', hat: 'cowboy' },
  { key: 'knight', bg1: '#4dabf7', bg2: '#1c4ed8', shirt: '#334155', hair: '#93c5fd', trim: '#e2e8f0', hat: 'knight' },
  { key: 'mage', bg1: '#b197fc', bg2: '#6741d9', shirt: '#0ca678', hair: '#312e81', trim: '#ffd447', hat: 'mage' },
]

const theme = computed(() => {
  const idx = Math.abs(Number(props.seat ?? props.player?.seat ?? 0)) % CHARACTERS.length
  return CHARACTERS[idx]
})

const busted = computed(() => props.player?.status === 'busted')
const frozen = computed(() => !!props.player?.frozen || props.player?.status === 'frozen' || (props.player?.skip_turns || 0) > 0)
const stayed = computed(() => !busted.value && props.player?.status === 'stayed')
const isCurrent = computed(() => !!props.player?.is_current && !!props.player?.active)
const mood = computed(() => (busted.value ? 'bust' : frozen.value ? 'freeze' : stayed.value ? 'stay' : 'normal'))
const gradId = computed(() => `av-bg-${theme.value.key}-${props.seat ?? 0}-${props.size}`)
</script>

<template>
  <span
    class="player-avatar"
    :class="[
      `size-${size}`,
      `char-${theme.key}`,
      `mood-${mood}`,
      { 'is-busted': busted, 'is-frozen': frozen, 'is-stayed': stayed, 'is-current': isCurrent },
    ]"
    :title="`${name || player?.name || '玩家'} · ${busted ? '爆牌焦黑' : frozen ? '冰封中' : stayed ? '已停牌' : '状态正常'}`"
  >
    <img v-if="photo" class="av-photo" :src="rawAvatar" :alt="name || player?.name" />
    <svg v-else class="av-svg" viewBox="0 0 100 100" aria-hidden="true">
      <defs>
        <linearGradient :id="gradId" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" :stop-color="theme.bg1" />
          <stop offset="100%" :stop-color="theme.bg2" />
        </linearGradient>
        <clipPath :id="`${gradId}-clip`">
          <circle cx="50" cy="50" r="47" />
        </clipPath>
      </defs>

      <g :clip-path="`url(#${gradId}-clip)`">
        <rect x="0" y="0" width="100" height="100" :fill="`url(#${gradId})`" />
        <circle cx="50" cy="20" r="34" fill="#fff" opacity="0.1" />

        <!-- 身体与衣领 -->
        <path d="M12 104 Q16 76 50 74 Q84 76 88 104 Z" :fill="theme.shirt" />
        <path d="M38 76 L50 88 L62 76" :fill="theme.trim" opacity="0.95" />
        <circle cx="50" cy="88" r="3.4" :fill="theme.trim" />

        <!-- 耳朵和脸 -->
        <circle cx="26" cy="51" r="5" fill="#f3c6a5" />
        <circle cx="74" cy="51" r="5" fill="#f3c6a5" />
        <ellipse cx="50" cy="49" rx="24" ry="26" fill="#ffdfc4" />
        <ellipse cx="50" cy="49" rx="24" ry="26" fill="#fff" opacity="0.06" />

        <!-- 发型 / 帽饰 -->
        <template v-if="theme.hat === 'joker'">
          <path d="M25 41 Q28 20 50 20 Q72 20 75 41 Q66 31 50 32 Q34 31 25 41 Z" :fill="theme.hair" />
          <path d="M26 33 Q14 24 20 14 Q31 17 36 27 Z" :fill="theme.bg2" />
          <path d="M74 33 Q86 24 80 14 Q69 17 64 27 Z" :fill="theme.shirt" />
          <circle cx="20" cy="14" r="4" :fill="theme.trim" />
          <circle cx="80" cy="14" r="4" :fill="theme.trim" />
          <circle cx="50" cy="53" r="4.2" fill="#f0445a" />
        </template>
        <template v-else-if="theme.hat === 'cowboy'">
          <path d="M18 32 Q50 20 82 32 Q50 39 18 32 Z" :fill="theme.hair" />
          <path d="M32 31 Q34 12 50 12 Q66 12 68 31 Z" :fill="theme.hair" />
          <path d="M33 27 Q50 31 67 27 L67 31 Q50 35 33 31 Z" :fill="theme.trim" />
          <path d="M32 70 Q50 78 68 70 L65 80 Q50 86 35 80 Z" :fill="theme.shirt" />
        </template>
        <template v-else-if="theme.hat === 'knight'">
          <path d="M24 44 Q25 18 50 18 Q75 18 76 44 L72 46 Q66 31 50 31 Q34 31 28 46 Z" :fill="theme.trim" />
          <path d="M46 14 L50 4 L54 14 Z" :fill="theme.bg2" />
          <path d="M46 27 L54 27 L53 33 L47 33 Z" :fill="theme.bg2" opacity="0.7" />
        </template>
        <template v-else>
          <path d="M48 4 Q54 16 76 34 Q62 34 50 32 Q38 34 24 34 Q46 16 48 4 Z" :fill="theme.hair" />
          <path d="M24 34 Q50 28 76 34 L75 39 Q50 34 25 39 Z" :fill="theme.trim" />
          <circle cx="50" cy="22" r="3.2" :fill="theme.trim" />
        </template>

        <!-- 表情：正常 / 焦黑爆牌 / 冰封 / 安心停牌 -->
        <template v-if="mood === 'bust'">
          <path d="M37 43 L45 51 M45 43 L37 51" stroke="#3b2a2a" stroke-width="3" stroke-linecap="round" />
          <path d="M55 43 L63 51 M63 43 L55 51" stroke="#3b2a2a" stroke-width="3" stroke-linecap="round" />
          <ellipse cx="50" cy="62" rx="6" ry="7" fill="#5b2c2c" />
          <path d="M30 39 Q35 34 40 38 M60 38 Q65 34 70 39" stroke="#3b2a2a" stroke-width="1.6" fill="none" opacity="0.6" />
        </template>
        <template v-else-if="mood === 'freeze'">
          <circle cx="41" cy="48" r="3.4" fill="#1e3a5f" />
          <circle cx="59" cy="48" r="3.4" fill="#1e3a5f" />
          <circle cx="42" cy="47" r="1.1" fill="#fff" />
          <circle cx="60" cy="47" r="1.1" fill="#fff" />
          <ellipse cx="50" cy="61" rx="3.4" ry="4.4" fill="#9b5a52" />
          <path d="M33 43 Q36 40 39 43 M61 43 Q64 40 67 43" stroke="#74c0fc" stroke-width="2" fill="none" />
        </template>
        <template v-else-if="mood === 'stay'">
          <path d="M37 49 Q41 53 45 49 M55 49 Q59 53 63 49" stroke="#3b2a2a" stroke-width="2.6" fill="none" stroke-linecap="round" />
          <path d="M45 59 Q50 63 55 59" stroke="#9b5a52" stroke-width="2.2" fill="none" stroke-linecap="round" />
        </template>
        <template v-else>
          <circle cx="41" cy="47" r="3.4" fill="#2b2345" />
          <circle cx="59" cy="47" r="3.4" fill="#2b2345" />
          <circle cx="42" cy="46" r="1.2" fill="#fff" />
          <circle cx="60" cy="46" r="1.2" fill="#fff" />
          <path d="M44 59 Q50 65 56 59" stroke="#9b5a52" stroke-width="2.4" fill="none" stroke-linecap="round" />
          <circle cx="33" cy="56" r="3" fill="#ff8fa3" opacity="0.45" />
          <circle cx="67" cy="56" r="3" fill="#ff8fa3" opacity="0.45" />
        </template>

        <!-- 爆牌焦黑与烟雾 -->
        <g v-if="busted" class="av-bust-fx">
          <path d="M22 24 Q30 38 24 52 M74 20 Q68 34 76 48" stroke="#1b1b22" stroke-width="4" fill="none" opacity="0.55" stroke-linecap="round" />
          <rect x="0" y="0" width="100" height="100" fill="#111018" opacity="0.42" />
          <circle class="av-smoke s1" cx="35" cy="20" r="8" fill="#6b7280" opacity="0.6" />
          <circle class="av-smoke s2" cx="63" cy="16" r="10" fill="#4b5563" opacity="0.55" />
        </g>

        <!-- 冰封：冰晶、霜层与雪花 -->
        <g v-if="frozen" class="av-ice-fx">
          <path d="M0 62 L28 42 L44 58 L70 34 L100 54 L100 100 L0 100 Z" fill="#8ce9ff" opacity="0.28" />
          <path d="M14 12 L34 30 L20 46 M84 14 L68 36 L86 52" stroke="#e7fbff" stroke-width="3" fill="none" opacity="0.85" />
          <path d="M44 6 L52 22 L68 24 L56 36" stroke="#d0f4ff" stroke-width="2" fill="none" opacity="0.75" />
          <text x="78" y="30" font-size="16" fill="#e7fbff">❄</text>
        </g>
      </g>

      <circle cx="50" cy="50" r="47" fill="none" :stroke="frozen ? '#9be8ff' : busted ? '#ff6b6b' : '#fff'" stroke-width="3" :opacity="frozen || busted ? 0.95 : 0.35" />
    </svg>

    <span v-if="stayed" class="av-badge av-badge-stay" title="已停牌">🔒</span>
    <span v-else-if="frozen" class="av-badge av-badge-frost" title="被冻结">❄</span>
    <span v-else-if="busted" class="av-badge av-badge-bust" title="爆牌出局">💥</span>
    <span v-else-if="photo && !label" class="av-fallback">{{ label }}</span>
  </span>
</template>

<style scoped>
.player-avatar {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  overflow: visible;
  border: 2px solid rgba(255, 255, 255, 0.35);
  box-shadow: 0 5px 12px rgba(0, 0, 0, 0.32);
  background: linear-gradient(160deg, #2e3d7d, #1a2454);
  flex-shrink: 0;
}

.player-avatar.size-lg { width: 46px; height: 46px; }
.player-avatar.size-sm { width: 36px; height: 36px; }

.av-svg,
.av-photo {
  display: block;
  width: 100%;
  height: 100%;
  border-radius: 50%;
  object-fit: cover;
}

.av-photo {
  border-radius: 50%;
}

.player-avatar.is-current {
  border-color: #ffd447;
  box-shadow: 0 0 0 3px rgba(255, 212, 71, 0.22), 0 0 18px rgba(255, 212, 71, 0.55);
  animation: avatarBreath 2s ease-in-out infinite;
}

.player-avatar.is-busted {
  border-color: #ff5c6c;
  filter: grayscale(0.75) brightness(0.78) contrast(1.15);
}

.player-avatar.is-busted .av-svg,
.player-avatar.is-busted .av-photo {
  filter: sepia(0.45) saturate(0.5) brightness(0.55);
}

.player-avatar.is-frozen {
  border-color: #9be8ff;
  box-shadow: 0 0 0 2px rgba(155, 232, 255, 0.25), 0 0 16px rgba(105, 210, 255, 0.55);
  animation: avatarShiver 0.42s linear infinite;
}

.player-avatar.is-frozen .av-svg,
.player-avatar.is-frozen .av-photo {
  filter: saturate(0.5) hue-rotate(165deg) brightness(1.08);
}

.player-avatar.is-stayed {
  border-color: rgba(255, 212, 71, 0.7);
}

.av-badge {
  position: absolute;
  right: -5px;
  bottom: -4px;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  line-height: 1;
  background: #1a2044;
  border: 1.5px solid rgba(255, 255, 255, 0.5);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.4);
}

.av-badge-frost { background: #1466a8; }
.av-badge-bust { background: #7f1d1d; }
.av-badge-stay { background: #6b5310; }

.av-smoke {
  animation: smokeRise 1.8s ease-in-out infinite;
}
.av-smoke.s2 { animation-delay: -0.9s; }

@keyframes avatarBreath {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.06); }
}

@keyframes avatarShiver {
  0%, 100% { transform: translateX(0); }
  25% { transform: translateX(-1px); }
  75% { transform: translateX(1px); }
}

@keyframes smokeRise {
  0% { transform: translateY(4px) scale(0.8); opacity: 0.65; }
  100% { transform: translateY(-14px) scale(1.5); opacity: 0; }
}
</style>
