import { describe, expect, it } from 'vitest'

import { healthApi } from '@/api'
import { API_MODE, isMockedKey } from '@/mocks'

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
