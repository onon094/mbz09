<script setup>
import { computed, ref } from 'vue'

import { formatDuration } from '@/utils/datetime'

/**
 * 知识点（视频）连续区间选择。
 *
 * 规则来自需求 §7.1.5 / §8.1：
 * - 未选中时点击 → 只选该项；
 * - 点击区间外侧 → 扩展到该项；
 * - 点击区间端点 → 缩短该端；只剩一项时清空；
 * - 点击区间内部 → 不拆分区间，给出文字提示。
 *
 * 注意：selectedVideoIds 必须按视频顺序保存，不能按点击顺序，否则区间判断会错。
 */
const props = defineProps({
  videos: { type: Array, default: () => [] },
  modelValue: { type: Array, default: () => [] },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue'])

const hint = ref('')

const selectedIds = computed(() => props.modelValue)

function indexOfSelected() {
  return selectedIds.value
    .map((videoId) => props.videos.findIndex((video) => video.video_id === videoId))
    .filter((index) => index >= 0)
    .sort((left, right) => left - right)
}

function isSelected(videoId) {
  return selectedIds.value.includes(videoId)
}

function selectAt(index) {
  if (props.disabled) return
  const count = props.videos.length
  if (!count || index < 0 || index >= count) return

  const indexes = indexOfSelected()
  hint.value = ''

  // 1) 没有任何选择：只选当前项
  if (!indexes.length) {
    emit('update:modelValue', [props.videos[index].video_id])
    return
  }

  const minIndex = indexes[0]
  const maxIndex = indexes[indexes.length - 1]

  // 2) 单选状态下再次点击同一项：取消选择
  if (minIndex === maxIndex && index === minIndex) {
    emit('update:modelValue', [])
    return
  }

  let nextMin = minIndex
  let nextMax = maxIndex

  if (index < minIndex) nextMin = index
  else if (index > maxIndex) nextMax = index
  else if (index === minIndex) nextMin = minIndex + 1
  else if (index === maxIndex) nextMax = maxIndex - 1
  else {
    hint.value = '知识点需要连续选择；点击区间两端可缩短，点击区间外侧可扩展。'
    return
  }

  emit(
    'update:modelValue',
    props.videos.slice(nextMin, nextMax + 1).map((video) => video.video_id),
  )
}
</script>

<template>
  <div class="kps">
    <div class="kps__list">
      <button
        v-for="(video, index) in videos"
        :key="video.video_id"
        type="button"
        class="kp"
        :class="{ 'is-on': isSelected(video.video_id), 'is-disabled': disabled }"
        :aria-pressed="isSelected(video.video_id)"
        :disabled="disabled"
        @click="selectAt(index)"
      >
        <span class="kp__index">{{ index + 1 }}</span>
        <span class="kp__title">{{ video.title || '未命名知识点' }}</span>
        <span class="kp__time">{{ formatDuration(video.duration_seconds) }}</span>
      </button>
    </div>

    <p v-if="hint" class="kps__hint" role="status">{{ hint }}</p>
  </div>
</template>

<style scoped>
.kps__list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: var(--sp-2);
}

.kp {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding: var(--sp-2) var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  text-align: left;
  cursor: pointer;
  min-width: 0;
}

.kp:hover:not(:disabled) {
  border-color: var(--brand-500);
}

.kp.is-on {
  border-color: var(--brand-600);
  background: var(--brand-50);
}

.kp.is-disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

.kp__index {
  flex: 0 0 20px;
  height: 20px;
  border-radius: 6px;
  background: var(--surface-3);
  color: var(--text-muted);
  font-size: 11px;
  display: grid;
  place-items: center;
}

.kp.is-on .kp__index {
  background: var(--brand-600);
  color: #fff;
}

.kp__title {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kp__time {
  flex: 0 0 auto;
  font-size: 11px;
  color: var(--text-faint);
}

.kps__hint {
  margin-top: var(--sp-2);
  font-size: 12px;
  color: var(--warning-600);
}
</style>
