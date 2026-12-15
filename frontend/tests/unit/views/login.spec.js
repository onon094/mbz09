import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { authApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import LoginView from '@/views/LoginView.vue'

const BlankPage = { template: '<div />' }

/** 登录接口成功返回的已归一化用户（后台身份也走主站登录入口）。 */
function backofficeSession() {
  return {
    token: 'site-token',
    user: {
      userId: 'user-admin',
      username: 'external_admin',
      displayName: '平台管理员',
      mobile: '',
      roles: ['admin', 'student'],
      permissions: [],
      avatar: null,
      external: true,
    },
  }
}

async function mountLogin() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'landing', component: BlankPage },
      { path: '/login', name: 'login', component: BlankPage, meta: { guestOnly: true } },
      { path: '/home', name: 'home', component: BlankPage },
    ],
  })
  await router.push('/login')
  await router.isReady()
  const wrapper = mount(LoginView, { global: { plugins: [pinia, router] } })
  return { wrapper, router, auth: useAuthStore() }
}

async function submitCredentials(wrapper) {
  await wrapper.find('input[name="mobile"]').setValue('13800000000')
  await wrapper.find('input[name="password"]').setValue('0502')
  await wrapper.find('form').trigger('submit')
  await flushPromises()
  await flushPromises()
}

describe('登录页：登录后的跳转', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('后台身份登录成功后也回到个人主页，不再跳已删除的后台路由', async () => {
    vi.spyOn(authApi, 'login').mockResolvedValueOnce(backofficeSession())
    const { wrapper, router, auth } = await mountLogin()

    await submitCredentials(wrapper)

    expect(auth.isAuthenticated).toBe(true)
    expect(router.currentRoute.value.name).toBe('home')
    expect(wrapper.find('.form__error').exists()).toBe(false)
  })

  it('登录成功后跳转异常不会误报为账号密码错误', async () => {
    vi.spyOn(authApi, 'login').mockResolvedValueOnce(backofficeSession())
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const { wrapper, router, auth } = await mountLogin()
    vi.spyOn(router, 'replace').mockRejectedValueOnce(new Error('No match'))

    await submitCredentials(wrapper)

    expect(auth.isAuthenticated).toBe(true)
    expect(router.currentRoute.value.name).toBe('login')
    expect(wrapper.find('.form__error').text()).toBe('登录成功，但页面跳转失败，请刷新页面重试')
  })
})
