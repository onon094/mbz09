/** 练习、考试和账号详情仅使用服务端代理返回的授权记录。 */
import { LEARNING_ENDPOINTS } from '@/config/endpoints'
import request from './client'

export const courseSource = {
  async myCourses() {
    return this.authorizedCourses()
  },

  async authorizedCourses() {
    const courses = new Map()
    let pages = 1
    for (let page = 1; page <= pages; page += 1) {
      const data = await request.get(LEARNING_ENDPOINTS.courses, {
        params: { page, page_size: 100 },
        mockKey: 'practice/courses',
      })
      if (page === 1) pages = Number(data.pages) || 1
      const items = data.items
      if (!items.length) break
      const previous = courses.size
      for (const item of items) {
        const id = String(item.id ?? item.course_id)
        courses.set(id, { ...item, id, theme: item.theme || 'indigo' })
      }
      if (courses.size === previous) break
    }
    return [...courses.values()]
  },

  /** 本站课程投影：由知识库已入库的课件反推，仅用于课件目录，禁止作为已授权课程兜底。 */
  async localCourses() {
    const data = await request.get('/learning/my-courses', {
      params: { page: 1, page_size: 100 },
      mockKey: 'practice/courses',
    })
    const items = Array.isArray(data?.items) ? data.items : []
    return items.map((item) => ({
      id: String(item.id ?? item.course_id ?? ''),
      title: String(item.title ?? ''),
      cover: String(item.cover ?? ''),
      theme: item.theme || 'indigo',
      lessonCount: Number(item.lessonCount ?? item.lesson_count ?? 0) || 0,
    }))
  },

  /**
   * 课程视频（含章节、时长、正文、摘要）。
   * 统一转成练习后端要的 snake_case，不做 camelCase 回传。
   * @returns {Promise<Array<{video_id, chapter_id, title, duration_seconds, course_document, summary}>>}
   */
  async videos(courseId) {
    const data = await request.get(`/learning/courses/${encodeURIComponent(courseId)}/videos`, {
      params: { page: 1, page_size: 100 },
      mockKey: 'practice/videos',
    })
    const items = Array.isArray(data?.items) ? data.items : []
    return items.map((item) => ({
      video_id: String(item.video_id ?? ''),
      chapter_id: item.chapter_id != null ? String(item.chapter_id) : null,
      title: String(item.title ?? ''),
      duration_seconds: Number(item.duration_seconds ?? 0) || 0,
      course_document: String(item.course_document ?? ''),
      summary: String(item.summary ?? ''),
    }))
  },
}

export default courseSource
