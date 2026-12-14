import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ROLE } from '@/config/roles'
import { setupRouterGuards } from '@/router/guards'
import { routes } from '@/router/routes'
import { useAuthStore } from '@/stores/auth'

let router

function buildRouter() {
  const instance = createRouter({ history: createMemoryHistory(), routes })
  setupRouterGuards(instance)
  return instance
}

describe('路由守卫（体验层，真实权限由后端校验）', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    router = buildRouter()
  })

  it('游客访问需登录页面时跳转登录并携带回跳地址', async () => {
    await router.push('/practice')
    expect(router.currentRoute.value.name).toBe('login')
    // /practice 会先解析到真实入口 /practice/start，回跳地址用解析后的路径
    expect(router.currentRoute.value.query.redirect).toBe('/practice/start')
  })

  it('课程中心对游客开放，不跳登录', async () => {
    await router.push('/learning')
    expect(router.currentRoute.value.name).toBe('learning')
  })

  it('后台未登录也统一跳登录页，不区分后台专用登录', async () => {
    await router.push('/admin/questions')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.backoffice).toBe('1')
    expect(routes.some((route) => route.path === '/admin/login')).toBe(false)
  })

  it('学员可访问我的课程', async () => {
    useAuthStore().applyMockLogin(ROLE.STUDENT)
    await router.push('/learning')
    expect(router.currentRoute.value.name).toBe('learning')
  })

  it('学员进入后台被拦截到 403', async () => {
    useAuthStore().applyMockLogin(ROLE.STUDENT)
    await router.push('/admin/questions')
    expect(router.currentRoute.value.name).toBe('forbidden')
  })

  it('教师可访问题目管理，但不可访问客户线索', async () => {
    const auth = useAuthStore()
    auth.applyMockLogin(ROLE.TEACHER)

    await router.push('/admin/questions')
    expect(router.currentRoute.value.name).toBe('admin-questions')

    await router.push('/admin/leads')
    expect(router.currentRoute.value.name).toBe('forbidden')
  })

  it('销售不可访问题目管理', async () => {
    useAuthStore().applyMockLogin(ROLE.SALES)
    await router.push('/admin/questions')
    expect(router.currentRoute.value.name).toBe('forbidden')
  })

  it('管理员可访问题目管理与会话记录', async () => {
    useAuthStore().applyMockLogin(ROLE.ADMIN)

    await router.push('/admin/questions')
    expect(router.currentRoute.value.name).toBe('admin-questions')

    await router.push('/admin/conversations')
    expect(router.currentRoute.value.name).toBe('admin-conversations')
  })

  it('后台根路径重定向到数据概览', async () => {
    useAuthStore().applyMockLogin(ROLE.ADMIN)
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('admin-dashboard')
  })

  it('已登录用户访问登录页时回到对应首页', async () => {
    const auth = useAuthStore()

    auth.applyMockLogin(ROLE.ADMIN)
    await router.push('/login')
    expect(router.currentRoute.value.name).toBe('admin-dashboard')

    auth.applyMockLogin(ROLE.STUDENT)
    await router.push('/login')
    expect(router.currentRoute.value.name).toBe('home')
  })

  it('平台会话过期允许重新登录且保留本站会话', async () => {
    const auth = useAuthStore()
    auth.applyMockLogin(ROLE.STUDENT)
    await router.push('/login?reauth=1&redirect=/learning')
    expect(router.currentRoute.value.name).toBe('login')
    expect(auth.isAuthenticated).toBe(true)
  })

  it('未知路径落到 404', async () => {
    await router.push('/no-such-page')
    expect(router.currentRoute.value.name).toBe('not-found')
  })

  it('旧路径 /paper 重定向到自主练习', async () => {
    useAuthStore().applyMockLogin(ROLE.STUDENT)
    await router.push('/paper')
    expect(router.currentRoute.value.name).toBe('practice-start')
  })

  it('已取消的注册与绑定入口不再可达（落到 404 或重定向）', async () => {
    useAuthStore().applyMockLogin(ROLE.STUDENT)

    await router.push('/register')
    expect(router.currentRoute.value.name).toBe('not-found')

    await router.push('/account/bind')
    expect(router.currentRoute.value.name).toBe('not-found')
  })

  it('课程浏览入口重定向到我的课程', async () => {
    useAuthStore().applyMockLogin(ROLE.STUDENT)
    await router.push('/courses')
    expect(router.currentRoute.value.name).toBe('learning')
  })
})
