import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { teachingApi } from '@/api'
import { resetMockTeaching } from '@/mocks/fixtures/teaching'
import { routes } from '@/router/routes'
import TeachingView from '@/views/TeachingView.vue'

/**
 * 智能助教的三态与溯源跳转是需求里最硬的部分：
 * - grounded：答案带 [n] 角标 + 出处卡片；
 * - not_found：明确说没依据，**不显示任何出处**；
 * - degraded：展示降级横幅，仍给出检索片段。
 * 另外 [n] 角标与出处卡片必须走同一个阅读跳转。
 */
async function mountView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = createRouter({ history: createMemoryHistory(), routes })
  await router.push('/teaching')
  await router.isReady()

  const wrapper = mount(TeachingView, { global: { plugins: [pinia, router] } })
  // 不再有课程选择，等副标题渲染即可开始提问
  await waitFor(() => wrapper.find('.chat__sub').text().includes('知识库'))
  return { wrapper, router }
}

/** Mock 流式按 16ms 切片下发，轮询到条件成立再断言，避免写死等待时间。 */
async function waitFor(predicate, { timeout = 3000, interval = 30 } = {}) {
  const started = Date.now()
  while (Date.now() - started < timeout) {
    await flushPromises()
    await nextTick()
    if (predicate()) return true
    await new Promise((resolve) => setTimeout(resolve, interval))
  }
  throw new Error('等待条件超时')
}

async function ask(wrapper, text) {
  await wrapper.find('textarea').setValue(text)
  await wrapper.find('form').trigger('submit')
}

beforeEach(() => {
  resetMockTeaching()
})

describe('智能助教页 · 不再要求选课（2026-12-14 裁决）', () => {
  it('左侧没有课程下拉，直接可提问', async () => {
    const { wrapper } = await mountView()

    expect(wrapper.find('select').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('答疑课程')
    expect(wrapper.find('textarea').attributes('disabled')).toBeUndefined()
  })

  it('副标题与欢迎语都是「知识库全部课件」口径', async () => {
    const { wrapper } = await mountView()

    expect(wrapper.find('.chat__sub').text()).toContain('知识库内全部课件')
    expect(wrapper.text()).not.toContain('所选课程')
  })
})

describe('智能助教页', () => {
  it('有依据时返回答案、引用角标与出处卡片', async () => {
    const { wrapper } = await mountView()

    await ask(wrapper, '知识图谱解决了什么问题？')
    // 流式逐段下发，等整段收完（出现反馈按钮）再断言内容
    await waitFor(() => wrapper.find('.turn__actions').exists())

    expect(wrapper.find('.bubble--user').text()).toContain('知识图谱解决了什么问题')
    expect(wrapper.text()).toContain('知识碎片化')
    // [1] / [2] 角标可点击
    expect(wrapper.findAll('.cite')[0].text()).toBe('[1]')
    // 出处卡片区渲染
    expect(wrapper.find('.refs').exists()).toBe(true)
    expect(wrapper.text()).toContain('参考课件出处')
  })

  it('课件里没有依据时明确说没找到，且不显示出处', async () => {
    const { wrapper } = await mountView()

    await ask(wrapper, '明天天气怎么样')
    await waitFor(() => wrapper.find('.banner--muted').exists())

    expect(wrapper.find('.banner--muted').text()).toContain('未为您编造答案')
    // 关键：not_found 不允许出现任何出处卡片，否则等于编造引用
    expect(wrapper.find('.refs').exists()).toBe(false)
    expect(wrapper.findAll('.cite')).toHaveLength(0)
  })

  it('服务降级时给出横幅，但保留检索片段与出处', async () => {
    const { wrapper } = await mountView()

    await ask(wrapper, '这个知识库的缓存是怎么做的')
    await waitFor(() => wrapper.find('.banner--warn').exists())

    expect(wrapper.find('.banner--warn').text()).toContain('讲解服务暂时繁忙')
    expect(wrapper.find('.refs').exists()).toBe(true)
  })

  it('点引用角标打开课件阅读面板，按锚点定位并高亮原文', async () => {
    const { wrapper } = await mountView()

    await ask(wrapper, '知识图谱解决了什么问题？')
    await waitFor(() => wrapper.find('.turn__actions').exists())

    await wrapper.findAll('.cite')[0].trigger('click')
    await waitFor(() => wrapper.find('.reader').exists())
    await waitFor(() => wrapper.findAll('.quote-mark').length > 0)

    // 只用 document_id 取正文，标题来自接口而不是前端拼的
    expect(wrapper.find('.reader').text()).toContain('00_知识图谱（演示课件）')
    // quote 命中的原文被标记出来，供用户核对
    expect(wrapper.findAll('.quote-mark').length).toBeGreaterThan(0)
  })

  it('未检索的引导语不显示查无资料，缓存回答显示标记', async () => {
    const { wrapper } = await mountView()
    const stream = vi.spyOn(teachingApi, 'askStream')
    try {
      stream.mockImplementationOnce(async (_, { onDone }) => {
        onDone({ answer: '你好，请告诉我你在学什么。', answer_type: 'not_found', kb_scope: 'skipped' })
      })
      await ask(wrapper, '你好')
      await waitFor(() => wrapper.text().includes('请告诉我你在学什么'))
      expect(wrapper.find('.banner--muted').exists()).toBe(false)
      expect(wrapper.find('.refs').exists()).toBe(false)
      stream.mockImplementationOnce(async (_, { onDone }) => {
        onDone({ answer: '课程回答', answer_type: 'grounded', kb_scope: 'all', from_cache: true })
      })
      await ask(wrapper, 'Redis 是什么？')
      await waitFor(() => wrapper.find('.cache-tag').exists())
      expect(wrapper.find('.cache-tag').text()).toContain('命中课件缓存')
    } finally {
      stream.mockRestore()
    }
  })

  it('问题为空时不发请求，也不插入气泡', async () => {
    const { wrapper } = await mountView()

    await ask(wrapper, '   ')
    await flushPromises()

    expect(wrapper.findAll('.turn--user')).toHaveLength(0)
  })

  it('支持删除历史会话并从侧栏移除', async () => {
    const { wrapper } = await mountView()
    await waitFor(() => wrapper.findAll('.conv__del').length > 0)

    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true)
    try {
      await wrapper.find('.conv__del').trigger('click')
      await waitFor(() => wrapper.findAll('.conv__row').length === 0)
      expect(wrapper.text()).toContain('还没有历史会话')
    } finally {
      confirmSpy.mockRestore()
    }
  })

  it('课件阅读器默认聚焦当前章节，支持一键切换完整讲义', async () => {
    const { wrapper } = await mountView()

    await ask(wrapper, '知识图谱解决了什么问题？')
    await waitFor(() => wrapper.find('.turn__actions').exists())

    await wrapper.findAll('.cite')[0].trigger('click')
    await waitFor(() => wrapper.find('.reader').exists())
    await waitFor(() => wrapper.find('.focus-card').exists())

    expect(wrapper.find('.reader__toggle').text()).toBe('查看完整讲义')
    expect(wrapper.find('.reader__body').text()).toContain('结构化表达')
    expect(wrapper.find('.reader__body').text()).not.toContain('为什么需要溯源')

    await wrapper.find('.reader__toggle').trigger('click')
    await nextTick()

    expect(wrapper.find('.reader__toggle').text()).toBe('仅看当前章节')
    expect(wrapper.find('.reader__body').text()).toContain('为什么需要溯源')
  })
})
