import { describe, expect, it } from 'vitest'

import {
  answerStats,
  answerText,
  buildSubmitPayload,
  formatRate,
  formatScore,
  formatWarnings,
  gradedRate,
  groupQuestionSections,
  isAnswered,
  overallRate,
  questionStatus,
  referenceText,
  validateDuration,
} from '@/utils/practice'

/**
 * 这些断言对应需求里的硬规则，改动前请先改需求：
 * - 人工复核不是 0 分，null 一律显示「—」；
 * - 时长 45~120 分钟含边界；
 * - 有 manual_review 时得分率按已判分题目算。
 */

describe('练习工具：时长', () => {
  it('45:00 与 120:00 都通过（含边界）', () => {
    expect(validateDuration(45 * 60)).toEqual({ ok: true, reason: '', total: 2700 })
    expect(validateDuration(120 * 60).ok).toBe(true)
  })

  it('短于 45 分钟、长于 120 分钟都被拦下', () => {
    expect(validateDuration(45 * 60 - 1)).toMatchObject({ ok: false, reason: 'short' })
    expect(validateDuration(120 * 60 + 1)).toMatchObject({ ok: false, reason: 'long' })
  })

  it('非法输入按 0 处理，不会越界通过', () => {
    expect(validateDuration(undefined).ok).toBe(false)
    expect(validateDuration('abc').total).toBe(0)
  })
})

describe('练习工具：分数展示', () => {
  it('null / 空值显示破折号，不显示 0 分', () => {
    expect(formatScore(null)).toBe('—')
    expect(formatScore(undefined)).toBe('—')
    expect(formatScore('')).toBe('—')
  })

  it('整数不带小数位，非整数保留 1 位', () => {
    expect(formatScore(150)).toBe('150')
    expect(formatScore(12.34)).toBe('12.3')
    expect(formatScore(0)).toBe('0')
  })

  it('0~1 比例转百分数', () => {
    expect(formatRate(0.625)).toBe('63%')
    expect(formatRate(1)).toBe('100%')
    expect(formatRate(null)).toBe('—')
  })
})

describe('练习工具：得分率', () => {
  it('整卷待复核（total_score 为 null）时没有得分率', () => {
    expect(overallRate(null, 100)).toBeNull()
    expect(overallRate(60, 0)).toBeNull()
  })

  it('有 manual_review 时按已判分题目算，分母不含待复核满分', () => {
    const questions = [
      { grading_status: 'graded', score: 10, full_score: 10 },
      { grading_status: 'graded', score: 5, full_score: 10 },
      // 待复核：若把它的 20 分算进分母，得分率会从 75% 掉到 37.5%
      { grading_status: 'manual_review', score: null, full_score: 20 },
    ]
    expect(gradedRate(questions)).toBeCloseTo(0.75, 5)
  })

  it('全部待复核时没有可算的得分率', () => {
    expect(gradedRate([{ grading_status: 'manual_review', score: null, full_score: 20 }])).toBeNull()
  })

  it('人工复核题目状态是「待人工复核」，不是错误', () => {
    expect(questionStatus({ grading_status: 'manual_review', is_correct: false })).toEqual({
      label: '待人工复核',
      tone: 'warn',
    })
    expect(questionStatus({ is_correct: true }).tone).toBe('ok')
    expect(questionStatus({}).tone).toBe('mute')
  })
})

describe('练习工具：作答与提交', () => {
  const questions = [
    { question_id: 'q1', question_type: 'indefinite' },
    { question_id: 'q2', question_type: 'essay' },
    { question_id: 'q3', question_type: 'code', content: { blanks: 2 } },
  ]

  it('提交体覆盖全部题目，未作答传空结构', () => {
    const payload = buildSubmitPayload(questions, { q2: '我的回答' })

    expect(payload).toHaveLength(3)
    expect(payload[0]).toEqual({ question_id: 'q1', answer_content: [] })
    expect(payload[1]).toEqual({ question_id: 'q2', answer_content: '我的回答' })
    expect(payload[2]).toEqual({ question_id: 'q3', answer_content: ['', ''] })
  })

  it('不定项答案升序去重后提交', () => {
    const payload = buildSubmitPayload([questions[0]], { q1: [2, 0, 2] })
    expect(payload[0].answer_content).toEqual([0, 2])
  })

  it('空白答案算未作答', () => {
    expect(isAnswered(questions[1], '   ')).toBe(false)
    expect(isAnswered(questions[1], '有内容')).toBe(true)
    expect(isAnswered(questions[2], ['', '  '])).toBe(false)
    expect(isAnswered(questions[2], ['', 'x'])).toBe(true)
  })

  it('交卷前统计已答 / 未答', () => {
    expect(answerStats(questions, { q2: 'x', q3: ['a', 'b'] })).toEqual({
      answered: 2,
      total: 3,
      unanswered: 1,
    })
  })

  it('答案与参考答案按题型转成可读文本', () => {
    expect(answerText(questions[0], [0, 2])).toBe('A、C')
    expect(answerText(questions[0], [])).toBe('未作答')
    expect(answerText(questions[2], ['x', ''])).toBe('空1：x；空2：（空）')
    expect(referenceText(questions[0], { correct_options: [1] })).toBe('B')
    expect(referenceText(questions[1], null)).toBe('—')
  })
})

describe('练习工具：分区', () => {
  it('按固定顺序分组，空类型不渲染且编号不重排', () => {
    const sections = groupQuestionSections([
      { question_id: 'a', question_type: 'scenario' },
      { question_id: 'b', question_type: 'indefinite' },
    ])

    expect(sections.map((section) => section.index)).toEqual([1, 4])
    expect(sections.map((section) => section.type)).toEqual(['indefinite', 'scenario'])
  })
})

describe('练习工具：warnings 翻译', () => {
  it('代码题门禁属于预期行为，不打扰学生', () => {
    expect(formatWarnings(['code_skipped: no_code_block'])).toEqual([])
  })

  it('技术细节只在开发模式展示，学生端不显示', () => {
    const raw = ['exam_item_count_mismatch: 3/5']
    expect(formatWarnings(raw)).toEqual([])
    expect(formatWarnings(raw, { dev: true })[0]).toContain('条数与标准试卷不一致')
  })

  it('重复提示去重，且不外泄内部字段名', () => {
    const result = formatWarnings(['item_truncated: v1', 'item_truncated: v2'])
    expect(result).toEqual(['部分视频内容过长，已截断后出题。'])
    expect(result.join()).not.toContain('v1')
  })
})
