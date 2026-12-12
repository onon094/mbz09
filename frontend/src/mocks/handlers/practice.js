import { mockError } from '../adapter'
import {
  MOCK_COURSE_VIDEOS,
  MOCK_PRACTICE_COURSES,
  mockCreateSession,
  mockGetSession,
  mockListInProgress,
  mockListSessions,
  mockSubmitAnswers,
} from '../fixtures/practice'

/**
 * 练习 / 考试 Mock（键 practice/*）。
 *
 * 有状态：创建后能立刻查详情、提交后能查结果与历史，便于走完整流程。
 * 课程与视频也在这里提供，让「开始练习」在无平台账号时仍可演示。
 */
export const practiceHandlers = {
  /** 我的课程（练习选课用）。 */
  async 'practice/courses'() {
    return {
      __delay: 220,
      __data: { items: MOCK_PRACTICE_COURSES, page: 1, page_size: 100, total: MOCK_PRACTICE_COURSES.length },
    }
  },

  /** 课程视频（含正文与摘要）。 */
  async 'practice/videos'({ config } = {}) {
    const url = String(config?.url ?? '')
    const matched = url.match(/courses\/([^/]+)\/videos/)
    const courseId = decodeURIComponent(matched?.[1] ?? '')
    const items = MOCK_COURSE_VIDEOS[courseId]
    if (!items) throw mockError(404, 'NOT_FOUND', '课程不存在或没有可用视频')
    return { __delay: 240, __data: { items, total: items.length } }
  },

  async 'practice/session'() {
    return { __delay: 0, __data: { access_token: 'mock-practice-token' } }
  },

  async 'practice/create'({ data } = {}) {
    if (!data?.course_id) throw mockError(422, 'VALIDATION_ERROR', '缺少 course_id')
    if (!data?.course_title) throw mockError(422, 'VALIDATION_ERROR', '缺少 course_title')
    if (data.session_type !== 'chapter_exam' && !data.videos?.length) {
      throw mockError(422, 'VALIDATION_ERROR', '自主练习至少需要 1 个知识点')
    }
    return { __delay: 900, __data: mockCreateSession(data) }
  },

  async 'practice/submit'({ config, data } = {}) {
    const url = String(config?.url ?? '')
    const matched = url.match(/sessions\/([^/]+)\/answers/)
    const practiceId = decodeURIComponent(matched?.[1] ?? '')
    const result = mockSubmitAnswers(practiceId, data?.answers)
    if (!result) throw mockError(404, 'NOT_FOUND', '记录不存在或已被新的练习替换')
    return { __delay: 800, __data: result }
  },

  async 'practice/list'({ params } = {}) {
    const data = mockListSessions({
      sessionType: params?.session_type || '',
      page: Number(params?.page || 1),
      pageSize: Number(params?.page_size || 20),
    })
    return { __delay: 220, __data: data }
  },

  async 'practice/inProgress'() {
    return { __delay: 160, __data: mockListInProgress() }
  },

  async 'practice/detail'({ config } = {}) {
    const url = String(config?.url ?? '')
    const practiceId = decodeURIComponent(url.split('/').pop() || '')
    const detail = mockGetSession(practiceId)
    if (!detail) throw mockError(404, 'NOT_FOUND', '记录不存在或已被新的练习替换')
    return { __delay: 240, __data: detail }
  },
}
