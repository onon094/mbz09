import { defineStore } from 'pinia'

import { adminMenu, filterMenuByPermissions } from '@/config/adminMenu'
import { permissionsOfRoles } from '@/config/roles'

import { useAuthStore } from './auth'

/**
 * 权限派生状态。前端权限只影响菜单/按钮/路由展示，
 * 真实访问权限一律由后端校验。
 */
export const usePermissionsStore = defineStore('permissions', {
  getters: {
    permissionSet() {
      const auth = useAuthStore()
      // 后端 /auth/me 的 permissions 优先（数据库是唯一事实来源），
      // 前端 roles→权限映射只在离线/Mock 时兜底，避免两边权限码漂移。
      const backend = auth.backendPermissions
      if (backend.length) return backend
      return permissionsOfRoles(auth.roles)
    },

    permissions() {
      return this.permissionSet
    },

    hasAny() {
      return (codes = []) => {
        if (!codes.length) return true
        const set = new Set(this.permissionSet)
        return codes.some((code) => set.has(code))
      }
    },

    hasAll() {
      return (codes = []) => {
        if (!codes.length) return true
        const set = new Set(this.permissionSet)
        return codes.every((code) => set.has(code))
      }
    },

    can() {
      return (code) => this.permissionSet.includes(code)
    },

    /** 后台菜单按权限过滤，不允许的条目不渲染。 */
    visibleAdminMenu() {
      return filterMenuByPermissions(adminMenu, (codes) => this.hasAny(codes))
    },
  },
})
