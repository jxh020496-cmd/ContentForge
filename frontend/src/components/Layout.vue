<template>
  <div class="layout-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">CF</div>
        <div>
          <div class="brand-name">ContentForge</div>
          <div class="brand-sub">{{ copy.brandSub }}</div>
        </div>
      </div>

      <nav class="nav">
        <RouterLink v-for="item in navItems" :key="item.to" :to="item.to" class="nav-item">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" v-html="item.icon"></svg>
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>

      <div class="userbar">
        <div class="user">
          <div class="avatar">{{ initials }}</div>
          <div class="user-copy">
            <div class="username">{{ displayName }}</div>
            <div class="role">{{ copy.role }}</div>
          </div>
        </div>
        <div class="user-actions">
          <button class="icon-btn" type="button" @click="toggleTheme">{{ isDark ? copy.light : copy.dark }}</button>
          <button class="icon-btn" type="button" @click="logout">{{ copy.logout }}</button>
        </div>
      </div>
    </aside>

    <main class="main">
      <RouterView />
    </main>

    <AgentPanel />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth.js'
import AgentPanel from './AgentPanel.vue'

const router = useRouter()
const auth = useAuthStore()
const isDark = ref(true)

const copy = {
  brandSub: '\u5185\u5bb9\u53d1\u5e03\u540e\u53f0',
  role: '\u7ba1\u7406\u5458',
  light: '\u6d45\u8272',
  dark: '\u6df1\u8272',
  logout: '\u9000\u51fa',
}

const displayName = computed(() => auth.username || 'admin')
const initials = computed(() => displayName.value.slice(0, 1).toUpperCase())

const navItems = [
  { to: '/dashboard', label: '\u4eea\u8868\u76d8', icon: '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/>' },
  { to: '/articles', label: '\u6587\u7ae0\u7ba1\u7406', icon: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>' },
  { to: '/platforms', label: '\u5e73\u53f0\u7ba1\u7406', icon: '<circle cx="12" cy="12" r="9"/><line x1="3" y1="12" x2="21" y2="12"/>' },
  { to: '/platform-status', label: '\u5e73\u53f0\u72b6\u6001', icon: '<rect x="3" y="4" width="18" height="14" rx="2"/><path d="M8 21h8"/><path d="M12 18v3"/>' },
  { to: '/scheduled-tasks', label: '\u5b9a\u65f6\u4efb\u52a1', icon: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>' },
  { to: '/stats', label: '\u6570\u636e\u7edf\u8ba1', icon: '<line x1="6" y1="20" x2="6" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="18" y1="20" x2="18" y2="14"/>' },
  { to: '/settings', label: '\u7cfb\u7edf\u8bbe\u7f6e', icon: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.84l.05.05a2 2 0 1 1-2.83 2.83l-.05-.05a1.7 1.7 0 0 0-1.84-.34 1.7 1.7 0 0 0-1.03 1.56V21a2 2 0 1 1-4 0v-.08a1.7 1.7 0 0 0-1.03-1.56 1.7 1.7 0 0 0-1.84.34l-.05.05A2 2 0 1 1 3.34 16.9l.05-.05A1.7 1.7 0 0 0 3.73 15a1.7 1.7 0 0 0-1.57-1.03H2a2 2 0 1 1 0-4h.08A1.7 1.7 0 0 0 3.65 8.4a1.7 1.7 0 0 0-.34-1.84l-.05-.05A2 2 0 0 1 6.1 3.68l.05.05a1.7 1.7 0 0 0 1.84.34h.01A1.7 1.7 0 0 0 9.03 2.5V2a2 2 0 1 1 4 0v.08a1.7 1.7 0 0 0 1.03 1.56 1.7 1.7 0 0 0 1.84-.34l.05-.05a2 2 0 1 1 2.83 2.83l-.05.05a1.7 1.7 0 0 0-.34 1.84v.01A1.7 1.7 0 0 0 21.5 10H22a2 2 0 1 1 0 4h-.08A1.7 1.7 0 0 0 20.35 15z"/>' },
]

onMounted(() => {
  const saved = localStorage.getItem('theme')
  isDark.value = saved !== 'light'
  document.documentElement.setAttribute('data-theme', isDark.value ? 'dark' : 'light')
})

function toggleTheme() {
  isDark.value = !isDark.value
  const next = isDark.value ? 'dark' : 'light'
  document.documentElement.setAttribute('data-theme', next)
  localStorage.setItem('theme', next)
}

async function logout() {
  await auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout-shell {
  display: flex;
  height: 100vh;
  min-height: 100vh;
  overflow: hidden;
}

.sidebar {
  width: var(--sidebar-w);
  height: 100vh;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  padding: 18px 14px;
  background: var(--bg-card);
  border-right: 1px solid var(--border);
  overflow: hidden;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 4px 18px;
  border-bottom: 1px solid var(--border);
}

.brand-mark {
  width: 38px;
  height: 38px;
  display: grid;
  place-items: center;
  border-radius: var(--radius);
  color: #fff;
  background: var(--primary);
  font-weight: 800;
}

.brand-name {
  font-weight: 700;
}

.brand-sub,
.role {
  color: var(--text-dim);
  font-size: 12px;
}

.nav {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  padding-top: 16px;
  overflow: hidden;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 38px;
  padding: 0 11px;
  border-radius: var(--radius);
  color: var(--text-muted);
}

.nav-item:hover {
  color: var(--text);
  background: rgba(148, 163, 184, 0.08);
}

.nav-item.router-link-active {
  color: #fff;
  background: var(--primary);
}

.userbar {
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid var(--border);
}

.user {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.avatar {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
  border-radius: var(--radius);
  background: var(--bg-input);
  color: var(--text);
  border: 1px solid var(--border);
}

.user-copy {
  min-width: 0;
}

.username {
  font-weight: 600;
}

.user-actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}

.icon-btn {
  flex: 1;
  min-height: 32px;
  border-radius: var(--radius);
  color: var(--text-muted);
  background: var(--bg-input);
  border: 1px solid var(--border);
  font-size: 12px;
}

.main {
  flex: 1;
  height: 100vh;
  min-width: 0;
  overflow: auto;
}

@media (max-width: 960px) {
  .layout-shell {
    flex-direction: column;
    height: auto;
    overflow: visible;
  }

  .sidebar {
    width: 100%;
    height: auto;
    overflow: visible;
  }

  .nav {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    overflow: visible;
  }

  .main {
    height: auto;
    overflow: visible;
  }
}

@media (max-width: 640px) {
  .nav {
    grid-template-columns: 1fr;
  }
}
</style>
