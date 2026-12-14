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
 * 页面分工（2026-12-12 裁决）：
 * - `/` 是登录前的公开展示页，已登录用户不需要再看一次，直接送 `/home`；
 * - `/home` 是登录后的个人主页，未登录访问回 `/login` 并带回跳地址；
 * - 登录只有一个入口：`/login`（原平台账号），后台未登录也回该页。
 */
export function setupRouterGuards(router) {
  router.beforeEach((to) => {
    const auth = useAuthStore()

    // 已登录还去公开页/登录页：按身份分流，避免「登录了却停在落地页」。
    if (to.name === 'landing' && auth.isAuthenticated) {
      return auth.isBackoffice ? { name: 'admin-dashboard' } : { name: 'home' }
    }

    // 平台凭证过期时本站 JWT 仍然有效，允许显式重新登录恢复授权。
    const reauth = to.name === 'login' && to.query.reauth === '1'
    if (to.meta.guestOnly && auth.isAuthenticated && !reauth) {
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
