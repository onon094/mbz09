/**
 * 接口层：按业务上下文分文件，组件不直接写 URL。
 * 例如：export * from './sales'  / './exam'
 */
import request from './request'

export const healthApi = {
  ping: () => request.get('/health'),
  ready: () => request.get('/health/ready'),
}

export default request

export { sharedAuth } from './shared-auth'
