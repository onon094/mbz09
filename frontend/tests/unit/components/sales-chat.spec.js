import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'

import SalesChatWidget from '@/components/sales/SalesChatWidget.vue'
import { useUiStore } from '@/stores/ui'

function mountWidget() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(SalesChatWidget, { global: { plugins: [pinia] } })
}

async function openPanel(wrapper) {
  await wrapper.find('.fab').trigger('click')
}

afterEach(() => {
  vi.useRealTimers()
})

describe('智能客服悬浮窗', () => {
  it('默认收起，只显示悬浮按钮', () => {
    const wrapper = mountWidget()

    expect(wrapper.find('.panel').exists()).toBe(false)
    expect(wrapper.find('.fab').attributes('aria-expanded')).toBe('false')
    expect(wrapper.find('.fab').text()).toContain('智能客服')
  })

  it('点击悬浮按钮展开面板并展示欢迎语', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)

    expect(wrapper.find('.panel').exists()).toBe(true)
    expect(wrapper.find('.fab').attributes('aria-expanded')).toBe('true')
    expect(wrapper.text()).toContain('我是码帮智智能客服')
  })

  it('面板内持续标注演示会话，不伪装成已接通的真实客服', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)

    expect(wrapper.text()).toContain('演示会话')
    expect(wrapper.text()).toContain('客服接口待接入')
  })

  it('初始展示快捷问题，发送后隐藏', async () => {
    vi.useFakeTimers()
    const wrapper = mountWidget()
    await openPanel(wrapper)

    expect(wrapper.findAll('.quick').length).toBeGreaterThan(0)

    await wrapper.find('#sales-draft').setValue('你好')
    await wrapper.find('form').trigger('submit')

    expect(wrapper.findAll('.quick')).toHaveLength(0)
  })

  it('发送后先回显用户消息，再给出演示回复', async () => {
    vi.useFakeTimers()
    const wrapper = mountWidget()
    await openPanel(wrapper)

    await wrapper.find('#sales-draft').setValue('有哪些课程可以学习？')
    await wrapper.find('form').trigger('submit')

    expect(wrapper.find('.msg--user').text()).toContain('有哪些课程可以学习？')
    expect(wrapper.find('.msg__bubble--typing').exists()).toBe(true)

    await vi.advanceTimersByTimeAsync(700)
    await flushPromises()

    expect(wrapper.find('.msg__bubble--typing').exists()).toBe(false)
    expect(wrapper.text()).toContain('「我的课程」')
  })

  it('购买类问题引导回老师平台，不暗示本平台可下单', async () => {
    vi.useFakeTimers()
    const wrapper = mountWidget()
    await openPanel(wrapper)

    await wrapper.find('#sales-draft').setValue('这个课程多少钱？怎么购买？')
    await wrapper.find('form').trigger('submit')
    await vi.advanceTimersByTimeAsync(700)
    await flushPromises()

    expect(wrapper.text()).toContain('老师平台完成')
    expect(wrapper.text()).toContain('不提供购买流程')
  })

  it('未匹配的问题给出引导性兜底，不编造答案', async () => {
    vi.useFakeTimers()
    const wrapper = mountWidget()
    await openPanel(wrapper)

    await wrapper.find('#sales-draft').setValue('帮我写一篇论文')
    await wrapper.find('form').trigger('submit')
    await vi.advanceTimersByTimeAsync(700)
    await flushPromises()

    expect(wrapper.text()).toContain('需要更具体的信息')
  })

  it('空输入不发送', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)

    await wrapper.find('#sales-draft').setValue('   ')
    await wrapper.find('form').trigger('submit')

    expect(wrapper.findAll('.msg--user')).toHaveLength(0)
    expect(wrapper.find('.panel__send').attributes('disabled')).toBeDefined()
  })

  it('点击快捷问题直接发送', async () => {
    vi.useFakeTimers()
    const wrapper = mountWidget()
    await openPanel(wrapper)

    await wrapper.find('.quick').trigger('click')

    expect(wrapper.findAll('.msg--user')).toHaveLength(1)
  })

  it('按 Esc 关闭面板', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)
    expect(wrapper.find('.panel').exists()).toBe(true)

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await nextTick()

    expect(wrapper.find('.panel').exists()).toBe(false)
  })

  it('状态由 ui store 统一控制，供首页入口复用', async () => {
    const wrapper = mountWidget()
    const ui = useUiStore()

    ui.setSalesWidgetOpen(true)
    await nextTick()
    expect(wrapper.find('.panel').exists()).toBe(true)

    ui.setSalesWidgetOpen(false)
    await nextTick()
    expect(wrapper.find('.panel').exists()).toBe(false)
  })
})
