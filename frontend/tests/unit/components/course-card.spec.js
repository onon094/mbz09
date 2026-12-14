import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import CourseCard from '@/components/learning/CourseCard.vue'

const RouterLinkStub = {
  props: ['to'],
  template: '<a :href="to"><slot /></a>',
}

function mountCard(course) {
  return mount(CourseCard, {
    props: { course },
    global: { stubs: { RouterLink: RouterLinkStub } },
  })
}

/** 带学习进度的课程（后端 / Mock 形态）。 */
function course(overrides = {}) {
  return {
    id: 'c-1',
    title: '数据结构与算法 · 基础篇',
    cover: '',
    teacher: '李老师',
    intro: '',
    theme: 'indigo',
    lessonCount: 9,
    chapterCount: 3,
    videoCount: 9,
    durationSeconds: 5400,
    completedVideoCount: 4,
    progressPercent: 44,
    hasProgress: true,
    lastVideoId: 'v-5',
    lastVideoTitle: '3-2',
    lastStudiedAt: '2026-12-10T13:20:00Z',
    status: 'learning',
    chapters: [],
    ...overrides,
  }
}

/** 老师平台真实课程形态：有封面、讲次、时长，但没有学习进度。 */
function platformCourse(overrides = {}) {
  return {
    id: '1947866074820304898',
    title: '第五模块: Transformer热身赛',
    cover: 'https://example.com/cover.jpg',
    teacher: '',
    intro: '本模块是 Transformer 模型的入门启蒙内容。',
    theme: 'indigo',
    lessonCount: 8,
    chapterCount: 0,
    videoCount: 8,
    durationSeconds: 5293,
    completedVideoCount: 0,
    progressPercent: null,
    hasProgress: false,
    lastVideoId: null,
    lastVideoTitle: '',
    lastStudiedAt: null,
    status: 'not_started',
    chapters: [],
    ...overrides,
  }
}

describe('课程卡片', () => {
  it('展示标题、教师、讲数与时长', () => {
    const wrapper = mountCard(course())

    expect(wrapper.text()).toContain('数据结构与算法 · 基础篇')
    expect(wrapper.text()).toContain('李老师')
    expect(wrapper.text()).toContain('9 讲')
    expect(wrapper.text()).toContain('1 小时 30 分')
  })

  it('跳转到课程详情，参数来自 course.id', () => {
    const wrapper = mountCard(course({ id: 'demo-ds-01' }))
    expect(wrapper.find('a').attributes('href')).toBe('/learning/demo-ds-01')
  })

  it('按状态展示徽标与行动文案', () => {
    const learning = mountCard(course({ status: 'learning' }))
    expect(learning.text()).toContain('学习中')
    expect(learning.text()).toContain('继续学习')

    const completed = mountCard(course({ status: 'completed', progressPercent: 100 }))
    expect(completed.text()).toContain('已完成')
    expect(completed.text()).toContain('回顾课程')

    const fresh = mountCard(course({ status: 'not_started', progressPercent: 0 }))
    expect(fresh.text()).toContain('未开始')
    expect(fresh.text()).toContain('查看课程')
  })

  it('未知状态按未开始处理，不出现空文案', () => {
    const wrapper = mountCard(course({ status: 'paused' }))
    expect(wrapper.text()).toContain('未开始')
    expect(wrapper.text()).toContain('查看课程')
  })

  it('进度条宽度与 aria 属性同步', () => {
    const wrapper = mountCard(course({ progressPercent: 44 }))
    const bar = wrapper.find('[role="progressbar"]')
    const fill = wrapper.find('.bar__fill')

    expect(bar.attributes('aria-valuenow')).toBe('44')
    expect(bar.attributes('aria-valuemax')).toBe('100')
    expect(fill.attributes('style')).toContain('width: 44%')
  })

  it('有封面时渲染真实图片，失败后可回退到首字占位', async () => {
    const wrapper = mountCard(platformCourse())
    const img = wrapper.find('.card__cover-img')

    expect(img.exists()).toBe(true)
    expect(img.attributes('src')).toBe('https://example.com/cover.jpg')
    // 懒加载与不带 referrer，避免封面域名防盗链
    expect(img.attributes('loading')).toBe('lazy')

    await img.trigger('error')
    expect(wrapper.find('.card__cover-img').exists()).toBe(false)
    expect(wrapper.find('.card__monogram').text()).toBe('第')
  })

  it('图片加载完成前显示微光，加载后隐藏', async () => {
    const wrapper = mountCard(platformCourse())
    expect(wrapper.find('.card__skeleton').exists()).toBe(true)

    await wrapper.find('.card__cover-img').trigger('load')
    expect(wrapper.find('.card__skeleton').exists()).toBe(false)
    expect(wrapper.find('.card__cover-img').classes()).toContain('is-loaded')
  })

  it('平台 OSS 封面改写为同源代理地址，否则浏览器必然 403', () => {
    const wrapper = mountCard(
      platformCourse({
        course_id: 'oss-1',
        cover: 'https://gjblog.oss-cn-shenzhen.aliyuncs.com/online/abc.jpg',
      }),
    )
    const src = wrapper.find('.card__cover-img').attributes('src')

    expect(src.startsWith('/cover-proxy/online/abc.jpg')).toBe(true)
    expect(src).toContain('x-oss-process=image/resize')
  })

  it('无进度数据时不显示进度条与状态徽标，也不谎报 0%', () => {
    const wrapper = mountCard(platformCourse())

    expect(wrapper.find('[role="progressbar"]').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('0%')
    expect(wrapper.text()).not.toContain('未开始')
    // 仍要展示课程体量信息
    expect(wrapper.text()).toContain('8 讲')
    expect(wrapper.text()).toContain('1 小时 28 分')
  })

  it('无学习记录时不显示假时间', () => {
    const wrapper = mountCard(platformCourse())
    expect(wrapper.text()).not.toContain('上次学习')
  })

  it('有学习记录时展示上次学习时间', () => {
    const wrapper = mountCard(course())
    expect(wrapper.text()).toContain('上次学习')
  })

  it('整卡无障碍名包含标题与课程体量', () => {
    const wrapper = mountCard(course())
    const label = wrapper.find('a').attributes('aria-label')

    expect(label).toContain('数据结构与算法 · 基础篇')
    expect(label).toContain('李老师')
    expect(label).toContain('9 讲')
  })

  it('缺少讲数信息时不显示 0 讲', () => {
    const wrapper = mountCard(
      platformCourse({ lessonCount: 0, videoCount: 0, durationSeconds: 0 }),
    )
    expect(wrapper.text()).not.toContain('0 讲')
  })
})
