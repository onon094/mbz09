# 码帮智 AI · 前端

Vue 3 + Vite + JavaScript（无 TypeScript）、Vue Router 4、Pinia 2、Axios、Element Plus（管理后台按需引入）。

学习端为自定义 UI，视觉为浅色、蓝紫主色（`#4F46E5`）、青绿表示学习成功状态。沿用老师平台已授权 Logo 的文字标识，不复制原平台界面。

## 当前范围（已收敛）

**不做**：本地注册、账号绑定、找回密码、课程浏览、订单、支付、用户与角色管理。
**只做**：用老师平台已授权账号登录后，围绕已授权课程提供智能体能力。

| 归属 | 内容 |
|---|---|
| 老师平台 | 账号注册与密码、课程分类/详情/视频、订单支付、课程权益、学习进度主数据 |
| 本平台 | 智能客服会话与线索、课程助教、AI 出题/作答/判分、学情分析、AI 业务后台 |

登录**只有一个入口**（`/login`），直接使用老师平台的手机号与密码：前端调用平台登录接口拿到平台签发的 `token`，后续请求以请求头 `token` 携带。本平台不注册账号、不保存密码。

课程列表同理，实时读取平台 `getFrontCourseList` 的真实数据（当前 38 门、分页 4 页）。

## 快速开始

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173，默认直连老师平台真实接口
npm run build        # 生产构建
npm run test         # Vitest watch
npm run test:run     # 单次运行
```

开发模式下 `/api` 由 Vite proxy 转发到 `VITE_API_TARGET`（默认 `http://localhost:8000`），仅用于本系统后端；老师平台接口走完整 URL 直连。

平台已开放 CORS，浏览器可直连，无需代理。若希望改由本系统后端代理，把 `VITE_PLATFORM_DIRECT` 设为 `false`。

**离线演示**：`VITE_PLATFORM_MODE=mock` 可切回本地 Mock 数据（不访问外网），自动化测试固定使用该模式。

## 环境变量

复制 `.env.example` 为 `.env.local`（已被 `.gitignore` 忽略，禁止提交任何密钥）。

| 变量 | 说明 |
|---|---|
| `VITE_API_MODE` | `mock`（默认）/ `real`。生产构建强制 `real`，代码层面无法回退 |
| `VITE_MOCK_MODULES` | 按模块切换 Mock，如 `sales,teaching`；留空表示全量 Mock |
| `VITE_API_BASE` | 接口前缀，默认 `/api/v1` |
| `VITE_API_TARGET` | 开发代理目标 |
| `VITE_AUTH_MODE` | `bearer`（默认）/ `cookie`（后端支持 HttpOnly Cookie 后切换） |
| `VITE_TOKEN_PERSIST` | `false` 时 token 仅存内存 |
| `VITE_AUTH_LOGIN_PATH` | 原平台登录映射端点，默认 `/auth/login`（后端定稿前为待确认值） |
| `VITE_AUTH_PROFILE_PATH` | 当前用户端点，默认 `/auth/me` |
| `VITE_AUTH_LOGOUT_PATH` | 登出端点，默认 `/auth/logout` |
| `VITE_LEARNING_COURSES_PATH` | 我的课程列表代理端点，默认 `/learning/courses` |
| `VITE_LEARNING_COURSE_PATH` | 课程详情代理端点，默认 `/learning/courses/:courseId` |

端点集中在 `src/config/endpoints.js`，后端给出正式路径后只改该文件或上述变量，页面无需改动。

## 目录

```text
src/
  api/           client.js（唯一 Axios）、auth、learning、authStorage、error、health
  components/    layout / ui / guard / dev / learning / sales 公共与业务组件
  config/        endpoints（认证与课程端点）、roles（角色与权限码）、adminMenu（后台菜单）
  layouts/       StudentLayout / LearningLayout / AdminLayout
  mocks/         adapter、registry、handlers、fixtures
  router/        routes（按场景划分）、guards、layout 解析
  stores/        app、auth、learning、permissions、ui
  styles/        tokens、base、element（主题变量）
  utils/         datetime（UTC 存储、UTC+8 展示、时长格式化）
  views/         页面；learning/ 下为我的课程与课程详情
tests/unit/      单元测试
docs/            api-mapping.md、api-gaps.md、范围调整与阶段报告
```

## 路由与布局

按**使用场景**划分，与后端 Context / API 路径解耦：

- 学习端 `StudentLayout`：`/`、`/learning`、`/learning/:courseId`、`/practice`、`/exam`、`/analytics`、`/account`
- 视频学习 `LearningLayout`（三栏，移动端切面板）：`/learning/:courseId/:videoId`
- 管理后台 `AdminLayout`：`/admin/*`（概览、会话、线索、课程只读、题目、知识库、FAQ、分析、设置、监控）
- 登录 `LoginView`：`/login`，空白布局；后台未登录也回该页
- 旧路径仅重定向：`/sales → /`、`/teaching → /learning`、`/paper → /practice`、`/grading → /practice/history`、`/courses → /learning`、`/courses/:courseId → /learning/:courseId`
- `/403` 权限不足、`:pathMatch(.*)*` → 404

出题与批改不作为独立前端模块，统一在练习/考试流程内呈现。

## 两套数据源（不要混淆）

| 数据源 | 用途 | 判定开关 | 客户端 |
|---|---|---|---|
| 老师平台（直连） | 登录、当前用户、课程列表 | `VITE_PLATFORM_MODE=live`（默认） | `src/api/platformClient.js` |
| 本系统后端 | 练习、考试、学情、后台、会话 | `VITE_API_MODE` | `src/api/client.js` |

两者刻意分开：平台用请求头 `token`，本系统后端用 `Authorization: Bearer`。
混用会把平台凭证发给本系统后端，因此不共用实例。

## Mock 机制（用于尚未接入的后端模块）

1. 页面只调用 `src/api/*` 的 service；service 显式声明 `mockKey`（`module/action`）。
2. `src/mocks/handlers/*` 按 `mockKey` 返回 fixture，**不以 URL 为键**，避免编造接口路径。
3. `src/api/client.js` 在 `mockKey` 命中时替换为 Mock 适配器，未命中则走真实请求。
4. real 模式失败直接抛错，**不会**自动回退 Mock。生产构建 `API_MODE` 恒为 `real`。

Mock 登录签发的 token 带 `mock.` 前缀，与真实 token 可区分；测试环境固定 `VITE_PLATFORM_MODE=mock`，用例不访问外网。

新增 Mock：在 `handlers/` 加处理函数并在 `registry.js` 合并，fixture 明显标注虚构数据。

## 权限（前端展示层临时契约）

角色：`student` / `teacher` / `sales` / `admin`；游客是未登录状态，不是数据库角色。
权限码为 `resource:action`，只覆盖 AI 业务（`course/question/knowledge/lead/conversation/analytics/system`），定义在 `src/config/roles.js`。

前端权限只控制菜单、路由与按钮展示；真实权限由后端校验。演示身份切换仅在 `VITE_PLATFORM_MODE=mock` 时可用，直连平台时不渲染。

## 当前状态

- 可用：三套布局、主题、路由守卫、404/403、加载/空/错误态、分页、Mock 装配、Axios 认证与错误归一、原平台账号登录（Mock 全链路可用）。
- 阶段 2 已交付：首页（四个智能服务入口）、我的课程、课程详情、智能客服悬浮窗基础版。
- 课程数据经 `learningApi` 归一（snake_case → 前端模型），组件只消费前端模型，不猜测外部字段。
- 唯一可联调真实接口：`GET /api/v1/health`、`GET /api/v1/health/ready`。
- 真实登录与课程代理依赖后端提供 `/auth/*`、`/learning/*` 端点（当前为待确认默认值），真实模式会以 404 失败并明确提示，不会静默降级。
- 智能客服在 Mock 模式用本地演示回复并标注「演示会话」；real 模式禁用输入并提示接口未接入，不伪造能力。
- 其余业务页面为 `PendingView` 占位，按阶段 3–7 逐步替换；接口缺口见 `docs/api-gaps.md`。
- 本分支不实现后端代理、不修改后端代码；老师平台接口一律经后端代理后消费。
