# 阶段 0 审计报告

阶段：0 审计｜分支：`feature/frontend`｜日期：2026-12-11｜数据库基线 v0.5

## 1. 开工检查

| 项 | 结果 |
|---|---|
| `git branch --show-current` | `feature/frontend` |
| 未提交改动 | `M requirements.txt`（非前端授权范围，未触碰）；`?? docs/前端分阶段开发计划_WorkBuddy.md`（任务书，未跟踪） |
| `git diff --check` | 通过（仅 requirements.txt 的 LF/CRLF 提示，非本次改动） |
| 本次授权 | 仅 `frontend/` 及其内部配置、资源、组件、页面、测试、文档 |
| 本次未改动 | contexts/、shared/、api/、migrations/、requirements.txt、全局测试、CI |

## 2. 现有前端结构（16 个文件）

```text
frontend/
  index.html                 title="马帮智 AI 平台"
  package.json               name=mabangzhi-ai-platform-frontend, v0.1.0
  vite.config.js             alias @→src；dev:5173；proxy /api → localhost:8000
  src/
    main.js                  createApp + Pinia + Router + main.css
    App.vue                  直接渲染 MainLayout
    assets/main.css          CSS 变量（--accent #2b6cf6 等）+ reset
    assets/.gitkeep
    components/.gitkeep      空
    layouts/MainLayout.vue   左侧边栏 + 顶栏（后台式单布局）
    router/index.js          导出 modules[]；7 条占位路由 + / + catch-all 重定向
    stores/index.js          汇总导出
    stores/app.js            useAppStore：appName/version/env/healthy + checkHealth()
    api/request.js           axios 实例：baseURL=/api/v1、60s、Bearer(localStorage)、错误归一
    api/index.js             healthApi.ping/ready
    views/Home.vue           平台概览卡片（4 个模块入口）
    views/PlaceholderView.vue 占位页，提示去 contexts/<module> 对接
```

结论：这是**公共基线骨架**，只验证过后端连通，无业务页面、无测试、无 Mock、无 `.env.example`。

## 3. 已有技术与依赖

| 类别 | 现状 | 任务书要求 | 差异 |
|---|---|---|---|
| 框架 | Vue 3.5.12 + Vite 5.4.10（JS，非 TS） | 一致 | 无 |
| 路由 | vue-router 4.4.5（history 模式） | 一致 | 无 |
| 状态 | pinia 2.2.6 | 一致 | 无 |
| HTTP | axios 1.7.7 | 一致 | 无 |
| UI 库 | 无 | Element Plus（后台）+ 自定义学员端 UI | **缺** |
| 图表 | 无 | ECharts | **缺** |
| 测试 | 无 | Vitest + Vue Test Utils（建议） | **缺** |
| Markdown | 无 | Markdown + 净化（禁用任意 HTML/v-html） | **缺** |

工具链：Node v22.23.4、npm 10.9.9；`node_modules` 未安装（`npm install` 未执行）。
`.gitignore` 已忽略 `node_modules/`、`frontend/dist/`、`frontend/.vite/`，无需改动。

## 4. 页面清单（任务书 §6，共 24 条路由 + 5 个二三期入口）

**学员端（10）**：`/`、`/courses`、`/courses/:courseId`、`/login`、`/register`、`/account/bind`、`/learning`、`/learning/:courseId/:videoId`、`/practice`、`/exam`
**作答与结果（5）**：`/practice/:practiceId/answer`、`/practice/:practiceId/result`、`/practice/history`、`/exam/history`、`/analytics`
**账户（2）**：`/account`、`/account/bind`（同上，含绑定状态）
**后台（9）**：`/admin/login`、`/admin`、`/admin/dashboard`、`/admin/users`、`/admin/roles`、`/admin/courses`、`/admin/questions`、`/admin/leads`、`/admin/conversations`
**二三期占位（5）**：`/admin/knowledge`、`/admin/faq`、`/admin/analytics`、`/admin/settings`、`/admin/monitor`
**兜底**：`/404`（未匹配）

页面 ↔ 接口矩阵见 `frontend/docs/api-mapping.md` §5；缺口见 `frontend/docs/api-gaps.md`。

## 5. 后续阶段预计新增/修改文件

> 全部位于 `frontend/`。标注 M=修改、A=新增。

### 阶段 1 骨架
- M `package.json`、M `vite.config.js`、M `index.html`、M `src/main.js`、M `src/App.vue`
- M `src/router/index.js`（改为真实路由表 + 守卫骨架 + 404）
- M `src/api/request.js` → 拆为 `src/api/client.js`（M/A）、`src/api/index.js`
- A `src/styles/`（`tokens.css`、`base.css`、`element-overrides.css`）
- A `src/layouts/StudentLayout.vue`、`AdminLayout.vue`、`LearningLayout.vue`（M `MainLayout.vue` → 删除或转为 StudentLayout）
- A `src/components/` 公共组件：`AppHeader`、`AppFooter`、`LoadingState`、`EmptyState`、`ErrorState`、`Pagination`、`AccessGuard`、`AccountBindNotice`
- A `src/stores/auth.js`、`src/stores/permissions.js`、`src/stores/ui.js`
- A `src/mocks/`（`index.js`、`handlers/*`、`fixtures/*`）、A `src/adapters/`
- A `.env.example`（`VITE_API_MODE`、`VITE_API_BASE`）、M `README.md`
- A `tests/`（`vitest.config.js`、`setup.js`、`unit/*`）

### 阶段 2 首页与课程
- A `src/views/Home.vue`（M 重写）、`CourseList.vue`、`CourseDetail.vue`
- A `src/features/courses/`（`CourseCard.vue`、`CourseFilter.vue`、`useCourses.js`）
- A `src/features/sales/SalesChatWidget.vue`（全站外壳）
- A `src/api/courses.js`、`src/api/sales.js`、`src/adapters/course.js`

### 阶段 3 认证与权益
- A `src/views/auth/Login.vue`、`Register.vue`、`AccountBind.vue`
- A `src/views/account/AccountCenter.vue`
- A `src/features/auth/`（`UserMenu.vue`、`RegisterDualStatus.vue`、`useAuth.js`）
- A `src/api/auth.js`；M `src/router/index.js`（守卫生效）、M `src/stores/auth.js`

### 阶段 4 学习与助教
- A `src/views/learning/MyLearning.vue`、`VideoLearning.vue`
- A `src/features/learning/`（`ChapterTree.vue`、`VideoPlayer.vue`、`ProgressBar.vue`）
- A `src/features/teaching/`（`TeachingChatPanel.vue`、`MessageList.vue`、`MarkdownMessage.vue`、`SourceReference.vue`）
- A `src/api/learning.js`、`src/api/teaching.js`、`src/api/conversation.js`、`src/api/stream.js`

### 阶段 5 练习考试
- A `src/views/practice/PracticeHome.vue`、`ExamHome.vue`、`AnswerSheet.vue`、`Result.vue`、`History.vue`
- A `src/features/practice/`（`QuestionRenderer.vue`、`QuestionIndefinite.vue`、`QuestionEssay.vue`、`QuestionCode.vue`、`QuestionScenario.vue`、`ScoreSummary.vue`、`SubmitConfirm.vue`）
- A `src/api/practice.js`、`src/adapters/practice.js`（答案序列化/反序列化）

### 阶段 6 学情
- A `src/views/analytics/AnalyticsHome.vue`
- A `src/features/analytics/`（`ProfileCards.vue`、`TrendChart.vue`、`WeakPoints.vue`、`useChart.js`）
- A `src/api/analytics.js`

### 阶段 7 后台
- A `src/views/admin/Login.vue`、`Dashboard.vue`、`Users.vue`、`Roles.vue`、`Courses.vue`、`Questions.vue`、`Leads.vue`、`Conversations.vue`、`ComingSoon.vue`
- A `src/features/admin/`（`AdminSidebar.vue`、`AdminDataTable.vue`、`PermissionGuard.vue`、`FollowUpTimeline.vue`）
- A `src/api/admin.js`、M `src/stores/permissions.js`

### 阶段 8–9
- M `src/api/*`（real 接入）、A `frontend/docs/api-real-integration.md`、A `frontend/docs/阶段报告-*.md`
- A `tests/e2e/`（Playwright，可选）

## 6. 架构与契约冲突

| 编号 | 冲突 | 影响 | 处理（本阶段） |
|---|---|---|---|
| C-01 | 现有路由 `/sales`、`/teaching`、`/paper`、`/grading` 按后端 context 划分，任务书信息架构中**不存在**这些学员页；`/practice`、`/analytics`、`/admin` 路径被两类语义复用 | 阶段 1 必须重写 router，否则页面无归属 | 记录，阶段 1 重写；不删除后端任何东西 |
| C-02 | 现有 `App.vue` + `MainLayout.vue` 是**单后台式侧边栏**，任务书要求学员端/后台/学习页三套独立布局 | 视觉与 IA 全部要改 | 阶段 1 拆分三布局 |
| C-03 | `docs/api-contract.md` §4 历史规划端点含 `/papers`、`/grading/*`、`/practice/mistakes`；但 AGENTS §3.1 规定出题/批改**不独立暴露 REST**，v0.5 也**无 mistakes/错题本表** | 若照抄会造出不存在的接口 | 明确标记为**不可用**，只在 api-gaps 里作为历史记录 |
| C-04 | 题型枚举两套：需求原文 `multi_choice/short_answer/code_fill/scenario` vs v0.5 `indefinite/essay/code/scenario` | 前端渲染分支写错会全错 | 采用 v0.5 四个值，按 v0.5 §九映射表转换；前端只认 `indefinite/essay/code/scenario` |
| C-05 | 品牌名不一致：AGENTS/任务书为「**码**帮智」，现有前端 `index.html`、`appName`、`title` 为「**马**帮智」 | 全站文案 | **上报组长确认**；阶段 1 统一改为「码帮智 AI」（可一行回滚） |
| C-06 | 认证载体未定：现有 `request.js` = localStorage Bearer；任务书 §4 倾向 HttpOnly Cookie | 阶段 3 认证实现方式 | 抽象 `authStorage`，默认 Bearer，预留 Cookie 开关 |
| C-07 | `health` 响应无统一 `{code,message}` 结构（成功直出对象），而 `request.js` 拦截器默认 `res.data` | 正常 | 无冲突，保留现状 |
| C-08 | 任务书 §3.3「会话由业务接口统一写入，前端不重复写两条消息」；但会话历史无 HTTP 端点 | 阶段 4/7 会话展示无法真实联调 | 记 G-13，Mock 先做 |
| C-09 | 限流 429 未进错误码枚举，但验收要求测 429 | 错误分支可能无 code 可判 | 记 G-11，前端按 HTTP 状态兜底 |
| C-10 | 课程列表真实地址含 `undefined` 且 GET 曾 405 | 前端若直连必然失败 | 禁止直连，只走后端代理（记 G-16） |

**无后端架构冲突**：前端不新增任何表、不改 ORM/Router；本阶段未触碰 `frontend/` 以外文件。

## 7. 阶段 0 结论

1. 前端基线可用但仅为骨架：可 `npm install && npm run dev`，仅 health 可联调。
2. 后端业务端点为 **0**，阶段 1–7 必须全 Mock 开发；这不是阻塞，是任务书既定路径。
3. 可立即按已冻结约定实现的基础设施：分页/错误码/Bearer/UTC+8/SSE 形状/四题型枚举。
4. 需要组长确认才能收口的三项：C-05 品牌名、C-06 认证载体、G-10 权限码取值。
5. 未修改任何后端文件；未 commit / push / merge。
