import { defineStore } from 'pinia'

import { healthApi } from '@/api'
import { API_MODE } from '@/mocks'

/**
 * 平台运行状态（health 是当前唯一真实接口）。
 * 失败时保留错误对象供 ErrorState 展示，不静默降级。
 */
export const useAppStore = defineStore('app', {
  state: () => ({
    appName: '码帮智 AI',
    mode: API_MODE,
    version: '',
    env: '',
    health: null,
    healthError: null,
    loading: false,
  }),

  getters: {
    healthy: (state) => (state.health ? state.health.status === 'ok' : null),
    statusText: (state) => {
      if (state.loading && !state.health) return '检测中'
      if (state.healthError) return '不可达'
      if (!state.health) return '未检测'
      return state.health.status === 'ok' ? '正常' : '异常'
    },
  },

  actions: {
    async checkHealth() {
      this.loading = true
      this.healthError = null
      try {
        const data = await healthApi.ping()
        this.health = data
        this.version = data?.version || ''
        this.env = data?.env || ''
      } catch (error) {
        this.health = null
        this.healthError = error
      } finally {
        this.loading = false
      }
    },
  },
})
