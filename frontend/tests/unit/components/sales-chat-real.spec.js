import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { salesApi } from '@/api'

/**
 * real 模式：客服已接真实 `POST /api/v1/sales/chat`，因此
 * 输入区与快捷问题都要在，且不能再出现「演示会话」标记。
 * 本轮不校验真实网络返回（后端未接入前端测试环境）。
 */
vi.mock('@/mocks', async (importOriginal) => {
  const actual = await importOriginal()
  return { ...actual, API_MODE: 'real' }
})

import SalesChatWidget from '@/components/sales/SalesChatWidget.vue'

const UUID_V4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

function mountWidget() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(SalesChatWidget, { global: { plugins: [pinia] } })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('智能客服悬浮窗（real 模式）', () => {
  it('不显示演示会话标记', async () => {
    const wrapper = mountWidget()
    await wrapper.find('.fab').trigger('click')

    expect(wrapper.text()).toContain('在线咨询')
    expect(wrapper.text()).not.toContain('演示会话')
  })

  it('保留输入区，允许向真实接口发问', async () => {
    const wrapper = mountWidget()
    await wrapper.find('.fab').trigger('click')

    expect(wrapper.find('#sales-draft').exists()).toBe(true)
    expect(wrapper.find('.panel__send').exists()).toBe(true)
  })

  it('保留快捷问题作为冷启动引导', async () => {
    const wrapper = mountWidget()
    await wrapper.find('.fab').trigger('click')

    expect(wrapper.findAll('.quick').length).toBeGreaterThan(0)
  })

  it('HTTP 非安全上下文下仍向客服接口发送合法 UUID', async () => {
    vi.stubGlobal('crypto', {
      getRandomValues: (bytes) => {
        for (let index = 0; index < bytes.length; index += 1) bytes[index] = index
        return bytes
      },
    })
    const chat = vi.spyOn(salesApi, 'chat').mockResolvedValue({ reply: '好的' })
    const wrapper = mountWidget()
    await wrapper.find('.fab').trigger('click')
    await wrapper.find('.quick').trigger('click')
    await flushPromises()

    expect(chat).toHaveBeenCalledTimes(1)
    expect(chat.mock.calls[0][0].conversationId).toMatch(UUID_V4)
    expect(chat.mock.calls[0][0].message).toBe('我想学编程，学什么方向好？')
  })
})
