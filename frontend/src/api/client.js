/**
 * 唯一 Axios 客户端：baseURL、超时、认证、错误归一、Mock 装配都在这里。
 * 页面与组件只调用 api/ 下的 service，不直接使用本文件。
 */
import axios from 'axios'

import { isMockedKey, API_MODE } from '@/mocks'
import { createMockAdapter } from '@/mocks/adapter'
import { resolveMockHandler } from '@/mocks/registry'

import { authStorage } from './authStorage'
import {
  ERROR_CODES,
  isPlatformSessionExpired,
  isUnauthorized,
  normalizeError,
} from './error'
export const BASE_URL = import.meta.env.VITE_API_BASE || '/api/v1'
const TIMEOUT = Number(import.meta.env.VITE_API_TIMEOUT || 60000)

const mockAdapter = createMockAdapter({
  resolve: resolveMockHandler,
  isMocked: isMockedKey,
})

export function createClient() {
  const instance = axios.create({
    baseURL: BASE_URL,
    timeout: TIMEOUT,
    // Cookie 认证模式下需要携带凭证；Bearer 模式保持 false，避免无谓预检。
    withCredentials: !authStorage.usesBearer,
  })

  instance.interceptors.request.use((config) => {
    if (authStorage.usesBearer) {
      const token = authStorage.getToken()
      if (token) config.headers.Authorization = `Bearer ${token}`
    }

    if (config.idempotencyKey) {
      config.headers['Idempotency-Key'] = config.idempotencyKey
    }

    if (config.mockKey && isMockedKey(config.mockKey)) {
      config.adapter = mockAdapter
    } else if (API_MODE === 'mock' && !config.mockKey && import.meta.env.DEV) {
      // 提醒：mock 模式下未声明 mockKey 的请求会打到真实后端。
      console.warn(`[api] 请求未声明 mockKey，将访问真实接口：${config.url}`)
    }

    return config
  })

  instance.interceptors.response.use(
    (response) => response.data,
    (error) => {
      const normalized = normalizeError(error)
      /**
       * 只有「本站会话失效」才清凭证并广播登出：
       * - `PLATFORM_SESSION_EXPIRED` 是下游平台 token 过期，本站 JWT 仍然有效，
       *   清掉本站会话会把一次下游失败升级成整站登出；
       * - 游客本地没有 token，命中的 401 只代表「这个接口需要登录」，不必广播；
       * - 其余请求照常把错误交给调用方，由页面决定引导登录还是重试。
       */
      const hadToken = typeof window !== 'undefined' && Boolean(authStorage.getToken())
      if (
        isUnauthorized(normalized) &&
        hadToken &&
        !isPlatformSessionExpired(normalized) &&
        typeof window !== 'undefined'
      ) {
        authStorage.clearToken()
        window.dispatchEvent(new CustomEvent('mbz:unauthorized'))
      }
      if (normalized.code === ERROR_CODES.RATE_LIMITED && import.meta.env.DEV) {
        console.warn('[api] 触发限流，请按 retry-after 退避')
      }
      return Promise.reject(normalized)
    },
  )

  return instance
}

const request = createClient()

export default request
export { request, ERROR_CODES }
