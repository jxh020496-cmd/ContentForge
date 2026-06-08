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

    <div class="scheduler-layout">
      <section class="panel composer">
        <div class="panel-head">
          <div>
            <div class="panel-title">{{ editingId ? copy.editTask : copy.newTask }}</div>
            <div class="panel-sub">{{ copy.formHint }}</div>
          </div>
        </div>

        <div class="form-grid">
          <label class="field">
            <span>{{ copy.taskName }}</span>
            <input v-model.trim="form.name" class="form-control" :placeholder="copy.taskNamePlaceholder" />
          </label>

          <label class="field">
            <span>{{ copy.frequency }}</span>
            <select v-model="form.frequency" class="form-control">
              <option value="daily">{{ copy.daily }}</option>
              <option value="weekly">{{ copy.weekly }}</option>
              <option value="monthly">{{ copy.monthly }}</option>
            </select>
          </label>

          <label class="field">
            <span>{{ copy.runTime }}</span>
            <input v-model="form.run_time" class="form-control" type="time" />
          </label>

          <label v-if="form.frequency === 'weekly'" class="field">
            <span>{{ copy.weekDay }}</span>
            <select v-model.number="form.day_of_week" class="form-control">
              <option v-for="day in weekDays" :key="day.value" :value="day.value">{{ day.label }}</option>
            </select>
          </label>

          <label v-if="form.frequency === 'monthly'" class="field">
            <span>{{ copy.monthDay }}</span>
            <input v-model.number="form.day_of_month" class="form-control" type="number" min="1" max="31" />
          </label>
        </div>

        <label class="field prompt-field">
          <span>{{ copy.prompt }}</span>
          <textarea v-model.trim="form.prompt" class="form-control prompt" :placeholder="copy.promptPlaceholder"></textarea>
        </label>

        <div class="platform-picker">
          <div class="field-label">{{ copy.platforms }}</div>
          <div class="platform-list">
            <label v-for="platform in enabledPlatforms" :key="platform.key" class="platform-chip" :class="{ checked: form.platforms.includes(platform.key) }">
              <input v-model="form.platforms" type="checkbox" :value="platform.key" />
              <span>{{ platform.name }}</span>
            </label>
          </div>
        </div>

        <label class="enable-row">
          <input v-model="form.enabled" type="checkbox" />
          <span>{{ copy.enabled }}</span>
        </label>

        <div class="form-actions">
          <button class="btn btn-primary" type="button" :disabled="saving" @click="saveTask">
            {{ saving ? copy.saving : (editingId ? copy.saveChanges : copy.createTask) }}
          </button>
          <button class="btn btn-ghost" type="button" @click="resetForm">{{ copy.reset }}</button>
        </div>
      </section>

      <section class="task-column">
        <div v-if="!tasks.length" class="panel empty-card">{{ copy.empty }}</div>

        <article v-for="task in tasks" :key="task.id" class="panel task-card">
          <div class="task-top">
            <div>
              <div class="task-title">{{ task.name }}</div>
              <div class="task-meta">
                {{ frequencyName(task) }} / {{ task.run_time }}
                <span v-if="task.frequency === 'weekly'"> / {{ weekDayName(task.day_of_week) }}</span>
                <span v-if="task.frequency === 'monthly'"> / {{ task.day_of_month }} {{ copy.day }}</span>
              </div>
            </div>
            <span class="status-pill" :class="{ off: !task.enabled }">{{ task.enabled ? copy.enabledShort : copy.disabledShort }}</span>
          </div>

          <div class="task-prompt">{{ task.prompt }}</div>

          <div class="task-grid">
            <div>
              <span>{{ copy.nextRun }}</span>
              <strong>{{ task.next_run_at || '--' }}</strong>
            </div>
            <div>
              <span>{{ copy.lastRun }}</span>
              <strong>{{ task.last_run_at || '--' }}</strong>
            </div>
            <div>
              <span>{{ copy.lastStatus }}</span>
              <strong>{{ statusName(task.last_status) }}</strong>
            </div>
          </div>

          <div class="task-platforms">
            <span v-for="platform in task.platforms" :key="platform">{{ platformName(platform) }}</span>
          </div>

          <div v-if="task.runs?.length" class="run-list">
            <div v-for="run in task.runs" :key="run.id" class="run-item">
              <span class="run-status" :class="run.status">{{ statusName(run.status) }}</span>
              <span>{{ run.article_title || run.message }}</span>
              <small>{{ run.finished_at || run.started_at }}</small>
            </div>
          </div>

          <div class="task-actions">
            <button class="btn btn-primary btn-sm" type="button" :disabled="runningIds[task.id]" @click="runNow(task)">
              {{ runningIds[task.id] ? copy.running : copy.runNow }}
            </button>
            <button class="btn btn-ghost btn-sm" type="button" @click="editTask(task)">{{ copy.edit }}</button>
            <button class="btn btn-ghost btn-sm" type="button" @click="toggleTask(task)">
              {{ task.enabled ? copy.disable : copy.enable }}
            </button>
            <button class="btn btn-ghost btn-sm danger" type="button" @click="removeTask(task)">{{ copy.delete }}</button>
          </div>
        </article>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import api from '@/api/index.js'
import { message } from '@/utils/message.js'

const copy = {
  pageTitle: '\u5b9a\u65f6\u4efb\u52a1',
  pageSub: '\u8bbe\u7f6e\u6bcf\u5929\u3001\u6bcf\u5468\u6216\u6bcf\u6708\u81ea\u52a8\u751f\u6210\u6587\u7ae0\u5e76\u53d1\u5e03\u5230\u6307\u5b9a\u5e73\u53f0\u3002',
  refresh: '\u5237\u65b0',
  loading: '\u52a0\u8f7d\u4e2d',
  newTask: '\u65b0\u5efa\u4efb\u52a1',
  editTask: '\u7f16\u8f91\u4efb\u52a1',
  formHint: '\u5230\u70b9\u540e\u4f1a\u5148 AI \u751f\u6210\u6587\u7ae0\uff0c\u518d\u8c03\u7528\u5df2\u6388\u6743\u5e73\u53f0\u53d1\u5e03\u3002',
  taskName: '\u4efb\u52a1\u540d\u79f0',
  taskNamePlaceholder: '\u4f8b\u5982\uff1a\u6bcf\u65e5\u884c\u4e1a\u70ed\u70b9',
  frequency: '\u9891\u7387',
  daily: '\u6bcf\u5929',
  weekly: '\u6bcf\u5468',
  monthly: '\u6bcf\u6708',
  runTime: '\u6267\u884c\u65f6\u95f4',
  weekDay: '\u661f\u671f',
  monthDay: '\u6bcf\u6708\u51e0\u53f7',
  day: '\u53f7',
  prompt: '\u751f\u6210\u63d0\u793a\u8bcd',
  promptPlaceholder: '\u5199\u6e05\u9009\u9898\u3001\u8bfb\u8005\u3001\u98ce\u683c\u3001\u5b57\u6570\u548c\u9700\u8981\u5e26\u4e0a\u7684\u89c2\u70b9\u3002',
  platforms: '\u53d1\u5e03\u5e73\u53f0',
  enabled: '\u542f\u7528\u8be5\u4efb\u52a1',
  enabledShort: '\u542f\u7528',
  disabledShort: '\u505c\u7528',
  saving: '\u4fdd\u5b58\u4e2d',
  saveChanges: '\u4fdd\u5b58\u4fee\u6539',
  createTask: '\u521b\u5efa\u4efb\u52a1',
  reset: '\u6e05\u7a7a',
  empty: '\u8fd8\u6ca1\u6709\u5b9a\u65f6\u4efb\u52a1\uff0c\u5148\u5728\u5de6\u4fa7\u521b\u5efa\u4e00\u4e2a\u3002',
  nextRun: '\u4e0b\u6b21\u6267\u884c',
  lastRun: '\u4e0a\u6b21\u6267\u884c',
  lastStatus: '\u4e0a\u6b21\u72b6\u6001',
  runNow: '\u7acb\u5373\u6267\u884c',
  running: '\u6267\u884c\u4e2d',
  edit: '\u7f16\u8f91',
  enable: '\u542f\u7528',
  disable: '\u505c\u7528',
  delete: '\u5220\u9664',
  saveDone: '\u4efb\u52a1\u5df2\u4fdd\u5b58',
  runDone: '\u4efb\u52a1\u6267\u884c\u5b8c\u6210',
  deleteDone: '\u4efb\u52a1\u5df2\u5220\u9664',
  required: '\u8bf7\u586b\u5199\u63d0\u793a\u8bcd\u5e76\u9009\u62e9\u5e73\u53f0',
}

const weekDays = [
  { value: 1, label: '\u5468\u4e00' },
  { value: 2, label: '\u5468\u4e8c' },
  { value: 3, label: '\u5468\u4e09' },
  { value: 4, label: '\u5468\u56db' },
  { value: 5, label: '\u5468\u4e94' },
  { value: 6, label: '\u5468\u516d' },
  { value: 7, label: '\u5468\u65e5' },
]

const tasks = ref([])
const platforms = ref([])
const loading = ref(false)
const saving = ref(false)
const editingId = ref(null)
const runningIds = ref({})

const defaultForm = () => ({
  name: '',
  prompt: '',
  platforms: [],
  frequency: 'daily',
  run_time: '09:00',
  day_of_week: 1,
  day_of_month: 1,
  enabled: true,
})

const form = ref(defaultForm())
const enabledPlatforms = computed(() => platforms.value.filter((platform) => !!platform.enabled))

function platformName(key) {
  return platforms.value.find((item) => item.key === key)?.name || key
}

function weekDayName(value) {
  return weekDays.find((item) => item.value === Number(value))?.label || ''
}

function frequencyName(task) {
  return { daily: copy.daily, weekly: copy.weekly, monthly: copy.monthly }[task.frequency] || task.frequency
}

function statusName(status) {
  return {
    success: '\u6210\u529f',
    failed: '\u5931\u8d25',
    partial_failed: '\u90e8\u5206\u5931\u8d25',
    running: '\u6267\u884c\u4e2d',
  }[status] || '--'
}

async function load() {
  loading.value = true
  try {
    const { data } = await api.get('/scheduled-tasks')
    tasks.value = data.tasks || []
    platforms.value = data.platforms || []
  } finally {
    loading.value = false
  }
}

function resetForm() {
  editingId.value = null
  form.value = defaultForm()
}

function payload() {
  return {
    ...form.value,
    enabled: form.value.enabled ? 1 : 0,
    day_of_week: Number(form.value.day_of_week) || 1,
    day_of_month: Number(form.value.day_of_month) || 1,
  }
}

async function saveTask() {
  if (!form.value.prompt || !form.value.platforms.length) {
    message.warning(copy.required)
    return
  }
  saving.value = true
  try {
    if (editingId.value) {
      await api.put(`/scheduled-tasks/${editingId.value}`, payload())
    } else {
      await api.post('/scheduled-tasks', payload())
    }
    message.success(copy.saveDone)
    resetForm()
    await load()
  } catch (error) {
    message.error(error?.response?.data?.error || error?.message)
  } finally {
    saving.value = false
  }
}

function editTask(task) {
  editingId.value = task.id
  form.value = {
    name: task.name || '',
    prompt: task.prompt || '',
    platforms: [...(task.platforms || [])],
    frequency: task.frequency || 'daily',
    run_time: task.run_time || '09:00',
    day_of_week: Number(task.day_of_week) || 1,
    day_of_month: Number(task.day_of_month) || 1,
    enabled: !!task.enabled,
  }
}

async function toggleTask(task) {
  await api.put(`/scheduled-tasks/${task.id}`, { ...task, enabled: task.enabled ? 0 : 1 })
  await load()
}

async function removeTask(task) {
  await api.delete(`/scheduled-tasks/${task.id}`)
  message.success(copy.deleteDone)
  await load()
}

async function runNow(task) {
  runningIds.value = { ...runningIds.value, [task.id]: true }
  try {
    await api.post(`/scheduled-tasks/${task.id}/run`)
    message.success(copy.runDone)
    await load()
  } catch (error) {
    message.error(error?.response?.data?.error || error?.response?.data?.message || error?.message)
    await load()
  } finally {
    const next = { ...runningIds.value }
    delete next[task.id]
    runningIds.value = next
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

.scheduler-layout {
  display: grid;
  grid-template-columns: minmax(360px, 430px) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.composer,
.task-card,
.empty-card {
  padding: 16px;
}

.panel-head {
  margin-bottom: 14px;
}

.panel-title,
.task-title {
  font-weight: 800;
}

.panel-sub,
.task-meta,
.field span,
.field-label,
.task-grid span,
.run-item small {
  color: var(--text-dim);
  font-size: 12px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.field,
.prompt-field {
  display: grid;
  gap: 6px;
}

.prompt-field,
.platform-picker,
.enable-row,
.form-actions {
  margin-top: 12px;
}

.prompt {
  min-height: 150px;
  padding: 11px;
  resize: vertical;
}

.platform-list,
.task-platforms,
.task-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.platform-chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 32px;
  padding: 0 10px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: var(--bg-input);
  color: var(--text-muted);
}

.platform-chip.checked {
  color: var(--text);
  border-color: var(--primary);
  background: var(--primary-soft);
}

.enable-row {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--text-muted);
}

.task-column {
  display: grid;
  gap: 12px;
}

.task-top {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.task-prompt {
  margin-top: 12px;
  padding: 12px;
  border-radius: var(--radius);
  background: var(--bg-input);
  color: var(--text-muted);
}

.task-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-top: 12px;
}

.task-grid div {
  padding: 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
}

.task-grid strong,
.task-grid span {
  display: block;
}

.task-platforms {
  margin-top: 12px;
}

.task-platforms span,
.status-pill,
.run-status {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0 8px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: 12px;
  font-weight: 800;
}

.status-pill.off {
  background: rgba(148, 163, 184, 0.12);
  color: var(--text-dim);
}

.run-list {
  display: grid;
  gap: 7px;
  margin-top: 12px;
}

.run-item {
  display: grid;
  grid-template-columns: auto 1fr auto;
  gap: 8px;
  align-items: center;
  color: var(--text-muted);
}

.run-status.failed,
.run-status.partial_failed {
  background: rgba(223, 118, 108, 0.14);
  color: var(--danger);
}

.run-status.success {
  background: rgba(119, 199, 142, 0.14);
  color: var(--success);
}

.task-actions {
  margin-top: 14px;
}

.danger {
  color: var(--danger);
}

.empty-card {
  color: var(--text-dim);
  text-align: center;
}

@media (max-width: 1060px) {
  .scheduler-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 720px) {
  .page {
    padding: 24px 18px;
  }

  .form-grid,
  .task-grid,
  .run-item {
    grid-template-columns: 1fr;
  }
}
</style>
