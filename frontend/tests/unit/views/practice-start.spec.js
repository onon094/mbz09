import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { courseSource, practiceApi } from '@/api'
import { routes } from '@/router/routes'
import PracticeStartView from '@/views/practice/PracticeStartView.vue'

/**
 * 练习选课依赖后端代取老师平台授权课程。
 * 平台会话过期时本站 JWT 仍然有效，必须给「重新登录」而不是无效的「去课程中心」。
 */
async function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = createRouter({ history: createMemoryHistory(), routes })
  await router.push('/practice/start')
  await router.isReady()

  const wrapper = mount(PracticeStartView, { global: { plugins: [pinia, router] } })
  await flushPromises()
  return { wrapper, router }
}

beforeEach(() => {
  vi.spyOn(practiceApi, 'listInProgress').mockResolvedValue({ items: [] })
})

describe('开始练习页 · 平台会话失效', () => {
  it('平台会话过期时带 reauth 跳登录，登录后返回当前练习页', async () => {
    vi.spyOn(courseSource, 'myCourses').mockRejectedValueOnce({
      code: 'PLATFORM_SESSION_EXPIRED',
      message: '平台登录状态已失效，请重新登录',
      status: 401,
    })

    const { wrapper, router } = await mountView()

    const alert = wrapper.find('[role="alert"]')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('平台登录状态已失效，请重新登录')
    expect(alert.text()).not.toContain('去课程中心')

    const reauth = alert.find('a')
    expect(reauth.text()).toBe('重新登录')
    expect(reauth.attributes('href')).toBe(
      router.resolve({
        name: 'login',
        query: { reauth: '1', redirect: '/practice/start' },
      }).href,
    )
  })

  it('普通课程加载失败仍保留去课程中心的入口', async () => {
    vi.spyOn(courseSource, 'myCourses').mockRejectedValueOnce({
      code: 'UPSTREAM_ERROR',
      message: '课程服务暂时不可用',
      status: 502,
    })

    const { wrapper } = await mountView()

    expect(wrapper.find('[role="alert"]').text()).toContain('去课程中心')
  })
})
