import { useAuthStore, usePermissionsStore } from '@/stores'

export const APP_TITLE = '码帮智 AI'

export function documentTitleFor(route) {
  const title = route?.meta?.title
  return title ? `${title} · ${APP_TITLE}` : APP_TITLE
}

/**
 * 路由守卫只负责体验层（跳转、菜单、按钮展示）。
 * 真实课程权限与后台权限必须由后端校验。
 *
 * 登录只有一个入口：/login（原平台账号）。后台未登录也回该页，并带上回跳地址。
 */
export function setupRouterGuards(router) {
  router.beforeEach((to) => {
    const auth = useAuthStore()

    if (to.meta.guestOnly && auth.isAuthenticated) {
      return auth.isBackoffice ? { name: 'admin-dashboard' } : { name: 'home' }
    }

    if (to.meta.requiresAuth && !auth.isAuthenticated) {
      return { name: 'login', query: { redirect: to.fullPath } }
    }

    if (to.meta.requiresBackoffice) {
      if (!auth.isAuthenticated) {
        return { name: 'login', query: { redirect: to.fullPath, backoffice: '1' } }
      }
      if (!auth.isBackoffice) {
        return { name: 'forbidden' }
      }
      const required = to.meta.permissions || []
      if (required.length) {
        const permissions = usePermissionsStore()
        if (!permissions.hasAny(required)) {
          return { name: 'forbidden' }
        }
      }
    }

    return true
  })

  router.afterEach((to) => {
    if (typeof document !== 'undefined') {
      document.title = documentTitleFor(to)
    }
  })
}
