<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { conversationApi } from '@/api'
import { errorMessage, formatTime, prettyJson } from '@/utils/format'

const route = useRoute()
const router = useRouter()

const loading = ref(false)
const detail = ref(null)

const messages = computed(() => {
  const list = detail.value?.messages || []
  return [...list].sort((a, b) => (a.sequence_no ?? 0) - (b.sequence_no ?? 0))
})

function roleLabel(role) {
  if (role === 'user') return '学员'
  if (role === 'assistant') return 'AI'
  return role || '—'
}

function sourceTagType(source) {
  if (source === 'sales') return 'warning'
  if (source === 'teaching') return 'success'
  return 'info'
}

function hasRefs(value) {
  if (Array.isArray(value)) return value.length > 0
  return Boolean(value)
}

function refsCount(value) {
  if (Array.isArray(value)) return value.length
  return value ? 1 : 0
}

async function loadDetail(id) {
  if (!id) return
  loading.value = true
  try {
    detail.value = await conversationApi.detail(id)
  } catch (err) {
    detail.value = null
    ElMessage.error(errorMessage(err, '加载失败'))
  } finally {
    loading.value = false
  }
}

watch(
  () => route.params.conversationId,
  (id) => {
    detail.value = null
    loadDetail(id)
  },
  { immediate: true },
)
</script>

<template>
  <div v-loading="loading" class="page">
    <div class="card">
      <div class="toolbar">
        <el-button @click="router.back()">
          <el-icon><ArrowLeft /></el-icon>
          返回
        </el-button>
        <template v-if="detail">
          <el-tag :type="sourceTagType(detail.source)" effect="plain">
            来源：{{ detail.source }}
          </el-tag>
          <span class="mono muted">{{ detail.conversation_id }}</span>
        </template>
      </div>
    </div>

    <div v-if="messages.length" class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">消息记录</h3>
          <p class="card-subtitle">共 {{ messages.length }} 条，按序号升序</p>
        </div>
      </div>
      <div v-for="item in messages" :key="item.message_id" class="message">
        <div class="message-head">
          <el-tag size="small" :type="item.role === 'user' ? 'info' : 'primary'">
            {{ roleLabel(item.role) }}
          </el-tag>
          <span class="mono muted">#{{ item.sequence_no }}</span>
          <span class="muted small">{{ formatTime(item.create_time) }}</span>
        </div>
        <div class="message-body">{{ item.message }}</div>
        <div v-if="item.course_id" class="hint">课程：{{ item.course_id }}</div>
        <details v-if="hasRefs(item.source_refs)" class="refs">
          <summary>溯源（{{ refsCount(item.source_refs) }} 条）</summary>
          <pre>{{ prettyJson(item.source_refs) }}</pre>
        </details>
      </div>
    </div>

    <div v-else-if="!loading" class="card">
      <div class="empty-state">{{ detail ? '该会话暂无消息' : '未找到会话' }}</div>
    </div>
  </div>
</template>

<style scoped>
.message {
  padding: 14px 0;
  border-bottom: 1px solid var(--border);
}

.message:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}

.message-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.message-body {
  color: var(--text-2);
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.refs {
  margin-top: 10px;
}

.refs summary {
  color: var(--muted);
  font-size: 12px;
  cursor: pointer;
}

.refs pre {
  margin: 8px 0 0;
  padding: 10px 12px;
  overflow: auto;
  color: var(--text-2);
  font-size: 12px;
  line-height: 1.6;
  background: var(--panel-2);
  border-radius: 8px;
}
</style>
