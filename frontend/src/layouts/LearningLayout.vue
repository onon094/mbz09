<script setup>
import { ref } from 'vue'
import { RouterLink } from 'vue-router'

/**
 * 视频学习三栏布局：左目录 / 中播放与知识点 / 右助教。
 * 移动端改为面板切换，避免三栏挤压。
 */
const PANELS = [
  { key: 'left', label: '目录' },
  { key: 'main', label: '学习' },
  { key: 'right', label: '助教' },
]

const panel = ref('main')
</script>

<template>
  <div class="learning">
    <header class="bar">
      <RouterLink to="/learning" class="bar__back">← 我的课程</RouterLink>
      <span class="bar__title">视频学习</span>
      <span class="bar__hint">阶段 4 接入播放、进度与助教</span>
    </header>

    <div class="tabs" role="tablist" aria-label="学习面板">
      <button
        v-for="item in PANELS"
        :key="item.key"
        type="button"
        role="tab"
        class="tabs__btn"
        :class="{ 'is-active': panel === item.key }"
        :aria-selected="panel === item.key"
        @click="panel = item.key"
      >
        {{ item.label }}
      </button>
    </div>

    <div class="cols">
      <aside class="col col--left" :class="{ 'is-mobile-hidden': panel !== 'left' }">
        <slot name="left">
          <div class="stub">
            <p class="stub__title">章节目录</p>
            <p class="stub__desc">章节与视频列表在阶段 4 由课程接口提供。</p>
          </div>
        </slot>
      </aside>

      <section class="col col--main" :class="{ 'is-mobile-hidden': panel !== 'main' }">
        <slot />
      </section>

      <aside class="col col--right" :class="{ 'is-mobile-hidden': panel !== 'right' }">
        <slot name="right">
          <div class="stub">
            <p class="stub__title">智能助教</p>
            <p class="stub__desc">当前课程助教与引用溯源在阶段 4 接入。</p>
          </div>
        </slot>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.learning {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: var(--bg);
}

.bar {
  height: 56px;
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  padding: 0 var(--sp-5);
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  position: sticky;
  top: 0;
  z-index: 20;
}

.bar__back {
  font-size: 13px;
  color: var(--text-muted);
}

.bar__back:hover {
  color: var(--brand-600);
}

.bar__title {
  font-size: 15px;
  font-weight: 600;
}

.bar__hint {
  margin-left: auto;
  font-size: 12px;
  color: var(--text-faint);
}

.cols {
  flex: 1;
  display: grid;
  grid-template-columns: 264px minmax(0, 1fr) 340px;
  gap: var(--sp-4);
  padding: var(--sp-4) var(--sp-5) var(--sp-6);
  align-items: start;
}

.col {
  min-width: 0;
}

.col--left,
.col--right {
  position: sticky;
  top: calc(56px + var(--sp-4));
  max-height: calc(100vh - 56px - var(--sp-6));
  overflow-y: auto;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: var(--sp-4);
}

.stub__title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
}

.stub__desc {
  margin-top: var(--sp-1);
  font-size: 12px;
  color: var(--text-faint);
  line-height: 1.6;
}

.tabs {
  display: none;
  gap: var(--sp-1);
  padding: var(--sp-2) var(--sp-4) 0;
  background: var(--surface);
  border-bottom: 1px solid var(--border);
}

.tabs__btn {
  flex: 1;
  height: 34px;
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  font-size: 13px;
  color: var(--text-muted);
  cursor: pointer;
}

.tabs__btn.is-active {
  color: var(--brand-700);
  border-bottom-color: var(--brand-600);
  font-weight: 500;
}

@media (max-width: 1200px) {
  .cols {
    grid-template-columns: 232px minmax(0, 1fr);
  }
  .col--right {
    display: none;
  }
}

@media (max-width: 900px) {
  .tabs {
    display: flex;
  }
  .cols {
    display: block;
    padding: var(--sp-4);
  }
  .col {
    position: static;
    max-height: none;
    margin-bottom: var(--sp-4);
  }
  .col--right {
    display: block;
  }
  .is-mobile-hidden {
    display: none;
  }
  .bar {
    padding: 0 var(--sp-4);
  }
  .bar__hint {
    display: none;
  }
}
</style>
