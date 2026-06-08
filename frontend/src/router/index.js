import { createRouter, createWebHashHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'

const routes = [
  { path: '/login', component: () => import('../views/Login.vue') },
  {
    path: '/',
    component: () => import('../components/Layout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', component: () => import('../views/Dashboard.vue') },
      { path: 'articles',  component: () => import('../views/Articles.vue') },
      { path: 'articles/new', component: () => import('../views/ArticleEditor.vue') },
      { path: 'articles/:id/edit', component: () => import('../views/ArticleEditor.vue') },
      { path: 'platforms', component: () => import('../views/Platforms.vue') },
      { path: 'platform-status', component: () => import('../views/PlatformStatus.vue') },
      { path: 'scheduled-tasks', component: () => import('../views/ScheduledTasks.vue') },
      { path: 'stats',     component: () => import('../views/Stats.vue') },
      { path: 'settings',  component: () => import('../views/Settings.vue') },
    ]
  }
]

const router = createRouter({ history: createWebHashHistory(), routes })

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.isLoggedIn) await auth.checkAuth()
  if (to.meta.requiresAuth && !auth.isLoggedIn) return '/login'
  if (to.path === '/login' && auth.isLoggedIn) return '/dashboard'
})

export default router
