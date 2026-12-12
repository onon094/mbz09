/**
 * 销售助手（售前客服）接口。
 *
 * 契约（2026-12-12 销售助手前端需求）：
 *   POST /api/v1/sales/chat
 *   { conversation_id, message }
 *   → { reply, intent, options[], courses[], state, lead_saved, contact_masked, form }
 *
 * 约定：
 * - 成功直接返回业务对象，没有 { code, message, data } 外壳（client 已剥掉一层）；
 * - 字段保持 snake_case，不在前端改名为 camelCase，避免回传时错位；
 * - 接口非流式，一次性返回 JSON，不做 SSE；
 * - 身份由后端处理，请求体不自报 user_id / visitor_id。
 */
import { API_ENDPOINTS } from '@/config/endpoints'

import request from './client'

/** 一轮对话应答归一：只做「缺省值兜底」，不改字段名、不猜业务含义。 */
export function adaptChatReply(payload) {
  const data = payload && typeof payload === 'object' ? payload : {}

  const options = Array.isArray(data.options)
    ? data.options
        .filter((item) => item && item.name)
        .map((item) => ({ id: String(item.id ?? item.name), name: String(item.name) }))
    : []

  const courses = Array.isArray(data.courses)
    ? data.courses
        .filter((item) => item && item.name)
        .map((item) => ({
          name: String(item.name),
          // 需求红线 R5：课程卡只展示名称、简介、封面、时长，不含价格与课时。
          intro: String(item.intro ?? ''),
          cover: String(item.cover ?? ''),
          duration: item.duration ?? null,
        }))
    : []

  return {
    reply: String(data.reply ?? ''),
    intent: String(data.intent ?? ''),
    options,
    courses,
    state: {
      level1_id: data.state?.level1_id ?? null,
      level2_id: data.state?.level2_id ?? null,
    },
    lead_saved: Boolean(data.lead_saved),
    // 只展示脱敏联系方式；明文即使被误返回也不进入前端模型。
    contact_masked: data.contact_masked ? String(data.contact_masked) : null,
    form: adaptForm(data.form),
  }
}

/** 留资表单结构：fields 逐项保留，渲染层按 type 决定控件。 */
export function adaptForm(form) {
  if (!form || typeof form !== 'object') return null
  const fields = Array.isArray(form.fields)
    ? form.fields
        .filter((field) => field && field.name)
        .map((field) => ({
          name: String(field.name),
          label: String(field.label ?? field.name),
          type: String(field.type ?? 'text'),
          required: Boolean(field.required),
        }))
    : []

  if (!fields.length) return null

  return {
    action: String(form.action ?? ''),
    title: String(form.title ?? ''),
    fields,
  }
}

export const salesApi = {
  /**
   * 发送一轮消息。
   * @param {{conversationId: string, message: string}} payload
   */
  async chat({ conversationId, message }) {
    const data = await request.post(
      API_ENDPOINTS.sales.chat,
      { conversation_id: conversationId, message },
      { mockKey: 'sales/chat', timeout: 45000 },
    )
    return adaptChatReply(data)
  },
}

export default salesApi
