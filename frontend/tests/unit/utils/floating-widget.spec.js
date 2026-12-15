import { describe, expect, it } from 'vitest'

import {
  clampFloatingPosition,
  floatingEdge,
  panelPositionFor,
} from '@/utils/floatingWidget'

const DESKTOP = { width: 1000, height: 700 }
const MOBILE = { width: 390, height: 700 }
const BUTTON = { width: 112, height: 44 }

describe('悬浮按钮位置', () => {
  it('默认位置保持不变，拖动越界时按桌面边距夹紧', () => {
    expect(clampFloatingPosition({ right: 24, bottom: 24 }, BUTTON, DESKTOP)).toEqual({
      right: 24,
      bottom: 24,
    })
    expect(clampFloatingPosition({ right: 2000, bottom: 2000 }, BUTTON, DESKTOP)).toEqual({
      right: 864,
      bottom: 632,
    })
    expect(clampFloatingPosition({ right: -30, bottom: -20 }, BUTTON, DESKTOP)).toEqual({
      right: 24,
      bottom: 24,
    })
  })

  it('窄屏使用移动端边距，按钮不会移出视口', () => {
    expect(floatingEdge(390)).toBe(12)
    expect(floatingEdge(1024)).toBe(24)
    expect(clampFloatingPosition({ right: 2000, bottom: 2000 }, BUTTON, MOBILE)).toEqual({
      right: 266,
      bottom: 644,
    })
  })
})

describe('客服弹层定位', () => {
  it('优先向上展开，弹层右边缘对齐按钮右边缘', () => {
    const buttonRect = { left: 888, right: 1000, top: 656, bottom: 700 }

    expect(panelPositionFor(buttonRect, { width: 380, height: 520 }, DESKTOP)).toEqual({
      left: 596,
      top: 124,
      maxHeight: 520,
    })
  })

  it('按钮靠近顶部时改为向下展开，避免弹层超出视口', () => {
    const buttonRect = { left: 888, right: 1000, top: 40, bottom: 84 }

    expect(panelPositionFor(buttonRect, { width: 380, height: 520 }, DESKTOP)).toEqual({
      left: 596,
      top: 96,
      maxHeight: 520,
    })
  })

  it('按钮拖到左侧时弹层夹在左边缘，尺寸不足时不返回位置', () => {
    const buttonRect = { left: 60, right: 172, top: 600, bottom: 644 }

    expect(panelPositionFor(buttonRect, { width: 380, height: 520 }, DESKTOP)).toEqual({
      left: 24,
      top: 68,
      maxHeight: 520,
    })
    expect(panelPositionFor(buttonRect, { width: 0, height: 0 }, DESKTOP)).toBeNull()
  })

  it('上下都放不下时按空间较大的一侧限高，避免盖住按钮', () => {
    const buttonRect = { left: 888, right: 1000, top: 300, bottom: 344 }

    expect(panelPositionFor(buttonRect, { width: 380, height: 520 }, DESKTOP)).toEqual({
      left: 596,
      top: 356,
      maxHeight: 320,
    })
  })
})
