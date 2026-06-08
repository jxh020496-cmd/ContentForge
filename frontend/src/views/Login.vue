<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'

const router = useRouter()
const auth = useAuthStore()
const username = ref('admin')
const password = ref('admin123')
const error = ref('')
const loading = ref(false)

let canvas
let raf = 0

function resize() {
  if (!canvas) return
  canvas.width = window.innerWidth
  canvas.height = window.innerHeight
}

function draw() {
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.fillStyle = 'rgba(148,163,184,0.06)'
  for (let y = 0; y < canvas.height; y += 24) ctx.fillRect(0, y, canvas.width, 1)
  raf = requestAnimationFrame(draw)
}

onMounted(() => {
  canvas = document.getElementById('bg-canvas')
  resize()
  window.addEventListener('resize', resize)
  draw()
})

onUnmounted(() => {
  cancelAnimationFrame(raf)
  window.removeEventListener('resize', resize)
})

async function submit() {
  error.value = ''
  loading.value = true
  try {
    await auth.login(username.value, password.value)
    router.push('/dashboard')
  } catch (e) {
    error.value = e.response?.data?.error || '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <canvas id="bg-canvas" class="bg-canvas"></canvas>
    <section class="login-card">
      <div class="head">
        <div class="brand">ContentForge</div>
        <div class="sub">后台登录</div>
      </div>

      <form class="form" @submit.prevent="submit">
        <label class="field">
          <span>用户名</span>
          <input v-model="username" class="form-control" autocomplete="username" />
        </label>
        <label class="field">
          <span>密码</span>
          <input v-model="password" type="password" class="form-control" autocomplete="current-password" />
        </label>
        <div v-if="error" class="error">{{ error }}</div>
        <button class="btn btn-primary submit" type="submit" :disabled="loading">
          {{ loading ? '登录中' : '登录' }}
        </button>
      </form>
    </section>
  </div>
</template>

<style scoped>
.login-page {
  position: relative;
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  background: var(--bg);
}

.bg-canvas {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.login-card {
  position: relative;
  z-index: 1;
  width: min(400px, 100%);
  padding: 26px;
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  background: var(--bg-card);
  box-shadow: var(--shadow);
}

.head {
  margin-bottom: 20px;
}

.brand {
  font-size: 24px;
  font-weight: 800;
}

.sub {
  margin-top: 4px;
  color: var(--text-dim);
}

.form,
.field {
  display: grid;
  gap: 8px;
}

.form {
  gap: 14px;
}

.field span {
  color: var(--text-dim);
  font-size: 12px;
  font-weight: 700;
}

.error {
  padding: 10px 12px;
  border-radius: var(--radius);
  color: var(--danger);
  background: rgba(223, 118, 108, 0.12);
  border: 1px solid rgba(223, 118, 108, 0.2);
}

.submit {
  width: 100%;
}
</style>
