# 前端 API 映射表（阶段 0 审计产出）

版本：0.1｜2026-12-11｜分支 feature/frontend｜数据库基线 v0.5

> 本文只记录**有出处的接口**。凡未在仓库 docs/ 或老师提供地址中确认的路径、方法、请求体、响应体，一律标记为 blocked/待核验，**不写入本表作为调用依据**，也不在前端代码中编造。
>
> 状态定义：
> - `real`：仓库已实现、可直接联调。
> - `contract-only`：契约已冻结（格式/约定），但端点未实现，前端不可发真实请求。
> - `external-blocked`：依赖老师平台，地址已知但方法/参数/鉴权未核验。
> - `blocked`：后端端点未实现，前端仅能 Mock。
> - `not-open`：二三期功能，仅保留入口。

## 1. 后端已实现端点（real）

出处：`api/routes/health.py`、`api/main.py`、`docs/api-contract.md` §3。

| 方法 | 路径 | 响应 | 前端用途 |
|---|---|---|---|
| GET | `/api/v1/health` | `{"status":"ok","app":"mabangzhi-ai-platform","version":"0.1.0","env":"dev"}` | 顶部/后台健康状态、联调自检 |
| GET | `/api/v1/health/ready` | 200 `{"status":"ready","checks":{"db":"ok","redis":"ok\|disabled"}}`／503 `{"status":"not_ready",...}` | 联调前置检查 |

现有五个业务 Router 前缀已注册但**零端点**（已核对 `contexts/*/interface/router.py`，无任何 `@router.get/post`）：
`/api/v1/practice`、`/api/v1/sales`、`/api/v1/teaching`、`/api/v1/analytics`、`/api/v1/admin`。
空 Router 不产生可调用接口，因此业务页面阶段必须走 Mock。

## 2. 已冻结的通用约定（contract-only，可直接按此实现前端基础设施）

出处：`docs/api-contract.md` §1/§2/§5。

| 约定 | 内容 | 前端落点 |
|---|---|---|
| Base URL | `/api/v1`（`VITE_API_BASE` 可覆盖） | `src/api/client.js` |
| 认证 | `Authorization: Bearer <access_token>`；身份由后端验签，前端自报身份无效 | 请求拦截器 |
| 分页 | `?page=1&page_size=20`，`page_size ≤ 100`；响应 `{items, page, page_size, total}` | 统一分页组件/适配器 |
| 成功响应 | 直接返回业务对象，不套 envelope | service 层直接返回 |
| 错误体 | `{code, message, details, request_id}`；code ∈ VALIDATION_ERROR(422)/UNAUTHORIZED(401)/FORBIDDEN(403)/NOT_FOUND(404)/CONFLICT(409)/UPSTREAM_ERROR(502)/INTERNAL_ERROR(500) | `api/error.js` 映射，按 code 分支，不解析 message |
| 限流 | 429 需前端提示与退避（错误 code 枚举未含 429，见 api-gaps G-11） | 拦截器 |
| 时间 | ISO 8601 UTC 存储，UTC+8 展示 | `utils/datetime.js` |
| 追踪 | `X-Request-Id` 请求/响应头 | 错误上报上下文 |
| 幂等 | 写操作可选 `Idempotency-Key` | 提交类接口预留 |
| SSE | `event: delta` / `event: done`，前端用 `fetch + ReadableStream`，不用 axios | `api/stream.js`（仅后端确认支持时启用） |

## 3. 业务能力 → 页面映射（全部 blocked，Mock 开发）

说明：本表「能力组」是前端 service 方法分组，**不是 URL**。对应 HTTP 路径须等后端实现后由 OpenAPI 提供，届时补入第 4 节。

| 能力组.service | 能力 | 契约出处 | 主要消费者页面 | 负责人 | 状态 |
|---|---|---|---|---|---|
| `auth.login` | 本地登录 | 自定（api-contract §4 仅历史规划） | /login、/admin/login | 组长协调组员4 | blocked |
| `auth.loginExternal` | 原平台账号登录映射 | 任务书 §3.1 login | /login | 组长协调组员4 | external-blocked |
| `auth.register` | 本地/双端注册 | 任务书 §4 | /register | 组长协调组员4 | blocked |
| `auth.me` | 当前用户+角色权限 | 自定 | /account、全站用户菜单 | 组长协调组员4 | blocked |
| `auth.bind` | 账号绑定/授权状态 | 任务书 §4 | /account/bind | 组长协调组员4 | blocked |
| `auth.logout` / `auth.refresh` | 登出/续期 | 自定 | 全站 | 组长协调组员4 | blocked |
| `courses.categories` | 课程分类 | 数据库 v0.5 §五 getAllSubject | /courses、首页 | 组长(外部适配) | external-blocked |
| `courses.list` | 课程分页/搜索筛选 | getFrontCourseList | /courses、/admin/courses | 组长(外部适配) | external-blocked |
| `courses.detail` | 课程详情/购买入口 | 待核验 | /courses/:courseId | 组长(外部适配) | external-blocked |
| `courses.chapters` / `courses.videos` | 章节、视频、知识点 | 数据库 v0.5 §五（待核实接口） | /learning/:courseId/:videoId | 组员3/组长 | external-blocked |
| `courses.enrolled` | 已购课程/权益 | FR-010/FR-036 待核实 | /learning、/practice、/exam | 组长(外部适配) | external-blocked |
| `courses.progress` | 学习进度读/写 | FR-022 写入能力另核验 | 视频学习页 | 组长(外部适配) | external-blocked |
| `practice.create` | 练习/考试会话生成 + 每日限额 | 数据库 v0.5 practice_session | /practice、/exam | 组员1 | blocked |
| `practice.detail` | 会话题目（不含参考答案） | 数据表调用说明 §6 | /practice/:id/answer | 组员1 | blocked |
| `practice.submit` | 提交作答（幂等） | 同上 | 作答页 | 组员1 | blocked |
| `practice.result` | 成绩/逐题反馈/参考答案 | 同上 | /practice/:id/result | 组员1 | blocked |
| `practice.history` | 历史（区分 practice/chapter_exam） | 同上 | /practice/history、/exam/history | 组员1 | blocked |
| `sales.chat` | 客服会话（source=sales） | conversation_message；任务书 §3.3 | 全站悬浮客服 | 组员2 | blocked |
| `sales.leads` | 留资提交 | crm_lead | 客服内表单 | 组员2 | blocked |
| `teaching.chat` | 当前课程助教（source=teaching） | 同上 | 视频学习页右栏 | 组员3 | blocked |
| `teaching.sources` | 引用溯源 source_refs | 数据表调用说明 §5 | 助教消息引用 | 组员3 | blocked |
| `analytics.profile` | 掌握度画像 | FR-022–024 实时聚合 | /analytics | 组员4 | blocked |
| `analytics.trend` | 章节趋势 | 同上 | /analytics | 组员4 | blocked |
| `analytics.weakPoints` | 薄弱章节+建议 | 同上 | /analytics | 组员4 | blocked |
| `admin.users` / `admin.roles` | 本地用户与角色 | sys_user 等四表 | /admin/users、/admin/roles | 组员4 | blocked |
| `admin.questions` | 题目上下架（active/deprecated） | practice_question | /admin/questions | 组员4 | blocked |
| `admin.leads` | 线索列表/跟进历史 | crm_lead.follow_up_history | /admin/leads | 组员4 | blocked |
| `admin.conversations` | 会话查询与溯源 | conversation_message | /admin/conversations | 组员4/组长 | blocked |
| `admin.dashboard` | 后台概览统计 | 无 | /admin/dashboard | 组员4 | blocked |
| `admin.courses` | 外部课程只读 | getFrontCourseList | /admin/courses | 组长(外部适配) | external-blocked |
| `conversation.history` | 会话历史分页 | ConversationStore（无 HTTP 端点） | 客服/助教历史 | 组长 | blocked |
| `knowledge.*` / `faq.*` / `settings` / `monitor` | 二三期 | knowledge_document | /admin/knowledge 等 | 组员3/组员4 | not-open |

## 4. 老师平台接口（external-blocked，全部待核验）

出处：任务书 §3.1；契约已于 2026-12-11 实测核验（见 api-gaps G-16）。

| 能力 | 地址 | 实测状态 | 前端处理 |
|---|---|---|---|
| 原平台登录 | `/educenter/member/login` | **POST**，body `{mobile,password}`，返回 `data.token` | **已直连**（`api/platform.js`） |
| 用户信息 | `/educenter/member/getMemberInfo` | **GET**，头 `token`；未登录 `userInfo:null` | **已直连** |
| 分页课程 | `/eduservice/coursefront/getFrontCourseList/{page}/{size}/{subjectId}` | **POST**，`{current,total,pages,size,items}` | **已直连**（`subjectId` 传 `undefined` 取全部） |
| 登录凭证 | `/educenter/member/loginCredentials` | 需参数，直连返回 500；语义未定 | 不使用 |
| 章节 / 视频 / 进度 / 分类 | 无地址 | 平台未提供 | 界面显示「待接入」，不伪造 |

**接入方式**：平台已返回 `Access-Control-Allow-Origin: *` 并允许 `token` 与 `content-type` 头，
因此浏览器可直连，无需本系统后端代理。凭证是请求头 `token`（不是 Authorization Bearer），
由 `api/platformClient.js` 统一注入，与面向本系统后端的 `api/client.js` 完全隔离。
后端若要求改由本系统代理，只需把 `VITE_PLATFORM_DIRECT` 设为 `false`，页面无需改动。

## 5. 页面 ↔ 接口矩阵

| 页面 | 路由 | 依赖能力组 | 后端状态 | Mock 可开发 |
|---|---|---|---|---|
| 首页 | `/` | `courses.list`、`sales.chat`、`health` | external-blocked / real | 是 |
| 课程中心 | `/courses` | `courses.categories`、`courses.list` | external-blocked | 是 |
| 课程详情 | `/courses/:courseId` | `courses.detail`、`courses.enrolled` | external-blocked | 是 |
| 登录 | `/login` | `auth.login`、`auth.loginExternal` | blocked | 是 |
| 注册 | `/register` | `auth.register` | blocked | 是 |
| 账号绑定 | `/account/bind` | `auth.bind` | blocked | 是 |
| 我的学习 | `/learning` | `courses.enrolled`、`courses.progress` | external-blocked | 是 |
| 视频学习 | `/learning/:courseId/:videoId` | `courses.chapters`、`courses.videos`、`courses.progress`、`teaching.chat` | external-blocked / blocked | 是 |
| 自主练习 | `/practice` | `courses.enrolled`、`practice.create` | external-blocked / blocked | 是 |
| 章节考试 | `/exam` | `courses.enrolled`、`practice.create` | external-blocked / blocked | 是 |
| 作答 | `/practice/:practiceId/answer` | `practice.detail`、`practice.submit` | blocked | 是 |
| 成绩 | `/practice/:practiceId/result` | `practice.result` | blocked | 是 |
| 练习历史 / 考试历史 | `/practice/history`、`/exam/history` | `practice.history` | blocked | 是 |
| 学情分析 | `/analytics` | `analytics.*` | blocked | 是 |
| 个人中心 | `/account` | `auth.me`、`auth.bind` | blocked | 是 |
| 管理登录 | `/admin/login` | `auth.login`（本地工作人员） | blocked | 是 |
| 管理布局 | `/admin` | `auth.me`（RBAC） | blocked | 是 |
| 后台概览 | `/admin/dashboard` | `admin.dashboard` | blocked | 是 |
| 后台用户/角色 | `/admin/users`、`/admin/roles` | `admin.users`、`admin.roles` | blocked | 是 |
| 后台课程（只读） | `/admin/courses` | `admin.courses` | external-blocked | 是 |
| 后台题目 | `/admin/questions` | `admin.questions` | blocked | 是 |
| 后台线索 | `/admin/leads` | `admin.leads` | blocked | 是 |
| 后台会话 | `/admin/conversations` | `admin.conversations` | blocked | 是 |
| 二三期入口 | `/admin/knowledge`、`/admin/faq`、`/admin/analytics`、`/admin/settings`、`/admin/monitor` | 无 | not-open | 仅占位 |

## 6. Mock 机制约定（避免编造 URL）

`mocks/` 以 **service 方法名** 为键返回 fixture，不落地虚构 HTTP 路径：

```js
// mocks/handlers/auth.js —— 键是服务方法，不是 URL
export const authMock = {
  login: async ({ username }) => ({ access_token: 'mock-token', user: {...} }),
}
```

`VITE_API_MODE=mock|real`（**默认 real**，2026-12-14 起；Mock 必须显式声明）在 `api/client.js` 装配时选择真实 axios 实例或 mock 适配器：

> ⚠️ 默认值为什么是 real：变量缺省时若默认 mock，`authApi.login` 声明了 `mockKey: 'auth/login'`
> 就会被 Mock 适配器接管，只认 `demo` / `mock1234`，**真实老师平台账号必然 401 且请求不到后端**。
> 事故记录见 `docs/协同申请/问题修复报告_分模块_2026-12-14.md` §7.1 L2。
- mock 模式下请求不发出，URL 仅作占位，**不写入契约文档、不被真实模式复用**；
- real 模式失败一律抛错，**禁止自动回退 mock**；
- 生产构建（`vite build`）默认 real，并禁止 mock 认证/支付/权益分支。

## 7. 阶段 8 联调顺序（按契约就绪度）

`health`（现在可联调）→ 公开课程/分类 → 认证与绑定 → 权益与视频 → AI 会话 → 练习/学情 → 后台。
每一级必须先拿到后端 OpenAPI 中的真实 method/path/请求/响应，再改 `api/` 与 `adapters/`；未就绪项保持 blocked 并记入 api-gaps。
