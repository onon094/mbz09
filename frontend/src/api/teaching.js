/**
 * 智能助教接口。
 *
 * 契约（2026-12-12 智能助教前端需求 · 联调定稿）：
 *   POST /api/v1/teaching/ask                                  同步问答
 *   POST /api/v1/teaching/ask/stream                           SSE 流式问答
 *   GET  /api/v1/teaching/conversations                        历史会话
 *   GET  /api/v1/teaching/conversations/{id}/messages          会话消息
 *   GET  /api/v1/teaching/documents/{document_id}/content      课件 Markdown
 *   POST /api/v1/teaching/feedback                             回答反馈
 *
 * 约定：
 * - 字段 snake_case，成功直接返回业务对象；
 * - 失败统一 { code, message, details, request_id }，前端按 code 分支；
 * - 流式接口必须用原生 fetch + ReadableStream（axios 拿不到增量 body）。
 */
import request, { BASE_URL } from './client'
import { ERROR_CODES, normalizeError } from './error'
import { authStorage } from './authStorage'
import { API_ENDPOINTS } from '@/config/endpoints'
import { isMockEnabled, isMockedKey } from '@/mocks'
import { resolveMockHandler } from '@/mocks/registry'

const STREAM_MOCK_KEY = 'teaching/askStream'
const ASK_MOCK_KEY = 'teaching/ask'

/**
 * 出处归一。
 * reader_anchor 是后端按标题规则生成的锚点，前端不得自行拼接磁盘路径或重算锚点。
 */
export function adaptSourceRef(raw) {
  if (!raw || typeof raw !== 'object' || !raw.document_id) return null
  return {
    ref_index: Number(raw.ref_index) || 0,
    document_id: String(raw.document_id),
    document_title: String(raw.document_title ?? ''),
    document_version: Number(raw.document_version) || 0,
    course_id: raw.course_id != null ? String(raw.course_id) : '',
    chunk_id: raw.chunk_id != null ? String(raw.chunk_id) : '',
    heading_path: Array.isArray(raw.heading_path) ? raw.heading_path.map(String) : [],
    reader_anchor: String(raw.reader_anchor ?? ''),
    page_number: Number(raw.page_number) || 0,
    quote: String(raw.quote ?? ''),
  }
}

/** 一条助教回答的归一（同步接口响应 / 流式 done 事件 / 历史消息共用）。 */
export function adaptAnswer(raw) {
  const data = raw && typeof raw === 'object' ? raw : {}
  return {
    conversation_id: String(data.conversation_id ?? ''),
    message_id: String(data.message_id ?? ''),
    answer: String(data.answer ?? ''),
    answer_type: String(data.answer_type ?? 'grounded'),
    from_cache: Boolean(data.from_cache),
    source_refs: Array.isArray(data.source_refs)
      ? data.source_refs.map(adaptSourceRef).filter(Boolean)
      : [],
    created_at: data.created_at ?? null,
    // 实际检索范围：平台课程号与知识库课程目录名是两套编号，界面要如实标注依据来源
    kb_course_id: String(data.kb_course_id ?? ''),
    kb_scope: String(data.kb_scope ?? 'exact'),
  }
}

/** 历史消息归一：user 消息没有 answer_type / source_refs，保持 null/空数组。 */
export function adaptMessage(raw) {
  const data = raw && typeof raw === 'object' ? raw : {}
  return {
    message_id: String(data.message_id ?? ''),
    conversation_id: String(data.conversation_id ?? ''),
    role: data.role === 'user' ? 'user' : 'assistant',
    message: String(data.message ?? ''),
    course_id: data.course_id != null ? String(data.course_id) : '',
    answer_type: data.answer_type ?? null,
    source_refs: Array.isArray(data.source_refs)
      ? data.source_refs.map(adaptSourceRef).filter(Boolean)
      : [],
    sequence_no: Number(data.sequence_no) || 0,
    create_time: data.create_time ?? null,
  }
}

function authHeaders() {
  const token = authStorage.getToken()
  // 统一 Bearer：本系统后端只认 Bearer，平台 token 由后端映射。
  return token ? { Authorization: `Bearer ${token}` } : {}
}

/** fetch 层错误归一：把 HTTP 错误体转成与 axios 一致的 {code,message,status}。 */
async function throwFetchError(response) {
  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }
  const error = new Error(payload?.message || `请求失败（${response.status}）`)
  error.code = payload?.code || statusToCode(response.status)
  error.status = response.status
  error.details = payload?.details ?? null
  error.requestId = payload?.request_id ?? null
  throw normalizeError(error)
}

function statusToCode(status) {
  if (status === 401) return ERROR_CODES.UNAUTHORIZED
  if (status === 403) return ERROR_CODES.FORBIDDEN
  if (status === 404) return ERROR_CODES.NOT_FOUND
  if (status === 409) return ERROR_CODES.CONFLICT
  if (status === 422) return ERROR_CODES.VALIDATION_ERROR
  if (status === 502) return ERROR_CODES.UPSTREAM_ERROR
  if (status >= 500) return ERROR_CODES.INTERNAL_ERROR
  return ERROR_CODES.UNKNOWN
}

/**
 * 解析 SSE 文本流。
 *
 * 只认 event/delta + data JSON 两种行；`event: done` 收尾，`event: error` 抛错。
 * 不假设 chunk 边界与事件边界一致，必须自己按空行切分。
 */
function createSseParser(onEvent) {
  let buffer = ''

  return function push(chunk) {
    buffer += chunk.replace(/\r\n/g, '\n')

    let index = buffer.indexOf('\n\n')
    while (index !== -1) {
      const rawEvent = buffer.slice(0, index)
      buffer = buffer.slice(index + 2)
      parseEvent(rawEvent, onEvent)
      index = buffer.indexOf('\n\n')
    }
  }
}

function parseEvent(rawEvent, onEvent) {
  let event = 'message'
  const dataLines = []

  rawEvent.split('\n').forEach((line) => {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
  })

  if (!dataLines.length) return

  let payload = null
  try {
    payload = JSON.parse(dataLines.join('\n'))
  } catch {
    return
  }
  onEvent(event, payload)
}

/**
 * Mock 模式下的伪流式：先用 mock 处理器拿到最终结果，再按片段调用 onDelta。
 * 目的只是让页面交互与真实流一致，不伪造「真实模型在输出」之外的任何数据。
 */
async function mockStream(payload, { onDelta, onDone }) {
  const handler = resolveMockHandler(STREAM_MOCK_KEY)
  if (!handler) throw Object.assign(new Error('未找到教学问答 Mock 处理器'), { code: 'MOCK_NOT_FOUND' })

  const result = await handler({ data: payload })
  const data = result?.__data ?? result
  const answer = String(data?.answer ?? '')

  // 按 8 字切片，模拟逐段下发。
  const step = 8
  for (let index = 0; index < answer.length; index += step) {
    onDelta?.(answer.slice(index, index + step))
    await new Promise((resolve) => setTimeout(resolve, 16))
  }
  onDone?.(adaptAnswer({ ...data, answer }))
}

export const teachingApi = {
  /**
   * 同步问答（流式失败时的降级路径）。
   * `courseId` 可省略：不传即检索知识库全部课件（助教已取消选课）。
   */
  async ask({ courseId = null, question, conversationId = null }) {
    const data = await requestJson(API_ENDPOINTS.teaching.ask, {
      ...(courseId ? { course_id: courseId } : {}),
      question,
      conversation_id: conversationId,
    })
    return adaptAnswer(data)
  },

  /**
   * 流式问答。
   * @param {{courseId?: string|null, question: string, conversationId?: string|null}} payload
   * @param {{onDelta?: Function, onDone?: Function, signal?: AbortSignal}} handlers
   */
  async askStream({ courseId = null, question, conversationId = null }, { onDelta, onDone, signal } = {}) {
    // 不传 course_id：后端按「全知识库」检索
    const body = {
      ...(courseId ? { course_id: courseId } : {}),
      question,
      conversation_id: conversationId,
    }

    if (isMockEnabled() && isMockedKey(STREAM_MOCK_KEY)) {
      await mockStream(body, { onDelta, onDone })
      return null
    }

    const response = await fetch(`${BASE_URL}${API_ENDPOINTS.teaching.askStream}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream', ...authHeaders() },
      body: JSON.stringify(body),
      signal,
    })

    if (!response.ok || !response.body) await throwFetchError(response)

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let done = null
    let streamError = null

    const push = createSseParser((event, payload) => {
      if (event === 'delta') onDelta?.(String(payload?.content ?? ''))
      else if (event === 'done') done = adaptAnswer(payload)
      else if (event === 'error') {
        streamError = Object.assign(new Error(payload?.message || '生成中断'), {
          code: payload?.code || ERROR_CODES.UPSTREAM_ERROR,
          status: 502,
        })
      }
    })

    try {
      for (;;) {
        const { value, done: finished } = await reader.read()
        if (finished) break
        push(decoder.decode(value, { stream: true }))
        if (streamError) break
      }
    } finally {
      reader.cancel().catch(() => {})
    }

    if (streamError) throw normalizeError(streamError)
    if (done) onDone?.(done)
    return done
  },

  async conversations({ page = 1, pageSize = 20 } = {}) {
    const data = await requestJson(API_ENDPOINTS.teaching.conversations, null, {
      params: { page, page_size: pageSize },
      mockKey: 'teaching/conversations',
    })
    return {
      items: Array.isArray(data?.items)
        ? data.items.map((item) => ({
            conversation_id: String(item.conversation_id ?? ''),
            last_message_time: item.last_message_time ?? null,
            message_count: Number(item.message_count) || 0,
          }))
        : [],
      page: Number(data?.page) || page,
      page_size: Number(data?.page_size) || pageSize,
    }
  },

  async messages(conversationId, { limit = 50, afterSequence = 0 } = {}) {
    const data = await requestJson(API_ENDPOINTS.teaching.messages(conversationId), null, {
      params: { limit, after_sequence: afterSequence },
      mockKey: 'teaching/messages',
    })
    return {
      conversation_id: String(data?.conversation_id ?? conversationId),
      items: Array.isArray(data?.items) ? data.items.map(adaptMessage) : [],
    }
  },

  async deleteConversation(conversationId) {
    const data = await request.delete(API_ENDPOINTS.teaching.conversation(conversationId), {
      mockKey: 'teaching/deleteConversation',
    })
    return {
      deleted: Boolean(data?.deleted ?? true),
      conversation_id: String(data?.conversation_id ?? conversationId),
    }
  },

  async documentContent(documentId) {
    const data = await requestJson(API_ENDPOINTS.teaching.documentContent(documentId), null, {
      mockKey: 'teaching/document',
    })
    return {
      document_id: String(data?.document_id ?? documentId),
      document_title: String(data?.document_title ?? ''),
      document_version: Number(data?.document_version) || 0,
      course_id: data?.course_id != null ? String(data.course_id) : '',
      content_md: String(data?.content_md ?? ''),
      anchors: Array.isArray(data?.anchors)
        ? data.anchors.map((anchor) => ({
            heading_path: Array.isArray(anchor.heading_path) ? anchor.heading_path.map(String) : [],
            reader_anchor: String(anchor.reader_anchor ?? ''),
            page_number: Number(anchor.page_number) || 0,
          }))
        : [],
    }
  },

  async feedback({ conversationId, messageId, rating, reason = '' }) {
    const data = await requestJson(API_ENDPOINTS.teaching.feedback, {
      conversation_id: conversationId,
      message_id: messageId,
      rating,
      reason,
    })
    return { accepted: Boolean(data?.accepted), message_id: String(data?.message_id ?? messageId) }
  },
}

/** 统一 JSON 请求：GET/POST 共用，走 client 以获得 Mock 与错误归一。 */
function requestJson(url, body = null, config = {}) {
  if (body === null) return request.get(url, config)
  return request.post(url, body, config)
}

export default teachingApi
