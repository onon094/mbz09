# 管理后台前端（admin）

独立于 `frontend/` 主应用的后台前端，只调用 `contexts/admin_console` 与 `contexts/learning_analytics` 的接口。

- 技术栈：Vue 3 + Vite 5 + Vue Router + Pinia + Element Plus + axios
- 端口：**5174**（主应用是 5173，互不影响）
- 代理：`/api` → `http://localhost:8000`（可用 `VITE_API_TARGET` 覆盖）

## 快速开始

```bash
cd frontend/admin
npm install
npm run dev        # http://localhost:5174
npm run build      # 产物在 dist/
```

后端需先启动：

```bash
# 仓库根目录
python run.py            # 或 python -m uvicorn api.main:app --port 8000
```

## 首次使用必须先初始化权限

后台所有接口都要权限码，而 `sys_role_permission` 初始为空，**未初始化时全部返回 403**。

```bash
# 1. 用老师平台账号登录一次后台，拿到本地 user_id
#    登录后访问 /api/v1/auth/me 可看到 user_id
# 2. 写入角色与权限
python -m contexts.admin_console.scripts.seed_rbac --user-id <上一步的 user_id> --dry-run
python -m contexts.admin_console.scripts.seed_rbac --user-id <上一步的 user_id>
# 3. 重新登录（或刷新页面）使 /auth/me 返回新的 permissions
```

执行后该账号会获得 `role_code=admin` 及 9 个后台权限码。

## 权限码（与后端 `application/authorize.py` 一一对应）

| 权限码 | 控制 |
| --- | --- |
| `admin:lead:read` | 线索列表 / 详情 |
| `admin:lead:follow` | 「添加跟进」按钮 |
| `admin:conversation:read` | 会话列表 / 详情 |
| `admin:question:read` | 题目查看 |
| `admin:document:read` | 课件列表 |
| `admin:document:index` | 上传课件 / 触发重建 |
| `admin:practice:read` | 练习记录（页面未做） |
| `admin:user:read` | 用户 / 角色列表 |
| `admin:user:write` | 改状态 / 分配角色 |
| `admin:student:read` | 查看他人学情（供学情页使用） |

前端 `src/stores/auth.js` 里的 `PERMISSIONS` 与服务端保持同步；改名时两边一起改。

## 页面（第一版）

| 路由 | 页面 | 说明 |
| --- | --- | --- |
| `#/login` | 登录 | 走 `/auth/login`（老师平台账号） |
| `#/leads` | 线索列表 | 筛选、分页、跳详情 |
| `#/leads/:id` | 线索详情 | 跟进历史 + 添加跟进（需 `admin:lead:follow`） |
| `#/conversations` | 会话列表 | **来源必填**（后端约束） |
| `#/conversations/:id` | 会话详情 | 消息按序号升序、可展开溯源 |
| `#/documents` | 课件与知识库 | 上传 `.md`、增量/全量重建、轮询状态 |
| `#/analytics` | 学情分析 | 输入学员 ID：画像卡片 + 趋势折线（ECharts）+ 薄弱点 |
| `#/questions` | 题目查看 | 只读（上下架未开放） |
| `#/users` | 用户管理 | 改状态、分配角色 |
| `#/roles` | 角色权限 | 查看角色与权限码 |
| `#/forbidden` | 无权限 | 权限缺失时的兜底页，含初始化提示 |

## 几个刻意的设计

1. **上传与重建分离**
   `POST /admin/documents/upload` 只落盘并立即返回；前端随后调 `/documents/rebuild` 并轮询 `kb-status`。
   这样避免"上传等重建跑完"造成 60 秒 HTTP 超时。

2. **会话来源必填**
   后端按来源授权（不能自动升级为全来源权限），因此列表页固定要求选择 `sales` / `teaching`。

3. **403 有专门提示**
   权限未初始化时后端也返回 403，提示语里带上"请先执行权限初始化"，避免误判为系统故障。

4. **删除用户 = 禁用**
   `sys_user` 被 `practice_session`、`crm_lead` 等外键引用，硬删会失败，所以页面只提供「禁用/启用」。

5. **学情趋势图遵守后端口径**
   - `xAxis.type = 'time'`，`connectNulls: false`：只连真实作答的日期，**不补 0**（补 0 会把"没做题"画成"考砸了"）
   - 点的大小 = `sqrt(sample)`，让"做 1 题"和"做 20 题"在视觉上可区分
   - `chapter_title` 后端恒为 `null`，页面上用 `章节 {chapter_id}` 降级展示

## 后续（第二版）

- FAQ 管理（等 sales 提供 `/sales/faqs`）
- 审计日志（等后端补 `/admin/audit-logs`）
- 练习记录与作答明细页（接口已有：`/admin/practice-sessions`）
