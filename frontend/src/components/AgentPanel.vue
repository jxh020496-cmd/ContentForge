<template>
  <div class="agent-root" :class="{ open }">
    <button class="fab" type="button" :class="{ active: open }" @click="toggleOpen">AI</button>

    <div v-if="open" class="agent-panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">{{ copy.title }}</div>
          <div class="panel-sub">{{ currentPage }}</div>
        </div>
        <button class="close" type="button" @click="open = false">{{ copy.close }}</button>
      </div>

      <div ref="msgBox" class="messages">
        <div v-if="!messages.length" class="empty">
          <p>{{ copy.empty }}</p>
          <div class="suggestions">
            <button v-for="item in suggestions" :key="item" class="suggestion" type="button" @click="seedQuestion(item)">
              {{ item }}
            </button>
          </div>
        </div>

        <div v-for="(message, index) in messages" :key="index" :class="['msg', message.role]">
          <div class="bubble">{{ message.text }}</div>
        </div>

        <div v-if="loading" class="msg assistant">
          <div class="bubble loading">{{ copy.loading }}</div>
        </div>
      </div>

      <div class="input-row">
        <input
          v-model="input"
          :placeholder="copy.placeholder"
          :disabled="loading"
          @keydown.enter.prevent="send"
        />
        <button class="send" type="button" :disabled="loading || !input.trim()" @click="send">{{ copy.send }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue'
import { useRoute } from 'vue-router'
import api from '../api/index.js'

const open = ref(false)
const input = ref('')
const loading = ref(false)
const messages = ref([])
const msgBox = ref(null)
const route = useRoute()

const copy = {
  title: 'AI \u52a9\u624b',
  close: '\u5173\u95ed',
  empty: '\u53ef\u4ee5\u8ba9 AI \u5e2e\u4f60\u68c0\u67e5\u5185\u5bb9\u3001\u4f18\u5316\u6587\u6848\u6216\u89e3\u91ca\u5f53\u524d\u9875\u9762\u6570\u636e\u3002',
  loading: '\u6b63\u5728\u601d\u8003...',
  placeholder: '\u8f93\u5165\u4f60\u7684\u95ee\u9898...',
  send: '\u53d1\u9001',
  fallback: '\u6682\u65f6\u65e0\u6cd5\u8fde\u63a5 AI \u52a9\u624b\uff0c\u8bf7\u7a0d\u540e\u518d\u8bd5\u3002',
}

const PAGE_NAMES = {
  '/': '\u4eea\u8868\u76d8',
  '/dashboard': '\u4eea\u8868\u76d8',
  '/articles': '\u6587\u7ae0\u7ba1\u7406',
  '/platforms': '\u5e73\u53f0\u7ba1\u7406',
  '/platform-status': '\u5e73\u53f0\u72b6\u6001',
  '/stats': '\u6570\u636e\u7edf\u8ba1',
  '/settings': '\u7cfb\u7edf\u8bbe\u7f6e',
}

const currentPage = computed(() => PAGE_NAMES[route.path] ?? route.path.replace('/', '') ?? PAGE_NAMES['/dashboard'])

const suggestions = computed(() => {
  if (route.path.includes('stats')) return ['\u603b\u7ed3\u6700\u8fd1\u6570\u636e\u53d8\u5316', '\u54ea\u4e2a\u5e73\u53f0\u8868\u73b0\u6700\u597d', '\u7ed9\u51fa\u4e0b\u4e00\u6b65\u8fd0\u8425\u5efa\u8bae']
  if (route.path.includes('articles')) return ['\u5e2e\u6211\u4f18\u5316\u6587\u7ae0\u6807\u9898', '\u628a\u8fd9\u7bc7\u6587\u7ae0\u6539\u6210\u5c0f\u7ea2\u4e66\u98ce\u683c', '\u68c0\u67e5\u6587\u7ae0\u662f\u5426\u9002\u5408\u53d1\u5e03']
  return ['\u603b\u7ed3\u4eca\u5929\u7684\u91cd\u70b9', '\u5e2e\u6211\u627e\u5230\u5f85\u5904\u7406\u7684\u5185\u5bb9', '\u7ed9\u51fa\u8fd0\u8425\u4f18\u5316\u5efa\u8bae']
})

function toggleOpen() {
  open.value = !open.value
}

function seedQuestion(text) {
  input.value = text
}

async function send() {
  const question = input.value.trim()
  if (!question || loading.value) return
  messages.value.push({ role: 'user', text: question })
  input.value = ''
  loading.value = true
  await scrollBottom()
  try {
    const { data } = await api.post('/ai/agent', {
      question,
      page: route.path || '',
      context: '',
    })
    messages.value.push({ role: 'assistant', text: data.reply })
  } catch {
    messages.value.push({ role: 'assistant', text: copy.fallback })
  } finally {
    loading.value = false
    await scrollBottom()
  }
}

async function scrollBottom() {
  await nextTick()
  if (msgBox.value) msgBox.value.scrollTop = msgBox.value.scrollHeight
}
</script>

<style scoped>
.agent-root {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 200;
  width: 48px;
  height: 48px;
  pointer-events: none;
}

.agent-root.open {
  width: min(360px, calc(100vw - 32px));
  height: min(558px, calc(100vh - 48px));
}

.fab {
  position: absolute;
  right: 0;
  bottom: 0;
  z-index: 2;
  width: 48px;
  height: 48px;
  border-radius: 999px;
  color: #fff;
  background: var(--primary);
  border: 1px solid var(--primary);
  font-weight: 800;
  box-shadow: var(--shadow);
  pointer-events: auto;
}

.fab.active {
  background: var(--primary-hover);
}

.agent-panel {
  position: absolute;
  right: 0;
  bottom: 58px;
  width: min(360px, calc(100vw - 32px));
  height: min(500px, calc(100vh - 130px));
  display: flex;
  flex-direction: column;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow);
  pointer-events: auto;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px;
  border-bottom: 1px solid var(--border);
}

.panel-title {
  font-weight: 700;
}

.panel-sub {
  margin-top: 3px;
  color: var(--text-dim);
  font-size: 12px;
}

.close,
.send,
.suggestion {
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--bg-input);
  color: var(--text-muted);
}

.close {
  min-height: 30px;
  padding: 0 10px;
  font-size: 12px;
}

.messages {
  flex: 1;
  overflow: auto;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.empty {
  display: grid;
  gap: 12px;
  color: var(--text-dim);
  font-size: 13px;
}

.suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.suggestion {
  min-height: 32px;
  padding: 0 10px;
  font-size: 12px;
}

.msg {
  display: flex;
}

.msg.user {
  justify-content: flex-end;
}

.msg.assistant {
  justify-content: flex-start;
}

.bubble {
  max-width: 84%;
  padding: 10px 12px;
  border-radius: var(--radius-lg);
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
  background: var(--bg-input);
  border: 1px solid var(--border);
}

.msg.user .bubble {
  color: #fff;
  background: var(--primary);
  border-color: var(--primary);
}

.loading {
  color: var(--text-dim);
}

.input-row {
  display: flex;
  gap: 8px;
  padding: 12px;
  border-top: 1px solid var(--border);
}

.input-row input {
  flex: 1;
  min-height: 38px;
  min-width: 0;
  padding: 0 10px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--bg-input);
  color: var(--text);
}

.input-row input:focus {
  outline: none;
  border-color: var(--primary);
}

.send {
  min-width: 64px;
  color: #fff;
  background: var(--primary);
  border-color: var(--primary);
}
</style>
