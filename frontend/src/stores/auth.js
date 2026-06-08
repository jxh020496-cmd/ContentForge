import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import api from '../api/index.js'

export const useAuthStore = defineStore('auth', () => {
  const isLoggedIn = ref(false)
  const username = ref('')

  async function checkAuth() {
    try {
      const res = await api.get('/me')
      isLoggedIn.value = res.data.logged_in
      username.value = res.data.username || 'admin'
    } catch {
      isLoggedIn.value = false
    }
  }

  async function login(uname, password) {
    await api.post('/login', { username: uname, password })
    isLoggedIn.value = true
    username.value = uname
  }

  async function logout() {
    try { await api.post('/logout') } catch {}
    isLoggedIn.value = false
    username.value = ''
  }

  return { isLoggedIn, username, checkAuth, login, logout }
})
