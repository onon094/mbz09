import { adminHandlers } from './handlers/admin'
import { analyticsHandlers } from './handlers/analytics'
import { authHandlers } from './handlers/auth'
import { healthHandlers } from './handlers/health'
import { learningHandlers } from './handlers/learning'
import { practiceHandlers } from './handlers/practice'
import { salesHandlers } from './handlers/sales'
import { teachingHandlers } from './handlers/teaching'

/** 全部 Mock 处理器，键为 module/action。新增模块时在此合并。 */
export const mockHandlers = {
  ...adminHandlers,
  ...analyticsHandlers,
  ...authHandlers,
  ...healthHandlers,
  ...learningHandlers,
  ...practiceHandlers,
  ...salesHandlers,
  ...teachingHandlers,
}

export function resolveMockHandler(key) {
  return mockHandlers[key]
}

export function listMockKeys() {
  return Object.keys(mockHandlers)
}
