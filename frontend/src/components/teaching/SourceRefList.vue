<script setup>
/**
 * 参考课件出处卡片列表。
 *
 * 展示 document_title、章节路径 heading_path.join(' > ')、页码（page_number > 0 才显示）
 * 与原文引用 quote；点击整卡或「查看原文」触发同一个跳转逻辑。
 */
defineProps({
  refs: { type: Array, default: () => [] },
})

const emit = defineEmits(['open'])
</script>

<template>
  <div v-if="refs.length" class="refs">
    <p class="refs__title">参考课件出处</p>
    <ul class="refs__list">
      <li v-for="ref in refs" :key="`${ref.document_id}-${ref.ref_index}`" class="ref">
        <button type="button" class="ref__btn" @click="emit('open', ref)">
          <span class="ref__head">
            <span class="ref__index">[{{ ref.ref_index }}]</span>
            <span class="ref__doc">{{ ref.document_title || '未命名课件' }}</span>
            <span v-if="ref.page_number > 0" class="ref__page">P.{{ ref.page_number }}</span>
          </span>
          <span v-if="ref.heading_path.length" class="ref__path">
            {{ ref.heading_path.join(' > ') }}
          </span>
          <span v-if="ref.quote" class="ref__quote">{{ ref.quote }}</span>
        </button>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.refs {
  margin-top: var(--sp-2);
  padding: var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface-2);
}

.refs__title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
  margin-bottom: var(--sp-2);
}

.refs__list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
}

.ref__btn {
  display: flex;
  flex-direction: column;
  gap: 3px;
  width: 100%;
  padding: var(--sp-2);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  text-align: left;
  cursor: pointer;
}

.ref__btn:hover {
  border-color: var(--brand-500);
}

.ref__head {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  font-size: 12px;
}

.ref__index {
  color: var(--brand-700);
  font-weight: 600;
}

.ref__doc {
  color: var(--text);
  font-weight: 550;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ref__page {
  margin-left: auto;
  color: var(--text-faint);
  font-size: 11px;
}

.ref__path {
  font-size: 11px;
  color: var(--text-muted);
}

.ref__quote {
  font-size: 12px;
  color: var(--text-muted);
  background: var(--surface-3);
  border-radius: 4px;
  padding: 4px 6px;
  line-height: 1.6;
}
</style>
