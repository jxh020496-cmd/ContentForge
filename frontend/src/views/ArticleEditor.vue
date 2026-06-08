<template>
  <div class="editor-page wechat-compose">
    <header class="editor-top">
      <div class="top-left">
        <button class="btn btn-ghost btn-sm" type="button" @click="backToList">{{ copy.back }}</button>
        <div>
          <div class="top-title">{{ isEdit ? copy.editArticle : copy.newArticle }}</div>
          <div class="top-sub">{{ copy.wechatLike }}</div>
        </div>
      </div>
      <div class="top-actions">
        <button class="btn btn-ghost btn-sm" type="button" disabled>{{ copy.preview }}</button>
        <button class="btn btn-ghost btn-sm" type="button" :disabled="saving" @click="save('draft')">
          {{ saving ? copy.saving : copy.saveDraft }}
        </button>
        <button class="btn btn-primary btn-sm" type="button" :disabled="saving || publishing" @click="publishArticle">
          {{ publishing ? copy.publishing : saving ? copy.saving : copy.publish }}
        </button>
      </div>
    </header>

    <main class="editor-shell">
      <aside class="article-rail">
        <div class="rail-title">{{ copy.articleList }}</div>
        <button class="article-card active" type="button">
          <div class="article-thumb">
            <img v-if="form.cover_url" :src="form.cover_url" alt="" />
            <span v-else>{{ copy.cover }}</span>
          </div>
          <div class="article-card-title">{{ form.title || copy.unnamed }}</div>
        </button>
        <button class="add-article" type="button" disabled>+</button>
      </aside>

      <section class="editor-main">
        <div class="format-bar" aria-label="editor toolbar">
          <button
            v-for="item in toolbarItems"
            :key="item.key"
            :class="{ strong: item.strong }"
            type="button"
            @click="runToolbar(item)"
          >
            {{ item.label }}
          </button>
          <input ref="imageInputRef" accept="image/*" class="hidden-input" type="file" @change="handleBodyImage" />
        </div>
        <article class="paper">
          <input v-model="form.title" class="title-input" :placeholder="copy.titlePlaceholder" />
          <input class="author-input" :placeholder="copy.authorPlaceholder" />
          <div
            ref="editorRef"
            class="content-input rich-editor"
            contenteditable="true"
            :data-placeholder="copy.contentPlaceholder"
            @blur="saveSelection"
            @input="syncContent"
            @keyup="saveSelection"
            @mouseup="saveSelection"
          ></div>
        </article>
      </section>

      <aside class="side">
        <section class="side-card cover-card">
          <div class="side-title">{{ copy.coverAndSummary }}</div>
          <button class="cover-box" type="button" :disabled="uploadingCover" @click="pickCover">
            <img v-if="form.cover_url" :src="form.cover_url" alt="" />
            <span v-else>{{ uploadingCover ? copy.uploading : copy.uploadCover }}</span>
          </button>
          <input ref="coverInputRef" accept="image/*" class="hidden-input" type="file" @change="handleCoverImage" />
          <label class="field">
            <span>{{ copy.summary }}</span>
            <textarea v-model="form.summary" class="prompt-input" :placeholder="copy.summaryPlaceholder"></textarea>
          </label>
        </section>

        <section class="side-card">
          <div class="side-title">{{ copy.publishSettings }}</div>
          <div class="field">
            <span>{{ copy.platforms }}</span>
            <div class="checks">
              <label v-for="platform in publishPlatforms" :key="platform.value" class="check">
                <input v-model="form.platforms" type="checkbox" :value="platform.value" />
                <span>{{ platform.label }}</span>
              </label>
              <div v-if="!publishPlatforms.length" class="empty-platforms">{{ copy.noConfiguredPlatforms }}</div>
            </div>
          </div>
        </section>

        <section class="side-card">
          <div class="side-title">{{ copy.aiAssistant }}</div>
          <div class="field">
            <span>{{ copy.aiPrompt }}</span>
            <textarea v-model="aiPrompt" class="prompt-input" :placeholder="copy.aiPlaceholder"></textarea>
          </div>
          <button class="btn btn-primary full" type="button" :disabled="aiLoading" @click="aiCreate">
            {{ aiLoading ? copy.working : copy.generate }}
          </button>
          <div class="chips">
            <button
              v-for="platform in rewritePlatforms"
              :key="platform.value"
              class="chip"
              type="button"
              :disabled="aiLoading"
              @click="aiRewrite(platform.value)"
            >
              {{ copy.rewriteFor }}{{ platform.label }}
            </button>
          </div>
        </section>
      </aside>
    </main>

    <section v-if="publishPreview.visible" class="publish-preview-float" aria-live="polite">
      <div class="publish-preview-head">
        <div>
          <div class="publish-preview-title">{{ copy.livePreview }}</div>
          <div class="publish-preview-sub">{{ publishPreview.label || publishPreview.platform }}</div>
        </div>
        <button class="publish-preview-close" type="button" :aria-label="copy.closePreview" @click="closePublishPreview">
          &times;
        </button>
      </div>
      <button class="publish-preview-screen" type="button" :title="copy.enlargePreview" @click="publishPreview.expanded = true">
        <img :src="publishPreview.url" :alt="copy.livePreview" @load="publishPreview.loaded = true" @error="publishPreview.loaded = false" />
        <em v-if="!publishPreview.loaded">{{ copy.previewConnecting }}</em>
        <span>{{ copy.enlargePreview }}</span>
      </button>
    </section>

    <div v-if="publishPreview.expanded" class="publish-preview-modal" @click.self="publishPreview.expanded = false">
      <section class="publish-preview-dialog">
        <header class="publish-preview-dialog-head">
          <div>
            <div class="publish-preview-title">{{ copy.browserPublishing }}</div>
            <div class="publish-preview-sub">{{ publishPreview.label || publishPreview.platform }}</div>
          </div>
          <button class="publish-preview-close" type="button" :aria-label="copy.closePreview" @click="publishPreview.expanded = false">
            &times;
          </button>
        </header>
        <div class="publish-preview-large">
          <img :src="publishPreview.url" :alt="copy.livePreview" @load="publishPreview.loaded = true" @error="publishPreview.loaded = false" />
          <em v-if="!publishPreview.loaded">{{ copy.previewConnecting }}</em>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import api from '@/api/index.js'
import { message } from '@/utils/message.js'

const route = useRoute()
const router = useRouter()

const copy = {
  back: '\u8fd4\u56de\u5217\u8868',
  newArticle: '\u65b0\u5efa\u6587\u7ae0',
  editArticle: '\u7f16\u8f91\u6587\u7ae0',
  wechatLike: '\u516c\u4f17\u53f7\u5f0f\u56fe\u6587\u7f16\u8f91',
  preview: '\u9884\u89c8',
  articleList: '\u56fe\u6587',
  cover: '\u5c01\u9762',
  coverAndSummary: '\u5c01\u9762\u548c\u6458\u8981',
  uploadCover: '\u9009\u62e9\u5c01\u9762',
  summary: '\u6458\u8981',
  summaryPlaceholder: '\u9009\u586b\uff0c\u672a\u586b\u65f6\u5c06\u81ea\u52a8\u622a\u53d6\u6b63\u6587\u5f00\u5934',
  titlePlaceholder: '\u8bf7\u8f93\u5165\u6807\u9898',
  authorPlaceholder: '\u4f5c\u8005\uff08\u9009\u586b\uff09',
  contentPlaceholder: '\u4ece\u8fd9\u91cc\u5f00\u59cb\u5199\u6b63\u6587...',
  publishSettings: '\u53d1\u5e03\u8bbe\u7f6e',
  platforms: '\u9009\u62e9\u5e73\u53f0',
  aiAssistant: 'AI \u5199\u4f5c\u52a9\u624b',
  aiPrompt: '\u521b\u4f5c\u8981\u6c42',
  aiPlaceholder: '\u4f8b\u5982\uff1a\u5199\u4e00\u7bc7\u5173\u4e8e\u65b0\u54c1\u4e0a\u7ebf\u7684\u516c\u4f17\u53f7\u6587\u7ae0',
  working: '\u5904\u7406\u4e2d',
  generate: '\u751f\u6210\u8349\u7a3f',
  rewriteFor: '\u6539\u5199\u4e3a',
  saveDraft: '\u4fdd\u5b58\u8349\u7a3f',
  publish: '\u53d1\u5e03',
  publishing: '\u53d1\u5e03\u4e2d',
  saving: '\u4fdd\u5b58\u4e2d',
  unnamed: '\u672a\u547d\u540d\u6587\u7ae0',
  saveDone: '\u4fdd\u5b58\u6210\u529f',
  uploadDone: '\u4e0a\u4f20\u6210\u529f',
  uploading: '\u4e0a\u4f20\u4e2d...',
  loadFailed: '\u6587\u7ae0\u52a0\u8f7d\u5931\u8d25',
  platformLoadFailed: '\u5e73\u53f0\u914d\u7f6e\u52a0\u8f7d\u5931\u8d25',
  noConfiguredPlatforms: '\u6682\u65e0\u5df2\u914d\u7f6e\u7684\u53d1\u5e03\u5e73\u53f0',
  saveFailed: '\u4fdd\u5b58\u5931\u8d25',
  publishDone: '\u53d1\u5e03\u5b8c\u6210',
  publishFailed: '\u53d1\u5e03\u5931\u8d25',
  noPublishPlatformsSelected: '\u8bf7\u5148\u9009\u62e9\u8981\u53d1\u5e03\u7684\u5e73\u53f0',
  uploadFailed: '\u4e0a\u4f20\u5931\u8d25',
  linkPrompt: '\u8bf7\u8f93\u5165\u94fe\u63a5\u5730\u5740',
  livePreview: '\u53d1\u5e03\u5b9e\u65f6\u753b\u9762',
  browserPublishing: '\u6d4f\u89c8\u5668\u65b9\u6848\u53d1\u5e03\u4e2d',
  enlargePreview: '\u70b9\u51fb\u653e\u5927',
  closePreview: '\u5173\u95ed\u9884\u89c8',
  previewConnecting: '\u6b63\u5728\u8fde\u63a5\u6d4f\u89c8\u5668\u753b\u9762...',
}

const rewritePlatforms = [
  { value: 'wechat', label: '\u5fae\u4fe1' },
  { value: 'zhihu', label: '\u77e5\u4e4e' },
  { value: 'xiaohongshu', label: '\u5c0f\u7ea2\u4e66' },
  { value: 'weibo', label: '\u5fae\u535a' },
]

const toolbarItems = [
  { key: 'undo', label: '\u64a4\u9500' },
  { key: 'redo', label: '\u91cd\u505a' },
  { key: 'p', label: '\u6b63\u6587' },
  { key: 'h2', label: '\u6807\u9898' },
  { key: 'bold', label: 'B', strong: true },
  { key: 'italic', label: 'I', strong: true },
  { key: 'blockquote', label: '\u5f15\u7528' },
  { key: 'alignLeft', label: '\u5de6\u5bf9\u9f50' },
  { key: 'alignCenter', label: '\u5c45\u4e2d' },
  { key: 'image', label: '\u56fe\u7247' },
  { key: 'link', label: '\u94fe\u63a5' },
]

const form = ref({ id: null, title: '', content: '', cover_url: '', summary: '', platforms: [] })
const aiPrompt = ref('')
const aiLoading = ref(false)
const saving = ref(false)
const publishing = ref(false)
const uploadingCover = ref(false)
const publishPlatforms = ref([])
const editorRef = ref(null)
const imageInputRef = ref(null)
const coverInputRef = ref(null)
const publishPreview = ref({ visible: false, expanded: false, loaded: false, platform: '', label: '', url: '' })
let savedRange = null

const isEdit = computed(() => !!route.params.id)

function escapeHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function plainTextToHtml(value) {
  const text = String(value || '').trim()
  if (!text) return ''
  return text
    .split(/\n{2,}|\r?\n/)
    .map((line) => `<p>${escapeHtml(line) || '<br>'}</p>`)
    .join('')
}

function normalizeEditorHtml(value) {
  const content = String(value || '')
  if (!content.trim()) return ''
  return /<\/?[a-z][\s\S]*>/i.test(content) ? content : plainTextToHtml(content)
}

function setEditorContent(content) {
  const html = normalizeEditorHtml(content)
  form.value.content = html
  if (editorRef.value) {
    editorRef.value.innerHTML = html
  }
}

function syncContent() {
  form.value.content = editorRef.value?.innerHTML || ''
}

function editorText() {
  return editorRef.value?.innerText || ''
}

function focusEditor() {
  editorRef.value?.focus()
  restoreSelection()
}

function saveSelection() {
  const selection = window.getSelection()
  if (!selection?.rangeCount || !editorRef.value) return
  const range = selection.getRangeAt(0)
  if (editorRef.value.contains(range.commonAncestorContainer)) {
    savedRange = range.cloneRange()
  }
}

function restoreSelection() {
  if (!savedRange) return
  const selection = window.getSelection()
  selection.removeAllRanges()
  selection.addRange(savedRange)
}

function exec(command, value = null) {
  focusEditor()
  document.execCommand(command, false, value)
  syncContent()
  saveSelection()
}

function runToolbar(item) {
  if (item.key === 'image') {
    saveSelection()
    imageInputRef.value?.click()
    return
  }
  if (item.key === 'link') {
    const url = window.prompt(copy.linkPrompt)
    if (url) exec('createLink', url)
    return
  }
  const commands = {
    undo: ['undo'],
    redo: ['redo'],
    p: ['formatBlock', '<p>'],
    h2: ['formatBlock', '<h2>'],
    bold: ['bold'],
    italic: ['italic'],
    blockquote: ['formatBlock', '<blockquote>'],
    alignLeft: ['justifyLeft'],
    alignCenter: ['justifyCenter'],
  }
  const command = commands[item.key]
  if (command) exec(command[0], command[1])
}

async function uploadImage(file) {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await api.post('/uploads', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data.url
}

function pickCover() {
  coverInputRef.value?.click()
}

async function handleCoverImage(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  uploadingCover.value = true
  try {
    form.value.cover_url = await uploadImage(file)
    message.success(copy.uploadDone)
  } catch (error) {
    message.error(error?.response?.data?.error || copy.uploadFailed)
  } finally {
    uploadingCover.value = false
  }
}

async function handleBodyImage(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  try {
    const url = await uploadImage(file)
    exec('insertImage', url)
    message.success(copy.uploadDone)
  } catch (error) {
    message.error(error?.response?.data?.error || copy.uploadFailed)
  }
}

function parsePlatforms(value) {
  if (Array.isArray(value)) return value
  if (value == null || value === '') return []
  try {
    const parsed = typeof value === 'string' ? JSON.parse(value) : value
    if (Array.isArray(parsed)) return parsed
    if (typeof parsed === 'string' && parsed.trim()) return [parsed.trim()]
    return []
  } catch {
    return typeof value === 'string' && value.trim() ? [value.trim()] : []
  }
}

function backToList() {
  router.push('/articles')
}

function showPublishPreview(data) {
  publishPreview.value = {
    visible: true,
    expanded: false,
    loaded: false,
    platform: data.platform || '',
    label: data.label || data.platform || '',
    url: data.url || '',
  }
}

function closePublishPreview() {
  publishPreview.value.visible = false
  publishPreview.value.expanded = false
  publishPreview.value.loaded = false
  publishPreview.value.url = ''
}

function readConfig(config) {
  try {
    return config ? (typeof config === 'string' ? JSON.parse(config) : config) : {}
  } catch {
    return {}
  }
}

function configuredPlatform(platform) {
  if (!platform?.enabled) return false
  const cfg = readConfig(platform.config)
  if (cfg.mode === 'api') return !!(cfg.app_id && cfg.app_secret)
  return !!platform.authorized && platform.credential_status !== 'expired'
}

function platformLabel(platform) {
  return platform.name || rewritePlatforms.find((item) => item.value === platform.key)?.label || platform.key
}

function syncSelectedPlatforms() {
  const available = new Set(publishPlatforms.value.map((item) => item.value))
  form.value.platforms = form.value.platforms.filter((item) => available.has(item))
}

async function loadPlatforms() {
  try {
    const { data } = await api.get('/platforms')
    publishPlatforms.value = data
      .filter(configuredPlatform)
      .map((platform) => ({ value: platform.key, label: platformLabel(platform) }))
    syncSelectedPlatforms()
  } catch (error) {
    message.error(error?.response?.data?.error || copy.platformLoadFailed)
  }
}

async function loadArticle() {
  if (!isEdit.value) return
  try {
    const { data } = await api.get(`/articles/${route.params.id}`)
    form.value = {
      id: data.id,
      title: data.title || '',
      content: normalizeEditorHtml(data.content || ''),
      cover_url: data.cover_url || '',
      summary: data.summary || '',
      platforms: parsePlatforms(data.platforms),
    }
    await nextTick()
    setEditorContent(form.value.content)
    syncSelectedPlatforms()
  } catch (error) {
    message.error(error?.response?.data?.error || copy.loadFailed)
    backToList()
  }
}

async function save(status) {
  if (saving.value) return
  syncContent()
  saving.value = true
  let savedArticle = null
  const payload = {
    title: form.value.title || copy.unnamed,
    content: form.value.content || '',
    cover_url: form.value.cover_url || '',
    summary: form.value.summary || '',
    status,
    platforms: form.value.platforms,
  }
  try {
    if (form.value.id) {
      const { data } = await api.put(`/articles/${form.value.id}`, payload)
      form.value.id = data.id
      savedArticle = data
    } else {
      const { data } = await api.post('/articles', payload)
      form.value.id = data.id
      savedArticle = data
      router.replace(`/articles/${data.id}/edit`)
    }
    message.success(copy.saveDone)
    return savedArticle
  } catch (error) {
    message.error(error?.response?.data?.error || copy.saveFailed)
    return null
  } finally {
    saving.value = false
  }
}

async function publishSse(articleId, platforms) {
  const res = await fetch('/api/publish/send', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ article_id: articleId, platforms }),
  })
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new Error(data.error || copy.publishFailed)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finalResults = {}
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''
    for (const line of lines) {
      if (!line.startsWith('data:')) continue
      try {
        const data = JSON.parse(line.slice(5).trim())
        if (data.type === 'progress' && data.text) message.info(data.text, { duration: 5000 })
        if (data.type === 'preview') showPublishPreview(data)
        if (data.type === 'preview_done') {
          window.setTimeout(() => {
            if (publishPreview.value.platform === data.platform) closePublishPreview()
          }, 800)
        }
        if (data.type === 'done') finalResults = data.results || {}
      } catch {}
    }
  }
  return finalResults
}

async function publishArticle() {
  if (saving.value || publishing.value) return
  if (!form.value.platforms.length) {
    message.warning(copy.noPublishPlatformsSelected)
    return
  }
  publishing.value = true
  try {
    const article = await save('published')
    if (!article?.id && !form.value.id) return
    const results = await publishSse(article?.id || form.value.id, form.value.platforms)
    const failed = Object.values(results).filter((item) => !item?.ok)
    if (failed.length) {
      message.error(failed.map((item) => item.error || copy.publishFailed).join('；'), { duration: 7000 })
    } else {
      message.success(copy.publishDone)
    }
  } catch (error) {
    message.error(error?.message || copy.publishFailed)
  } finally {
    publishing.value = false
    window.setTimeout(closePublishPreview, 1000)
  }
}

async function ssePost(url, body, onContent) {
  aiLoading.value = true
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        if (!line.startsWith('data:')) continue
        try {
          const data = JSON.parse(line.slice(5).trim())
          if (data.content) onContent(data.content)
        } catch {}
      }
    }
  } finally {
    aiLoading.value = false
  }
}

async function aiCreate() {
  if (!aiPrompt.value.trim() || aiLoading.value) return
  setEditorContent('')
  await ssePost('/api/ai/create', { prompt: aiPrompt.value }, (content) => {
    setEditorContent(content)
  })
}

async function aiRewrite(platform) {
  syncContent()
  const content = editorText().trim() || form.value.content.trim()
  if (!content || aiLoading.value) return
  await ssePost('/api/ai/rewrite', { content, platform }, (next) => {
    setEditorContent(next)
  })
}

onMounted(async () => {
  await loadPlatforms()
  await loadArticle()
  if (!isEdit.value) {
    await nextTick()
    setEditorContent(form.value.content)
  }
})
</script>

<style scoped>
.editor-page {
  min-height: 100%;
  background: var(--bg);
  color: var(--text);
}

.editor-top {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  min-height: 58px;
  padding: 0 22px;
  background: var(--bg-card);
  border-bottom: 1px solid var(--border);
  box-shadow: var(--shadow-soft);
}

.top-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.top-title {
  color: var(--text);
  font-size: 14px;
  font-weight: 700;
}

.top-sub {
  margin-top: 2px;
  color: var(--text-dim);
  font-size: 12px;
}

.top-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.editor-shell {
  display: grid;
  grid-template-columns: 170px minmax(620px, 1fr) 330px;
  gap: 16px;
  max-width: 1480px;
  margin: 0 auto;
  padding: 18px 20px 28px;
}

.article-rail,
.side-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 4px;
}

.article-rail {
  min-height: calc(100vh - 94px);
  padding: 12px;
}

.rail-title {
  margin-bottom: 10px;
  color: var(--text-dim);
  font-size: 13px;
  font-weight: 700;
}

.article-card {
  width: 100%;
  padding: 0;
  overflow: hidden;
  text-align: left;
  background: var(--bg-card);
  border: 1px solid var(--primary);
  border-radius: 3px;
}

.article-thumb {
  display: grid;
  place-items: center;
  height: 92px;
  color: var(--text-dim);
  background: linear-gradient(135deg, var(--bg-input), var(--bg-card-strong));
  font-size: 12px;
}

.article-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.article-card-title {
  padding: 8px;
  color: var(--text);
  font-size: 13px;
  font-weight: 700;
  line-height: 1.4;
}

.add-article {
  width: 100%;
  min-height: 38px;
  margin-top: 10px;
  color: var(--text-dim);
  background: var(--bg-input);
  border: 1px dashed var(--border);
  border-radius: 3px;
  font-size: 20px;
}

.editor-main {
  min-width: 0;
}

.format-bar {
  position: sticky;
  top: 58px;
  z-index: 10;
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  align-items: center;
  min-height: 42px;
  padding: 6px 10px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-bottom: 0;
  border-radius: 4px 4px 0 0;
}

.format-bar button {
  min-height: 28px;
  padding: 0 9px;
  color: var(--text-muted);
  background: transparent;
  border-radius: 3px;
  font-size: 12px;
}

.format-bar button:hover {
  background: var(--bg-input);
}

.format-bar .strong {
  color: var(--text);
  font-weight: 800;
}

.hidden-input {
  display: none;
}

.paper {
  min-height: calc(100vh - 136px);
  padding: 34px 46px;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 0 0 4px 4px;
  box-shadow: var(--shadow-soft);
}

.title-input {
  width: 100%;
  min-height: 58px;
  color: var(--text);
  background: transparent;
  border: 0;
  font-size: 28px;
  font-weight: 800;
  outline: none;
}

.author-input {
  width: 100%;
  min-height: 36px;
  color: var(--text-muted);
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--border);
  outline: none;
}

.title-input::placeholder,
.author-input::placeholder,
.prompt-input::placeholder {
  color: var(--text-dim);
}

.content-input {
  width: 100%;
  min-height: calc(100vh - 260px);
  margin-top: 22px;
  color: var(--text);
  background: transparent;
  border: 0;
  outline: none;
  resize: vertical;
  font-size: 16px;
  line-height: 1.9;
}

.rich-editor:empty::before {
  color: var(--text-dim);
  content: attr(data-placeholder);
  pointer-events: none;
}

.rich-editor :deep(p) {
  margin: 0 0 1em;
}

.rich-editor :deep(h2) {
  margin: 1.6em 0 0.65em;
  color: var(--text);
  font-size: 22px;
  line-height: 1.45;
}

.rich-editor :deep(blockquote) {
  margin: 1.2em 0;
  padding: 10px 16px;
  color: var(--text-muted);
  background: var(--bg-input);
  border-left: 4px solid var(--primary);
}

.rich-editor :deep(img) {
  display: block;
  max-width: 100%;
  margin: 18px auto;
  border-radius: 6px;
}

.rich-editor :deep(a) {
  color: var(--primary);
  text-decoration: underline;
}

.side {
  display: grid;
  align-content: start;
  gap: 12px;
  position: sticky;
  top: 76px;
}

.side-card {
  display: grid;
  gap: 12px;
  padding: 16px;
}

.side-title {
  color: var(--text);
  font-weight: 800;
}

.cover-box {
  display: grid;
  place-items: center;
  min-height: 128px;
  overflow: hidden;
  color: var(--text-dim);
  background: var(--bg-input);
  border: 1px dashed var(--border);
  border-radius: 4px;
}

.cover-box:not(:disabled) {
  cursor: pointer;
}

.cover-box:not(:disabled):hover {
  color: var(--primary);
  background: var(--primary-soft);
  border-color: var(--primary);
}

.cover-box img {
  width: 100%;
  height: 168px;
  object-fit: cover;
}

.field {
  display: grid;
  gap: 8px;
}

.field > span {
  color: var(--text-dim);
  font-size: 12px;
  font-weight: 700;
}

.checks,
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.check {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 30px;
  padding: 0 10px;
  color: var(--text-muted);
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 999px;
}

.prompt-input {
  min-height: 92px;
  padding: 10px;
  color: var(--text);
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 4px;
  resize: vertical;
}

.full {
  width: 100%;
}

.chip {
  min-height: 30px;
  padding: 0 10px;
  color: var(--text-muted);
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 4px;
  font-size: 12px;
}

.publish-preview-float {
  position: fixed;
  right: 20px;
  bottom: 20px;
  z-index: 70;
  width: min(340px, calc(100vw - 32px));
  overflow: hidden;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 8px;
  box-shadow: 0 18px 50px rgba(0, 0, 0, 0.24);
}

.publish-preview-head,
.publish-preview-dialog-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
}

.publish-preview-title {
  color: var(--text);
  font-size: 13px;
  font-weight: 800;
}

.publish-preview-sub {
  margin-top: 2px;
  color: var(--text-dim);
  font-size: 12px;
}

.publish-preview-close {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  color: var(--text-muted);
  background: var(--bg-input);
  border: 1px solid var(--border);
  border-radius: 999px;
  font-size: 18px;
  line-height: 1;
}

.publish-preview-close:hover {
  color: var(--text);
  border-color: var(--primary);
}

.publish-preview-screen {
  position: relative;
  display: block;
  width: 100%;
  min-height: 190px;
  padding: 0;
  overflow: hidden;
  background: #111;
  border: 0;
  cursor: zoom-in;
}

.publish-preview-screen em,
.publish-preview-large em {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 18px;
  color: rgba(255, 255, 255, 0.78);
  background: linear-gradient(135deg, rgba(15, 15, 15, 0.96), rgba(36, 36, 36, 0.92));
  font-size: 13px;
  font-style: normal;
}

.publish-preview-screen img,
.publish-preview-large img {
  display: block;
  width: 100%;
  background: #111;
  object-fit: contain;
}

.publish-preview-screen img {
  aspect-ratio: 16 / 10;
}

.publish-preview-screen span {
  position: absolute;
  right: 10px;
  bottom: 10px;
  padding: 5px 9px;
  color: #fff;
  background: rgba(0, 0, 0, 0.58);
  border: 1px solid rgba(255, 255, 255, 0.18);
  border-radius: 999px;
  font-size: 12px;
}

.publish-preview-modal {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: grid;
  place-items: center;
  padding: 28px;
  background: rgba(0, 0, 0, 0.56);
}

.publish-preview-dialog {
  width: min(1120px, 96vw);
  max-height: 92vh;
  overflow: hidden;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 10px;
  box-shadow: 0 24px 80px rgba(0, 0, 0, 0.38);
}

.publish-preview-large {
  position: relative;
  min-height: 360px;
  max-height: calc(92vh - 58px);
  overflow: auto;
  background: #111;
}

.publish-preview-large img {
  min-height: 360px;
  max-height: calc(92vh - 58px);
}

@media (max-width: 1180px) {
  .editor-shell {
    grid-template-columns: 1fr;
  }

  .article-rail,
  .side {
    position: static;
  }

  .article-rail {
    min-height: auto;
  }
}

@media (max-width: 720px) {
  .editor-top {
    grid-template-columns: 1fr;
    align-items: stretch;
  }

  .editor-shell {
    padding: 16px;
  }

  .paper {
    padding: 24px 18px;
  }

  .title-input {
    font-size: 24px;
  }

  .publish-preview-float {
    right: 12px;
    bottom: 12px;
  }

  .publish-preview-modal {
    padding: 12px;
  }
}
</style>
