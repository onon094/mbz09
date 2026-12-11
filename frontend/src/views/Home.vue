<script setup>
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'

import CourseCard from '@/components/learning/CourseCard.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAppStore, useAuthStore, useLearningStore, useUiStore } from '@/stores'

const app = useAppStore()
const auth = useAuthStore()
const learning = useLearningStore()
const ui = useUiStore()

const primaryCta = computed(() => {
  if (!auth.isAuthenticated) return { to: '/login', label: '使用原平台账号登录' }
  return { to: '/learning', label: '进入我的课程' }
})

/** 继续学习：登录且有学习中课程时才展示，避免给游客看到空区块。 */
const resumeCourse = computed(() => (auth.isAuthenticated ? learning.continueCourse : null))

/**
 * 四个智能服务入口。
 * action=chat 的走悬浮窗，其余走路由；状态标签如实标注当前阶段。
 */
const agents = [
  {
    key: 'sales',
    title: '智能客服',
    desc: '课程咨询、功能引导与常见问题应答。全站右下角随时唤起，不需要跳转页面。',
    icon: 'M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v7a2.5 2.5 0 0 1-2.5 2.5H9l-4 3v-3H6.5A2.5 2.5 0 0 1 4 13.5v-7Z',
    action: 'chat',
    tag: '现在可用',
    tone: 'live',
  },
  {
    key: 'teaching',
    title: '智能助教',
    desc: '在视频学习页就当前课程课件作答，回答带引用溯源，不脱离课件凭空生成。',
    icon: 'M4 5.5A1.5 1.5 0 0 1 5.5 4H11v16H5.5A1.5 1.5 0 0 1 4 18.5v-13ZM13 4h5.5A1.5 1.5 0 0 1 20 5.5v13a1.5 1.5 0 0 1-1.5 1.5H13V4Z',
    to: '/learning',
    tag: '随课程进入',
    tone: 'next',
  },
  {
    key: 'practice',
    title: 'AI 练习与批改',
    desc: '按课程与已学知识点出题，支持四类题型作答、提交判分与逐题反馈。',
    icon: 'M4 19.5 8 18l9-9a2.1 2.1 0 0 0-3-3l-9 9-.5 4.5ZM14.5 6.5l3 3',
    to: '/practice',
    tag: '阶段 5 接入',
    tone: 'next',
  },
  {
    key: 'analytics',
    title: '学情分析',
    desc: '掌握度画像、章节趋势与薄弱章节建议。没有数据时明确显示空态，不造趋势。',
    icon: 'M4 20V11M10 20V5M16 20v-6M4 20h16',
    to: '/analytics',
    tag: '阶段 6 接入',
    tone: 'next',
  },
]

const facts = [
  { value: '1', label: '个账号，与老师平台一致' },
  { value: '4', label: '个智能服务入口' },
  { value: '0', label: '本地注册与支付流程' },
]

const bounds = [
  {
    label: '本平台负责',
    tone: 'own',
    items: ['智能客服会话与客户线索', '课程助教问答与引用溯源', 'AI 出题、作答、判分与反馈', '学情计算与薄弱章节建议'],
  },
  {
    label: '留在老师平台',
    tone: 'external',
    items: ['账号与密码管理', '课程、章节与视频', '订单、支付与课程权益', '学习进度主数据'],
  },
]

function openChat() {
  ui.setSalesWidgetOpen(true)
}

onMounted(() => {
  app.checkHealth()
  if (auth.isAuthenticated) learning.fetchCourses()
})
</script>

<template>
  <div class="home">
    <section class="hero">
      <div class="hero__grid">
        <div class="hero__inner">
          <p class="hero__eyebrow">AI 学习助手</p>
          <h1 class="hero__title">
            把四个 AI 能力<br />
            接到你已授权的课程上
          </h1>
          <p class="hero__desc">
            不需要重新注册。用老师平台的账号登录，课程、视频与学习进度自动同步；
            本平台专注智能客服、课程助教、AI 练习批改与学情分析。
          </p>
          <div class="hero__actions">
            <RouterLink :to="primaryCta.to" class="btn btn--primary hero__cta">
              {{ primaryCta.label }}
            </RouterLink>
            <button type="button" class="btn hero__ghost" @click="openChat">
              先问问智能客服
            </button>
          </div>
          <ul class="hero__facts">
            <li v-for="fact in facts" :key="fact.label">
              <b>{{ fact.value }}</b>{{ fact.label }}
            </li>
          </ul>
        </div>

        <div class="hero__visual" aria-hidden="true">
          <div class="visual__panel">
            <div class="visual__head">
              <span class="visual__dot" />
              <span class="visual__name">课程学习 · 示意</span>
              <span class="visual__badge">AI</span>
            </div>
            <div class="visual__body">
              <div class="visual__chapter">
                <span class="visual__chapter-index">1</span>
                <span class="visual__chapter-title">复杂度与线性表</span>
                <span class="visual__chapter-state">已完成</span>
              </div>
              <div class="visual__chapter is-active">
                <span class="visual__chapter-index">2</span>
                <span class="visual__chapter-title">栈与队列</span>
                <span class="visual__chapter-state">学习中</span>
              </div>
              <div class="visual__chapter">
                <span class="visual__chapter-index">3</span>
                <span class="visual__chapter-title">二叉树</span>
                <span class="visual__chapter-state">未开始</span>
              </div>
            </div>
            <div class="visual__bar">
              <span class="visual__bar-fill" />
            </div>
          </div>

          <div class="visual__float visual__float--chart">
            <span class="visual__float-label">章节掌握度</span>
            <div class="visual__bars">
              <span v-for="h in [42, 68, 55, 82, 74]" :key="h" :style="{ height: `${h}%` }" />
            </div>
          </div>

          <div class="visual__float visual__float--bubble">
            <span class="visual__bubble-dot" />
            <span class="visual__bubble-text">这段推导能再讲一遍吗？</span>
          </div>
        </div>
      </div>
    </section>

    <section class="section page">
      <header class="section__head">
        <p class="section__eyebrow">智能服务</p>
        <h2>四个入口，一条账号链路</h2>
        <p class="section__desc">
          所有能力共用同一份账号授权与课程数据，不需要第二套账号体系。
        </p>
      </header>

      <div class="agents">
        <component
          v-for="item in agents"
          :is="item.action === 'chat' ? 'button' : RouterLink"
          :key="item.key"
          :type="item.action === 'chat' ? 'button' : undefined"
          :to="item.to"
          class="agent"
          :class="{ 'agent--live': item.tone === 'live' }"
          @click="item.action === 'chat' ? openChat() : undefined"
        >
          <span class="agent__icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none">
              <path :d="item.icon" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </span>
          <span class="agent__head">
            <span class="agent__title">{{ item.title }}</span>
            <span class="agent__tag" :class="{ 'is-live': item.tone === 'live' }">{{ item.tag }}</span>
          </span>
          <span class="agent__desc">{{ item.desc }}</span>
          <span class="agent__go">
            {{ item.action === 'chat' ? '立即咨询' : '前往查看' }}
            <span aria-hidden="true">→</span>
          </span>
        </component>
      </div>
    </section>

    <section v-if="resumeCourse" class="section page resume">
      <header class="section__head section__head--row">
        <div>
          <p class="section__eyebrow">继续学习</p>
          <h2>接着上次的进度</h2>
        </div>
        <RouterLink to="/learning" class="resume__all">查看全部课程 →</RouterLink>
      </header>
      <div class="resume__grid">
        <CourseCard :course="resumeCourse" />
      </div>
    </section>

    <section class="section page">
      <header class="section__head">
        <p class="section__eyebrow">边界说明</p>
        <h2>哪些能力不在本平台</h2>
        <p class="section__desc">
          明确边界，避免重复建设，也避免让你以为这里能买到课程。
        </p>
      </header>

      <div class="bounds">
        <div v-for="bound in bounds" :key="bound.label" class="bound" :data-tone="bound.tone">
          <p class="bound__label">{{ bound.label }}</p>
          <ul>
            <li v-for="entry in bound.items" :key="entry">{{ entry }}</li>
          </ul>
        </div>
      </div>
    </section>

    <section class="section page section--last">
      <header class="section__head">
        <p class="section__eyebrow">运行状态</p>
        <h2>服务连通性</h2>
        <p class="section__desc">
          当前为{{ app.mode === 'mock' ? '演示数据模式' : '真实接口模式' }}，健康检查是唯一已确认可联调的接口。
        </p>
      </header>

      <LoadingState v-if="app.loading && !app.health" text="正在检查服务状态…" :rows="2" />
      <ErrorState
        v-else-if="app.healthError"
        :error="app.healthError"
        title="服务状态不可达"
        @retry="app.checkHealth()"
      />
      <div v-else-if="app.health" class="status-card">
        <div class="status-card__main">
          <span class="status-card__dot" :class="app.healthy ? 'is-ok' : 'is-bad'" />
          <div>
            <p class="status-card__title">服务{{ app.statusText }}</p>
            <p class="status-card__meta">
              {{ app.health.app || '码帮智 AI' }} · v{{ app.version || '—' }} ·
              {{ app.env || '—' }}
            </p>
          </div>
        </div>
        <button type="button" class="btn btn--ghost" @click="app.checkHealth()">重新检测</button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.home {
  padding-bottom: var(--sp-7);
}

/* ---------- Hero ---------- */
.hero {
  position: relative;
  overflow: hidden;
  background:
    radial-gradient(900px 420px at 8% -12%, var(--brand-100), transparent 60%),
    radial-gradient(700px 380px at 92% 0%, #e4f6f2, transparent 58%),
    var(--surface);
  border-bottom: 1px solid var(--border);
}

.hero__grid {
  max-width: var(--page-max);
  margin: 0 auto;
  padding: var(--sp-8) var(--page-pad) var(--sp-7);
  display: grid;
  grid-template-columns: 1fr;
  gap: var(--sp-6);
}

.hero__inner {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sp-3);
}

.hero__eyebrow {
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--brand-600);
  font-weight: 600;
}

.hero__title {
  font-size: 40px;
  line-height: 1.22;
  font-weight: 700;
  letter-spacing: -0.025em;
  max-width: 20ch;
}

.hero__desc {
  color: var(--text-muted);
  font-size: 15px;
  line-height: 1.75;
  max-width: 46ch;
}

.hero__actions {
  display: flex;
  gap: var(--sp-3);
  margin-top: var(--sp-2);
  flex-wrap: wrap;
}

.hero__cta {
  height: 42px;
  padding: 0 var(--sp-5);
}

.hero__ghost {
  height: 42px;
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(6px);
}

.hero__facts {
  display: flex;
  gap: var(--sp-5);
  margin: var(--sp-4) 0 0;
  padding: 0;
  list-style: none;
  font-size: 12px;
  color: var(--text-muted);
  flex-wrap: wrap;
}

.hero__facts b {
  color: var(--brand-700);
  font-size: 17px;
  margin-right: 5px;
  font-variant-numeric: tabular-nums;
}

.hero__visual {
  position: relative;
  display: none;
  min-height: 320px;
}

.visual__panel {
  position: absolute;
  inset: 0 0 auto auto;
  width: min(360px, 100%);
  right: 8%;
  top: 8%;
  padding: var(--sp-4);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
}

.visual__head {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding-bottom: var(--sp-3);
  border-bottom: 1px solid var(--border);
}

.visual__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--brand-500);
}

.visual__name {
  flex: 1;
  font-size: 12px;
  color: var(--text-muted);
}

.visual__badge {
  font-size: 10px;
  font-weight: 700;
  color: var(--brand-700);
  background: var(--brand-100);
  border-radius: 5px;
  padding: 2px 6px;
}

.visual__body {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: var(--sp-3) 0;
}

.visual__chapter {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding: 7px var(--sp-2);
  border-radius: var(--radius-sm);
  background: var(--surface-2);
}

.visual__chapter.is-active {
  background: var(--brand-50);
  border: 1px solid var(--brand-100);
}

.visual__chapter-index {
  width: 18px;
  height: 18px;
  border-radius: 5px;
  background: var(--surface-3);
  color: var(--text-muted);
  font-size: 10px;
  display: grid;
  place-items: center;
}

.visual__chapter.is-active .visual__chapter-index {
  background: var(--brand-600);
  color: #fff;
}

.visual__chapter-title {
  flex: 1;
  font-size: 12px;
  color: var(--text);
}

.visual__chapter-state {
  font-size: 10px;
  color: var(--text-faint);
}

.visual__chapter.is-active .visual__chapter-state {
  color: var(--brand-600);
}

.visual__bar {
  height: 6px;
  border-radius: var(--radius-pill);
  background: var(--surface-3);
  overflow: hidden;
}

.visual__bar-fill {
  display: block;
  width: 44%;
  height: 100%;
  border-radius: var(--radius-pill);
  background: linear-gradient(90deg, var(--brand-500), var(--teal-500));
}

.visual__float {
  position: absolute;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow-md);
}

.visual__float--chart {
  left: 2%;
  bottom: 4%;
  width: 150px;
  padding: var(--sp-3);
}

.visual__float-label {
  font-size: 10px;
  color: var(--text-faint);
}

.visual__bars {
  display: flex;
  align-items: flex-end;
  gap: 5px;
  height: 46px;
  margin-top: var(--sp-2);
}

.visual__bars span {
  flex: 1;
  border-radius: 3px 3px 1px 1px;
  background: linear-gradient(180deg, var(--brand-500), #b9b6f7);
}

.visual__float--bubble {
  left: 16%;
  top: 2%;
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding: 8px var(--sp-3);
  max-width: 220px;
}

.visual__bubble-dot {
  flex: 0 0 7px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--teal-500);
}

.visual__bubble-text {
  font-size: 11px;
  color: var(--text-muted);
}

/* ---------- 区块通用 ---------- */
.section {
  padding-top: var(--sp-7);
}

.section--last {
  padding-bottom: var(--sp-5);
}

.section__head {
  margin-bottom: var(--sp-4);
}

.section__head--row {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--sp-3);
  flex-wrap: wrap;
}

.section__eyebrow {
  font-size: 11px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--brand-600);
  font-weight: 600;
  margin-bottom: var(--sp-1);
}

.section__head h2 {
  font-size: 22px;
  font-weight: 680;
  letter-spacing: -0.015em;
}

.section__desc {
  margin-top: var(--sp-1);
  font-size: 13px;
  color: var(--text-muted);
  max-width: 62ch;
  line-height: 1.7;
}

/* ---------- 智能体入口 ---------- */
.agents {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: var(--sp-4);
}

.agent {
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
  padding: var(--sp-5);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.18s ease,
    transform 0.18s ease,
    box-shadow 0.18s ease;
}

.agent:hover {
  border-color: var(--brand-500);
  transform: translateY(-3px);
  box-shadow: var(--shadow-md);
}

.agent--live {
  border-color: var(--brand-100);
  background: linear-gradient(180deg, var(--brand-50), var(--surface) 46%);
}

.agent__icon {
  width: 40px;
  height: 40px;
  border-radius: 11px;
  background: var(--brand-100);
  color: var(--brand-700);
  display: grid;
  place-items: center;
  margin-bottom: var(--sp-1);
}

.agent--live .agent__icon {
  background: linear-gradient(135deg, var(--brand-600), var(--teal-500));
  color: #fff;
}

.agent__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-2);
}

.agent__title {
  font-size: 15px;
  font-weight: 620;
  color: var(--text);
}

.agent__tag {
  flex: 0 0 auto;
  font-size: 11px;
  color: var(--text-faint);
  background: var(--surface-3);
  border-radius: var(--radius-pill);
  padding: 2px 8px;
}

.agent__tag.is-live {
  color: var(--success-600);
  background: var(--success-100);
}

.agent__desc {
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.7;
}

.agent__go {
  display: inline-flex;
  align-items: center;
  gap: var(--sp-1);
  margin-top: auto;
  padding-top: var(--sp-3);
  font-size: 13px;
  font-weight: 500;
  color: var(--brand-600);
}

/* ---------- 继续学习 ---------- */
.resume__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(255px, 1fr));
  gap: var(--sp-4);
}

.resume__all {
  font-size: 13px;
  color: var(--brand-600);
}

.resume__all:hover {
  color: var(--brand-700);
}

/* ---------- 边界 ---------- */
.bounds {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: var(--sp-4);
}

.bound {
  padding: var(--sp-5);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  border-top: 3px solid var(--brand-600);
}

.bound[data-tone='external'] {
  border-top-color: var(--border-strong);
}

.bound__label {
  font-size: 13px;
  font-weight: 600;
}

.bound ul {
  margin: var(--sp-2) 0 0;
  padding-left: var(--sp-4);
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.9;
}

/* ---------- 状态 ---------- */
.status-card {
  display: flex;
  align-items: center;
  gap: var(--sp-4);
  padding: var(--sp-4) var(--sp-5);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
}

.status-card__main {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  flex: 1;
}

.status-card__dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--text-faint);
}

.status-card__dot.is-ok {
  background: var(--success-600);
  box-shadow: 0 0 0 4px var(--success-100);
}

.status-card__dot.is-bad {
  background: var(--danger-600);
  box-shadow: 0 0 0 4px var(--danger-100);
}

.status-card__title {
  font-size: 14px;
  font-weight: 600;
}

.status-card__meta {
  font-size: 12px;
  color: var(--text-faint);
}

/* ---------- 响应式 ---------- */
@media (min-width: 1024px) {
  .hero__grid {
    grid-template-columns: minmax(0, 1fr) minmax(360px, 0.9fr);
    align-items: center;
    padding-top: var(--sp-8);
    padding-bottom: var(--sp-8);
  }

  .hero__visual {
    display: block;
    min-height: 340px;
  }
}

@media (max-width: 768px) {
  .hero__grid {
    padding-top: var(--sp-6);
    padding-bottom: var(--sp-5);
  }

  .hero__title {
    font-size: 27px;
    max-width: none;
  }

  .hero__desc {
    font-size: 14px;
  }

  .hero__actions {
    width: 100%;
    flex-direction: column;
  }

  .hero__actions .btn {
    width: 100%;
  }

  .hero__facts {
    gap: var(--sp-4);
  }

  .section {
    padding-top: var(--sp-6);
  }

  .section__head h2 {
    font-size: 19px;
  }

  .agents {
    grid-template-columns: 1fr;
    gap: var(--sp-3);
  }

  .status-card {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
