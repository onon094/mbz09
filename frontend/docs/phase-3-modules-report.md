# 各模块前端需求落地报告（阶段 3）

- 日期：2026-12-12
- 分支：`feature/frontend`（未提交、未推送）
- 依据文档：`frontend/docs/各模块前端需求/` 下的 4 份需求（销售助手 / 智能助教 / 学情与后台 / 自主练习与章节考试）
- 结论：**四份需求里前端可独立交付的部分已全部实现**；仍依赖后端装配或外部接口的部分列在第四节。

---

## 一、本次新增/重写的文件

### 1. API 层（组件不写 URL）

| 文件 | 作用 |
|---|---|
| `src/api/sales.js` | `POST /sales/chat`，`reply/intent/options/courses/state/lead_saved/contact_masked/form` 全量适配 |
| `src/api/teaching.js` | `ask` / `askStream`（真实 SSE 用 `fetch` + `ReadableStream`，自行处理 chunk 边界与 `event: delta|done|error`）/ `conversations` / `messages` / `documentContent` / `feedback` |
| `src/api/practiceToken.js` | 练习服务独立 JWT：按 `externalId/userId/mobile` 隔离存储、兼容旧 key、401 只清练习 Token |
| `src/api/practice.js` | 独立 axios 实例；写操作超时 150s、读 30s；5 个 `/practice/**` 端点；`toNumberOrNull` 保证 **null ≠ 0** |
| `src/api/analytics.js` | `profile` / `trend` / `weaknesses`，`accuracy` 夹到 0~1 |
| `src/api/admin.js` | 5 个后台端点；`LEAD_STATUS_LABELS`；`phone_masked` 原样透传 |
| `src/api/courseSource.js` | 课程/视频来源切换：平台在线走 `platformApi`，否则走 Mock，统一转 snake_case |
| `src/config/endpoints.js` | 集中登记 `API_ENDPOINTS`（sales/teaching/practice/analytics/admin）+ 平台两个新端点 |

三套 Token 严格隔离：老师平台 `token` 头、本系统 `Authorization: Bearer`、练习服务独立 `Bearer`。互不复用实例、互不清除对方的凭证。

### 2. Mock（无后端也能演示全链路）

- `src/mocks/fixtures/{sales,teaching,practice,analytics,admin}.js` + `src/mocks/handlers/*`，键统一为 `module/action`，全部并入 `registry.js`。
- 练习 Mock 是**有状态**的：创建 → 详情 → 提交 → 历史 → 结果可完整走通；场景题固定返回 `manual_review`，用于验证「人工复核不按 0 分展示」。
- 销售 Mock 是四阶段状态机（方向 → 岗位 → 课程 → 留资），只回 `contact_masked`，课程卡不含价格与课时。
- 助教 Mock 覆盖 `grounded / not_found / degraded` 三态，`not_found` 时**不给 source_refs**。

### 3. 工具与组件

- `src/utils/practice.js`：45–120 分钟含边界校验、`formatScore`（null → `—`）、`overallRate` / `gradedRate`、`formatWarnings` 翻译、四题型分区（一~四固定编号）。
- `src/utils/practiceDraft.js`：草稿按 `practice_id` 落地，提交/切页清理。
- `src/utils/markdown.js`：无依赖 Markdown → 结构化 token（**无 `v-html`**），`[n]` 引用角标、`anchorize` 与后端同规则。
- `components/teaching/`：`InlineText`（token 渲染 + 引用点击 + quote 高亮）、`MarkdownBody`（代码块复制、标题挂锚点）、`SourceRefList`、`DocReader`（按 `reader_anchor` 定位，锚点失效时顶部快照兜底，不再白屏）。
- `components/practice/`：`CoursePicker`、`KnowledgePointPicker`（连续区间选择）、`ExistingSessionDialog`、`UnansweredSubmitDialog`、`QuestionSheet`（四题型 + 草稿 + 未作答确认）、`QuestionReview`、`ScoreBanner`、`PracticeTabs`。
- `components/analytics/TrendChart.vue`：SVG 手绘折线，**按日期间隔断线**（不补点、不连线），点半径随 `sample` 变化。

### 4. 页面与路由

| 路由 | 页面 | 说明 |
|---|---|---|
| `/teaching` | `TeachingView` | 三栏：课程/历史会话 · 答疑 · 课件溯源阅读 |
| `/practice` | → 重定向 `/practice/start` | 兼容旧侧边栏入口 |
| `/practice/start` | `PracticeStartView` | 选课程、选连续知识点、45–120 分钟校验、继续未完成会话 |
| `/practice/history`、`/exam/history` | `PracticeHistoryView` | 同一组件，靠 `meta.sessionType` 固定类型 + 服务端分页 |
| `/practice/session/:practiceId`、`/exam/session/:practiceId` | `PracticeSessionView` | 已提交会话直接跳结果页，不泄露答案 |
| `/practice/result/:practiceId`、`/exam/result/:practiceId` | `PracticeResultView` | 有 `manual_review` 时得分率按「已判分题目」算 |
| `/exam` | `ExamEntryView` | 只传 `summary`，不传 `course_document`；无摘要阻止创建 |
| `/analytics` | `AnalyticsView` | 三请求并行，失败互不影响；`chapter_title` 恒 null 时降级为「章节 ch_02」 |
| `/admin/leads`、`/admin/leads/:leadId` | `AdminLeadsView` / `AdminLeadDetailView` | 状态筛选走服务端；跟进只追加不覆盖，提交后重新拉详情 |
| `/admin/conversations`、`/admin/conversations/:id` | `AdminConversationsView` / `AdminConversationDetailView` | 按 `source` 过滤；详情按 `sequence_no` 升序，`source_refs` 折叠 |

同时调整：`AppHeader` 导航补「智能助教」；`Home` 三个能力入口指向真实路由并去掉「阶段 X 接入」占位标签；`AdminLayout` 面包屑与侧栏高亮支持详情页前缀匹配；`legacyRedirects` 去掉 `/teaching → learning`（现在是真实页面）。

### 5. 顺手修掉的问题

- `ScoreBanner.vue` 的 `type: [Number, null]` 是非法声明（`null` 不是构造函数），改为 `type: Number, default: null`。
- `DocReader.locate()` 直接调用 `container.scrollTo`，在无该 API 的环境会抛错并中断渲染，加了 `scrollTop` 兜底。

---

## 二、四份需求逐条对照

### 销售助手
- 开窗生成 `conversation_id`、关窗重开换新 ✅
- 按 `reply/options/courses/form` 渲染 ✅
- 只展示 `contact_masked`，不猜明文 ✅
- 课程卡不含价格课时 ✅
- 非流式，不做伪 SSE ✅

### 智能助教
- 三栏联动、窄屏可收起 ✅
- `?conversation_id=` 恢复历史与当时出处 ✅
- SSE 优先、失败降级同步接口 ✅
- 三态回答：`not_found` 不显示任何出处 ✅
- `[n]` 角标与出处卡片同一跳转逻辑 ✅
- `reader_anchor` 定位 + `quote` 高亮 + 锚点失效顶部快照 ✅
- 反馈 👍/👎 调 `/teaching/feedback` ✅

### 学情与后台
- `accuracy` 按 0~1 展示为百分比 ✅
- `chapter_title` 恒 null 降级 ✅
- `connectNulls: false` 语义（自绘 SVG 断线）✅
- `sample` 影响点大小 ✅
- `phone_masked` 直接展示 ✅
- 会话详情 `source_refs` 折叠展示（Q6）✅
- 空数据不显示 0%（Q1/Q5 的降级口径）✅

### 自主练习与章节考试
- 7 条路由 + 1 条结果别名 ✅（`/practice` 做重定向）
- 四题型、分区固定编号、草稿、未作答确认 ✅
- `warnings` 翻译（技术细节只在 dev 显示）✅
- 429/502/503 文案分支 ✅
- 每日限额（练习 2 / 考试 1）文案 ✅
- 90 分钟等边界与 45/120 含边界 ✅

---

## 三、验证结果

```
npm run test:run   →  22 个测试文件 / 236 个用例全通过
npm run build      →  ✓ built（229 modules，无告警级错误）
```

本轮新增/重写的测试：

- `tests/unit/utils/practice.spec.js`：时长边界、`null`≠0、`gradedRate` 分母、提交体、warnings 翻译。
- `tests/unit/utils/markdown.spec.js`：块级/行内 token、`<script>` 只当文本（确认无 `v-html`）、锚点规则。
- `tests/unit/views/teaching-view.spec.js`：三态回答 + 角标跳阅读面板 + quote 高亮。
- `tests/unit/components/sales-chat*.spec.js`：重写为真实交互链路（选项 → 课程卡 → 留资脱敏）。
- `tests/unit/app.smoke.spec.js`：新增 16 条整页冒烟（助教 / 练习 / 考试 / 学情 / 后台线索与会话）。
- `tests/unit/router/routes.spec.js`、`guards.spec.js`：同步新的路由名与重定向目标。

---

## 四、仍待后端/外部接口的部分（前端已就位，只差点亮）

| 功能 | 阻塞点 | 前端现状 |
|---|---|---|
| 所有业务接口 | `contexts/*/interface/router.py` 目前只有空 `router`，真实调用会 404 | 全部走 Mock 可完整演示；切 real 只需改模式 |
| 练习 P0 前提 | `app.state.practice_service` 装配 + 练习 Token 发放 | `ensurePracticeToken` 已实现，等后端发放 |
| 后台数据概览 `/admin/dashboard` | 无接口 | 仍为占位页 |
| 课程只读 / 题目管理 / 知识库 / FAQ / 运营分析 / 设置 / 监控 | 无接口或无归属 | 仍为占位页（菜单标注「未开放」） |
| 教师查看他人学情 | 后端仅允许本人，403 | 未做（按文档「本期不排期」） |
| 后台筛选条件写入 URL（Q7） | 需求侧未强制 | 采用页面内部状态，刷新不保留 |

---

## 五、注意事项

1. **不要对该仓库跑默认 prettier**：会按 80 列重排大量无关文件。
2. Mock 与真实模式共用同一套 adapter 形状，切换只改 `src/mocks/index.js` 的 `API_MODE`，页面代码不需要分支。
3. `phone_masked` 是后端脱敏值，**前端不要再打码一次**，否则会变成 `138**** ****`。
4. 人工复核题目一律显示「待人工复核」与 `—`，任何位置都不得折算成 0 分。
