import { mockError } from '../adapter'
import { MOCK_COURSES, findMockCourse, toCourseSummary } from '../fixtures/learning'

/**
 * 课程 Mock 处理器（键为 module/action）。
 *
 * 说明：
 * - 课程与学习进度的真实来源是老师平台，本系统后端代理后返回；此处只是后端未就绪时的占位。
 * - 鉴权由后端负责，前端路由守卫只做体验层拦截，因此这里不校验 token。
 * - 分页响应遵循已冻结约定：{ items, page, page_size, total }。
 */
export const learningHandlers = {
  /**
   * 我的课程列表。
   * @param {{params?: {status?: string, keyword?: string, page?: number, page_size?: number}}} ctx
   */
  async 'learning/courses'({ params } = {}) {
    const status = params?.status || 'all'
    const keyword = String(params?.keyword || '').trim()
    const page = Number(params?.page || 1)
    const pageSize = Number(params?.page_size || 12)

    let items = MOCK_COURSES.map(toCourseSummary)

    if (status !== 'all') {
      items = items.filter((course) => course.status === status)
    }

    if (keyword) {
      items = items.filter(
        (course) => course.title.includes(keyword) || course.teacher_name.includes(keyword),
      )
    }

    const total = items.length
    const start = Math.max(0, (page - 1) * pageSize)
    const paged = items.slice(start, start + pageSize)

    // counts 基于全部课程，不受当前筛选影响，供筛选标签展示。
    // 真实后端可选择不返回，前端会退化为不带数字。
    const all = MOCK_COURSES.map(toCourseSummary)
    const counts = {
      all: all.length,
      learning: all.filter((course) => course.status === 'learning').length,
      completed: all.filter((course) => course.status === 'completed').length,
      not_started: all.filter((course) => course.status === 'not_started').length,
    }

    return {
      __delay: 260,
      __data: { items: paged, page, page_size: pageSize, total, counts },
    }
  },

  /** 课程详情（含章节与视频明细）。 */
  async 'learning/course'({ params } = {}) {
    const courseId = params?.courseId
    if (!courseId) {
      throw mockError(400, 'VALIDATION_ERROR', '缺少课程 ID')
    }

    const course = findMockCourse(courseId)
    if (!course) {
      throw mockError(404, 'NOT_FOUND', '课程不存在，或当前账号未获得该课程的授权')
    }

    return { __delay: 220, __data: course }
  },
}
