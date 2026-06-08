<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">{{ copy.pageTitle }}</div>
        <div class="page-sub">{{ copy.pageSub }}</div>
      </div>
      <button
        class="btn btn-primary"
        type="button"
        data-testid="create-article"
        @click="openCreate"
      >
        {{ copy.newArticle }}
      </button>
    </div>

    <div class="toolbar">
      <input v-model="search" class="form-control search" :placeholder="copy.search" />
      <div class="tabs">
        <button
          v-for="tab in statusTabs"
          :key="tab.value"
          class="tab"
          :class="{ active: statusFilter === tab.value }"
          type="button"
          :aria-pressed="statusFilter === tab.value"
          :data-status-filter="tab.value"
          @pointerdown.prevent="setStatusFilter(tab.value)"
          @click="setStatusFilter(tab.value)"
        >
          {{ tab.label }}
        </button>
      </div>
    </div>

    <div class="panel">
      <table class="table">
        <thead>
          <tr>
            <th>{{ copy.title }}</th>
            <th>{{ copy.status }}</th>
            <th>{{ copy.platforms }}</th>
            <th>{{ copy.updated }}</th>
            <th>{{ copy.actions }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!filtered.length">
            <td colspan="5" class="empty">{{ copy.empty }}</td>
          </tr>
          <tr v-for="item in filtered" :key="item.id" :class="{ pending: isPending(item.id) }">
            <td class="title-cell">{{ item.title }}</td>
            <td><span class="badge" :class="'badge-' + item.status">{{ statusLabel(item.status) }}</span></td>
            <td class="muted">{{ formatPlatforms(item.platforms) }}</td>
            <td class="dim">{{ formatTime(item.updated_at) }}</td>
            <td>
              <div class="actions">
                <button class="plain-btn" type="button" :disabled="isPending(item.id)" @click.stop="openEdit(item)">
                  {{ copy.edit }}
                </button>
                <button
                  v-for="status in rowStatuses"
                  :key="status.value"
                  class="plain-btn status-btn"
                  type="button"
                  :class="{ active: item.status === status.value }"
                  :aria-pressed="item.status === status.value"
                  :disabled="isPending(item.id)"
                  :data-article-id="item.id"
                  :data-article-status="status.value"
                  @pointerdown.prevent="updateArticleStatus(item, status.value)"
                  @click="updateArticleStatus(item, status.value)"
                >
                  {{ status.action }}
                </button>
                <button class="plain-btn danger" type="button" :disabled="isPending(item.id)" @click.stop="remove(item)">
                  {{ copy.delete }}
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/api/index.js'

const router = useRouter()

const copy = {
  pageTitle: '\u6587\u7ae0',
  pageSub: '\u521b\u5efa\u8349\u7a3f\u3001\u7ba1\u7406\u53d1\u5e03\u72b6\u6001\uff0c\u5e76\u51c6\u5907\u4e0d\u540c\u5e73\u53f0\u7684\u6587\u6848\u3002',
  newArticle: '\u65b0\u5efa\u6587\u7ae0',
  editArticle: '\u7f16\u8f91\u6587\u7ae0',
  search: '\u641c\u7d22\u6807\u9898',
  title: '\u6807\u9898',
  status: '\u72b6\u6001',
  platforms: '\u5e73\u53f0',
  updated: '\u66f4\u65b0\u65f6\u95f4',
  actions: '\u64cd\u4f5c',
  empty: '\u6682\u65e0\u6587\u7ae0',
  edit: '\u7f16\u8f91',
  show: '\u663e\u793a',
  hide: '\u9690\u85cf',
  delete: '\u5220\u9664',
  unselected: '\u672a\u9009\u62e9',
  deleteConfirmPrefix: '\u786e\u8ba4\u5220\u9664\u201c',
  deleteConfirmSuffix: '\u201d\uff1f',
  updateFailed: '\u72b6\u6001\u66f4\u65b0\u5931\u8d25\uff0c\u5df2\u6062\u590d\u539f\u72b6\u6001\u3002',
  deleteFailed: '\u5220\u9664\u5931\u8d25\uff0c\u5df2\u6062\u590d\u5217\u8868\u3002',
}

const articles = ref([])
const search = ref('')
const statusFilter = ref('all')
const pendingIds = ref({})

const statusTabs = [
  { value: 'all', label: '\u5168\u90e8' },
  { value: 'draft', label: '\u8349\u7a3f' },
  { value: 'published', label: '\u5df2\u53d1\u5e03' },
  { value: 'hidden', label: '\u9690\u85cf' },
]

const rowStatuses = [
  { value: 'draft', action: '\u8bbe\u4e3a\u8349\u7a3f' },
  { value: 'published', action: '\u53d1\u5e03' },
  { value: 'hidden', action: '\u9690\u85cf' },
]

const filtered = computed(() => {
  let list = articles.value
  if (statusFilter.value !== 'all') list = list.filter((item) => item.status === statusFilter.value)
  if (search.value.trim()) list = list.filter((item) => item.title?.toLowerCase().includes(search.value.trim().toLowerCase()))
  return list
})

function statusLabel(status) {
  return { draft: '\u8349\u7a3f', published: '\u5df2\u53d1\u5e03', hidden: '\u9690\u85cf' }[status] ?? status
}

function setStatusFilter(value) {
  statusFilter.value = value
}

function isPending(id) {
  return !!pendingIds.value[id]
}

function setPending(id, value) {
  pendingIds.value = { ...pendingIds.value, [id]: value }
  if (!value) {
    const next = { ...pendingIds.value }
    delete next[id]
    pendingIds.value = next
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

function formatPlatforms(value) {
  const list = parsePlatforms(value)
  return list.length ? list.map((item) => String(item)).join(' / ') : copy.unselected
}

function formatTime(value) {
  if (!value) return '--'
  return new Date(value).toLocaleString('zh-CN', { hour12: false })
}

async function load() {
  const { data } = await api.get('/articles')
  articles.value = data
}

function patchArticle(id, patch) {
  articles.value = articles.value.map((row) => (String(row.id) === String(id) ? { ...row, ...patch } : row))
}

function openCreate() {
  router.push('/articles/new')
}

function openEdit(item) {
  router.push(`/articles/${item.id}/edit`)
}

async function remove(item) {
  if (!confirm(`${copy.deleteConfirmPrefix}${item.title}${copy.deleteConfirmSuffix}`)) return
  const index = articles.value.findIndex((row) => row.id === item.id)
  const previous = articles.value[index]
  articles.value = articles.value.filter((row) => row.id !== item.id)
  try {
    await api.delete(`/articles/${item.id}`)
  } catch (error) {
    if (index >= 0 && previous) articles.value.splice(index, 0, previous)
    window.alert(copy.deleteFailed)
  }
}

function replaceArticle(nextArticle) {
  const index = articles.value.findIndex((row) => String(row.id) === String(nextArticle.id))
  if (index >= 0) {
    articles.value = articles.value.map((row) => (String(row.id) === String(nextArticle.id) ? { ...row, ...nextArticle } : row))
    return
  }
  articles.value = [nextArticle, ...articles.value]
}

async function updateArticleStatus(item, nextStatus) {
  if (isPending(item.id)) return
  if (item.status === nextStatus) return
  const previous = { status: item.status, updated_at: item.updated_at }
  patchArticle(item.id, { status: nextStatus, updated_at: new Date().toISOString() })
  setPending(item.id, true)
  await nextTick()
  try {
    const { data } = await api.put(`/articles/${item.id}`, { status: nextStatus })
    replaceArticle(data)
  } catch (error) {
    patchArticle(item.id, previous)
    window.alert(copy.updateFailed)
  } finally {
    setPending(item.id, false)
  }
}

onMounted(async () => {
  await load()
})
</script>

<style scoped>
.page {
  height: 100%;
  overflow: auto;
  padding: 28px 32px;
}

.toolbar {
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.search {
  max-width: 360px;
}

.tabs,
.actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.tab,
.plain-btn {
  min-height: 32px;
  padding: 0 10px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--bg-input);
  color: var(--text-muted);
  font-size: 12px;
}

.tab.active {
  color: #fff;
  background: var(--primary);
  border-color: var(--primary);
}

.plain-btn:disabled,
.status-btn:disabled {
  opacity: .55;
}

.status-btn.active {
  color: #fff;
  background: var(--primary);
  border-color: var(--primary);
}

.pending {
  opacity: .72;
}

.title-cell {
  font-weight: 600;
}

.muted,
.dim {
  color: var(--text-dim);
}

.dim {
  white-space: nowrap;
}

.danger {
  color: var(--danger);
}

.badge-draft {
  color: var(--warning);
  background: rgba(216, 164, 87, 0.16);
}

.badge-published {
  color: var(--success);
  background: rgba(119, 199, 142, 0.14);
}

.badge-hidden {
  color: var(--text-dim);
  background: rgba(148, 163, 184, 0.14);
}

@media (max-width: 820px) {
  .page {
    padding: 24px 18px;
  }

  .toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .search {
    max-width: none;
  }
}
</style>
