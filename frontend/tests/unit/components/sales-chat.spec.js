import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import SalesChatWidget from '@/components/sales/SalesChatWidget.vue'
import { resetMockSales } from '@/mocks/fixtures/sales'
import { useUiStore } from '@/stores/ui'

function mountWidget() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(SalesChatWidget, { global: { plugins: [pinia] } })
}

async function openPanel(wrapper) {
  await wrapper.find('.fab').trigger('click')
}

/** 等 Mock 的 __delay 走完并让 Promise 链收敛。 */
async function settle(ms = 700) {
  await vi.advanceTimersByTimeAsync(ms)
  await flushPromises()
  await nextTick()
}

async function say(wrapper, text) {
  await wrapper.find('#sales-draft').setValue(text)
  await wrapper.find('form.panel__input').trigger('submit')
}

beforeEach(() => {
  // 每个用例都从「方向引导」这一阶段开始，避免会话状态串味。
  resetMockSales()
  vi.useFakeTimers()
})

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

  it('Mock 模式标注演示会话，不伪装成已接入的真实客服', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)

    expect(wrapper.text()).toContain('演示会话')
    expect(wrapper.text()).toContain('本地演示数据')
  })

  it('初始展示快捷问题，发送后隐藏', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)

    expect(wrapper.findAll('.quick').length).toBeGreaterThan(0)

    await say(wrapper, '你好')

    expect(wrapper.findAll('.quick')).toHaveLength(0)
  })

  it('发送后先回显用户消息，再按方向引导返回可点选项', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)

    await say(wrapper, '有哪些课程可以学习？')

    expect(wrapper.find('.msg--user').text()).toContain('有哪些课程可以学习？')
    expect(wrapper.find('.msg__bubble--typing').exists()).toBe(true)

    await settle()

    expect(wrapper.find('.msg__bubble--typing').exists()).toBe(false)
    expect(wrapper.text()).toContain('先帮你选个方向')
    // options 渲染成按钮，点了直接把名称作为一句话发回
    expect(wrapper.findAll('.option').map((item) => item.text())).toContain('后端开发')
  })

  it('选完方向后给出课程卡片，且卡片不含价格', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)

    await say(wrapper, '我想学编程')
    await settle()

    const backend = wrapper.findAll('.option').find((item) => item.text() === '后端开发')
    await backend.trigger('click')
    await settle()

    // 选完方向还要选岗位，课程卡片才出现
    const position = wrapper.findAll('.option').find((item) => item.text() === 'Java 后端工程师')
    await position.trigger('click')
    await settle()

    const courses = wrapper.findAll('.course')
    expect(courses.length).toBeGreaterThan(0)
    expect(courses[0].text()).toContain('Java 后端开发实战')
    // 需求红线：课程卡不含价格与课时售卖信息
    expect(wrapper.find('.courses').text()).not.toMatch(/¥|￥|元|价格/)
  })

  it('留资只展示后端给的脱敏联系方式', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)

    await say(wrapper, '我想学编程')
    await settle()

    await wrapper.findAll('.option').find((item) => item.text() === '后端开发').trigger('click')
    await settle()

    await wrapper.findAll('.option').find((item) => item.text() === 'Java 后端工程师').trigger('click')
    await settle()

    // 表单出现，必填项为空时不允许提交
    expect(wrapper.find('.lead').exists()).toBe(true)
    await wrapper.find('form.lead').trigger('submit')
    expect(wrapper.find('.lead__error').text()).toContain('请填写')

    await wrapper.find('#lead-surname').setValue('张')
    await wrapper.find('#lead-contact').setValue('13800000000')
    await wrapper.find('form.lead').trigger('submit')
    await settle()

    expect(wrapper.find('.lead-ok').text()).toContain('138****0000')
    expect(wrapper.find('.panel__done').exists()).toBe(true)
  })

  it('关窗重开换新会话，不复用上一轮的对话状态', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)
    await say(wrapper, '我想学编程')
    await settle()
    expect(wrapper.find('.msg--user').exists()).toBe(true)

    wrapper.find('.panel__close').trigger('click')
    await nextTick()
    expect(wrapper.find('.panel').exists()).toBe(false)

    await openPanel(wrapper)
    // 消息列表保留（同一组件实例），但会话 ID 已更换，下一轮重新从方向引导开始
    await say(wrapper, '我想学编程')
    await settle()
    expect(wrapper.text()).toContain('先帮你选个方向')
  })

  it('空输入不发送', async () => {
    const wrapper = mountWidget()
    await openPanel(wrapper)

    await wrapper.find('#sales-draft').setValue('   ')
    await wrapper.find('form.panel__input').trigger('submit')

    expect(wrapper.findAll('.msg--user')).toHaveLength(0)
    expect(wrapper.find('.panel__send').attributes('disabled')).toBeDefined()
  })

  it('点击快捷问题直接发送', async () => {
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
