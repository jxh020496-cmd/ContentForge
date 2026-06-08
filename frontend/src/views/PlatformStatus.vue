<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">{{ copy.pageTitle }}</div>
        <div class="page-sub">{{ copy.pageSub }}</div>
      </div>
      <button class="btn btn-ghost" type="button" :disabled="loading" @click="load">
        {{ loading ? copy.loading : copy.refresh }}
      </button>
    </div>

    <div class="grid">
      <section v-for="platform in enabledPlatforms" :key="platform.key" class="panel platform-card">
        <div class="card-head">
          <div>
            <div class="platform-name">{{ platform.name }}</div>
            <div class="platform-meta">
              {{ platform.authorized ? copy.authorized : copy.unauthorized }}
              <span class="dot">/</span>
              {{ platform.running ? copy.running : copy.notStarted }}
            </div>
          </div>
          <button class="btn btn-primary btn-sm" type="button" :disabled="platform.starting" @click="start(platform)">
            {{ platform.starting ? copy.starting : copy.start }}
          </button>
        </div>

        <div class="browser-frame" @click="openPreview(platform)">
          <img v-if="platform.streamUrl && previewModal?.key !== platform.key" :src="platform.streamUrl" :alt="platform.name" />
          <div v-else-if="platform.streamUrl" class="frame-empty">{{ copy.operating }}</div>
          <div v-else class="frame-empty">{{ copy.waiting }}</div>
        </div>

        <div class="card-foot">
          <span class="status">{{ copy.clickHint }}</span>
          <div class="card-actions">
            <button v-if="platform.key === 'zhihu'" class="btn btn-ghost btn-sm" type="button" :disabled="platform.starting" @click.stop="openCreator(platform)">
              {{ copy.creatorCenter }}
            </button>
            <button class="btn btn-ghost btn-sm" type="button" :disabled="!platform.streamUrl" @click="openPreview(platform)">
              {{ copy.enlarge }}
            </button>
          </div>
        </div>
      </section>

      <section v-if="!enabledPlatforms.length" class="panel empty-panel">
        {{ copy.empty }}
      </section>
    </div>

    <section v-if="apiPlatforms.length" class="panel api-panel">
      <div class="platform-name">{{ copy.apiTitle }}</div>
      <div class="platform-meta">{{ copy.apiHint }}</div>
      <div class="api-list">
        <span v-for="platform in apiPlatforms" :key="platform.key" class="api-chip">{{ platform.name }}</span>
      </div>
    </section>

    <div v-if="previewModal" class="preview-modal" @click="closePreview">
      <div class="preview-dialog" @click.stop>
        <div class="preview-dialog-head">
          <div>
            <div class="platform-name">{{ previewModal.name }}</div>
            <div class="platform-meta">{{ copy.remoteControl }}</div>
          </div>
          <div class="dialog-actions">
            <button v-if="previewModal.key === 'zhihu'" class="btn btn-primary btn-sm" type="button" @click="openCreator(previewModal)">
              {{ copy.creatorCenter }}
            </button>
            <button class="btn btn-ghost btn-sm" type="button" @click="closePreview">{{ copy.close }}</button>
          </div>
        </div>
        <img :src="previewModal.streamUrl" :alt="previewModal.name" @click="controlClick($event, previewModal)" />
        <div class="control-bar">
          <input
            v-model="controlText"
            :placeholder="copy.typePlaceholder"
            autocomplete="off"
            @keydown.enter.prevent="sendText(previewModal)"
          />
          <button class="btn btn-primary btn-sm" type="button" :disabled="!controlText" @click="sendText(previewModal)">
            {{ copy.sendText }}
          </button>
          <button class="btn btn-ghost btn-sm" type="button" @click="pressKey(previewModal, 'Enter')">Enter</button>
          <button class="btn btn-ghost btn-sm" type="button" @click="pressKey(previewModal, 'Escape')">Esc</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import api from '@/api/index.js'

const copy = {
  pageTitle: '\u5e73\u53f0\u72b6\u6001',
  pageSub: '\u9ed8\u8ba4\u5c55\u793a\u5df2\u542f\u7528\u5e73\u53f0\u7684\u540e\u53f0\u6d4f\u89c8\u5668\u753b\u9762\uff0c\u7528\u4e8e\u67e5\u770b\u6388\u6743\u548c\u8fd0\u884c\u72b6\u6001\u3002',
  refresh: '\u5237\u65b0',
  loading: '\u52a0\u8f7d\u4e2d',
  authorized: '\u5df2\u6388\u6743',
  unauthorized: '\u672a\u6388\u6743',
  running: '\u6d4f\u89c8\u5668\u5df2\u8fde\u63a5',
  notStarted: '\u672a\u542f\u52a8',
  start: '\u542f\u52a8\u753b\u9762',
  starting: '\u542f\u52a8\u4e2d',
  waiting: '\u6b63\u5728\u7b49\u5f85\u5e73\u53f0\u753b\u9762',
  operating: '\u5df2\u5728\u653e\u5927\u7a97\u53e3\u4e2d\u64cd\u4f5c',
  clickHint: '\u70b9\u51fb\u653e\u5927\u540e\u53ef\u8fdc\u7a0b\u64cd\u4f5c',
  enlarge: '\u653e\u5927\u64cd\u4f5c',
  creatorCenter: '\u521b\u4f5c\u4e2d\u5fc3',
  remoteControl: '\u70b9\u51fb\u753b\u9762\u53ef\u64cd\u4f5c\uff0c\u4e0b\u65b9\u53ef\u8f93\u5165\u6587\u5b57',
  close: '\u5173\u95ed',
  typePlaceholder: '\u5148\u70b9\u51fb\u753b\u9762\u91cc\u7684\u8f93\u5165\u6846\uff0c\u518d\u5728\u8fd9\u91cc\u8f93\u5165',
  sendText: '\u8f93\u5165',
  empty: '\u6682\u65e0\u5df2\u542f\u7528\u5e73\u53f0\uff0c\u8bf7\u5148\u5728\u5e73\u53f0\u7ba1\u7406\u4e2d\u542f\u7528\u5e73\u53f0\u3002',
  controlFailed: '\u6d4f\u89c8\u5668\u64cd\u4f5c\u5931\u8d25',
  apiTitle: 'API \u63a5\u5165\u5e73\u53f0',
  apiHint: '\u4ee5 API \u65b9\u6848\u63a5\u5165\u7684\u5e73\u53f0\u4e0d\u542f\u52a8\u6d4f\u89c8\u5668\uff0c\u56e0\u6b64\u8fd9\u91cc\u4e0d\u5c55\u793a\u753b\u9762\u3002',
}

const platforms = ref([])
const loading = ref(false)
const previewModal = ref(null)
const controlText = ref('')

const enabledPlatforms = computed(() => platforms.value.filter((platform) => !!platform.enabled && platform.cfg.mode !== 'api'))
const apiPlatforms = computed(() => platforms.value.filter((platform) => !!platform.enabled && platform.cfg.mode === 'api'))

function readConfig(config) {
  try {
    return config ? (typeof config === 'string' ? JSON.parse(config) : config) : {}
  } catch {
    return {}
  }
}

function streamUrl(key) {
  const path = `/api/platforms/stream?platform=${encodeURIComponent(key)}&t=${Date.now()}`
  const { protocol, hostname, port } = window.location
  if (hostname === 'localhost' || hostname === '127.0.0.1') {
    const backendPort = port === '3000' || !port ? '5000' : port
    return `${protocol}//${hostname}:${backendPort}${path}`
  }
  return path
}

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/platforms')
    platforms.value = data.map((platform) => {
      const previous = platforms.value.find((item) => item.key === platform.key)
      const cfg = { mode: 'browser', ...readConfig(platform.config) }
      return {
        ...platform,
        cfg,
        starting: previous?.starting || false,
        running: previous?.running || false,
        streamUrl: previous?.streamUrl || '',
        width: previous?.width || 1280,
        height: previous?.height || 820,
      }
    })
    enabledPlatforms.value.forEach((platform) => {
      if (!platform.running && !platform.starting) start(platform)
    })
  } finally {
    loading.value = false
  }
}

async function start(platform) {
  if (platform.starting) return
  platform.starting = true
  platform.streamUrl = streamUrl(platform.key)
  try {
    const { data } = await api.post('/platforms/status/start', { platform: platform.key })
    if (data?.width) platform.width = data.width
    if (data?.height) platform.height = data.height
    platform.running = true
    if (previewModal.value?.key === platform.key) {
      previewModal.value = { ...previewModal.value, streamUrl: platform.streamUrl }
    }
  } catch (error) {
    platform.streamUrl = ''
    window.alert(error?.response?.data?.error || error?.message || copy.controlFailed)
  } finally {
    platform.starting = false
  }
}

async function ensureStarted(target) {
  const platform = platforms.value.find((item) => item.key === target.key) || target
  if (!platform.streamUrl && !platform.starting) {
    await start(platform)
  }
  return platform
}

async function openCreator(target) {
  if (!target?.key) return
  try {
    const platform = await ensureStarted(target)
    if (platform.streamUrl && !previewModal.value) openPreview(platform)
    await sendControl(target.key, { action: 'open_creator' })
  } catch (error) {
    window.alert(controlError(error))
  }
}

function openPreview(platform) {
  if (!platform.streamUrl) return
  previewModal.value = {
    key: platform.key,
    name: platform.name,
    streamUrl: platform.streamUrl,
    width: platform.width || 1280,
    height: platform.height || 820,
  }
}

function closePreview() {
  previewModal.value = null
}

function controlError(error) {
  return error?.response?.data?.error || error?.message || copy.controlFailed
}

async function sendControl(platformKey, command) {
  const { data } = await api.post('/platforms/control', { platform: platformKey, ...command })
  if (!data?.ok) throw new Error(data?.error || copy.controlFailed)
}

async function controlClick(event, target) {
  if (!target?.key) return
  const rect = event.currentTarget.getBoundingClientRect()
  const naturalWidth = event.currentTarget.naturalWidth || target.width
  const naturalHeight = event.currentTarget.naturalHeight || target.height
  const scale = Math.min(rect.width / naturalWidth, rect.height / naturalHeight)
  const contentWidth = naturalWidth * scale
  const contentHeight = naturalHeight * scale
  const offsetX = (rect.width - contentWidth) / 2
  const offsetY = (rect.height - contentHeight) / 2
  const localX = event.clientX - rect.left - offsetX
  const localY = event.clientY - rect.top - offsetY
  if (localX < 0 || localY < 0 || localX > contentWidth || localY > contentHeight) return
  const x = (localX / contentWidth) * target.width
  const y = (localY / contentHeight) * target.height
  try {
    await sendControl(target.key, { action: 'click', x, y })
  } catch (error) {
    window.alert(controlError(error))
  }
}

async function sendText(target) {
  const text = controlText.value
  if (!target?.key || !text) return
  try {
    await sendControl(target.key, { action: 'type', text })
    controlText.value = ''
  } catch (error) {
    window.alert(controlError(error))
  }
}

async function pressKey(target, key) {
  if (!target?.key) return
  try {
    await sendControl(target.key, { action: 'press', key })
  } catch (error) {
    window.alert(controlError(error))
  }
}

onMounted(load)
</script>

<style scoped>
.page {
  height: 100%;
  overflow: auto;
  padding: 28px 32px;
}

.grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.platform-card {
  padding: 16px;
}

.card-head,
.card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.card-actions,
.dialog-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.platform-name {
  font-weight: 700;
}

.platform-meta,
.status {
  color: var(--text-dim);
  font-size: 12px;
}

.dot {
  margin: 0 4px;
}

.browser-frame {
  display: grid;
  min-height: 280px;
  margin: 14px 0;
  overflow: hidden;
  place-items: center;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: #10151d;
  cursor: zoom-in;
}

.browser-frame img {
  display: block;
  width: 100%;
  max-height: 360px;
  object-fit: contain;
}

.frame-empty,
.empty-panel {
  color: var(--text-dim);
  font-size: 13px;
}

.empty-panel {
  padding: 24px;
}

.api-panel {
  margin-top: 14px;
  padding: 16px;
}

.api-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.api-chip {
  padding: 6px 10px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--bg-input);
  color: var(--text);
  font-size: 12px;
}

.preview-modal {
  position: fixed;
  inset: 0;
  z-index: 50;
  display: grid;
  place-items: center;
  padding: 28px;
  background: rgba(5, 10, 16, 0.78);
  backdrop-filter: blur(10px);
}

.preview-dialog {
  width: min(1180px, 94vw);
  max-height: 92vh;
  overflow: hidden;
  border: 1px solid var(--border);
  border-radius: calc(var(--radius) + 8px);
  background: var(--bg-panel);
  box-shadow: 0 24px 80px rgba(0, 0, 0, 0.36);
}

.preview-dialog-head,
.control-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--border);
}

.preview-dialog img {
  display: block;
  width: 100%;
  max-height: calc(92vh - 118px);
  cursor: crosshair;
  object-fit: contain;
  background: #10151d;
}

.control-bar {
  border-top: 1px solid var(--border);
  border-bottom: 0;
}

.control-bar input {
  flex: 1;
  min-height: 34px;
  padding: 0 11px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--bg-input);
  color: var(--text);
}

@media (max-width: 900px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
