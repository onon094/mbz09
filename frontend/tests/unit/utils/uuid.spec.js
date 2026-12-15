import { afterEach, describe, expect, it, vi } from 'vitest'

import { newUuid } from '@/utils/uuid'

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('newUuid', () => {
  it('安全上下文直接使用 crypto.randomUUID', () => {
    const randomUUID = vi.fn(() => '11111111-1111-4111-8111-111111111111')
    vi.stubGlobal('crypto', { randomUUID })

    expect(newUuid()).toBe('11111111-1111-4111-8111-111111111111')
    expect(randomUUID).toHaveBeenCalledTimes(1)
  })

  it('HTTP 非安全上下文没有 randomUUID 时仍生成合法 UUID v4', () => {
    const getRandomValues = vi.fn((bytes) => {
      for (let index = 0; index < bytes.length; index += 1) bytes[index] = index
      return bytes
    })
    vi.stubGlobal('crypto', { getRandomValues })

    expect(newUuid()).toBe('00010203-0405-4607-8809-0a0b0c0d0e0f')
    expect(getRandomValues).toHaveBeenCalledTimes(1)
  })

  it('没有 crypto 时也返回合法 UUID v4', () => {
    vi.stubGlobal('crypto', undefined)

    expect(newUuid()).toMatch(UUID_V4)
  })
})
