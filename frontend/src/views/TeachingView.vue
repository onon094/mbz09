<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { ERROR_CODES } from '@/api/error'
import { teachingApi } from '@/api'
import DocReader from '@/components/teaching/DocReader.vue'
import MarkdownBody from '@/components/teaching/MarkdownBody.vue'
import SourceRefList from '@/components/teaching/SourceRefList.vue'
import { formatRelativeDay } from '@/utils/datetime'

/**
 * 智能助教（teaching_assistant）。
 *
 * 三栏：左侧课程与历史会话 / 中间答疑 / 右侧课件溯源阅读。
 * 实现要点：
 * - SSE 优先（fetch + ReadableStream），失败可降级同步接口；
 * - 三态回答：grounded / not_found / degraded，not_found 不显示任何虚构出处；
 * - [n] 角标与出处卡片走同一套阅读跳转逻辑，只用 document_id 取正文；
 * - 重试不重复插入学员气泡，也不新建会话。
 */
const route = useRoute()
const router = useRouter()

const QUESTION_MAX = 2000

/* ---------- 会话 ----------
 * 2026-12-14 裁决：助教不再要求选课，默认检索知识库里的全部课件。
 * 因此这里没有 courseId，也没有课程下拉；提问只依赖登录态。
 */
const conversations = ref([])
const conversationsLoading = ref(true)
const conversationId = ref(null)
const deletingId = ref(null)
const sideError = ref('')

/* ---------- 消息 ---------- */
const messages = ref([])
const messagesLoading = ref(false)
const messagesError = ref('')
const loadingConversation = ref(false)

const question = ref('')
const sending = ref(false)
const sendError = ref('')
const needLogin = ref(false)
const listRef = ref(null)

let abortController = null
let messageSeed = 0

/* ---------- 阅读面板 ---------- */
const readerOpen = ref(false)
const readerLoading = ref(false)
const readerError = ref('')
const documentData = ref(null)
const readerFocus = ref(null)
const docCache = new Map()

const QUICK_QUESTIONS = ['知识图谱解决了什么问题？', 'RAG 是如何检索资料的？', 'Redis 缓存穿透是什么？']

const canSend = computed(() => question.value.trim().length > 0 && !sending.value)

function readableError(error) {
  if (error?.code === ERROR_CODES.UNAUTHORIZED || error?.status === 401) {
    needLogin.value = true
    return '登录状态已失效，请重新登录后继续提问。'
  }
  if (error?.code === ERROR_CODES.FORBIDDEN || error?.status === 403) {
    return '无权访问该会话或课件。'
  }
  if (error?.code === ERROR_CODES.NOT_FOUND || error?.status === 404) {
    return '会话或课件不存在，可能已被删除。'
  }
  if (error?.code === ERROR_CODES.VALIDATION_ERROR || error?.status === 422) {
    return error?.message || '问题不能为空，或超过 2000 字。'
  }
  if (error?.status === 502 || error?.code === ERROR_CODES.UPSTREAM_ERROR) {
    return '讲解服务暂时不可用，请稍后重试。'
  }
  if (error?.status === 409 || error?.code === ERROR_CODES.CONFLICT) {
    return '请求冲突，请刷新页面后重试。'
  }
  if (error?.code === ERROR_CODES.TIMEOUT || error?.code === ERROR_CODES.NETWORK_ERROR) {
    return '网络异常或超时，请检查连接后重试。'
  }
  return error?.message || '请求失败，请稍后重试。'
}

/* ---------- 初始化 ---------- */
async function loadConversations() {
  conversationsLoading.value = true
  try {
    const result = await teachingApi.conversations({ page: 1, pageSize: 20 })
    conversations.value = result.items
  } catch {
    // 历史加载失败不阻塞提问
    conversations.value = []
  } finally {
    conversationsLoading.value = false
  }
}

onMounted(async () => {
  await loadConversations()

  const queryId = route.query.conversation_id
  if (typeof queryId === 'string' && queryId) await openConversation(queryId)
})

/* ---------- 会话切换 ---------- */
async function openConversation(id) {
  if (loadingConversation.value) return
  loadingConversation.value = true
  messagesError.value = ''
  try {
    const result = await teachingApi.messages(id, { limit: 50 })
    conversationId.value = result.conversation_id
    messages.value = result.items.map((item) => ({
      id: ++messageSeed,
      role: item.role,
      text: item.message,
      answer_type: item.answer_type,
      source_refs: item.source_refs || [],
      from_cache: false,
      message_id: item.message_id,
      created_at: item.create_time,
      streaming: false,
      error: '',
      feedback: '',
      course_id: item.course_id,
    }))

    syncQuery(id)
    scrollToBottom()
  } catch (error) {
    messagesError.value = readableError(error)
    messages.value = []
    conversationId.value = null
  } finally {
    loadingConversation.value = false
  }
}

function newConversation() {
  stopStreaming()
  conversationId.value = null
  messages.value = []
  messagesError.value = ''
  sendError.value = ''
  readerOpen.value = false
  syncQuery(null)
}

async function removeConversation(id) {
  if (!id || deletingId.value || sending.value) return
  if (typeof window !== 'undefined' && typeof window.confirm === 'function') {
    if (!window.confirm('确认删除这条历史会话吗？删除后不可恢复。')) return
  }
  sideError.value = ''
  deletingId.value = id
  try {
    await teachingApi.deleteConversation(id)
    conversations.value = conversations.value.filter((item) => item.conversation_id !== id)
    if (conversationId.value === id) {
      newConversation()
    }
  } catch (error) {
    sideError.value = readableError(error)
  } finally {
    deletingId.value = null
  }
}

function syncQuery(id) {
  const query = { ...route.query }
  if (id) query.conversation_id = id
  else delete query.conversation_id
  router.replace({ query })
}

/* ---------- 提问与流式渲染 ---------- */
function pushMessage(payload) {
  messageSeed += 1
  messages.value.push({
    id: messageSeed,
    streaming: false,
    error: '',
    feedback: '',
    source_refs: [],
    ...payload,
  })
  return messages.value.at(-1)
}

async function scrollToBottom() {
  await nextTick()
  const el = listRef.value
  if (el) el.scrollTop = el.scrollHeight
}

async function send() {
  const text = question.value.trim()
  if (!text) return
  if (text.length > QUESTION_MAX) {
    sendError.value = `问题不能超过 ${QUESTION_MAX} 字`
    return
  }

  pushMessage({ role: 'user', text })
  question.value = ''
  sendError.value = ''
  needLogin.value = false
  await runAsk(text)
}

/** 流式问答：先插入空的助教气泡，逐段填充。失败保留已接收文本并给重试。 */
async function runAsk(text, assistantMessage = null) {
  const target =
    assistantMessage ||
    pushMessage({ role: 'assistant', text: '', streaming: true, answer_type: null })

  target.text = ''
  target.streaming = true
  target.error = ''
  target.answer_type = null
  target.from_cache = false
  target.kb_scope = ''
  target.source_refs = []
  sending.value = true
  abortController = new AbortController()

  let received = ''

  try {
    await teachingApi.askStream(
      { question: text, conversationId: conversationId.value },
      {
        onDelta: (chunk) => {
          received += chunk
          target.text = received
          scrollToBottom()
        },
        onDone: (answer) => {
          target.text = answer.answer || received
          target.answer_type = answer.answer_type || 'grounded'
          target.source_refs = answer.source_refs || []
          target.message_id = answer.message_id
          target.from_cache = Boolean(answer.from_cache)
          target.kb_scope = answer.kb_scope || ''
          target.kb_course_id = answer.kb_course_id || ''
          if (!conversationId.value && answer.conversation_id) {
            conversationId.value = answer.conversation_id
            syncQuery(answer.conversation_id)
            loadConversations()
          }
        },
        signal: abortController.signal,
      },
    )
  } catch (error) {
    if (error?.name === 'AbortError' || error?.code === 'ERR_CANCELED') {
      target.streaming = false
      target.error = '已停止生成。'
      target.text = received
      return
    }

    // 流式不可用时降级同步接口，避免整段问答直接失败。
    if (!received) {
      try {
        const answer = await teachingApi.ask({
          question: text,
          conversationId: conversationId.value,
        })
        target.text = answer.answer
        target.answer_type = answer.answer_type
        target.source_refs = answer.source_refs || []
        target.message_id = answer.message_id
        target.from_cache = Boolean(answer.from_cache)
        target.kb_scope = answer.kb_scope || ''
        target.kb_course_id = answer.kb_course_id || ''
        if (!conversationId.value && answer.conversation_id) {
          conversationId.value = answer.conversation_id
          syncQuery(answer.conversation_id)
          loadConversations()
        }
        return
      } catch (fallbackError) {
        target.error = readableError(fallbackError)
        return
      }
    }

    target.text = received
    target.error = readableError(error)
  } finally {
    target.streaming = false
    sending.value = false
    abortController = null
    scrollToBottom()
  }
}

function stopStreaming() {
  if (abortController) abortController.abort()
}

/** 重试：复用同一条助教气泡，不新增学员气泡，也不新建会话。 */
function retry(message) {
  const index = messages.value.findIndex((item) => item.id === message.id)
  if (index <= 0) return
  const previous = messages.value[index - 1]
  if (previous?.role !== 'user') return
  runAsk(previous.text, message)
}

function onKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    if (canSend.value) send()
  }
}

/** 快捷问题：先填输入框再发送，走同一条链路，便于用户看到自己问了什么。 */
function askQuick(text) {
  question.value = text
  send()
}

/* ---------- 出处与阅读 ---------- */
async function openRef(ref) {
  if (!ref) return
  readerFocus.value = {
    anchor: ref.reader_anchor || '',
    quote: ref.quote || '',
    heading_path: ref.heading_path || [],
    page_number: ref.page_number || 0,
  }
  readerOpen.value = true
  readerError.value = ''

  const cacheKey = `${ref.document_id}:${ref.document_version || 0}`
  if (docCache.has(cacheKey)) {
    documentData.value = docCache.get(cacheKey)
    return
  }

  readerLoading.value = true
  documentData.value = null
  try {
    const document = await teachingApi.documentContent(ref.document_id)
    docCache.set(cacheKey, document)
    documentData.value = document
  } catch (error) {
    readerError.value = readableError(error)
  } finally {
    readerLoading.value = false
  }
}

function onCite(message, index) {
  const ref = (message.source_refs || []).find((item) => item.ref_index === Number(index))
  if (ref) openRef(ref)
}

function retryReader() {
  const focus = readerFocus.value
  const ref = focus
    ? {
        document_id: documentData.value?.document_id || '',
        document_version: documentData.value?.document_version || 0,
        reader_anchor: focus.anchor,
        quote: focus.quote,
        heading_path: focus.heading_path,
        page_number: focus.page_number,
      }
    : null
  if (ref?.document_id) {
    docCache.delete(`${ref.document_id}:${ref.document_version}`)
    openRef(ref)
  }
}

async function rate(message, rating) {
  if (!conversationId.value || !message.message_id) return
  try {
    await teachingApi.feedback({
      conversationId: conversationId.value,
      messageId: message.message_id,
      rating,
    })
    message.feedback = rating
  } catch (error) {
    message.error = readableError(error)
  }
}

watch(readerOpen, (value) => {
  if (!value) {
    readerError.value = ''
    documentData.value = null
  }
})
</script>

<template>
  <div class="teaching" :class="{ 'has-reader': readerOpen }">
    <!-- 左：历史会话（不再有课程选择） -->
    <aside class="side">
      <button type="button" class="btn btn--primary side__new" :disabled="sending" @click="newConversation">
        新建对话
      </button>

      <section class="side__block side__block--grow">
        <p class="side__label">历史会话</p>
        <p v-if="sideError" class="side__error" role="alert">{{ sideError }}</p>
        <p v-if="conversationsLoading" class="side__hint">正在加载…</p>
        <p v-else-if="!conversations.length" class="side__hint">还没有历史会话。</p>
        <ul v-else class="conv">
          <li v-for="item in conversations" :key="item.conversation_id" class="conv__row">
            <button
              type="button"
              class="conv__item"
              :class="{ 'is-active': item.conversation_id === conversationId }"
              @click="openConversation(item.conversation_id)"
            >
              <span class="conv__time">{{ formatRelativeDay(item.last_message_time) || '刚刚' }}</span>
              <span class="conv__count">{{ item.message_count }} 条消息</span>
            </button>
            <button
              type="button"
              class="conv__del"
              :disabled="sending || deletingId === item.conversation_id"
              aria-label="删除会话"
              title="删除会话"
              @click.stop="removeConversation(item.conversation_id)"
            >
              ×
            </button>
          </li>
        </ul>
      </section>
    </aside>

    <!-- 中：答疑 -->
    <section class="chat">
      <header class="chat__head">
        <div>
          <h1 class="chat__title">智能助教</h1>
          <p class="chat__sub">
            知识库内全部课件均可答疑，学习问题会标注课件出处
          </p>
        </div>
      </header>

      <div ref="listRef" class="chat__list" aria-live="polite">
        <p v-if="messagesLoading" class="chat__state">正在加载会话…</p>
        <p v-else-if="messagesError" class="chat__state chat__state--error" role="alert">
          {{ messagesError }}
        </p>

        <div v-if="!messages.length && !messagesLoading" class="welcome">
          <p class="welcome__title">你好，我是这门课的智能助教</p>
          <p class="welcome__desc">
            我可以讲解课件里的知识点。点击答案中的 [1] 可以查看原文。报名和售后问题请找右下角的智能客服。
          </p>
          <div class="welcome__quick">
            <button
              v-for="item in QUICK_QUESTIONS"
              :key="item"
              type="button"
              class="quick"
              @click="askQuick(item)"
            >
              {{ item }}
            </button>
          </div>
        </div>

        <article
          v-for="message in messages"
          :key="message.id"
          class="turn"
          :class="`turn--${message.role}`"
        >
          <div class="turn__body">
            <template v-if="message.role === 'user'">
              <p class="bubble bubble--user">{{ message.text }}</p>
            </template>

            <template v-else>
              <div
                class="bubble bubble--assistant"
                :class="{
                  'is-notfound': message.answer_type === 'not_found',
                }"
              >
                <p v-if="message.answer_type === 'degraded'" class="banner banner--warn">
                  当前讲解服务暂时繁忙，以下为检索到的相关课件原文片段供参考。
                </p>
                <p v-else-if="message.answer_type === 'not_found' && message.kb_scope && message.kb_scope !== 'skipped'" class="banner banner--muted">
                  知识库的课件中暂未找到相关依据，未为您编造答案。
                </p>

                <MarkdownBody
                  v-if="message.text"
                  :markdown="message.text"
                  compact
                  @cite="onCite(message, $event)"
                />

                <p v-if="message.streaming && !message.text" class="typing" aria-label="正在生成">···</p>

                <p v-if="message.from_cache" class="cache-tag">命中课件缓存</p>

                <SourceRefList
                  v-if="message.answer_type !== 'not_found' && message.source_refs.length"
                  :refs="message.source_refs"
                  @open="openRef"
                />

                <div v-if="!message.streaming && !message.error" class="turn__actions">
                  <span v-if="message.answer_type === 'grounded'" class="turn__hint">
                    这个回答有帮助吗？
                  </span>
                  <button
                    type="button"
                    class="rate"
                    :class="{ 'is-on': message.feedback === 'up' }"
                    aria-label="回答有帮助"
                    @click="rate(message, 'up')"
                  >
                    👍
                  </button>
                  <button
                    type="button"
                    class="rate"
                    :class="{ 'is-on': message.feedback === 'down' }"
                    aria-label="回答没有帮助"
                    @click="rate(message, 'down')"
                  >
                    👎
                  </button>
                </div>

                <p v-if="message.error" class="turn__error" role="alert">
                  {{ message.error }}
                  <button type="button" class="link" @click="retry(message)">重试</button>
                </p>
              </div>
            </template>
          </div>
        </article>
      </div>

      <div v-if="needLogin" class="chat__login" role="alert">
        登录状态已失效，<RouterLink to="/login" class="link">去重新登录</RouterLink>
      </div>

      <p v-if="sendError" class="chat__error" role="alert">{{ sendError }}</p>

      <form class="composer" @submit.prevent="send">
        <label class="visually-hidden" for="ask-input">输入问题</label>
        <textarea
          id="ask-input"
          v-model="question"
          class="composer__input"
          rows="2"
          :maxlength="QUESTION_MAX"
          placeholder="输入你的问题，Enter 发送，Shift + Enter 换行"
          :disabled="sending"
          @keydown="onKeydown"
        />
        <div class="composer__side">
          <span class="composer__count">{{ question.length }}/{{ QUESTION_MAX }}</span>
          <button v-if="sending" type="button" class="btn" @click="stopStreaming">停止</button>
          <button v-else type="submit" class="btn btn--primary" :disabled="!canSend">发送</button>
        </div>
      </form>
    </section>

    <!-- 右：课件阅读 -->
    <DocReader
      :open="readerOpen"
      :loading="readerLoading"
      :error="readerError"
      :document="documentData"
      :focus="readerFocus"
      @close="readerOpen = false"
      @retry="retryReader"
    />
  </div>
</template>

<style scoped>
.teaching {
  display: grid;
  grid-template-columns: 248px minmax(0, 1fr);
  /* 锁死一行高度，右侧长课件由 DocReader 自己滚动，不能把网格撑高盖住页脚。 */
  grid-template-rows: minmax(0, 1fr);
  flex: 1;
  height: calc(100vh - var(--header-h));
  height: calc(100dvh - var(--header-h));
  min-height: 0;
  background: var(--bg);
}

.teaching.has-reader {
  grid-template-columns: 248px minmax(0, 1fr) minmax(320px, 420px);
}

/* ---------- 左侧 ---------- */
.side {
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
  padding: var(--sp-4);
  border-right: 1px solid var(--border);
  background: var(--surface);
  min-height: 0;
}

.side__block {
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
  min-height: 0;
}

.side__block--grow {
  flex: 1;
  overflow: hidden;
}

.side__label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
}

.side__hint {
  font-size: 12px;
  color: var(--text-faint);
}

.side__error {
  font-size: 12px;
  color: var(--danger-600);
}

.side__new {
  width: 100%;
}

.conv {
  list-style: none;
  margin: 0;
  padding: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: var(--sp-1);
}

.conv__row {
  display: flex;
  align-items: center;
  gap: 2px;
}

.conv__item {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--sp-2);
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.conv__item:hover {
  background: var(--surface-2);
}

.conv__item.is-active {
  border-color: var(--brand-500);
  background: var(--brand-50);
}

.conv__del {
  flex: 0 0 auto;
  width: 24px;
  height: 24px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-faint);
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
  opacity: 0.45;
  transition: opacity 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.conv__row:hover .conv__del,
.conv__item.is-active + .conv__del,
.conv__del:focus-visible {
  opacity: 1;
}

.conv__del:hover:not(:disabled) {
  background: var(--danger-100);
  color: var(--danger-600);
  opacity: 1;
}

.conv__del:disabled {
  cursor: not-allowed;
  opacity: 0.25;
}

.conv__time {
  font-size: 12px;
  color: var(--text);
}

.conv__count {
  font-size: 11px;
  color: var(--text-faint);
}

/* ---------- 中间 ---------- */
.chat {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.chat__head {
  padding: var(--sp-3) var(--sp-5);
  border-bottom: 1px solid var(--border);
  background: var(--surface);
}

.chat__title {
  font-size: 16px;
  font-weight: 650;
}

.chat__sub {
  font-size: 12px;
  color: var(--text-faint);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat__list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: var(--sp-5);
  display: flex;
  flex-direction: column;
  gap: var(--sp-4);
}

.chat__state {
  font-size: 13px;
  color: var(--text-muted);
}

.chat__state--error {
  color: var(--danger-600);
}

.welcome {
  max-width: 640px;
  margin: auto;
  padding: var(--sp-6);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  text-align: center;
}

.welcome__title {
  font-size: 16px;
  font-weight: 650;
}

.welcome__desc {
  margin-top: var(--sp-2);
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.7;
}

.welcome__quick {
  margin-top: var(--sp-4);
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: var(--sp-2);
}

.turn {
  display: flex;
}

.turn--user {
  justify-content: flex-end;
}

.turn__body {
  max-width: 86%;
  min-width: 0;
}

.bubble {
  border-radius: var(--radius-lg);
  padding: var(--sp-3) var(--sp-4);
}

.bubble--user {
  background: var(--brand-600);
  color: #fff;
  font-size: 13.5px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.bubble--assistant {
  background: var(--surface);
  border: 1px solid var(--border);
}

.banner {
  margin-bottom: var(--sp-2);
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  font-size: 12px;
}

.banner--warn {
  background: var(--warning-100);
  color: var(--warning-600);
}

.banner--muted {
  background: var(--surface-3);
  color: var(--text-muted);
}

.typing {
  color: var(--text-faint);
  letter-spacing: 2px;
}

.cache-tag {
  margin-top: var(--sp-2);
  font-size: 11px;
  color: var(--text-faint);
}

.turn__actions {
  display: flex;
  align-items: center;
  gap: var(--sp-1);
  margin-top: var(--sp-2);
}

.turn__hint {
  font-size: 11px;
  color: var(--text-faint);
  margin-right: var(--sp-1);
}

.rate {
  width: 28px;
  height: 26px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  font-size: 13px;
  cursor: pointer;
  filter: grayscale(1);
  opacity: 0.7;
}

.rate:hover {
  border-color: var(--brand-500);
  opacity: 1;
}

.rate.is-on {
  border-color: var(--brand-500);
  background: var(--brand-50);
  filter: none;
  opacity: 1;
}

.turn__error {
  margin-top: var(--sp-2);
  font-size: 12px;
  color: var(--danger-600);
  display: flex;
  align-items: center;
  gap: var(--sp-2);
}

.link {
  border: none;
  background: none;
  padding: 0;
  color: var(--brand-600);
  font-size: 12px;
  text-decoration: underline;
  cursor: pointer;
}

.chat__login,
.chat__error {
  padding: var(--sp-2) var(--sp-5);
  font-size: 12px;
  background: var(--danger-100);
  color: var(--danger-600);
}

.composer {
  display: flex;
  align-items: flex-end;
  gap: var(--sp-3);
  padding: var(--sp-3) var(--sp-5) var(--sp-4);
  border-top: 1px solid var(--border);
  background: var(--surface);
}

.composer__input {
  flex: 1;
  min-height: 62px;
  max-height: 160px;
  padding: var(--sp-2) var(--sp-3);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  background: var(--surface);
  font: inherit;
  font-size: 13px;
  line-height: 1.6;
  color: var(--text);
  resize: vertical;
}

.composer__input:focus {
  border-color: var(--brand-500);
  outline: none;
  box-shadow: 0 0 0 3px var(--brand-100);
}

.composer__side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: var(--sp-1);
}

.composer__count {
  font-size: 11px;
  color: var(--text-faint);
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

@media (max-width: 1200px) {
  .teaching,
  .teaching.has-reader {
    grid-template-columns: 220px minmax(0, 1fr);
  }

  .teaching.has-reader :deep(.reader) {
    position: fixed;
    top: var(--header-h);
    right: 0;
    bottom: 0;
    width: min(420px, 92vw);
    z-index: 40;
    box-shadow: var(--shadow-lg);
  }
}

@media (max-width: 900px) {
  .teaching,
  .teaching.has-reader {
    grid-template-columns: minmax(0, 1fr);
  }

  .side {
    border-right: none;
    border-bottom: 1px solid var(--border);
    max-height: 220px;
    overflow-y: auto;
  }

  .chat__list {
    padding: var(--sp-4);
  }

  .turn__body {
    max-width: 94%;
  }
}
</style>
