import { defineStore } from 'pinia'

import { useLearningStore } from './learning'
import { authApi } from '@/api'
import { authStorage } from '@/api/authStorage'
import { PLATFORM_LIVE } from '@/config/endpoints'
import { BACKOFFICE_ROLES, ROLE_LABELS } from '@/config/roles'

const MOCK_TOKEN_PREFIX = 'mock.'

/**
 * 认证状态。
 *
 * 登录链路：原平台账号 → 本站 `/auth/login`（后端代调平台核实）→ 本站 JWT。
 * 本平台**没有独立账号**，不做注册、绑定与找回密码；资料（昵称/头像/手机号）来自平台。
 *
 * 这里有两个容易混淆的模式开关，语义必须区分开：
 * - PLATFORM_LIVE：登录与课程是否直连老师平台（config/endpoints.js）
 * - API_MODE：本系统后端业务是否走 Mock（mocks/index.js）
 * 页面上说的「演示模式」只应取决于前者，
 * 否则会出现「显示演示身份、实际却请求真实平台」的错位。
 */
export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: authStorage.getToken(),
    user: null,
    mode: PLATFORM_LIVE ? 'live' : 'mock',
    loading: false,
    restoring: false,
    error: null,
  }),

  getters: {
    /** 登录是否处于演示（Mock）模式：仅当未直连平台时成立。 */
    isMockMode: () => !PLATFORM_LIVE,

    isAuthenticated: (state) => Boolean(state.token),

    /** 仅当 mock 模式且 token 带 mock. 前缀时成立。 */
    isMockSession: (state) =>
      !PLATFORM_LIVE && String(state.token || '').startsWith(MOCK_TOKEN_PREFIX),

    roles: (state) => state.user?.roles || [],

    displayName: (state) => state.user?.displayName || state.user?.username || '未登录',

    account: (state) => state.user?.username || '',

    roleLabel() {
      // 平台账号默认是学员；roles 为空多为权限数据未就绪，展示「学员」而不是
      // 「未授权角色」——后者会让用户以为账号没登录成功。
      return ROLE_LABELS[this.roles[0]] || '学员'
    },

    isBackoffice() {
      return this.roles.some((role) => BACKOFFICE_ROLES.includes(role))
    },

    /** 后端 /auth/me 返回的权限码：后台菜单与按钮的真实依据。 */
    backendPermissions: (state) => state.user?.permissions || [],
  },

  actions: {
    setSession({ token, user }) {
      // 登录和换号必须失效旧请求，即使上一页仍在加载公开目录。
      useLearningStore().reset()
      this.token = token || null
      this.user = user || null
      if (token) authStorage.setToken(token)
      else authStorage.clearToken()
    },

    setUser(user) {
      this.user = user || null
    },

    /**
     * 使用原平台账号登录。
     * 失败时抛出已归一化的错误对象，由页面展示，不在此吞掉异常。
     */
    async login(credentials) {
      this.loading = true
      this.error = null
      try {
        const { token, user } = await authApi.login(credentials)
        this.setSession({ token, user })
        return user
      } catch (error) {
        this.error = error
        throw error
      } finally {
        this.loading = false
      }
    },

    /**
     * 刷新页面后按已有 token 拉取用户。
     *
     * 注意平台接口的语义：未登录/凭证失效时 `getMemberInfo` 仍返回 code 20000，
     * 只是 `userInfo` 为 null。因此「拿到空 user」等同于会话失效，必须登出，
     * 否则界面会停在「已登录但无身份」的中间态。
     */
    async restore() {
      if (!this.token) return null
      this.restoring = true
      try {
        const { user } = await authApi.profile()
        if (!user) {
          this.logout()
          return null
        }
        this.setUser(user)
        return user
      } catch {
        this.logout()
        return null
      } finally {
        this.restoring = false
      }
    },

    /**
     * 仅用于本地演示的身份快捷登录，直连平台时调用无效。
     * 用于在无法连接平台的情况下查看不同角色的菜单与权限展示。
     */
    applyMockLogin(role) {
      if (PLATFORM_LIVE || !ROLE_LABELS[role]) return
      this.setSession({
        token: `${MOCK_TOKEN_PREFIX}${role}`,
        user: {
          userId: `mock-${role}`,
          username: `demo-${role}`,
          displayName: `演示${ROLE_LABELS[role]}`,
          roles: [role],
        },
      })
    },

    async logout() {
      // 主动登出时通知后端清理会话；失败不影响本地清理。
      if (this.token && !this.isMockSession) {
        try {
          await authApi.logout()
        } catch {
          /* 后端不可达时仍清理本地会话 */
        }
      }
      useLearningStore().reset()
      this.token = null
      this.user = null
      this.error = null
      authStorage.clearToken()
      // 平台凭证必须一起清：否则换账号后仍带着上一个人的课程授权
      authStorage.clearPlatformToken()
    },

    /** 401 时清理会话，不跳转（路由守卫负责体验层跳转）。 */
    handleUnauthorized() {
      useLearningStore().reset()
      this.token = null
      this.user = null
      authStorage.clearToken()
    },
  },
})
