<script setup>
import CharacterFigure from './CharacterFigure.vue'
import ChatBubble from './ChatBubble.vue'

defineProps({
  fig: { type: Object, required: true },
  speech: { type: Object, default: null },
  size: { type: Number, default: 138 },
  showName: { type: Boolean, default: true },
})
</script>

<template>
  <div class="table-figure">
    <CharacterFigure
      :character="fig.character"
      :status="fig.status"
      :skin="fig.skin"
      :pose="fig.pose"
      :name="fig.player.name"
      :size="fig.pos === 'me' && showName ? Math.max(148, size) : size"
      :show-name="showName"
      :shield="fig.shield"
      :shield-burst="fig.shieldBurst"
    />
    <div v-if="speech" class="cf-speech">
      <div class="cfs-name">{{ speech.sender_name }}</div>
      <ChatBubble :text="speech.text" :bubble="speech.bubble" :mine="false" />
    </div>
  </div>
</template>

<style scoped>
.table-figure {
  position: relative;
  flex-shrink: 0;
  display: flex;
  justify-content: center;
  align-items: flex-end;
  pointer-events: none;
}

.cf-speech {
  position: absolute;
  left: 50%;
  bottom: calc(100% - 14px);
  transform: translateX(-50%);
  z-index: 40;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  width: max-content;
  max-width: 220px;
  pointer-events: none;
  animation: tfSpeechPop 0.28s var(--ease-pop, cubic-bezier(.2,1.3,.4,1)) both;
}

.cfs-name {
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(10, 14, 36, 0.86);
  border: 1px solid rgba(255, 212, 71, 0.4);
  color: #ffe9a8;
  font-size: 12px;
  font-weight: 800;
  white-space: nowrap;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cf-speech :deep(.chat-bubble-wrap) {
  max-width: 220px;
}

.cf-speech :deep(.chat-bubble) {
  padding: 6px 10px;
  font-size: 13px;
  line-height: 1.4;
}

@keyframes tfSpeechPop {
  0% { opacity: 0; transform: translateX(-50%) translateY(8px) scale(0.86); }
  100% { opacity: 1; transform: translateX(-50%) translateY(0) scale(1); }
}
</style>
