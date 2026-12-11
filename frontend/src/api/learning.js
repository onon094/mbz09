import { LEARNING_ENDPOINTS, PLATFORM_LIVE } from '@/config/endpoints'
import { pickCourseTheme } from '@/utils/theme'
import { platformApi, stripHtml } from './platform'

import request from './client'

/**
 * 课程与学习接口。
 *
 * 两种数据来源（由 config/endpoints.js 的 PLATFORM_LIVE 决定）：
 * 1. live：直连老师平台 `POST /eduservice/coursefront/getFrontCourseList/{page}/{size}/{subjectId}`；
 * 2. mock / 后端代理：走本系统 request。
 *
 * 平台字段与前端模型的差异全部收敛在下面的 adapt 函数，组件只消费前端模型。
 *
 * 重要事实（实测）：平台课程接口只返回课程级信息，**不含章节、视频与学习进度**。
 * 因此 live 模式下 progressPercent 为 null、chapters 为空数组，
 * 界面据此显示「进度数据待接入」，不伪造进度。
 *
 * 前端模型：
 * {
 *   id, title, cover, intro, teacher, theme,
 *   lessonCount, videoCount, chapterCount, durationSeconds,
 *   progressPercent: number | null,   // null = 平台未提供进度
 *   status: 'learning' | 'completed' | 'not_started',
 *   chapters: [...]
 * }
 */

export const COURSE_STATUS = {
  LEARNING: 'learning',
  COMPLETED: 'completed',
  NOT_STARTED: 'not_started',
}

const KNOWN_STATUS = Object.values(COURSE_STATUS)

function pickNumber(...values) {
  const found = values.find((value) => typeof value === 'number' && Number.isFinite(value))
  return found ?? 0
}

function clampPercent(value) {
  if (!Number.isFinite(value)) return 0
  return Math.min(100, Math.max(0, Math.round(value)))
}

function adaptStatus(raw, progressPercent) {
  const value = String(raw || '').trim()
  if (KNOWN_STATUS.includes(value)) return value
  if (progressPercent === null) return COURSE_STATUS.NOT_STARTED
  if (progressPercent >= 100) return COURSE_STATUS.COMPLETED
  if (progressPercent > 0) return COURSE_STATUS.LEARNING
  return COURSE_STATUS.NOT_STARTED
}

function adaptVideo(raw) {
  if (!raw || typeof raw !== 'object') return null
  return {
    id: raw.id ?? raw.video_id ?? raw.videoId ?? null,
    title: raw.title ?? raw.name ?? '',
    durationSeconds: pickNumber(raw.duration_seconds, raw.durationSeconds, raw.duration),
    completed: Boolean(raw.completed ?? raw.is_completed ?? raw.finished),
  }
}

function adaptChapter(raw) {
  if (!raw || typeof raw !== 'object') return null
  const videos = Array.isArray(raw.videos) ? raw.videos.map(adaptVideo).filter(Boolean) : []
  return {
    id: raw.id ?? raw.chapter_id ?? raw.chapterId ?? null,
    title: raw.title ?? raw.name ?? '',
    videos,
  }
}

/**
 * 课程归一（同时兼容平台原始字段与后端/Mock 字段）。
 *
 * 平台字段：id, title, cover, description(HTML), duration(秒), lessonNum(讲次), subjectId…
 * 后端字段：course_id, intro, chapter_count, progress_percent…
 */
export function adaptCourse(raw) {
  if (!raw || typeof raw !== 'object') return null

  const chapters = Array.isArray(raw.chapters) ? raw.chapters.map(adaptChapter).filter(Boolean) : []
  const rawProgress = raw.progress_percent ?? raw.progressPercent ?? raw.progress
  // 平台不返回进度：只有显式给出数值才算「有进度」，否则为 null（界面显示待接入）。
  const hasProgress = typeof rawProgress === 'number' && Number.isFinite(rawProgress)
  const progressPercent = hasProgress ? clampPercent(rawProgress) : null

  const intro = raw.intro ?? (raw.description ? stripHtml(raw.description) : raw.summary) ?? ''

  return {
    id: raw.id != null ? String(raw.id) : (raw.course_id ?? raw.courseId ?? null),
    title: raw.title ?? raw.name ?? '未命名课程',
    cover: raw.cover || raw.coverUrl || '',
    intro: String(intro || ''),
    teacher: raw.teacher ?? raw.teacher_name ?? raw.teacherName ?? '',
    theme: raw.theme || pickCourseTheme(raw.subjectId ?? raw.subject_id ?? raw.id),
    lessonCount: pickNumber(raw.lessonNum, raw.lesson_count, raw.lessonCount),
    chapterCount: pickNumber(raw.chapter_count, raw.chapterCount) || chapters.length,
    videoCount: pickNumber(raw.video_count, raw.videoCount, raw.lessonNum),
    durationSeconds: pickNumber(raw.duration, raw.duration_seconds, raw.durationSeconds),
    progressPercent,
    hasProgress,
    /** 已完成讲次：后端/Mock 会提供，平台不提供时保持 0（不参与进度判断）。 */
    completedVideoCount: pickNumber(raw.completed_video_count, raw.completedVideoCount),
    lastVideoId: raw.last_video_id ?? raw.lastVideoId ?? null,
    lastVideoTitle: raw.last_video_title ?? raw.lastVideoTitle ?? '',
    lastStudiedAt: raw.last_studied_at ?? raw.lastStudiedAt ?? null,
    status: adaptStatus(raw.status, progressPercent),
    chapters,
  }
}

/**
 * 分页响应归一。
 * 平台：{ current, total, pages, size, hasPrevious, hasNext, items }
 * 后端：{ items, page, page_size, total }
 */
export function adaptCourseList(payload) {
  const container = payload?.data && !Array.isArray(payload.data) ? payload.data : payload || {}
  const rawItems = container.items || container.list || []
  const items = (Array.isArray(rawItems) ? rawItems : []).map(adaptCourse).filter(Boolean)

  return {
    items,
    page: pickNumber(container.page, container.current, container.page_number) || 1,
    pageSize: pickNumber(container.page_size, container.pageSize, container.size) || items.length,
    total: pickNumber(container.total, container.total_count) || items.length,
    pages: pickNumber(container.pages) || 1,
    // counts 为可选扩展：不提供时返回 null，界面退化为不带数字的筛选标签。
    counts: container.counts || null,
  }
}

/**
 * 关键词过滤（平台课程接口不支持服务端搜索，只能按当前页做本地过滤）。
 * 空关键词返回原数组，避免无谓复制。
 */
function filterByKeyword(items, keyword) {
  const kw = String(keyword || '').trim().toLowerCase()
  if (!kw) return items
  return items.filter((item) =>
    `${item.title} ${item.intro}`.toLowerCase().includes(kw),
  )
}

export const learningApi = {
  /**
   * 课程列表。
   * live：直连平台，支持页码与每页条数；关键词过滤在前端完成（平台无该参数）。
   * @param {{page?: number, pageSize?: number, keyword?: string, subjectId?: string|null}} query
   */
  async listCourses(query = {}) {
    const page = query.page || 1
    const pageSize = query.pageSize || 12

    if (PLATFORM_LIVE) {
      const result = await platformApi.coursePage({ page, size: pageSize, subjectId: query.subjectId })
      return {
        items: filterByKeyword(result.items, query.keyword),
        page: result.page,
        pageSize: result.pageSize,
        total: result.total,
        pages: result.pages,
        counts: null,
      }
    }

    const params = {
      status: query.status || 'all',
      keyword: query.keyword || '',
      page,
      page_size: pageSize,
    }
    return request
      .get(LEARNING_ENDPOINTS.courses, { params, mockKey: 'learning/courses' })
      .then(adaptCourseList)
  },

  /**
   * 课程详情。
   *
   * 平台没有「按 ID 取单个课程」的端点，只能从列表中定位：
   * 这里用较大的 size 拉一页（实测总量 38 门，单页足够覆盖）再按 ID 匹配。
   * 章节与视频接口未提供，因此 chapters 恒为空数组，页面据此给出待接入提示。
   */
  async getCourse(courseId) {
    const id = String(courseId)

    if (PLATFORM_LIVE) {
      const page = await platformApi.coursePage({ page: 1, size: 200 })
      const found = page.items.find((item) => item.id === id)
      if (!found) {
        const error = new Error('课程不存在或你已没有该课程的访问权限')
        error.code = 'NOT_FOUND'
        error.status = 404
        error.__normalized = true
        throw error
      }
      return adaptCourse(found)
    }

    return request
      .get(LEARNING_ENDPOINTS.course.replace(':courseId', encodeURIComponent(id)), {
        params: { courseId: id },
        mockKey: 'learning/course',
      })
      .then(adaptCourse)
  },
}

export default learningApi
