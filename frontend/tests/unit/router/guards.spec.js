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

  it('后台入口未登录统一跳登录页，不区分后台专用登录', async () => {
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.backoffice).toBe('1')
    expect(routes.some((route) => route.path === '/admin/login')).toBe(false)
  })

  it('学员可访问我的课程', async () => {
    useAuthStore().applyMockLogin(ROLE.STUDENT)
    await router.push('/learning')
    expect(router.currentRoute.value.name).toBe('learning')
  })

  it('学员进入后台入口被拦截到 403', async () => {
    useAuthStore().applyMockLogin(ROLE.STUDENT)
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('forbidden')
  })

  it('旧后台业务页已迁出主站，旧链接落到 404', async () => {
    useAuthStore().applyMockLogin(ROLE.TEACHER)

    // /admin/questions、/admin/leads 等业务页随后台前端一起迁出独立应用
    await router.push('/admin/questions')
    expect(router.currentRoute.value.name).toBe('not-found')

    await router.push('/admin/leads')
    expect(router.currentRoute.value.name).toBe('not-found')
  })

  it('销售也能进后台入口页，业务权限由独立后台按权限码自行校验', async () => {
    useAuthStore().applyMockLogin(ROLE.SALES)
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('admin-portal')
  })

  it('管理员进入后台入口页（不再有站内业务页）', async () => {
    useAuthStore().applyMockLogin(ROLE.ADMIN)

    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('admin-portal')
  })

  it('后台根路径直接是独立门户入口页', async () => {
    useAuthStore().applyMockLogin(ROLE.ADMIN)
    await router.push('/admin')
    expect(router.currentRoute.value.name).toBe('admin-portal')
  })

  it('已登录用户访问登录页时回到对应首页', async () => {
    const auth = useAuthStore()

    // 后台页面迁出后，后台身份登录完也回个人主页，不再回站内后台
    auth.applyMockLogin(ROLE.ADMIN)
    await router.push('/login')
    expect(router.currentRoute.value.name).toBe('home')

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
