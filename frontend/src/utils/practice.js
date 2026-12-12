/**
 * 练习 / 考试展示与校验工具（纯函数，便于测试）。
 *
 * 只做「格式化与校验」，不做业务决策：
 * - 45/120 分钟边界、题量、满分都来自接口或需求规则；
 * - 分数为 null 一律显示「—」，绝不显示 0（人工复核不是 0 分）。
 */

export const PRACTICE_MIN_SECONDS = 45 * 60
export const PRACTICE_MAX_SECONDS = 120 * 60

export const QUESTION_TYPES = {
  INDEFINITE: 'indefinite',
  ESSAY: 'essay',
  CODE: 'code',
  SCENARIO: 'scenario',
}

/** 固定分区顺序；某题型没有题目时不渲染该区，但其他区编号不重排。 */
export const SECTION_DEFINITIONS = [
  { type: 'indefinite', index: 1, label: '不定项选择题', hint: '正确选项数未知，多选' },
  { type: 'essay', index: 2, label: '论述题', hint: '简答/论述' },
  { type: 'code', index: 3, label: '代码填空题', hint: '按空位顺序填写' },
  { type: 'scenario', index: 4, label: '场景分析题', hint: '根据场景设计方案' },
]

const CN_INDEX = ['一', '二', '三', '四', '五', '六']

export const QUESTION_LABELS = {
  indefinite: '不定项选择',
  essay: '论述题',
  code: '代码填空',
  scenario: '场景分析',
}

export function sectionIndexLabel(index) {
  return CN_INDEX[index - 1] || String(index)
}

/** 按固定顺序分组；空分区被过滤掉。 */
export function groupQuestionSections(questions = []) {
  return SECTION_DEFINITIONS.map((section) => ({
    ...section,
    questions: questions.filter((question) => question.question_type === section.type),
  })).filter((section) => section.questions.length > 0)
}

/** 选项下标 → 字母（0 → A）。 */
export function optionLetter(index) {
  return String.fromCharCode(65 + Number(index || 0))
}

/**
 * 初始化空作答结构。
 * 代码题按 blanks 长度给空字符串数组，保持「空 1 / 空 2」的位置映射。
 */
export function emptyAnswer(question) {
  const type = question?.question_type
  if (type === QUESTION_TYPES.INDEFINITE) return []
  if (type === QUESTION_TYPES.CODE) {
    const blanks = Number(question?.content?.blanks || 0)
    return Array.from({ length: blanks }, () => '')
  }
  return ''
}

/** 是否已作答（空字符串 / 空数组都算未作答）。 */
export function isAnswered(question, answer) {
  const type = question?.question_type
  if (type === QUESTION_TYPES.INDEFINITE) return Array.isArray(answer) && answer.length > 0
  if (type === QUESTION_TYPES.CODE) {
    return Array.isArray(answer) && answer.some((item) => String(item ?? '').trim())
  }
  return typeof answer === 'string' && answer.trim().length > 0
}

/** 提交体：必须包含全部题目，未作答传空结构。 */
export function buildSubmitPayload(questions = [], answers = {}) {
  return questions.map((question) => {
    const answer = answers[question.question_id]
    const content = answer === undefined ? emptyAnswer(question) : answer
    return {
      question_id: question.question_id,
      // 不定项升序去重，避免依赖后端归一。
      answer_content:
        question.question_type === QUESTION_TYPES.INDEFINITE && Array.isArray(content)
          ? [...new Set(content.map(Number))].sort((left, right) => left - right)
          : content,
    }
  })
}

/** 时长校验（含边界）：45:00 与 120:00 通过。 */
export function validateDuration(seconds) {
  const total = Number(seconds) || 0
  if (total < PRACTICE_MIN_SECONDS) return { ok: false, reason: 'short', total }
  if (total > PRACTICE_MAX_SECONDS) return { ok: false, reason: 'long', total }
  return { ok: true, reason: '', total }
}

/**
 * warnings 翻译：去重、隐藏预期行为、不外泄 video_id / batch 等技术细节。
 * @param {string[]} warnings
 * @param {{dev?: boolean}} options
 */
export function formatWarnings(warnings = [], { dev = false } = {}) {
  const seen = new Set()
  const result = []

  ;(Array.isArray(warnings) ? warnings : []).forEach((warning) => {
    const text = formatWarning(warning, { dev })
    if (!text || seen.has(text)) return
    seen.add(text)
    result.push(text)
  })

  return result
}

export function formatWarning(warning, { dev = false } = {}) {
  const text = String(warning || '').trim()
  if (!text) return ''

  // 代码题门禁是预期行为，不打扰学生。
  if (text === 'code_skipped: no_code_block' || text === 'code_skipped: no_blankable_identifier') {
    return ''
  }
  if (text.startsWith('exam_item_count_mismatch:')) {
    return dev ? '课程视频摘要条数与标准试卷不一致，系统仍按固定题型出题。' : ''
  }
  if (text.startsWith('item_skipped:')) {
    return '部分视频内容缺失，未参与出题；请教研补录该视频内容。'
  }
  if (text.startsWith('item_truncated:')) return '部分视频内容过长，已截断后出题。'
  if (text === 'context_truncated') return '课程内容总长超过上限，已截断后出题。'
  if (text === 'invalid_question_dropped') return '部分题目未通过结构校验，已丢弃。'
  if (text.includes('_batch_failed:') || text.includes('_short:')) {
    return '部分题目未生成或未通过质量校验，本次试卷按实际题量生成。'
  }
  if (text.includes(':') || text.includes('_')) {
    return dev ? '本次出题有部分提示未展示，试卷按实际题量生成。' : ''
  }
  return text
}

/**
 * 分数展示：null → —；整数不带小数；非整数保留 1 位。
 * 不固定 toFixed(1)，避免把 150 显示成 150.0。
 */
export function formatScore(value) {
  if (value === null || value === undefined || value === '') return '—'
  const num = Number(value)
  if (!Number.isFinite(num)) return '—'
  if (Number.isInteger(num)) return String(num)
  return String(Math.round(num * 10) / 10)
}

/** 0~1 比例 → 百分数整数；null → —。 */
export function formatRate(value) {
  if (value === null || value === undefined) return '—'
  const num = Number(value) * 100
  if (!Number.isFinite(num)) return '—'
  return `${Math.round(num)}%`
}

/**
 * 整卷得分率：全部待复核（total_score 为 null）时返回 null。
 */
export function overallRate(totalScore, fullScore) {
  if (totalScore === null || totalScore === undefined) return null
  const full = Number(fullScore) || 0
  if (!full) return null
  return Math.min(1, Math.max(0, Number(totalScore) / full))
}

/**
 * 已判分题目得分率。
 * 有 manual_review 时不能用整卷满分做分母，否则待复核题的满分会把得分率压低。
 */
export function gradedRate(questions = []) {
  const graded = questions.filter((question) => question.grading_status === 'graded')
  const full = graded.reduce((sum, question) => sum + Number(question.full_score || 0), 0)
  if (!full) return null
  const score = graded.reduce((sum, question) => sum + Number(question.score || 0), 0)
  return Math.min(1, Math.max(0, score / full))
}

/** 单题状态文案与色调（颜色不是唯一标识，必须同时给文字）。 */
export function questionStatus(question) {
  if (question?.grading_status === 'manual_review') return { label: '待人工复核', tone: 'warn' }
  if (question?.is_correct === true) return { label: '✓ 正确', tone: 'ok' }
  if (question?.is_correct === false) return { label: '✕ 错误', tone: 'bad' }
  return { label: '未评分', tone: 'mute' }
}

/** 交卷前的已答统计。 */
export function answerStats(questions = [], answers = {}) {
  const answered = questions.filter((question) =>
    isAnswered(question, answers[question.question_id]),
  ).length
  return {
    answered,
    total: questions.length,
    unanswered: questions.length - answered,
  }
}

/** 不定项 / 代码题的答案文本（结果页与回顾用）。 */
export function answerText(question, answerContent) {
  const type = question?.question_type

  if (type === QUESTION_TYPES.INDEFINITE) {
    if (!Array.isArray(answerContent) || !answerContent.length) return '未作答'
    return answerContent.map((index) => optionLetter(index)).join('、')
  }

  if (type === QUESTION_TYPES.CODE) {
    if (!Array.isArray(answerContent) || !answerContent.some((item) => String(item ?? '').trim())) {
      return '未作答'
    }
    return answerContent
      .map((item, index) => `空${index + 1}：${String(item || '').trim() || '（空）'}`)
      .join('；')
  }

  const text = String(answerContent ?? '').trim()
  return text || '未作答'
}

/** 参考答案文本。 */
export function referenceText(question, referenceAnswer) {
  const type = question?.question_type
  if (!referenceAnswer) return '—'

  if (type === QUESTION_TYPES.INDEFINITE) {
    const list = referenceAnswer.correct_options
    if (!Array.isArray(list) || !list.length) return '—'
    return list.map((index) => optionLetter(index)).join('、')
  }

  if (type === QUESTION_TYPES.CODE) {
    const blanks = referenceAnswer.blanks
    if (!Array.isArray(blanks) || !blanks.length) return '—'
    return blanks.map((item, index) => `空${index + 1}：${item}`).join('；')
  }

  return String(referenceAnswer.reference ?? '—')
}

/** 主观题评分要点（没有就返回空数组，页面不渲染该块）。 */
export function keyPointsOf(referenceAnswer) {
  const points = referenceAnswer?.key_points
  return Array.isArray(points) ? points.map(String).filter(Boolean) : []
}
