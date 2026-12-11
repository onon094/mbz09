import { describe, expect, it, vi } from 'vitest'

import { createMockAdapter, mockError } from '@/mocks/adapter'

function buildAdapter(handlers, isMocked = () => true) {
  return createMockAdapter({
    resolve: (key) => handlers[key],
    isMocked,
  })
}

const config = (mockKey, extra = {}) => ({ mockKey, url: `/mock/${mockKey}`, headers: {}, ...extra })

describe('Mock 适配器', () => {
  it('按 service 方法返回 fixture，不依赖 URL', async () => {
    const adapter = buildAdapter({ 'demo/ok': async () => ({ __data: { value: 1 } }) })
    const response = await adapter(config('demo/ok'))

    expect(response.status).toBe(200)
    expect(response.data).toEqual({ value: 1 })
  })

  it('支持自定义状态码', async () => {
    const adapter = buildAdapter({ 'demo/created': async () => ({ __status: 201, __data: { id: 'a' } }) })
    const response = await adapter(config('demo/created'))

    expect(response.status).toBe(201)
    expect(response.data).toEqual({ id: 'a' })
  })

  it('handler 抛 mockError 时转为带错误体的响应', async () => {
    const adapter = buildAdapter({
      'demo/conflict': async () => {
        throw mockError(409, 'CONFLICT', '重复提交')
      },
    })

    await expect(adapter(config('demo/conflict'))).rejects.toMatchObject({
      response: {
        status: 409,
        data: { code: 'CONFLICT', message: '重复提交' },
      },
    })
  })

  it('未注册的 key 返回 MOCK_NOT_FOUND 而非静默成功', async () => {
    const adapter = buildAdapter({})

    await expect(adapter(config('demo/missing'))).rejects.toMatchObject({
      response: { status: 500, data: { code: 'MOCK_NOT_FOUND' } },
    })
  })

  it('当前 key 未启用 Mock 时拒绝请求', async () => {
    const handler = vi.fn()
    const adapter = buildAdapter({ 'demo/real': handler }, () => false)

    await expect(adapter(config('demo/real'))).rejects.toMatchObject({
      response: { status: 400, data: { code: 'MOCK_NOT_FOUND' } },
    })
    expect(handler).not.toHaveBeenCalled()
  })

  it('把 params 透传给 handler', async () => {
    const handler = vi.fn(async () => ({ __data: { ok: true } }))
    const adapter = buildAdapter({ 'demo/params': handler })

    await adapter(config('demo/params', { params: { page: 2 } }))
    expect(handler).toHaveBeenCalledWith(expect.objectContaining({ params: { page: 2 } }))
  })
})
