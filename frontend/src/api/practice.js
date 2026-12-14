/**
 * 自主练习 / 章节考试接口。
 *
 * 只有 5 个端点，全部属于 `self_practice`：
 *   POST /api/v1/practice/sessions                     创建会话（出题）
 *   POST /api/v1/practice/sessions/{id}/answers        提交作答（判分）
 *   GET  /api/v1/practice/sessions                     历史（按 session_type 服务端过滤 + 分页）
 *   GET  /api/v1/practice/sessions/in-progress         未完成（每种类型最多一条）
 *   GET  /api/v1/practice/sessions/{id}                会话详情
 *
 * 关键约束：
 * - 独立 axios 实例：只加 `Authorization: Bearer <practice token>`，绝不带平台 token；
 * - 创建/提交是模型调用，超时 150s；读接口 30s，避免首屏等两分半；
 * - 出题超时不要自动重试（服务端可能已创建并扣额度），提交超时可以重试（幂等）；
 * - exam_paper_generation / exam_grading 没有 REST，前端不调它们。
 */
import axios from 'axios'

import { API_ENDPOINTS } from '@/config/endpoints'
import { isMockedKey } from '@/mocks'
import { createMockAdapter } from '@/mocks/adapter'
import { resolveMockHandler } from '@/mocks/registry'

import { authStorage } from './authStorage'
import { normalizeError } from './error'
import { ensurePracticeToken, practiceToken } from './practiceToken'

const BASE_URL = import.meta.env.VITE_API_BASE || '/api/v1'
const WRITE_TIMEOUT = 150000
const READ_TIMEOUT = 30000

const mockAdapter = createMockAdapter({ resolve: resolveMockHandler, isMocked: isMockedKey })

/** 由页面在进入时注入，用于按平台用户隔离 Token。 */
let currentIdentity = null

export function setPracticeIdentity(identity) {
  currentIdentity = identity || null
}

function buildClient() {
  const instance = axios.create({ baseURL: BASE_URL, timeout: READ_TIMEOUT })

  instance.interceptors.request.use((config) => {
    // 练习接口在后端校验的是本站 JWT（get_current_user）。练习凭证只在「开始练习/考试」
    // 出题时领取，若这里只认练习凭证，登录后直接进记录/结果页会因缺 Authorization 而 401。
    const token = practiceToken.get(currentIdentity) || authStorage.getToken()
    if (token) config.headers.Authorization = `Bearer ${token}`

    if (config.mockKey && isMockedKey(config.mockKey)) {
      config.adapter = mockAdapter
      // Mock 下没有真实 Token 校验，补一个占位值让请求形态与真实一致。
      if (!config.headers.Authorization) config.headers.Authorization = 'Bearer mock-practice-token'
    }
    return config
  })

  instance.interceptors.response.use(
    (response) => response.data,
    (error) => {
      const normalized = normalizeError(error)
      // 401 只清练习 Token：平台登录态失效由平台客户端负责，不在这里连带清掉。
      if (normalized.status === 401) practiceToken.clear(currentIdentity)
      return Promise.reject(normalized)
    },
  )

  return instance
}

const practiceClient = buildClient()

export const practiceApi = {
  /**
   * 创建会话（出题）。
   * @param {object} payload 见需求 §5.5：session_type / course_id / course_title / videos[]
   */
  async createSession(payload) {
    const data = await practiceClient.post(API_ENDPOINTS.practice.sessions, payload, {
      timeout: WRITE_TIMEOUT,
      mockKey: 'practice/create',
    })
    return normalizeSession(data)
  },

  /**
   * 提交作答（判分）。已提交会话重复提交是幂等的，可直接重试。
   * @param {string} practiceId
   * @param {Array<{question_id: string, answer_content: any}>} answers
   */
  async submitAnswers(practiceId, answers) {
    const data = await practiceClient.post(
      API_ENDPOINTS.practice.answers(practiceId),
      { answers },
      { timeout: WRITE_TIMEOUT, mockKey: 'practice/submit' },
    )
    return normalizeResult(data)
  },

  /** 历史列表：必须服务端按 session_type 过滤 + 分页，不要拉全量再前端筛。 */
  async listSessions({ sessionType, page = 1, pageSize = 20 } = {}) {
    const params = { page, page_size: pageSize }
    if (sessionType) params.session_type = sessionType

    const data = await practiceClient.get(API_ENDPOINTS.practice.sessions, {
      params,
      mockKey: 'practice/list',
    })
    return {
      items: Array.isArray(data?.items) ? data.items.map(normalizeSessionSummary) : [],
      page: Number(data?.page) || page,
      page_size: Number(data?.page_size) || pageSize,
      total: Number(data?.total) || 0,
    }
  },

  /** 未完成会话：每种类型最多一条。 */
  async listInProgress() {
    const data = await practiceClient.get(API_ENDPOINTS.practice.inProgress, {
      mockKey: 'practice/inProgress',
    })
    return {
      items: Array.isArray(data?.items) ? data.items.map(normalizeSessionSummary) : [],
      total: Number(data?.total) || 0,
    }
  },

  async getSessionDetail(practiceId) {
    const data = await practiceClient.get(API_ENDPOINTS.practice.session(practiceId), {
      mockKey: 'practice/detail',
    })
    return normalizeSessionDetail(data)
  },
}

/** 创建响应归一：题量/满分一律用接口值，不写死 15/150。 */
function normalizeSession(raw) {
  const data = raw && typeof raw === 'object' ? raw : {}
  return {
    practice_id: String(data.practice_id ?? ''),
    session_type: data.session_type === 'chapter_exam' ? 'chapter_exam' : 'practice',
    question_count: Number(data.question_count) || 0,
    full_score: toNumberOrNull(data.full_score),
    warnings: Array.isArray(data.warnings) ? data.warnings.map(String) : [],
    questions: Array.isArray(data.questions) ? data.questions.map(normalizeQuestion) : [],
  }
}

function normalizeSessionSummary(raw) {
  const data = raw && typeof raw === 'object' ? raw : {}
  return {
    practice_id: String(data.practice_id ?? ''),
    session_type: data.session_type === 'chapter_exam' ? 'chapter_exam' : 'practice',
    course_title: String(data.course_title ?? ''),
    question_count: Number(data.question_count) || 0,
    correct_count: Number(data.correct_count) || 0,
    total_score: toNumberOrNull(data.total_score),
    full_score: toNumberOrNull(data.full_score),
    started_at: data.started_at ?? null,
    submitted_at: data.submitted_at ?? null,
    status: data.status === 'submitted' ? 'submitted' : 'in_progress',
  }
}

function normalizeSessionDetail(raw) {
  const data = raw && typeof raw === 'object' ? raw : {}
  return {
    ...normalizeSessionSummary(data),
    course_id: data.course_id != null ? String(data.course_id) : '',
    video_ids: Array.isArray(data.video_ids) ? data.video_ids.map(String) : [],
    questions: Array.isArray(data.questions) ? data.questions.map(normalizeQuestion) : [],
  }
}

/**
 * 题目归一。
 * 未提交时后端不会下发 answer_content / score / is_correct 等键，
 * 这里统一转成 undefined，页面据此判断「能不能展示答案」。
 */
export function normalizeQuestion(raw) {
  const data = raw && typeof raw === 'object' ? raw : {}
  const content = data.content && typeof data.content === 'object' ? data.content : {}

  return {
    question_id: String(data.question_id ?? ''),
    sort_order: Number(data.sort_order) || 0,
    question_type: String(data.question_type ?? ''),
    full_score: toNumberOrNull(data.full_score),
    content: {
      stem: String(content.stem ?? ''),
      options: Array.isArray(content.options) ? content.options.map(String) : [],
      code: content.code != null ? String(content.code) : '',
      blanks: Number(content.blanks) || 0,
      scenario: content.scenario != null ? String(content.scenario) : '',
    },
    // 判分后才有
    answer_content: data.answer_content === undefined ? undefined : data.answer_content,
    is_correct: data.is_correct === undefined ? undefined : data.is_correct,
    score: data.score === undefined ? undefined : toNumberOrNull(data.score),
    grading_status: data.grading_status ?? undefined,
    feedback: data.feedback ?? undefined,
    reference_answer: data.reference_answer ?? undefined,
    explanation: data.explanation ?? undefined,
  }
}

function normalizeResult(raw) {
  const data = raw && typeof raw === 'object' ? raw : {}
  return {
    practice_id: String(data.practice_id ?? ''),
    total_score: toNumberOrNull(data.total_score),
    full_score: toNumberOrNull(data.full_score),
    question_count: Number(data.question_count) || 0,
    correct_count: Number(data.correct_count) || 0,
    results: Array.isArray(data.results)
      ? data.results.map((item) => ({
          question_id: String(item?.question_id ?? ''),
          question_type: String(item?.question_type ?? ''),
          is_correct: item?.is_correct ?? null,
          score: toNumberOrNull(item?.score),
          full_score: toNumberOrNull(item?.full_score),
          grading_status: String(item?.grading_status ?? 'pending'),
          feedback: item?.feedback ?? null,
          reference_answer: item?.reference_answer ?? null,
          explanation: item?.explanation ?? null,
        }))
      : [],
  }
}

/** null 与 0 必须区分：null 表示「未评分」，0 表示「真的 0 分」。 */
function toNumberOrNull(value) {
  if (value === null || value === undefined || value === '') return null
  const num = Number(value)
  return Number.isFinite(num) ? num : null
}

export { ensurePracticeToken }
export default practiceApi
