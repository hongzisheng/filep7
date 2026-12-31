<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ChatBubble from './ChatBubble.vue'
import { store, handleUnauthorized, toast } from '../store'
import { avatarInfo } from '../game/cards'
import { playSound } from '../game/audio'
import * as api from '../api'

const props = defineProps({
  scope: { type: String, required: true }, // 'friend' | 'game'
  roomKey: { type: [String, Number], required: true },
  title: { type: String, default: '聊天' },
  subtitle: { type: String, default: '' },
  avatar: { type: String, default: '' },
  online: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'sent'])

const messages = ref([])
const draft = ref('')
const loading = ref(false)
const sending = ref(false)
const error = ref('')
const listEl = ref(null)
let pollTimer = null

function lastId() {
  return messages.value.length ? messages.value[messages.value.length - 1].id : 0
}

async function scrollDown() {
  await nextTick()
  if (listEl.value) listEl.value.scrollTop = listEl.value.scrollHeight
}

function merge(rows) {
  const seen = new Set(messages.value.map((m) => m.id))
  for (const m of rows) {
    if (!seen.has(m.id)) {
      messages.value.push(m)
      seen.add(m.id)
    }
  }
  messages.value.sort((a, b) => a.id - b.id)
  if (rows.length) scrollDown()
}

async function load(silent = false) {
  if (!store.token || !props.roomKey) return
  if (!silent) loading.value = true
  try {
    const data = props.scope === 'friend'
      ? await api.fetchFriendChat(props.roomKey, lastId())
      : await api.fetchGameChat(props.roomKey, lastId())
    merge(data.messages || [])
    error.value = ''
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else if (!silent) error.value = err.message || '消息加载失败'
  } finally {
    loading.value = false
  }
}

async function send() {
  const text = draft.value.trim()
  if (!text || sending.value) return
  if (text.length > 120) {
    toast('单条消息最多 120 个字', 'error')
    return
  }
  sending.value = true
  playSound('click')
  try {
    const payload = props.scope === 'friend'
      ? { target_id: Number(props.roomKey), text }
      : { game_id: String(props.roomKey), text }
    const data = await api.sendChat(props.scope, payload)
    merge([data.message])
    draft.value = ''
    error.value = ''
    emit('sent', data.message)
    scrollDown()
  } catch (err) {
    if (err.status === 401) handleUnauthorized()
    else toast(err.message || '发送失败', 'error')
  } finally {
    sending.value = false
  }
}

function reset() {
  messages.value = []
  draft.value = ''
  error.value = ''
  load()
}

watch(() => `${props.scope}:${props.roomKey}`, reset)

onMounted(() => {
  load()
  pollTimer = window.setInterval(() => load(true), 3000)
})

onBeforeUnmount(() => window.clearInterval(pollTimer))
</script>

<template>
  <div class="chat-panel" role="dialog" :aria-label="`${title} · 聊天`">
    <header class="cp-head">
      <span class="cp-avatar" :class="{ on: online }">
        <img v-if="avatarInfo(avatar, title).kind === 'image'" :src="avatarInfo(avatar, title).src" :alt="title" />
        <template v-else>{{ avatarInfo(avatar, title).text }}</template>
        <i v-if="scope === 'friend'" class="cp-dot" :class="{ on: online }"></i>
      </span>
      <div class="cp-title">
        <b>{{ title }}</b>
        <small>{{ subtitle || (scope === 'friend' ? (online ? '在线 · 私聊' : '离线 · 留言') : '牌桌实时聊天') }}</small>
      </div>
      <button class="cp-close" type="button" aria-label="关闭聊天" @click="playSound('click'); emit('close')">×</button>
    </header>

    <div ref="listEl" class="cp-list">
      <div v-if="loading && !messages.length" class="cp-empty">正在读取消息…</div>
      <div v-else-if="error" class="cp-empty error">{{ error }}</div>
      <div v-else-if="!messages.length" class="cp-empty">
        <span>💬</span>
        <p>还没有消息，打个招呼吧～</p>
      </div>
      <div v-for="m in messages" :key="m.id" class="cp-row" :class="{ mine: m.sender_id === store.user?.id }">
        <div class="cp-sender">
          <b>{{ m.sender_name }}{{ m.sender_id === store.user?.id ? '（我）' : '' }}</b>
          <small>{{ m.created_at?.slice(11, 16) }}</small>
        </div>
        <ChatBubble :text="m.text" :bubble="m.sender_bubble" :mine="m.sender_id === store.user?.id" />
      </div>
    </div>

    <form class="cp-form" @submit.prevent="send">
      <input
        v-model="draft"
        class="text-input cp-input"
        type="text"
        maxlength="120"
        :placeholder="scope === 'friend' ? `发消息给 ${title}…` : '和牌桌上的人聊两句…'"
        @keydown.enter.exact.prevent="send"
      />
      <button class="btn btn-sm btn-primary cp-send" type="submit" :disabled="sending || !draft.trim()">发送</button>
    </form>
  </div>
</template>

<style scoped>
.chat-panel {
  display: flex;
  flex-direction: column;
  width: min(100%, 370px);
  height: min(560px, 82vh);
  border-radius: 20px;
  overflow: hidden;
  background: linear-gradient(180deg, #1e2658 0%, #111738 100%);
  border: 1.5px solid rgba(255, 255, 255, 0.2);
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.55), 0 0 24px rgba(150, 120, 255, 0.16);
  color: var(--cream);
}

.cp-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.04);
}

.cp-avatar {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  flex-shrink: 0;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.14);
  font-size: 20px;
  font-weight: 800;
  overflow: visible;
}

.cp-avatar img { width: 100%; height: 100%; border-radius: 12px; object-fit: cover; }

.cp-dot {
  position: absolute;
  right: -2px;
  bottom: -2px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #6d7488;
  border: 2px solid #1e2658;
}
.cp-dot.on { background: #38e39a; }

.cp-title { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.cp-title b { font-size: 15px; }
.cp-title small { font-size: 12px; color: var(--muted-2); }

.cp-close {
  width: 28px;
  height: 28px;
  border-radius: 9px;
  font-size: 22px;
  line-height: 1;
  color: var(--muted);
}
.cp-close:hover { color: #fff; background: rgba(255, 255, 255, 0.12); }

.cp-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px;
  background: radial-gradient(80% 60% at 50% 0%, rgba(99, 92, 220, 0.12), transparent 70%);
}

.cp-empty {
  margin: auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  color: var(--muted-2);
  font-size: 14px;
}
.cp-empty span { font-size: 32px; }
.cp-empty p { margin: 0; }
.cp-empty.error { color: #ffb3ba; }

.cp-row {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
}
.cp-row.mine { align-items: flex-end; }

.cp-sender {
  display: flex;
  align-items: baseline;
  gap: 6px;
  padding: 0 4px;
  font-size: 11px;
  color: #b9c0e6;
}
.cp-sender b { font-size: 12px; color: #e7e2ff; }
.cp-time { font-size: 10px; color: #8e96be; }

.cp-form {
  display: flex;
  gap: 8px;
  padding: 10px 12px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(9, 13, 34, 0.5);
}

.cp-input { flex: 1; min-width: 0; }
.cp-send { flex-shrink: 0; }
</style>
