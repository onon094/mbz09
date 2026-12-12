/**
 * API 模式与 Mock 开关（唯一判定点）。
 *
 * - 开发默认 mock；VITE_API_MODE=real 可整体切换；
 * - VITE_MOCK_MODULES="sales,teaching" 可按模块切换（未列出的模块走真实后端）；
 * - 生产构建强制 real，禁止 Mock 认证/支付/权益。
 */
const RAW_MODE = import.meta.env.VITE_API_MODE
const RAW_MODULES = import.meta.env.VITE_MOCK_MODULES || ''

export const API_MODE = import.meta.env.PROD ? 'real' : RAW_MODE === 'real' ? 'real' : 'mock'

export const MOCK_MODULES = RAW_MODULES.split(',')
  .map((item) => item.trim())
  .filter(Boolean)

export function isMockEnabled() {
  return API_MODE === 'mock'
}

/**
 * @param {string} key service 方法标识，如 'health/ping'
 */
export function isMockedKey(key) {
  if (API_MODE !== 'mock') return false
  if (!MOCK_MODULES.length) return true
  return MOCK_MODULES.some((module) => key.startsWith(`${module}/`))
}
