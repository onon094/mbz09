<script setup>
import { computed } from 'vue'

const props = defineProps({
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 20 },
  total: { type: Number, default: 0 },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['update:page'])

const pageCount = computed(() => {
  const size = props.pageSize > 0 ? props.pageSize : 20
  return Math.max(1, Math.ceil(props.total / size))
})

const current = computed(() => Math.min(Math.max(1, props.page), pageCount.value))

/** 页码窗口：始终显示首尾，中间最多 5 个，超长用省略号。 */
const pages = computed(() => {
  const count = pageCount.value
  const cur = current.value
  if (count <= 7) return Array.from({ length: count }, (_, i) => i + 1)

  const set = new Set([1, count, cur, cur - 1, cur + 1])
  const list = [...set].filter((n) => n >= 1 && n <= count).sort((a, b) => a - b)

  const result = []
  list.forEach((n, index) => {
    if (index > 0 && n - list[index - 1] > 1) result.push('…')
    result.push(n)
  })
  return result
})

function go(target) {
  const next = Math.min(Math.max(1, target), pageCount.value)
  if (next === current.value || props.disabled) return
  emit('update:page', next)
}
</script>

<template>
  <nav v-if="total > 0" class="pager" aria-label="分页">
    <button type="button" class="pager__btn" :disabled="disabled || current <= 1" @click="go(current - 1)">
      上一页
    </button>

    <ul class="pager__list">
      <li v-for="(item, index) in pages" :key="`${item}-${index}`">
        <span v-if="item === '…'" class="pager__gap" aria-hidden="true">…</span>
        <button
          v-else
          type="button"
          class="pager__btn pager__btn--num"
          :class="{ 'is-active': item === current }"
          :aria-current="item === current ? 'page' : undefined"
          :disabled="disabled"
          @click="go(item)"
        >
          {{ item }}
        </button>
      </li>
    </ul>

    <button
      type="button"
      class="pager__btn"
      :disabled="disabled || current >= pageCount"
      @click="go(current + 1)"
    >
      下一页
    </button>

    <span class="pager__meta">共 {{ total }} 条 · 第 {{ current }} / {{ pageCount }} 页</span>
  </nav>
</template>

<style scoped>
.pager {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  flex-wrap: wrap;
  padding: var(--sp-3) 0;
}

.pager__list {
  display: flex;
  align-items: center;
  gap: var(--sp-1);
  list-style: none;
  margin: 0;
  padding: 0;
}

.pager__btn {
  height: 32px;
  min-width: 32px;
  padding: 0 var(--sp-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--text-muted);
  font-size: 13px;
  cursor: pointer;
}

.pager__btn:hover:not(:disabled) {
  border-color: var(--brand-500);
  color: var(--brand-600);
}

.pager__btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.pager__btn--num {
  padding: 0 var(--sp-2);
}

.pager__btn.is-active {
  border-color: var(--brand-600);
  background: var(--brand-600);
  color: #fff;
}

.pager__gap {
  padding: 0 var(--sp-1);
  color: var(--text-faint);
}

.pager__meta {
  font-size: 12px;
  color: var(--text-faint);
  margin-left: auto;
}
</style>
