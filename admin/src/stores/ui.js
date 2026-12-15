import { defineStore } from 'pinia'

import { ADMIN_SIDEBAR_KEY, ADMIN_THEME_KEY } from '@/utils/constants'

export const useUiStore = defineStore('ui', {
  state: () => ({
    theme: localStorage.getItem(ADMIN_THEME_KEY) || 'dark',
    collapsed: localStorage.getItem(ADMIN_SIDEBAR_KEY) === '1',
    tabs: [],
  }),
  actions: {
    applyTheme() {
      document.documentElement.classList.toggle('dark', this.theme === 'dark')
    },
    toggleTheme() {
      this.theme = this.theme === 'dark' ? 'light' : 'dark'
      localStorage.setItem(ADMIN_THEME_KEY, this.theme)
      this.applyTheme()
    },
    toggleCollapse() {
      this.collapsed = !this.collapsed
      localStorage.setItem(ADMIN_SIDEBAR_KEY, this.collapsed ? '1' : '0')
    },
    addTab(route) {
      if (!route.name || route.meta?.public) return
      const title = route.meta?.title || String(route.name)
      const existing = this.tabs.find((tab) => tab.name === route.name)
      if (existing) {
        existing.path = route.fullPath
        existing.title = title
        return
      }
      this.tabs.push({
        name: route.name,
        path: route.fullPath,
        title,
        icon: route.meta?.icon || '',
      })
    },
    removeTab(name) {
      const index = this.tabs.findIndex((tab) => tab.name === name)
      if (index < 0) return null
      this.tabs.splice(index, 1)
      return this.tabs[index] || this.tabs[index - 1] || null
    },
    resetTabs() {
      this.tabs = []
    },
  },
})
