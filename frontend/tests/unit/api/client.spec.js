import { afterEach, describe, expect, it, vi } from 'vitest'

import { ensurePracticeToken, healthApi, practiceToken } from '@/api'
import { authStorage } from '@/api/authStorage'
import { createClient } from '@/api/client'
import { API_MODE, isMockedKey } from '@/mocks'

/** 造一个 axios 风格的失败响应，驱动响应拦截器的分支。 */
function axiosFailure({ status, data }) {
  const error = new Error('Request failed')
  error.isAxiosError = true
  error.config = {}
  error.response = { status, data, headers: {} }
  return error
}

function clientRejecting(payload) {
  const client = createClient()
  client.defaults.adapter = async () => {
    throw axiosFailure(payload)
  }
  return client
}

describe('API 客户端与 Mock 装配', () => {
  it('测试环境默认 mock 模式（非生产构建）', () => {
    expect(API_MODE).toBe('mock')
  })

  it('未配置模块白名单时全部走 Mock', () => {
    expect(isMockedKey('health/ping')).toBe(true)
    expect(isMockedKey('practice/create')).toBe(true)
  })

  it('health 经 Mock 适配器返回虚构响应，不发起网络请求', async () => {
    const data = await healthApi.ping()

    expect(data.status).toBe('ok')
    expect(data.version).toBe('0.1.0-mock')
    expect(data.env).toBe('mock')
  })

  it('Mock 错误场景返回可识别的错误码与状态', async () => {
    await expect(healthApi.ready({ simulate: 'down' })).rejects.toMatchObject({
      code: 'INTERNAL_ERROR',
      status: 503,
    })
  })
})

describe('401 分支：本站登出与平台会话必须分开处理', () => {
  afterEach(() => {
    authStorage.clearToken()
    vi.restoreAllMocks()
  })

  it('云端练习优先使用本站 JWT，不领取开发会话', async () => {
    const identity = { userId: 'cloud-test' }
    authStorage.setToken('current-session')
    practiceToken.set('old-dev-session', identity)
    const fetch = vi.spyOn(window, 'fetch')
    try {
      const mocks = await import('@/mocks')
      vi.spyOn(mocks, 'isMockEnabled').mockReturnValue(false)
      await expect(ensurePracticeToken({ identity })).resolves.toBe('current-session')
      expect(fetch).not.toHaveBeenCalled()
    } finally {
      practiceToken.clear(identity)
    }
  })

  it('本站 401 且有 token：清凭证并广播登出', async () => {
    authStorage.setToken('jwt-1')
    const spy = vi.spyOn(window, 'dispatchEvent')
    const client = clientRejecting({
      status: 401,
      data: { code: 'UNAUTHORIZED', message: '未登录或登录已失效' },
    })

    await expect(client.get('/auth/me')).rejects.toMatchObject({ code: 'UNAUTHORIZED' })

    expect(authStorage.getToken()).toBeNull()
    expect(spy.mock.calls.some(([event]) => event.type === 'mbz:unauthorized')).toBe(true)
  })

  it('平台会话过期（PLATFORM_SESSION_EXPIRED）：保留本站 token，不广播登出', async () => {
    authStorage.setToken('jwt-1')
    const spy = vi.spyOn(window, 'dispatchEvent')
    const client = clientRejecting({
      status: 401,
      data: { code: 'PLATFORM_SESSION_EXPIRED', message: '平台登录状态已失效，请重新登录' },
    })

    await expect(client.get('/learning/courses')).rejects.toMatchObject({
      code: 'PLATFORM_SESSION_EXPIRED',
    })

    // 下游失败不能升级成整站登出
    expect(authStorage.getToken()).toBe('jwt-1')
    expect(spy.mock.calls.some(([event]) => event.type === 'mbz:unauthorized')).toBe(false)
  })

  it('游客（本地无 token）命中 401 只报错，不广播登出', async () => {
    const spy = vi.spyOn(window, 'dispatchEvent')
    const client = clientRejecting({
      status: 401,
      data: { code: 'UNAUTHORIZED', message: '未登录或登录已失效' },
    })

    await expect(client.get('/learning/courses')).rejects.toMatchObject({ code: 'UNAUTHORIZED' })

    expect(spy.mock.calls.some(([event]) => event.type === 'mbz:unauthorized')).toBe(false)
  })
})
