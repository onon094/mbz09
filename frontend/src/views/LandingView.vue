<script setup>
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'

import CourseCard from '@/components/learning/CourseCard.vue'
import { useAuthStore, useLearningStore, useUiStore } from '@/stores'

/**
 * 公开展示页（未登录可见）。
 *
 * 组长 2026-12-12 裁决：智能客服以悬浮窗形式放在登录前的展示页上，
 * 助教、练习、学情等入口放到登录后的个人主页；课程数据要展示。
 *
 * 因此这一页只做三件事：
 * 1. 说清「问什么都能问」的客服价值，右下角悬浮窗随时唤起（布局层已挂载，不在本页重复实现）；
 * 2. 展示平台真实课程（列表接口公开，不需要登录）；
 * 3. 说明账号只有一个——老师平台账号，本平台不做注册。
 *
 * 已登录用户由路由守卫直接送到 /home，不会停在这一页。
 */
const auth = useAuthStore()
const learning = useLearningStore()
const ui = useUiStore()

/** 展示页只取一页课程做样例，不接管完整列表。 */
const preview = computed(() => learning.items.slice(0, 8))

const facts = [
  { value: '7×24', label: '随时可问，不用等排班' },
  { value: '38', label: '门平台课程已可查询' },
  { value: '0', label: '步注册，直接用原账号' },
]

const services = [
  {
    title: '课程咨询',
    desc: '课程内容、适合人群、模块顺序，按平台真实课程信息回答，不编课程。',
    icon: 'M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v7a2.5 2.5 0 0 1-2.5 2.5H9l-4 3v-3H6.5A2.5 2.5 0 0 1 4 13.5v-7Z',
  },
  {
    title: '报名与权益',
    desc: '课程怎么开通、能看多久、换设备怎么办，指向老师平台的既有规则。',
    icon: 'M12 3l7 4v6c0 4-3 6.5-7 8-4-1.5-7-4-7-8V7l7-4Zm-2 9 1.6 1.6L15 10',
  },
  {
    title: '学习与考试',
    desc: '学习路径、章节安排、练习与考试怎么用，回答到具体页面怎么走。',
    icon: 'M5 4h9l5 5v11H5V4Zm9 0v5h5M8 13h8M8 17h5',
  },
  {
    title: '转人工与跟进',
    desc: '问题超出范围时留资转人工，跟进记录完整留存，不丢线索。',
    icon: 'M4 12a8 8 0 1 1 8 8H7l-3 2 1-4a7.9 7.9 0 0 1-1-6Zm5-1h6M9 15h4',
  },
]

function openChat() {
  ui.setSalesWidgetOpen(true)
}

/** 展示页也会被已登录用户短暂访问（回退场景），登录态不重复拉取。 */
onMounted(() => {
  if (auth.isAuthenticated || learning.loaded) return
  learning.fetchCourses()
})
</script>

<template>
  <div class="landing">
    <section class="hero">
      <div class="hero__grid page">
        <div class="hero__inner">
          <p class="hero__eyebrow">智能客服 · 已接入老师平台</p>
          <h1 class="hero__title">
            课程怎么选、权益怎么算，<br />
            右下角直接问
          </h1>
          <p class="hero__desc">
            不用注册、不用记新密码。用老师平台的账号登录，课程与身份自动对齐；
            有疑问随时唤醒智能客服，答案基于平台真实课程数据，不清楚的会明确说不知道。
          </p>
          <div class="hero__actions">
            <button type="button" class="btn btn--primary hero__cta" @click="openChat">
              立即咨询
            </button>
            <RouterLink :to="auth.isAuthenticated ? '/home' : '/login'" class="btn hero__ghost">
              {{ auth.isAuthenticated ? '进入个人主页' : '原平台账号登录' }}
            </RouterLink>
          </div>
          <ul class="hero__facts">
            <li v-for="fact in facts" :key="fact.label">
              <b>{{ fact.value }}</b>{{ fact.label }}
            </li>
          </ul>
        </div>

        <div class="hero__visual" aria-hidden="true">
          <div class="chat">
            <div class="chat__head">
              <span class="chat__avatar">码</span>
              <span class="chat__name">智能客服</span>
              <span class="chat__state">在线</span>
            </div>
            <div class="chat__body">
              <p class="chat__msg chat__msg--user">第八模块讲的是什么？适合零基础吗？</p>
              <p class="chat__msg chat__msg--bot">
                这门课聚焦国产算力体系与工程实践，前置要求是了解 Transformer 基础。
                零基础建议先看第五模块。
              </p>
              <p class="chat__msg chat__msg--user">那我现在能看吗？</p>
              <p class="chat__msg chat__msg--bot">
                你的账号在平台已开通访问权限，登录后即可在「课程」里直接打开。
              </p>
            </div>
            <div class="chat__input">
              <span>输入问题…</span>
              <span class="chat__send">→</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="section page">
      <header class="section__head">
        <p class="section__eyebrow">能力范围</p>
        <h2>一个客服，覆盖咨询到跟进</h2>
        <p class="section__desc">
          回答范围限定在平台真实课程与规则内；问不到的问题会转人工，不会编造答案。
        </p>
      </header>

      <div class="services">
        <article v-for="item in services" :key="item.title" class="service">
          <span class="service__icon" aria-hidden="true">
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
          <h3 class="service__title">{{ item.title }}</h3>
          <p class="service__desc">{{ item.desc }}</p>
        </article>
      </div>
    </section>

    <section class="section page">
      <header class="section__head section__head--row">
        <div>
          <p class="section__eyebrow">课程</p>
          <h2>平台课程，随时可查</h2>
          <p class="section__desc">
            课程由老师平台维护，这里展示的是平台真实数据：共 {{ learning.total || '—' }} 门，
            含讲次数与总时长。课程学习、视频与进度仍在老师平台完成。
          </p>
        </div>
        <RouterLink to="/learning" class="section__link">查看全部课程 →</RouterLink>
      </header>

      <p v-if="learning.error" class="section__hint">
        课程数据暂时取不到，可直接问右下角客服，或稍后刷新重试。
      </p>

      <div v-else-if="learning.loading && !learning.items.length" class="courses">
        <span v-for="n in 4" :key="n" class="course-skeleton" aria-hidden="true" />
      </div>

      <div v-else-if="preview.length" class="courses">
        <CourseCard v-for="course in preview" :key="course.id" :course="course" />
      </div>

      <p v-else class="section__hint">暂无可展示的课程。</p>
    </section>

    <section class="section section--last page">
      <div class="account">
        <div class="account__text">
          <h2>账号只有一个：老师平台账号</h2>
          <p>
            本平台不提供注册、绑定与支付。登录即用平台已授权的身份，课程权限与平台保持一致；
            看不到某门课，说明平台侧没有该课程的访问授权。
          </p>
        </div>
        <div class="account__actions">
          <button type="button" class="btn btn--primary" @click="openChat">问问智能客服</button>
          <RouterLink :to="auth.isAuthenticated ? '/home' : '/login'" class="btn btn--ghost">
            {{ auth.isAuthenticated ? '进入个人主页' : '去登录' }}
          </RouterLink>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.landing {
  padding-bottom: var(--sp-7);
}

/* ---------- Hero ---------- */
.hero {
  position: relative;
  overflow: hidden;
  background:
    radial-gradient(900px 420px at 6% -14%, var(--brand-100), transparent 62%),
    radial-gradient(720px 380px at 96% -4%, #e4f6f2, transparent 58%),
    var(--surface);
  border-bottom: 1px solid var(--border);
}

.hero__grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: var(--sp-6);
  padding-top: var(--sp-8);
  padding-bottom: var(--sp-7);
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
  max-width: 22ch;
}

.hero__desc {
  color: var(--text-muted);
  font-size: 15px;
  line-height: 1.75;
  max-width: 48ch;
}

.hero__actions {
  display: flex;
  gap: var(--sp-3);
  margin-top: var(--sp-2);
  flex-wrap: wrap;
}

.hero__cta,
.hero__ghost {
  height: 42px;
  padding: 0 var(--sp-5);
}

.hero__ghost {
  background: rgba(255, 255, 255, 0.72);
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

/* ---------- 客服对话示意 ---------- */
.hero__visual {
  display: none;
}

.chat {
  width: min(400px, 100%);
  margin-left: auto;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
}

.chat__head {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding: var(--sp-3) var(--sp-4);
  border-bottom: 1px solid var(--border);
  background: var(--surface-2);
}

.chat__avatar {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  font-size: 12px;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(135deg, var(--brand-600), var(--teal-500));
}

.chat__name {
  flex: 1;
  font-size: 13px;
  font-weight: 600;
}

.chat__state {
  font-size: 11px;
  color: var(--success-600);
  background: var(--success-100);
  border-radius: var(--radius-pill);
  padding: 2px 8px;
}

.chat__body {
  display: flex;
  flex-direction: column;
  gap: var(--sp-2);
  padding: var(--sp-4);
}

.chat__msg {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.65;
  padding: 9px var(--sp-3);
  border-radius: 12px;
  max-width: 88%;
}

.chat__msg--user {
  align-self: flex-end;
  background: var(--brand-600);
  color: #fff;
  border-bottom-right-radius: 4px;
}

.chat__msg--bot {
  background: var(--surface-2);
  color: var(--text);
  border-bottom-left-radius: 4px;
}

.chat__input {
  display: flex;
  align-items: center;
  gap: var(--sp-2);
  padding: var(--sp-3) var(--sp-4);
  border-top: 1px solid var(--border);
  font-size: 12px;
  color: var(--text-faint);
}

.chat__input span:first-child {
  flex: 1;
}

.chat__send {
  width: 26px;
  height: 26px;
  display: grid;
  place-items: center;
  border-radius: 8px;
  background: var(--brand-50);
  color: var(--brand-600);
}

/* ---------- 通用区块 ---------- */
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
  max-width: 64ch;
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

/* ---------- 服务能力 ---------- */
.services {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(228px, 1fr));
  gap: var(--sp-4);
}

.service {
  padding: var(--sp-5);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
}

.service__icon {
  width: 38px;
  height: 38px;
  display: grid;
  place-items: center;
  border-radius: 11px;
  background: var(--brand-100);
  color: var(--brand-700);
}

.service__title {
  margin-top: var(--sp-3);
  font-size: 15px;
  font-weight: 620;
}

.service__desc {
  margin-top: var(--sp-2);
  font-size: 13px;
  line-height: 1.7;
  color: var(--text-muted);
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
  animation: landing-shimmer 1.3s ease-in-out infinite;
}

@keyframes landing-shimmer {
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

/* ---------- 账号说明 ---------- */
.account {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sp-5);
  padding: var(--sp-6);
  border-radius: var(--radius-lg);
  background: linear-gradient(135deg, var(--brand-50), var(--surface) 62%);
  border: 1px solid var(--brand-100);
  flex-wrap: wrap;
}

.account__text h2 {
  font-size: 20px;
  font-weight: 680;
  letter-spacing: -0.015em;
}

.account__text p {
  margin-top: var(--sp-2);
  font-size: 13px;
  line-height: 1.8;
  color: var(--text-muted);
  max-width: 62ch;
}

.account__actions {
  display: flex;
  gap: var(--sp-3);
  flex-wrap: wrap;
}

/* ---------- 响应式 ---------- */
@media (min-width: 1024px) {
  .hero__grid {
    grid-template-columns: minmax(0, 1fr) minmax(340px, 0.85fr);
    align-items: center;
  }

  .hero__visual {
    display: block;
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

  .section {
    padding-top: var(--sp-6);
  }

  .section__head h2 {
    font-size: 19px;
  }

  .courses {
    grid-template-columns: 1fr;
  }

  .account {
    padding: var(--sp-5);
  }
}
</style>
