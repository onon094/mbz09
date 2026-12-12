/**
 * 学情分析接口（learning_analytics，3 个端点）。
 *
 *   GET /api/v1/analytics/students/{student_id}/profile     学习画像
 *   GET /api/v1/analytics/students/{student_id}/trend       掌握度趋势
 *   GET /api/v1/analytics/students/{student_id}/weaknesses  薄弱点归因
 *
 * 字段全部 snake_case；`accuracy` 是 0~1 小数（展示要 ×100，不能直接加 %）；
 * `chapter_title` 恒为 null（后端没有章节字典），由页面降级成「章节 ch_02」。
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
    }
  },

  async trend(studentId) {
    const data = await request.get(API_ENDPOINTS.analytics.trend(studentId), {
      mockKey: 'analytics/trend',
    })
    return {
      student_id: String(data?.student_id ?? studentId),
      points: Array.isArray(data?.points)
        ? data.points.map((point) => ({
            chapter_id: String(point?.chapter_id ?? ''),
            chapter_title: point?.chapter_title ?? null,
            stat_date: String(point?.stat_date ?? ''),
            accuracy: toRate(point?.accuracy),
            sample: Number(point?.sample) || 0,
          }))
        : [],
    }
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
          }))
        : [],
    }
  },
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
