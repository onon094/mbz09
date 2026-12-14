/**
 * 练习服务 Token（与平台登录 Token 完全分开）。
 *
 * 为什么必须分开：
 * - 平台 token 由老师平台签发，用请求头 `token`，供 `www.mbz-edu.cn` 使用；
 * - 练习服务校验自己签发的 JWT，用 `Authorization: Bearer`，两者不是同一套凭证。
 * 混用会出现「平台能登录、练习一律 401」。
 *
 * 存储：
 * - 按平台用户 ID 隔离 key，避免同一浏览器切换账号后复用上一个人的练习身份；
 * - 兼容旧 key `practice_token`（读取兜底，写入只写新 key）；
 * - 只放 localStorage，不写 cookie、不进日志、不拼 URL。
 */
import { API_ENDPOINTS } from '@/config/endpoints'

import { authStorage } from './authStorage'
import { isMockEnabled, isMockedKey } from '@/mocks'
import { resolveMockHandler } from '@/mocks/registry'

const KEY_PREFIX = 'practice_token:'
const LEGACY_KEY = 'practice_token'
const MOCK_TOKEN = 'mock-practice-token'

/** 当前练习身份的用户标识；为空时先按旧 key 兜底。 */
function identityOf(identity) {
  const id = identity?.externalId || identity?.userId || identity?.mobile || ''
  return String(id || '')
}

export const practiceToken = {
  /** 读取当前用户的练习 Token。 */
  get(identity) {
    const key = identityOf(identity)
    try {
      if (key) {
        const scoped = window.localStorage.getItem(`${KEY_PREFIX}${key}`)
        if (scoped) return scoped
      }
      return window.localStorage.getItem(LEGACY_KEY)
    } catch {
      return null
    }
  },

  /** 写入当前用户的练习 Token，并顺手清掉旧 key。 */
  set(token, identity) {
    const key = identityOf(identity)
    try {
      if (key) window.localStorage.setItem(`${KEY_PREFIX}${key}`, token)
      window.localStorage.removeItem(LEGACY_KEY)
    } catch {
      /* 隐私模式下忽略，内存态仍可完成本次会话 */
    }
  },

  /** 清理当前用户与旧 key。 */
  clear(identity) {
    const key = identityOf(identity)
    try {
      if (key) window.localStorage.removeItem(`${KEY_PREFIX}${key}`)
      window.localStorage.removeItem(LEGACY_KEY)
    } catch {
      /* 忽略 */
    }
  },
}

/**
 * 确保有可用的练习 Token。
 *
 * 正式环境还没有「平台登录 → 练习 Token」的交换端点（组长待定），
 * 因此这里只做两件事：
 * 1. Mock 模式：直接用演示 Token，便于本地演示与自动化测试；
 * 2. 开发环境：调 `/api/v1/dev/session` 领取演示 Token（仅 dev 后端提供）；
 * 拿不到时**不伪造 Token**，抛出可读错误，由页面提示「练习服务尚未接入登录」。
 *
 * @param {{identity?: object, force?: boolean, baseUrl?: string}} options
 * @returns {Promise<string>}
 */
export async function ensurePracticeToken({ identity, force = false, baseUrl = '/api/v1' } = {}) {
  if (isMockEnabled() && isMockedKey('practice/session')) {
    practiceToken.set(MOCK_TOKEN, identity)
    return MOCK_TOKEN
  }

  if (!force) {
    const existing = practiceToken.get(identity)
    if (existing) return existing
  }

  if (!import.meta.env.DEV) {
    throw Object.assign(
      new Error('练习服务尚未接入登录，请联系管理员为该账号开通练习权限'),
      { code: 'PRACTICE_TOKEN_UNAVAILABLE', status: 0, __normalized: true },
    )
  }

  const handler = isMockEnabled() ? resolveMockHandler('practice/session') : null
  if (handler) {
    // 极端情况：mock 只覆盖了 session 之外的键，仍给演示 Token。
    practiceToken.set(MOCK_TOKEN, identity)
    return MOCK_TOKEN
  }

  // 带上本站 JWT：后端会为**当前登录账号**签发练习 Token（没有 JWT 才退化演示账号）
  const headers = {}
  const accessToken = authStorage.getToken()
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`
  const response = await fetch(`${baseUrl}${API_ENDPOINTS.devSession}`, {
    method: 'POST',
    headers,
  })
  if (!response.ok) {
    throw Object.assign(new Error('无法领取练习演示 Token，请确认本地练习服务已启动'), {
      code: 'PRACTICE_TOKEN_UNAVAILABLE',
      status: response.status,
      __normalized: true,
    })
  }
  const body = await response.json().catch(() => ({}))
  const token = body?.access_token || body?.token || body?.data?.access_token || ''
  if (!token) {
    throw Object.assign(new Error('练习服务未返回 Token'), {
      code: 'PRACTICE_TOKEN_UNAVAILABLE',
      status: 0,
      __normalized: true,
    })
  }

  practiceToken.set(token, identity)
  return token
}

export default practiceToken
