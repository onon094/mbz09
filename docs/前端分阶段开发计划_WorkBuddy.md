# 码帮智 AI 教育平台 — 前端分阶段开发计划与 WorkBuddy 工作提示词
版本：1.1｜2026-12-11｜适用 feature/frontend 分支｜数据库基线 v0.5

> 本文可直接交给 WorkBuddy/Codex 执行。按阶段交付，每阶段完成关键测试，不重复全量测试。当前任务仅限前端，不接管后端成员业务。

## 修订记录
| 版本 | 日期 | 修订内容 | 依据 |
|---|---|---|---|
| 1.0 | 2026-12-11 | 初版 | 原需求 |
| 1.1 | 2026-12-11 | 范围收敛：取消本地注册/绑定/支付/课程浏览购买；登录直接使用老师平台已授权账号；前端范围限定为智能体能力（客服、助教、练习批改、学情）与后台 AI 业务管理 | 组长裁决 C-01/C-03/C-04/C-05/C-06/G-10，及范围收缩指令「不做注册登录、不做支付，直接调用原平台登录接口」 |

> 1.1 的实质变化：**本系统不再是独立账号体系**。账号、课程、视频、订单、支付、权益、学习进度全部归老师平台；本平台只在其之上叠加智能体业务。因此第 3.2/4/6/7 节中注册、绑定、购买、支付相关条目已删除或改写，第 6 节路由表已与实际实现对齐。

## 1. 已确认产品目标与范围
在老师已有教育平台之上构建独立视觉、独立 AI 业务的新前端。采用 Vue 3 + Vite + JavaScript，Element Plus（管理端为主，按需引入）、自定义学员端 UI、ECharts、Vue Router、Pinia、Axios。优先桌面，兼顾移动端响应式。沿用老师提供且允许使用的 Logo（不重绘），未获取资产时使用文字标识；不照搬原网站界面。

- 老师平台负责课程、分类、视频、订单、支付、已购权益和学习进度，并负责账号的注册、授权与密码管理；本系统不重复保存这些业务主数据，不搭建支付系统，不重复实现注册与改密。
- 本系统负责**智能体能力**：售前智能客服、课程学习智能助教、AI 练习/考试与批改、学情分析，以及支撑它们的会话、题目、知识库、客户线索与后台 AI 业务管理。
- 登录直接使用老师平台已授权的账号：前端提交账号密码给本系统后端，由后端完成原平台验证与本地用户关联，向前端返回本地会话。前端不直连原平台域名，不接触原平台凭证。
- **不做**本地注册、账号绑定、找回密码、课程浏览与购买、订单与支付。上述入口不设页面、不设路由、不设 Mock 成功态。
- 本地 JWT 与原平台凭证分开管理；原平台敏感凭证由后端保管，前端不持久化、不写入 URL/日志。
- 课程与权益以原平台为准；受保护视频、助教、练习考试的可访问性由后端按原平台权益判定，前端不做权益推断。
- 角色为 student / admin / teacher / sales，由后台按原平台授权账号分配，不能自助选择高级角色。后台课程只读，管理本系统 AI 数据。首版重点一期运营功能，二三期保留有明确状态的入口。
- 先完成全套页面与 Mock 交互，再逐模块替换真实 API；Mock 不等于真实权限或真实权益。

## 2. WorkBuddy 角色和权限（必须执行）
当前开发者是项目组长，但本次任务身份是前端负责人，分支 frontend 或 feature/frontend，以 git branch --show-current 实际结果为准。组长身份不代表此次任务可以任意修改后端。
1. 开工先读取根 AGENTS.md、README、docs/ 需求、架构、既有 API 契约、最新版数据库设计和调用说明；执行 git status --short 和 git branch --show-current，确定前端目录与现有修改。
2. 默认允许修改 frontend/ 及其内部测试、package.json、锁文件、Vite 配置、前端资源、前端 README。若已有等效目录，原位维护。根目录文档或公共文件改动须单独明确授权。
3. 禁止修改 contexts/、shared/、集中 ORM、migrations/、后端 api/main.py、Router 聚合、requirements、全局测试、CI/CD 及其他成员的代码。只读这些内容核对真实契约。
4. 遇到后端接口缺失，记录在 frontend/docs/api-gaps.md（前端自身交付记录，不是公共变更申请文件），说明接口能力、契约出处、所需字段、对应负责人、Mock 状态；组长另开公共/集成任务处理。无需为了开发页面改动后端。
5. 禁止擅自切换、重置分支、覆盖已有修改、全仓格式化、自动 commit/push/merge。每阶段检查 git diff --stat、git diff --check，列出实际改动；不提交密钥、真实 Token、数据库、node_modules、dist。
6. 如实际架构或已有 AGENTS.md 与示例冲突，遵守已冻结仓库规则；业务实质冲突报告组长，不自行改契约。

## 3. 接口清单与接入规则
### 3.1 老师提供的实际链接（已收到地址，未核验完整调用契约）
基地址：https://www.mbz-edu.cn

| 能力 | 完整 URL | 方法/请求/响应状态 |
|---|---|---|
| 原平台登录 | https://www.mbz-edu.cn/educenter/member/login | 待核验 |
| 登录凭证 | https://www.mbz-edu.cn/educenter/member/loginCredentials | 待核验，不能假定等于刷新 Token |
| 用户信息 | https://www.mbz-edu.cn/educenter/member/getMemberInfo | 待核验 |
| 分页课程 | https://www.mbz-edu.cn/eduservice/coursefront/getFrontCourseList/1/12/undefined | 浏览器 GET 曾返回 405；实际请求方式、分页参数、undefined 含义及 Payload 待核验 |

原始六条链接中课程列表重复三次，以上为四个不同地址。不得猜测 POST 参数或 Token Header。**本轮不做**注册、下单、支付相关的任何未经授权测试；原平台登录验证由后端在获授权的测试账号上完成。

### 3.2 原需求已提及但仍需核验的外部能力
| 能力 | 需求依据/已知名称 | 最低必要数据或状态 |
|---|---|---|
| 课程分类 | FR-001 getAllSubject | 一级/二级 ID、名称、父级关系 |
| 课程搜索与筛选 | FR-002 getFrontCourseList | 分页总量、课程 ID、标题、封面、简介 |
| 课程详情 | 助教与练习的课程上下文 | 课程 ID、简介、章节归属；不含价格与购买入口 |
| 已购课程/权益 | FR-010、FR-036 | 当前已验证外部用户、课程 ID、有效学习资格 |
| 章节及视频 | FR-010、FR-036 | chapter_id、video_id、title、duration、播放资源、sort_order |
| 视频知识点 | FR-012、FR-036 | contentMd、summary；按后端契约传递 |
| 学习进度 | FR-022 | 完成视频、总视频、完成时间；写入能力另核验 |
| 凭证生命周期 | 账号接入 | Token 类型、过期、重新授权、跨域及授权范围 |

以上能力不是已验证 URL。先从仓库 docs 和后端 OpenAPI/实现提取方法、路径、请求响应示例、鉴权方式；缺失时保留待核验状态。需要真实请求样例时向组长索取脱敏 Network Payload/Response 或测试环境，绝不猜测。

> 已移除：原平台注册、购买及支付跳转。理由见第 1 节，本轮不在范围内。

### 3.3 我们自己的后端接口映射
以下为功能目录及既有建议路由命名空间，不是新冻结 API 路径。以 docs/ 已确认的接口和实际 OpenAPI 为唯一依据，禁止自行发明业务 URL、请求字段或返回格式。输出 frontend/docs/api-mapping.md，逐条写真实 method/path、请求、响应、权限、负责人及 mock/real 状态。

| API 分组 | 命名空间参考 | 能力 | 负责人 |
|---|---|---|---|
| Auth / 外部适配 | 以现有契约为准 | 原平台登录映射、登出、当前用户（含角色与权限码）、课程与权益代理 | 组长协调组员4 |
| Sales | /api/v1/sales | 分类咨询、课程推荐、FAQ、留资、对话 | 组员2 |
| Teaching | /api/v1/teaching | 当前课程问答、溯源、会话 | 组员3 |
| Practice | /api/v1/practice | 练习生成、考试生成、作答提交、判分结果、历史、每日限额 | 组员1 |
| Analytics | /api/v1/analytics | 画像、章节趋势、薄弱点及建议 | 组员4 |
| Admin | /api/v1/admin | 后台身份校验、菜单权限、课程只读、题目状态、线索跟进、会话查询、知识库与 FAQ | 组员4 |
| Conversation | 以现有契约为准 | 会话历史/分页等；由业务接口统一写入，不重复落库 | 组长 |

接口契约细节：题型 indefinite/essay/code/scenario；选择题为选项下标数组，代码填空为答案数组，论述/场景为文本，按实际 Schema；提交前不展示参考答案。普通练习每日2次、章节考试1次，限额以服务端为准。原需求练习时长存在不同描述，以仓库最新冻结规则为准，不自行定值。客服 source=sales、助教 source=teaching，role=user/assistant；会话 ID 生成及生命周期按现有契约，前端不额外直接写两条消息导致重复。学情无数据使用空状态，不显示虚假零分或趋势。

> 后台不设「用户管理」「角色权限」页面：账号由老师平台授权，角色权限由后端按授权账号下发，前端只按权限码过滤菜单与操作。

### 3.4 API 层与 Mock 隔离
- 页面只调用统一 services/api 方法；真实 Axios 客户端集中管理 baseURL、超时、错误映射、认证、401/403/429；Vite dev proxy 仅开发使用，正式接口接入走本系统后端。
- api/ 按 auth、learning、sales、teaching、practice、analytics、admin、conversation 分文件；**不设 courses.js**（课程浏览已移除，课程数据只作为学习与助教的上下文存在）。数据差异集中 adapters/ 转换，不在组件散布外部字段猜测。
- mocks/ 保存明确虚构的 fixtures、异步响应和错误场景。VITE_API_MODE=mock|real（**默认 real**，联调真实后端；离线演示才显式写 mock），支持按模块显式切换；真实模式禁止失败后悄悄回退 Mock。生产构建默认 real，且禁止 Mock 认证与权益。
- 演示数据明显标注；不混用 Mock 用户和真实接口，不把 API Key 或外部服务秘密写入 VITE_ 变量。
- 当前 frontend 分支不实现后端代理。原平台登录映射、权益验证、课程/视频代理均由后端实现；前端只消费本系统端点，端点集中在 frontend/src/config/endpoints.js，后端定稿后只改该文件。

## 4. 身份与访问权限设计
- 登录：`/login` 提交原平台账号密码 → 后端验证 → 返回本地 token 与用户信息（含角色、权限码）。前端以 `authStorage` 统一封装认证载体，默认 `Authorization: Bearer <token>`，预留 HttpOnly Cookie 切换开关，不实现双认证体系。
- 不设注册页、找回密码页、账号绑定页；`/account` 仅展示当前已授权账号信息（用户名、显示名、角色），不提供改密与绑定操作。
- 游客：仅可访问首页与登录页。学员：我的课程、视频学习、练习、考试、学情。admin/teacher/sales 追加对应后台菜单。所有判定以页面守卫 + 后端校验双保险，前端权限码只用于显示。
- **Mock 登录态与真实登录态必须隔离**：Mock 身份仅存在于 Mock 模式，切换到 real 时不可携带任何 Mock 用户或权限。
- 角色权限码为 `resource:action` 格式的临时前端契约（user/role 相关码已随用户管理页面一并移除）：course:read、question:read/write、lead:read/write、conversation:sales:read、conversation:teaching:read、knowledge:read/write、analytics:read、system:read。后端公布正式码值后由 Adapter 映射，不改后端权限体系。
- 角色权限分配（Mock 临时契约）：
  - admin：全部已授权后台权限。
  - teacher：课程查询、题目管理、知识库管理、教学会话查看、学情分析。
  - sales：课程查询、客户线索管理、售前客服会话查看。
  - student：个人学习中心及已获授权课程的助教、练习、考试、个人学情；不得进入管理后台。
- 视频播放器只使用获授权的播放地址，不能通过破解签名/绕过鉴权取视频；视频进度若有授权写接口按契约节流提交，否则只读并提示。
- 路由守卫只是界面体验，真实课程和后台访问必须后端鉴权；切换账户清理旧会话、敏感状态与缓存。

## 5. 视觉和交互规范
品牌：码帮智 AI，Logo 沿用已授权现有资产，不重绘、不改原平台域名。浅色 SaaS，白色/浅灰背景，蓝紫主色（建议 #4F46E5），青绿用于学习成功状态；正文深灰，高对比度，统一 8px 间距、12–16px 圆角、克制阴影。页面使用真实课程封面或简洁占位，不虚构知名机构课程。中文界面，日期和时间按业务 UTC+8。

学员端顶部导航：首页、我的课程、AI 练习、章节考试、学情分析、用户菜单。客服为全站悬浮窗口，在公开与学员页面右下角出现，不在后台显示。课程学习三栏：左章节目录、中间视频与知识点、右助教可折叠；移动端变为切换面板。后台独立左侧菜单、顶栏、面包屑、筛选和分页表格。全局统一 skeleton、空状态、失败重试、禁用、权限不足提示。

AI 消息 Vue 组件：用户/助手气泡、发送/重试/停止（仅后端支持时）、Markdown 和代码块、来源引用、长文本滚动；Markdown 禁用任意 HTML 或净化，禁止直接插入未处理 v-html。图表使用 ECharts，resize/dispose，空数据不画假图。支持键盘访问、焦点、对比度和移动端布局。

## 6. 页面路由与组件
以下为前端实际路径，非后端 API。前端路由与后端 API 路由分别管理，不要求同名。

| 页面 | 路由 | 要点 |
|---|---|---|
| 首页 | / | Hero、四类智能体能力、真实课程卡（无接口则空态）、客服 |
| 登录 | /login | 原平台授权账号登录；无注册入口 |
| 我的课程 | /learning | 已购课程、继续学习；无权益时提示至原平台 |
| 视频学习 | /learning/:courseId/:videoId | 目录、播放器、助教、进度、练习入口 |
| 自主练习 | /practice | 课程及已学知识点选择、生成状态 |
| 章节考试 | /exam | 已购课程、考试生成、限额提示 |
| 作答 | /practice/:practiceId/answer | 四种题型、进度、确认提交 |
| 成绩 | /practice/:practiceId/result | 得分/满分、逐题反馈、参考答案 |
| 历史 | /practice/history、/exam/history | 倒序、分页、区分类型 |
| 学情 | /analytics | 画像、趋势、薄弱点、学习建议 |
| 个人中心 | /account | 只读展示已授权账号信息与角色 |
| 管理布局 | /admin | 按权限码过滤菜单 |
| 一期后台 | /admin/dashboard、/admin/conversations、/admin/leads、/admin/courses、/admin/questions | 统计概览、会话溯源、跟进历史、只读课程、题目上下架 |
| 二三期入口 | /admin/knowledge、/admin/faq、/admin/analytics、/admin/settings、/admin/monitor | 明确未开放；知识库仅保留入口 |
| 异常 | /403、404 | 权限不足、路由不存在 |
| 旧路径重定向 | /sales→/、/teaching→/learning、/paper→/practice、/grading→/practice/history、/courses→/learning | 仅重定向，不设页面 |

> 已移除页面：`/register`、`/account/bind`、`/courses`、`/courses/:courseId`、`/admin/login`、`/admin/users`、`/admin/roles`。后台登录复用统一 `/login`，按登录后角色决定是否进入后台。

复用组件：AppHeader、AppFooter、Pagination、LoadingState、EmptyState、ErrorState、AccessGuard、SalesChatWidget、TeachingChatPanel、MessageList、MarkdownMessage、SourceReference、VideoPlayer、ChapterTree、QuestionRenderer（四题型）、ScoreSummary、TrendChart、AdminSidebar、AdminDataTable。静态图片/字体遵守授权。业务组件只放对应 feature，不把全部逻辑塞入 App.vue。

建议结构（已有结构不重复建立）：
```text
frontend/
  src/
    assets/
    styles/             tokens、base、element 覆盖
    layouts/            StudentLayout、AdminLayout、LearningLayout
    router/             index、routes、guards、layout
    stores/             auth、permissions、ui、必要 UI 状态
    api/                client + authStorage + 按业务分组
    config/             endpoints、roles、adminMenu
    adapters/
    mocks/              handler 注册表、fixtures、adapter
    components/         通用 UI、布局、守卫
    features/           learning/sales/teaching/practice/analytics/admin
    views/
    utils/
    App.vue
    main.js
  tests/
  docs/                 api-mapping.md、api-gaps.md、阶段报告
  .env.example
  package.json
  README.md
```

## 7. 分阶段实施计划（依次执行）
| 阶段 | 主要任务 | 关键验收 |
|---|---|---|
| 0 审计 | 阅读文档，检查分支/前端框架/接口；整理 API 映射、缺口和页面清单 | 不修改后端；接口证据与未知项分清 |
| 1 骨架 | Vue/Vite、主题、三套布局、导航、Pinia、Router、Axios、Mock 模式、认证抽象、权限码、公共组件 | dev/build 可用、404/403、加载错误态、桌面/手机布局、Mock 与真实登录隔离 |
| 2 智能客服 | 首页四智能体叙事、全站客服悬浮窗外壳、会话列表与消息组件 | Mock 数据正确流转、发送失败重试、空/错态、移动端可收起 |
| 3 原平台登录 | `/login` 登录链路、token 存储、当前用户与角色、用户菜单、路由守卫与权限过滤 | 成功/凭据错误/空输入/401/403；真实模式失败不回退 Mock；Mock 身份不进入 real |
| 4 学习与助教 | 我的课程、视频三栏布局、切换章节、进度只读/授权写、当前课程助教、引用渲染 | 播放资源缺失提示；切课程清理上下文；发送失败重试；引用渲染安全 |
| 5 练习考试 | 课程/知识点选择、出题加载与限额、四题型答题、确认提交、成绩、历史 | 四种答案序列化、重复提交保护、判分 pending 状态、历史区分类型 |
| 6 学情 | 画像卡片、ECharts 章节趋势、薄弱点和练习建议 | 无数据空态、图表 resize、统计不伪造 |
| 7 管理后台一期 | 独立布局、RBAC 菜单、课程只读、题目上下架、线索跟进、会话查看、二三期入口 | 三角色菜单差异、403、数据脱敏、筛选分页、历史题目保留 |
| 8 真实接口联调 | 逐模块切 real：登录 → 课程/权益 → 视频 → 助教/客服 → 练习/学情 → 后台 | 已验证接口才接入；真实失败不回退 Mock；记录未完成后端接口 |
| 9 最终验收 | build、前端关键单测、响应式、角色和学习闭环冒烟、回归、README | 产出实际验证报告，不宣称未测真实接口通过 |

阶段 0–7 可以依赖明确演示 Mock，不需要等待后端全部完成。真实接口未证实，不阻塞 UI 交付。每阶段先执行相关测试，完成后向组长报告；不要自动进入下一阶段，除非用户明确要求连续执行。

## 8. 验收与测试纪律
- 使用仓库已有测试栈；若尚无，建议 Vitest + Vue Test Utils，Playwright 可用于前端关键端到端流程；依赖只改 frontend/package.json 与对应锁文件。遵循现有 Node 版本/包管理器，不自行升级全仓。
- 单阶段执行相关测试及必要 build；最终执行完整前端测试和构建。不要把 UI Mock 通过写成真实后端验证通过。
- 必测：原平台凭据错误、空输入、未登录访问受限页、无权限课程、401/403/429、Mock 与真实登录隔离、AI 请求中断、判分中、空学情、后台跨角色操作、响应式和键盘操作。
- AI 流式输出仅在后端协议明确支持时使用 SSE/现有机制；按具体事件契约处理完成/错误/取消，不能猜测。
- 不使用真实账户、密码、Token 或实际支付做自动测试。老师平台调用需要明确授权及合规测试环境。

## 9. 可直接复制给 WorkBuddy 的总控提示词
你是码帮智 AI 教育平台的前端开发 Agent，当前开发者为组长，但本次从 frontend/feature/frontend 分支以「前端负责人」身份工作。完整阅读本任务书、根 AGENTS.md、README 与 docs/ 需求、数据库 v0.5、架构和 API 契约。已存在页面/组件/配置优先复用，不重构后端，不修改其他成员上下文、Shared、集中 ORM、迁移、公共 Router、Python 依赖、CI。只在前端范围实施。

采用 Vue 3 + Vite + JavaScript、Vue Router、Pinia、Axios、Element Plus（后台按需引入）、自定义学员端 CSS、ECharts。设计现代浅色 AI 教育 SaaS 页面，允许沿用原平台授权 Logo，不照抄界面。三套独立布局（学员端、视频学习、管理后台），桌面优先响应式。四个智能体以客服悬浮窗、课程学习页助教、练习考试与批改、学情看板呈现。

先完成 Mock 全流程，再逐模块接真实接口；真实接口契约来自仓库 docs/OpenAPI 及老师提供的四个地址（见第3节），未知请求参数和路由不得编造。所有外部请求走授权方式，由我们后端代理；前端仅封装接口，不创建后端代理。API 层、适配层、Mock 与组件解耦，生产禁止 Mock 认证和权益。

**账号直接使用老师平台已授权的账号**：`/login` 提交账号密码给本系统后端，由后端完成原平台验证与本地用户关联并返回本地会话；前端不直连原平台、不持久化原平台凭证。**不做**本地注册、账号绑定、找回密码、课程浏览、购买、订单与支付；这些不设页面、不设路由、不设 Mock 成功态。原平台拥有课程、视频、进度、权益，本平台只存本地 AI 与用户数据。教师/销售/管理员由后台按授权账号分配。前端权限仅用于显示，真实权限由后端验证。

按第7节逐阶段实际编码。不要一次生成全部页面或改写整个架构。阶段执行时只修改授权范围、完成关键测试并汇报。未实现接口用独立 Mock 且注明，不要伪造后端完成状态。

每阶段输出：阶段编号/当前分支、完成项、修改文件、实际页面路由、接口 real/mock/blocked 状态、实际测试命令和结果、可访问本地页面（若可运行）、未完成事项、下一阶段建议。检查 git diff --check；未经授权禁止 commit、push、merge。正式交付提供前端启动命令、账号演示方式（仅 Mock）、接口切换方式、测试结果及待后端集成清单。

## 10. 后续阶段简短启动指令
"继续执行《前端分阶段开发计划_WorkBuddy.md》第 N 阶段。先检查上一阶段交付和 Git 状态，遵守 frontend 分支权限，只做本阶段。完成实际代码和对应关键测试，输出阶段报告后停止。"
