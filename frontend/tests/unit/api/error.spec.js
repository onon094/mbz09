import axios from 'axios'
import { describe, expect, it } from 'vitest'

import { ERROR_CODES, normalizeError } from '@/api/error'

function axiosError({ status, data, code } = {}) {
  const config = { url: '/x' }
  const response = status
    ? { status, data, headers: {}, config, statusText: 'ERR' }
    : undefined
  return new axios.AxiosError('request failed', code || 'ERR_BAD_REQUEST', config, {}, response)
}

describe('错误归一', () => {
  it('后端错误体按 code 归一，保留 request_id', () => {
    const error = normalizeError(
      axiosError({
        status: 404,
        data: { code: 'NOT_FOUND', message: '资源不存在', details: { id: 1 }, request_id: 'r-1' },
      }),
    )

    expect(error.code).toBe(ERROR_CODES.NOT_FOUND)
    expect(error.message).toBe('资源不存在')
    expect(error.status).toBe(404)
    expect(error.requestId).toBe('r-1')
    expect(error.details).toEqual({ id: 1 })
  })

  it('无响应视为网络异常', () => {
    const error = normalizeError(axiosError())
    expect(error.code).toBe(ERROR_CODES.NETWORK_ERROR)
    expect(error.status).toBe(0)
  })

  it('超时单独识别', () => {
    const error = normalizeError(axiosError({ code: 'ECONNABORTED' }))
    expect(error.code).toBe(ERROR_CODES.TIMEOUT)
  })

  it('429 未在枚举中时按 HTTP 状态兜底', () => {
    const error = normalizeError(axiosError({ status: 429, data: {} }))
    expect(error.code).toBe(ERROR_CODES.RATE_LIMITED)
  })

  it('401 识别为鉴权失效', () => {
    const error = normalizeError(axiosError({ status: 401, data: {} }))
    expect(error.code).toBe(ERROR_CODES.UNAUTHORIZED)
  })

  it('已是归一对象时不重复包装', () => {
    const first = normalizeError(axiosError({ status: 403, data: { code: 'FORBIDDEN' } }))
    const second = normalizeError(first)
    expect(second).toBe(first)
  })
})
