/**
 * 布局解析：纯函数，便于测试。
 * meta.layout 优先；未声明时按路径推断，兜底为学员端。
 */
export const LAYOUT = {
  STUDENT: 'student',
  LEARNING: 'learning',
  ADMIN: 'admin',
  BLANK: 'blank',
}

export function resolveLayout(route) {
  const declared = route?.meta?.layout
  if (declared) return declared
  const path = route?.path || ''
  if (path.startsWith('/admin')) return LAYOUT.ADMIN
  if (path.startsWith('/learning/')) return LAYOUT.LEARNING
  return LAYOUT.STUDENT
}
