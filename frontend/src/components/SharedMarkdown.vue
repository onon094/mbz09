<script setup>
import { computed } from 'vue'
import { renderMarkdown } from '../utils/markdown'
import 'highlight.js/styles/github.css'
const props = defineProps({ content: { type: String, default: '' } })
const html = computed(() => renderMarkdown(props.content))
</script>

<template>
  <div class="shared-markdown" v-html="html" />
</template>

<style scoped>
.shared-markdown { overflow-wrap: anywhere; line-height: 1.7; }
.shared-markdown :deep(pre) { overflow: auto; padding: 1rem; background: #f6f8fa; }
.shared-markdown :deep(table) { border-collapse: collapse; }
.shared-markdown :deep(td), .shared-markdown :deep(th) { border: 1px solid #ddd; padding: .4rem; }
</style>
