<script setup>
import { computed, ref } from 'vue'

import { buildCoverUrl } from '@/utils/cover'

/**
 * 课程选择卡（练习 / 考试入口共用）。
 * 只有一门课也展示卡片；选中项主色边框 + 右上角 ✓。
 * 封面沿用课程卡片的代理地址，加载失败回退到主题渐变。
 */
const props = defineProps({
  courses: { type: Array, default: () => [] },
  modelValue: { type: String, default: '' },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue'])

const failed = ref({})

const current = computed(() => String(props.modelValue || ''))

function coverOf(course) {
  if (failed.value[course.id]) return ''
  return buildCoverUrl(course.cover, { width: 480 })
}

function markFailed(course) {
  failed.value = { ...failed.value, [course.id]: true }
}

function select(course) {
  if (props.disabled) return
  emit('update:modelValue', course.id)
}

function onKeydown(event, course) {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    select(course)
  }
}
</script>

<template>
  <div class="picker" role="radiogroup" aria-label="选择课程">
    <button
      v-for="course in courses"
      :key="course.id"
      type="button"
      role="radio"
      :aria-checked="course.id === current"
      class="card"
      :class="{ 'is-active': course.id === current, 'is-disabled': disabled }"
      :disabled="disabled"
      @click="select(course)"
      @keydown="onKeydown($event, course)"
    >
      <span class="card__cover" :data-theme="course.theme || 'indigo'">
        <img
          v-if="coverOf(course)"
          :src="coverOf(course)"
          :alt="`${course.title} 封面`"
          loading="lazy"
          referrerpolicy="no-referrer"
          @error="markFailed(course)"
        />
        <span v-else class="card__mark" aria-hidden="true">{{ course.title.slice(0, 1) }}</span>
      </span>
      <span class="card__body">
        <span class="card__title">{{ course.title }}</span>
        <span v-if="course.lessonCount" class="card__meta">{{ course.lessonCount }} 讲</span>
      </span>
      <span v-if="course.id === current" class="card__check" aria-hidden="true">✓</span>
    </button>
  </div>
</template>

<style scoped>
.picker {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: var(--sp-3);
}

.card {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 0;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
  overflow: hidden;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease;
}

.card:hover:not(:disabled) {
  border-color: var(--brand-500);
  box-shadow: var(--shadow-sm);
}

.card.is-active {
  border-color: var(--brand-600);
  box-shadow: 0 0 0 2px var(--brand-100);
}

.card.is-disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

.card__cover {
  display: grid;
  place-items: center;
  aspect-ratio: 16 / 9;
  background: linear-gradient(135deg, var(--brand-500), var(--teal-500));
  overflow: hidden;
}

.card__cover[data-theme='sky'] {
  background: linear-gradient(135deg, #38bdf8, #6366f1);
}

.card__cover[data-theme='teal'] {
  background: linear-gradient(135deg, #14b8a6, #0ea5e9);
}

.card__cover[data-theme='amber'] {
  background: linear-gradient(135deg, #f59e0b, #f43f5e);
}

.card__cover[data-theme='rose'] {
  background: linear-gradient(135deg, #f43f5e, #8b5cf6);
}

.card__cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.card__mark {
  font-size: 26px;
  font-weight: 700;
  color: rgba(255, 255, 255, 0.92);
}

.card__body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--sp-2) var(--sp-3) var(--sp-3);
  min-width: 0;
}

.card__title {
  font-size: 13px;
  font-weight: 550;
  line-height: 1.45;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.card__meta {
  font-size: 11px;
  color: var(--text-faint);
}

.card__check {
  position: absolute;
  top: var(--sp-2);
  right: var(--sp-2);
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--brand-600);
  color: #fff;
  font-size: 12px;
  display: grid;
  place-items: center;
}
</style>
