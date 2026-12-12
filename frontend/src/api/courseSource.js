/**
 * 课程来源（练习 / 助教选课用）。
 *
 * 老师平台提供两个不同接口，用途必须分开：
 * - `getFrontCourseList`：平台上架的全部课程（课程中心浏览用）；
 * - `getUsersCourseList`：当前账号**已授权**的课程（练习出题、助教答疑的范围）。
 *
 * 因此这里单独封装「我的课程」与「课程视频」：
 * - 直连平台（PLATFORM_LIVE）时走平台接口；
 * - Mock / 后端代理时走本系统 request，键为 practice/courses 与 practice/videos。
 */
import { PLATFORM_LIVE } from '@/config/endpoints'

import request from './client'
import { platformApi } from './platform'

export const courseSource = {
  /**
   * 我的课程（已授权）。
   * @returns {Promise<Array<{id, title, cover, theme, lessonCount}>>}
   */
  async myCourses() {
    if (PLATFORM_LIVE) {
      const page = await platformApi.myCourses({ page: 1, size: 100 })
      return page.items
    }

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
    if (PLATFORM_LIVE) {
      const result = await platformApi.courseVideos(courseId, { page: 1, size: 100 })
      return result.items
    }

    const data = await request.get(`/learning/courses/${encodeURIComponent(courseId)}/videos`, {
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
