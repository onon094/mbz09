import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'

import { learningApi } from '@/api'
import MyCoursesView from '@/views/learning/MyCoursesView.vue'

const RouterLinkStub = {
  props: ['to'],
  template: '<a :href="to"><slot /></a>',
}

function mountPage() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(MyCoursesView, {
    global: { plugins: [pinia], stubs: { RouterLink: RouterLinkStub } },
  })
}

/** 等待 onMounted 里的课程请求完成（Mock 适配器在测试环境无延迟）。 */
async function settle() {
  await flushPromises()
  await new Promise((resolve) => setTimeout(resolve, 0))
  await flushPromises()
}

describe('课程页', () => {
  it('加载后按 Mock 课程渲染卡片', async () => {
    const wrapper = mountPage()
    await settle()

    const cards = wrapper.findAll('.card')
    expect(cards.length).toBeGreaterThan(0)
    expect(wrapper.text()).toContain('课程')
    expect(wrapper.text()).toContain('由老师平台维护')
  })

  it('展示课程总数', async () => {
    const wrapper = mountPage()
    await settle()

    expect(wrapper.text()).toContain('共 5 门课程')
  })

  it('不再提供「学习中 / 已完成 / 未开始」状态筛选', async () => {
    const wrapper = mountPage()
    await settle()

    // 状态筛选依赖学习进度，进度不在本平台范围内，一律不展示
    expect(wrapper.findAll('[role="tab"]')).toHaveLength(0)
    expect(wrapper.find('[role="tablist"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('支持按课程名称或简介搜索')
  })

  it('没有课程时展示空态并说明课程由平台维护', async () => {
    vi.spyOn(learningApi, 'listCourses').mockResolvedValueOnce({
      items: [],
      page: 1,
      pageSize: 12,
      total: 0,
      counts: null,
    })

    const wrapper = mountPage()
    await settle()

    expect(wrapper.text()).toContain('平台上暂时没有可显示的课程')
    expect(wrapper.text()).toContain('课程由老师平台发布与维护')
    expect(wrapper.text()).not.toContain('购买流程中')
  })

  it('平台数据没有进度时也能正常渲染课程级信息', async () => {
    vi.spyOn(learningApi, 'listCourses').mockResolvedValueOnce({
      items: [
        {
          id: 'p-1',
          title: '第五模块: Transformer热身赛',
          intro: '入门内容',
          cover: '',
          lessonCount: 8,
          durationSeconds: 5293,
          progressPercent: null,
          hasProgress: false,
          status: 'not_started',
          chapters: [],
        },
      ],
      page: 1,
      pageSize: 12,
      total: 38,
      pages: 4,
      counts: null,
    })

    const wrapper = mountPage()
    await settle()

    expect(wrapper.text()).toContain('支持按课程名称或简介搜索')
    expect(wrapper.text()).toContain('共 38 门课程')
    expect(wrapper.text()).toContain('8 讲')
    expect(wrapper.text()).not.toContain('0%')
  })

  it('搜索无结果时给出清除筛选入口', async () => {
    const wrapper = mountPage()
    await settle()

    vi.spyOn(learningApi, 'listCourses').mockResolvedValueOnce({
      items: [],
      page: 1,
      pageSize: 12,
      total: 0,
      counts: null,
    })

    await wrapper.find('input[type="search"]').setValue('不存在的课程名')
    // 搜索有 300ms 防抖，等待防抖 + 请求完成
    await new Promise((resolve) => setTimeout(resolve, 350))
    await settle()

    expect(wrapper.text()).toContain('没有符合条件的课程')
    expect(wrapper.text()).toContain('清除筛选')
  })

  it('游客观看公开课程时给出登录入口，而不是报错', async () => {
    const wrapper = mountPage()
    await settle()

    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('登录后可看到已授权的课程')
  })

  it('401 时引导去登录，不再说成「平台不可达」', async () => {
    vi.spyOn(learningApi, 'listCourses').mockRejectedValueOnce({
      code: 'UNAUTHORIZED',
      message: '未登录或登录已失效',
      status: 401,
    })

    const wrapper = mountPage()
    await settle()

    const alert = wrapper.find('[role="alert"]')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('需要登录后查看')
    expect(alert.text()).toContain('去登录')
    expect(alert.text()).not.toContain('可能暂时不可达')
  })

  it('平台会话过期时提示重新登录平台，本站会话不清空', async () => {
    vi.spyOn(learningApi, 'listCourses').mockRejectedValueOnce({
      code: 'PLATFORM_SESSION_EXPIRED',
      message: '平台登录状态已失效，请重新登录',
      status: 401,
    })

    const wrapper = mountPage()
    await settle()

    const alert = wrapper.find('[role="alert"]')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('老师平台会话已过期')
    expect(alert.text()).toContain('去登录')
  })

  it('请求失败时展示错误态与重试，不静默降级', async () => {
    vi.spyOn(learningApi, 'listCourses').mockRejectedValueOnce({
      code: 'UPSTREAM_ERROR',
      message: '课程服务不可达',
      status: 502,
    })

    const wrapper = mountPage()
    await settle()

    const alert = wrapper.find('[role="alert"]')
    expect(alert.exists()).toBe(true)
    expect(alert.text()).toContain('课程加载失败')
    expect(alert.text()).toContain('UPSTREAM_ERROR')
    expect(wrapper.findAll('.card')).toHaveLength(0)
  })

  it('加载中先展示骨架而非空态', async () => {
    vi.spyOn(learningApi, 'listCourses').mockReturnValueOnce(new Promise(() => {}))
    const wrapper = mountPage()

    expect(wrapper.text()).toContain('正在从老师平台读取课程')
    expect(wrapper.text()).not.toContain('平台上暂时没有可显示的课程')
  })
})
