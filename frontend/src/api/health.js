import request from './client'

/**
 * 健康检查：仓库中唯一已实现的真实端点，可直接联调。
 * 返回不套 envelope，属于契约内正常情况（C-07 裁决），在此单独适配。
 */
export const healthApi = {
  ping: () => request.get('/health', { mockKey: 'health/ping' }),
  ready: (params) => request.get('/health/ready', { params, mockKey: 'health/ready' }),
}

export default healthApi
