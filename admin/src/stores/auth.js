import { defineStore } from 'pinia'

import { authApi } from '@/api'
import { ADMIN_TOKEN_KEY } from '@/utils/constants'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem(ADMIN_TOKEN_KEY) || '',
    user: null,
    permissions: [],
    loaded: false,
  }),
  getters: {
    isLogin: (state) => Boolean(state.token),
    displayName: (state) => state.user?.display_name || state.user?.username || '管理员',
    rolesText: (state) => (state.user?.roles || []).join(', ') || '—',
    initial: (state) => {
      const name = state.user?.display_name || state.user?.username || '管'
      return name.slice(0, 1).toUpperCase()
    },
  },
  actions: {
    hasPerm(code) {
      if (!code) return true
      return this.permissions.includes(code)
    },
    async login(credentials) {
      const result = await authApi.login(credentials)
      this.token = result.access_token
      localStorage.setItem(ADMIN_TOKEN_KEY, this.token)
      if (result.user) {
        this.user = result.user
        this.permissions = result.user.permissions || []
        this.loaded = true
      } else {
        await this.loadMe()
      }
      return result
    },
    async loadMe() {
      const user = await authApi.me()
      this.user = user
      this.permissions = user.permissions || []
      this.loaded = true
      return user
    },
    async ensureLoaded() {
      if (!this.token || this.loaded) return
      await this.loadMe()
    },
    clearSession() {
      this.token = ''
      this.user = null
      this.permissions = []
      this.loaded = false
      localStorage.removeItem(ADMIN_TOKEN_KEY)
    },
    async logout() {
      try {
        await authApi.logout()
      } catch {
        // 本地登录态必须清理；后端 logout 失败不影响退出本地会话
      } finally {
        this.clearSession()
      }
    },
  },
})
