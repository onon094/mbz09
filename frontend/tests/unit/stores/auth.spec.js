import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ROLE } from '@/config/roles'
import { MOCK_LOGIN_HINT } from '@/mocks/handlers/auth'
import { useAuthStore } from '@/stores/auth'

describe('auth store：原平台账号登录与 Mock 隔离', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('默认未登录、无角色、不可进后台', () => {
    const auth = useAuthStore()
    expect(auth.isAuthenticated).toBe(false)
    expect(auth.roles).toEqual([])
    expect(auth.isBackoffice).toBe(false)
    expect(auth.displayName).toBe('未登录')
  })

  it('使用原平台账号登录成功后建立会话', async () => {
    const auth = useAuthStore()
    await auth.login({ username: MOCK_LOGIN_HINT.username, password: MOCK_LOGIN_HINT.secret })

    expect(auth.isAuthenticated).toBe(true)
    expect(auth.token).toBeTruthy()
    expect(auth.roles).toEqual([ROLE.STUDENT])
    expect(auth.displayName).toBe('演示学员')
    expect(auth.error).toBeNull()
  })

  it('登录失败返回 401 且不建立会话', async () => {
    const auth = useAuthStore()

    await expect(
      auth.login({ username: MOCK_LOGIN_HINT.username, password: 'wrong-secret' }),
    ).rejects.toMatchObject({ status: 401, code: 'UNAUTHORIZED' })

    expect(auth.isAuthenticated).toBe(false)
    expect(auth.token).toBeNull()
    expect(auth.error).toBeTruthy()
  })

  it('缺少账号或密码时由 Mock 返回校验错误', async () => {
    const auth = useAuthStore()
    await expect(auth.login({ username: '', password: '' })).rejects.toMatchObject({
      status: 400,
      code: 'VALIDATION_ERROR',
    })
  })

  it('Mock 演示身份带独立 token 前缀，可区分演示与真实会话', () => {
    const auth = useAuthStore()
    auth.applyMockLogin(ROLE.ADMIN)

    expect(auth.isAuthenticated).toBe(true)
    expect(auth.isMockSession).toBe(true)
    expect(auth.token).toBe('mock.admin')
    expect(auth.isBackoffice).toBe(true)
    expect(auth.roleLabel).toBe('管理员')
  })

  it('直连老师平台时演示身份不生效（避免假身份获得真实权限）', async () => {
    // 用模块级替身模拟「已切换为直连平台」，验证该分支下快捷登录是空操作。
    vi.resetModules()
    vi.doMock('@/config/endpoints', async () => {
      const actual = await vi.importActual('@/config/endpoints')
      return { ...actual, PLATFORM_LIVE: true }
    })

    setActivePinia(createPinia())
    const { useAuthStore: useLiveStore } = await import('@/stores/auth')
    const auth = useLiveStore()

    auth.applyMockLogin(ROLE.ADMIN)

    expect(auth.isAuthenticated).toBe(false)
    expect(auth.token).toBeNull()
    expect(auth.isMockSession).toBe(false)
    expect(auth.isMockMode).toBe(false)

    vi.doUnmock('@/config/endpoints')
    vi.resetModules()
  })

  it('真实会话不被判定为 Mock 会话', () => {
    const auth = useAuthStore()
    auth.setSession({ token: 'real-token', user: { username: 'u1', roles: [ROLE.SALES] } })

    expect(auth.isAuthenticated).toBe(true)
    expect(auth.isMockSession).toBe(false)
    expect(auth.roles).toEqual([ROLE.SALES])
    expect(auth.displayName).toBe('u1')
  })

  it('登出清理 token、用户与错误', async () => {
    const auth = useAuthStore()
    await auth.login({ username: MOCK_LOGIN_HINT.username, password: MOCK_LOGIN_HINT.secret })
    await auth.logout()

    expect(auth.token).toBeNull()
    expect(auth.user).toBeNull()
    expect(auth.isAuthenticated).toBe(false)
  })

  it('restore 使用已有 token 恢复用户', async () => {
    const auth = useAuthStore()
    auth.applyMockLogin(ROLE.TEACHER)
    auth.user = null

    const user = await auth.restore()

    expect(user.roles).toEqual([ROLE.TEACHER])
    expect(auth.displayName).toBe('演示教师')
  })

  it('restore 在 token 无效时清空会话', async () => {
    const auth = useAuthStore()
    auth.setSession({ token: 'mock.ghost', user: null })

    const user = await auth.restore()

    expect(user).toBeNull()
    expect(auth.isAuthenticated).toBe(false)
  })
})
