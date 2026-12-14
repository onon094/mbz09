<script setup>
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'

import { isPlatformSessionExpired } from '@/api/error'
import CourseCard from '@/components/learning/CourseCard.vue'
import { useAppStore, useAuthStore, useLearningStore, useUiStore } from '@/stores'

/**
 * 个人主页（登录后）。
 *
 * 组长 2026-12-12 裁决后重新定位：
 * - 智能客服不占这一页的入口位，它以全站悬浮窗形式存在（布局层挂载），这里只留一句提示；
 * - 助教、AI 练习批改、学情分析放到这里，作为登录后的能力入口；
 * - 课程要展示：直接读老师平台真实课程，附带课程资料入口（详情页）。
 *
 * 已移除：原首页的「继续学习」（平台不返回进度，永远为空）、
 * 「哪些能力不在本平台」与「服务连通性」（属于对外展示内容，已挪到公开落地页或后台）。
 */
const app = useAppStore()
const auth = useAuthStore()
const learning = useLearningStore()
const ui = useUiStore()

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 11) return '早上好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const displayName = computed(() => auth.displayName || '同学')

/** 登录后可见的三个能力入口（客服走悬浮窗，不占卡片）。 */
const agents = [
  {
    key: 'teaching',
    title: '智能助教',
    desc: '围绕课程内容答疑，回答带引用溯源，不脱离课程凭空生成。',
    icon: 'M4 5.5A1.5 1.5 0 0 1 5.5 4H11v16H5.5A1.5 1.5 0 0 1 4 18.5v-13ZM13 4h5.5A1.5 1.5 0 0 1 20 5.5v13a1.5 1.5 0 0 1-1.5 1.5H13V4Z',
    to: '/teaching',
    tag: '可引用课件',
    tone: 'next',
  },
  {
    key: 'practice',
    title: 'AI 练习与批改',
    desc: '按课程与已学知识点出题，支持四类题型作答、提交判分与逐题反馈。',
    icon: 'M4 19.5 8 18l9-9a2.1 2.1 0 0 0-3-3l-9 9-.5 4.5ZM14.5 6.5l3 3',
    to: '/practice',
    tag: '自主练习 / 章节考试',
    tone: 'next',
  },
  {
    key: 'analytics',
    title: '学情分析',
    desc: '掌握度画像与薄弱章节建议。没有数据时明确显示空态，不造趋势。',
    icon: 'M4 20V11M10 20V5M16 20v-6M4 20h16',
    to: '/analytics',
    tag: '掌握度与薄弱点',
    tone: 'next',
  },
]

/** 个人主页只铺一屏课程，避免和「课程」页重复。 */
const courses = computed(() => learning.items.slice(0, 6))

function openChat() {
  ui.setSalesWidgetOpen(true)
}

onMounted(() => {
  app.checkHealth()
  learning.resetFilters()
})
</script>

<template>
  <div class="home page">
    <section class="welcome">
      <div class="welcome__text">
        <p class="welcome__eyebrow">个人主页</p>
        <h1 class="welcome__title">{{ greeting }}，{{ displayName }}</h1>
        <p class="welcome__desc">
          课程咨询直接问右下角的智能客服；答题、批改与学情从下面进入。
        </p>
      </div>
      <div class="welcome__side">
        <div class="welcome__role">
          <span class="welcome__role-label">当前身份</span>
          <span class="welcome__role-value">{{ auth.roleLabel }}</span>
        </div>
        <button type="button" class="btn btn--ghost" @click="openChat">打开智能客服</button>
      </div>
    </section>

    <section class="section">
      <header class="section__head">
        <p class="section__eyebrow">智能服务</p>
        <h2>接下来要做什么</h2>
      </header>

      <div class="agents">
        <RouterLink v-for="item in agents" :key="item.key" :to="item.to" class="agent">
          <span class="agent__icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none">
              <path
                :d="item.icon"
                stroke="currentColor"
                stroke-width="1.6"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </span>
          <span class="agent__head">
            <span class="agent__title">{{ item.title }}</span>
            <span class="agent__tag">{{ item.tag }}</span>
          </span>
          <span class="agent__desc">{{ item.desc }}</span>
          <span class="agent__go">前往 <span aria-hidden="true">→</span></span>
        </RouterLink>
      </div>
    </section>

    <section class="section">
      <header class="section__head section__head--row">
        <div>
          <p class="section__eyebrow">课程</p>
          <h2>我的课程</h2>
          <p class="section__desc">
            课程与权限由老师平台维护，共 {{ learning.loaded ? learning.total : '—' }} 门。
            课程详情里可以看课程资料。
          </p>
        </div>
        <RouterLink to="/learning" class="section__link">查看全部 →</RouterLink>
      </header>

      <p v-if="isPlatformSessionExpired(learning.error)" class="section__hint">
        平台登录已失效，请
        <RouterLink :to="{ name: 'login', query: { reauth: '1', redirect: '/home' } }">重新登录</RouterLink>
        查看授权课程。
      </p>
      <p v-else-if="learning.error" class="section__hint">
        课程数据暂时取不到，可问右下角客服，或稍后刷新重试。
      </p>

      <div v-else-if="learning.loading && !learning.items.length" class="courses">
        <span v-for="n in 3" :key="n" class="course-skeleton" aria-hidden="true" />
      </div>

      <div v-else-if="courses.length" class="courses">
        <CourseCard v-for="course in courses" :key="course.id" :course="course" />
      </div>

      <p v-else class="section__hint">当前账号在老师平台还没有可用课程。</p>
    </section>
  </div>
</template>

<style scoped>
.home {
  padding-top: var(--sp-6);
  padding-bottom: var(--sp-7);
}

/* ---------- 欢迎 ---------- */
.welcome {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-5);
  padding: var(--sp-6);
  border-radius: var(--radius-lg);
  border: 1px solid var(--brand-100);
  background: linear-gradient(135deg, var(--brand-50), var(--surface) 66%);
  flex-wrap: wrap;
}

.welcome__eyebrow {
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--brand-600);
  font-weight: 600;
}

.welcome__title {
  margin-top: var(--sp-2);
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.welcome__desc {
  margin-top: var(--sp-2);
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.7;
  max-width: 52ch;
}

.welcome__side {
  display: flex;
  align-items: center;
  gap: var(--sp-3);
  flex-wrap: wrap;
}

.welcome__role {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--sp-2) var(--sp-3);
  background: rgba(255, 255, 255, 0.7);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}

.welcome__role-label {
  font-size: 11px;
  color: var(--text-faint);
}

.welcome__role-value {
  font-size: 13px;
  font-weight: 600;
}

/* ---------- 区块 ---------- */
.section {
  padding-top: var(--sp-6);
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
  font-size: 21px;
  font-weight: 680;
  letter-spacing: -0.015em;
}

.section__desc {
  margin-top: var(--sp-1);
  font-size: 13px;
  color: var(--text-muted);
  max-width: 60ch;
  line-height: 1.7;
}

.section__link {
  font-size: 13px;
  color: var(--brand-600);
  white-space: nowrap;
}

.section__hint {
  font-size: 13px;
  color: var(--text-faint);
  padding: var(--sp-4);
  border: 1px dashed var(--border);
  border-radius: var(--radius);
}

/* ---------- 入口 ---------- */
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

.agent__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-2);
}

.agent__title {
  font-size: 15px;
  font-weight: 620;
}

.agent__tag {
  flex: 0 0 auto;
  font-size: 11px;
  color: var(--text-faint);
  background: var(--surface-3);
  border-radius: var(--radius-pill);
  padding: 2px 8px;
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

/* ---------- 课程 ---------- */
.courses {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: var(--sp-4);
}

.course-skeleton {
  height: 264px;
  border-radius: var(--radius-lg);
  background: linear-gradient(100deg, var(--surface-2) 32%, var(--surface-3) 50%, var(--surface-2) 68%);
  background-size: 220% 100%;
  animation: home-shimmer 1.3s ease-in-out infinite;
}

@keyframes home-shimmer {
  from {
    background-position: 150% 0;
  }
  to {
    background-position: -50% 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .course-skeleton {
    animation: none;
  }
}

@media (max-width: 768px) {
  .welcome {
    padding: var(--sp-5);
  }

  .welcome__title {
    font-size: 21px;
  }

  .welcome__side {
    width: 100%;
  }

  .section__head h2 {
    font-size: 19px;
  }

  .courses {
    grid-template-columns: 1fr;
  }
}
</style>
