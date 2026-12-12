import { mockError } from '../adapter'
import { salesReply } from '../fixtures/sales'

/**
 * 销售助手 Mock（键 sales/chat）。
 * 与服务端一致：一次返回完整 JSON，不做流式。
 */
export const salesHandlers = {
  async 'sales/chat'({ data } = {}) {
    const conversationId = data?.conversation_id
    const message = String(data?.message ?? '').trim()

    if (!conversationId) throw mockError(422, 'VALIDATION_ERROR', '缺少 conversation_id')
    if (!message) throw mockError(422, 'VALIDATION_ERROR', '消息不能为空')

    return { __delay: 420, __data: salesReply(conversationId, message) }
  },
}
