# 码帮智教育智能体平台（mabangzhi-ai-platform）

面向营销客服、教学答疑、练习考试及学情管理的教育智能体平台。沿用 DDD、Ports & Adapters 模块化单体；本轮交付公共设施基线，业务功能由四名组员分别完成。

## 首轮开发后的协同入口（2026-12-12）

各模块的首轮报告已收集，当前Shared分支仍是公共骨架；报告中的业务代码尚未在本分支合入。新增文档：[第二轮Agent接入](docs/shared-agent-integration-v2.md)、[冲突与解决方案](docs/adr/20261212-shared-round1-reconciliation.md)、[本轮修改报告](docs/shared-round1-review-report.md)。本轮只协调文档，十表89列/配置/运行时代码保持原状。

新run.py、访客HTTP、身份桥接、answer_type、线上Embedding/Rerank配置等都属于后续待办，不能照需求单当成已可用功能。当前启动命令仍是下文uvicorn；成员的完成度和测试数不替代公共集成验收。

## 技术栈与本地方案

Python 3.10、FastAPI、Pydantic v2/Settings、SQLAlchemy 2.x async、Alembic、OpenAI SDK、HTTPX、pytest、Ruff、import-linter；前端沿用 Vue 3 + Vite + Pinia。

本地 SQLite + 可选 Milvus Lite，不强制 Docker、MySQL Server、Milvus Server 或 MinIO。Redis 按需要启用，默认内存 Cache/Memory。后期统一切 MySQL 8 和正式 Milvus。保留的 PostgreSQL 驱动兼容不代表当前部署选择。

## 目录和分工

~~~text
api/                          唯一 FastAPI 工厂、公共依赖、异常与路由聚合（组长）
shared/common/                异常、ID/时间/JSON 等纯工具
shared/infrastructure/
  config/ db/                 Settings、唯一 Base/Engine/Session、十表集中 ORM
  conversation/ vectorstore/  SQL 会话访问、按需 Milvus 连接
  llm/ http/ security/        真实模型、HTTP、密码/JWT/身份解析
  redis/ cache/ memory/       可选 Redis、缓存、短期记忆
  web/ observability/ tool_registry/
contexts/                     业务逻辑；各 HTTP 模块在 interface/router.py 导出 router
migrations/                   组长维护正式迁移
scripts/                      连通性检查和模块启动工具
frontend/ deploy/ .github/    组长负责前端、部署、CI
tests/                       unit / integration / e2e（沿用原结构）
docs/                        数据字典、接口/端口契约和接入说明
~~~

| 负责人 | 目录 | 模块/业务分支 |
| --- | --- | --- |
| 组员 1 | self_practice、exam_paper_generation、exam_grading | practice / feature/practice |
| 组员 2 | sales_assistant | sales / feature/sales |
| 组员 3 | teaching_assistant | teaching / feature/teaching |
| 组员 4 | learning_analytics、admin_console | analytics、admin / feature/analytics-admin |
| 组长 | Shared、全部 ORM、迁移、api、公共配置/依赖、前端、集成/部署 | feature/shared、feature/integration、feature/frontend |

## 快速开始（仓库根目录）

~~~powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
# 仅首次创建，已有 .env 不覆盖
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m shared.infrastructure.db.init_db
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
~~~

Linux/WSL 激活命令为 source .venv/bin/activate；首次用 test -f .env || cp .env.example .env。命令在根目录执行，相对数据路径也相对于当前工作目录。

访问 [Swagger](http://localhost:8000/api/v1/docs)、[OpenAPI](http://localhost:8000/api/v1/openapi.json)、[存活](http://localhost:8000/api/v1/health)、[就绪](http://localhost:8000/api/v1/health/ready)。生产环境关闭文档。存活不访问 LLM；就绪检查数据库及已启用 Redis，不消耗模型 Token。

五个业务 Router 已注册，但当前为空，不会出现虚假的业务端点。不自动初始化数据库；先执行初始化再使用需要表的功能。初始化只创建结构，不创建账号、课程或样例数据。

前端仍可在 frontend/ 执行 npm install、npm run dev；本轮没有开发前端业务页面。原 Docker 部署文件保留，当前本地开发不以其服务配置为前提。

## 配置和本地数据

只通过统一 Settings 读取配置，系统环境变量优先于 .env；.env.example 为无密钥模板。

| 配置 | 用途 |
| --- | --- |
| APP_ENV、APP_HOST、APP_PORT、API_PREFIX | 环境、模块启动监听、公共路径；development 兼容映射 dev |
| DATABASE_URL | 默认 sqlite+aiosqlite:///./data/app.db；也接受 sqlite:/// 并规范化 |
| MILVUS_URI、MILVUS_TOKEN、MILVUS_TIMEOUT | 默认 ./data/vector.db，远程使用正式 HTTP(S) 地址和可选 Token |
| LLM_API_KEY、LLM_BASE_URL、LLM_MODEL | 从供应商控制台填写兼容 API 配置；未配置时仅实际调用报错 |
| LLM_TEMPERATURE、LLM_MAX_TOKENS、LLM_TIMEOUT、LLM_MAX_RETRIES | 生成参数、超时、SDK 最多重试次数 |
| REDIS_ENABLED、REDIS_URL、REDIS_KEY_PREFIX | Redis 开关/连接/隔离；选 Redis backend 必须启用 |
| CACHE_BACKEND、MEMORY_BACKEND | 默认 memory；短期缓存/记忆不替代 SQL 事实 |
| JWT_SECRET_KEY、JWT_ALGORITHM、ACCESS_TOKEN_EXPIRE_MINUTES | 认证基础；签发前配置强密钥，生产启动禁止弱默认值 |
| COURSE_API_BASE_URL、COURSE_API_TIMEOUT | 老师课程 API 基础连接；真实路由/参数/认证尚待文档确认 |

完整参数见 .env.example 和 [Shared 指南](docs/shared-infrastructure-guide.md)。不要把 Key 发聊天、写源码或提交 Git。现有 .env 可能覆盖新的默认数据库路径；需要切换时由本人检查和修改，不由初始化程序覆盖。

每名成员本机可选 data/practice.db、data/sales.db、data/teaching.db、data/analytics-admin.db，以及不同 Milvus 路径/Redis 命名空间/端口。文件不共享、不合并、不上传；.gitignore 精确忽略数据库、日志、索引、缓存及虚拟环境，保留可能需要版本管理的示例资料。

## 集中 ORM 与事务

当前唯一结构来源为 [v0.5 数据字典](docs/数据库设计_v0.5.md) 和 [调用说明](docs/数据表调用说明_v0.5.md)，十张表已实现。发布入口见 [database-contract](docs/database-contract.md)。不要按旧 PostgreSQL 规划创建额外表。

~~~python
from sqlalchemy import select
from shared.infrastructure.db.models import CrmLead
from shared.infrastructure.db.session import transaction

# 在 sales 的 infrastructure Repository 中使用，由用例传入同一 AsyncSession。
async def find_lead(session, lead_id: str):
    return await session.scalar(select(CrmLead).where(CrmLead.lead_id == lead_id))

async def save_lead_in_use_case(session, lead):
    async with transaction(session):
        session.add(lead)
        await session.flush()  # Repository 可以 flush，不随意 commit。
~~~

统一 Base 在 shared.infrastructure.db.base；全部模型导出于 shared.infrastructure.db.models。成员不能重定义 ORM、Engine、Base 或迁移。Domain 使用领域对象，Repository 负责 ORM 映射，权限仍由后端验证。

初始化使用 Alembic，重复运行保留数据；已有未版本化表会拒绝自动处理，交组长检查旧 FAQ/跟进等数据。create_all() 仅可用于新建的隔离测试/开发库，不用于升级已有表。

## LLM 与公共会话最简调用

~~~python
from shared.infrastructure.llm import ainvoke_llm

async def reply(history: list[dict]) -> str:
    return await ainvoke_llm([
        {"role": "system", "content": "简明回答用户问题。"},
        *history,  # user/assistant 按时间顺序组成多轮上下文
    ], temperature=0.4)
~~~

同步函数用 invoke_llm，异步接口用 ainvoke_llm；返回 str。astream_llm 提供异步文本增量，消费端负责 SSE 格式和关闭迭代器。DeepSeek/Qwen 等仅改 Key/Base URL/Model；不做供应商工厂、不伪造回答、不提供生产 FakeLLM。业务 Prompt/Agent/结构化校验由本人领域实现。

~~~python
# store 由 app.state.conversations 或公共 get_conversation_store 依赖提供；
# identity 必须来自 get_current_identity / 服务端验签，不接受前端自报身份。
async def save_and_read(store, identity):
    first = await store.append_message(
        identity=identity, source="sales", role="user", message="你好",
    )
    await store.append_message(
        identity=identity, source="sales", role="assistant", message="您好",
        conversation_id=first.conversation_id,
    )
    return await store.list_messages(
        identity=identity, source="sales", conversation_id=first.conversation_id,
        limit=50, after_sequence=0,
    )
~~~

ConversationStore 使用统一工厂、每次新 Session 和独立消息事务，校验 owner/source，提供有序消息与会话分页。后台登录及 RBAC 尚由组员 4 实现；未配置 JWT 或未认证不会默认放行。

## Milvus Lite（按需安装，不阻塞其他模块）

~~~bash
python -m pip install -e ".[vector]"
python -m scripts.check_milvus_connection
~~~

可选版本固定为 pymilvus==3.0.4、milvus-lite==3.2.2；当前 Windows/Python 3.10 已实测连接、关闭、重开和临时路径清理。URI 默认 ./data/vector.db；该版本实际使用目录存储，不要求是单一文件，所有运行产物不进 Git。若其他机器不兼容，记录实际错误并在 WSL2 建独立虚拟环境安装相同可选依赖，不替换向量库技术。

~~~python
from shared.infrastructure.config.settings import get_settings
from shared.infrastructure.vectorstore import MilvusConnection

connection = MilvusConnection(get_settings())  # 此时不打开库
try:
    client = connection.get_client()  # async 代码使用 await connection.aget_client()
    collections = client.list_collections()  # 仅连接检查，不自动建立业务 Collection
finally:
    connection.close()
~~~

连接包装负责释放本地服务锁。业务持有连接期间不要自行创建另一个指向同一路径的客户端；同一 Lite 路径只由一个进程管理。Embedding、维度、Collection、切片、检索和 RAG 由 teaching/sales 按后续确认契约开发。

## Router 独立开发和运行

五个 Context 的 interface/router.py 各有 router 对象，已在 api/routes/business.py 显式注册。将业务装饰器加到自己的文件，不改 main.py 或公共聚合。

~~~python
# 说明示例：在本人 router.py 复用现有 router，不重新定义前缀。
# 真正路径、参数和响应必须服从冻结契约，不能照抄示例新建业务端点。
@router.get("/your-confirmed-path", name="sales_your_operation")
async def your_operation():
    ...  # 调用本模块用例；在实际开发时补齐，不提交占位业务端点。
~~~

模块前缀 /practice、/sales、/teaching、/analytics、/admin；公共入口仅拼一次 /api/v1。出题和批改不独立暴露 HTTP，通过 practice 端口交互。

~~~bash
python -m scripts.run_module sales --port 8002
~~~

该命令复用唯一 create_app(module="sales")，仅挂载 sales + 公共健康检查，不另建正式 FastAPI 应用。仅是独立调试入口，其他领域尚未完成不影响本模块测试。

## 测试、检查与协作

~~~bash
python -m pytest tests/unit/shared tests/integration/shared tests/unit/test_health.py -q
python -m ruff check shared api scripts tests/unit/shared tests/integration/shared
lint-imports
python -m scripts.check_llm_connection
~~~

最后一条为显式真实模型冒烟，缺配置会明确退出；普通测试全用 Mock，不花真实 Token。模块业务测试按现有结构在本人目录建立后，运行该目录，例如 tests/unit/sales 和 tests/integration/sales；不要为了运行测试改 main.py、根 conftest.py 或其他成员代码。

Router 测试示例：

~~~python
from fastapi import FastAPI
from fastapi.testclient import TestClient
from contexts.sales_assistant.interface.router import router

app = FastAPI()
app.include_router(router, prefix="/api/v1")
# app.dependency_overrides[模块实际依赖函数] = 测试替代
with TestClient(app) as client:
    assert client.get("/openapi.json").status_code == 200
# 若添加 dependency_overrides，fixture 结束必须 clear() 并关闭资源。
~~~

main 稳定、develop 集成，各自 feature 分支；同一个工作区同时只让一个 Agent 写代码。提交前检查 status/diff/diff --check 和新增文件，只暂存本人文件；未经当前开发者授权不自动 commit/push/merge。公共需求在群聊或 PR 描述提出，由组长统一改；不再创建独立集成申请文件。可以先 Mock 公共依赖继续开发。公共或跨模块冲突交组长，不盲点“全部采用我的/对方的”。

## 文档入口

| 文档 | 面向谁 / 内容 |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Agent 必须遵守的权限、DDD、Git、测试规范 |
| [开会版协作协议](docs/team-meeting-guide.md) | 组员快速看懂分工、公共文件、冲突和提交 |
| [Agent 开工说明](docs/team-agent-guide.md) | 发给业务开发 Agent 的任务模板与检查步骤 |
| [Shared 接入指南](docs/shared-infrastructure-guide.md) | 准确导入路径、签名、示例与已知限制 |
| [架构](docs/architecture.md) / [API](docs/api-contract.md) / [端口](docs/port-contract.md) | 分层、成功/错误协议、公共能力契约 |
| [数据库发布入口](docs/database-contract.md) | 唯一当前数据基线与 v0.5 原文链接 |
| [本轮交付报告](docs/public-infrastructure-delivery.md) | 实际文件树、测试结果、外部验证状态及已知限制 |

内部项目，未授权禁止外传。
