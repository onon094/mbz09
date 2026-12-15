<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { configApi } from '@/api'
import { PERM } from '@/config/permissions'
import { useAuthStore } from '@/stores'
import { errorMessage } from '@/utils/format'

const auth = useAuthStore()
const canWrite = computed(() => auth.hasPerm(PERM.configWrite))

const loading = ref(false)
const saving = ref(false)
const editing = ref(false)
const loadError = ref('')
const config = ref({ editable: [], readonly: [], override_file: '' })
// 编辑态表单：key 为配置项 key，保存时整体提交全部可编辑项
const formValues = reactive({})

const editableItems = computed(() => config.value?.editable || [])
const readonlyItems = computed(() => config.value?.readonly || [])

onMounted(load)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const result = await configApi.get()
    config.value = {
      editable: result?.editable || [],
      readonly: result?.readonly || [],
      override_file: result?.override_file || '',
    }
    resetForm()
  } catch (error) {
    loadError.value = errorMessage(error, '加载运行配置失败')
    ElMessage.error(errorMessage(error, '加载运行配置失败'))
  } finally {
    loading.value = false
  }
}

/** 用当前配置回填表单；重新加载或取消编辑后调用。 */
function resetForm() {
  Object.keys(formValues).forEach((key) => delete formValues[key])
  editableItems.value.forEach((item) => {
    formValues[item.key] = item.value ?? null
  })
}

function startEdit() {
  resetForm()
  editing.value = true
}

function cancelEdit() {
  editing.value = false
  resetForm()
}

async function save() {
  // 后端只接受整数：前端先校验，并提交全部 editable 项
  const values = {}
  for (const item of editableItems.value) {
    const raw = formValues[item.key]
    const number = Number(raw)
    if (raw === null || raw === undefined || raw === '' || !Number.isInteger(number)) {
      ElMessage.warning(`「${item.label}」需要填写整数`)
      return
    }
    values[item.key] = number
  }
  if (!Object.keys(values).length) {
    ElMessage.warning('没有可保存的运行参数')
    return
  }

  saving.value = true
  try {
    await configApi.update(values)
    ElMessage.success('运行参数已保存')
    editing.value = false
    await load()
  } catch (error) {
    ElMessage.error(errorMessage(error, '保存运行参数失败'))
  } finally {
    saving.value = false
  }
}

function readonlyValue(value) {
  return value === null || value === undefined || value === '' ? '（未配置）' : value
}

function envKey(key) {
  return key ? key.toUpperCase() : '—'
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h2>系统配置</h2>
        <p>
          可修改项保存后写入覆盖文件
          <span class="mono">{{ config.override_file || '—' }}</span>
          并立即生效；模型 / 向量库等公共配置来自环境变量，需修改 .env 并重启后端。
        </p>
      </div>
      <div v-if="canWrite" class="toolbar">
        <template v-if="editing">
          <el-button :disabled="saving" @click="cancelEdit">取消</el-button>
          <el-button type="primary" :loading="saving" @click="save">保存</el-button>
        </template>
        <el-button
          v-else
          type="primary"
          :disabled="loading || !editableItems.length"
          @click="startEdit"
        >
          修改运行参数
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      :closable="false"
      show-icon
    />

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">可修改的运行参数</h3>
          <p class="card-subtitle">仅影响后台自身；保存后写入覆盖文件并立即生效</p>
        </div>
      </div>
      <el-table v-loading="loading" :data="editableItems" empty-text="暂无可修改的运行参数">
        <el-table-column label="参数" min-width="220">
          <template #default="{ row }">
            <div>{{ row.label }}</div>
            <div class="muted small mono">{{ row.key }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="说明" min-width="260" />
        <el-table-column prop="unit" label="单位" width="90" />
        <el-table-column label="当前值" width="200">
          <template #default="{ row }">
            <el-input-number
              v-if="editing"
              v-model="formValues[row.key]"
              class="value-input"
              size="small"
              :precision="0"
              :step="1"
              step-strictly
              controls-position="right"
            />
            <span v-else>{{ row.value ?? '（未配置）' }}</span>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">公共配置（只读）</h3>
          <p class="card-subtitle">来源：环境变量 / .env，需修改 .env 并重启后端</p>
        </div>
      </div>
      <el-table v-loading="loading" :data="readonlyItems" empty-text="暂无只读配置">
        <el-table-column prop="label" label="配置项" min-width="220" />
        <el-table-column label="当前值" min-width="220">
          <template #default="{ row }">
            <span class="mono">{{ readonlyValue(row.value) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="环境变量" width="220">
          <template #default="{ row }">
            <span class="mono">{{ envKey(row.key) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="说明" min-width="240" />
      </el-table>
    </div>
  </div>
</template>

<style scoped>
.value-input {
  width: 170px;
}
</style>
