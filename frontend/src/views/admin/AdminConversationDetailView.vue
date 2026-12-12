<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { adminApi } from '@/api'
import MarkdownBody from '@/components/teaching/MarkdownBody.vue'
import { formatDateTime } from '@/utils/datetime'

/**
 * 会话详情（admin_console）。
 *
 * 只读存档：按 sequence_no 升序展示，助教回答的溯源信息默认折叠，
 * 展开后逐条列出 document_title / heading_path / page_number / quote。
 * 这里不做跳转阅读——后台没有课件阅读面板，跳过去只会 404。
 */
const route = useRoute()

const conversation = ref(null)
const loading = ref(true)
const error = ref('')
const openRefs = ref([])

const conversationId = computed(() => String(route.params.conversationId || ''))

const SOURCE_LABELS = {
  sales: '智能客服',
  teaching: '智能助教',
}

/** sequence_no 是会话内唯一且递增的；缺失时按原顺序兜底。 */
const messages = computed(() => {
  const list = Array.isArray(conversation.value?.messages) ? conversation.value.messages : []
  return [...list].sort((left, right) => {
    const diff = (left.sequence_no || 0) - (right.sequence_no || 0)
    return diff !== 0 ? diff : 0
  })
})

onMounted(load)
watch(conversationId, load)

async function load() {
  loading.value = true
  error.value = ''
  openRefs.value = []

  try {
    conversation.value = await adminApi.getConversation(conversationId.value)
  } catch (err) {
    conversation.value = null
    error.value = err?.message || '会话加载失败'
  } finally {
    loading.value = false
  }
}

function sourceLabel(value) {
  return SOURCE_LABELS[value] || value || '未知来源'
}

function hasRefs(message) {
  return Array.isArray(message.source_refs) && message.source_refs.length > 0
}

function toggleRefs(messageId) {
  openRefs.value = openRefs.value.includes(messageId)
    ? openRefs.value.filter((id) => id !== messageId)
    : [...openRefs.value, messageId]
}

function refsOpen(messageId) {
  return openRefs.value.includes(messageId)
}

/** 出处字段容错：heading_path 可能是字符串，统一成数组。 */
function headingText(ref) {
  if (Array.isArray(ref?.heading_path)) return ref.heading_path.join(' > ')
  return String(ref?.heading_path || '')
}

function documentTitle(ref) {
  return ref?.document_title || ref?.document_id || '未命名课件'
}
</script>

<template>
  <section class="page conversation">
    <header class="head">
      <div>
        <RouterLink class="back" to="/admin/conversations">← 返回会话列表</RouterLink>
        <h1 class="head__title">
          {{ conversation?.title || (conversation ? `会话 ${conversationId}` : '会话详情') }}
        </h1>
        <p v-if="conversation" class="head__desc">
          {{ sourceLabel(conversation.source) }} · {{ messages.length }} 条消息 ·
          始于 {{ formatDateTime(conversation.created_at) || '—' }}
        </p>
      </div>
    </header>

    <p v-if="loading" class="state">正在加载会话…</p>

    <div v-else-if="error" class="state state--error" role="alert">
      <p>{{ error }}</p>
      <button type="button" class="btn" @click="load">重试</button>
    </div>

    <p v-else-if="!messages.length" class="state">这个会话没有消息记录。</p>

    <ol v-else class="thread">
      <li
        v-for="message in messages"
        :key="message.message_id || message.sequence_no"
        class="item"
        :class="message.role === 'user' ? 'item--user' : 'item--assistant'"
      >
        <div class="item__head">
          <span class="item__role">{{ message.role === 'user' ? '用户' : 'AI' }}</span>
          <span class="item__time">{{ formatDateTime(message.create_time) || '—' }}</span>
          <span class="item__seq">#{{ message.sequence_no }}</span>
        </div>

        <div class="item__body">
          <!-- 用户消息保持纯文本（可能有换行）；助手回答按 Markdown 渲染。 -->
          <p v-if="message.role === 'user'" class="item__text">{{ message.message }}</p>
          <MarkdownBody v-else :markdown="message.message" compact />
        </div>

        <div v-if="hasRefs(message)" class="refs">
          <button type="button" class="refs__toggle" @click="toggleRefs(message.message_id)">
            {{ refsOpen(message.message_id) ? '收起出处' : `查看出处（${message.source_refs.length}）` }}
          </button>

          <ul v-if="refsOpen(message.message_id)" class="refs__list">
            <li
              v-for="(ref, index) in message.source_refs"
              :key="`${ref.ref_index}-${index}`"
              class="ref"
            >
              <p class="ref__head">
                <span class="ref__index">[{{ ref.ref_index ?? index + 1 }}]</span>
                <span class="ref__doc">{{ documentTitle(ref) }}</span>
                <span v-if="Number(ref.page_number) > 0" class="ref__page">
                  P.{{ ref.page_number }}
                </span>
              </p>
              <p v-if="headingText(ref)" class="ref__path">{{ headingText(ref) }}</p>
              <p v-if="ref.quote" class="ref__quote">{{ ref.quote }}</p>
            </li>
          </ul>
        </div>
      </li>
    </ol>
  </section>
</template>

<style scoped>
.conversation {
  display: flex;
  flex-direction: column;
  gap: var(--sp-4);
}

.head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--sp-4);
  flex-wrap: wrap;
}

.back {
  display: inline-block;
  margin-bottom: var(--sp-2);
  font-size: 12px;
  color: var(--text-muted);
}

.back:hover {
  color: var(--brand-700);
}

.head__title {
  font-size: 22px;
  font-weight: 700;
  word-break: break-word;
}

.head__desc {
  margin-top: 2px;
  font-size: 13px;
  color: var(--text-muted);
}

.thread {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
}

.item {
  padding: var(--sp-3) var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
}

.item--user {
  background: var(--surface-2);
}

.item__head {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 11px;
  color: var(--text-faint);
}

.item__role {
  padding: 0 6px;
  border-radius: var(--radius-pill);
  border: 1px solid var(--border);
  font-weight: 500;
  color: var(--text-muted);
}

.item--assistant .item__role {
  border-color: var(--brand-400);
  background: var(--brand-100);
  color: var(--brand-700);
}

.item__time {
  margin-left: auto;
}

.item__body {
  margin-top: var(--sp-2);
  font-size: 13px;
  line-height: 1.75;
  color: var(--text);
}

.item__text {
  white-space: pre-wrap;
  word-break: break-word;
}

.refs {
  margin-top: var(--sp-2);
}

.refs__toggle {
  padding: 0;
  border: none;
  background: none;
  font-size: 12px;
  color: var(--brand-700);
  cursor: pointer;
}

.refs__toggle:hover {
  text-decoration: underline;
}

.refs__list {
  list-style: none;
  margin: var(--sp-2) 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.ref {
  padding: var(--sp-2) var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
}

.ref__head {
  display: flex;
  align-items: baseline;
  gap: var(--sp-2);
  font-size: 12px;
}

.ref__index {
  color: var(--brand-700);
  font-weight: 600;
}

.ref__doc {
  font-weight: 550;
}

.ref__page {
  margin-left: auto;
  color: var(--text-faint);
}

.ref__path {
  margin-top: 2px;
  font-size: 11px;
  color: var(--text-muted);
}

.ref__quote {
  margin-top: var(--sp-1);
  font-size: 12px;
  line-height: 1.7;
  color: var(--text-muted);
  border-left: 2px solid var(--border);
  padding-left: var(--sp-2);
}

.state {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sp-3);
  padding: var(--sp-5);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
  font-size: 13px;
  color: var(--text-muted);
}

.state--error {
  color: var(--danger-600);
}
</style>
