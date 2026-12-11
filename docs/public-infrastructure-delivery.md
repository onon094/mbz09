# 公共基础设施交付报告（v0.5 基线）

日期：2026-12-11。模块：Shared / 集中数据库 / 公共 API 装配与协作规范。当前分支：feature/shared-infrastructure。需求：本轮组长公共基础设施任务（未指定 Issue 编号）。状态：公共基线完成，等待组长 review/发布；不代表业务模块已完成或系统已上线。

## 1. 整体完成情况

- 复用现有架构和 Shared；没有新建第二套项目、数据库系统或模型客户端体系。
- 根据 docs/数据库设计_v0.5.md 和 docs/数据表调用说明_v0.5.md 集中实现十表、89 列；统一 Base.metadata，保留全部已定字段和原有技术能力。
- 完成 SQLite 文件数据库初始化、Alembic 初始迁移、事务、外键、健康检查；不自动插业务种子数据，不覆盖未版本化旧库。
- 真实 OpenAI 兼容客户端保留同步/异步文本，补充最小流式和取消释放；没有生产 FakeLLM、多供应商工厂或 Agent 工作流。
- 公共会话实现身份/来源隔离、有序消息、分页与并发序号；认证基础默认拒绝非法身份，不实现登录/RBAC 业务。
- Milvus Lite 可选按需连接，当前原生 Windows 实测成功；Redis/缓存/Memory/HTTP/日志/异常/工具等现有能力复用。
- 五个空业务 Router 已显式注册；支持复用同一工厂的单模块启动与独立测试；没有虚构业务接口。
- AGENTS、README、开会版协议及 Agent 接入指南同步：组长集中 ORM，成员只写本人模块；公共需求在群聊/PR 沟通，不再建立独立申请文件。
- 按组长确认将 v0.5 调用说明中的接口 camelCase 改为 snake_case，其他 v0.5 字段未变更。

## 2. 实际新增和修改的文件树

下列范围相对于本轮开工快照，N=新增，M=修改。共 71 文件（37 新增、34 修改），无删除。仓库开工时大部分骨架尚未跟踪，不能只用 git diff 的 README 统计代表本轮全部变化。

~~~text
./
├── api/
│   ├── routes/
│   │   └── business.py [N]
│   ├── dependencies.py [M]
│   └── main.py [M]
├── contexts/
│   ├── admin_console/
│   │   └── interface/
│   │       ├── __init__.py [N]
│   │       └── router.py [N]
│   ├── learning_analytics/
│   │   └── interface/
│   │       ├── __init__.py [N]
│   │       └── router.py [N]
│   ├── sales_assistant/
│   │   └── interface/
│   │       ├── __init__.py [N]
│   │       └── router.py [N]
│   ├── self_practice/
│   │   └── interface/
│   │       ├── __init__.py [N]
│   │       └── router.py [N]
│   └── teaching_assistant/
│       └── interface/
│           ├── __init__.py [N]
│           └── router.py [N]
├── docs/
│   ├── adr/
│   │   └── 20261210-simplify-shared-llm.md [M]
│   ├── api-contract.md [M]
│   ├── architecture.md [M]
│   ├── database-contract.md [M]
│   ├── database-design.md [M]
│   ├── port-contract.md [M]
│   ├── public-infrastructure-delivery.md [N]
│   ├── shared-infrastructure-guide.md [M]
│   ├── shared-infrastructure-report.md [M]
│   ├── team-agent-guide.md [M]
│   ├── team-meeting-guide.md [M]
│   └── 数据表调用说明_v0.5.md [M]
├── migrations/
│   ├── versions/
│   │   └── 0001_v05_core_v0_5_ten_core_tables.py [N]
│   └── env.py [M]
├── scripts/
│   ├── check_milvus_connection.py [N]
│   └── run_module.py [N]
├── shared/
│   ├── common/
│   │   └── util/
│   │       ├── data.py [M]
│   │       └── ids.py [M]
│   └── infrastructure/
│       ├── config/
│       │   └── settings.py [M]
│       ├── conversation/
│       │   ├── __init__.py [N]
│       │   └── store.py [N]
│       ├── db/
│       │   ├── models/
│       │   │   ├── __init__.py [N]
│       │   │   ├── conversation.py [N]
│       │   │   ├── identity.py [N]
│       │   │   ├── practice.py [N]
│       │   │   ├── sales.py [N]
│       │   │   └── teaching.py [N]
│       │   ├── __init__.py [M]
│       │   ├── base.py [M]
│       │   ├── init_db.py [N]
│       │   ├── session.py [M]
│       │   └── types.py [N]
│       ├── llm/
│       │   ├── __init__.py [M]
│       │   └── client.py [M]
│       ├── security/
│       │   └── identity.py [N]
│       ├── vectorstore/
│       │   ├── __init__.py [N]
│       │   └── client.py [N]
│       └── web/
│           └── dependencies.py [N]
├── tests/
│   ├── integration/
│   │   └── shared/
│   │       ├── test_conversation.py [N]
│   │       ├── test_db_initialization.py [N]
│   │       ├── test_migrations.py [M]
│   │       ├── test_models_crud.py [N]
│   │       └── test_router_auth.py [N]
│   ├── unit/
│   │   └── shared/
│   │       ├── test_config_common.py [M]
│   │       ├── test_db.py [M]
│   │       ├── test_llm_invocation.py [M]
│   │       ├── test_llm_stream.py [N]
│   │       ├── test_models_v05.py [N]
│   │       └── test_vectorstore.py [N]
│   └── conftest.py [M]
├── .env.example [M]
├── .gitignore [M]
├── .importlinter [M]
├── AGENTS.md [M]
├── alembic.ini [M]
├── pyproject.toml [M]
├── README.md [M]
└── requirements-vector.txt [N]
~~~

保留：所有既有 Context README/__init__、原业务骨架、真实 .env、前端/部署/CI 和其他用户文件。Context 的唯一变化是本轮授权的十个空 interface 包/Router 文件。

## 3. 集中 ORM 和依赖关系

根路径 shared/infrastructure/db/models/：

| 文件 | 模型 / 表 |
| --- | --- |
| identity.py | SysUser/sys_user、SysRole/sys_role、SysUserRole/sys_user_role、SysRolePermission/sys_role_permission |
| practice.py | PracticeSession/practice_session、PracticeQuestion/practice_question、PracticeAnswer/practice_answer |
| sales.py | CrmLead/crm_lead |
| teaching.py | KnowledgeDocument/knowledge_document |
| conversation.py | ConversationMessage/conversation_message |
| __init__.py | 显式导入注册并导出以上十类 |

UUID 36 字符、外部 ID 128 字符、JSON、Decimal(8,2)、nullable/默认值、主外键、复合主键/唯一约束及七项复合索引按 v0.5 验证。时间用 UTCDateTime：aware 输入、UTC 存储、aware 读出；应用默认值不伪装成数据库 server_default。没有建课程、视频、FAQ、独立跟进、切片等清单外业务表；alembic_version 只是迁移管理表。

依赖：api → contexts / shared；Context Infrastructure → Shared ORM/技术组件，Domain 不依赖 ORM；Shared 不反向导入业务或 api；Common 不依赖基础设施。公共依赖现在位于 shared.infrastructure.web.dependencies，原 api.dependencies 兼容导出同一函数。

~~~python
from sqlalchemy import select
from shared.infrastructure.db.models import CrmLead
from shared.infrastructure.db import transaction

# sales 的 Repository，不在 Domain 使用 ORM；权限由用例验证。
async def get_lead(session, lead_id):
    return await session.scalar(select(CrmLead).where(CrmLead.lead_id == lead_id))

async def use_case(session, operation):
    async with transaction(session):
        await operation(session)  # Repository 只 flush；用例统一提交或回滚。
~~~

## 4. 初始化、配置与启动

~~~powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m shared.infrastructure.db.init_db
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
~~~

初始化同步入口：initialize_database(settings=None)。默认 DATABASE_URL=sqlite+aiosqlite:///./data/app.db；每人可改 data/sales.db 等独立文件。已有 .env 不自动改变；真实 .env 的 SHA256 与开工快照一致，未读出或展示其密钥。配置优先级：系统环境 > .env > Settings 默认。

完整变量见 .env.example；本轮补充 MILVUS_URI/TOKEN/TIMEOUT、COURSE_API_BASE_URL/TIMEOUT，保持 LLM_API_KEY/BASE_URL/MODEL/TEMPERATURE/MAX_TOKENS/TIMEOUT/MAX_RETRIES 等现有命名及别名兼容。LLM 配置按实际调用验证；JWT 生产强密钥与数据库/CORS 安全校验保持有效。Redis 默认禁用，选 Redis backend 则必须启用；不可用不伪造成功。

访问 /api/v1/docs、/api/v1/openapi.json、/api/v1/health、/api/v1/health/ready；生产关闭文档。健康检查不调用真实 LLM。启动不偷偷建表，初始化/迁移单独执行。未执行业务种子、未创建真实用户，也未向成员个人数据库写入业务数据。

## 5. Milvus Lite 使用与验证

~~~bash
python -m pip install -e ".[vector]"
python -m scripts.check_milvus_connection --temporary
~~~

已在项目 .venv 安装并验证 pymilvus==3.0.4、milvus-lite==3.2.2（Python 3.10.4 / Windows）。默认 MILVUS_URI=./data/vector.db；该版本实际为目录存储，不能理解为必须是单文件。按需初始化，不装可选依赖/未配置也不阻断无关模块。

~~~python
from shared.infrastructure.config.settings import get_settings
from shared.infrastructure.vectorstore import MilvusConnection

connection = MilvusConnection(get_settings())
try:
    client = connection.get_client()  # 异步请求用 await connection.aget_client()
    collections = client.list_collections()  # 阻塞方法在异步请求中放线程
finally:
    connection.close()
~~~

首次检查发现 SDK close 后 Lite 文件锁未释放；已在包装器内关闭指定路径服务，真实测试已验证连接、关闭、重开和临时目录删除。使用了当前固定版本的 server_manager.release_server；升级 SDK 必须重复生命周期测试。同一路径只能由一个进程/公共包装器管理，不清空其他库。

当前机器无需 WSL2 退路；其他机器如不兼容，记录实际错误并使用 WSL2 独立环境，不改变技术选型。远程 MILVUS_URI=HTTP(S) 地址，MILVUS_TOKEN 可选；本轮未配置正式远程服务，未验证远程索引/检索/迁移，不创建 Embedding、Collection 或 RAG 业务。

## 6. LLM、会话和 Router 调用

~~~python
from shared.infrastructure.llm import ainvoke_llm

async def ask(history):
    return await ainvoke_llm([
        {"role":"system", "content":"模块自己的 Prompt"}, *history,
    ], temperature=0.4)
~~~

invoke_llm(messages,temperature=None)->str；ainvoke_llm 同义异步；astream_llm 返回异步文本增量。业务多轮 history 保留 system/user/assistant 顺序。统一 Settings 改 Key/URL/Model 切兼容供应商，SDK 有限重试，超时/上游异常统一映射；流式连接取消/提前关闭已测试。消费端负责 SSE、领域 Schema 和 Agent 逻辑，不恢复生产 Fake 框架。

~~~python
# store 由 get_conversation_store 提供；identity 从服务端 get_current_identity 验签取得。
async def conversation_example(store, identity):
    item = await store.append_message(identity=identity, source="sales", role="user", message="你好")
    await store.append_message(identity=identity, source="sales", role="assistant", message="您好",
                               conversation_id=item.conversation_id)
    messages = await store.list_messages(identity=identity, source="sales",
                                        conversation_id=item.conversation_id, limit=50, after_sequence=0)
    return messages, await store.list_conversations(identity=identity, source="sales", page=1, page_size=20)
~~~

ConversationStore 每次新建 Session；append 独立消息事务，SQLite BEGIN IMMEDIATE、MySQL 首条锁+唯一约束+有限重试。owner/source 固定，访客互相隔离；查询不是任意传 user_id。身份依赖要求合法 Bearer，用户必须本地 active；get_current_user 拒绝访客。登录、访客签发端点、RBAC 和课程访问权限由对应业务实现。

五个 Context 的 interface/router.py 导出已有 router，分别 /practice、/sales、/teaching、/analytics、/admin。组员给现有对象加装饰器即可：

~~~python
# 仅说明写法，实际业务路径/参数/响应依冻结契约，不提交占位端点。
@router.get("/confirmed-path", name="sales_confirmed_operation")
async def handler():
    ...  # 调用本模块用例
~~~

不再加 /api/v1，不改 main.py/聚合；出题批改内部通过 practice 端口。单模块运行 python -m scripts.run_module sales --port 8002，复用唯一工厂。

## 7. 独立测试示例

~~~python
from fastapi import FastAPI
from fastapi.testclient import TestClient
from contexts.sales_assistant.interface.router import router

app = FastAPI()
app.include_router(router, prefix="/api/v1")
# 在测试中针对真实导入的 Shared/模块依赖设置 app.dependency_overrides。
try:
    with TestClient(app) as client:
        assert client.get("/openapi.json").status_code == 200
finally:
    app.dependency_overrides.clear()
~~~

Repository 使用临时 SQLite + 同一 Base，fixture 最后 dispose；Application 用 Mock Port/Repository；模型用 AsyncMock/MockTransport，不需要真实 Key。成员只写本人 tests/unit/<模块>、tests/integration/<模块>，建立后单独运行，不能为测试改正式 app 或根 fixture。

本轮组长修改 tests/conftest.py，将旧真实 PostgreSQL 默认夹具改为临时内存 SQLite 与实际 lifespan，避免健康测试连接用户/CI 外部库；不是修改或弱化业务测试。

## 8. 实际验证结果

| 检查 / 实际命令 | 结果 |
| --- | --- |
| python -m pytest tests/unit/shared tests/integration/shared tests/unit/test_health.py -q -o addopts= | **88 passed，12.75s** |
| 最后迁移日志隔离修正后：python -m pytest tests/integration/shared/test_db_initialization.py tests/integration/shared/test_shared_api.py tests/unit/test_health.py -q -o addopts= | **12 passed，5.39s** |
| python -m ruff check shared api scripts tests/unit/shared tests/integration/shared tests/conftest.py，并显式包含本轮迁移/Router 文件 | 通过；未关闭 lint 规则 |
| python -m ruff format --check（仅本轮51个 Python 文件） | 全部已格式化；没有全仓格式化 |
| .venv/Scripts/lint-imports.exe | **4 kept，0 broken**；76文件、114依赖 |
| python -m pip check | No broken requirements found |
| python -X utf8 -m scripts.check_milvus_connection --temporary | **exit 0**；真实连接/关闭/重开/临时路径清理通过 |
| python -X utf8 -m scripts.check_llm_connection | **exit 2**；缺 LLM_API_KEY、LLM_BASE_URL、LLM_MODEL，未发起请求 |
| 一次性 Python 内联脚本启动真实 Uvicorn（端口0分配空闲本地端口），使用临时迁移数据库与空模型配置 | health/ready/OpenAPI/docs 均200；服务器退出、临时库清理通过 |
| 文档 Python 代码块语法与导入检查 | 47 个引用符号在真实代码中存在 |
| git diff --check、暂存/新增文件和忽略规则检查 | 无差异空白错误，无暂存文件，密钥/数据库产物被忽略，示例资料未整目录忽略 |

相关阶段还执行：ORM/DB/会话/迁移/向量 Mock/Router 分组 **15 passed**；初始化专项 **3 passed**。这些是阶段结果，不与最终88相加。没有执行全项目业务回归、覆盖率门禁或真实业务 E2E。

开发中实际失败均已修正：Windows Alembic 中文配置解码、旧 PostgreSQL 健康夹具依赖、import-linter 中文配置解码和 Milvus 本地文件锁。import-linter 仅将显示名称改 ASCII，四条语义未弱化；Alembic 程序内运行不再重置宿主日志，异常也确保 Engine dispose。

## 9. 外部验证、限制与后续注意

| 服务/功能 | 状态与原因 |
| --- | --- |
| SQLite | 临时库十表 CRUD、FK/UQ、事务、迁移/保留数据、并发会话均通过；不操作生产/个人业务库 |
| MySQL 8 | 驱动/连接池配置及十表/索引方言编译通过；未提供已确认测试实例，未建立真实连接/跑并发 |
| Milvus Lite | 原生 Windows 真实临时库通过；未创建业务 Collection |
| 正式 Milvus | 未提供远程环境；连接、数据迁移、索引和检索兼容性待部署联调 |
| Redis | 禁用模式及 fakeredis/Mock 的读写/故障/原子脚本契约通过；未提供真实实例作显式验证 |
| 真实 LLM | 本机三项配置为空，真实联通未验证；Mock SDK 成功/超时/重试/流关闭通过，不伪造回答 |
| 老师课程 API | 仅有 getAllSubject/getFrontCourseList 名称，缺真实 URL、方法、参数、认证完整文档；只提供 HTTP 基础配置，不发猜测请求 |
| 原始需求规格 | 仓库可见文档引用了 FR/原文，但独立原始规格文件未找到；本轮按现存 v0.5 与用户授权实施，不补猜业务规则 |

SQL 切 MySQL：配置 mysql+asyncmy://...（建议数据库 utf8mb4），按同一 Alembic 升级，重新验证 JSON、UTC/Decimal、FK/UQ、并发/事务和已有数据迁移；不要合并各成员 SQLite 文件。SQLite 本地并发成功不等于 MySQL 并发已验证。

Milvus 切正式服务：由组长与领域共同确认版本、Embedding/维度、Collection/索引、检索和迁移策略；只改 URI 不代表所有业务兼容性自动通过。不要共享 Lite 文件锁或清空其他成员库。

仍未实现：业务 HTTP 接口、登录/刷新/访客签发 HTTP、RBAC/课程权限、会话删除/匿名转登录合并、JWT 撤销、复杂结构化输出/工具循环、统一 Token 计费、Embedding/文档切片/RAG、旧 FAQ/跟进库专项数据转换。旧库未版本化时显式拒绝，先备份/设计迁移，不能自动删除旧表。

## 10. 文档、Git 与下一步

AGENTS、README、团队开会协议、Agent 开工说明、Shared 指南、架构/API/端口、数据发布入口已同步；旧 PostgreSQL 方案和旧报告明确标为历史。集中 ORM 与 Router 独立规则一致，不再要求独立集成申请文件。

Git 审计：开工时已有 README 修改及大量未跟踪骨架；以全量开工文件快照补充检查，当前只改变上树授权范围，既有文件无删除、既有 Context 内容未改。git diff --stat 只统计跟踪的 README，因此不能代表全部范围。真实 .env 哈希未变，无 stage、commit、push、merge、切分支、stash、reset 或清理操作；本地运行数据没有加入 Git。README 的 LF→CRLF 提示来自当前 Git 配置，没有改写其他文件换行策略。

满足组员**开始独立开发/Mock 测试的公共代码条件**，尚需组长审核后发布/广播该公共 Git 基线。组员1可做练习/出题/批改端口与 Repository；组员2可做营销 Prompt/线索流程和课程 Adapter（等外部文档）；组员3可做文档索引/RAG 契约与业务流程；组员4可做登录/用户/RBAC 与学情读取。各自只修改本人目录/测试，公共需求在群聊或 PR 描述沟通；这份报告没有授权本 Agent 继续业务开发。
