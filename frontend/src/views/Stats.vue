<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">{{ copy.pageTitle }}</div>
        <div class="page-sub">{{ copy.pageSub }}</div>
      </div>
    </div>

    <div class="summary">
      <div v-for="card in summaryCards" :key="card.label" class="metric-card">
        <div class="metric-label">{{ card.label }}</div>
        <div class="metric-value">{{ card.value.toLocaleString() }}</div>
        <div class="metric-note">{{ card.note }}</div>
      </div>
    </div>

    <section class="panel chart-panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">{{ copy.trend }}</div>
          <div class="panel-sub">{{ copy.trendSub }}</div>
        </div>
        <div class="tabs">
          <button
            v-for="tab in platformTabs"
            :key="tab.value"
            class="tab"
            :class="{ active: platformFilter === tab.value }"
            type="button"
            @click="setPlatform(tab.value)"
          >
            {{ tab.label }}
          </button>
        </div>
      </div>
      <div class="chart-wrap">
        <canvas ref="chartCanvas"></canvas>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">{{ copy.platformTotals }}</div>
          <div class="panel-sub">{{ copy.platformTotalsSub }}</div>
        </div>
      </div>
      <table class="table">
        <thead>
          <tr>
            <th>{{ copy.platform }}</th>
            <th>{{ copy.totalViews }}</th>
            <th>{{ copy.totalLikes }}</th>
            <th>{{ copy.followers }}</th>
            <th>{{ copy.following }}</th>
            <th>{{ copy.account }}</th>
            <th>{{ copy.adClicks }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!tableRows.length">
            <td colspan="7" class="empty">{{ copy.noData }}</td>
          </tr>
          <tr v-for="row in tableRows" :key="row.platform">
            <td class="platform-cell">{{ displayPlatformName(row.platform) }}</td>
            <td>{{ row.views.toLocaleString() }}</td>
            <td>{{ row.likes.toLocaleString() }}</td>
            <td>{{ row.fans.toLocaleString() }}</td>
            <td>{{ row.following.toLocaleString() }}</td>
            <td class="account-cell">
              <span>{{ row.account || copy.noAccount }}</span>
              <small v-if="row.profileFields">{{ row.profileFields }}</small>
            </td>
            <td>{{ row.clicks.toLocaleString() }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section class="panel publications-panel">
      <div class="panel-head">
        <div>
          <div class="panel-title">{{ copy.publications }}</div>
          <div class="panel-sub">{{ copy.publicationsSub }}</div>
        </div>
      </div>
      <table class="table">
        <thead>
          <tr>
            <th>{{ copy.article }}</th>
            <th>{{ copy.platform }}</th>
            <th>{{ copy.publishStatus }}</th>
            <th>{{ copy.platformArticleId }}</th>
            <th>{{ copy.platformLink }}</th>
            <th>{{ copy.updatedAt }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!publicationRows.length">
            <td colspan="6" class="empty">{{ copy.noPublications }}</td>
          </tr>
          <tr v-for="row in publicationRows" :key="`${row.article_id}-${row.platform}`">
            <td class="article-cell">{{ row.article_title || copy.untitled }}</td>
            <td class="platform-cell">{{ displayPlatformName(row.platform) }}</td>
            <td>
              <span class="status-pill">{{ displayPublishStatus(row.publish_status) }}</span>
            </td>
            <td class="mono-cell">{{ row.platform_article_id || '--' }}</td>
            <td>
              <a
                v-if="row.platform_url"
                class="link"
                :href="row.platform_url"
                target="_blank"
                rel="noreferrer"
              >
                {{ copy.openLink }}
              </a>
              <span v-else class="muted">--</span>
            </td>
            <td class="muted">{{ row.updated_at || row.published_at || '--' }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import api from '@/api/index.js'

const copy = {
  pageTitle: '\u6570\u636e',
  pageSub: '\u67e5\u770b\u6628\u65e5\u6307\u6807\u3001\u6d41\u91cf\u8d8b\u52bf\u548c\u5e73\u53f0\u6c47\u603b\u3002',
  trend: '\u6d4f\u89c8\u8d8b\u52bf',
  trendSub: '\u8fd1 14 \u5929\uff0c\u53ef\u6309\u5e73\u53f0\u7b5b\u9009',
  platformTotals: '\u5e73\u53f0\u6c47\u603b',
  platformTotalsSub: '\u7d2f\u8ba1\u6d4f\u89c8\u3001\u70b9\u8d5e\u3001\u7c89\u4e1d\u548c\u70b9\u51fb',
  platform: '\u5e73\u53f0',
  totalViews: '\u603b\u6d4f\u89c8',
  totalLikes: '\u603b\u70b9\u8d5e',
  followers: '\u7c89\u4e1d\u589e\u957f',
  following: '\u5173\u6ce8',
  account: '\u8d26\u53f7\u8d44\u6599',
  adClicks: '\u5e7f\u544a\u70b9\u51fb',
  noAccount: '\u672a\u8bfb\u5230',
  noData: '\u6682\u65e0\u6570\u636e',
  publications: '\u5df2\u53d1\u5e03\u6587\u7ae0\u7ed1\u5b9a',
  publicationsSub: '\u53d1\u5e03\u6210\u529f\u540e\u8bb0\u5f55\u672c\u5730\u6587\u7ae0\u4e0e\u5404\u5e73\u53f0\u6587\u7ae0\u7684\u6620\u5c04',
  article: '\u6587\u7ae0',
  publishStatus: '\u5e73\u53f0\u72b6\u6001',
  platformArticleId: '\u5e73\u53f0\u6587\u7ae0 ID',
  platformLink: '\u94fe\u63a5',
  updatedAt: '\u66f4\u65b0\u65f6\u95f4',
  noPublications: '\u6682\u65e0\u5df2\u53d1\u5e03\u7ed1\u5b9a',
  openLink: '\u6253\u5f00',
  untitled: '\u672a\u547d\u540d\u6587\u7ae0',
}

const raw = ref([])
const platformMetrics = ref([])
const publications = ref([])
const platformFilter = ref('all')
const chartCanvas = ref(null)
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

function normalizePlatform(value) {
  const text = String(value || '').trim()
  return PLATFORM_ALIASES[text] || text
}

function displayPlatformName(value) {
  const key = normalizePlatform(value)
  return PLATFORM_NAMES[key] ?? value
}

const platformTabs = computed(() => [
  { value: 'all', label: '\u5168\u90e8' },
  ...Array.from(new Set([
    ...raw.value.map((row) => normalizePlatform(row.platform)),
    ...platformMetrics.value.map((row) => normalizePlatform(row.key)),
  ]))
    .filter(Boolean)
    .map((value) => ({ value, label: displayPlatformName(value) })),
])

const latestDataDate = computed(() => {
  const dates = raw.value.map((row) => row.date).filter(Boolean).sort()
  return dates[dates.length - 1] || ''
})

const summaryCards = computed(() => {
  const rows = raw.value.filter((row) => row.date === latestDataDate.value)
  const totalFollowers = platformMetrics.value.reduce((total, row) => total + (row.followers || 0), 0)
  return [
    { label: '\u6700\u65b0\u6d4f\u89c8', value: sum(rows, 'views'), note: latestDataDate.value || '\u6682\u65e0\u65e5\u671f' },
    { label: '\u6700\u65b0\u70b9\u8d5e', value: sum(rows, 'likes'), note: '\u4e92\u52a8\u53cd\u9988' },
    { label: '\u7c89\u4e1d\u603b\u6570', value: totalFollowers || sum(rows, 'fans'), note: '\u6765\u81ea\u5e73\u53f0\u8d26\u53f7\u8d44\u6599' },
    { label: '\u5e7f\u544a\u70b9\u51fb', value: sum(rows, 'clicks'), note: '\u8f6c\u5316\u52a8\u4f5c' },
  ]
})

const tableRows = computed(() => {
  const map = {}
  const rows = platformFilter.value === 'all'
    ? raw.value
    : raw.value.filter((row) => normalizePlatform(row.platform) === platformFilter.value)
  rows.forEach((row) => {
    const key = normalizePlatform(row.platform)
    if (!map[key]) map[key] = { platform: key, views: 0, likes: 0, fans: 0, following: 0, clicks: 0 }
    map[key].views += row.views || 0
    map[key].likes += row.likes || 0
    map[key].fans += row.fans || 0
    map[key].clicks += row.clicks || 0
  })
  platformMetrics.value.forEach((platform) => {
    const key = normalizePlatform(platform.key)
    if (platformFilter.value !== 'all' && key !== platformFilter.value) return
    if (!map[key]) map[key] = { platform: key, views: 0, likes: 0, fans: 0, following: 0, clicks: 0 }
    map[key].platform = key
    map[key].fans = Math.max(map[key].fans || 0, platform.followers || 0)
    map[key].following = platform.following || 0
    map[key].account = platform.account || ''
    map[key].profileFields = (platform.fields || [])
      .filter((field) => field.value)
      .slice(0, 3)
      .map((field) => `${field.label}: ${field.value}`)
      .join(' / ')
  })
  return Object.values(map)
})

const publicationRows = computed(() => {
  const rows = publications.value || []
  if (platformFilter.value === 'all') return rows
  return rows.filter((row) => normalizePlatform(row.platform) === platformFilter.value)
})

function sum(rows, key) {
  return rows.reduce((total, row) => total + (row[key] || 0), 0)
}

function setPlatform(value) {
  platformFilter.value = value
  nextTick(() => drawChart())
}

function displayPublishStatus(value) {
  const map = {
    published: '\u5df2\u53d1\u5e03',
    submitted: '\u5df2\u63d0\u4ea4',
    draft_saved: '\u8349\u7a3f\u5df2\u4fdd\u5b58',
    draft_created: '\u8349\u7a3f\u5df2\u521b\u5efa',
  }
  return map[value] || value || '--'
}

function drawChart() {
  const canvas = chartCanvas.value
  if (!canvas) return

  const rows = platformFilter.value === 'all'
    ? raw.value
    : raw.value.filter((row) => normalizePlatform(row.platform) === platformFilter.value)
  const byDate = {}
  rows.forEach((row) => {
    byDate[row.date] = (byDate[row.date] || 0) + (row.views || 0)
  })
  const keys = Object.keys(byDate).sort().slice(-14)
  const values = keys.map((key) => byDate[key])
  if (!keys.length) {
    const ctx = canvas.getContext('2d')
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    return
  }

  const dpr = window.devicePixelRatio || 1
  const width = canvas.parentElement.clientWidth
  const height = 210
  canvas.style.width = `${width}px`
  canvas.style.height = `${height}px`
  canvas.width = width * dpr
  canvas.height = height * dpr

  const ctx = canvas.getContext('2d')
  ctx.scale(dpr, dpr)
  ctx.clearRect(0, 0, width, height)

  const pad = { top: 16, right: 14, bottom: 34, left: 44 }
  const chartW = width - pad.left - pad.right
  const chartH = height - pad.top - pad.bottom
  const slot = chartW / keys.length
  const barW = Math.max(8, slot * 0.52)
  const maxValue = Math.max(...values, 1)
  const styles = getComputedStyle(document.documentElement)
  const primary = styles.getPropertyValue('--primary').trim() || '#6f84ff'
  const border = styles.getPropertyValue('--border').trim() || '#273140'
  const textDim = styles.getPropertyValue('--text-dim').trim() || '#7d8998'

  ctx.strokeStyle = border
  ctx.lineWidth = 1
  for (let i = 0; i <= 4; i += 1) {
    const y = pad.top + (chartH / 4) * i
    ctx.beginPath()
    ctx.moveTo(pad.left, y)
    ctx.lineTo(width - pad.right, y)
    ctx.stroke()
    const label = Math.round(maxValue * (1 - i / 4))
    ctx.fillStyle = textDim
    ctx.font = '10px sans-serif'
    ctx.textAlign = 'right'
    ctx.fillText(label > 999 ? `${(label / 1000).toFixed(1)}k` : String(label), pad.left - 7, y + 3)
  }

  keys.forEach((key, index) => {
    const barH = (values[index] / maxValue) * chartH
    const x = pad.left + index * slot + slot / 2 - barW / 2
    const y = pad.top + chartH - barH
    ctx.fillStyle = primary
    ctx.fillRect(x, y, barW, Math.max(barH, 2))
    ctx.fillStyle = textDim
    ctx.font = '10px sans-serif'
    ctx.textAlign = 'center'
    if (index % 2 === 0) ctx.fillText(key.slice(5), x + barW / 2, height - 12)
  })
}

async function load() {
  const [statsRes, metricsRes, publicationsRes] = await Promise.all([
    api.get('/stats'),
    api.get('/platform-metrics'),
    api.get('/article-publications'),
  ])
  raw.value = statsRes.data
  platformMetrics.value = metricsRes.data.platforms || []
  publications.value = publicationsRes.data || []
  await nextTick()
  drawChart()
}

onMounted(load)
</script>

<style scoped>
.page {
  height: 100%;
  overflow: auto;
  padding: 28px 32px;
}

.summary {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 16px;
}

.metric-card {
  padding: 16px;
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  background: var(--bg-card);
}

.metric-label,
.metric-note,
.panel-sub {
  color: var(--text-dim);
  font-size: 12px;
}

.metric-label {
  font-weight: 700;
}

.metric-value {
  margin-top: 8px;
  font-size: 28px;
  font-weight: 800;
}

.metric-note {
  margin-top: 4px;
}

.chart-panel {
  margin-bottom: 16px;
}

.panel {
  overflow: hidden;
}

.publications-panel {
  margin-top: 16px;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}

.panel-title {
  font-weight: 700;
}

.panel-sub {
  margin-top: 4px;
}

.tabs {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.tab {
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

.chart-wrap {
  padding: 16px;
}

canvas {
  display: block;
  width: 100%;
}

.platform-cell {
  font-weight: 700;
}

.article-cell {
  max-width: 280px;
  font-weight: 700;
}

.mono-cell {
  max-width: 240px;
  font-family: 'SFMono-Regular', Consolas, monospace;
  font-size: 12px;
  overflow-wrap: anywhere;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0 9px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--primary) 14%, transparent);
  color: var(--primary);
  font-size: 12px;
  font-weight: 800;
}

.link {
  color: var(--primary);
  font-weight: 700;
  text-decoration: none;
}

.link:hover {
  text-decoration: underline;
}

.muted {
  color: var(--text-dim);
}

.account-cell {
  min-width: 180px;
}

.account-cell span,
.account-cell small {
  display: block;
}

.account-cell small {
  margin-top: 3px;
  color: var(--text-dim);
  font-size: 12px;
}

@media (max-width: 980px) {
  .summary {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .page {
    padding: 24px 18px;
  }

  .summary {
    grid-template-columns: 1fr;
  }
}
</style>
