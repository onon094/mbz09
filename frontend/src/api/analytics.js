/**
 * 学情分析接口（learning_analytics，3 个端点）。
 *
 *   GET /api/v1/analytics/students/{student_id}/profile     学习画像
 *   GET /api/v1/analytics/students/{student_id}/trend       掌握度趋势
 *   GET /api/v1/analytics/students/{student_id}/weaknesses  薄弱点归因
 *
 * 字段全部 snake_case；`accuracy` 是 0~1 小数（展示要 ×100，不能直接加 %）；
 * `chapter_title` 由后端从老师平台 getChapterVideo 解析（章节名，不是编号）；
 * 平台取不到时才为空，页面统一降级成「未命名章节」，不显示雪花 ID。
 */
import { API_ENDPOINTS } from '@/config/endpoints'

import request from './client'

export const analyticsApi = {
  async profile(studentId) {
    const data = await request.get(API_ENDPOINTS.analytics.profile(studentId), {
      mockKey: 'analytics/profile',
    })
    return {
      student_id: String(data?.student_id ?? studentId),
      accuracy: toRate(data?.accuracy),
      subjective_avg: toNumberOrNull(data?.subjective_avg),
      last_active_at: data?.last_active_at ?? null,
      // 分章节明细（后端按作答量倒序给；章节名来自平台 getChapterVideo）
      chapters: Array.isArray(data?.chapters)
        ? data.chapters.map((item) => ({
            chapter_id: String(item?.chapter_id ?? ''),
            chapter_title: item?.chapter_title ?? null,
            judged_total: Number(item?.judged_total) || 0,
            judged_correct: Number(item?.judged_correct) || 0,
            accuracy: toRate(item?.accuracy),
          }))
        : [],
    }
  },

  async trend(studentId) {
    const data = await request.get(API_ENDPOINTS.analytics.trend(studentId), {
      mockKey: 'analytics/trend',
    })
    const points = Array.isArray(data?.points)
      ? data.points.map((point) => ({
          chapter_id: String(point?.chapter_id ?? ''),
          chapter_title: point?.chapter_title ?? null,
          stat_date: String(point?.stat_date ?? ''),
          accuracy: toRate(point?.accuracy),
          sample: Number(point?.sample) || 0,
        }))
      : []

    // 后端 D05 起直接给 `dates` + `series`；老接口/Mock 只给扁平 points，
    // 这里就地补一份，保证图表始终按章节分组、缺日期可断开。
    const dates = Array.isArray(data?.dates) && data.dates.length
      ? data.dates.map((day) => String(day))
      : [...new Set(points.map((point) => point.stat_date).filter(Boolean))].sort()

    const series = Array.isArray(data?.series) && data.series.length
      ? data.series.map((item) => ({
          chapter_id: String(item?.chapter_id ?? ''),
          chapter_title: item?.chapter_title ?? null,
          points: (Array.isArray(item?.points) ? item.points : []).map((point) => ({
            stat_date: String(point?.stat_date ?? ''),
            accuracy: toRate(point?.accuracy),
            sample: Number(point?.sample) || 0,
          })),
        }))
      : groupByChapter(points)

    return { student_id: String(data?.student_id ?? studentId), points, dates, series }
  },

  async weaknesses(studentId) {
    const data = await request.get(API_ENDPOINTS.analytics.weaknesses(studentId), {
      mockKey: 'analytics/weaknesses',
    })
    return {
      student_id: String(data?.student_id ?? studentId),
      items: Array.isArray(data?.items)
        ? data.items.map((item) => ({
            chapter_id: String(item?.chapter_id ?? ''),
            chapter_title: item?.chapter_title ?? null,
            accuracy: toRate(item?.accuracy),
            reason: String(item?.reason ?? ''),
            actions: Array.isArray(item?.actions)
              ? item.actions.map((action) => ({
                  type: String(action?.type ?? ''),
                  target: String(action?.target ?? ''),
                  description: String(action?.description ?? ''),
                }))
              : [],
            source: String(item?.source ?? ''),
            // D06：错题题干摘要（最多 5 条）。没有题干时后端返回空数组，不编造。
            wrong_questions: Array.isArray(item?.wrong_questions)
              ? item.wrong_questions.map((stem) => String(stem))
              : [],
          }))
        : [],
    }
  },
}

/** 扁平点 → 按章节分组（后端未提供 series 时的兜底）。 */
function groupByChapter(points) {
  const grouped = new Map()
  for (const point of points) {
    if (!point.chapter_id || !point.stat_date) continue
    if (!grouped.has(point.chapter_id)) grouped.set(point.chapter_id, [])
    grouped.get(point.chapter_id).push({
      stat_date: point.stat_date,
      accuracy: point.accuracy,
      sample: point.sample,
    })
  }
  return [...grouped.entries()].map(([chapterId, items]) => ({
    chapter_id: chapterId,
    chapter_title: points.find((point) => point.chapter_id === chapterId)?.chapter_title ?? null,
    points: items.sort((left, right) => (left.stat_date < right.stat_date ? -1 : 1)),
  }))
}

function toRate(value) {
  if (value === null || value === undefined || value === '') return null
  const num = Number(value)
  return Number.isFinite(num) ? Math.min(1, Math.max(0, num)) : null
}

function toNumberOrNull(value) {
  if (value === null || value === undefined || value === '') return null
  const num = Number(value)
  return Number.isFinite(num) ? num : null
}

export default analyticsApi
