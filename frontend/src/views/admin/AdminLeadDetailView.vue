<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { adminApi, LEAD_STATUS_LABELS } from '@/api/admin'
import { PERMISSION } from '@/config/roles'
import { usePermissionsStore } from '@/stores'
import { formatDateTime, formatRelativeDay } from '@/utils/datetime'

/**
 * 线索详情 + 意向跟进。
 *
 * 跟进历史只追加、不覆盖：提交成功后重新拉一次详情，
 * 用后端的完整历史刷新列表，而不是本地 push 一条（本地 push 会与
 * 后端「同一事务内同步最后跟进信息」的口径产生偏差）。
 */
const route = useRoute()
const permissions = usePermissionsStore()

const lead = ref(null)
const loading = ref(true)
const error = ref('')

const content = ref('')
const nextStatus = ref('')
const submitting = ref(false)
const submitError = ref('')
const submittedAt = ref('')

const leadId = computed(() => String(route.params.leadId || ''))
const canFollow = computed(() => permissions.can(PERMISSION.LEAD_WRITE))

const STATUS_OPTIONS = [
  { value: 'new', label: LEAD_STATUS_LABELS.new },
  { value: 'contacted', label: LEAD_STATUS_LABELS.contacted },
  { value: 'qualified', label: LEAD_STATUS_LABELS.qualified },
  { value: 'closed', label: LEAD_STATUS_LABELS.closed },
]

/** 历史按时间倒序，最新一条在最上面；同时间按原顺序稳定排列。 */
const history = computed(() => {
  const list = Array.isArray(lead.value?.follow_up_history) ? [...lead.value.follow_up_history] : []
  return list
    .map((item, index) => ({ ...item, __index: index }))
    .sort((left, right) => {
      const diff = String(right.created_at || '').localeCompare(String(left.created_at || ''))
      return diff !== 0 ? diff : right.__index - left.__index
    })
})

onMounted(load)

watch(leadId, load)

async function load() {
  loading.value = true
  error.value = ''
  submittedAt.value = ''

  try {
    lead.value = await adminApi.getLead(leadId.value)
    nextStatus.value = lead.value.status || ''
  } catch (err) {
    lead.value = null
    error.value = err?.message || '线索加载失败'
  } finally {
    loading.value = false
  }
}

async function submit() {
  submitError.value = ''
  submittedAt.value = ''

  if (!content.value.trim()) {
    submitError.value = '跟进内容不能为空'
    return
  }

  submitting.value = true
  try {
    await adminApi.addFollowUp(leadId.value, {
      content: content.value.trim(),
      // 未选择时显式不传，交给后端保持原状态。
      status: nextStatus.value || undefined,
    })
    content.value = ''
    // load() 会重置 submittedAt，因此刷新之后再置位，保证提示不被清掉。
    await load()
    submittedAt.value = new Date().toISOString()
  } catch (err) {
    submitError.value = err?.message || '跟进提交失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}

function statusLabel(value) {
  return LEAD_STATUS_LABELS[value] || value || '未知'
}

function conversationLink() {
  return lead.value?.conversation_id
    ? `/admin/conversations/${lead.value.conversation_id}`
    : ''
}
</script>

<template>
  <section class="page lead">
    <header class="head">
      <div>
        <RouterLink class="back" to="/admin/leads">← 返回线索列表</RouterLink>
        <h1 class="head__title">{{ lead?.name || '线索详情' }}</h1>
        <p v-if="lead" class="head__desc">
          {{ lead.phone_masked || '无联系方式' }} ·
          <span class="tag">{{ statusLabel(lead.status) }}</span>
          · 创建于 {{ formatDateTime(lead.created_at) || '—' }}
        </p>
      </div>
      <RouterLink v-if="conversationLink()" class="btn btn--ghost" :to="conversationLink()">
        查看来源会话
      </RouterLink>
    </header>

    <p v-if="loading" class="state">正在加载线索…</p>

    <div v-else-if="error" class="state state--error" role="alert">
      <p>{{ error }}</p>
      <button type="button" class="btn" @click="load">重试</button>
    </div>

    <template v-else-if="lead">
      <section class="panel">
        <header class="panel__head">
          <h2 class="panel__title">跟进记录</h2>
          <span class="panel__hint">共 {{ history.length }} 条，历史不会覆盖</span>
        </header>

        <p v-if="!history.length" class="state state--inline">
          还没有跟进记录，第一次联系后请在这里记录结果。
        </p>

        <ol v-else class="timeline">
          <li v-for="item in history" :key="item.follow_up_id || item.__index" class="timeline__item">
            <span class="timeline__dot" aria-hidden="true" />
            <div class="timeline__body">
              <p class="timeline__meta">
                {{ formatDateTime(item.created_at) || '—' }}
                <span v-if="item.sales_user_id" class="timeline__who">· {{ item.sales_user_id }}</span>
              </p>
              <p class="timeline__content">{{ item.content }}</p>
            </div>
          </li>
        </ol>
      </section>

      <section v-if="canFollow" class="panel">
        <header class="panel__head">
          <h2 class="panel__title">新增跟进</h2>
        </header>

        <form class="form" @submit.prevent="submit">
          <label class="field">
            <span class="field__label">跟进内容</span>
            <textarea
              v-model="content"
              class="field__input field__input--area"
              rows="3"
              maxlength="500"
              placeholder="例如：已电话沟通，学员希望了解课程周期"
            />
            <span class="field__hint">{{ content.length }}/500</span>
          </label>

          <label class="field field--inline">
            <span class="field__label">更新状态为</span>
            <select v-model="nextStatus" class="field__input">
              <option v-for="item in STATUS_OPTIONS" :key="item.value" :value="item.value">
                {{ item.label }}
              </option>
            </select>
          </label>

          <p v-if="submitError" class="alert" role="alert">{{ submitError }}</p>
          <p v-else-if="submittedAt" class="ok" role="status">已记录本次跟进。</p>

          <div class="form__foot">
            <button type="submit" class="btn btn--primary" :disabled="submitting">
              {{ submitting ? '提交中…' : '提交跟进' }}
            </button>
          </div>
        </form>
      </section>

      <p v-else class="state state--inline">
        当前账号没有跟进权限（需要 admin:lead:follow），仅可查看。
      </p>

      <p v-if="lead.last_follow_up_at" class="foot">
        最后跟进：{{ formatRelativeDay(lead.last_follow_up_at) }}
      </p>
    </template>
  </section>
</template>

<style scoped>
.lead {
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
}

.head__desc {
  margin-top: 2px;
  font-size: 13px;
  color: var(--text-muted);
}

.tag {
  color: var(--brand-700);
}

.panel {
  padding: var(--sp-4);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.panel__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--sp-2);
  margin-bottom: var(--sp-3);
}

.panel__title {
  font-size: 15px;
  font-weight: 650;
}

.panel__hint {
  font-size: 11px;
  color: var(--text-faint);
}

.timeline {
  list-style: none;
  margin: 0;
  padding: 0 0 0 var(--sp-2);
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
}

.timeline__item {
  position: relative;
  padding-left: var(--sp-3);
  border-left: 1px solid var(--border);
}

.timeline__dot {
  position: absolute;
  left: -4px;
  top: 6px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--brand-600);
}

.timeline__meta {
  font-size: 11px;
  color: var(--text-faint);
}

.timeline__who {
  color: var(--text-muted);
}

.timeline__content {
  margin-top: 2px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--text);
  white-space: pre-wrap;
  word-break: break-word;
}

.form {
  display: flex;
  flex-direction: column;
  gap: var(--sp-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field--inline {
  flex-direction: row;
  align-items: center;
  gap: var(--sp-3);
}

.field__label {
  font-size: 12px;
  color: var(--text-muted);
}

.field__input {
  width: 100%;
  padding: 8px var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  font-size: 13px;
  font-family: inherit;
  color: var(--text);
}

.field__input:focus {
  outline: 2px solid var(--brand-200, var(--brand-100));
  outline-offset: 1px;
  border-color: var(--brand-400);
}

.field__input--area {
  resize: vertical;
  min-height: 76px;
  line-height: 1.7;
}

.field--inline .field__input {
  width: auto;
  min-width: 140px;
}

.field__hint {
  align-self: flex-end;
  font-size: 11px;
  color: var(--text-faint);
}

.form__foot {
  display: flex;
  justify-content: flex-end;
}

.alert {
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--danger-100);
  color: var(--danger-600);
  font-size: 12px;
}

.ok {
  padding: var(--sp-2) var(--sp-3);
  border-radius: var(--radius-sm);
  background: var(--success-100, var(--brand-100));
  color: var(--success-600, var(--brand-700));
  font-size: 12px;
}

.state {
  padding: var(--sp-5);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
  font-size: 13px;
  color: var(--text-muted);
}

.state--inline {
  padding: var(--sp-4);
}

.state--error {
  color: var(--danger-600);
}

.foot {
  font-size: 12px;
  color: var(--text-faint);
}
</style>
