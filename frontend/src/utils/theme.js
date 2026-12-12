/**
 * 课程占位主题色。
 *
 * 老师平台不返回课程主题，若所有卡片都用同一个颜色，缺封面的情况下 38 张卡会长得一模一样。
 * 这里按稳定种子（subjectId 优先，其次 id）散列到 5 套预设主题，
 * 保证同一门课每次渲染颜色一致（不是随机，不会闪）。
 *
 * 主题名必须与 CourseCard.vue / CourseDetailView.vue 里 `data-theme` 的取值一致。
 */
export const COURSE_THEMES = ['indigo', 'sky', 'teal', 'amber', 'rose']

/**
 * @param {string|number|null|undefined} seed 稳定标识（建议传 subjectId，同一模块主题一致）
 * @returns {string} 主题名
 */
export function pickCourseTheme(seed) {
  const text = String(seed ?? '')
  if (!text) return COURSE_THEMES[0]

  // 简单字符串散列（djb2 变体），只要分布均匀、结果稳定即可。
  let hash = 5381
  for (let i = 0; i < text.length; i += 1) {
    hash = ((hash << 5) + hash + text.charCodeAt(i)) | 0
  }
  return COURSE_THEMES[Math.abs(hash) % COURSE_THEMES.length]
}

export default pickCourseTheme
