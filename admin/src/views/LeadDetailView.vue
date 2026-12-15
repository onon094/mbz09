<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { leadApi } from '@/api'
import { PERM } from '@/config/permissions'
import { useAuthStore } from '@/stores'
import { cleanParams, errorMessage, formatTime } from '@/utils/format'

const STATUS_OPTIONS = [
  { value: 'new', label: '新线索' },
  { value: 'contacted', label: '已联系' },
  { value: 'converted', label: '已转化' },
  { value: 'closed', label: '已关闭' },
]

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const loading = ref(false)
const submitting = ref(false)
const detail = ref(null)
const dialogVisible = ref(false)
const form = reactive({
  content: '',
  status: '',
})

const canFollow = computed(() => auth.hasPerm(PERM.leadFollow))
const history = computed(() => detail.value?.follow_up_history || [])

function statusLabel(status) {
  return STATUS_OPTIONS.find((item) => item.value === status)?.label || status || '—'
}

async function loadDetail(id) {
  if (!id) return
  loading.value = true
  try {
    detail.value = await leadApi.detail(id)
  } catch (err) {
    detail.value = null
    ElMessage.error(errorMessage(err, '加载失败'))
  } finally {
    loading.value = false
  }
}

watch(
  () => route.params.leadId,
  (id) => {
    dialogVisible.value = false
    detail.value = null
    loadDetail(id)
  },
  { immediate: true },
)

function openFollowDialog() {
  form.content = ''
  form.status = ''
  dialogVisible.value = true
}

async function submitFollowUp() {
  if (submitting.value) return
  const content = form.content.trim()
  if (!content) {
    ElMessage.warning('请填写跟进内容')
    return
  }
  if (content.length > 500) {
    ElMessage.warning('跟进内容不能超过 500 字')
    return
  }
  submitting.value = true
  try {
    await leadApi.addFollowUp(
      route.params.leadId,
      cleanParams({ content, status: form.status }),
    )
    ElMessage.success('跟进已记录')
    dialogVisible.value = false
    await loadDetail(route.params.leadId)
  } catch (err) {
    ElMessage.error(errorMessage(err, '提交失败'))
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div v-loading="loading" class="page">
    <div class="card">
      <div class="toolbar">
        <el-button @click="router.back()">
          <el-icon><ArrowLeft /></el-icon>
          返回
        </el-button>
        <div class="spacer" />
        <el-button v-if="canFollow" type="primary" @click="openFollowDialog">
          <el-icon><Plus /></el-icon>
          添加跟进
        </el-button>
      </div>
    </div>

    <template v-if="detail">
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">线索信息</h3>
        </div>
        <el-descriptions :column="3" border>
          <el-descriptions-item label="姓名">{{ detail.name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="电话（脱敏）">
            {{ detail.phone_masked || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="联系方式">{{ detail.contact || '—' }}</el-descriptions-item>
          <el-descriptions-item label="状态">{{ statusLabel(detail.status) }}</el-descriptions-item>
          <el-descriptions-item label="来源">{{ detail.source || '—' }}</el-descriptions-item>
          <el-descriptions-item label="VIP">
            {{ detail.vip_registered ? '已开通' : '未开通' }}
          </el-descriptions-item>
          <el-descriptions-item label="课程 ID">{{ detail.course_id || '—' }}</el-descriptions-item>
          <el-descriptions-item label="负责销售">
            {{ detail.sales_user_id || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="关联会话">
            {{ detail.conversation_id || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="最近跟进">
            {{ formatTime(detail.last_follow_up_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="创建时间">
            {{ formatTime(detail.created_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="更新时间">
            {{ formatTime(detail.updated_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="备注" :span="3">{{ detail.remark || '—' }}</el-descriptions-item>
        </el-descriptions>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">跟进历史（共 {{ history.length }} 条）</h3>
        </div>
        <el-timeline v-if="history.length">
          <el-timeline-item
            v-for="item in history"
            :key="item.follow_up_id"
            :timestamp="formatTime(item.created_at)"
            placement="top"
          >
            <div class="follow-content">{{ item.content }}</div>
            <div class="hint">操作人：{{ item.sales_user_id || '—' }}</div>
          </el-timeline-item>
        </el-timeline>
        <div v-else class="empty-state">暂无跟进记录</div>
      </div>
    </template>

    <div v-else-if="!loading" class="card">
      <div class="empty-state">未找到线索</div>
    </div>

    <el-dialog
      v-if="canFollow"
      v-model="dialogVisible"
      title="添加跟进"
      width="520px"
      :close-on-click-modal="false"
    >
      <el-form label-width="80px">
        <el-form-item label="跟进内容" required>
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="4"
            maxlength="500"
            show-word-limit
            placeholder="例如：已电话沟通，意向较强"
          />
        </el-form-item>
        <el-form-item label="更新状态">
          <el-select
            v-model="form.status"
            class="status-select"
            placeholder="不修改"
            clearable
          >
            <el-option
              v-for="item in STATUS_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitFollowUp">
          提交
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.follow-content {
  color: var(--text-2);
  line-height: 1.7;
  white-space: pre-wrap;
}

.status-select {
  width: 100%;
}
</style>
