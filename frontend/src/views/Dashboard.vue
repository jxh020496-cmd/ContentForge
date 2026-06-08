<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">{{ copy.pageTitle }}</div>
        <div class="page-sub">{{ copy.pageSub }}</div>
      </div>
      <button class="btn btn-primary" type="button" @click="createArticle">{{ copy.newArticle }}</button>
    </div>

    <div class="stats">
      <div v-for="item in statCards" :key="item.label" class="stat-card">
        <div class="stat-label">{{ item.label }}</div>
        <div class="stat-value">{{ item.value }}</div>
        <div class="stat-note">{{ item.note }}</div>
      </div>
    </div>

    <div class="grid">
      <section class="panel">
        <div class="panel-head">
          <div>
            <div class="panel-title">{{ copy.views }}</div>
            <div class="panel-sub">{{ copy.last14 }}</div>
          </div>
        </div>
        <div class="chart-wrap">
          <canvas ref="chartCanvas"></canvas>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div>
            <div class="panel-title">{{ copy.aiReview }}</div>
            <div class="panel-sub">{{ copy.notes }}</div>
          </div>
          <button class="btn btn-ghost btn-sm" type="button" :disabled="reviewing" @click="loadReview">
            {{ reviewing ? copy.loading : copy.refresh }}
          </button>
        </div>
        <div class="review">
          <p v-if="review">{{ review }}</p>
          <p v-else class="empty-text">{{ copy.noReview }}</p>
        </div>
      </section>
    </div>

    <section class="panel platform-overview">
      <div class="panel-head">
        <div>
          <div class="panel-title">{{ copy.platformOverview }}</div>
          <div class="panel-sub">{{ copy.platformOverviewSub }}</div>
        </div>
        <button class="btn btn-ghost btn-sm" type="button" @click="router.push('/platforms')">{{ copy.managePlatforms }}</button>
      </div>
      <div class="platform-grid">
        <div v-if="!platformMetrics.length" class="platform-empty">{{ copy.noPlatformMetrics }}</div>
        <article v-for="platform in platformMetrics" :key="platform.key" class="platform-card">
          <img v-if="platform.avatar_url" class="platform-avatar" :src="platform.avatar_url" :alt="platform.account || platform.name" />
          <div v-else class="platform-avatar platform-avatar-empty">{{ platform.name.slice(0, 1) }}</div>
          <div class="platform-info">
            <div class="platform-name">{{ platform.name }}</div>
            <div class="platform-account">{{ platform.account || copy.noAccount }}</div>
            <div class="platform-mini">
              <span>{{ copy.followers }}：{{ formatNumber(platform.followers) }}</span>
              <span>{{ copy.following }}：{{ formatNumber(platform.following) }}</span>
            </div>
          </div>
        </article>
      </div>
    </section>

    <section class="panel recent">
      <div class="panel-head">
        <div>
          <div class="panel-title">{{ copy.recentArticles }}</div>
          <div class="panel-sub">{{ copy.latestFive }}</div>
        </div>
        <button class="btn btn-ghost btn-sm" type="button" @click="router.push('/articles')">{{ copy.viewAll }}</button>
      </div>
      <table class="table">
        <thead>
          <tr>
            <th>{{ copy.title }}</th>
            <th>{{ copy.status }}</th>
            <th>{{ copy.platforms }}</th>
            <th>{{ copy.updated }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!recentArticles.length">
            <td colspan="4" class="empty">{{ copy.noArticles }}</td>
          </tr>
          <tr v-for="item in recentArticles" :key="item.id">
            <td class="title-cell">{{ item.title }}</td>
            <td><span class="badge" :class="'badge-' + item.status">{{ statusLabel(item.status) }}</span></td>
            <td class="muted">{{ formatPlatforms(item.platforms) }}</td>
            <td class="dim">{{ formatTime(item.updated_at) }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </div>
</template>

<script setup>
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '@/api/index.js'

const copy = {
  pageTitle: '\u6982\u89c8',
  pageSub: '\u67e5\u770b\u6587\u7ae0\u72b6\u6001\u3001\u6700\u8fd1\u5185\u5bb9\u548c\u8fd1 14 \u5929\u6d41\u91cf\u3002',
  newArticle: '\u65b0\u5efa\u6587\u7ae0',
  views: '\u6d4f\u89c8\u91cf',
  last14: '\u8fd1 14 \u5929',
  aiReview: 'AI \u590d\u76d8',
  notes: '\u8fd0\u8425\u5efa\u8bae',
  loading: '\u52a0\u8f7d\u4e2d',
  refresh: '\u5237\u65b0',
  noReview: '\u6682\u65e0\u590d\u76d8\u5185\u5bb9\u3002',
  recentArticles: '\u6700\u8fd1\u6587\u7ae0',
  latestFive: '\u6700\u591a\u663e\u793a 5 \u6761',
  platformOverview: '\u5e73\u53f0\u8d26\u53f7\u6982\u89c8',
  platformOverviewSub: '\u6765\u81ea\u5df2\u6388\u6743\u5e73\u53f0\u7684\u8d26\u53f7\u8d44\u6599',
  managePlatforms: '\u7ba1\u7406\u5e73\u53f0',
  noPlatformMetrics: '\u6682\u65e0\u5e73\u53f0\u8d26\u53f7\u6570\u636e',
  noAccount: '\u672a\u8bfb\u5230\u8d26\u53f7\u540d',
  followers: '\u7c89\u4e1d',
  following: '\u5173\u6ce8',
  viewAll: '\u67e5\u770b\u5168\u90e8',
  title: '\u6807\u9898',
  status: '\u72b6\u6001',
  platforms: '\u5e73\u53f0',
  updated: '\u66f4\u65b0\u65f6\u95f4',
  noArticles: '\u6682\u65e0\u6587\u7ae0',
  unselected: '\u672a\u9009\u62e9',
  reviewFailed: '\u590d\u76d8\u83b7\u53d6\u5931\u8d25\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5\u3002',
}

const router = useRouter()
const chartCanvas = ref(null)
const reviewing = ref(false)
const review = ref('')
const recentArticles = ref([])
const chartItems = ref([])
const platformMetrics = ref([])
const PLATFORM_NAMES = { wechat: '\u5fae\u4fe1\u516c\u4f17\u53f7', zhihu: '\u77e5\u4e4e', xiaohongshu: '\u5c0f\u7ea2\u4e66', weibo: '\u5fae\u535a' }
const PLATFORM_ALIASES = {
  '\u5fae\u4fe1': 'wechat',
  '\u5fae\u4fe1\u516c\u4f17\u53f7': 'wechat',
  zhihu: 'zhihu',
  '\u77e5\u4e4e': 'zhihu',
  xiaohongshu: 'xiaohongshu',
  xhs: 'xiaohongshu',
  '\u5c0f\u7ea2\u4e66': 'xiaohongshu',
  weibo: 'weibo',
  '\u5fae\u535a': 'weibo',
}
const statCards = ref([
  { label: '\u6587\u7ae0\u603b\u6570', value: 0, note: '\u5168\u90e8\u5185\u5bb9' },
  { label: '\u8349\u7a3f', value: 0, note: '\u672a\u53d1\u5e03' },
  { label: '\u5df2\u53d1\u5e03', value: 0, note: '\u7ebf\u4e0a\u5185\u5bb9' },
  { label: '\u5df2\u6388\u6743\u5e73\u53f0', value: 0, note: '\u5df2\u542f\u7528 0' },
  { label: '\u7c89\u4e1d\u603b\u6570', value: 0, note: '\u6765\u81ea\u8d26\u53f7\u8d44\u6599' },
])

function statusLabel(status) {
  return { draft: '\u8349\u7a3f', published: '\u5df2\u53d1\u5e03', hidden: '\u9690\u85cf' }[status] ?? status
}

function createArticle() {
  router.push('/articles/new')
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

function normalizePlatform(value) {
  const text = String(value || '').trim()
  return PLATFORM_ALIASES[text] || text
}

function displayPlatformName(value) {
  const key = normalizePlatform(value)
  return PLATFORM_NAMES[key] ?? value
}

function formatPlatforms(value) {
  const list = parsePlatforms(value)
  return list.length ? list.map((item) => displayPlatformName(item)).join(' / ') : copy.unselected
}

function formatTime(value) {
  if (!value) return '--'
  return String(value).slice(0, 16)
}

function formatNumber(value) {
  const number = Number(value || 0)
  return number ? number.toLocaleString() : '--'
}

async function loadReview() {
  if (reviewing.value) return
  reviewing.value = true
  try {
    const { data } = await api.post('/ai/review')
    review.value = data.review
  } catch {
    window.alert(copy.reviewFailed)
  } finally {
    reviewing.value = false
  }
}

async function loadDashboard() {
  const [dash, statsRes, articlesRes, metricsRes] = await Promise.all([
    api.get('/dashboard'),
    api.get('/stats'),
    api.get('/articles'),
    api.get('/platform-metrics'),
  ])
  statCards.value[0].value = dash.data.total
  statCards.value[1].value = dash.data.drafts
  statCards.value[2].value = dash.data.published
  statCards.value[3].value = metricsRes.data.summary?.authorized ?? dash.data.platforms_on
  statCards.value[3].note = `已授权 / 启用 ${metricsRes.data.summary?.enabled ?? dash.data.platforms_on}`
  statCards.value[4].value = formatNumber(metricsRes.data.summary?.followers || 0)
  recentArticles.value = articlesRes.data.slice(0, 5)
  platformMetrics.value = (metricsRes.data.platforms || []).filter((item) => item.enabled)

  const byDate = {}
  statsRes.data.forEach((row) => {
    byDate[row.date] = (byDate[row.date] || 0) + (row.views || 0)
  })
  chartItems.value = Object.keys(byDate).sort().slice(-14).map((date) => ({ date, value: byDate[date] }))
  await nextTick()
  drawChart()
}

function drawChart() {
  const canvas = chartCanvas.value
  const items = chartItems.value
  if (!canvas || !items.length) return
  const dpr = window.devicePixelRatio || 1
  const width = canvas.offsetWidth
  const height = 210
  canvas.width = width * dpr
  canvas.height = height * dpr
  canvas.style.width = `${width}px`
  canvas.style.height = `${height}px`

  const ctx = canvas.getContext('2d')
  ctx.scale(dpr, dpr)
  ctx.clearRect(0, 0, width, height)

  const pad = { top: 16, right: 12, bottom: 32, left: 36 }
  const max = Math.max(...items.map((item) => item.value), 1)
  const slot = (width - pad.left - pad.right) / items.length
  const barW = Math.max(8, slot * 0.55)
  const styles = getComputedStyle(document.documentElement)
  const primary = styles.getPropertyValue('--primary').trim() || '#6f84ff'
  const grid = styles.getPropertyValue('--border').trim() || '#273140'
  const textDim = styles.getPropertyValue('--text-dim').trim() || '#7d8998'

  ctx.strokeStyle = grid
  for (let i = 0; i <= 4; i += 1) {
    const y = pad.top + ((height - pad.top - pad.bottom) * i) / 4
    ctx.beginPath()
    ctx.moveTo(pad.left, y)
    ctx.lineTo(width - pad.right, y)
    ctx.stroke()
  }

  items.forEach((item, index) => {
    const barH = (item.value / max) * (height - pad.top - pad.bottom)
    const x = pad.left + index * slot + slot / 2 - barW / 2
    const y = height - pad.bottom - barH
    ctx.fillStyle = primary
    ctx.fillRect(x, y, barW, Math.max(barH, 2))
    ctx.fillStyle = textDim
    ctx.font = '10px sans-serif'
    ctx.textAlign = 'center'
    if (index % 2 === 0) ctx.fillText(item.date.slice(5), x + barW / 2, height - 12)
  })
}

onMounted(async () => {
  window.addEventListener('resize', drawChart)
  await loadDashboard()
})

onUnmounted(() => window.removeEventListener('resize', drawChart))
</script>

<style scoped>
.page {
  height: 100%;
  overflow: auto;
  padding: 28px 32px;
}

.stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(168px, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.stat-card {
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--bg-card);
}

.stat-label,
.stat-note,
.panel-sub,
.muted,
.dim,
.empty-text {
  color: var(--text-dim);
}

.stat-label {
  font-size: 12px;
}

.stat-value {
  margin-top: 8px;
  font-size: 28px;
  font-weight: 800;
}

.stat-note {
  margin-top: 4px;
  font-size: 12px;
}

.grid {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(300px, .7fr);
  gap: 16px;
  margin-bottom: 16px;
}

.platform-overview {
  margin-bottom: 16px;
}

.platform-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  padding: 16px;
}

.platform-card {
  display: flex;
  gap: 12px;
  min-width: 0;
  padding: 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--bg-input);
}

.platform-avatar {
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  border-radius: 14px;
  object-fit: cover;
  border: 1px solid var(--border);
}

.platform-avatar-empty {
  display: grid;
  place-items: center;
  color: var(--text-dim);
  background: var(--bg-card);
  font-weight: 800;
}

.platform-info {
  min-width: 0;
}

.platform-name {
  font-weight: 800;
}

.platform-account,
.platform-mini,
.platform-empty {
  color: var(--text-dim);
  font-size: 12px;
}

.platform-account {
  overflow: hidden;
  margin-top: 2px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.platform-mini {
  display: grid;
  gap: 2px;
  margin-top: 8px;
}

.platform-empty {
  grid-column: 1 / -1;
  padding: 18px;
  text-align: center;
}

.panel {
  overflow: hidden;
}

.panel-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
}

.panel-title {
  font-weight: 700;
}

.panel-sub {
  margin-top: 4px;
  font-size: 12px;
}

.chart-wrap,
.review {
  padding: 16px;
}

canvas {
  display: block;
  width: 100%;
}

.review {
  min-height: 210px;
  line-height: 1.8;
  white-space: pre-wrap;
}

.title-cell {
  font-weight: 600;
}

.dim {
  white-space: nowrap;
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

@media (max-width: 980px) {
  .stats,
  .grid,
  .platform-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 720px) {
  .page {
    padding: 24px 18px;
  }
}
</style>
