import { AUTH_ENDPOINTS, PLATFORM_LIVE } from '@/config/endpoints'

import { authStorage } from './authStorage'
import { platformApi } from './platform'

import request from './client'

/**
 * 认证接口。
 *
 * 只有一条链路：使用老师平台（原平台）已授权账号登录。
 * 本平台不提供注册、绑定、找回密码等本地账号业务。
 *
 * 两种数据来源（由 config/endpoints.js 的 PLATFORM_LIVE 决定）：
 * 1. live：直连老师平台 `POST /educenter/member/login`，body `{ mobile, password }`，
 *          成功后用返回的 `data.token` 调 `getMemberInfo` 拿账号信息。
 * 2. mock / 后端代理：走本系统 request（Mock 适配器或后端 /auth/*）。
 */
function pickToken(payload) {
  return payload?.access_token || payload?.token || payload?.data?.access_token || null
}

function pickUser(payload) {
  return payload?.user || payload?.data?.user || payload?.data || null
}

function adaptUser(raw) {
  if (!raw || typeof raw !== 'object') return null
  return {
    userId: raw.user_id ?? raw.userId ?? raw.externalId ?? raw.id ?? null,
    username: raw.username ?? raw.account ?? raw.mobile ?? '',
    displayName: raw.display_name ?? raw.displayName ?? raw.nickname ?? raw.username ?? '',
    roles: Array.isArray(raw.roles) ? raw.roles : raw.role ? [raw.role] : [],
    avatar: raw.avatar || null,
  }
}

/** 平台账号 → 前端用户模型（学员身份由平台账号决定，不在前端分配角色）。 */
export function userFromMember(member, mobile) {
  if (!member && !mobile) return null
  return {
    userId: member?.externalId || null,
    username: member?.mobile || mobile || '',
    displayName: member?.nickname || member?.mobile || mobile || '学员',
    avatar: member?.avatar || null,
    // 平台账号一律是学员；后台角色由本系统后端映射，不在前端自行赋予。
    roles: ['student'],
    external: true,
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
   * 使用老师平台账号登录。
   * @param {{mobile?: string, username?: string, password: string}} credentials
   */
  async login(credentials) {
    const mobile = String(credentials.mobile || credentials.username || '').trim()
    const password = String(credentials.password || '')

    if (PLATFORM_LIVE) {
      const { token } = await platformApi.login({ mobile, password })

      // 必须先落盘再取用户信息：getMemberInfo 依赖请求头 token，
      // 而 token 由 platformClient 从 authStorage 读取。若等 store 设置完再取，
      // 这一步会以空凭证请求，拿到 userInfo=null。
      authStorage.setToken(token)

      // 取用户信息失败不阻断登录：头像/昵称缺失时页面回退显示手机号。
      const member = await platformApi.member({ mobile }).catch(() => null)
      const user = userFromMember(member, mobile)
      return { token, user, member }
    }

    return request
      .post(AUTH_ENDPOINTS.login, { mobile, username: mobile, password }, { mockKey: 'auth/login' })
      .then(adaptLogin)
  },

  /** 当前登录用户。 */
  async profile() {
    if (PLATFORM_LIVE) {
      const member = await platformApi.member()
      return { user: userFromMember(member, member?.mobile) }
    }
    return request.get(AUTH_ENDPOINTS.profile, { mockKey: 'auth/me' }).then((payload) => ({
      user: adaptUser(pickUser(payload)),
    }))
  },

  /**
   * 登出。
   * 老师平台没有登出端点（平台前端只是清除本地 cookie），因此这里同样只清本地会话。
   */
  async logout() {
    if (PLATFORM_LIVE) return null
    return request.post(AUTH_ENDPOINTS.logout, null, { mockKey: 'auth/logout' })
  },
}

export default authApi
