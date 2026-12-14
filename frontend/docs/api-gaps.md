# 前端 API 缺口记录

版本：0.1｜2026-12-11｜分支 feature/frontend

> 本文是**前端自身交付记录**，不是公共变更申请文件。每条说明：缺什么、契约出处、前端所需字段、对应负责人、当前 Mock 状态。
> 组长据此另开公共/集成任务；前端不为开发页面而改后端。

## 范围变更（2026-12-11 第二次调整）

产品决策：**不做本地注册登录与支付**，直接用老师平台已授权账号登录；前端只做智能体能力。据此收敛缺口范围：

| 原缺口 | 变更后状态 |
|---|---|
| G-01 本地认证端点 | 只保留**登录 / 当前用户 / 登出**三个；注册、绑定、找回密码、刷新 token 不再需要 |
| G-02 外部账号登录与绑定 | **只需登录映射**：原平台账号 + 密码 → 后端校验 → 本地 token + user；绑定流程取消 |
| G-05 购买跳转与权益重查 | **取消**：购买与支付留在老师平台，本平台不做购买入口 |
| G-10 后台 RBAC 与用户管理 | 收敛为**仅权限码**：取消用户管理、角色权限页面与 `user:*`、`role:*` 权限码 |

对应的前端实现：

- 认证端点集中在 `src/config/endpoints.js`（`/auth/login`、`/auth/me`、`/auth/logout` 为**待确认默认值**，可用 `VITE_AUTH_*` 覆盖）。后端定稿后只改一处。
- 登录页 `/login` 已实现，Mock 模式全链路可用；real 模式下若后端未实现会以 404 明确失败，不回退 Mock。
- 不保存任何原平台凭证；前端不直连 `mbz-edu.cn`。

## 缺口总览

| 编号 | 缺口 | 类型 | 负责人 | 前端阻塞阶段 | Mock 状态 |
|---|---|---|---|---|---|
| G-01 | 认证端点缺失（登录 / me / 登出） | 后端未实现 | 组长协调组员4 | 阶段3 | mock 已实现，登录失败分支可演示 |
| G-02 | 原平台账号登录映射端点缺失（绑定已取消） | 后端未实现 | 组长协调组员4 | 阶段3 | mock 已实现（虚构账号 + 角色 token） |
| G-03 | 已购课程/权益验证端点缺失 | 后端+外部 | 组长 | 阶段3、4 | 已规划 fixture |
| G-04 | 课程/章节/视频/进度代理端点缺失 | 后端代理 | 组长 | 阶段4 | **前端已就绪 + Mock 可用** |
| G-05 | ~~购买跳转地址与返回后权益重查~~（已取消，购买留在老师平台） | 不适用 | — | 不阻塞 | 不做购买入口 |
| G-06 | 客服会话端点缺失 | 后端未实现 | 组员2 | 阶段2、4 | 已规划 fixture |
| G-07 | 助教会话端点与 SSE 事件契约缺失 | 后端未实现 | 组员3 | 阶段4 | 已规划 fixture（非流式） |
| G-08 | 练习/考试全部端点缺失 | 后端未实现 | 组员1 | 阶段5 | 已规划 fixture |
| G-09 | 学情端点缺失 | 后端未实现 | 组员4 | 阶段6 | 已规划 fixture（含空态） |
| G-10 | 后台端点缺失（仅权限码，不含用户/角色管理） | 后端未实现 | 组员4 | 阶段7 | 权限码与菜单已 Mock，无用户/角色页 |
| G-11 | 错误码枚举与限流语义不一致（429 未入枚举） | 契约不一致 | 组长 | 阶段1 已按 429 兜底 | 拦截器已处理 429 |
| G-12 | 认证载体未定（Bearer vs HttpOnly Cookie） | 契约未定 | 组长 | 阶段3 | `authStorage` 已抽象，默认 Bearer，可切 cookie |
| G-13 | 会话历史查询无 HTTP 端点（ConversationStore 仅内部能力） | 后端未实现 | 组长 | 阶段4、7 | 已规划 fixture |
| G-14 | 练习时长/考试题量/题目复用规则未冻结 | 需求未冻结 | 组长 | 阶段5 | 不显示倒计时等未定项 |
| G-15 | 独立《需求规格说明书》不在仓库 docs/ | 文档缺口 | 组长 | 阶段2–7 | 以 FR 引用为准 |
| G-16 | 老师平台接口核验 | **已核验，前端已接入** | 组长/老师 | 阶段2 已解 | 直连可用（登录/用户/课程列表） |
| G-17 | 前端依赖缺口 | 前端自有 | 前端负责人 | 阶段1 已补齐基础栈 | element-plus/vitest 已装；echarts、markdown 随阶段 4/6 |
| G-18 | 后端基线未提交（工作区有未提交改动） | 集成风险 | 组长 | 阶段8 | 不影响 Mock |

## 明细

### G-01 认证端点缺失（范围已收敛）
- 现状：`contexts/admin_console` 无任何路由；`docs/api-contract.md` §4 的 `/auth/login` 等明确标注「仅规划，不能作为开发授权」。
- 前端需要（仅三个）：`POST {login}`（原平台账号 + 密码 → `access_token` + `user`）、`GET {profile}`（当前用户）、`POST {logout}`。
- 字段：`user.user_id`、`username`、`display_name`、`roles[]`。前端 `adaptLogin` 兼容 `access_token|token` 与 `user|data.user` 两种形状。
- 已取消：注册、绑定、找回密码、refresh 端点与页面，前端不再请求。
- 待确认：端点路径本身（现为 `/auth/login|/auth/me|/auth/logout` 默认值），以及 `roles` 的取值集合。

### G-02 原平台账号登录映射（绑定已取消）
- 现状：任务书 §3.1 给出 `member/login`、`loginCredentials`、`getMemberInfo` 三个地址，方法/请求体/响应全部未核验。
- 前端需要：一个本地端点，接收原平台账号 + 密码，由后端调原平台校验后签发本地 token；无需返回绑定状态（本平台不再有「未绑定」中间态）。
- 已实现部分：`src/api/auth.js`（`adaptLogin` 归一）、`stores/auth.js`（`login/restore/logout`）、`views/LoginView.vue`、Mock handler（含校验错误 400 与凭据错误 401 两个分支）。
- 风险：前端若自行拼外部请求会违反跨域/授权约束，必须由后端代理。

### G-03 已购课程/权益
- 现状：`数据库设计_v0.5.md` §五「学生已购课程」标注待核实接口。
- 前端需要：当前用户已购课程列表（`course_id`、`course_title`、封面、进度）；单课程 `has_access` 布尔。返回未购/未绑定要可区分（403 vs 空列表语义）。
- 前端不做：绝不根据客户端缓存或 URL 参数判断权益。

### G-04 课程列表已接入，章节/视频/进度仍缺
- **列表已接入真实平台**（`POST getFrontCourseList/{page}/{size}/{subjectId}`，实测 38 门、分页 4 页）。
- 平台实际返回字段（前端已映射）：`id`、`title`、`cover`、`description`(HTML)、`duration`(秒)、`lessonNum`、`subjectId`、`subjectParentId`、`price`、`viewCount`、`gmtCreate`、`gmtModified`。
- **平台不返回**：章节、视频、学习进度、教师姓名（只有 `teacherId` 占位值）。
  - 因此 live 模式下列表卡不显示进度条与「学习中/已完成」筛选，详情页显示「目录数据待接入」，均为如实提示，不是缺陷。
- 仍需要平台提供：
  - 章节：`chapter_id`、`course_id`、`title`、`sort_order`
  - 视频：`video_id`、`title`、`duration_seconds`、服务端鉴权的短期 `play_url`
  - 进度：`video_id`、`completed_at`、`progress_percent`，以及写入能力
  - 分类：`getAllSubject` 的真实地址（当前一律用 `undefined` 取全部课程）
- 注意：`play_url` 必须是服务端鉴权后的短期地址；缺失时前端显示「播放资源待接入」，不伪造。
- 前端不做权益推断：`status`/`progress_percent` 仅用于展示，可访问性由后端判定。

### G-05 购买与支付
- 现状：无授权购买链接，无订单/支付契约。
- 前端需要：`purchase_url`（服务端下发的可信地址）+ 返回后的权益重查接口。二者缺一即显示"待接入"，不得构造地址、不得模拟支付成功。

### G-06 客服会话
- 现状：`conversation_message` 表与 `ConversationStore` 已实现，但无 HTTP 端点。
- 前端需要：发送消息（`source=sales`、`role=user`）、取历史（按 `conversation_id` + `sequence` 游标）、匿名访客凭证下发。
- 关键约束（任务书 §3.3）：一条用户消息**只提交一次**，助手消息由服务端写入；前端不得为同一条消息同时写 user+assistant 两条导致重复落库。

### G-07 助教会话与流式
- 现状：无端点；SSE 仅 `docs/api-contract.md` §5 有通用协议，业务事件未冻结；`usage` 字段可能缺失。
- 前端需要：当前课程上下文（`course_id`、`video_id`）、回答正文、`source_refs`（`documentId`/`chunkId`/`title`/`heading`/`pageNumber`）、完成/错误/取消事件。
- 前端策略：默认按非流式实现（一次性响应）；仅当后端明确给出事件契约才启用 `fetch` 流式，且不猜测 event 名称。streaming 关闭时提供"停止"不可用态。

### G-08 练习/考试
- 现状：三张 practice 表已实现，零 HTTP 端点。
- 前端需要：
  - 生成：请求（`course_id`、`video_ids[]`、`session_type`）→ `practice_id`、题目列表（**不含** `reference_answer`/`explanation`）、`full_score`
  - 限额：每日练习 2 次 / 考试 1 次，超限返回可识别错误（建议 `CONFLICT` 或专用 code，需后端确认）
  - 提交：作答数组 + 幂等键 → `grading_status`（`pending`/`graded`/`manual_review`）
  - 结果：`total_score`、`full_score`、逐题 `is_correct`/`score`/`feedback`/`reference_answer`（仅提交后）
  - 历史：分页 + `session_type` 区分
- 答案序列化（已冻结，可直接实现）：`indefinite` → 选项下标数组 `[0,2]`；`essay`/`scenario` → 文本；`code` → 答案数组 `["len(arr)"]`。
- 未冻结（G-14）：练习时长、题量、是否复用题目，前端不显示倒计时/题量承诺。

### G-09 学情
- 现状：无端点；指标定义见 `数据表调用说明_v0.5.md` §7。
- 前端需要：画像指标、章节趋势（`chapter_id`/`title`/正确率/时间序列）、薄弱章节 Top3 + 建议、数据可用性标记。
- 约束：无数据必须返回空/`null`，前端显示空态，**不得**把 `null` 当 0 画图。

### G-10 后台与 RBAC
- 现状：`sys_role_permission.permission_code` 由应用定义，具体码值未公布。
- 前端需要：`me` 返回角色列表与权限码列表；用户/角色 CRUD；题目 `active/deprecated` 切换；线索列表 + `follow_up_history` 追加；会话查询。
- 前端策略：权限码未公布前，Mock 使用**临时占位码**并在 `mocks/` 内集中定义，标注「非契约，等后端公布后替换」；路由守卫仅做体验，真实鉴权在后端。

### G-11 错误码与限流
- 现状：`docs/api-contract.md` §2 枚举无 429，但任务书 §8 要求测 429。
- 建议（交组长）：429 使用独立 code（如 `RATE_LIMITED`）或复用 `CONFLICT` 并在 `details` 给出 `retry_after`。
- 前端现状：拦截器对 429 单独提示 + 指数退避，不等后端定稿。

### G-12 认证载体
- 现状：`request.js` 用 `localStorage` + Bearer；任务书 §4 倾向 HttpOnly Cookie（若后端支持）；`TokenService` 为 Bearer 验签。
- 前端策略：抽象 `authStorage`，默认 Bearer（内存 + 可选持久化），预留 `withCredentials` 开关；等后端定稿后切换，不在组件内散落取 token 逻辑。

### G-13 会话历史 HTTP 端点
- 现状：`ConversationStore` 只有内部 Python 能力。
- 前端需要：`list_conversations`（分页）与 `list_messages`（`conversation_id` + `after_sequence`）的 HTTP 包装，且身份来自 Token。

### G-14 未冻结业务规则
- 练习时长存在需求冲突（任务书明示以冻结决策为准）；考试题量、题目复用未定。
- 前端策略：相关 UI 用配置位（`features.practice.showTimer=false`）默认关闭，不写死数值。

### G-15 需求规格说明书缺失
- `docs/` 无独立 SRS；需求以 `FR-001`–`FR-040` 形式被 `数据库设计_v0.5.md` §九、任务书引用。
- 影响：页面细节（如注册必填字段、绑定校验规则）无法逐条对照原文。
- 前端策略：以任务书 + v0.5 + api-contract 三者交集为准；冲突项上报，不自行决定。

### G-16 老师平台接口核验结果（2026-12-11 已实测，原「未核验」关闭）

**已核实（逐个发请求验证，非推测）**

| 接口 | 方法 | 请求 | 响应 | 鉴权 |
|---|---|---|---|---|
| `/educenter/member/login` | **POST** | `{ mobile, password }` | `{success,code,message,data:{token}}` | 无 |
| `/educenter/member/getMemberInfo` | **GET** | — | `{…,data:{userInfo}}`，未登录 `userInfo:null` | 头 `token` |
| `/eduservice/coursefront/getFrontCourseList/{page}/{size}/{subjectId}` | **POST** | `{}` 或筛选体 | `{current,total,pages,size,hasPrevious,hasNext,items[]}` | 无 |

- 业务码：`20000` 成功、`20001` 业务失败（message 可直接展示）、`20081/20003` 会话失效。
- CORS：`Access-Control-Allow-Origin: *`，允许 `content-type` 与 `token` 头，浏览器可直连（无需后端代理）。
- 证据补充：平台自身前端 `/_nuxt/fa96987.js` 用 `headers.token` 注入凭证，`/_nuxt/d10ee56.js` 登录成功后取 `data.data.token`。
- 课程列表实测 `total=38`、`pages=4`（size=12）；`size=200` 也可用，详情页据此一次取全量再按 ID 匹配。

**仍缺口（阻断后续阶段）**

| 项 | 缺什么 | 影响 |
|---|---|---|
| 章节目录 | `/eduservice/coursefront/getChapterListByCourseId`（名称与地址**均未经确认**） | 课程详情无法显示目录、无法进入视频页 |
| 视频播放 | 讲次列表与鉴权后的短期播放地址 | 视频学习页（阶段 4）无法实现 |
| 学习进度 | 已观看到哪一讲、完成状态 | 进度条、继续学习、学情分析均无数据源 |
| 分类 | `getAllSubject` 的真实地址与参数 | 课程按模块筛选无法实现（当前用 `undefined` 取全部） |

**前端策略**：已有三个接口直连并映射字段；缺失的四项不伪造，界面显示「待平台接口接入」。

### G-17 前端依赖缺口（阶段 1 已处理一部分）
- 已安装：`element-plus@2.14`（阶段 7 按需引入，当前不进入学员端首包）、`vitest` + `@vue/test-utils` + `jsdom`。
- 待安装：`echarts`（阶段 6）、Markdown 渲染与净化（阶段 4，需 `markdown-it` + `dompurify`，禁止 `v-html` 直插未净化内容）。
- 处理：只改 `frontend/package.json` 与前端锁文件，未改根依赖。

### G-18 后端基线未提交
- `git status`：`requirements.txt` 已修改（非前端授权范围，前端不触碰）；`docs/前端分阶段开发计划_WorkBuddy.md` 未跟踪。
- 影响：后端后续可能仍变动；前端以 Mock 为主，阶段 8 联调前需组长确认基线已发布。
