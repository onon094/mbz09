# AGENTS.md — 码帮智教育智能体平台团队开发规约

> 适用于仓库内所有 AI 编程助手及五人开发团队。目标：模块独立开发、公共文件单一维护者、契约先行、最小改动、可重复测试、低冲突合并。
> 本文件定义协作约束，不替代需求文档及已冻结的 API、端口、数据库契约。版本：2026-12-12（首轮协同文档R2），数据库基线 v0.6。实际目录以现有仓库为准，不得为迎合示例擅自重构。

接入入口：[公共协同实现报告](docs/公共协同实现报告.md)。本轮组长已授权实施公共代码、匿名访客例外和v0.6迁移。

## 1. 开工前必须执行

1. 阅读本文件、README、需求规格、架构文档，以及当前模块的接口、端口、数据契约和已有测试。
2. 执行 `git status --short`、`git branch --show-current`，确认任务所属模块、当前分支和已有未提交改动。
3. 明确本次授权范围，列出预计修改的文件及依赖。分支名仅作辅助判断；无法确定模块归属时先询问当前开发者。
4. 不覆盖用户已有修改，不自动清理工作区，不修改其他成员正在开发的文件。
5. 优先阅读和复用现有代码；不得重复搭建 FastAPI 应用、数据库连接、LLM 客户端或另建平行架构。
6. 仅完成本次任务及相关测试，不主动推进下一阶段。

## 2. 模块归属与写入权限

| 负责人 | 业务目录 | 推荐分支 | 模块标识 |
|---|---|---|---|
| 组员 1 | contexts/self_practice、contexts/exam_paper_generation、contexts/exam_grading | feature/practice | practice |
| 组员 2 | contexts/sales_assistant | feature/sales | sales |
| 组员 3 | contexts/teaching_assistant | feature/teaching | teaching |
| 组员 4 | contexts/learning_analytics、contexts/admin_console | feature/analytics、feature/admin 或 feature/analytics-admin | analytics、admin |
| 组长 | api、shared、frontend、公共配置、数据库迁移、部署、CI、系统联调 | feature/integration、feature/shared、feature/frontend 等 | integration、shared、frontend |

业务 Agent 默认只允许写入本人负责的 contexts 目录、本人模块的测试目录及模块私有资源。允许只读公共代码和其他领域公开契约。

以下路径由组长独占维护，除非有明确的单文件授权，业务 Agent 禁止修改：

- api/main.py、api/dependencies.py、api/handlers.py、api/routes/ 的聚合入口及其他公共装配入口；
- shared/ 全部文件（包含集中式数据库模型目录）；
- 根目录 requirements.txt、依赖锁文件、pyproject.toml、.env.example、.gitignore、.importlinter、pytest.ini；
- migrations/、alembic.ini、全部 ORM 模型及注册入口、全局种子数据入口；
- tests/conftest.py、全局测试配置、跨模块 E2E 测试；
- frontend/、deploy/、Dockerfile、docker-compose.yml、.github/；
- 根目录 README、AGENTS.md、公共契约及架构文档。

即使需要新增 import、增加一行路由注册或修复公共错误，也不得绕过权限。不得向其他 contexts 写文件、修改其测试、删除其功能，或以修复测试为由越权。

## 3. 公共文件变更：模块独立维护 + 组长聚合

不要采用所有人修改同一公共文件并添加模块名注释的方式。此前缀无法避免 Git 对同一位置的冲突。

首选：模块内实现完整贡献，组长在公共入口显式注册一次。保持现有架构，不自行引入动态扫描、插件发现、自动注册或多套启动入口。

### 3.1 API 路由

- 在本人 context/interface 中定义 APIRouter、schemas、模块私有 dependencies。
- 路由前缀按冻结契约，不重复叠加 /api/v1。
- 模块统一导出 router 对象；如现有项目有其他导出规范，沿用原规范。
- 不修改全局 app、include_router 聚合文件、全局 CORS、中间件、异常处理。
- 组长在公共基线中提前创建并显式注册各模块的空 router（无占位业务响应）；成员只在本模块 router 中增加端点，无需再改全局应用。已有 router 应保留；确需新增模块时才由组长改注册入口。
- exam_paper_generation 和 exam_grading 不单独暴露 REST API；通过 self_practice 的端口调用。
- 路由名称、operation_id、标签必须避免跨模块重复；静态路径优先于可能吞掉它的动态路径。

示例（以现有契约为准）：

| 模块 | URL |
|---|---|
| sales | /api/v1/sales/... |
| teaching | /api/v1/teaching/... |
| practice | /api/v1/practice/... |
| analytics | /api/v1/analytics/... |
| admin | /api/v1/admin/... |

### 3.2 公共变更通过 PR 协调（不设申请文件）

无需创建 integration_requests 或另写申请文档。确有公共依赖时，在群聊或 PR 描述中列出所需字段、配置、依赖、接口及理由；组长统一修改并发布基线。成员可以通过模块本地 fixture、依赖注入或临时测试 app 先完成测试，不等待公共入口变更。不得复制公共实现或把临时替代写入正式业务路径。

## 4. 架构与跨模块依赖

标准领域采用 interface → application → domain；infrastructure 实现 domain 定义的端口。出题、批改生产者按现有两层设计。

- Domain 尽量保持纯 Python，不依赖 FastAPI、SQLAlchemy、Redis、LLM SDK。
- Application 负责业务编排，通过 Port 注入能力，不直接绑定外部模型客户端。
- Infrastructure 负责 Repository、ORM 到领域对象的映射、Adapter、外部服务；ORM 声明集中于 shared/infrastructure/db/models/，由组长维护。
- Interface 负责 HTTP 请求、DTO、认证、调用用例，不承载复杂业务规则。
- Shared 不依赖任何 Context 或 API；组长集中维护已确认的ORM 及公共会话访问基础，其余业务规则不得塞入 Shared。
- 各叶子领域不能直接导入彼此的内部 Service、ORM 或 Repository。
- 出题、批改生产者允许按既有契约依赖 self_practice.domain.ports，禁止反向循环依赖。
- 跨领域读取、管理操作、学情数据回流通过已冻结端口、ACL、只读投影或组长批准的集成适配器完成。
- 新的跨域依赖必须在 PR 中说明，由组长确定装配及 import-linter 规则；不得禁用依赖检查或绕过规则。

## 5. 契约与命名规则

- API 统一遵守已冻结的 JSON 响应、HTTP 状态码、认证和字段命名规范。
- 正式API沿用现有成功直接对象与错误协议、异常类和配置；ok()仅为可选helper（见第13节），不得强制包一层或另造全局响应。
- 不擅自修改已有 URL、参数、返回字段、题型枚举、模型字段、端口签名或业务规则。
- 新增可选字段也应同步契约；破坏性变更须经组长及消费者确认。
- Python、数据库及外部 JSON 字段统一 snake_case；组长已确认修正 v0.5 的 camelCase 文字，禁止新增全局 camelCase alias。
- 模块内部文件可使用通用名称 service.py、ports.py、repository.py；无需为所有类、函数强行加前缀。
- 共享命名空间使用模块标识：新增测试资源、工具名、缓存 key、配置项、测试文件等要避免重名。例如 SALES_COURSE_CACHE_TTL、teaching:memory:<session_id>。
- 已冻结的公共数据表名、接口名、配置名不得仅为加前缀而改名。
- 公共配置、错误码、工具注册如需扩展，必须在 PR 中说明；组长统一分配命名空间及注册。
- 用户身份、课程归属、数据权限由后端验证，不得信任前端自报身份；生成试题不得提前泄露参考答案。
- 需求冲突以组长冻结的决策记录为准；未确认的时长、题目复用、考试题量等不得由 Agent 各自决定。

## 6. 数据库与迁移（集中 ORM）

- 唯一数据库入口：沿用项目 Shared 的 Base、Engine、Session、get_db；新增集中模型目录 shared/infrastructure/db/models/。所有表只声明一次。
- 组长按《数据库设计_v0.6.md》及兼容的《数据表调用说明_v0.5.md》维护原10张核心表及v0.6 operation_log审计表和模型注册。按业务拆分模型文件 practice.py、sales.py、teaching.py、identity.py、conversation.py；禁止在 contexts 中再声明 ORM、Base 或 Engine。
- 组员在自己的 infrastructure/repository 中导入集中 ORM 并实现查询、写入及映射；不得绕过领域服务直接写其他模块表。跨域读通过公开端口或批准的只读投影。
- 本地每人独立 SQLite，测试使用临时 SQLite；开启外键检查，内存数据库跨线程测试采用合适连接池。唯一约束、索引、JSON 默认工厂、UTC 时间、Decimal、UUID 均按数据字典，兼容 MySQL。
- 核心表：practice_session、practice_question、practice_answer、crm_lead、knowledge_document、sys_user、sys_role、sys_user_role、sys_role_permission、conversation_message；v0.6增加operation_log。FAQ 使用 faq.md，不建 faq / crm_follow_up / knowledge_chunk / course / course_category / video 等表。
- crm_lead 使用 follow_up_history 保存完整跟进记录，事务内同步最后跟进信息；并发更新不可覆盖历史。knowledge_document 包含 error_message、indexed_at、file_hash、chunk_count；索引失败保留上次成功索引。
- 会话统一由公共仓储/服务追加及查询；source 区分 sales/teaching，role 区分 user/assistant；conversation_id 聚合，身份鉴权及序号唯一性由公共接口保证。
- 统一初始化命令注册所有模型后建本地空库；create_all 仅用于新建开发/测试库，不能升级已有表。Alembic 迁移只由组长生成和审核；已有 SQLite 数据需保留时走迁移，不自动删除。切换 MySQL 使用配置及正式迁移，不合并 SQLite 文件。
- 表字段、索引、约束变更在 PR 中说明，组长先更新数据字典和 ORM 后通知各分支同步。不允许自行修改已发布 migration。
- 不连接生产库测试，不使用真实学生数据；涉及限额、提交、评分、会话序号与跟进历史必须考虑并发、事务和幂等。Redis 不是业务事实唯一来源。

## 7. 依赖、环境与外部服务

- 优先使用现有公共依赖和版本；未经组长同意不修改 requirements、lockfile 或升级公共包。
- 新依赖在 PR 中说明包名、版本范围、用途、许可或部署兼容性、可选替代方案；组长统一安装和锁定。
- 不自动安装或启动未经授权的全局服务，不修改其他人的开发环境。
- 复用现存 MemoryPort 和 Shared 的真实 LLM 调用；旧 LLMPort 已无消费者并已移除，不恢复旧框架。仅配置 API Key、Base URL、Model 等；测试使用 Mock/monkeypatch/局部 Stub，不写入生产 FakeLLM；真实模型测试单独显式启用。
- 环境变量使用现有 Settings 或经批准的模块私有配置；新增公共变量在 PR 中说明。
- .env、token、数据库密码、真实课件敏感内容、模型权重、数据库文件、运行日志和本地索引禁止提交 Git。
- 本地不同分支/工作树使用独立虚拟环境或兼容锁定依赖、独立 SQLite 文件、Redis key namespace、向量集合及端口；不得清空共享 Redis 或共享向量库。
- 不擅自引入微服务、MCP、LangGraph、消息队列等未获批准的架构依赖。

## 8. 测试约定（模块独立，集成集中）

### 8.1 测试目录

沿用仓库既有结构；新测试按模块分目录，示例：

    tests/
      unit/
        practice/test_question_counts.py
        sales/test_intent.py
        teaching/test_chunking.py
        analytics/test_metrics.py
        admin/test_permissions.py
      integration/
        practice/test_practice_api.py
        sales/test_sales_api.py
        teaching/test_teaching_api.py
        analytics/test_analytics_api.py
        admin/test_admin_api.py
      e2e/                      # 组长维护

出题和批改测试也可在 practice 子目录中继续分层。不同目录如存在同名测试文件，应沿用现有 pytest import 配置，或使用唯一模块前缀文件名；不要自行修改全局 pytest 配置。

模块需要 fixture 时，在自己的测试目录建立 conftest.py；不得修改根 conftest.py、公共 fixture 或给其他模块施加 autouse fixture。不得覆盖其他模块测试。

### 8.2 独立运行方法

- Domain：纯逻辑测试，不依赖数据库、LLM。
- Application：注入 Fake Port、Fake Repository。
- Infrastructure：临时数据库、Mock LLM 调用、Mock HTTP，外部服务测试隔离。
- Interface：创建仅挂载当前 router 的测试 FastAPI 实例，复用必要公共处理器或既有 fixture，使用 TestClient/HTTPX；不为测试修改 api/main.py。
- 临时数据库每次测试独立；fixture 结束释放连接、资源及 dependency_overrides。
- 自己的模块测试可运行，例如：

    python -m pytest tests/unit/practice tests/integration/practice -q
    python -m ruff check contexts/self_practice tests/unit/practice tests/integration/practice

以上命令按实际存在目录调整，不虚构通过结果。practice 负责人还需测试出题和批改两个生产者。

### 8.3 测试纪律

- 开发每个小步骤只运行相关测试；任务完成执行本模块关键用例、静态检查及必要的架构检查。
- CI/组长在 PR 和里程碑执行全量 pytest、覆盖率与 lint-imports；需求基线后端覆盖率不少于 80%。
- 真模型、真 Redis、真向量库测试采用单独标记或显式环境开关，由组长统一运行；默认 CI 不依赖真实 API Key。
- 测试禁止访问外网未批准端点、真实业务数据库、共享生产资源。
- 不删除、弱化断言、标记跳过或修改他人测试来获取绿灯；不得伪造结果。
- 遇到基线错误，记录命令、报错、复现方式和归属，继续完成可独立验证的部分；禁止擅自修复其他模块。
- 模块测试通过不等于系统联调通过；全局应用因未完成依赖无法运行时，明确标注“待集成”。

## 9. Git 协作及防冲突

1. main 为稳定发布分支，develop 为公共集成分支；业务分支从最新已同步 develop 创建。
2. 每次任务开始先查看分支和未提交改动。经当前开发者授权且工作区干净时 fetch 并按团队规则同步 develop；不要自动切换分支、自动 stash 或改写历史。
3. 同一分支、工作树同一时刻只允许一个 Agent 写入；并行任务应使用各自独立分支和工作树。
4. 保持 PR 小而集中：一个功能、一个责任范围。禁止顺手重构、全仓格式化、修改换行符、移动无关文件或更新无关依赖。
5. 提交前检查 git diff --stat、git diff、git diff --check、git status，确认所有文件属于授权范围；同时关注新增及已暂存文件。
6. 只显式 stage 本次文件，禁止 git add . 或 git add -A 将他人改动一并提交。
7. 不自动 commit、push、merge 或关闭 PR，除非当前开发者明确授权；不得直推 main/develop。
8. 禁止 git reset --hard、git clean -fd、强制推送以及未经授权的 rebase、checkout 恢复文件。
9. 遇到冲突不得盲目 ours/theirs 或覆盖对方代码。本人目录的冲突先理解双方语义，公共文件及跨模块冲突报告组长处理。
10. Commit 推荐 feat(practice): ...、fix(teaching): ...、test(sales): ...；组长通过 PR review、CI 后合并。
11. 公共变更优先由组长独立提交并广播新基线。各业务分支及时同步；同一功能依赖链按公共契约 → 模块实现 → 全局注册/迁移 → 联调顺序合并。

## 10. Agent 任务结束交付模板

每次任务结束必须输出：

- 模块 / 分支 / 需求编号：
- 已完成：
- 修改文件（按路径）：
- 新增或修改的 API/端口/数据契约：
- 已执行测试（实际命令、通过/失败数、未运行原因）：
- 公共文件改动：无 / 已获授权的文件及原因：
- 待组长集成事项（PR 说明、必要注册步骤、迁移、依赖、配置）：
- 风险与已知限制：
- 当前状态：模块完成 / 待集成 / 阻塞：

不将未完成的集成描述为已上线。

## 11. 组长合并门禁

每个 PR 合并前检查：
- [ ] 文件均属于授权归属，无无关改动、无密钥及运行产物。
- [ ] 公共文件未被业务分支擅改，跨模块变更已在 PR 说明。
- [ ] API、数据及端口契约与冻结版本一致。
- [ ] 模块测试通过，关键异常已覆盖，架构检查通过。
- [ ] 迁移、依赖、环境配置由组长统一处理。
- [ ] 全局路由无重复，正式依赖装配无循环，公共应用可启动。
- [ ] 集成后全量测试与必要真实模型冒烟通过。

建议组长在 Git 平台启用分支保护、必需 CI、PR 审批和 CODEOWNERS；另以 CI 路径检查比对 PR 的实际变更与模块白名单。分支名和 AGENTS.md 不是安全权限本身，不能替代人工审批及服务端门禁。

## 12. 启动任务提示（发给每名成员及其 Agent）

“先读取仓库根目录 AGENTS.md 和当前模块契约。本次你只负责【模块名称】，使用【分支名称】。仅允许修改本人领域及本人测试。涉及 api、shared、迁移、公共依赖或其他领域时不要直接修改，在 PR 或群聊说明最小变更。按当前阶段执行，完成相关测试，检查 diff 后按第 10 节汇报。未经授权不要自动提交、推送或合并。”
## 13. 当前基线与 Agent 必须执行的检查

### 13.1 文档与数据基线

- 开工读本文件、README、docs/team-agent-guide.md、Shared 指南、本人需求/契约和测试；涉及数据库必须读 docs/database-contract.md 及其指向的当前v0.6字典（v0.5仅历史参考）。
- 2026-12-11 组长本轮任务明确授权按 v0.5 创建十张核心表。发布范围不包含外部课程接口、未确认数据权限及业务流程；不得由示例推断业务字段或补表。
- docs/database-design.md 是历史 PostgreSQL 规划；当前 SQLite/MySQL、Milvus Lite/Milvus 及 v0.5 十表优先。历史交付报告不是新开发授权。
- 表结构将来有新版本时，由组长更新发布入口，成员只读。发现实质冲突先报告路径、差异、影响，暂停受影响项并继续独立工作。

### 13.2 开始持久化任务时先输出

1. 契约路径/版本、任务涉及的表及所属模块。
2. 现有集中 ORM 导入路径；本人 Repository、Mapper、DTO 与测试的拟改路径。
3. 字段映射与 API/端口一致性；新增字段、配置或依赖需求（无则写无）。
4. 测试所用独立 SQLite 路径、Mock 外部依赖、事务边界。

不得以“表已确认”为由编辑 shared/infrastructure/db/models/ 或迁移，也不得新增临时 ORM/种子数据让未确认设计成为事实。尚未确认的表或字段暂停相应持久化，允许 Mock、纯逻辑和已确认契约测试继续。

### 13.3 当前公共调用约定

- LLM：shared.infrastructure.llm 的 invoke_llm / ainvoke_llm 返回 str；astream_llm 为异步文本增量。仅 OpenAI 兼容真实客户端；不恢复 FakeLLM、旧 LLMPort、复杂工厂或统一 Agent 循环。现有业务目录没有旧 LLMPort 消费者。
- 统一 Settings 管理配置。缺少 LLM Key 时按需调用报错，不返回伪造结果；普通测试用 Mock/AsyncMock/MockTransport。
- 短期 Memory/缓存不是长期记录。长期会话使用 ConversationStore 和唯一 conversation_message 表；登录用户身份来自验签Token，不能自报user_id。匿名访客例外：组长明确授权sales客服免Token，可用X-Visitor-Id自报UUID或服务端Cookie生成的访客标识；标识仅隔离匿名会话，不代表已认证用户。
- get_current_identity接受有效Bearer，或仅在/api/v1/sales及其子路径接受免Token匿名访客（按频率限制、UUID标识和Cookie隔离）；收到非法Bearer不得退回匿名。get_current_user始终仅允许active本地用户，助教/练习/学情/后台不能使用此匿名例外；缺失、非法、过期凭证拒绝访问。登录、角色及数据权限业务由 admin_console 等领域实现。
- HTTP 成功直接返回业务对象；错误保留字符串 code/message/details/request_id 和正确状态码；ok() 仅可选，不全局强加 envelope。
- 复用 Base、Session/事务、HTTP、Cache/Memory、日志和安全组件；业务 Prompt、RAG、出题、批改、课程转换及 RBAC 留在对应领域。
- Context 不导入 api；在模块 infrastructure 的依赖工厂使用 Shared，或由组长公共入口装配。模块独立 Router 测试可以在测试代码导入公共依赖并 override。

### 13.4 公共变更与冲突

- 不创建独立集成申请文件。群聊/PR 说明需求，由组长修改公共文件；本模块可先注入 Mock。
- 同一工作区只允许一个写入 Agent，不主动 merge/rebase、切分支、stash 或清理改动。
- 公共/跨模块冲突交组长，列出双方意图；本人目录冲突也只能在当前开发者授权内理解双方语义后处理。
- 不盲选 ours/theirs，不删除功能、弱化测试或关闭架构检查，不以“只改一行”绕过文件归属。
- 空 Router 已注册不代表业务接口已开发；未完成装配、迁移、外部验证分别如实报告，不能描述为已上线。

## 14. 本轮实施裁决

- 组长已授权匿名客服免Token，例外只限sales；访客ID是匿名会话访问标识，不应公开、可随时清Cookie换新；知道他人标识可能访问其匿名会话，不能用它授予登录用户或后台权限。
- 数据库v0.6为11表98列：新增answer_type可空列和operation_log。迁移0002保持旧数据，禁止改写0001或用create_all升级已有库。
- 最大模型输出默认/模板/本机.env统一8192；Embedding/Rerank配置统一Settings，密钥不提交。
- 正式采用admin:lead:read、admin:lead:follow、admin:conversation:read；通过显式seed脚本初始化，禁止默认管理员或自动提权。
- 在sales尚无跟进公开实现期间，组长明确批准api.lead_writer.AuditedLeadWriter作为唯一跨域跟进适配器，经admin使用方依赖注入。必须鉴权、比较更新防丢历史，并与操作审计在同一事务提交；不允许其他Context复制直接写入。
- 应用经api.assembly显式装配已合入的practice工厂和admin适配器，缺模块时保留骨架，不吞实际模块内部导入错误。依赖保持现有锁定异步技术栈。
- 客服沿用实际模块JSON响应；助教沿用/teaching/ask及/teaching/ask/stream。不要按旧历史建议另造一套/qa/sessions接口。
- 热门课程跨用户会话聚合、无真实来源的课程资料接口不做；资料保持空态。助教不新增购课校验，其他域已有规则不擅删。
- logout首版删除客户端JWT，不承诺即时撤销，不提供refresh。平台认证只接受服务端可信接口验证后的稳定用户ID，禁止把外部token当本地JWT。
