<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { API_MODE } from '@/mocks'
import { useAuthStore, useUiStore } from '@/stores'

/**
 * 全站智能客服悬浮窗（基础版）。
 *
 * 边界：
 * - 客服会话的真实接口（source=sales）尚未实现，本组件在 Mock 模式下用本地演示回复，
 *   并在面板内持续标注「演示会话」，不伪造后端已接通。
 * - real 模式下不发送任何请求，输入区禁用并提示接口待接入，避免把演示当真实能力。
 */
const ui = useUiStore()
const auth = useAuthStore()

const open = computed(() => ui.salesWidgetOpen)
const isDemo = API_MODE === 'mock'

const draft = ref('')
const sending = ref(false)
const listRef = ref(null)
let seq = 0

const QUICK_QUESTIONS = ['有哪些课程可以学习？', '练习和考试怎么开始？', '学情分析看什么？']

const welcome = computed(() => {
  const name = auth.isAuthenticated ? auth.displayName : '同学'
  return `${name}你好，我是码帮智智能客服。课程咨询、练习考试、账号与授权问题都可以问我。`
})

const messages = ref([
  { id: 1, role: 'assistant', text: '' },
])

messages.value[0].text = welcome.value

/** 演示回复：仅按关键词给出引导性回答，不代表真实模型输出。 */
const DEMO_RULES = [
  {
    match: /价格|多少钱|购买|付款|支付|优惠|报名/,
    text: '课程的定价、下单和支付都在老师平台完成，本平台不提供购买流程。如果你已在老师平台获得课程授权，回到「我的课程」就能看到对应课程。',
  },
  {
    match: /课程|推荐|学什么|内容/,
    text: '在「我的课程」里可以查看已授权的课程与学习进度，点进课程能看到章节和讲次。具体课程目录与视频由老师平台提供。',
  },
  {
    match: /练习|考试|题目|做题|判分/,
    text: '「AI 练习」会按课程和已学知识点出题，支持不定项选择、论述、代码填空、场景分析四类题型；「章节考试」按课程组织。两块功能在后续阶段接入。',
  },
  {
    match: /学情|进度|薄弱|分析|报告/,
    text: '「学情分析」会展示掌握度画像、章节趋势和薄弱章节建议。没有数据时会明确显示空态，不会用假数据填充。',
  },
  {
    match: /账号|登录|密码|授权/,
    text: '账号统一使用老师平台已授权的账号登录。本平台不提供注册、改密和绑定流程，账号问题需要在老师平台处理。',
  },
]

const DEMO_FALLBACK =
  '这个问题我需要更具体的信息。你可以先说说想了解的课程名称，或者问练习、考试、学情、账号授权相关的功能。'

function demoReply(text) {
  const hit = DEMO_RULES.find((rule) => rule.match.test(text))
  return hit ? hit.text : DEMO_FALLBACK
}

function pushMessage(role, text) {
  messages.value.push({ id: ++seq, role, text })
}

async function scrollToBottom() {
  await nextTick()
  const el = listRef.value
  if (el) el.scrollTop = el.scrollHeight
}

async function send(text) {
  const value = String(text ?? draft.value).trim()
  if (!value || sending.value || !isDemo) return

  pushMessage('user', value)
  draft.value = ''
  sending.value = true
  scrollToBottom()

  // 演示打字延迟，让交互节奏接近真实对话；不发起任何网络请求。
  await new Promise((resolve) => setTimeout(resolve, 560))
  pushMessage('assistant', demoReply(value))
  sending.value = false
  scrollToBottom()
}

function ask(question) {
  send(question)
}

function onKeydown(event) {
  // Enter 发送，Shift+Enter 换行
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    send()
  }
}

function close() {
  ui.setSalesWidgetOpen(false)
}

function onEsc(event) {
  if (event.key === 'Escape' && open.value) close()
}

watch(open, (value) => {
  if (value) scrollToBottom()
})

onMounted(() => document.addEventListener('keydown', onEsc))
onBeforeUnmount(() => document.removeEventListener('keydown', onEsc))
</script>

<template>
  <div class="sales">
    <Transition name="fade">
      <div v-if="open" id="sales-panel" class="panel" role="dialog" aria-label="智能客服" aria-modal="false">
        <header class="panel__head">
          <div class="panel__id">
            <span class="panel__avatar" aria-hidden="true">AI</span>
            <div>
              <p class="panel__title">智能客服</p>
              <p class="panel__sub">
                {{ isDemo ? '演示会话 · 客服接口待接入' : '接口尚未接入后端' }}
              </p>
            </div>
          </div>
          <button type="button" class="panel__close" aria-label="关闭智能客服" @click="close">×</button>
        </header>

        <div ref="listRef" class="panel__list" aria-live="polite" aria-relevant="additions">
          <div
            v-for="message in messages"
            :key="message.id"
            class="msg"
            :class="`msg--${message.role}`"
          >
            <p class="msg__bubble">{{ message.text }}</p>
          </div>

          <div v-if="sending" class="msg msg--assistant">
            <p class="msg__bubble msg__bubble--typing" aria-label="正在输入">···</p>
          </div>
        </div>

        <div v-if="!isDemo" class="panel__offline">
          智能客服接口尚未接入后端，当前不可发送消息。
        </div>

        <template v-else>
          <div v-if="messages.length <= 1" class="panel__quick">
            <button
              v-for="question in QUICK_QUESTIONS"
              :key="question"
              type="button"
              class="quick"
              @click="ask(question)"
            >
              {{ question }}
            </button>
          </div>

          <form class="panel__input" @submit.prevent="send()">
            <label class="visually-hidden" for="sales-draft">输入消息</label>
            <textarea
              id="sales-draft"
              v-model="draft"
              class="panel__textarea"
              rows="1"
              placeholder="输入问题，Enter 发送"
              :disabled="sending"
              @keydown="onKeydown"
            />
            <button
              type="submit"
              class="panel__send"
              :disabled="!draft.trim() || sending"
              aria-label="发送消息"
            >
              发送
            </button>
          </form>
        </template>
      </div>
    </Transition>

    <button
      type="button"
      class="fab"
      :class="{ 'is-open': open }"
      :aria-expanded="open"
      aria-controls="sales-panel"
      :aria-label="open ? '收起智能客服' : '打开智能客服'"
      @click="ui.setSalesWidgetOpen(!open)"
    >
      <span v-if="!open" class="fab__icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none">
          <path
            d="M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v7a2.5 2.5 0 0 1-2.5 2.5H9l-4 3v-3H6.5A2.5 2.5 0 0 1 4 13.5v-7Z"
            stroke="currentColor"
            stroke-width="1.6"
            stroke-linejoin="round"
          />
        </svg>
      </span>
      <span v-else class="fab__icon" aria-hidden="true">×</span>
      <span class="fab__text">{{ open ? '' : '智能客服' }}</span>
    </button>
  </div>
</template>

<style scoped>
.sales {
  position: fixed;
  right: var(--sp-5);
  bottom: var(--sp-5);
  z-index: 60;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: var(--sp-3);
}

.fab {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-2);
  height: 44px;
  padding: 0 var(--sp-4);
  border: none;
  border-radius: var(--radius-pill);
  background: linear-gradient(135deg, var(--brand-600), var(--teal-500));
  color: #fff;
  font-size: 14px;
  font-weight: 550;
  cursor: pointer;
  box-shadow: var(--shadow-lg);
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease;
}

.fab:hover {
  transform: translateY(-2px);
}

.fab.is-open {
  width: 44px;
  padding: 0;
  justify-content: center;
  background: var(--surface);
  color: var(--text-muted);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-md);
}

.fab__icon {
  display: inline-flex;
  font-size: 16px;
  line-height: 1;
}

.fab__text:empty {
  display: none;
}

.panel {
  width: 360px;
  max-width: calc(100vw - var(--sp-5) * 2);
  height: 480px;
  max-height: calc(100vh - 140px);
  display: flex;
  flex-direction: column;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}

.panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-2);
  padding: var(--sp-3) var(--sp-4);
  border-bottom: 1px solid var(--border);
  background: var(--surface-2);
}

.panel__id {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  min-width: 0;
}

.panel__avatar {
  flex: 0 0 30px;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: linear-gradient(135deg, var(--brand-600), var(--teal-500));
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  display: grid;
  place-items: center;
}

.panel__title {
  font-size: 13px;
  font-weight: 600;
}

.panel__sub {
  font-size: 11px;
  color: var(--text-faint);
}

.panel__close {
  flex: 0 0 auto;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-faint);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}

.panel__close:hover {
  background: var(--surface-3);
  color: var(--text);
}

.panel__list {
  flex: 1;
  overflow-y: auto;
  padding: var(--sp-4);
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
  background: var(--bg);
}

.msg {
  display: flex;
}

.msg--user {
  justify-content: flex-end;
}

.msg__bubble {
  max-width: 82%;
  padding: 9px var(--sp-3);
  border-radius: var(--radius);
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.msg--assistant .msg__bubble {
  background: var(--surface);
  border: 1px solid var(--border);
  color: var(--text);
  border-top-left-radius: 4px;
}

.msg--user .msg__bubble {
  background: var(--brand-600);
  color: #fff;
  border-top-right-radius: 4px;
}

.msg__bubble--typing {
  color: var(--text-faint);
  letter-spacing: 2px;
}

.panel__quick {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-2);
  padding: var(--sp-3) var(--sp-4);
  border-top: 1px solid var(--border);
  background: var(--surface);
}

.quick {
  padding: 5px 10px;
  border: 1px solid var(--border);
  border-radius: var(--radius-pill);
  background: var(--surface-2);
  font-size: 12px;
  color: var(--text-muted);
  cursor: pointer;
}

.quick:hover {
  border-color: var(--brand-500);
  color: var(--brand-600);
}

.panel__input {
  display: flex;
  align-items: flex-end;
  gap: var(--sp-2);
  padding: var(--sp-3) var(--sp-4);
  border-top: 1px solid var(--border);
  background: var(--surface);
}

.panel__textarea {
  flex: 1;
  min-height: 36px;
  max-height: 92px;
  padding: 8px var(--sp-2);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  background: var(--surface);
  font: inherit;
  font-size: 13px;
  color: var(--text);
  resize: none;
}

.panel__textarea:focus {
  border-color: var(--brand-500);
  outline: none;
  box-shadow: 0 0 0 3px var(--brand-100);
}

.panel__send {
  flex: 0 0 auto;
  height: 36px;
  padding: 0 var(--sp-4);
  border: none;
  border-radius: var(--radius-sm);
  background: var(--brand-600);
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}

.panel__send:disabled {
  background: var(--surface-3);
  color: var(--text-faint);
  cursor: not-allowed;
}

.panel__offline {
  padding: var(--sp-3) var(--sp-4);
  border-top: 1px solid var(--border);
  background: var(--warning-100);
  color: var(--warning-600);
  font-size: 12px;
}

.fade-enter-active,
.fade-leave-active {
  transition:
    opacity 0.16s ease,
    transform 0.16s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
  transform: translateY(8px);
}

@media (max-width: 640px) {
  .sales {
    right: var(--sp-3);
    bottom: var(--sp-3);
  }

  .panel {
    width: calc(100vw - var(--sp-3) * 2);
    height: min(70vh, 520px);
    max-height: calc(100vh - 120px);
  }

  .fab {
    height: 42px;
  }
}
</style>
