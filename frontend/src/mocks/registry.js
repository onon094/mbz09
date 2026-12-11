import { authHandlers } from './handlers/auth'
import { healthHandlers } from './handlers/health'
import { learningHandlers } from './handlers/learning'

/** 全部 Mock 处理器，键为 module/action。新增模块时在此合并。 */
export const mockHandlers = {
  ...authHandlers,
  ...healthHandlers,
  ...learningHandlers,
}

export function resolveMockHandler(key) {
  return mockHandlers[key]
}

export function listMockKeys() {
  return Object.keys(mockHandlers)
}
