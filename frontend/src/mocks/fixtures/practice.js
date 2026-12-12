/**
 * 自主练习 / 章节考试 Mock 数据与内存会话。
 *
 * 用途：后端尚未装配 practice 服务时，本地演示与自动化测试能走完整流程
 * （选课 → 出题 → 作答 → 提交 → 结果 → 历史）。
 *
 * 明确边界：
 * - 课程与视频为虚构演示数据，不代表老师平台任何真实课程；
 * - Mock 判分只按「答案是否为空 / 与预设答案是否一致」给演示分，
 *   不代表真实模型评分；场景题固定返回 manual_review，用于验证「不按 0 分展示」。
 */

const THEMES = ['indigo', 'sky', 'teal', 'amber', 'rose']

export const MOCK_PRACTICE_COURSES = [
  {
    id: 'demo-practice-01',
    title: 'Transformer 训练原理（演示课程）',
    cover: '',
    theme: THEMES[0],
    lessonCount: 10,
    subjectId: 'demo-subject-01',
  },
  {
    id: 'demo-practice-02',
    title: '知识图谱与检索增强（演示课程）',
    cover: '',
    theme: THEMES[1],
    lessonCount: 8,
    subjectId: 'demo-subject-02',
  },
  {
    id: 'demo-practice-03',
    title: 'Python 工程实践（演示课程）',
    cover: '',
    theme: THEMES[2],
    lessonCount: 12,
    subjectId: 'demo-subject-03',
  },
]

/** 每个视频约 6–14 分钟；故意留 1 条 summary 与正文都为空，用于验证过滤。 */
function buildVideos(courseId, chapterId, titles) {
  return titles.map((title, index) => ({
    video_id: `${courseId}-v${String(index + 1).padStart(2, '0')}`,
    chapter_id: chapterId,
    title,
    duration_seconds: 380 + ((index * 137) % 460),
    course_document:
      index === titles.length - 1
        ? ''
        : `本节围绕「${title}」展开：先说明问题背景，再给出关键公式与工程取舍，最后用一个最小示例收尾。`,
    summary:
      index === titles.length - 1
        ? ''
        : `「${title}」的核心结论：理解输入表示、注意力计算与训练目标的对应关系，才能判断改动带来的收益与代价。`,
  }))
}

export const MOCK_COURSE_VIDEOS = {
  'demo-practice-01': [
    ...buildVideos('demo-practice-01', 'demo-c1', [
      '1、seq2seq 模型架构',
      '2、注意力机制的作用',
      '3、位置编码的必要性',
      '4、残差与层归一化',
    ]),
    ...buildVideos('demo-practice-01', 'demo-c2', [
      '5、训练目标与损失函数',
      '6、学习率调度策略',
      '7、批量大小与显存权衡',
      '8、混合精度训练',
    ]),
  ],
  'demo-practice-02': buildVideos('demo-practice-02', 'demo-c3', [
    '1、知识图谱的实体与关系',
    '2、三元组抽取',
    '3、向量检索基础',
    '4、召回与重排',
    '5、引用溯源设计',
  ]),
  'demo-practice-03': buildVideos('demo-practice-03', 'demo-c4', [
    '1、虚拟环境与依赖锁定',
    '2、类型注解与静态检查',
    '3、单元测试与夹具',
    '4、日志与可观测性',
    '5、打包与发布',
    '6、性能剖析入门',
  ]),
}

/* ---------------- 会话内存（仅 Mock 使用） ---------------- */

let idSeed = 0
const sessions = new Map()

function nextId(prefix) {
  idSeed += 1
  return `${prefix}-${String(idSeed).padStart(4, '0')}`
}

function nowIso() {
  return new Date().toISOString()
}

const INDEFINITE_OPTIONS = [
  '该知识点属于课程的核心内容，需要结合上下文理解',
  '只要记住结论即可，不需要理解推导过程',
  '它与后续章节的知识点存在依赖关系',
  '在工程实践中通常需要权衡精度与成本',
]

function buildQuestion(type, video, index) {
  const title = video?.title || '本节内容'
  const fullScore = 10

  if (type === 'indefinite') {
    return {
      question_id: nextId('q'),
      sort_order: index + 1,
      question_type: 'indefinite',
      full_score: fullScore,
      content: {
        stem: `关于「${title}」，下列说法正确的是？（不定项）`,
        options: INDEFINITE_OPTIONS,
      },
      __correct: [0, 2],
    }
  }

  if (type === 'code') {
    return {
      question_id: nextId('q'),
      sort_order: index + 1,
      question_type: 'code',
      full_score: fullScore,
      content: {
        stem: '阅读以下代码，补全 ___(1)___ 与 ___(2)___ 两处空缺。',
        code: 'def normalize(values):\n    total = ___(1)___\n    return [value / total for value in values]  # ___(2)___',
        blanks: 2,
      },
      __correct: ['sum(values)', '归一化'],
    }
  }

  if (type === 'essay') {
    return {
      question_id: nextId('q'),
      sort_order: index + 1,
      question_type: 'essay',
      full_score: fullScore,
      content: { stem: `请用自己的话说明「${title}」解决了什么问题。` },
    }
  }

  return {
    question_id: nextId('q'),
    sort_order: index + 1,
    question_type: 'scenario',
    full_score: fullScore,
    content: {
      stem: '请给出你的排查与改进方案。',
      scenario: `你负责的课程服务在「${title}」相关章节上线后出现延迟升高，需要在 30 分钟内定位原因并给出改进方案。`,
    },
  }
}

/** 按类型编排题型分布；题量用接口值，前端不写死。 */
function buildQuestions(sessionType, videos) {
  const types =
    sessionType === 'chapter_exam'
      ? ['indefinite', 'indefinite', 'indefinite', 'indefinite', 'indefinite', 'essay', 'essay', 'code', 'scenario']
      : ['indefinite', 'indefinite', 'indefinite', 'essay', 'code', 'scenario']

  return types.map((type, index) => buildQuestion(type, videos[index % Math.max(1, videos.length)], index))
}

/** 详情/创建响应里不能带 __correct 这类内部字段。 */
function publicQuestion(question) {
  const { __correct, ...rest } = question
  return rest
}

export function mockCreateSession(payload = {}) {
  const sessionType = payload.session_type === 'chapter_exam' ? 'chapter_exam' : 'practice'
  const videos = Array.isArray(payload.videos) ? payload.videos : []
  const questions = buildQuestions(sessionType, videos)
  const fullScore = questions.reduce((sum, item) => sum + (item.full_score || 0), 0)

  const practiceId = `${sessionType === 'chapter_exam' ? 'exam' : 'practice'}-${Date.now()}-${idSeed}`
  const session = {
    practice_id: practiceId,
    session_type: sessionType,
    course_id: String(payload.course_id ?? ''),
    course_title: String(payload.course_title ?? ''),
    video_ids: videos.map((video) => String(video.video_id ?? '')).filter(Boolean),
    status: 'in_progress',
    started_at: nowIso(),
    submitted_at: null,
    total_score: null,
    full_score: fullScore,
    question_count: questions.length,
    correct_count: 0,
    questions,
  }

  sessions.set(practiceId, session)

  return {
    practice_id: practiceId,
    session_type: sessionType,
    question_count: questions.length,
    full_score: fullScore,
    // 演示一条可翻译的 warning，验证前端提示条与去重。
    warnings: videos.length ? ['item_truncated: demo'] : [],
    questions: questions.map(publicQuestion),
  }
}

export function mockGetSession(practiceId) {
  const session = sessions.get(String(practiceId))
  if (!session) return null

  if (session.status === 'submitted') {
    return {
      ...session,
      questions: session.questions.map((question) => ({
        ...publicQuestion(question),
        ...question.__graded,
      })),
    }
  }

  return { ...session, questions: session.questions.map(publicQuestion) }
}

export function mockSubmitAnswers(practiceId, answers = []) {
  const session = sessions.get(String(practiceId))
  if (!session) return null

  // 幂等：已提交会话直接返回既有成绩。
  if (session.status === 'submitted') {
    return {
      practice_id: session.practice_id,
      total_score: session.total_score,
      full_score: session.full_score,
      question_count: session.question_count,
      correct_count: session.correct_count,
      results: session.questions.map((question) => question.__graded),
    }
  }

  const answerMap = new Map(
    (Array.isArray(answers) ? answers : []).map((item) => [String(item.question_id), item.answer_content]),
  )

  let total = 0
  let correct = 0
  let gradedCount = 0

  session.questions.forEach((question) => {
    const raw = answerMap.get(question.question_id)
    const graded = gradeQuestion(question, raw)

    question.__graded = graded
    if (graded.grading_status === 'graded') {
      gradedCount += 1
      total += Number(graded.score || 0)
      if (graded.is_correct === true) correct += 1
    }
  })

  session.status = 'submitted'
  session.submitted_at = nowIso()
  session.total_score = gradedCount ? Math.round(total * 10) / 10 : null
  session.correct_count = correct

  return {
    practice_id: session.practice_id,
    total_score: session.total_score,
    full_score: session.full_score,
    question_count: session.question_count,
    correct_count: correct,
    results: session.questions.map((question) => question.__graded),
  }
}

function gradeQuestion(question, answerContent) {
  const fullScore = Number(question.full_score) || 0
  const type = question.question_type
  const empty = isEmptyAnswer(type, answerContent)

  if (empty) {
    return {
      question_id: question.question_id,
      question_type: type,
      is_correct: false,
      score: 0,
      full_score: fullScore,
      grading_status: 'graded',
      feedback: '未作答',
      reference_answer: referenceOf(question),
      explanation: explanationOf(question),
    }
  }

  if (type === 'indefinite') {
    const picked = [...new Set((Array.isArray(answerContent) ? answerContent : []).map(Number))].sort()
    const expected = [...question.__correct].sort()
    const hit = picked.length === expected.length && picked.every((item, index) => item === expected[index])
    return {
      question_id: question.question_id,
      question_type: type,
      is_correct: hit,
      score: hit ? fullScore : 0,
      full_score: fullScore,
      grading_status: 'graded',
      feedback: hit ? '正确' : '所选答案与正确选项不一致',
      reference_answer: referenceOf(question),
      explanation: explanationOf(question),
    }
  }

  if (type === 'code') {
    const blanks = Array.isArray(answerContent) ? answerContent : []
    const hits = question.__correct.filter(
      (expected, index) => String(blanks[index] ?? '').trim() === expected,
    ).length
    const score = Math.round(((fullScore * hits) / question.__correct.length) * 10) / 10
    return {
      question_id: question.question_id,
      question_type: type,
      is_correct: hits === question.__correct.length,
      score,
      full_score: fullScore,
      grading_status: 'graded',
      feedback: `命中 ${hits}/${question.__correct.length} 个空`,
      reference_answer: referenceOf(question),
      explanation: explanationOf(question),
    }
  }

  if (type === 'scenario') {
    // 固定人工复核：验证前端「不按 0 分展示」与「已判分得分率」口径。
    return {
      question_id: question.question_id,
      question_type: type,
      is_correct: null,
      score: null,
      full_score: fullScore,
      grading_status: 'manual_review',
      feedback: 'AI 批改暂不可用，已转人工复核',
      reference_answer: referenceOf(question),
      explanation: explanationOf(question),
    }
  }

  // essay：演示分只按作答长度给，不代表真实模型评分。
  const text = String(answerContent ?? '').trim()
  const ratio = text.length >= 60 ? 0.9 : text.length >= 30 ? 0.7 : 0.5
  const score = Math.round(fullScore * ratio * 10) / 10
  return {
    question_id: question.question_id,
    question_type: type,
    is_correct: ratio >= 0.6,
    score,
    full_score: fullScore,
    grading_status: 'graded',
    feedback: ratio >= 0.9 ? '要点覆盖完整' : '覆盖了部分要点，可补充推导过程',
    reference_answer: referenceOf(question),
    explanation: explanationOf(question),
  }
}

function isEmptyAnswer(type, answer) {
  if (type === 'indefinite') return !Array.isArray(answer) || answer.length === 0
  if (type === 'code') {
    return !Array.isArray(answer) || answer.every((item) => !String(item ?? '').trim())
  }
  return !String(answer ?? '').trim()
}

function referenceOf(question) {
  if (question.question_type === 'indefinite') return { correct_options: question.__correct }
  if (question.question_type === 'code') return { blanks: question.__correct }
  return {
    reference: '应说明问题背景、关键机制与工程取舍，并给出一个可验证的结论。',
    key_points: ['问题背景', '关键机制', '工程取舍'],
  }
}

function explanationOf(question) {
  if (question.question_type === 'indefinite') {
    return '正确选项指出了核心内容与章节依赖关系；其余两项是常见误解。'
  }
  if (question.question_type === 'code') {
    return '第一处需要先求总和，第二处说明该步在做什么，两者需与代码语义一致。'
  }
  return '参考答案只给出要点方向，具体表述可以与参考不同，关键是把因果关系讲清楚。'
}

export function mockListSessions({ sessionType = '', page = 1, pageSize = 20 } = {}) {
  const all = [...sessions.values()]
    .filter((session) => session.status === 'submitted')
    .filter((session) => !sessionType || session.session_type === sessionType)
    .sort((left, right) => String(right.submitted_at).localeCompare(String(left.submitted_at)))

  const start = Math.max(0, (page - 1) * pageSize)
  return {
    items: all.slice(start, start + pageSize).map(summaryOf),
    page,
    page_size: pageSize,
    total: all.length,
  }
}

export function mockListInProgress() {
  const latest = new Map()
  ;[...sessions.values()]
    .filter((session) => session.status === 'in_progress')
    .forEach((session) => {
      const current = latest.get(session.session_type)
      if (!current || String(session.started_at) > String(current.started_at)) {
        latest.set(session.session_type, session)
      }
    })

  const items = [...latest.values()].map(summaryOf)
  return { items, total: items.length }
}

function summaryOf(session) {
  return {
    practice_id: session.practice_id,
    session_type: session.session_type,
    course_title: session.course_title,
    question_count: session.question_count,
    correct_count: session.correct_count,
    total_score: session.total_score,
    full_score: session.full_score,
    started_at: session.started_at,
    submitted_at: session.submitted_at,
    status: session.status,
  }
}

/** 测试与演示需要干净状态时调用。 */
export function resetMockPractice() {
  sessions.clear()
  idSeed = 0
}
