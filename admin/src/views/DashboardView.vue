<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { auditApi, conversationApi, documentApi, leadApi, userApi } from '@/api'
import { PERM } from '@/config/permissions'
import { useAuthStore } from '@/stores'
import echarts from '@/utils/echarts'
import { dateKey, errorMessage, formatTime } from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()

const loading = ref(false)
const stats = reactive({
  leads: null,
  newLeads: null,
  conversations: null,
  documents: null,
  users: null,
  todayOps: null,
})
const leadStatus = reactive({
  new: null,
  contacted: null,
  converted: null,
  closed: null,
})
const allLogs = ref([])
const recentLogs = ref([])

const lineChartRef = ref()
const pieChartRef = ref()
let lineChart = null
let pieChart = null

const hour = new Date().getHours()
const greeting =
  hour < 6 ? '夜深了' : hour < 12 ? '上午好' : hour < 18 ? '下午好' : '晚上好'
const todayLabel = new Date().toLocaleDateString('zh-CN', {
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  weekday: 'long',
})

const quickLinks = [
  {
    name: 'leads',
    title: '线索管理',
    description: '线索筛选与跟进记录',
    icon: 'List',
    color: '#6c7cff',
    perm: PERM.leadRead,
  },
  {
    name: 'conversations',
    title: '会话查看',
    description: '客服与助教会话抽检',
    icon: 'ChatDotRound',
    color: '#3ca8ff',
    perm: PERM.conversationRead,
  },
  {
    name: 'documents',
    title: '课件与知识库',
    description: '课件管理与向量重建',
    icon: 'Notebook',
    color: '#2cc8a4',
    perm: PERM.documentRead,
  },
  {
    name: 'analytics',
    title: '学情分析',
    description: '画像、趋势与薄弱点',
    icon: 'DataAnalysis',
    color: '#f2a23b',
    perm: PERM.studentRead,
  },
  {
    name: 'faqs',
    title: 'FAQ 管理',
    description: '常见问题维护与发布',
    icon: 'Reading',
    color: '#b07cff',
    perm: PERM.faqRead,
  },
  {
    name: 'questions',
    title: '题目查看',
    description: '题目、参考答案与解析',
    icon: 'Document',
    color: '#ee6b8b',
    perm: PERM.questionRead,
  },
]

const visibleQuickLinks = computed(() =>
  quickLinks.filter((item) => auth.hasPerm(item.perm)),
)
const canReadLeads = computed(() => auth.hasPerm(PERM.leadRead))
const canReadAudit = computed(() => auth.hasPerm(PERM.auditRead))
const canReadConversations = computed(() => auth.hasPerm(PERM.conversationRead))

async function loadLeads() {
  if (!canReadLeads.value) return
  const [all, fresh, contacted, converted, closed] = await Promise.all([
    leadApi.list({ page: 1, page_size: 1 }),
    leadApi.list({ status: 'new', page: 1, page_size: 1 }),
    leadApi.list({ status: 'contacted', page: 1, page_size: 1 }),
    leadApi.list({ status: 'converted', page: 1, page_size: 1 }),
    leadApi.list({ status: 'closed', page: 1, page_size: 1 }),
  ])
  stats.leads = all.total
  stats.newLeads = fresh.total
  leadStatus.new = fresh.total
  leadStatus.contacted = contacted.total
  leadStatus.converted = converted.total
  leadStatus.closed = closed.total
}

async function loadConversations() {
  if (!canReadConversations.value) return
  const [sales, teaching] = await Promise.all([
    conversationApi.list({ source: 'sales', page: 1, page_size: 1 }),
    conversationApi.list({ source: 'teaching', page: 1, page_size: 1 }),
  ])
  stats.conversations = (sales.total || 0) + (teaching.total || 0)
}

async function loadDocuments() {
  if (!auth.hasPerm(PERM.documentRead)) return
  const result = await documentApi.list({ page: 1, page_size: 1 })
  stats.documents = result.total
}

async function loadUsers() {
  if (!auth.hasPerm(PERM.userRead)) return
  const result = await userApi.list({ page: 1, page_size: 1 })
  stats.users = result.total
}

async function loadAudit() {
  if (!canReadAudit.value) return
  const result = await auditApi.list({ page: 1, page_size: 100 })
  allLogs.value = result.items || []
  recentLogs.value = allLogs.value.slice(0, 6)
  const today = dateKey(new Date())
  stats.todayOps = allLogs.value.filter((item) => dateKey(item.created_at) === today).length
}

function renderCharts() {
  if (lineChartRef.value) {
    const dates = []
    for (let offset = 13; offset >= 0; offset -= 1) {
      const date = new Date()
      date.setHours(0, 0, 0, 0)
      date.setDate(date.getDate() - offset)
      dates.push(dateKey(date))
    }
    const counts = Object.fromEntries(dates.map((date) => [date, 0]))
    allLogs.value.forEach((log) => {
      const key = dateKey(log.created_at)
      if (key in counts) counts[key] += 1
    })
    if (!lineChart) lineChart = echarts.init(lineChartRef.value)
    lineChart.setOption({
      grid: { left: 38, right: 18, top: 24, bottom: 28 },
      tooltip: { trigger: 'axis' },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: dates.map((date) => date.slice(5)),
        axisLine: { lineStyle: { color: 'rgba(130, 144, 168, 0.25)' } },
        axisTick: { show: false },
        axisLabel: { color: '#8290a8', fontSize: 11 },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: 'rgba(130, 144, 168, 0.12)' } },
        axisLabel: { color: '#8290a8', fontSize: 11 },
      },
      series: [
        {
          name: '操作量',
          type: 'line',
          smooth: true,
          symbol: 'circle',
          symbolSize: 6,
          data: dates.map((date) => counts[date]),
          lineStyle: { color: '#6c7cff', width: 3 },
          itemStyle: { color: '#6c7cff' },
          areaStyle: { color: 'rgba(108, 124, 255, 0.16)' },
        },
      ],
    })
  }

  if (pieChartRef.value) {
    const values = [
      { value: leadStatus.new || 0, name: '新线索', color: '#6c7cff' },
      { value: leadStatus.contacted || 0, name: '已联系', color: '#3ca8ff' },
      { value: leadStatus.converted || 0, name: '已转化', color: '#2cc8a4' },
      { value: leadStatus.closed || 0, name: '已关闭', color: '#f2a23b' },
    ]
    if (!pieChart) pieChart = echarts.init(pieChartRef.value)
    pieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: {
        bottom: 0,
        textStyle: { color: '#8290a8', fontSize: 11 },
        itemWidth: 10,
        itemHeight: 10,
      },
      series: [
        {
          type: 'pie',
          radius: ['48%', '70%'],
          center: ['50%', '45%'],
          avoidLabelOverlap: false,
          itemStyle: { borderColor: 'transparent', borderWidth: 2 },
          label: { show: false },
          labelLine: { show: false },
          data: values.map((item) => ({
            value: item.value,
            name: item.name,
            itemStyle: { color: item.color },
          })),
        },
      ],
    })
  }
}

async function load() {
  loading.value = true
  try {
    const results = await Promise.allSettled([
      loadLeads(),
      loadConversations(),
      loadDocuments(),
      loadUsers(),
      loadAudit(),
    ])
    const failed = results.find((item) => item.status === 'rejected')
    if (failed) {
      ElMessage.error(errorMessage(failed.reason, '部分概览数据加载失败'))
    }
    await nextTick()
    renderCharts()
  } finally {
    loading.value = false
  }
}

function handleResize() {
  lineChart?.resize()
  pieChart?.resize()
}

function go(name) {
  router.push({ name })
}

onMounted(() => {
  load()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  lineChart?.dispose()
  pieChart?.dispose()
  lineChart = null
  pieChart = null
})
</script>

<template>
  <div v-loading="loading" class="page">
    <section class="hero-card">
      <div class="hero-left">
        <div class="hero-avatar">{{ auth.initial }}</div>
        <div>
          <h2>{{ greeting }}，{{ auth.displayName }}，今天也要元气满满！</h2>
          <p>{{ todayLabel }} · 角色：{{ auth.rolesText }}</p>
        </div>
      </div>
      <div class="hero-right">
        <div class="hero-metric">
          <strong>{{ stats.newLeads ?? '—' }}</strong>
          <span>待跟进</span>
        </div>
        <div class="hero-metric">
          <strong>{{ stats.todayOps ?? '—' }}</strong>
          <span>今日操作</span>
        </div>
        <div class="hero-metric">
          <strong>{{ auth.permissions.length }}</strong>
          <span>我的权限</span>
        </div>
        <el-tooltip content="刷新概览" placement="bottom">
          <button class="hero-refresh" :disabled="loading" @click="load">
            <el-icon><Refresh /></el-icon>
          </button>
        </el-tooltip>
      </div>
    </section>

    <section class="stat-grid">
      <div class="stat-card stat-lead">
        <div>
          <p>线索总数</p>
          <strong>{{ stats.leads ?? '—' }}</strong>
        </div>
        <span class="stat-icon"><el-icon><List /></el-icon></span>
      </div>
      <div class="stat-card stat-conversation">
        <div>
          <p>会话总数</p>
          <strong>{{ stats.conversations ?? '—' }}</strong>
        </div>
        <span class="stat-icon"><el-icon><ChatDotRound /></el-icon></span>
      </div>
      <div class="stat-card stat-document">
        <div>
          <p>课件总数</p>
          <strong>{{ stats.documents ?? '—' }}</strong>
        </div>
        <span class="stat-icon"><el-icon><Notebook /></el-icon></span>
      </div>
      <div class="stat-card stat-user">
        <div>
          <p>用户总数</p>
          <strong>{{ stats.users ?? '—' }}</strong>
        </div>
        <span class="stat-icon"><el-icon><User /></el-icon></span>
      </div>
    </section>

    <section v-if="canReadAudit || canReadLeads" class="charts-grid">
      <div v-if="canReadAudit" class="card chart-card">
        <div class="card-header">
          <h3 class="card-title">近 14 天操作量</h3>
          <span class="hint">来源：审计日志</span>
        </div>
        <div ref="lineChartRef" class="chart" />
      </div>
      <div v-if="canReadLeads" class="card chart-card">
        <div class="card-header">
          <h3 class="card-title">线索状态分布</h3>
          <span class="hint">共 {{ stats.leads ?? '—' }} 条</span>
        </div>
        <div ref="pieChartRef" class="chart" />
      </div>
    </section>

    <section class="card">
      <div class="card-header">
        <div>
          <h3 class="card-title">快捷入口</h3>
          <p class="card-subtitle">常用管理功能，一步直达</p>
        </div>
      </div>
      <div v-if="visibleQuickLinks.length" class="quick-grid">
        <button
          v-for="item in visibleQuickLinks"
          :key="item.name"
          class="quick-link"
          @click="go(item.name)"
        >
          <span class="quick-icon" :style="{ color: item.color, background: `${item.color}1f` }">
            <el-icon :size="20"><component :is="item.icon" /></el-icon>
          </span>
          <span class="quick-text">
            <strong>{{ item.title }}</strong>
            <small>{{ item.description }}</small>
          </span>
          <el-icon class="quick-arrow"><ArrowRight /></el-icon>
        </button>
      </div>
      <div v-else class="empty-state">当前账号暂无可用模块</div>
    </section>

    <section v-if="canReadAudit" class="card">
      <div class="card-header">
        <h3 class="card-title">最近操作</h3>
        <el-button text type="primary" @click="go('audit')">查看全部</el-button>
      </div>
      <div v-if="recentLogs.length" class="recent-list">
        <div v-for="log in recentLogs" :key="log.audit_id" class="recent-item">
          <div class="recent-dot" />
          <div class="recent-main">
            <div class="recent-head">
              <strong>{{ log.operator_name || log.operator_id }}</strong>
              <el-tag size="small" effect="plain">{{ log.action }}</el-tag>
            </div>
            <p>{{ log.target_type }} / {{ log.target_id }}</p>
          </div>
          <span class="recent-time">{{ formatTime(log.created_at) }}</span>
        </div>
      </div>
      <div v-else class="empty-state">暂无操作记录</div>
    </section>
  </div>
</template>

<style scoped>
.hero-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 22px;
  padding: 24px 28px;
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 16px;
  background:
    radial-gradient(circle at 88% 12%, rgba(119, 132, 255, 0.4), transparent 34%),
    linear-gradient(120deg, #161b37 0%, #20264c 52%, #17233f 100%);
  box-shadow: 0 12px 28px rgba(16, 22, 48, 0.2);
}

.hero-left {
  display: flex;
  align-items: center;
  gap: 16px;
  min-width: 0;
}

.hero-avatar {
  width: 58px;
  height: 58px;
  flex: 0 0 58px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.12);
  font-size: 23px;
  font-weight: 600;
}

.hero-left h2 {
  margin: 0 0 8px;
  font-size: 21px;
  font-weight: 600;
  line-height: 1.4;
}

.hero-left p {
  margin: 0;
  color: #b9c5e3;
  font-size: 13px;
}

.hero-right {
  display: flex;
  align-items: center;
  gap: 30px;
}

.hero-metric {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.hero-metric strong {
  font-size: 24px;
  line-height: 1.1;
}

.hero-metric span {
  color: #aebbe0;
  font-size: 12px;
}

.hero-refresh {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  color: #d7e0ff;
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.06);
  cursor: pointer;
}

.hero-refresh:hover {
  background: rgba(255, 255, 255, 0.16);
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.stat-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 19px 22px;
  color: #fff;
  border-radius: 14px;
  box-shadow: 0 10px 22px rgba(30, 41, 90, 0.12);
}

.stat-card p {
  margin: 0 0 6px;
  color: rgba(255, 255, 255, 0.78);
  font-size: 13px;
}

.stat-card strong {
  font-size: 26px;
  font-weight: 600;
  line-height: 1;
}

.stat-lead {
  background: linear-gradient(120deg, #7c7dff, #6b7dff);
}

.stat-conversation {
  background: linear-gradient(120deg, #4c9bff, #58b6ff);
}

.stat-document {
  background: linear-gradient(120deg, #2bc1a4, #2dd4bf);
}

.stat-user {
  background: linear-gradient(120deg, #ffb347, #f7a23b);
}

.stat-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.2);
}

.charts-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(300px, 1fr);
  gap: 16px;
}

.chart-card {
  min-width: 0;
}

.chart {
  height: 255px;
}

.quick-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.quick-link {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--panel-2);
  color: var(--text);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s ease, transform 0.16s ease;
}

.quick-link:hover {
  border-color: var(--accent);
  transform: translateY(-1px);
}

.quick-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  flex: 0 0 40px;
  border-radius: 11px;
}

.quick-text {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.quick-text strong {
  font-size: 14px;
}

.quick-text small {
  overflow: hidden;
  color: var(--muted);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.quick-arrow {
  color: var(--muted);
}

.recent-list {
  display: flex;
  flex-direction: column;
}

.recent-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px dashed var(--border);
}

.recent-item:last-child {
  border-bottom: 0;
}

.recent-dot {
  width: 8px;
  height: 8px;
  margin-top: 6px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 0 4px var(--accent-soft);
}

.recent-main {
  flex: 1;
  min-width: 0;
}

.recent-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.recent-main p {
  margin: 6px 0 0;
  overflow: hidden;
  color: var(--muted);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.recent-time {
  flex: 0 0 auto;
  color: var(--muted);
  font-size: 12px;
}

@media (max-width: 1200px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .charts-grid {
    grid-template-columns: 1fr;
  }
}
</style>
