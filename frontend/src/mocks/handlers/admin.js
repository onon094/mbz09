import { mockError } from '../adapter'
import {
  mockAddFollowUp,
  mockGetConversation,
  mockGetLead,
  mockListConversations,
  mockListLeads,
} from '../fixtures/admin'

/** 后台管理 Mock（键 admin/*）。 */
export const adminHandlers = {
  async 'admin/leads'({ params } = {}) {
    return {
      __delay: 200,
      __data: mockListLeads({
        status: params?.status || '',
        page: Number(params?.page || 1),
        pageSize: Number(params?.page_size || 20),
      }),
    }
  },

  async 'admin/lead'({ config } = {}) {
    const leadId = decodeURIComponent(String(config?.url ?? '').split('/').pop() || '')
    const lead = mockGetLead(leadId)
    if (!lead) throw mockError(404, 'NOT_FOUND', '线索不存在')
    return { __delay: 180, __data: lead }
  },

  async 'admin/follow-up'({ config, data } = {}) {
    const url = String(config?.url ?? '')
    const matched = url.match(/leads\/([^/]+)\/follow-ups/)
    const leadId = decodeURIComponent(matched?.[1] ?? '')
    if (!String(data?.content ?? '').trim()) {
      throw mockError(422, 'VALIDATION_ERROR', '跟进内容不能为空')
    }
    const result = mockAddFollowUp(leadId, data)
    if (!result) throw mockError(404, 'NOT_FOUND', '线索不存在')
    return { __delay: 260, __data: result }
  },

  async 'admin/conversations'({ params } = {}) {
    return {
      __delay: 200,
      __data: mockListConversations({
        source: params?.source || '',
        page: Number(params?.page || 1),
        pageSize: Number(params?.page_size || 20),
      }),
    }
  },

  async 'admin/conversation'({ config } = {}) {
    const conversationId = decodeURIComponent(String(config?.url ?? '').split('/').pop() || '')
    const data = mockGetConversation(conversationId)
    if (!data) throw mockError(404, 'NOT_FOUND', '会话不存在')
    return { __delay: 180, __data: data }
  },
}
