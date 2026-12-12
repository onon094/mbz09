# 范围调整报告：取消注册登录与支付，只做智能体

日期：2026-12-11｜分支：`feature/frontend`｜范围：仅 `frontend/`

## 1. 决策与口径

| 事项 | 调整前 | 调整后 |
|---|---|---|
| 账号 | 本地注册 + 原平台登录 + 账号绑定三套流程 | **只有一套**：用老师平台已授权账号登录 |
| 绑定 | `/account/bind` 页面与 `external_bound` 状态 | 取消（无「未绑定」中间态） |
| 支付 | 课程详情 → 购买 → 跳转原平台 → 回查权益 | 取消（购买与支付完全留在老师平台） |
| 课程浏览 | `/courses`、`/courses/:id` | 取消（旧地址重定向到 `/learning`） |
| 后台用户/角色 | `/admin/users`、`/admin/roles` + `user:*`、`role:*` 权限码 | 取消（账号由老师平台授权，本平台不管用户） |
| 智能体 | 与上述流程混在一起 | 独立成主线，四个能力 |
| 老师平台接口 | 前端不直连 | **仍然不直连**，经后端代理；端点待后端定稿 |

## 2. 删除的功能与代码

**路由**：`/register`、`/account/bind`、`/courses`、`/courses/:courseId`（改为重定向）、`/admin/login`、`/admin/users`、`/admin/roles`。

**权限码**：`user:read`、`user:write`、`role:read`、`role:write`（`config/roles.js` 由 15 个收敛为 11 个）。

**后台菜单**：删除「用户管理」「角色权限」两项；会话与线索合并为「智能体会话」组。

**状态与函数**：`authStore` 的 `mockRole` 双轨、`setMockRole`、`isBound`；`authStorage` 的 `getMockRole/setMockRole`；页面中的注册按钮、绑定菜单项、课程中心导航与页脚链接、首页推荐课程骨架与「免费注册」文案。

**文案**：「学员端」→「学习端」，「我的学习」→「我的课程」，「未绑定角色」→ 角色标签。

## 3. 新增与改造

**新增**

- `src/config/endpoints.js`：认证端点集中配置（`/auth/login`、`/auth/me`、`/auth/logout` 为待后端确认的默认值，可被 `VITE_AUTH_*` 覆盖）。
- `src/api/auth.js`：`authApi.login/profile/logout` + `adaptLogin`（兼容 `access_token|token`、`user|data.user` 两种响应形状；缺 token 时明确报 `UPSTREAM_ERROR`）。
- `src/mocks/handlers/auth.js`：Mock 登录（校验错误 400、凭据错误 401、成功签发带 `mock.` 前缀的 token）、`me`、`logout`。
- `src/views/LoginView.vue`：唯一登录入口，两栏设计；Mock 模式展示演示凭据与四个快捷身份。

**改造**

- `stores/auth.js`：统一为 `token + user` 单链路，新增 `login / restore / logout / applyMockLogin`；`isMockSession` 改为按 `mock.` 前缀判定，与真实会话互不混用。
- `router/guards.js`：后台未登录统一回 `/login`（带 `backoffice=1`），删除后台专用登录路由。
- `views/Home.vue`：改为「智能体」叙事——四个智能体卡片 + 账号与数据边界（本平台负责 / 留在老师平台）+ 平台状态；删除课程推荐与购买相关文案。
- `components/layout/AppHeader.vue`：导航改为 首页 / 我的课程 / AI 练习 / 章节考试 / 学情分析；未登录只显示「原平台账号登录」。
- `components/dev/MockRoleBar.vue`：改为调用 `applyMockLogin`，不再维护独立 mock 状态。

## 4. 登录实现说明（重要）

真实登录**目前不可用**，这是刻意的：本系统后端还没有认证端点。

- 前端请求 `POST /api/v1/auth/login`（默认值），由后端校验原平台账号并换发本地 token。
- 若后端未实现，请求以 404 失败，登录页展示错误，**不会**回退 Mock、也不会假装成功。
- 后端给出正式路径后，只改 `src/config/endpoints.js` 或 `VITE_AUTH_*`，页面零改动。
- 前端不直连 `mbz-edu.cn`：跨域、凭证与授权都不允许，原平台凭证由后端管理。

Mock 模式下完整流程可用：登录页显示演示账号与「以某身份进入」按钮，登录失败分支也有断言覆盖。

## 5. 验证结果

```text
npm run test:run  → 9 files / 79 tests passed
npm run build     → ✓ built in 1.50s
                    dist/index.html                0.55 kB (gzip 0.45)
                    dist/assets/index-*.css        29.85 kB (gzip 5.73)
                    dist/assets/index-*.js        198.66 kB (gzip 75.50)
```

新增/更新的断言：

- 登录成功建立会话、错误凭据返回 401、空输入返回 400；
- Mock 演示身份 token 前缀隔离、真实模式下演示身份无效；
- `restore` 有效/失效两条路径；
- `/register`、`/account/bind` 已不可达（404），`/courses` 重定向到 `/learning`；
- 登录只有一个入口且为空白布局；
- 后台菜单不含「用户管理」「角色权限」，教师看不到客户线索；
- 首页不含课程推荐与注册入口，登录页无注册表单。

## 6. 遗留

1. 真实登录等后端端点（G-01/G-02）；当前仅 Mock 可用。
2. `/account` 仍为占位，后续只展示「原平台授权账号信息」，不做改密码/绑定。
3. `roles` 取值仍为前端临时契约，后端定稿后经 adapter 映射。
4. 阶段计划文档（`docs/前端分阶段开发计划_WorkBuddy.md`）中仍写着注册/绑定/购买，属于组长维护的公共文档，前端未修改；以本报告与 `README.md` 为准。
