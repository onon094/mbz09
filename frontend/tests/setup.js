import { afterEach, beforeEach } from 'vitest'

import { authStorage } from '@/api/authStorage'

/**
 * 测试环境：每个用例前后清空会话，避免 token 泄漏到下一个用例。
 * authStorage 有模块级内存缓存，必须一并清理；两种 storage 都清，
 * 防止切换持久化介质后出现跨用例污染。
 */
function resetStorage() {
  window.sessionStorage.clear()
  window.localStorage.clear()
  authStorage.clearToken()
}

beforeEach(resetStorage)
afterEach(resetStorage)
