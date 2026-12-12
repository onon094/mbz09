/**
 * 后台管理 Mock：线索、跟进、会话。
 *
 * `phone_masked` 一律给已脱敏值，前端直接展示不再二次打码。
 * 跟进后会把新记录插入历史，并同步 last_follow_up_at / status，
 * 与「事务内同步最后跟进信息」的后端口径一致。
 */

const leads = new Map([
  [
    'lead-001',
    {
      lead_id: 'lead-001',
      name: '张三',
      phone_masked: '138****5678',
      status: 'contacted',
      sales_user_id: 'sales-1',
      conversation_id: 'conv-demo-0001',
      last_follow_up_at: '2026-12-11T08:00:00Z',
      created_at: '2026-12-01T08:00:00Z',
      updated_at: '2026-12-11T08:00:00Z',
      follow_up_history: [
        {
          follow_up_id: 'f001',
          sales_user_id: 'sales-2',
          content: '已电话沟通，意向较强',
          created_at: '2026-12-11T08:00:00Z',
        },
      ],
    },
  ],
  [
    'lead-002',
    {
      lead_id: 'lead-002',
      name: '李四',
      phone_masked: '139****1234',
      status: 'new',
      sales_user_id: '',
      conversation_id: 'conv-demo-0002',
      last_follow_up_at: null,
      created_at: '2026-12-10T03:20:00Z',
      updated_at: '2026-12-10T03:20:00Z',
      follow_up_history: [],
    },
  ],
  [
    'lead-003',
    {
      lead_id: 'lead-003',
      name: '王五',
      phone_masked: '186****9012',
      status: 'qualified',
      sales_user_id: 'sales-1',
      conversation_id: 'conv-demo-0003',
      last_follow_up_at: '2026-12-09T06:10:00Z',
      created_at: '2026-12-05T09:00:00Z',
      updated_at: '2026-12-09T06:10:00Z',
      follow_up_history: [
        {
          follow_up_id: 'f002',
          sales_user_id: 'sales-1',
          content: '已发送课程大纲，等待回复',
          created_at: '2026-12-09T06:10:00Z',
        },
      ],
    },
  ],
])

const conversations = new Map([
  [
    'conv-demo-0001',
    {
      conversation_id: 'conv-demo-0001',
      source: 'sales',
      message_count: 4,
      last_message_time: '2026-12-12T02:30:00Z',
      created_at: '2026-12-12T02:20:00Z',
      title: '想学后端开发',
      messages: [
        {
          message_id: 'm1',
          role: 'user',
          message: '我想学后端开发',
          source_refs: null,
          sequence_no: 1,
          create_time: '2026-12-12T02:20:00Z',
        },
        {
          message_id: 'm2',
          role: 'assistant',
          message: '好的，先帮你选个方向。这个方向下常见岗位有 Java 后端与 Python 后端。',
          source_refs: null,
          sequence_no: 2,
          create_time: '2026-12-12T02:20:03Z',
        },
      ],
    },
  ],
  [
    'conv-demo-0002',
    {
      conversation_id: 'conv-demo-0002',
      source: 'teaching',
      message_count: 2,
      last_message_time: '2026-12-12T01:10:00Z',
      created_at: '2026-12-12T01:00:00Z',
      title: '知识图谱解决了什么问题',
      messages: [
        {
          message_id: 'm3',
          role: 'user',
          message: '知识图谱解决了什么问题？',
          source_refs: null,
          sequence_no: 1,
          create_time: '2026-12-12T01:00:00Z',
        },
        {
          message_id: 'm4',
          role: 'assistant',
          message: '知识图谱主要解决知识碎片化与实体关系难以表达的问题 [1]。',
          source_refs: [
            {
              ref_index: 1,
              document_title: '00_知识图谱（演示课件）',
              heading_path: ['2. 知识图谱解决了什么问题？', '2.1 结构化表达'],
              page_number: 2,
              quote: '用（主体，关系，客体）三元组表达事实，机器可以直接比较与推理。',
            },
          ],
          sequence_no: 2,
          create_time: '2026-12-12T01:00:05Z',
        },
      ],
    },
  ],
])

export function mockListLeads({ status = '', page = 1, pageSize = 20 } = {}) {
  const all = [...leads.values()]
    .filter((lead) => !status || lead.status === status)
    .sort((left, right) => String(right.updated_at).localeCompare(String(left.updated_at)))

  const start = Math.max(0, (page - 1) * pageSize)
  return {
    items: all.slice(start, start + pageSize).map(toSummary),
    page,
    page_size: pageSize,
    total: all.length,
  }
}

function toSummary(lead) {
  return {
    lead_id: lead.lead_id,
    name: lead.name,
    phone_masked: lead.phone_masked,
    status: lead.status,
    sales_user_id: lead.sales_user_id,
    conversation_id: lead.conversation_id,
    last_follow_up_at: lead.last_follow_up_at,
    created_at: lead.created_at,
    updated_at: lead.updated_at,
  }
}

export function mockGetLead(leadId) {
  return leads.get(String(leadId)) || null
}

export function mockAddFollowUp(leadId, { content, status }) {
  const lead = leads.get(String(leadId))
  if (!lead) return null

  const now = new Date().toISOString()
  lead.follow_up_history = [
    ...lead.follow_up_history,
    {
      follow_up_id: `f-${Date.now()}`,
      sales_user_id: 'sales-demo',
      content: String(content || ''),
      created_at: now,
    },
  ]
  lead.last_follow_up_at = now
  lead.updated_at = now
  if (status) lead.status = status

  return { lead: { ...lead }, follow_up: lead.follow_up_history.at(-1) }
}

export function mockListConversations({ source = '', page = 1, pageSize = 20 } = {}) {
  const all = [...conversations.values()]
    .filter((item) => !source || item.source === source)
    .sort((left, right) => String(right.last_message_time).localeCompare(String(left.last_message_time)))

  const start = Math.max(0, (page - 1) * pageSize)
  return {
    items: all.slice(start, start + pageSize).map((item) => ({
      conversation_id: item.conversation_id,
      source: item.source,
      message_count: item.message_count,
      last_message_time: item.last_message_time,
      created_at: item.created_at,
      title: item.title,
    })),
    page,
    page_size: pageSize,
    total: all.length,
  }
}

export function mockGetConversation(conversationId) {
  return conversations.get(String(conversationId)) || null
}
