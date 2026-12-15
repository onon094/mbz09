/**
 * 悬浮按钮与客服弹层的视口计算。
 *
 * 按钮位置用「距离视口右边 / 下边的距离」表示，这样收起（胶囊）和展开（圆形 ×）
 * 宽度变化时右边缘与下边缘保持不动，不会在打开客服时跳位。
 */

/** 桌面端悬浮边距，与设计令牌 --sp-5 一致。 */
const DESKTOP_EDGE = 24
/** 移动端悬浮边距，与客服组件在 640px 以下的 CSS 一致。 */
const MOBILE_EDGE = 12
/** 移动端断点；必须与客服组件 CSS 的 media query 保持一致。 */
const MOBILE_BREAKPOINT = 640
/** 弹层与按钮之间的间距，对应设计令牌 --sp-3。 */
const PANEL_GAP = 12

function clamp(value, minimum, maximum) {
  return Math.min(Math.max(value, minimum), maximum)
}

/**
 * 当前布局视口尺寸。
 *
 * 使用 documentElement.clientWidth / clientHeight，不把滚动条宽度算进可用区域；
 * 测试或极端环境下取不到时退回 window.innerWidth / innerHeight。
 */
export function getViewportSize() {
  const root = typeof document !== 'undefined' ? document.documentElement : null
  return {
    width: root?.clientWidth || (typeof window !== 'undefined' ? window.innerWidth : 0),
    height: root?.clientHeight || (typeof window !== 'undefined' ? window.innerHeight : 0),
  }
}

/** 按视口宽度取当前悬浮边距。 */
export function floatingEdge(viewportWidth) {
  return viewportWidth <= MOBILE_BREAKPOINT ? MOBILE_EDGE : DESKTOP_EDGE
}

/**
 * 把「右边距 / 下边距」限制在视口内，保证按钮完整可见且不贴边。
 *
 * @param {{ right: number, bottom: number }} position 期望的右边距和下边距
 * @param {{ width: number, height: number }} size 按钮宽高
 * @param {{ width: number, height: number }} viewport 当前视口
 * @returns {{ right: number, bottom: number }} 限制后的位置
 */
export function clampFloatingPosition(position, size, viewport) {
  const edge = floatingEdge(viewport.width)
  const maxRight = Math.max(edge, viewport.width - edge - size.width)
  const maxBottom = Math.max(edge, viewport.height - edge - size.height)
  return {
    right: Math.round(clamp(position.right, edge, maxRight)),
    bottom: Math.round(clamp(position.bottom, edge, maxBottom)),
  }
}

/**
 * 计算客服弹层的 fixed 定位。
 *
 * 默认让弹层右边缘对齐按钮右边缘并向上展开；上方空间不足时改为向下展开。
 * 上下都放不下时按空间较大的一侧限高，避免弹层盖住按钮或跑出视口。
 *
 * @param {{ top: number, right: number, bottom: number }} buttonRect 按钮在视口中的位置
 * @param {{ width: number, height: number }} panelSize 弹层实际宽高
 * @param {{ width: number, height: number }} viewport 当前视口
 * @returns {{ left: number, top: number, maxHeight: number } | null} 弹层定位；尺寸不可用时返回 null
 */
export function panelPositionFor(buttonRect, panelSize, viewport) {
  if (!panelSize.width || !panelSize.height) return null

  const edge = floatingEdge(viewport.width)
  const maxLeft = Math.max(edge, viewport.width - panelSize.width - edge)
  const left = clamp(buttonRect.right - panelSize.width, edge, maxLeft)

  const aboveSpace = buttonRect.top - PANEL_GAP - edge
  const belowSpace = viewport.height - buttonRect.bottom - PANEL_GAP - edge
  let maxHeight = panelSize.height
  let top
  if (aboveSpace >= panelSize.height) {
    top = buttonRect.top - PANEL_GAP - maxHeight
  } else if (belowSpace >= panelSize.height) {
    top = buttonRect.bottom + PANEL_GAP
  } else if (aboveSpace >= belowSpace) {
    maxHeight = Math.max(0, aboveSpace)
    top = buttonRect.top - PANEL_GAP - maxHeight
  } else {
    maxHeight = Math.max(0, belowSpace)
    top = buttonRect.bottom + PANEL_GAP
  }

  return {
    left: Math.round(left),
    top: Math.round(top),
    maxHeight: Math.round(maxHeight),
  }
}
