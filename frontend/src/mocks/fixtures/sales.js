/**
 * 销售助手（售前客服）Mock：按 FR-001~FR-006 走完「方向引导 → 课程推荐 → 留资」。
 *
 * 状态按 conversation_id 隔离：同一次打开客服窗口内多轮共享，关窗重开即新会话。
 * 与真实后端一致的字段：reply / intent / options / courses / state / lead_saved /
 * contact_masked / form。课程卡片不含价格与课时（需求红线 R5）。
 */

const conversations = new Map()

const DIRECTIONS = [
  { id: 'd-backend', name: '后端开发' },
  { id: 'd-frontend', name: '前端开发' },
  { id: 'd-data', name: '数据分析' },
  { id: 'd-ai', name: '人工智能' },
]

const POSITIONS = {
  后端开发: [
    { id: 'p-java', name: 'Java 后端工程师' },
    { id: 'p-python', name: 'Python 后端工程师' },
  ],
  前端开发: [
    { id: 'p-vue', name: 'Vue 前端工程师' },
    { id: 'p-mini', name: '小程序开发工程师' },
  ],
  数据分析: [
    { id: 'p-bi', name: 'BI 数据分析师' },
    { id: 'p-sql', name: '数据仓库工程师' },
  ],
  人工智能: [
    { id: 'p-llm', name: '大模型应用工程师' },
    { id: 'p-cv', name: '计算机视觉工程师' },
  ],
}

const COURSES = {
  后端开发: [
    {
      name: 'Java 后端开发实战',
      intro: '从 Spring Boot 基础到分布式服务拆分，按项目节奏推进。',
      cover: '',
      duration: '48 讲 · 约 36 小时',
    },
    {
      name: 'Python 服务端工程',
      intro: '以 FastAPI 为主线，覆盖依赖注入、测试与部署。',
      cover: '',
      duration: '32 讲 · 约 24 小时',
    },
  ],
  前端开发: [
    {
      name: 'Vue 3 工程化实战',
      intro: '组合式 API、状态管理与构建优化，配套真实项目。',
      cover: '',
      duration: '40 讲 · 约 30 小时',
    },
  ],
  数据分析: [
    {
      name: 'SQL 与指标体系',
      intro: '从取数到指标口径，建立可复用的分析框架。',
      cover: '',
      duration: '28 讲 · 约 20 小时',
    },
  ],
  人工智能: [
    {
      name: '大模型应用开发',
      intro: '检索增强、工具调用与效果评估的完整链路。',
      cover: '',
      duration: '36 讲 · 约 28 小时',
    },
  ],
}

const LEAD_FORM = {
  action: 'lead_capture',
  title: '留下联系方式',
  fields: [
    { name: 'surname', label: '姓氏', type: 'text', required: true },
    { name: 'contact', label: '联系方式（手机号或微信）', type: 'text', required: true },
  ],
}

/** 从自由文本里粗提手机号做脱敏展示；提取不到就不要编造。 */
function maskContact(message) {
  const mobile = String(message).match(/1[3-9]\d{9}/)
  if (mobile) return `${mobile[0].slice(0, 3)}****${mobile[0].slice(7)}`
  return null
}

function stateOf(conversationId) {
  if (!conversations.has(conversationId)) {
    conversations.set(conversationId, { level1: null, level2: null, stage: 'direction' })
  }
  return conversations.get(conversationId)
}

export function salesReply(conversationId, message) {
  const state = stateOf(conversationId)
  const text = String(message || '').trim()

  if (state.stage === 'direction') {
    state.stage = 'position'
    return {
      reply: '好的，先帮你选个方向。下面这几类是我们课程覆盖最多的方向，你想往哪边走？',
      intent: 'direction_guide',
      options: DIRECTIONS,
      courses: [],
      state: { level1_id: null, level2_id: null },
      lead_saved: false,
      contact_masked: null,
      form: null,
    }
  }

  if (state.stage === 'position') {
    const hit = DIRECTIONS.find((item) => text.includes(item.name))
    state.level1 = hit ? hit.name : DIRECTIONS[0].name
    state.stage = 'course'
    return {
      reply: `方向记下了：${state.level1}。这个方向下有几个常见岗位，你更贴近哪一个？`,
      intent: 'direction_guide',
      options: POSITIONS[state.level1] || [],
      courses: [],
      state: { level1_id: (hit || DIRECTIONS[0]).id, level2_id: null },
      lead_saved: false,
      contact_masked: null,
      form: null,
    }
  }

  if (state.stage === 'course') {
    const position = (POSITIONS[state.level1] || []).find((item) => text.includes(item.name))
    state.level2 = position ? position.name : null
    state.stage = 'lead'

    return {
      reply: `${state.level2 ? `「${state.level2}」` : ''}对应的课程我列在下面了。想让老师给你发一份详细的学习路线，可以留个联系方式。`,
      intent: 'course_intro',
      options: [],
      courses: COURSES[state.level1] || [],
      state: { level1_id: null, level2_id: position?.id || null },
      lead_saved: false,
      contact_masked: null,
      form: LEAD_FORM,
    }
  }

  // stage = lead：把用户这轮输入当作留资内容
  const masked = maskContact(text)
  if (!masked) {
    return {
      reply: '我没识别到手机号。方便的话直接回复「我姓张，手机号 13800000000」这样的格式，我帮您登记。',
      intent: 'lead_capture',
      options: [],
      courses: [],
      state: { level1_id: null, level2_id: null },
      lead_saved: false,
      contact_masked: null,
      form: LEAD_FORM,
    }
  }

  state.stage = 'done'
  return {
    reply:
      '已经帮你登记好了，负责这个方向的老师会在 1 个工作日内联系你。想先自己看看课程，也可以直接在「课程」里浏览。',
    intent: 'lead_capture',
    options: [],
    courses: [],
    state: { level1_id: null, level2_id: null },
    lead_saved: true,
    // 只回脱敏值：前端也只展示这个字段。
    contact_masked: masked,
    form: null,
  }
}

export function resetMockSales() {
  conversations.clear()
}
