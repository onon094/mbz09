/**
 * 后台管理接口（admin_console，5 个端点）。
 *
 *   GET  /api/v1/admin/leads                          线索列表
 *   GET  /api/v1/admin/leads/{id}                     线索详情（含跟进历史）
 *   POST /api/v1/admin/leads/{id}/follow-ups          意向跟进
 *   GET  /api/v1/admin/conversations                  会话列表
 *   GET  /api/v1/admin/conversations/{id}             会话详情
 *
 * 约定：`phone_masked` 由后端脱敏，前端直接展示、不再二次打码；
 * 权限按钮用 admin:lead:read / admin:lead:follow / admin:conversation:read 控制，
 * 但真实拦截仍在后端（前端隐藏只是体验层）。
 */
import { API_ENDPOINTS } from '@/config/endpoints'

import request from './client'

export const LEAD_STATUS = {
  NEW: 'new',
  CONTACTED: 'contacted',
  QUALIFIED: 'qualified',
  CLOSED: 'closed',
}

export const LEAD_STATUS_LABELS = {
  new: '新线索',
  contacted: '已联系',
  qualified: '有意向',
  closed: '已关闭',
}

export const adminApi = {
  async listLeads({ page = 1, pageSize = 20, status = '' } = {}) {
    const params = { page, page_size: pageSize }
    if (status) params.status = status

    const data = await request.get(API_ENDPOINTS.admin.leads, {
      params,
      mockKey: 'admin/leads',
    })
    return {
      items: (Array.isArray(data?.items) ? data.items : []).map(adaptLead),
      page: Number(data?.page) || page,
      page_size: Number(data?.page_size) || pageSize,
      total: Number(data?.total) || 0,
    }
  },

  async getLead(leadId) {
    const data = await request.get(API_ENDPOINTS.admin.lead(leadId), {
      mockKey: 'admin/lead',
    })
    return {
      ...adaptLead(data),
      follow_up_history: (Array.isArray(data?.follow_up_history)
        ? data.follow_up_history
        : []
      ).map((item) => ({
        follow_up_id: String(item?.follow_up_id ?? ''),
        sales_user_id: String(item?.sales_user_id ?? ''),
        content: String(item?.content ?? ''),
        created_at: item?.created_at ?? null,
      })),
      created_at: data?.created_at ?? null,
      updated_at: data?.updated_at ?? null,
    }
  },

  /** 追加一条跟进记录：后端在同一事务内同步最后跟进时间，前端只提交本條内容。 */
  async addFollowUp(leadId, { content, status }) {
    const data = await request.post(
      API_ENDPOINTS.admin.followUps(leadId),
      { content, status },
      { mockKey: 'admin/follow-up' },
    )
    return adaptLead(data?.lead ?? data)
  },

  async listConversations({ page = 1, pageSize = 20, source = '' } = {}) {
    const params = { page, page_size: pageSize }
    if (source) params.source = source

    const data = await request.get(API_ENDPOINTS.admin.conversations, {
      params,
      mockKey: 'admin/conversations',
    })
    return {
      items: (Array.isArray(data?.items) ? data.items : []).map(adaptConversation),
      page: Number(data?.page) || page,
      page_size: Number(data?.page_size) || pageSize,
      total: Number(data?.total) || 0,
    }
  },

  async getConversation(conversationId) {
    const data = await request.get(API_ENDPOINTS.admin.conversation(conversationId), {
      mockKey: 'admin/conversation',
    })
    return {
      ...adaptConversation(data),
      messages: (Array.isArray(data?.messages) ? data.messages : []).map((item) => ({
        message_id: String(item?.message_id ?? ''),
        role: item?.role === 'user' ? 'user' : 'assistant',
        message: String(item?.message ?? ''),
        // 助教回答的溯源信息，可能为 null；这里保留原结构供折叠展示。
        source_refs: Array.isArray(item?.source_refs) ? item.source_refs : null,
        create_time: item?.create_time ?? null,
        sequence_no: Number(item?.sequence_no) || 0,
      })),
    }
  },
}

function adaptLead(raw) {
  const data = raw && typeof raw === 'object' ? raw : {}
  return {
    lead_id: String(data.lead_id ?? ''),
    name: String(data.name ?? ''),
    // 已是脱敏值，原样展示，绝不再打码。
    phone_masked: String(data.phone_masked ?? data.contact_masked ?? ''),
    status: String(data.status ?? 'new'),
    sales_user_id: data.sales_user_id != null ? String(data.sales_user_id) : '',
    conversation_id: data.conversation_id != null ? String(data.conversation_id) : '',
    last_follow_up_at: data.last_follow_up_at ?? null,
    created_at: data.created_at ?? null,
    updated_at: data.updated_at ?? null,
  }
}

function adaptConversation(raw) {
  const data = raw && typeof raw === 'object' ? raw : {}
  return {
    conversation_id: String(data.conversation_id ?? ''),
    source: String(data.source ?? ''),
    message_count: Number(data.message_count) || 0,
    last_message_time: data.last_message_time ?? data.updated_at ?? null,
    created_at: data.created_at ?? null,
    title: String(data.title ?? ''),
  }
}

export default adminApi
