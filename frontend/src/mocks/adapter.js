/**
 * Mock 适配器：把 axios 请求交给 handler 处理，不发真实网络请求。
 * 约定：
 * - 只按 service 方法标识（module/action）匹配，不解析、不编造 URL；
 * - mock 模式下 URL 仅作占位，不进入任何契约文档；
 * - real 模式失败一律抛错，禁止回退 mock。
 */
import axios from 'axios'

import { normalizeError } from '@/api/error'

const DEFAULT_DELAY = 180

/**
 * @param {number} status HTTP 状态码
 * @param {string} code 业务错误码
 * @param {string} message 展示文案
 * @param {any} details 附加信息
 */
export function mockError(status, code, message, details = null) {
  const error = new Error(message)
  error.status = status
  error.code = code
  error.details = details
  error.requestId = `mock-${Math.random().toString(16).slice(2, 10)}`
  return error
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function buildAxiosError(message, config, response) {
  return new axios.AxiosError(message, 'ERR_BAD_RESPONSE', config, {}, response)
}

/**
 * @param {(key:string)=>Function|undefined} resolve handler 解析函数
 * @param {(key:string)=>boolean} isMocked 当前 key 是否走 mock
 */
export function createMockAdapter({ resolve, isMocked }) {
  return async function mockAdapter(config) {
    const key = config.mockKey
    const url = config.url || ''

    try {
      if (!key || !isMocked(key)) {
        throw mockError(400, 'MOCK_NOT_FOUND', `Mock 适配器未启用该请求：${url}`)
      }

      const handler = resolve(key)
      if (!handler) {
        throw mockError(500, 'MOCK_NOT_FOUND', `未找到 Mock 处理器：${key}`)
      }

      const result = await handler({
        params: config.params,
        data: config.data ? safeParse(config.data) : undefined,
        config,
      })

      const delay = result?.__delay ?? DEFAULT_DELAY
      await sleep(import.meta.env.MODE === 'test' ? 0 : delay)

      const status = result?.__status ?? 200
      return {
        data: result?.__data ?? result,
        status,
        statusText: 'OK',
        headers: { 'content-type': 'application/json', 'x-request-id': `mock-${key}` },
        config,
        request: {},
      }
    } catch (error) {
      const normalized = normalizeError(error)
      const response = {
        data: {
          code: normalized.code,
          message: normalized.message,
          details: normalized.details,
          request_id: normalized.requestId,
        },
        status: normalized.status || 500,
        statusText: 'ERROR',
        headers: { 'content-type': 'application/json' },
        config,
      }
      throw buildAxiosError(normalized.message, config, response)
    }
  }
}

function safeParse(data) {
  if (typeof data !== 'string') return data
  try {
    return JSON.parse(data)
  } catch {
    return data
  }
}
