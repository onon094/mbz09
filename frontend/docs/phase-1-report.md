# 阶段 1 交付报告

阶段：1 骨架｜分支：`feature/frontend`｜日期：2026-12-11｜数据库基线 v0.5

## 1. 完成项

| 项 | 状态 | 落点 |
|---|---|---|
| Vue 3 + Vite 骨架、Pinia、Router、Axios | 完成 | `src/main.js`、`src/api/client.js`、`src/router/` |
| 品牌统一为「码帮智 AI」（C-05） | 完成 | `index.html`、`AppHeader`、`AdminLayout`、`AppFooter`、README |
| 路由按使用场景重构（C-01） | 完成 | `src/router/routes.js` |
| 三套布局拆分 | 完成 | `src/layouts/{Student,Learning,Admin}Layout.vue` |
| 主题令牌与全局样式 | 完成 | `src/styles/{tokens,base,element,index}.css` |
| 公共组件：加载 / 空 / 错误 / 分页 / 权限包装 / 占位 | 完成 | `src/components/ui/*`、`guard/AccessGuard.vue`、`views/PendingView.vue` |
| Mock 开发机制（按 service 方法，不编造 URL） | 完成 | `src/mocks/*`、`VITE_API_MODE` |
| Axios 认证与错误归一、Bearer 可切 Cookie（C-06） | 完成 | `src/api/{authStorage,error,client}.js` |
| 角色与权限码 Mock 契约（G-10） | 完成 | `src/config/roles.js`、`src/stores/permissions.js` |
| 后台菜单按权限过滤 | 完成 | `src/config/adminMenu.js`、`AdminLayout` |
| 404 / 403 | 完成 | `src/views/{NotFound,Forbidden}.vue` |
| 路由守卫（登录、后台身份、权限码） | 完成 | `src/router/guards.js` |
| 关键单元测试 | 完成 | `tests/unit/**`，63 项通过 |
| dev / build 可用 | 完成 | 见第 5 节 |

## 2. 修改与新增文件

### 修改（M）
- `frontend/index.html`（标题、描述、theme-color）
- `frontend/package.json`（element-plus、vitest、@vue/test-utils、jsdom；test 脚本；移除不存在的 lint 脚本）
- `frontend/src/main.js`、`frontend/src/App.vue`（布局按路由切换）
- `frontend/src/router/index.js`（真实路由表 + 守卫 + 滚动行为）
- `frontend/src/api/index.js`（统一出口）
- `frontend/src/stores/{app,index}.js`
- `frontend/src/views/Home.vue`（重写：Hero、服务卡、课程空态、health 状态与重试）

### 删除（原有的、已被替代的骨架文件）
- `frontend/src/layouts/MainLayout.vue`（→ 三套布局）
- `frontend/src/views/PlaceholderView.vue`（→ `PendingView.vue`）
- `frontend/src/api/request.js`（→ `api/client.js`）
- `frontend/src/assets/main.css`（→ `src/styles/`）
- `frontend/src/components/.gitkeep`

### 新增（A）
- 配置：`frontend/vitest.config.js`、`frontend/.env.example`、`frontend/README.md`、`frontend/package-lock.json`
- API：`src/api/{client,authStorage,error,health}.js`
- Mock：`src/mocks/{index,registry,adapter}.js`、`handlers/health.js`、`fixtures/health.js`
- 路由：`src/router/{routes,guards,layout}.js`
- 状态：`src/stores/{auth,permissions,ui}.js`
- 配置数据：`src/config/{roles,adminMenu}.js`
- 布局：`src/layouts/{StudentLayout,LearningLayout,AdminLayout}.vue`
- 组件：`AppHeader.vue`、`AppFooter.vue`、`ui/{LoadingState,EmptyState,ErrorState,Pagination}.vue`、`guard/AccessGuard.vue`、`dev/MockRoleBar.vue`
- 页面：`src/views/{NotFound,Forbidden,PendingView}.vue`
- 样式：`src/styles/{tokens,base,element,index}.css`
- 测试：`tests/setup.js`、`tests/unit/{config/roles,stores/auth,api/error,api/mock-adapter,api/client,router/routes,router/guards,components/states,app.smoke}.spec.js`
- 文档：`frontend/docs/{api-mapping,api-gaps,phase-0-audit,phase-1-report}.md`

## 3. 页面路由（阶段 1 实际可访问）

| 路由 | 组件 | 说明 |
|---|---|---|
| `/` | `Home.vue` | 已实现：Hero、能力卡、课程空态、服务状态（health 真实/Mock） |
| `/courses`、`/courses/:courseId` | `PendingView` | 阶段 2 |
| `/login`、`/register` | `PendingView` | 阶段 3 |
| `/account`、`/account/bind` | `PendingView` | 阶段 3（需登录） |
| `/learning`、`/learning/:courseId/:videoId` | `PendingView` | 阶段 4（后者用三栏布局） |
| `/practice`、`/exam`、`/practice/history`、`/exam/history`、`/practice/:id/answer`、`/practice/:id/result` | `PendingView` | 阶段 5 |
| `/analytics` | `PendingView` | 阶段 6 |
| `/admin`、`/admin/dashboard`、`/admin/{users,roles,courses,questions,leads,conversations}` | `PendingView` | 阶段 7（需后台身份 + 权限码） |
| `/admin/{knowledge,faq,analytics,settings,monitor}` | `PendingView` | 阶段 9，菜单标「未开放」 |
| `/admin/login` | `PendingView` | 阶段 7，空白布局 |
| `/403` | `Forbidden.vue` | 已实现 |
| 其他 | `NotFound.vue` | 已实现 |

旧路径重定向：`/sales → /`、`/teaching → /learning`、`/paper → /practice`、`/grading → /practice/history`。

## 4. 接口状态

| 接口 | 状态 |
|---|---|
| `GET /api/v1/health` | real，可联调（Mock 模式下返回虚构 fixture） |
| `GET /api/v1/health/ready` | real，可联调（Mock 含 503 错误场景） |
| 其余业务接口 | blocked，全部 Mock，键为 `module/action`，代码中未出现任何编造的业务 URL |
| 老师平台 4 个地址 | external-blocked，前端不直连 |

历史端点 `/papers`、`/grading/*`、`/practice/mistakes` 未使用（C-03）。

## 5. 实际执行的命令与结果

```text
npm install                                   → added 169 packages
npm run test:run                              → 9 files / 69 tests passed
npm run build                                 → ✓ built in 1.39s
                                                dist/index.html 0.55 kB
                                                dist/assets/index-*.css 26.23 kB (gzip 5.27 kB)
                                                dist/assets/index-*.js 192.31 kB (gzip 73.01 kB)
npm run dev                                   → http://localhost:5173 返回 200；验证后已停止进程
```

测试覆盖：角色权限映射、Mock 会话与真实会话隔离、错误归一（401/403/404/429/超时/网络）、Mock 适配器（状态码、错误体、未注册 key、模块开关）、路由表完整性、布局解析、守卫跳转（游客/学员/教师/销售/管理员/旧路径/404）、公共组件（加载/空/错/分页/权限包装）、整页挂载冒烟（首页状态、404、后台菜单过滤、学习三栏）。

未执行：E2E（Playwright 未引入）、真实接口联调（后端业务端点为 0）、真实支付/真实课程（无授权契约）。

## 6. 遗留问题

1. 业务页面仍为占位，需按阶段 2–7 逐个替换；这是既定节奏，非缺陷。
2. `/admin/login`、`/login` 尚无表单；阶段 3、7 实现，Mock 身份通过左下角「演示身份」切换。
3. Mock 权限码为临时契约，后端公布正式码值后需改 `config/roles.js` 或加 adapter 映射（G-10）。
4. 认证载体最终形态待后端确认（G-12）；当前 Bearer，`VITE_AUTH_MODE=cookie` 可切换。
5. 429 无正式错误码，前端按 HTTP 状态兜底（G-11），待组长定稿。
6. Element Plus 已在 `package.json`，但阶段 1 未全局注册（避免学员端首包多 300 kB+），阶段 7 按需引入。
7. 本地 `.workbuddy/`（工作区记忆）为未跟踪文件，不应提交；根 `.gitignore` 由组长维护，前端未改。

## 7. 下一阶段建议（阶段 2）

1. 先建 `api/courses.js`、`api/sales.js` 与 `adapters/course.js`，Mock 按 `courses/list`、`courses/categories`、`courses/detail` 键注册。
2. 实现 `/courses` 分类 + 搜索 + 分页（用已建 `Pagination`），`/courses/:courseId` 详情与购买/学习状态分支。
3. 首页替换课程骨架为真实卡片（Mock），保留空态与错误态。
4. 接入全站 `SalesChatWidget` 外壳（仅公开页可见，后台不显示）。
5. 需组长确认：课程列表字段最小集（G-04）与外部接口核验进度。
