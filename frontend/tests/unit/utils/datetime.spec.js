import { describe, expect, it } from 'vitest'

import { formatDateTime, formatDuration, formatRelativeDay } from '@/utils/datetime'

/** 固定「当前时间」为 UTC+8 的 2026-12-11 20:00。 */
const NOW = new Date('2026-12-11T12:00:00Z')

describe('服务器时间按 UTC+8 展示', () => {
  it('UTC 时间转为 UTC+8 后显示', () => {
    expect(formatDateTime('2026-12-10T13:20:00Z', NOW)).toBe('12-10 21:20')
  })

  it('年份与当前不同才补年份', () => {
    // 2025-12-31 UTC 转 UTC+8 已是 2026-01-01，与当前同年，因此省略年份
    expect(formatDateTime('2025-12-31T16:30:00Z', NOW)).toBe('01-01 00:30')
    // 真正跨年的旧日期保留年份
    expect(formatDateTime('2025-03-05T02:00:00Z', NOW)).toBe('2025-03-05 10:00')
  })

  it('无效输入返回空串，不渲染 Invalid Date', () => {
    expect(formatDateTime(null, NOW)).toBe('')
    expect(formatDateTime('not-a-date', NOW)).toBe('')
  })

  it('今天与昨天用相对文案', () => {
    expect(formatRelativeDay('2026-12-11T02:40:00Z', NOW)).toBe('今天 10:40')
    expect(formatRelativeDay('2026-12-10T13:20:00Z', NOW)).toBe('昨天 21:20')
  })

  it('一周内显示 N 天前，更早显示日期', () => {
    expect(formatRelativeDay('2026-12-09T07:15:00Z', NOW)).toBe('2 天前')
    expect(formatRelativeDay('2026-11-20T07:15:00Z', NOW)).toBe('11-20 15:15')
  })

  it('跨 UTC 日界仍按 UTC+8 判断「今天」', () => {
    // UTC 12-10 17:00 = UTC+8 12-11 01:00，应算今天
    expect(formatRelativeDay('2026-12-10T17:00:00Z', NOW)).toBe('今天 01:00')
  })
})

describe('时长格式化', () => {
  it('不足一小时显示分:秒', () => {
    expect(formatDuration(0)).toBe('0:00')
    expect(formatDuration(90)).toBe('1:30')
    expect(formatDuration(742)).toBe('12:22')
  })

  it('超过一小时显示时:分:秒', () => {
    expect(formatDuration(3723)).toBe('1:02:03')
  })

  it('异常输入按 0 处理', () => {
    expect(formatDuration(null)).toBe('0:00')
    expect(formatDuration(-10)).toBe('0:00')
    expect(formatDuration(Number.NaN)).toBe('0:00')
  })
})
