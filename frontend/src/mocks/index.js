/**
 * API 模式与 Mock 开关（唯一判定点）。
 *
 * 默认 **real**，Mock 必须显式开启（`VITE_API_MODE=mock`）。
 *
 * 为什么默认值从 mock 改成 real（2026-12-14 事故）：
 * 仓库里只有 `.env.example`、没有 `.env`，`VITE_API_MODE` 读不到值 → 落到 mock，
 * 于是 `authApi.login` 声明的 `mockKey: 'auth/login'` 被 Mock 适配器接管，
 * 只认演示账号 `demo` / `mock1234`。用老师平台真实账号登录必然 401「账号或密码不正确」，
 * 而接口本身（直连平台）单独测又是好的——排查成本极高。
 *
 * 现在的语义：
 * - 未设置 → real（打本站后端 /api/v1，走 Vite proxy）；
 * - `VITE_API_MODE=mock` → 全量 Mock，供离线演示；
 * - `VITE_API_MODE=real` + `VITE_MOCK_MODULES=sales,teaching` → 仅这些模块 Mock；
 * - 生产构建强制 real，禁止 Mock 认证/支付/权益。
 */
const RAW_MODE = import.meta.env.VITE_API_MODE
const RAW_MODULES = import.meta.env.VITE_MOCK_MODULES || ''

export const API_MODE = import.meta.env.PROD ? 'real' : RAW_MODE === 'mock' ? 'mock' : 'real'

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
