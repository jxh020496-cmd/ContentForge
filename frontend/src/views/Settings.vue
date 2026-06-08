<template>
  <div class="page">
    <div class="page-header">
      <div>
        <div class="page-title">{{ copy.pageTitle }}</div>
        <div class="page-sub">{{ copy.pageSub }}</div>
      </div>
    </div>

    <div class="sections">
      <section class="panel">
        <div class="panel-head">
          <div class="panel-title">{{ copy.aiProvider }}</div>
        </div>
        <div class="panel-body">
          <label class="field">
            <span>API Key</span>
            <div class="input-wrap">
              <input v-model="form.api_key" :type="showKey ? 'text' : 'password'" placeholder="sk-..." autocomplete="new-password" />
              <button class="plain-btn" type="button" @click="showKey = !showKey">{{ showKey ? copy.hide : copy.show }}</button>
            </div>
          </label>

          <label class="field">
            <span>{{ copy.baseUrl }}</span>
            <input v-model="form.base_url" placeholder="https://api.openai.com/v1" />
          </label>

          <div class="row2">
            <label class="field">
              <span>{{ copy.model }}</span>
              <input v-model="form.model" placeholder="gpt-4o" />
            </label>
            <label class="field">
              <span>{{ copy.apiFormat }}</span>
              <select v-model="form.api_format">
                <option value="openai">OpenAI</option>
                <option value="responses">Responses</option>
                <option value="anthropic">Anthropic</option>
              </select>
            </label>
          </div>

          <div class="save-row">
            <button class="btn btn-primary" type="button" :disabled="saving" @click="save">
              {{ saving ? copy.saving : copy.saveSettings }}
            </button>
            <transition name="fade">
              <span v-if="toastVisible" class="toast-ok">{{ copy.saved }}</span>
            </transition>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <div class="panel-title">{{ copy.account }}</div>
        </div>
        <div class="panel-body">
          <div class="account-row">
            <div class="avatar">A</div>
            <div>
              <div class="account-name">admin</div>
              <div class="account-role">{{ copy.admin }}</div>
            </div>
          </div>
          <label class="field">
            <span>{{ copy.password }}</span>
            <input type="password" :placeholder="copy.passwordDisabled" disabled />
          </label>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '@/api/index.js'

const copy = {
  pageTitle: '\u8bbe\u7f6e',
  pageSub: '\u914d\u7f6e AI \u63a5\u53e3\u3001\u6a21\u578b\u53c2\u6570\u548c\u8d26\u53f7\u4fe1\u606f\u3002',
  aiProvider: 'AI \u63a5\u53e3',
  hide: '\u9690\u85cf',
  show: '\u663e\u793a',
  baseUrl: '\u63a5\u53e3\u5730\u5740',
  model: '\u6a21\u578b',
  apiFormat: 'API \u683c\u5f0f',
  saving: '\u4fdd\u5b58\u4e2d',
  saveSettings: '\u4fdd\u5b58\u8bbe\u7f6e',
  saved: '\u5df2\u4fdd\u5b58',
  account: '\u8d26\u53f7',
  admin: '\u7ba1\u7406\u5458',
  password: '\u5bc6\u7801',
  passwordDisabled: '\u6f14\u793a\u6a21\u5f0f\u6682\u4e0d\u652f\u6301\u4fee\u6539\u5bc6\u7801',
  saveFailed: '\u8bbe\u7f6e\u4fdd\u5b58\u5931\u8d25\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5\u3002',
}

const form = ref({ api_key: '', base_url: '', model: '', api_format: 'openai' })
const saving = ref(false)
const toastVisible = ref(false)
const showKey = ref(false)
let toastTimer = null

async function load() {
  const { data } = await api.get('/settings')
  form.value = { ...form.value, ...data }
}

async function save() {
  if (saving.value) return
  saving.value = true
  try {
    await api.put('/settings', form.value)
    clearTimeout(toastTimer)
    toastVisible.value = true
    toastTimer = setTimeout(() => { toastVisible.value = false }, 2200)
  } catch {
    window.alert(copy.saveFailed)
  } finally {
    saving.value = false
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

.sections {
  display: grid;
  gap: 14px;
  max-width: 780px;
}

.panel {
  overflow: hidden;
}

.panel-head {
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
}

.panel-title {
  font-weight: 700;
}

.panel-body {
  display: grid;
  gap: 14px;
  padding: 16px;
}

.field {
  display: grid;
  gap: 7px;
}

.field span,
.account-role {
  color: var(--text-dim);
  font-size: 12px;
}

.field span {
  font-weight: 700;
}

.field input,
.field select {
  width: 100%;
  min-height: 38px;
  padding: 0 11px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--bg-input);
  color: var(--text);
}

.field input:focus,
.field select:focus {
  outline: none;
  border-color: var(--primary);
}

.field input:disabled {
  opacity: .55;
}

.input-wrap {
  display: flex;
  gap: 8px;
}

.input-wrap input {
  flex: 1;
}

.plain-btn {
  min-height: 38px;
  padding: 0 12px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--bg-input);
  color: var(--text-muted);
}

.row2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.save-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.toast-ok {
  color: var(--success);
  font-weight: 700;
}

.account-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.avatar {
  width: 42px;
  height: 42px;
  display: grid;
  place-items: center;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--bg-input);
  font-weight: 800;
}

.account-name {
  font-weight: 700;
}

@media (max-width: 720px) {
  .page {
    padding: 24px 18px;
  }

  .row2,
  .input-wrap {
    grid-template-columns: 1fr;
    flex-direction: column;
  }
}
</style>
