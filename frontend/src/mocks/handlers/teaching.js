import { mockError } from '../adapter'
import {
  MOCK_DOCUMENT,
  mockAsk,
  mockConversations,
  mockDeleteConversation,
  mockMessages,
} from '../fixtures/teaching'

/**
 * 智能助教 Mock（键 teaching/*）。
 *
 * askStream 不是真的 SSE：api/teaching.js 在 Mock 模式下拿到最终结果后
 * 自己切片回调 onDelta，页面交互与真实流一致，但不伪造别的数据。
 */
export const teachingHandlers = {
  // course_id 可选：不传即「全知识库答疑」（与真实后端一致）
  async 'teaching/ask'({ data } = {}) {
    if (!String(data?.question ?? '').trim()) {
      throw mockError(422, 'VALIDATION_ERROR', '问题不能为空')
    }
    return { __delay: 600, __data: mockAsk(data) }
  },

  async 'teaching/askStream'({ data } = {}) {
    if (!String(data?.question ?? '').trim()) {
      throw mockError(422, 'VALIDATION_ERROR', '问题不能为空')
    }
    // 交给 mockStream 切片，这里不进 adapter 的延迟逻辑，避免等待两次。
    return { __delay: 0, __data: mockAsk(data) }
  },

  async 'teaching/conversations'() {
    return { __delay: 160, __data: mockConversations() }
  },

  async 'teaching/messages'({ config, params } = {}) {
    const url = String(config?.url ?? '')
    const matched = url.match(/conversations\/([^/]+)\/messages/)
    const conversationId = decodeURIComponent(matched?.[1] ?? params?.conversation_id ?? '')
    const data = mockMessages(conversationId)
    if (!data) throw mockError(404, 'NOT_FOUND', '会话不存在')
    return { __delay: 160, __data: data }
  },

  async 'teaching/deleteConversation'({ config, params } = {}) {
    const url = String(config?.url ?? '')
    const matched = url.match(/conversations\/([^/]+)$/)
    const conversationId = decodeURIComponent(matched?.[1] ?? params?.conversation_id ?? '')
    if (!mockDeleteConversation(conversationId)) {
      throw mockError(404, 'NOT_FOUND', '会话不存在')
    }
    return { __delay: 100, __data: { deleted: true, conversation_id: conversationId } }
  },

  async 'teaching/document'() {
    return { __delay: 120, __data: MOCK_DOCUMENT }
  },

  async 'teaching/feedback'({ data } = {}) {
    return {
      __delay: 120,
      __data: { accepted: true, message_id: String(data?.message_id ?? '') },
    }
  },
}
