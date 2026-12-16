# 管理后台前端（admin）

管理后台的独立 Vue 3 应用，只调用 `/api/v1/admin/**`、`/api/v1/auth/**` 和
`/api/v1/analytics/students/**`。它和学员端 `frontend/` 完全隔离，使用独立的 token
键、hash 路由和端口。

- 技术栈：Vue 3 + Vite 5 + Vue Router + Pinia + Element Plus + axios + ECharts
- 开发端口：**5174**（学员端为 5173）
- 后端代理：`/api` → `http://localhost:8000`，可用 `VITE_API_TARGET` 覆盖
- 构建产物：`admin/dist/`，部署时由 `scripts/admin_portal.py` 或 Nginx 读取

## 快速开始

```bash
cd admin
npm install
npm run dev        # http://127.0.0.1:5174
npm run build      # 产物输出到 admin/dist
npm run preview
```

后端需先在仓库根目录启动：

```bash
python run.py      # 或 python -m uvicorn api.main:app --port 8000
```

独立门户：

```bash
python scripts/admin_portal.py          # http://127.0.0.1:5180/ ，反向代理到 8000
```

`admin/dist` 随仓库提交，供 `start.sh`、`deploy/ci-deploy.sh`、
`docker-compose.prod.yml` 和 `deploy/cloud.yml` 直接挂载到 5180 端口。

## 登录与权限

- 登录走 `POST /auth/login`。生产环境账号由老师平台统一提供；后台不保存、也不修改
  平台账号密码，个人中心不提供改密表单。
- 本地联调可在 `.env` 设置 `LOCAL_LOGIN_ENABLED=true`，再用
  `python -m scripts.seed_rbac`、`python -m scripts.seed_accounts` 初始化和创建本地
  账号。
- 前端权限码来自 `GET /auth/me` 的 `permissions`，路由和按钮都按权限码判断，不信任
  localStorage 中的自行伪造信息。
- JWT 存在 `localStorage.admin_access_token`，401 时自动清理并回到登录页；不提供
  refresh token。

| 页面 | 路由 | 所需权限 |
| --- | --- | --- |
| 登录 | `#/login` | 公开 |
| 数据概览 | `#/dashboard` | 仅需登录（各卡片按权限加载） |
| 线索列表 | `#/leads` | `admin:lead:read` |
| 线索详情 | `#/leads/:leadId` | `admin:lead:read` |
| 会话列表 / 详情 | `#/conversations`、`#/conversations/:id` | `admin:conversation:read` |
| 课件与知识库 | `#/documents` | `admin:document:read` |
| 学情分析 | `#/analytics` | `admin:student:read` |
| 题目查看 | `#/questions` | `admin:question:read` |
| 用户管理 | `#/users` | `admin:user:read`（写操作需 `admin:user:write`） |
| 权限管理 | `#/permissions` | `admin:user:read`（写操作需 `admin:user:write`） |
| FAQ 管理 | `#/faqs` | `admin:faq:read`（写操作需 `admin:faq:write`） |
| 审计日志 | `#/audit` | `admin:audit:read` |
| 系统配置 | `#/config` | `admin:config:read`（保存需 `admin:config:write`） |
| 系统监控 | `#/monitor` | `admin:monitor:read` |
| 个人中心 | `#/profile` | 仅需登录 |

按钮级权限：`admin:lead:follow`（添加跟进）、`admin:document:index`（上传/重建）、
`admin:user:write`（用户、角色、权限码写操作）、`admin:faq:write`（FAQ 增删改和发布）、
`admin:config:write`（运行参数保存）。

## 目录

```text
admin/
├─ src/
│  ├─ api/              # axios 实例与各领域接口（不信任前端自报身份）
│  ├─ config/           # 权限码、菜单配置
│  ├─ layouts/          # AdminLayout（侧栏、顶栏、多标签页）
│  ├─ router/           # hash 路由与登录/权限守卫
│  ├─ stores/           # auth、ui（主题、侧栏折叠、标签页）
│  ├─ utils/            # 格式化、ECharts 按需注册、常量
│  └─ views/            # 16 个后台页面
├─ vite.config.js
├─ package.json
└─ package-lock.json
```

## 接口与约定

- 成功响应直接是业务对象；列表统一为 `{ items, page, page_size, total }`。
- 错误响应 `{ code, message, details, request_id }` 由 axios 统一归一化，页面按
  `message` 展示。
- 上传课件使用 multipart：`file`、`course_id`、可选 `title`；上传接口本身会同步触发
  重建，前端不再重复调用重建接口。
- 时间筛选在浏览器里按本地时间选择，再转换成 UTC ISO 字符串传给后端。
- 系统配置修改后不需要刷新页面；后端接口返回最新配置后覆盖本地草稿。
- 题目查看页右上角的「重置练习次数」调用
  `POST /api/v1/admin/students/{student_id}/practice-quota/reset`，权限仍为
  `admin:question:read`。它会同时把该学员当天的自主练习和章节考试已用次数清零，
  历史题目、练习记录和作答不会被删除；后端写入 `practice_quota_reset` 标记。
- 构建产物不包含任何 token、账号密码或真实学生数据。
