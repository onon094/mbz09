<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

import { salesApi } from '@/api'
import { ERROR_CODES } from '@/api/error'
import { API_MODE } from '@/mocks'
import { useAuthStore, useUiStore } from '@/stores'

/**
 * 全站智能客服悬浮窗（售前咨询）。
 *
 * 严格按销售助手前端需求实现：
 * - 打开窗口生成 conversation_id（同一窗口内不变，关窗重开生成新的）；
 * - 每轮调用 POST /api/v1/sales/chat，按返回渲染 options 按钮 / courses 卡片 / 留资表单；
 * - 联系方式只展示后端给的 contact_masked，永不展示、也不猜测明文；
 * - 接口非流式，不做 SS 伪流式；
 * - 错误按 code 分支，不解析 message 文案做业务判断。
 */
const ui = useUiStore()
const auth = useAuthStore()

const open = computed(() => ui.salesWidgetOpen)
const isDemo = API_MODE === 'mock'

const draft = ref('')
const sending = ref(false)
const errorText = ref('')
const listRef = ref(null)
const formValues = reactive({})
const formError = ref('')

let seq = 0
let conversationId = ''

const QUICK_QUESTIONS = ['我想学编程，学什么方向好？', '有哪些课程？', '怎么报名上课？']

/** 每次开窗生成新会话 ID；crypto.randomUUID 不可用时退化为时间戳 + 随机串。 */
function newConversationId() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `conv-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`
}

const welcome = computed(() => {
  const name = auth.isAuthenticated ? auth.displayName : '同学'
  return `${name}你好，我是码帮智智能客服。想学什么方向、有没有基础，都可以告诉我，我帮你挑课程。`
})

const messages = ref([{ id: 1, role: 'assistant', text: welcome.value }])

/** 最近一条带表单的消息决定表单是否显示。 */
const activeForm = computed(() => {
  for (let index = messages.value.length - 1; index >= 0; index -= 1) {
    const message = messages.value[index]
    if (message.form) return message.form
    if (message.role === 'user') return null
  }
  return null
})

const pendingOptions = computed(() => {
  const last = messages.value.at(-1)
  return last?.options?.length ? last.options : []
})

const leadSaved = computed(() =>
  messages.value.some((message) => message.lead_saved && message.contact_masked),
)

function pushMessage(payload) {
  seq += 1
  messages.value.push({ id: seq, role: 'assistant', ...payload })
}

async function scrollToBottom() {
  await nextTick()
  const el = listRef.value
  if (el) el.scrollTop = el.scrollHeight
}

/** 错误提示：按 code 分支给出可执行建议，不展示后端原文里的技术细节。 */
function readableError(error) {
  const code = error?.code
  if (code === ERROR_CODES.UNAUTHORIZED || error?.status === 401) {
    return '登录状态已失效，请重新登录后再咨询。'
  }
  if (code === ERROR_CODES.RATE_LIMITED || error?.status === 429) {
    return '咨询的人有点多，请稍后再试。'
  }
  if (error?.status === 404 || code === 'NOT_FOUND') {
    return '客服服务暂不可用，可以先浏览「课程」，或稍后再来咨询。'
  }
  if (code === ERROR_CODES.TIMEOUT || code === ERROR_CODES.NETWORK_ERROR) {
    return '网络异常，请检查连接后重试。'
  }
  return error?.message || '发送失败，请稍后重试。'
}

async function send(text) {
  const value = String(text ?? draft.value).trim()
  if (!value || sending.value) return

  if (!conversationId) conversationId = newConversationId()

  seq += 1
  messages.value.push({ id: seq, role: 'user', text: value })
  draft.value = ''
  sending.value = true
  errorText.value = ''
  formError.value = ''

  scrollToBottom()

  try {
    const result = await salesApi.chat({ conversationId, message: value })
    pushMessage({
      text: result.reply,
      options: result.options,
      courses: result.courses,
      form: result.form,
      lead_saved: result.lead_saved,
      contact_masked: result.contact_masked,
    })

    if (result.form) {
      Object.keys(formValues).forEach((key) => delete formValues[key])
      result.form.fields.forEach((field) => {
        formValues[field.name] = ''
      })
    }
  } catch (error) {
    errorText.value = readableError(error)
  } finally {
    sending.value = false
    scrollToBottom()
  }
}

function ask(question) {
  send(question)
}

function submitForm(form) {
  const missing = form.fields.filter(
    (field) => field.required && !String(formValues[field.name] ?? '').trim(),
  )
  if (missing.length) {
    formError.value = `请填写${missing.map((field) => field.label).join('、')}`
    return
  }

  // 按需求把表单内容拼成一句话发回，身份仍由后端识别。
  const surname = String(formValues.surname ?? formValues.name ?? '').trim()
  const contact = String(formValues.contact ?? formValues.mobile ?? '').trim()
  const parts = []
  if (surname) parts.push(`我姓${surname}`)
  if (contact) parts.push(`联系方式${contact}`)
  send(parts.join('，'))
}

function onKeydown(event) {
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

// 关窗即结束本次会话：下次打开是新的 conversation_id（需求 FR-006）。
// 同时**清空上一次的聊天记录**——否则重新开窗还会看到上一个会话（甚至上一个账号）
// 的对话，实测表现为「未登录打开客服，里面显示学员的记录」。
watch(open, (value) => {
  if (value) {
    conversationId = newConversationId()
    seq = 1
    messages.value = [{ id: 1, role: 'assistant', text: welcome.value }]
    draft.value = ''
    errorText.value = ''
    formError.value = ''
    for (const key of Object.keys(formValues)) delete formValues[key]
    scrollToBottom()
  } else {
    conversationId = ''
  }
})

// 登录态变化时（例如刚登录），欢迎语里的人称要跟着变，不沿用旧昵称。
watch(
  () => auth.displayName || auth.isAuthenticated,
  () => {
    if (messages.value.length === 1 && messages.value[0].role === 'assistant') {
      messages.value = [{ id: 1, role: 'assistant', text: welcome.value }]
    }
  },
)

onMounted(() => document.addEventListener('keydown', onEsc))
onBeforeUnmount(() => document.removeEventListener('keydown', onEsc))
</script>

<template>
  <div class="sales">
    <Transition name="fade">
      <div
        v-if="open"
        id="sales-panel"
        class="panel"
        role="dialog"
        aria-label="智能客服"
        aria-modal="false"
      >
        <header class="panel__head">
          <div class="panel__id">
            <span class="panel__avatar" aria-hidden="true">AI</span>
            <div>
              <p class="panel__title">智能客服</p>
              <p class="panel__sub">{{ isDemo ? '演示会话 · 本地演示数据' : '在线咨询' }}</p>
            </div>
          </div>
          <button type="button" class="panel__close" aria-label="关闭智能客服" @click="close">
            ×
          </button>
        </header>

        <div ref="listRef" class="panel__list" aria-live="polite" aria-relevant="additions">
          <div
            v-for="message in messages"
            :key="message.id"
            class="msg"
            :class="`msg--${message.role}`"
          >
            <div class="msg__body">
              <p class="msg__bubble">{{ message.text }}</p>

              <!-- 方向 / 岗位选项：点了就把名称作为一句话发回 -->
              <div v-if="message.options?.length" class="options">
                <button
                  v-for="option in message.options"
                  :key="option.id"
                  type="button"
                  class="option"
                  :disabled="sending"
                  @click="ask(option.name)"
                >
                  {{ option.name }}
                </button>
              </div>

              <!-- 课程卡片：只给名称、简介、时长，不含价格与课时 -->
              <ul v-if="message.courses?.length" class="courses">
                <li v-for="course in message.courses" :key="course.name" class="course">
                  <p class="course__name">{{ course.name }}</p>
                  <p v-if="course.intro" class="course__intro">{{ course.intro }}</p>
                  <p v-if="course.duration" class="course__meta">{{ course.duration }}</p>
                </li>
              </ul>

              <!-- 留资成功：只展示脱敏结果 -->
              <p v-if="message.lead_saved && message.contact_masked" class="lead-ok">
                已留资成功，我们会通过 {{ message.contact_masked }} 联系你。
              </p>
            </div>
          </div>

          <form
            v-if="activeForm"
            class="lead"
            aria-label="留下联系方式"
            @submit.prevent="submitForm(activeForm)"
          >
            <p class="lead__title">{{ activeForm.title || '留下联系方式' }}</p>
            <label
              v-for="field in activeForm.fields"
              :key="field.name"
              class="lead__row"
              :for="`lead-${field.name}`"
            >
              <span class="lead__label">
                {{ field.label }}<span v-if="field.required" aria-hidden="true"> *</span>
              </span>
              <input
                :id="`lead-${field.name}`"
                v-model="formValues[field.name]"
                class="lead__input"
                type="text"
                :required="field.required"
                autocomplete="off"
              />
            </label>
            <p v-if="formError" class="lead__error" role="alert">{{ formError }}</p>
            <div class="lead__actions">
              <button type="submit" class="btn btn--primary" :disabled="sending">提交</button>
              <span class="lead__hint">只用于联系你，不会公开展示</span>
            </div>
          </form>

          <div v-if="sending" class="msg msg--assistant">
            <p class="msg__bubble msg__bubble--typing" aria-label="正在输入">···</p>
          </div>
        </div>

        <p v-if="errorText" class="panel__error" role="alert">{{ errorText }}</p>

        <p v-if="leadSaved" class="panel__done">资料已提交，老师会尽快联系你。</p>

        <template v-else>
          <div v-if="messages.length <= 1 && !pendingOptions.length" class="panel__quick">
            <button
              v-for="question in QUICK_QUESTIONS"
              :key="question"
              type="button"
              class="quick"
              :disabled="sending"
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
  width: 380px;
  max-width: calc(100vw - var(--sp-5) * 2);
  height: 520px;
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

.msg__body {
  max-width: 88%;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.msg__bubble {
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

.options {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sp-2);
}

.option {
  padding: 6px 12px;
  border: 1px solid var(--brand-500);
  border-radius: var(--radius-pill);
  background: var(--brand-50);
  color: var(--brand-700);
  font-size: 12px;
  cursor: pointer;
}

.option:hover:not(:disabled) {
  background: var(--brand-100);
}

.option:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.courses {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.course {
  padding: var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
}

.course__name {
  font-size: 13px;
  font-weight: 600;
}

.course__intro {
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-muted);
}

.course__meta {
  margin-top: var(--sp-1);
  font-size: 11px;
  color: var(--text-faint);
}

.lead-ok {
  font-size: 12px;
  color: var(--success-600);
  background: var(--success-100);
  border-radius: var(--radius-sm);
  padding: var(--sp-2) var(--sp-3);
}

.lead {
  margin-top: var(--sp-1);
  padding: var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.lead__title {
  font-size: 13px;
  font-weight: 600;
}

.lead__row {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.lead__label {
  font-size: 12px;
  color: var(--text-muted);
}

.lead__input {
  height: 34px;
  padding: 0 var(--sp-2);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  font: inherit;
  font-size: 13px;
  color: var(--text);
  background: var(--surface);
}

.lead__input:focus {
  border-color: var(--brand-500);
  outline: none;
  box-shadow: 0 0 0 3px var(--brand-100);
}

.lead__error {
  font-size: 12px;
  color: var(--danger-600);
}

.lead__actions {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
}

.lead__hint {
  font-size: 11px;
  color: var(--text-faint);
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

.quick:hover:not(:disabled) {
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

.panel__error {
  padding: var(--sp-2) var(--sp-4);
  background: var(--danger-100);
  color: var(--danger-600);
  font-size: 12px;
}

.panel__done {
  padding: var(--sp-3) var(--sp-4);
  border-top: 1px solid var(--border);
  background: var(--success-100);
  color: var(--success-600);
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
    height: min(76vh, 560px);
    max-height: calc(100vh - 120px);
  }

  .fab {
    height: 42px;
  }
}
</style>
