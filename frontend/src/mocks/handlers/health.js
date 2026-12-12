import { healthFixture, notReadyFixture, readyFixture } from '../fixtures/health'
import { mockError } from '../adapter'

/**
 * 键为 service 方法标识 module/action，不是 URL 路径。
 * 返回数据对象；需要自定义状态码时返回 { __status, __data }。
 */
export const healthHandlers = {
  async 'health/ping'() {
    return { __delay: 120, __data: healthFixture }
  },

  async 'health/ready'({ params } = {}) {
    if (params?.simulate === 'down') {
      throw mockError(503, 'INTERNAL_ERROR', '依赖不可用的模拟场景', notReadyFixture)
    }
    return { __delay: 160, __data: readyFixture }
  },
}
