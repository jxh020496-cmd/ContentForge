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
      <section v-for="platform in platforms" :key="platform.key" class="panel platform-card">
        <div class="card-head">
          <div>
            <div class="platform-name">{{ platform.name }}</div>
            <div class="platform-meta">
              {{ platform.enabled ? copy.enabled : copy.disabled }}
              <span class="dot">/</span>
              {{ modeLabel(platform) }}
            </div>
          </div>
          <label class="toggle">
            <input type="checkbox" :checked="!!platform.enabled" :disabled="isPending(platform.id)" @change="onToggle(platform, $event)" />
            <span></span>
          </label>
        </div>

        <div v-if="hasMultipleModes(platform)" class="mode-row">
          <button
            v-for="mode in platform.modes"
            :key="mode"
            class="mode-pill"
            :class="{ active: platform.cfg.mode === mode }"
            type="button"
            @click="setMode(platform, mode)"
          >
            {{ modeName(platform, mode) }}
          </button>
        </div>

        <div v-if="isBrowserMode(platform) && platform.qr" class="qr-panel">
          <div class="qr-title">{{ copy.scanQr }}</div>
          <img :src="platform.qr" :alt="`${platform.name}${copy.scanQr}`" />
          <div class="platform-meta">{{ copy.scanHint }}</div>
        </div>

        <div v-if="isCredentialExpired(platform)" class="account-panel account-panel-warn">
          <div class="account-title">{{ copy.credentialExpiredTitle }}</div>
          <div class="platform-meta">{{ copy.credentialExpiredHint }}</div>
        </div>
        <div v-else-if="profileData(platform).profileOk" class="account-panel profile-panel">
          <img v-if="profileData(platform).avatar" class="profile-avatar" :src="profileData(platform).avatar" :alt="profileData(platform).name" />
          <div v-else class="profile-avatar profile-avatar-empty">{{ platform.name.slice(0, 1) }}</div>
          <div class="profile-main">
            <div class="account-title">{{ profileData(platform).name || copy.unknownUsername }}</div>
            <div class="profile-fields">
              <div v-for="field in profileData(platform).fields" :key="field.label" class="profile-field">
                <span>{{ field.label }}</span>
                <strong>{{ field.value || copy.unknownValue }}</strong>
              </div>
            </div>
            <div v-if="profileData(platform).savedAt" class="platform-meta">{{ copy.savedAt }}：{{ profileData(platform).savedAt }}</div>
          </div>
        </div>
        <div v-else-if="isAuthorized(platform)" class="account-panel account-panel-warn">
          <div class="account-title">{{ copy.profileMissingTitle }}</div>
          <div class="platform-meta">{{ copy.profileMissingHint }}</div>
        </div>

        <div v-if="!isBrowserMode(platform)" class="fields">
          <label v-if="platform.key === 'wechat'" class="field">
            <span>{{ copy.author }}</span>
            <input v-model.trim="platform.cfg.author" :placeholder="copy.authorPlaceholder" autocomplete="off" />
          </label>
          <label class="field">
            <span>AppID</span>
            <input v-model.trim="platform.cfg.app_id" :placeholder="copy.appIdPlaceholder" autocomplete="off" />
          </label>
          <label class="field">
            <span>AppSecret</span>
            <input v-model.trim="platform.cfg.app_secret" type="password" :placeholder="copy.appSecretPlaceholder" autocomplete="new-password" />
          </label>
        </div>
        <div v-else-if="platform.key === 'wechat'" class="fields">
          <label class="field">
            <span>{{ copy.author }}</span>
            <input v-model.trim="platform.cfg.author" :placeholder="copy.authorPlaceholder" autocomplete="off" />
          </label>
        </div>

        <div class="card-foot">
          <div class="card-actions">
            <button v-if="isBrowserMode(platform) && !isLoggedIn(platform)" class="btn btn-primary btn-sm" type="button" :disabled="platform.authorizing" @click="authorize(platform)">
              {{ platform.authorizing ? copy.authorizing : copy.scanLogin }}
            </button>
            <button v-if="isBrowserMode(platform) && isLoggedIn(platform)" class="btn btn-ghost btn-sm" type="button" :disabled="platform.loggingOut" @click="logoutPlatform(platform)">
              {{ platform.loggingOut ? copy.loggingOut : copy.logoutLogin }}
            </button>
            <button v-if="isBrowserMode(platform)" class="btn btn-ghost btn-sm" type="button" :disabled="!canRefreshProfile(platform) || platform.refreshingProfile" @click="refreshProfile(platform)">
              {{ platform.refreshingProfile ? copy.refreshingProfile : copy.refreshProfile }}
            </button>
            <button class="btn btn-ghost btn-sm" type="button" :disabled="platform.saving" @click="save(platform)">
              {{ platform.saving ? copy.saving : copy.save }}
            </button>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '@/api/index.js'
import { message } from '@/utils/message.js'

const copy = {
  pageTitle: '\u5e73\u53f0\u7ba1\u7406',
  pageSub: '\u7ba1\u7406\u5e73\u53f0\u5f00\u5173\u548c\u6388\u6743\u72b6\u6001\uff0c\u626b\u7801\u767b\u5f55\u53ea\u5c55\u793a\u4e8c\u7ef4\u7801\u3002',
  refresh: '\u5237\u65b0',
  loading: '\u52a0\u8f7d\u4e2d',
  enabled: '\u5df2\u542f\u7528',
  disabled: '\u5df2\u505c\u7528',
  authorized: '\u5df2\u6388\u6743',
  unauthorized: '\u672a\u6388\u6743',
  credentialExpired: '\u51ed\u8bc1\u5df2\u7ecf\u5931\u6548\uff0c\u8bf7\u91cd\u65b0\u626b\u7801\u767b\u5f55',
  credentialExpiredTitle: '\u51ed\u8bc1\u5df2\u5931\u6548',
  credentialExpiredHint: '\u65e0\u6cd5\u8bfb\u53d6\u6709\u6548\u8d26\u53f7\u6570\u636e\uff0c\u8bf7\u70b9\u51fb\u626b\u7801\u767b\u5f55\u91cd\u65b0\u6388\u6743\u3002',
  profileMissingTitle: '\u8d26\u53f7\u8d44\u6599\u672a\u83b7\u53d6',
  profileMissingHint: 'Cookie \u4ecd\u6709\u6548\uff0c\u4f46\u8fd8\u6ca1\u8bfb\u5230\u8be5\u5e73\u53f0\u7684\u8d26\u53f7\u8d44\u6599\u3002\u53ef\u5728\u5e73\u53f0\u72b6\u6001\u9875\u786e\u8ba4\u5df2\u767b\u5f55\uff0c\u7136\u540e\u70b9\u51fb\u5237\u65b0\u8d44\u6599\u3002',
  refreshProfile: '\u5237\u65b0\u8d44\u6599',
  refreshingProfile: '\u8bfb\u53d6\u4e2d',
  scanLogin: '\u626b\u7801\u767b\u5f55',
  authorizing: '\u7b49\u5f85\u626b\u7801',
  logoutLogin: '\u9000\u51fa\u767b\u5f55',
  loggingOut: '\u9000\u51fa\u4e2d',
  logoutDone: '\u5df2\u9000\u51fa\u767b\u5f55',
  scanQr: '\u626b\u7801\u4e8c\u7ef4\u7801',
  scanHint: '\u8bf7\u7528\u5bf9\u5e94\u5e73\u53f0 App \u626b\u7801\uff0c\u6210\u529f\u540e\u4f1a\u81ea\u52a8\u4fdd\u5b58 Cookie\u3002',
  unknownUsername: '\u672a\u8bfb\u5230\u7528\u6237\u540d',
  unknownValue: '\u672a\u8bfb\u5230',
  savedAt: '\u4fdd\u5b58\u65f6\u95f4',
  author: '\u4f5c\u8005',
  authorPlaceholder: '\u53ef\u9009\uff0c\u53d1\u5e03\u5230\u5fae\u4fe1\u65f6\u586b\u5165\u4f5c\u8005\u680f',
  appIdPlaceholder: '\u8bf7\u586b\u5199\u5fae\u4fe1\u516c\u4f17\u53f7 AppID',
  appSecretPlaceholder: '\u8bf7\u586b\u5199\u5fae\u4fe1\u516c\u4f17\u53f7 AppSecret',
  saveDone: '\u4fdd\u5b58\u6210\u529f',
  saving: '\u4fdd\u5b58\u4e2d',
  save: '\u4fdd\u5b58',
  updateFailed: '\u5e73\u53f0\u72b6\u6001\u66f4\u65b0\u5931\u8d25\uff0c\u5df2\u6062\u590d\u539f\u72b6\u6001\u3002',
  saveFailed: '\u4fdd\u5b58\u5931\u8d25\uff0c\u8bf7\u68c0\u67e5\u914d\u7f6e\u3002',
  authFailed: '\u6388\u6743\u5931\u8d25\uff0c\u8bf7\u91cd\u8bd5\u3002',
  authDone: '\u6388\u6743\u5b8c\u6210\u3002',
}

const platforms = ref([])
const pendingIds = ref({})
const loading = ref(false)

function readConfig(config) {
  try {
    return config ? (typeof config === 'string' ? JSON.parse(config) : config) : {}
  } catch {
    return {}
  }
}

function defaultConfig(platform, config = {}) {
  const modes = Array.isArray(platform.modes) && platform.modes.length ? platform.modes : ['browser']
  const mode = modes.includes(config.mode) ? config.mode : modes[0]
  return { account: '', token: '', app_id: '', app_secret: '', author: '', account_data: {}, ...config, key: platform.key, mode }
}

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/platforms')
    platforms.value = data.map((platform) => {
      const previous = platforms.value.find((item) => item.key === platform.key)
      return {
        ...platform,
        modes: Array.isArray(platform.modes) && platform.modes.length ? platform.modes : ['browser'],
        mode_labels: platform.mode_labels || {},
        cfg: defaultConfig(platform, readConfig(platform.config)),
        saving: false,
        refreshingProfile: previous?.refreshingProfile || false,
        authorizing: previous?.authorizing || false,
        loggingOut: previous?.loggingOut || false,
        qr: previous?.authorizing && !platform.authorized ? previous?.qr || '' : '',
      }
    })
  } finally {
    loading.value = false
  }
}

const hasMultipleModes = (platform) => Array.isArray(platform.modes) && platform.modes.length > 1
const isBrowserMode = (platform) => platform.cfg.mode !== 'api'
const isPending = (id) => !!pendingIds.value[id]
const isCredentialExpired = (platform) => platform.credential_status === 'expired'
const isAuthorized = (platform) => !!platform.authorized && !isCredentialExpired(platform)
const isLoggedIn = (platform) => isBrowserMode(platform) && isAuthorized(platform)
const canRefreshProfile = (platform) => isBrowserMode(platform) && isAuthorized(platform)

function modeName(platform, mode) {
  return platform.mode_labels?.[mode] || (mode === 'api' ? 'API \u65b9\u6848' : '\u6d4f\u89c8\u5668\u65b9\u6848')
}

function modeLabel(platform) {
  return modeName(platform, platform.cfg.mode)
}

function setMode(platform, mode) {
  if (!platform.modes.includes(mode)) return
  platform.cfg.mode = mode
  if (mode === 'api') {
    platform.qr = ''
  }
}

function profileData(platform) {
  const cfg = platform.cfg || {}
  const data = cfg.account_data && typeof cfg.account_data === 'object' ? cfg.account_data : {}
  const invalidNames = new Set(['', '\u9996\u9875', '\u4e3b\u9875', '\u767b\u5f55', '\u5fae\u4fe1\u516c\u4f17\u5e73\u53f0', '\u516c\u4f17\u5e73\u53f0'])
  const cleanName = (value) => {
    const text = String(value || '').trim()
    return invalidNames.has(text) ? '' : text
  }
  const savedFields = Array.isArray(data.fields) ? data.fields : []
  const fallbackFields = [
    data.followers_count ? { label: '\u7c89\u4e1d', value: data.followers_count } : null,
    data.following_count ? { label: '\u5173\u6ce8', value: data.following_count } : null,
  ].filter(Boolean)
  return {
    profileOk: !!data.profile_ok,
    name: cleanName(data.name) || cleanName(data.username) || cleanName(cfg.account) || '',
    avatar: data.avatar_url || '',
    fields: savedFields.length ? savedFields : fallbackFields,
    savedAt: data.saved_at || '',
  }
}

function setPending(id, value) {
  pendingIds.value = { ...pendingIds.value, [id]: value }
  if (!value) {
    const next = { ...pendingIds.value }
    delete next[id]
    pendingIds.value = next
  }
}

async function persist(platform) {
  await api.put(`/platforms/${platform.id}`, {
    key: platform.key,
    enabled: platform.enabled ? 1 : 0,
    config: {
      key: platform.key,
      mode: platform.cfg.mode,
      account: platform.cfg.account,
      token: platform.cfg.token,
      account_data: platform.cfg.account_data,
      app_id: platform.cfg.app_id,
      app_secret: platform.cfg.app_secret,
      author: platform.cfg.author,
    },
  })
}

async function onToggle(platform, event) {
  if (isPending(platform.id)) return
  const previous = platform.enabled
  platform.enabled = event.target.checked ? 1 : 0
  setPending(platform.id, true)
  try {
    await persist(platform)
  } catch (error) {
    platform.enabled = previous
    message.error(error?.response?.data?.error || copy.updateFailed)
  } finally {
    setPending(platform.id, false)
  }
}

async function save(platform) {
  if (platform.saving) return
  platform.saving = true
  try {
    await persist(platform)
    message.success(copy.saveDone)
  } catch (error) {
    message.error(error?.response?.data?.error || error?.message || copy.saveFailed)
  } finally {
    platform.saving = false
  }
}

async function refreshProfile(platform) {
  if (!isBrowserMode(platform) || platform.refreshingProfile) return
  platform.refreshingProfile = true
  try {
    const { data } = await api.post('/platforms/profile/refresh', { platform: platform.key })
    if (!data?.ok) throw new Error(data?.error || copy.profileMissingTitle)
    if (data.account) platform.cfg.account = data.account
    if (data.account_data) platform.cfg.account_data = data.account_data
    message.success(`${copy.refreshProfile}：${copy.saveDone}`)
    await load()
  } catch (error) {
    const text = error?.response?.data?.error || error?.message || copy.profileMissingTitle
    message.error(text)
  } finally {
    platform.refreshingProfile = false
  }
}

async function logoutPlatform(platform) {
  if (!isBrowserMode(platform) || platform.loggingOut) return
  platform.loggingOut = true
  try {
    const { data } = await api.post('/platforms/logout', { platform: platform.key })
    if (!data?.ok) throw new Error(data?.error || copy.saveFailed)
    platform.authorized = false
    platform.credential_status = 'missing'
    platform.qr = ''
    platform.cfg.account = ''
    platform.cfg.account_data = {}
    message.success(copy.logoutDone)
    await load()
  } catch (error) {
    message.error(error?.response?.data?.error || error?.message || copy.saveFailed)
  } finally {
    platform.loggingOut = false
  }
}

async function authorize(platform) {
  if (!isBrowserMode(platform)) return
  if (platform.authorizing) return
  platform.authorizing = true
  platform.qr = ''
  message.info(`${platform.name}：${copy.authorizing}`, { duration: 2200 })

  try {
    const res = await fetch('/api/platforms/authorize', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ platform: platform.key }),
    })
    if (!res.ok || !res.body) throw new Error(copy.authFailed)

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
        const payload = JSON.parse(line.slice(5).trim())
        if (payload.type === 'status' && payload.text) message.info(payload.text, { duration: 2600 })
        if (payload.type === 'qr' && payload.image) platform.qr = payload.image
        if (payload.type === 'done') {
          if (!payload.ok) throw new Error(payload.error || copy.authFailed)
          message.success(copy.authDone)
          platform.authorized = true
          if (payload.account) platform.cfg.account = payload.account
          if (payload.account_data) platform.cfg.account_data = payload.account_data
          platform.qr = ''
          platform.authorizing = false
        }
      }
    }
    await load()
  } catch (error) {
    message.error(error.message || copy.authFailed)
  } finally {
    platform.authorizing = false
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
  align-items: stretch;
}

.platform-card {
  display: flex;
  flex-direction: column;
  min-height: 360px;
  padding: 16px;
}

.card-head,
.auth-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.card-foot {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: auto;
  padding-top: 16px;
}

.auth-row {
  margin-top: 16px;
}

.auth-actions {
  justify-content: flex-end;
}

.card-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
}

.mode-row {
  display: inline-flex;
  gap: 6px;
  margin-top: 14px;
  padding: 4px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--bg-input);
}

.mode-pill {
  min-height: 30px;
  padding: 0 12px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: var(--text-dim);
  cursor: pointer;
}

.mode-pill.active {
  background: var(--primary);
  color: #fff;
}

.api-note {
  align-items: flex-start;
  flex-direction: column;
  gap: 6px;
}

.platform-name {
  font-weight: 700;
}

.platform-meta,
.status,
.field span {
  color: var(--text-dim);
  font-size: 12px;
}

.dot {
  margin: 0 4px;
}

.qr-panel {
  display: grid;
  justify-items: center;
  gap: 10px;
  margin-top: 14px;
  padding: 14px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--bg-input);
  text-align: center;
}

.qr-title {
  font-weight: 700;
}

.qr-panel img {
  width: min(260px, 100%);
  border-radius: 12px;
  background: #fff;
}

.fields {
  display: grid;
  gap: 12px;
  margin: 16px 0;
}

.account-panel {
  gap: 10px;
  margin-top: 14px;
  padding: 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--bg-input);
}

.profile-panel {
  display: flex;
  align-items: center;
  gap: 12px;
}

.profile-avatar {
  width: 54px;
  height: 54px;
  border-radius: 18px;
  object-fit: cover;
  background: rgba(255, 255, 255, 0.08);
  flex-shrink: 0;
}

.profile-avatar-empty {
  display: grid;
  place-items: center;
  color: var(--text-dim);
  font-weight: 700;
}

.profile-main {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.account-title {
  font-size: 13px;
  font-weight: 700;
}

.profile-fields,
.account-grid {
  display: grid;
  gap: 8px;
}

.profile-fields {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.profile-field,
.account-item {
  display: grid;
  gap: 3px;
}

.profile-field span,
.account-item span {
  color: var(--text-dim);
  font-size: 12px;
}

.profile-field strong,
.account-item strong {
  overflow-wrap: anywhere;
  color: var(--text);
  font-size: 12px;
  font-weight: 600;
}

.field {
  display: grid;
  gap: 7px;
}

.field span {
  font-weight: 700;
}

.field input {
  width: 100%;
  min-height: 38px;
  padding: 0 11px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--bg-input);
  color: var(--text);
}

.status.ok {
  color: var(--success);
}

.status.warn {
  color: var(--warning, #d97706);
}

.account-panel-warn {
  border-color: rgba(217, 119, 6, 0.38);
}

.account-panel-info {
  border-color: rgba(59, 130, 246, 0.34);
}

.toggle {
  position: relative;
  display: inline-block;
  width: 42px;
  height: 24px;
  flex-shrink: 0;
}

.toggle input {
  opacity: 0;
  width: 0;
  height: 0;
}

.toggle span {
  position: absolute;
  inset: 0;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--bg-input);
}

.toggle span::before {
  content: "";
  position: absolute;
  top: 3px;
  left: 3px;
  width: 18px;
  height: 18px;
  border-radius: 999px;
  background: var(--text-dim);
  transition: transform .15s ease, background .15s ease;
}

.toggle input:checked + span {
  background: var(--primary);
  border-color: var(--primary);
}

.toggle input:checked + span::before {
  transform: translateX(18px);
  background: #fff;
}

@media (max-width: 900px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
