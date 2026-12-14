import { defineStore } from 'pinia'

/** 纯 UI 状态：移动端导航、后台侧栏折叠。不存业务数据。 */
export const useUiStore = defineStore('ui', {
  state: () => ({
    mobileNavOpen: false,
    adminSidebarCollapsed: false,
    salesWidgetOpen: false,
  }),

  actions: {
    toggleMobileNav(value) {
      this.mobileNavOpen = typeof value === 'boolean' ? value : !this.mobileNavOpen
    },

    closeMobileNav() {
      this.mobileNavOpen = false
    },

    toggleAdminSidebar() {
      this.adminSidebarCollapsed = !this.adminSidebarCollapsed
    },

    setSalesWidgetOpen(value) {
      this.salesWidgetOpen = Boolean(value)
    },
  },
})
