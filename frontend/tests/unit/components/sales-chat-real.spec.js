import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { describe, expect, it, vi } from 'vitest'

/**
 * real 模式下客服接口尚未接入：
 * 必须禁用发送并明确提示，不允许把本地演示回复当作真实能力。
 */
vi.mock('@/mocks', async (importOriginal) => {
  const actual = await importOriginal()
  return { ...actual, API_MODE: 'real' }
})

import SalesChatWidget from '@/components/sales/SalesChatWidget.vue'

function mountWidget() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(SalesChatWidget, { global: { plugins: [pinia] } })
}

describe('智能客服悬浮窗（real 模式）', () => {
  it('展示接口未接入提示，不显示演示会话标记', async () => {
    const wrapper = mountWidget()
    await wrapper.find('.fab').trigger('click')

    expect(wrapper.text()).toContain('接口尚未接入后端')
    expect(wrapper.text()).not.toContain('演示会话')
  })

  it('不渲染输入区，避免发出不存在的请求', async () => {
    const wrapper = mountWidget()
    await wrapper.find('.fab').trigger('click')

    expect(wrapper.find('#sales-draft').exists()).toBe(false)
    expect(wrapper.find('.panel__send').exists()).toBe(false)
  })

  it('不渲染快捷问题', async () => {
    const wrapper = mountWidget()
    await wrapper.find('.fab').trigger('click')

    expect(wrapper.findAll('.quick')).toHaveLength(0)
  })
})
