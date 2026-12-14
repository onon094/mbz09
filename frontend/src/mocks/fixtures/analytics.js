/**
 * 学情分析 Mock。
 *
 * 刻意保留两处真实数据特征：
 * - `chapter_title` 由后端从老师平台 getChapterVideo 解析；这里给 mock 章节名，
 *   同时保留一个 null（`ch_05`）用来验证「未命名章节」降级且不暴露编号；
 * - 趋势点按日期跳跃（12-03 之后直接 12-06），用于验证断点不连线、不补 0。
 */

export const MOCK_PROFILE = {
  student_id: 'stu-demo-1',
  accuracy: 0.625,
  subjective_avg: 8.0,
  last_active_at: '2026-12-11T10:00:00Z',
  chapters: [
    { chapter_id: 'ch_01', chapter_title: '第一章 机器学习导论', judged_total: 12, judged_correct: 7, accuracy: 0.58 },
    { chapter_id: 'ch_02', chapter_title: '第二章 回归与分类', judged_total: 15, judged_correct: 6, accuracy: 0.4 },
    { chapter_id: 'ch_03', chapter_title: '第三章 神经网络基础', judged_total: 20, judged_correct: 13, accuracy: 0.65 },
    // 章节名解析不到：页面必须显示「未命名章节」，不能显示 ch_05
    { chapter_id: 'ch_05', chapter_title: null, judged_total: 8, judged_correct: 4, accuracy: 0.5 },
  ],
}

export const MOCK_TREND = {
  student_id: 'stu-demo-1',
  points: [
    { chapter_id: 'ch_01', chapter_title: '第一章 机器学习导论', stat_date: '2026-12-01', accuracy: 0.5, sample: 4 },
    { chapter_id: 'ch_01', chapter_title: '第一章 机器学习导论', stat_date: '2026-12-02', accuracy: 0.62, sample: 8 },
    // 12-03 ~ 12-05 没有做题：不应补成 0%
    { chapter_id: 'ch_02', chapter_title: '第二章 回归与分类', stat_date: '2026-12-06', accuracy: 0.71, sample: 12 },
    { chapter_id: 'ch_02', chapter_title: '第二章 回归与分类', stat_date: '2026-12-08', accuracy: 0.58, sample: 3 },
    { chapter_id: 'ch_03', chapter_title: '第三章 神经网络基础', stat_date: '2026-12-11', accuracy: 0.66, sample: 20 },
  ],
}

export const MOCK_WEAKNESSES = {
  student_id: 'stu-demo-1',
  items: [
    {
      chapter_id: 'ch_02',
      chapter_title: '第二章 回归与分类',
      accuracy: 0.4,
      reason: '「第二章 回归与分类」正确率 40%，建议复习该章节内容并加强练习。',
      actions: [
        { type: 'practice', target: 'ch_02', description: '针对「第二章 回归与分类」再练一组题' },
      ],
      source: 'fallback',
    },
    {
      chapter_id: 'ch_05',
      chapter_title: null,
      accuracy: 0.52,
      reason: '章节 ch_05 正确率 52%，主观题得分偏低，建议结合参考答案重做一遍。',
      actions: [
        { type: 'practice', target: 'ch_05', description: '针对「ch_05」再练一组题' },
        { type: 'review', target: 'ch_05', description: '回看该章节的练习回顾' },
      ],
      source: 'fallback',
    },
  ],
}
