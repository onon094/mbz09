import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'

import SalesChatWidget from '@/components/sales/SalesChatWidget.vue'

const POSITION_KEY = 'mbz.sales.fab-position'

/** jsdom 没有 PointerEvent，用 MouseEvent 补齐指针事件字段。 */
class TestPointerEvent extends window.MouseEvent {
  constructor(type, init = {}) {
    super(type, init)
    this.pointerId = init.pointerId ?? 1
    this.pointerType = init.pointerType ?? 'mouse'
    this.isPrimary = init.isPrimary ?? true
  }
}

function mountWidget() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(SalesChatWidget, { global: { plugins: [pinia] } })
}

function stubRect(element, rect) {
  element.getBoundingClientRect = () => ({
    x: rect.left,
    y: rect.top,
    left: rect.left,
    top: rect.top,
    right: rect.right,
    bottom: rect.bottom,
    width: rect.width,
    height: rect.height,
    toJSON: () => rect,
  })
}

function firePointer(target, type, { clientX, clientY }) {
  target.dispatchEvent(
    new TestPointerEvent(type, {
      bubbles: true,
      cancelable: true,
      clientX,
      clientY,
      pointerId: 1,
      button: type === 'pointerdown' ? 0 : -1,
    }),
  )
}

function fireClick(element) {
  element.dispatchEvent(
    new window.MouseEvent('click', {
      bubbles: true,
      cancelable: true,
      detail: 1,
    }),
  )
}

const CLOSED_RECT = {
  left: 888,
  top: 700,
  right: 1000,
  bottom: 744,
  width: 112,
  height: 44,
}

afterEach(() => {
  window.localStorage.clear()
})

describe('智能客服悬浮按钮 · 拖动', () => {
  it('按下并移动后改为绝对定位，松开后不会误触打开客服', async () => {
    const wrapper = mountWidget()
    const fab = wrapper.find('.fab')
    stubRect(fab.element, CLOSED_RECT)

    firePointer(fab.element, 'pointerdown', { clientX: 900, clientY: 710 })
    firePointer(window, 'pointermove', { clientX: 800, clientY: 610 })
    firePointer(window, 'pointerup', { clientX: 800, clientY: 610 })
    await nextTick()

    expect(wrapper.find('.sales').attributes('style')).toContain('right: 124px')
    expect(wrapper.find('.sales').attributes('style')).toContain('bottom: 124px')
    expect(JSON.parse(window.localStorage.getItem(POSITION_KEY))).toEqual({
      right: 124,
      bottom: 124,
    })

    // 浏览器在拖动结束后会补发 click，必须被忽略。
    fireClick(fab.element)
    await nextTick()
    expect(wrapper.find('.panel').exists()).toBe(false)

    fireClick(fab.element)
    await nextTick()
    await flushPromises()
    expect(wrapper.find('.panel').exists()).toBe(true)
  })

  it('拖出视口时组件位置被夹在安全边距内', async () => {
    const wrapper = mountWidget()
    const fab = wrapper.find('.fab')
    stubRect(fab.element, CLOSED_RECT)

    firePointer(fab.element, 'pointerdown', { clientX: 900, clientY: 710 })
    firePointer(window, 'pointermove', { clientX: -2000, clientY: -2000 })
    firePointer(window, 'pointerup', { clientX: -2000, clientY: -2000 })
    await nextTick()

    // 视口 1024x768，按钮 112x44，桌面边距 24。
    expect(wrapper.find('.sales').attributes('style')).toContain('right: 888px')
    expect(wrapper.find('.sales').attributes('style')).toContain('bottom: 700px')
  })

  it('只按下不移动时仍按普通点击打开客服', async () => {
    const wrapper = mountWidget()
    const fab = wrapper.find('.fab')
    stubRect(fab.element, CLOSED_RECT)

    firePointer(fab.element, 'pointerdown', { clientX: 900, clientY: 710 })
    firePointer(window, 'pointerup', { clientX: 900, clientY: 710 })
    fireClick(fab.element)
    await nextTick()

    expect(wrapper.find('.panel').exists()).toBe(true)
    expect(wrapper.find('.sales').attributes('style')).toBeUndefined()
  })

  it('客服展开时拖动按钮，弹层跟随按钮的新位置', async () => {
    const wrapper = mountWidget()
    const fab = wrapper.find('.fab')

    await fab.trigger('click')
    await nextTick()
    expect(wrapper.find('.panel').exists()).toBe(true)

    // 真实浏览器里展开态按钮会缩成 44x44 圆形。
    stubRect(fab.element, {
      left: 956,
      top: 700,
      right: 1000,
      bottom: 744,
      width: 44,
      height: 44,
    })
    stubRect(wrapper.find('.panel').element, {
      left: 0,
      top: 0,
      right: 380,
      bottom: 520,
      width: 380,
      height: 520,
    })

    firePointer(fab.element, 'pointerdown', { clientX: 980, clientY: 720 })
    firePointer(window, 'pointermove', { clientX: 780, clientY: 520 })
    await nextTick()

    const panelStyle = wrapper.find('.panel').attributes('style')
    expect(panelStyle).toContain('left: 420px')
    expect(panelStyle).toContain('top: 24px')
    expect(panelStyle).toContain('max-height: 464px')
  })

  it('刷新后恢复上次拖动的位置', async () => {
    window.localStorage.setItem(POSITION_KEY, JSON.stringify({ right: 300, bottom: 200 }))
    const wrapper = mountWidget()
    stubRect(wrapper.find('.fab').element, CLOSED_RECT)
    await nextTick()
    await nextTick()

    expect(wrapper.find('.sales').attributes('style')).toContain('right: 300px')
    expect(wrapper.find('.sales').attributes('style')).toContain('bottom: 200px')
  })
})
