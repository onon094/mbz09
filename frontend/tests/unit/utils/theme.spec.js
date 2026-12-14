import { describe, expect, it } from 'vitest'

import { COURSE_THEMES, pickCourseTheme } from '@/utils/theme'

/**
 * 平台不返回课程主题色。若全部退回默认色，缺封面的卡片会长得完全一样，
 * 所以按 subjectId 做稳定散列。这里锁住两个性质：稳定 + 落在预设集合内。
 */
describe('课程占位主题', () => {
  it('同一个种子每次得到同一主题（不闪色）', () => {
    expect(pickCourseTheme('2114657205011783682')).toBe(pickCourseTheme('2114657205011783682'))
  })

  it('结果一定在预设主题集合里', () => {
    const seeds = ['1', '2', '1934275035996008450', 'abc', 42]
    seeds.forEach((seed) => {
      expect(COURSE_THEMES).toContain(pickCourseTheme(seed))
    })
  })

  it('不同种子不都落到同一主题（否则等于没散列）', () => {
    const seeds = ['2114657205011783682', '1934275035996008450', '1947866074820304898', '2014626224582877186']
    const used = new Set(seeds.map((seed) => pickCourseTheme(seed)))
    expect(used.size).toBeGreaterThan(1)
  })

  it('空种子退回第一个主题，不抛错', () => {
    expect(pickCourseTheme(null)).toBe(COURSE_THEMES[0])
    expect(pickCourseTheme(undefined)).toBe(COURSE_THEMES[0])
    expect(pickCourseTheme('')).toBe(COURSE_THEMES[0])
  })
})
