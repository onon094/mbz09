/**
 * 练习作答本地草稿。
 *
 * 为什么用 localStorage：后端三张表没有草稿列，本期不做服务端草稿与跨设备续答。
 * 只存答案，不存题面、不存参考答案；损坏或题型不匹配时忽略，不阻塞答题。
 */

const PREFIX = 'practice-draft:'

function storage() {
  try {
    return window.localStorage
  } catch {
    return null
  }
}

export function loadDraft(practiceId) {
  const store = storage()
  if (!store || !practiceId) return null

  try {
    const raw = store.getItem(`${PREFIX}${practiceId}`)
    if (!raw) return null
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed.answers !== 'object' || parsed.answers === null) return null
    return { answers: parsed.answers, updated_at: parsed.updated_at || null }
  } catch {
    return null
  }
}

export function saveDraft(practiceId, answers) {
  const store = storage()
  if (!store || !practiceId) return

  try {
    store.setItem(
      `${PREFIX}${practiceId}`,
      JSON.stringify({ answers, updated_at: new Date().toISOString() }),
    )
  } catch {
    // 隐私模式 / 空间不足：不阻塞答题，提交仍可正常进行。
  }
}

export function clearDraft(practiceId) {
  const store = storage()
  if (!store || !practiceId) return
  try {
    store.removeItem(`${PREFIX}${practiceId}`)
  } catch {
    /* 忽略 */
  }
}

/** 退出登录时清理全部草稿，避免下一个账号看到上一个账号的作答。 */
export function clearAllDrafts() {
  const store = storage()
  if (!store) return
  try {
    const keys = []
    for (let index = 0; index < store.length; index += 1) {
      const key = store.key(index)
      if (key && key.startsWith(PREFIX)) keys.push(key)
    }
    keys.forEach((key) => store.removeItem(key))
  } catch {
    /* 忽略 */
  }
}

/**
 * 草稿按当前题型归一：旧草稿类型不匹配时回退到空结构，避免页面报错。
 * @param {object|null} draft loadDraft 的返回值
 * @param {Array} questions 当前题目
 * @param {Function} emptyAnswerOf (question) => 空结构
 */
export function normalizeDraft(draft, questions, emptyAnswerOf) {
  if (!draft?.answers) return null

  const result = {}
  questions.forEach((question) => {
    const saved = draft.answers[question.question_id]
    if (saved === undefined) return

    const type = question.question_type
    const valid =
      type === 'indefinite'
        ? Array.isArray(saved)
        : type === 'code'
          ? Array.isArray(saved)
          : typeof saved === 'string'

    result[question.question_id] = valid ? saved : emptyAnswerOf(question)
  })

  return Object.keys(result).length ? result : null
}
