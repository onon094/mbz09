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

/**
 * 2026-12-12 收缩后：课程详情是只读资料页。
 * 章节、讲次列表、播放时长入口、学习进度都不再展示，
 * 用例锁住的就是「不该出现的不要再冒出来」。
 */
describe('课程详情页（只读）', () => {
  it('加载课程级信息：标题、教师、讲次与时长', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')

    expect(wrapper.text()).toContain('数据结构与算法 · 基础篇')
    expect(wrapper.text()).toContain('李老师')
    expect(wrapper.text()).toContain('9 讲')
    expect(wrapper.text()).toContain('课程简介')
  })

  it('不再展示章节目录与视频列表', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')

    expect(wrapper.text()).not.toContain('课程目录')
    expect(wrapper.text()).not.toContain('目录数据待接入')
    expect(wrapper.findAll('.chapter')).toHaveLength(0)
    expect(wrapper.findAll('.video')).toHaveLength(0)
  })

  it('不再展示学习进度与时长为绪的继续学习入口', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')

    expect(wrapper.find('.progress-ring__value').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('继续学习')
    expect(wrapper.text()).not.toContain('回顾课程')
    expect(wrapper.text()).not.toContain('开始学习')
  })

  it('课程资料区在平台未提供资料时给出如实空态', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')

    expect(wrapper.text()).toContain('课程资料')
    expect(wrapper.text()).toContain('该课程暂未提供配套资料')
    // 不放假文件占位
    expect(wrapper.findAll('.material')).toHaveLength(0)
  })

  it('课程不存在或未授权时给出空态，不显示重试式的技术错误', async () => {
    vi.spyOn(learningApi, 'getCourse').mockRejectedValueOnce({
      code: 'NOT_FOUND',
      message: '课程不存在',
      status: 404,
    })

    const wrapper = await mountAt('/learning/nope')

    expect(wrapper.text()).toContain('课程不存在或未授权')
    expect(wrapper.text()).toContain('返回课程列表')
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

  it('面包屑可回到课程列表', async () => {
    const wrapper = await mountAt('/learning/demo-ds-01')
    const crumb = wrapper.findAll('a').find((link) => link.text() === '课程')

    expect(crumb.attributes('href')).toBe('/learning')
  })

  it('课程封面走同源代理，避免平台 OSS 防盗链 403', async () => {
    vi.spyOn(learningApi, 'getCourse').mockResolvedValueOnce({
      id: 'oss-1',
      title: '带封面的课程',
      intro: '简介',
      cover: 'https://gjblog.oss-cn-shenzhen.aliyuncs.com/online/abc.jpg',
      theme: 'indigo',
      lessonCount: 3,
      durationSeconds: 600,
      materials: null,
    })

    const wrapper = await mountAt('/learning/oss-1')
    const img = wrapper.find('.hero__cover')

    expect(img.exists()).toBe(true)
    expect(img.attributes('src').startsWith('/cover-proxy/online/abc.jpg')).toBe(true)
    expect(img.attributes('src')).toContain('w_1440')
  })

  it('平台返回资料时按列表展示，缺失下载地址则标为暂不可下载', async () => {
    vi.spyOn(learningApi, 'getCourse').mockResolvedValueOnce({
      id: 'mat-1',
      title: '带资料的课程',
      intro: '简介',
      cover: '',
      theme: 'sky',
      lessonCount: 2,
      durationSeconds: 300,
      materials: [
        { title: '第一章讲义.pdf', type: 'PDF', url: 'https://example.com/a.pdf' },
        { title: '实验数据.xlsx', type: 'XLSX' },
      ],
    })

    const wrapper = await mountAt('/learning/mat-1')
    const items = wrapper.findAll('.material')

    expect(items).toHaveLength(2)
    expect(wrapper.text()).toContain('第一章讲义.pdf')
    expect(wrapper.text()).toContain('暂不可下载')
    expect(wrapper.find('.empty-note').exists()).toBe(false)
  })
})
