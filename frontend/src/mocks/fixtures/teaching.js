/**
 * 智能助教 Mock：历史会话、会话消息、课件 Markdown 与问答。
 *
 * 三种回答状态都覆盖：grounded / not_found / degraded，用于验证前端三态卡片
 * 与「无依据时不显示虚构出处」。
 *
 * 锚点规则与后端一致：标题去掉标点、空格转 `-`、转小写，
 * 例如「1. 为什么会出现知识图谱？」→ `1-为什么会出现知识图谱`。
 */

/** 标题 → 阅读锚点（与后端 reader_anchor 同一规则）。 */
export function anchorize(heading) {
  return String(heading)
    .trim()
    .toLowerCase()
    .replace(/[·•]/g, '')
    .replace(/[，。、；：？！,.;:?!"'“”‘’（）()《》【】「」…—]/g, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
}

const DOCUMENT_MD = `<!-- page: 1 -->

# 1. 为什么会出现知识图谱？

传统检索依赖关键词匹配，无法表达实体之间的关系。

## 1.1 知识碎片化

课程与文档分散在不同系统里，同一条结论可能出现在多处，且表述不一致。

## 1.2 实体关系难以表达

「课程 A 的前置课程是课程 B」这类关系，在纯文本里只能靠自然语言描述。

# 2. 知识图谱解决了什么问题？

## 2.1 结构化表达

用（主体，关系，客体）三元组表达事实，机器可以直接比较与推理。

## 2.2 支持关系推理

沿着关系路径可以回答「学完 B 之后应该学什么」这类多跳问题。

# 3. 检索增强生成中的引用溯源

## 3.1 为什么需要溯源

模型可能生成看似合理但无依据的内容，引用溯源让读者可以回到原文核对。

## 3.2 章节锚点

每段课件在入库时按标题切分并生成锚点，回答里的引用角标指向这些锚点。
`

export const MOCK_DOCUMENT = {
  document_id: 'doc-knowledge-graph-demo',
  document_title: '00_知识图谱（演示课件）',
  document_version: 1,
  course_id: 'demo-practice-02',
  content_md: DOCUMENT_MD,
  anchors: [
    { heading_path: ['1. 为什么会出现知识图谱？'], reader_anchor: anchorize('1. 为什么会出现知识图谱？'), page_number: 1 },
    { heading_path: ['1. 为什么会出现知识图谱？', '1.1 知识碎片化'], reader_anchor: anchorize('1.1 知识碎片化'), page_number: 1 },
    { heading_path: ['1. 为什么会出现知识图谱？', '1.2 实体关系难以表达'], reader_anchor: anchorize('1.2 实体关系难以表达'), page_number: 1 },
    { heading_path: ['2. 知识图谱解决了什么问题？'], reader_anchor: anchorize('2. 知识图谱解决了什么问题？'), page_number: 2 },
    { heading_path: ['2. 知识图谱解决了什么问题？', '2.1 结构化表达'], reader_anchor: anchorize('2.1 结构化表达'), page_number: 2 },
    { heading_path: ['2. 知识图谱解决了什么问题？', '2.2 支持关系推理'], reader_anchor: anchorize('2.2 支持关系推理'), page_number: 2 },
    { heading_path: ['3. 检索增强生成中的引用溯源'], reader_anchor: anchorize('3. 检索增强生成中的引用溯源'), page_number: 3 },
    { heading_path: ['3. 检索增强生成中的引用溯源', '3.1 为什么需要溯源'], reader_anchor: anchorize('3.1 为什么需要溯源'), page_number: 3 },
    { heading_path: ['3. 检索增强生成中的引用溯源', '3.2 章节锚点'], reader_anchor: anchorize('3.2 章节锚点'), page_number: 3 },
  ],
}

export const MOCK_SOURCE_REFS = [
  {
    ref_index: 1,
    document_id: MOCK_DOCUMENT.document_id,
    document_title: MOCK_DOCUMENT.document_title,
    document_version: 1,
    course_id: MOCK_DOCUMENT.course_id,
    chunk_id: 'chunk-demo-001',
    heading_path: ['2. 知识图谱解决了什么问题？', '2.1 结构化表达'],
    reader_anchor: anchorize('2.1 结构化表达'),
    page_number: 2,
    quote: '用（主体，关系，客体）三元组表达事实，机器可以直接比较与推理。',
  },
  {
    ref_index: 2,
    document_id: MOCK_DOCUMENT.document_id,
    document_title: MOCK_DOCUMENT.document_title,
    document_version: 1,
    course_id: MOCK_DOCUMENT.course_id,
    chunk_id: 'chunk-demo-002',
    heading_path: ['2. 知识图谱解决了什么问题？', '2.2 支持关系推理'],
    reader_anchor: anchorize('2.2 支持关系推理'),
    page_number: 2,
    quote: '沿着关系路径可以回答「学完 B 之后应该学什么」这类多跳问题。',
  },
]

const GROUNDED_ANSWER = `知识图谱主要解决两类问题 [1]：

1. **知识碎片化**：把分散在各处的结论收敛成统一的三元组表达；
2. **关系难以表达**：用（主体，关系，客体）显式描述实体间关系 [2]。

在此基础上，检索增强生成才能沿着关系路径做多跳推理，并在回答里保留可核对的引用。`

const NOT_FOUND_ANSWER = `当前所选课程的课件中暂未找到与该问题直接相关的可靠依据，未为您编造答案。可以换一种问法，或确认一下当前选择的课程是否正确。`

const DEGRADED_ANSWER = `当前讲解服务暂时繁忙，以下为您检索到的相关课件原文片段供参考：

- 三元组表达事实，机器可以直接比较与推理 [1]
- 沿着关系路径可以回答多跳问题 [2]`

/* ---------------- 历史会话与消息 ---------------- */

const conversations = new Map()

function seed() {
  conversations.set('conv-demo-0001', {
    conversation_id: 'conv-demo-0001',
    last_message_time: '2026-12-12T02:30:00Z',
    course_id: 'demo-practice-02',
    messages: [
      {
        message_id: 'msg-1',
        role: 'user',
        message: '知识图谱解决了什么问题？',
        course_id: 'demo-practice-02',
        answer_type: null,
        source_refs: [],
        sequence_no: 1,
        create_time: '2026-12-12T02:29:00Z',
      },
      {
        message_id: 'msg-2',
        role: 'assistant',
        message: GROUNDED_ANSWER,
        course_id: 'demo-practice-02',
        answer_type: 'grounded',
        source_refs: MOCK_SOURCE_REFS,
        sequence_no: 2,
        create_time: '2026-12-12T02:29:05Z',
      },
    ],
  })
}

seed()

export function mockConversations() {
  const items = [...conversations.values()]
    .map((item) => ({
      conversation_id: item.conversation_id,
      last_message_time: item.last_message_time,
      message_count: item.messages.length,
    }))
    .sort((left, right) => String(right.last_message_time).localeCompare(String(left.last_message_time)))

  return { items, page: 1, page_size: 20 }
}

export function mockMessages(conversationId) {
  const found = conversations.get(String(conversationId))
  if (!found) return null
  return {
    conversation_id: found.conversation_id,
    items: found.messages,
    limit: 50,
    after_sequence: 0,
  }
}

export function mockDeleteConversation(conversationId) {
  const key = String(conversationId)
  if (!conversations.has(key)) return false
  conversations.delete(key)
  return true
}

/** 记录一条问答到历史，保证「刷新页面能恢复会话」这件事在 Mock 下也成立。 */
function appendMessages(conversationId, courseId, question, answer) {
  const found = conversations.get(conversationId) || {
    conversation_id: conversationId,
    last_message_time: null,
    course_id: courseId,
    messages: [],
  }

  const nextSeq = found.messages.length + 1
  found.messages.push({
    message_id: `msg-${conversationId}-${nextSeq}`,
    role: 'user',
    message: question,
    course_id: courseId,
    answer_type: null,
    source_refs: [],
    sequence_no: nextSeq,
    create_time: new Date().toISOString(),
  })
  found.messages.push({
    message_id: `msg-${conversationId}-${nextSeq + 1}`,
    role: 'assistant',
    message: answer.answer,
    course_id: courseId,
    answer_type: answer.answer_type,
    source_refs: answer.source_refs,
    sequence_no: nextSeq + 1,
    create_time: new Date().toISOString(),
  })

  found.last_message_time = new Date().toISOString()
  found.course_id = courseId
  conversations.set(conversationId, found)
}

export function mockAsk({ course_id: courseId = '', question, conversation_id: conversationId } = {}) {
  const text = String(question || '')
  const id = conversationId || `conv-${Date.now()}`

  let answer
  if (/离线|性能|缓存|推荐/.test(text)) {
    answer = {
      conversation_id: id,
      message_id: `msg-${Date.now()}`,
      answer: DEGRADED_ANSWER,
      answer_type: 'degraded',
      from_cache: false,
      source_refs: MOCK_SOURCE_REFS,
      created_at: new Date().toISOString(),
    }
  } else if (/天气|报名费|退款|怎么买/.test(text)) {
    answer = {
      conversation_id: id,
      message_id: `msg-${Date.now()}`,
      answer: NOT_FOUND_ANSWER,
      answer_type: 'not_found',
      from_cache: false,
      source_refs: [],
      created_at: new Date().toISOString(),
    }
  } else {
    answer = {
      conversation_id: id,
      message_id: `msg-${Date.now()}`,
      answer: GROUNDED_ANSWER,
      answer_type: 'grounded',
      from_cache: false,
      source_refs: MOCK_SOURCE_REFS,
      created_at: new Date().toISOString(),
    }
  }

  appendMessages(id, courseId, text, answer)
  return answer
}

export function resetMockTeaching() {
  conversations.clear()
  seed()
}
