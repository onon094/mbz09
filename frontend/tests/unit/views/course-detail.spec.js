import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { learningApi } from '@/api'
import CourseDetailView from '@/views/learning/CourseDetailView.vue'

const RouterLinkStub = {
  props: ['to'],
  template: '<a :href="to"><slot /></a>',
}

async function mountAt(path) {
  const pinia = createPinia()
  setActivePinia(pinia)

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/learning', name: 'learning', component: { template: '<div />' } },
      { path: '/learning/:courseId', name: 'learning-course', component: { template: '<div />' } },
      {
        path: '/learning/:courseId/:videoId',
        name: 'video-learning',
        component: { template: '<div />' },
      },
    ],
  })
  await router.push(path)
  await router.isReady()

  const wrapper = mount(CourseDetailView, {
    global: { plugins: [pinia, router], stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  await new Promise((resolve) => setTimeout(resolve, 0))
  await flushPromises()
  return wrapper
}

describe('课程详情页', () => {
  it('加载课程信息与章节列表', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')

    expect(wrapper.text()).toContain('数据结构与算法 · 基础篇')
    expect(wrapper.text()).toContain('李老师')
    expect(wrapper.text()).toContain('课程目录')
    expect(wrapper.findAll('.chapter')).toHaveLength(3)
  })

  it('展示进度环与讲次统计', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')

    expect(wrapper.find('.progress-ring__value').text()).toBe('44%')
    expect(wrapper.text()).toContain('9 讲')
    expect(wrapper.text()).toContain('3 章')
  })

  it('默认展开上次学习所在章节', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')

    const expanded = wrapper
      .findAll('.chapter__head')
      .filter((head) => head.attributes('aria-expanded') === 'true')
    expect(expanded).toHaveLength(1)
    expect(wrapper.text()).toContain('3-2 链表的插入与删除')
  })

  it('点击章节标题可折叠展开', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')

    const first = wrapper.findAll('.chapter__head')[0]
    expect(first.attributes('aria-expanded')).toBe('false')

    await first.trigger('click')
    expect(first.attributes('aria-expanded')).toBe('true')

    await first.trigger('click')
    expect(first.attributes('aria-expanded')).toBe('false')
  })

  it('继续学习回到上次讲次', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')

    const cta = wrapper.findAll('a').find((link) => link.text().includes('继续学习'))
    expect(cta.attributes('href')).toBe('/learning/demo-ds-01/demo-ds-01-v05')
  })

  it('未开始的课程入口文案为「开始学习」并指向第一讲', async () => {
    const wrapper = await mountAt('/learning/demo-py-04')

    const cta = wrapper.findAll('a').find((link) => link.text().includes('开始学习'))
    expect(cta).toBeTruthy()
    expect(cta.attributes('href')).toBe('/learning/demo-py-04/demo-py-04-v01')
  })

  it('已完成的课程入口文案为「回顾课程」', async () => {
    const wrapper = await mountAt('/learning/demo-math-02')
    expect(wrapper.text()).toContain('回顾课程')
  })

  it('课程不存在或未授权时给出空态，不显示重试式的技术错误', async () => {
    vi.spyOn(learningApi, 'getCourse').mockRejectedValueOnce({
      code: 'NOT_FOUND',
      message: '课程不存在',
      status: 404,
    })

    const wrapper = await mountAt('/learning/nope')

    expect(wrapper.text()).toContain('课程不存在或未授权')
    expect(wrapper.text()).toContain('返回我的课程')
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
  })

  it('其他错误展示可重试的错误态', async () => {
    vi.spyOn(learningApi, 'getCourse').mockRejectedValueOnce({
      code: 'UPSTREAM_ERROR',
      message: '原平台不可达',
      status: 502,
    })

    const wrapper = await mountAt('/learning/demo-ds-01')

    const alert = wrapper.find('[role="alert"]')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('课程详情加载失败')
    expect(wrapper.text()).toContain('重试')
  })

  it('面包屑可回到我的课程', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')
    const crumb = wrapper.findAll('a').find((link) => link.text() === '我的课程')

    expect(crumb.attributes('href')).toBe('/learning')
  })

  it('已完成的讲次有可访问的状态说明', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')
    expect(wrapper.text()).toContain('已完成')
  })
})
