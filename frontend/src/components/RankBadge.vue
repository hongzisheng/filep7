<script>
let badgeSeq = 0
</script>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  rank: { type: Object, default: null },
  size: { type: Number, default: 64 },
  showLabel: { type: Boolean, default: false },
  showLp: { type: Boolean, default: false },
})

const uid = `rb${++badgeSeq}`

const TIER_STYLE = {
  iron: { metal: ['#7d7b8a', '#4a4855', '#2c2b35'], accent: '#c8c6d2', glow: '#8b8998' },
  bronze: { metal: ['#e6a873', '#b5713e', '#6e3e1f'], accent: '#ffd8a8', glow: '#c9814b' },
  silver: { metal: ['#f2f6ff', '#aebbd0', '#6b7a93'], accent: '#ffffff', glow: '#b8c7de' },
  gold: { metal: ['#ffe98a', '#f0b429', '#a96d10'], accent: '#fff5c4', glow: '#ffd447' },
  platinum: { metal: ['#c8fff3', '#52d9c4', '#1b8e8b'], accent: '#e8fffb', glow: '#66f0d8' },
  diamond: { metal: ['#d6f1ff', '#5cb6ff', '#1e5ec0'], accent: '#ffffff', glow: '#8fd0ff' },
  master: { metal: ['#ecc6ff', '#a45df0', '#56218f'], accent: '#ffd9ff', glow: '#c38aff' },
  grandmaster: { metal: ['#ffc4d2', '#f04f74', '#961c3e'], accent: '#ffe2e9', glow: '#ff7697' },
  challenger: { metal: ['#fff6c4', '#ffc542', '#e07a17'], accent: '#ffffff', glow: '#ffe384' },
}

const tier = computed(() => props.rank?.tier || 'iron')
const st = computed(() => TIER_STYLE[tier.value] || TIER_STYLE.iron)
const isHigh = computed(() => ['master', 'grandmaster', 'challenger'].includes(tier.value))
const division = computed(() => props.rank?.division || '')
const label = computed(() => props.rank?.label || '黑铁 IV')
</script>

<template>
  <span class="rank-badge" :class="`tier-${tier}`" :style="{ '--rb-size': size + 'px', '--rb-glow': st.glow }">
    <span class="rb-emblem" :title="label">
      <svg viewBox="0 0 80 88" fill="none" aria-hidden="true">
        <defs>
          <linearGradient :id="`${uid}-metal`" x1="12" y1="6" x2="68" y2="80" gradientUnits="userSpaceOnUse">
            <stop offset="0" :stop-color="st.metal[0]" />
            <stop offset="0.5" :stop-color="st.metal[1]" />
            <stop offset="1" :stop-color="st.metal[2]" />
          </linearGradient>
          <linearGradient :id="`${uid}-inner`" x1="22" y1="16" x2="58" y2="70" gradientUnits="userSpaceOnUse">
            <stop offset="0" :stop-color="st.accent" stop-opacity="0.95" />
            <stop offset="0.45" :stop-color="st.metal[1]" />
            <stop offset="1" :stop-color="st.metal[2]" />
          </linearGradient>
          <filter :id="`${uid}-glow`" x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="3" result="b" />
            <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
        </defs>

        <!-- 大师及以上：两侧羽翼 -->
        <g v-if="isHigh" :filter="`url(#${uid}-glow)`">
          <path d="M22 34C11 26 5 17 3 9c8 2 13 5 17 10-3-6-5-11-5-16 7 4 11 10 13 17" :fill="`url(#${uid}-metal)`" stroke="#20162e" stroke-width="2.4" stroke-linejoin="round" />
          <path d="M58 34c11-8 17-17 19-25-8 2-13 5-17 10 3-6 5-11 5-16-7 4-11 10-13 17" :fill="`url(#${uid}-metal)`" stroke="#20162e" stroke-width="2.4" stroke-linejoin="round" />
        </g>

        <!-- 主盾牌 -->
        <path
          d="M40 5 70 16v29c0 19-12 31-30 39C22 76 10 64 10 45V16L40 5Z"
          :fill="`url(#${uid}-metal)`"
          stroke="#1b1428"
          stroke-width="4"
          stroke-linejoin="round"
        />
        <path
          d="M40 12 63 20v25c0 15-9 25-23 32-14-7-23-17-23-32V20L40 12Z"
          :fill="`url(#${uid}-inner)`"
          stroke="rgba(255,255,255,.45)"
          stroke-width="1.8"
        />

        <!-- 黑铁：铆钉与交叉铁条 -->
        <g v-if="tier === 'iron'" stroke="#e0dee8" stroke-width="3" stroke-linecap="round">
          <path d="m27 32 26 22M53 32 27 54" opacity=".75" />
          <circle cx="40" cy="43" r="7" fill="#3d3b48" stroke="#d6d4e0" stroke-width="2.5" />
          <circle cx="22" cy="22" r="2" fill="#e0dee8" stroke="none" />
          <circle cx="58" cy="22" r="2" fill="#e0dee8" stroke="none" />
          <circle cx="22" cy="62" r="2" fill="#e0dee8" stroke="none" />
          <circle cx="58" cy="62" r="2" fill="#e0dee8" stroke="none" />
        </g>

        <!-- 青铜：月桂与铜徽 -->
        <g v-else-if="tier === 'bronze'">
          <path d="M25 57c-6-8-5-20 2-28M55 57c6-8 5-20-2-28" stroke="#ffe0b6" stroke-width="2.6" stroke-linecap="round" />
          <path d="M40 26 47 40l-7 15-7-15 7-14Z" fill="#ffd8a8" stroke="#6e3e1f" stroke-width="2" />
          <path d="M40 32 44 40l-4 9-4-9 4-8Z" fill="#b5713e" />
        </g>

        <!-- 白银：银星 -->
        <g v-else-if="tier === 'silver'">
          <path d="m40 24 4.5 11.5L56 40l-11.5 4.5L40 56l-4.5-11.5L24 40l11.5-4.5L40 24Z" fill="#ffffff" stroke="#6b7a93" stroke-width="2.2" stroke-linejoin="round" />
          <path d="m40 31 2.5 6.5L49 40l-6.5 2.5L40 49l-2.5-6.5L31 40l6.5-2.5L40 31Z" fill="#aebbd0" />
        </g>

        <!-- 黄金：金曜石与冠角 -->
        <g v-else-if="tier === 'gold'">
          <path d="M24 30 30 20l10 8 10-8 6 10-6 26H30l-6-26Z" fill="#fff0a8" stroke="#8c5a0c" stroke-width="2.2" stroke-linejoin="round" />
          <path d="m40 28 8 12-8 14-8-14 8-12Z" fill="#e07c12" stroke="#8c5a0c" stroke-width="1.8" />
          <circle cx="40" cy="40" r="3.2" fill="#fff9d6" />
        </g>

        <!-- 铂金：翡翠菱晶 -->
        <g v-else-if="tier === 'platinum'">
          <path d="M40 20 56 40 40 60 24 40 40 20Z" fill="#e8fffb" stroke="#166d6b" stroke-width="2.2" stroke-linejoin="round" />
          <path d="M40 20v40M24 40h32" stroke="#52d9c4" stroke-width="2" />
          <path d="m40 27 9 13-9 13-9-13 9-13Z" fill="#52d9c4" fill-opacity=".65" />
        </g>

        <!-- 钻石：切面蓝钻 -->
        <g v-else-if="tier === 'diamond'">
          <path d="M25 33h30l-6 15-9 12-9-12-6-15Z" fill="#d6f1ff" stroke="#1e5ec0" stroke-width="2.2" stroke-linejoin="round" />
          <path d="M25 33 40 22l15 11M32 33l8 27 8-27M25 33h30" stroke="#ffffff" stroke-width="2" stroke-linecap="round" />
          <path d="M25 33h30l-6 15H31l-6-15Z" fill="#5cb6ff" fill-opacity=".65" />
        </g>

        <!-- 大师：紫晶王冠 -->
        <g v-else-if="tier === 'master'">
          <path d="M24 48V30l8 7 8-14 8 14 8-7v18H24Z" fill="#f3d4ff" stroke="#56218f" stroke-width="2.4" stroke-linejoin="round" />
          <rect x="24" y="48" width="32" height="7" rx="2" fill="#c38aff" stroke="#56218f" stroke-width="2" />
          <circle cx="40" cy="42" r="4.2" fill="#ff4f8b" stroke="#fff" stroke-width="1.6" />
        </g>

        <!-- 宗师：赤焰双翼冠 -->
        <g v-else-if="tier === 'grandmaster'">
          <path d="M22 50 18 27l9 8 13-16 13 16 9-8-4 23H22Z" fill="#ffdce5" stroke="#961c3e" stroke-width="2.4" stroke-linejoin="round" />
          <rect x="22" y="50" width="36" height="8" rx="2" fill="#f04f74" stroke="#961c3e" stroke-width="2" />
          <path d="m40 33 5 7-5 7-5-7 5-7Z" fill="#fff2b0" stroke="#961c3e" stroke-width="1.5" />
        </g>

        <!-- 王者：金色冠冕与蓝钻 -->
        <g v-else>
          <path d="M20 50 16 25l10 9 14-18 14 18 10-9-4 25H20Z" fill="#fff4be" stroke="#b35f0c" stroke-width="2.6" stroke-linejoin="round" />
          <rect x="20" y="50" width="40" height="9" rx="2.5" fill="#ffc542" stroke="#b35f0c" stroke-width="2" />
          <path d="m40 31 7 9-7 9-7-9 7-9Z" fill="#62d6ff" stroke="#ffffff" stroke-width="1.8" />
          <circle cx="22" cy="21" r="3.2" fill="#ff6b8b" stroke="#b35f0c" stroke-width="1.5" />
          <circle cx="58" cy="21" r="3.2" fill="#ff6b8b" stroke="#b35f0c" stroke-width="1.5" />
          <circle cx="40" cy="11" r="3.4" fill="#fff" stroke="#b35f0c" stroke-width="1.5" />
        </g>

        <!-- 小段位罗马数字 -->
        <text
          v-if="division"
          x="40"
          y="76"
          text-anchor="middle"
          font-size="14"
          font-weight="900"
          font-family="Georgia, serif"
          fill="#1b1428"
          stroke="rgba(255,255,255,.85)"
          stroke-width="2.6"
          paint-order="stroke fill"
        >{{ division }}</text>
      </svg>
    </span>
    <span v-if="showLabel || showLp" class="rb-copy">
      <b v-if="showLabel" class="rb-label">{{ label }}</b>
      <small v-if="showLp && rank?.next_points != null" class="rb-lp">{{ rank.lp }} / 100 胜点</small>
      <small v-else-if="showLp" class="rb-lp">{{ rank?.lp ?? 0 }} 胜点</small>
    </span>
  </span>
</template>

<style scoped>
.rank-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  vertical-align: middle;
}

.rb-emblem {
  display: inline-flex;
  width: var(--rb-size, 64px);
  height: var(--rb-size, 64px);
  flex-shrink: 0;
  filter: drop-shadow(0 3px 6px rgba(0, 0, 0, 0.42)) drop-shadow(0 0 8px var(--rb-glow));
}

.rb-emblem svg {
  width: 100%;
  height: 100%;
}

.rb-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
  line-height: 1.2;
}

.rb-label {
  font-size: 16px;
  font-weight: 800;
  color: #fff3c4;
}

.rb-lp {
  font-size: 13px;
  color: var(--muted, #a8b3d8);
  font-variant-numeric: tabular-nums;
}
</style>
