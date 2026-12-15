import { defineStore } from 'pinia'
import { healthApi } from '@/api'

export const useAppStore = defineStore('app', {
  state: () => ({
    appName: '马帮智 AI 平台',
    version: '',
    env: '',
    healthy: null,
    loading: false,
  }),
  actions: {
    async checkHealth() {
      this.loading = true
      try {
        const data = await healthApi.ping()
        this.healthy = data.status === 'ok'
        this.version = data.version
        this.env = data.env
      } catch {
        this.healthy = false
      } finally {
        this.loading = false
      }
    },
  },
})
