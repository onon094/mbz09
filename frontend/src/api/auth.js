import { AUTH_ENDPOINTS } from '@/config/endpoints'

import { authStorage } from './authStorage'

import request from './client'

/**
 * 认证接口。
 *
 * 唯一链路：`POST /api/v1/auth/login`（本站后端）。
 *
 * 本平台**不保存账号**：登录即原平台账号校验，后端代调老师平台核实，
 * 按 external_user_id 建影子用户并签发本站 JWT，同时把平台资料
 * （昵称/头像/手机号）随响应返回，前端直接用，不需要再打一次平台。
 *
 * 平台 token 不下发浏览器：它是原平台账号的长期凭证，交给前端等于把原账号交出去；
 * 课程/视频改由后端 `/learning/*` 代取。
 *
 * Mock 模式下走同一路径，由 mocks/auth 返回演示身份。
 */
function pickToken(payload) {
  return payload?.access_token || payload?.token || payload?.data?.access_token || null
}

function pickUser(payload) {
  return payload?.user || payload?.data?.user || null
}

function pickProfile(payload) {
  // 两种响应形态都要认：
  // - 后端 /auth/me：直接是身份体 {user_id, display_name, roles, ...}
  // - Mock / 部分环境：包了一层 {user: {...}} 或 {data: {...}}
  if (!payload || typeof payload !== 'object') return null
  if (payload.user && typeof payload.user === 'object') return payload.user
  const body = payload.data && typeof payload.data === 'object' ? payload.data : payload
  if (body.user && typeof body.user === 'object') return body.user
  return body
}

function adaptUser(raw) {
  if (!raw || typeof raw !== 'object') return null
  const displayName =
    raw.display_name ?? raw.displayName ?? raw.nickname ?? raw.username ?? raw.mobile ?? ''
  return {
    userId: raw.user_id ?? raw.userId ?? raw.externalId ?? raw.id ?? null,
    username: raw.username ?? raw.account ?? raw.mobile ?? '',
    displayName: String(displayName || ''),
    // 平台账号的展示名缺失时用手机号兜底，避免界面出现「未登录」这种误导文案
    mobile: raw.mobile ?? '',
    roles: Array.isArray(raw.roles) ? raw.roles : raw.role ? [raw.role] : [],
    // 后端 /auth/me 返回的权限码是唯一事实来源（角色→权限的映射在数据库里）
    permissions: Array.isArray(raw.permissions) ? raw.permissions : [],
    avatar: raw.avatar || null,
    external: Boolean(raw.external),
  }
}

export function adaptLogin(payload) {
  const token = pickToken(payload)
  const user = adaptUser(pickUser(payload))
  if (!token) {
    const error = new Error('登录响应缺少访问令牌，请检查后端登录映射实现')
    error.code = 'UPSTREAM_ERROR'
    error.status = 502
    throw error
  }
  return { token, user }
}

export const authApi = {
  /**
   * 登录（原平台账号 → 本站会话）。
   *
   * 两个曾经踩过的坑，这里都做了防呆：
   * 1. **必须先落盘 token 再取用户**。旧实现拿到 token 后立刻请求 /auth/me，
   *    但 token 还没写进 authStorage，拦截器加不上 Authorization，
   *    该请求 401 → user 为空 → 界面显示「已登录但未登录」。
   * 2. **user 为空必须抛错**，不能返回 {token, user:null}。
   *    否则调用方照常跳转，用户看到的就是一个没有身份的首页。
   *
   * @param {{mobile?: string, username?: string, password: string}} credentials
   */
  async login(credentials) {
    const mobile = String(credentials.mobile || credentials.username || '').trim()
    const password = String(credentials.password || '')

    const payload = await request.post(
      AUTH_ENDPOINTS.login,
      { mobile, username: mobile, password },
      { mockKey: 'auth/login' },
    )
    const token = pickToken(payload)
    if (!token) {
      const error = new Error('登录响应缺少访问令牌，请检查后端登录映射实现')
      error.code = 'UPSTREAM_ERROR'
      error.status = 502
      throw error
    }

    let user = adaptUser(pickUser(payload))
    if (!user) {
      // 先落盘，后续请求才带得上 Authorization
      authStorage.setToken(token)
      try {
        const body = await request.get(AUTH_ENDPOINTS.profile, { mockKey: 'auth/me' })
        user = adaptUser(pickProfile(body))
      } catch {
        user = null
      }
    }
    if (!user) {
      // 清理半成品会话，避免「有 token 没身份」的中间态
      authStorage.clearToken()
      const error = new Error('登录成功但未取到账号信息，请重新登录或联系管理员')
      error.code = 'UPSTREAM_ERROR'
      error.status = 502
      throw error
    }
    return { token, user }
  },

  /** 当前登录用户（始终以本站 /auth/me 为准：角色与权限来自数据库）。 */
  async profile() {
    return request.get(AUTH_ENDPOINTS.profile, { mockKey: 'auth/me' }).then((payload) => ({
      user: adaptUser(pickProfile(payload)),
    }))
  },

  /**
   * 登出。
   * 老师平台没有登出端点（平台前端只是清除本地 cookie）；后端会同时丢弃
   * 服务端缓存的平台凭证，所以必须真的调用它。
   */
  async logout() {
    try {
      await request.post(AUTH_ENDPOINTS.logout, null, { mockKey: 'auth/logout' })
    } finally {
      authStorage.clearPlatformToken()
    }
  },
}

export default authApi
