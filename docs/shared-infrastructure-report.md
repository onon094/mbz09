> 历史文档说明：本页记录早期 Shared 交付历史；当前集中 ORM、Router 与测试结果以 [本轮交付报告](public-infrastructure-delivery.md) 和 [Shared 指南](shared-infrastructure-guide.md) 为准，历史“无业务表”等描述已过期。

# LLM 冗余代码清理结果

- 模块 / 分支 / 需求编号：Shared LLM / master / 本次冗余清理（无外部 Issue 编号）。
- 已完成：实际删除 fake.py、structured.py、base.py，以及无业务引用的旧类型、工厂、适配器别名和 chat/stream/generate 包装。
- 当前 LLM 目录仅 __init__.py、client.py，包内源码从 609 行减至 170 行（含注释及空行）。
- 接口：保留 invoke_llm/ainvoke_llm、LLMClient.invoke/ainvoke、get_llm_client/close_llm_client 和 API get_llm 依赖；旧 Port 无业务消费者，移除决定见 [决策记录](adr/20261210-simplify-shared-llm.md)。
- 验证：相关集合 39 passed in 4.90s / 0 failed，Ruff 通过，import-linter 4 kept / 0 broken。测试文件均保留，只调整已撤销功能对应的过时用例，保留实际调用、重试、超时、上下文和安全异常验证。
- 公共文件授权：本次清理属于已授权 Shared/必要 API/配置/测试/文档范围。
- 待组长事项：无额外装配步骤；仓库外如有旧接口调用者，需要改用统一文本调用。
- 风险与已知限制：真实模型待填写 .env 后验证；本次没有额外模型联网调用，没有全项目回归。
- 当前状态：清理完成。业务 Context、前端、README 和本机 .env 未修改；未暂存、提交、推送或合并。

## 本次删除与修改路径

- 修改：tests/unit/shared/test_llm_invocation.py
- 修改：tests/unit/shared/test_llm.py
- 修改：tests/unit/shared/test_config_common.py
- 修改：tests/integration/shared/test_shared_api.py
- 修改：tests/integration/shared/test_migrations.py
- 修改：.env.example
- 修改：scripts/check_llm_connection.py
- 修改：docs/shared-infrastructure-guide.md
- 修改：docs/port-contract.md
- 删除：shared/infrastructure/llm/base.py
- 修改：api/main.py
- 删除：shared/infrastructure/llm/fake.py
- 修改：shared/infrastructure/llm/client.py
- 删除：shared/infrastructure/llm/structured.py
- 修改：shared/infrastructure/llm/__init__.py
- 修改：shared/infrastructure/config/settings.py
- 新增：docs/adr/20261210-simplify-shared-llm.md
- 修改：docs/shared-infrastructure-report.md（本次记录）

## 实际测试命令

~~~text
python -m pytest tests/unit/shared/test_llm.py tests/unit/shared/test_llm_invocation.py tests/unit/shared/test_config_common.py tests/unit/shared/test_security_tools_http.py::test_production_config tests/integration/shared/test_shared_api.py::test_lifecycle_health_and_shared_dependencies tests/integration/shared/test_shared_api.py::test_startup_failure_releases_partial_resources -q -o addopts=
python -X utf8 -c "from importlinter.cli import lint_imports; lint_imports()"
~~~

使用仓库 .venv/Scripts/python.exe 执行；Ruff 只检查本次修改的 Python 文件。

---

> 以下为前两阶段历史快照，其中保留兼容文件的说明已被本次删除结果取代。

# LLM 简化变更记录

- 模块 / 分支 / 需求编号：Shared LLM / master / 本次 LLM 简化任务（无外部 Issue 编号）。
- 已完成：统一 invoke_llm / ainvoke_llm，分别使用 OpenAI / AsyncOpenAI；按 Settings 切换兼容模型，无供应商分支。
- 返回文本字符串，完整按序传递 System/User/Assistant 消息；None 温度使用配置，0 保留。
- 超时、有限重试由 SDK 统一处理；异常映射原公共 LLMError/LLMTimeoutError/LLMOutputError，不输出密钥或上游原文。
- 原 LLMPort、chat/stream/generate、旧类型及构造名称保留兼容；Fake/结构化辅助只保留旧代码和历史测试兼容，不在默认客户端路径执行。
- 已按用户后续授权新建本机 .env，Key/URL/Model 留空；通过独占创建防止覆盖已有文件，.env 已被现有 Git ignore 排除。
- 测试：相关集合 **44 passed in 5.88s / 0 failed**，Ruff 通过，import-linter 4 kept / 0 broken；没有全项目回归。
- 连通性检查：已执行一次脚本，退出码 2；缺少 LLM_API_KEY/LLM_BASE_URL/LLM_MODEL，未发起网络请求。用户将后续填写配置，故真实连通性待验证。
- 公共文件授权：本次 Shared/配置/必要 API 清理均已获授权；未修改 Context、前端、README 或根测试夹具，未提交/推送/合并。
- 待集成 / 状态：代码完成；填好 .env 后运行下方连通性命令。业务装配无额外登记项。
- 风险：真实模型尚未验证；历史兼容代码仍保留，后续确认没有消费者后再协调移除。

## 实际修改文件

- tests/unit/shared/test_security_tools_http.py
- tests/unit/shared/test_llm.py
- tests/unit/shared/test_config_common.py
- shared/infrastructure/llm/__init__.py
- shared/infrastructure/llm/client.py
- shared/infrastructure/llm/base.py
- .env.example
- docs/shared-infrastructure-report.md
- docs/shared-infrastructure-guide.md
- docs/port-contract.md
- shared/infrastructure/config/settings.py
- api/main.py
- tests/unit/shared/test_llm_invocation.py
- scripts/check_llm_connection.py
- .env（新增本机配置，已忽略，不提交）

## 本次实际测试命令

~~~text
python -m pytest tests/unit/shared/test_llm.py tests/unit/shared/test_llm_invocation.py tests/unit/shared/test_config_common.py tests/unit/shared/test_security_tools_http.py::test_production_config tests/integration/shared/test_shared_api.py::test_lifecycle_health_and_shared_dependencies tests/integration/shared/test_shared_api.py::test_startup_failure_releases_partial_resources -q -o addopts=
python -m scripts.check_llm_connection
python -X utf8 -c "from importlinter.cli import lint_imports; lint_imports()"
~~~

Ruff 仅检查本次修改的 Python 文件。前两条命令均由仓库 .venv/Scripts/python.exe 执行。

---

> 以下为原 Shared 建设阶段的历史快照；LLM 当前接口以本页上方和 Shared 接入说明为准。

# Shared 公共基础设施交付报告

- 模块 / 分支 / 需求编号：Shared、公共 API 装配 / master（保持原分支）/ SHARED-INFRA-20261210（本阶段工作标识）。
- 当前状态：公共模块完成，可供四名组员基于 Fake / 临时 SQLite / 内存或模拟 Redis 开始开发；业务系统联调及真实外部服务验收待组长执行。
- 公共文件改动：本次由组长明确授权，范围为 Shared、必要 API、配置依赖、Alembic metadata、Shared 测试和说明文档。
- 不进入业务开发；没有业务 Router、业务 Service、业务 ORM、业务迁移；没有 commit、stage、push、merge、fetch、stash 或分支切换。
- 仓库需求规格、分组规划原文未找到；已阅读 AGENTS.md、README、架构、API、端口、数据库及部署文档。
- 用户确认沿用旧 HTTP 响应协议，新增可选 envelope helper，不全局切换协议。

## 阶段记录

| 阶段 | 实际工作 | 验证 |
| --- | --- | --- |
| 一 | 读取现状/契约、保存任务开始文件快照、确认接口兼容与授权路径 | 分支 master；README 原有修改，项目大部分为未跟踪骨架 |
| 二 | Settings、兼容别名、安全生产校验、异常、JSON/时间/脱敏、分页/响应 helper | 与三合并首批 6 项通过 |
| 三 | 唯一 DeclarativeBase.metadata、异步引擎、Session、事务、外键、健康检查、Alembic | 临时 SQLite 提交/回滚/健康通过；最终包含空 metadata 升级及 MySQL 池验证 |
| 四 | 保留旧 LLM 接口；LLMPort 扩展；SDK/Fake、结构化输出、流释放、重试/并发控制 | 与五合并 26 项通过 |
| 五 | 可选 Redis、Key 编码、内存/Redis Cache 和短期 Memory | 缓存/记忆双适配器契约、隔离、TTL、原子写入及异常测试通过 |
| 六 | HTTP、Argon2/JWT、日志、ContextVar、工具注册/校验/受控调用 | 与七合并 39 项通过，初次覆盖率 91% |
| 七 | 应用资源生命周期、模块依赖复用、错误处理、CORS、存活/就绪 | 最终 Uvicorn 真正本地启停成功；健康均为 200，资源关闭验证通过 |
| 八 | 补充资源异常清理、Redis 启用、迁移测试、接口指南、AST 签名、范围核验 | 最终 48 passed / 0 failed；覆盖率 91.77%；Ruff 通过；4 条架构契约通过 |

过程中的验证问题均已处理：安装子进程绕过失效代理（不改系统配置）；import-linter 用 UTF-8 读取中文配置；
启动失败清理测试曾误 mock 只读实例方法，已改为类级拦截并复验通过。最终不存在失败测试。最后补充了非法模型响应的安全失败日志测试，最终集合增至 48 项。

## 公共能力与依赖关系

完整职责、配置列表、方法说明和四名组员示例见 [接入指南](shared-infrastructure-guide.md)。
依赖方向：

~~~text
api（资源装配/请求依赖/handlers/health）
 ├─ Context 未来显式注入的业务贡献（本阶段未注册）
 └─ Shared infrastructure
      ├─ config -> Pydantic Settings
      ├─ db -> SQLAlchemy + aiosqlite/asyncmy/asyncpg
      ├─ llm -> OpenAI SDK + Pydantic
      ├─ redis/cache/memory -> redis.asyncio
      ├─ http -> HTTPX
      ├─ security -> Argon2 / PyJWT
      ├─ tool_registry -> JSON Schema
      ├─ web/observability -> Starlette / logging / ContextVar
      └─ common -> Python 标准库
~~~

所有技术设施无反向业务依赖。API 中 app 资源按生命周期持有并复用，关闭时释放；
缓存/记忆按 app + module 隔离。原 get_engine/get_llm_client 独立脚本兼容入口仍保留，脚本须自行关闭。
Web 用例通过请求依赖获取 Session/客户端，禁止自行建立另一套全局连接。

## 契约及行为

- 保留 /api/v1/health、/api/v1/health/ready 路径及成功对象结构。就绪由原 unchecked 占位变为真实 SELECT 1/ping；不可用返回 503。
- X-Request-Id 安全接收或生成，在日志/响应中一致，ContextVar 并发隔离且退出重置。
- 成功对象、分页结构及原字符串错误码继续使用；新增 details 安全字段；校验错误剥离原始 input/ctx。
- 保留 BaseLLMClient.chat/stream；LLMPort 增加 generate/aclose；LLMResponse 增加耗时/finish_reason/总 token/tool_calls，未提供的 token 值为 None。
- MemoryStore 旧方法保留，MemoryPort 增加 get_messages/add_messages/recent。search 仍是既有字面子串实现。
- 新 CachePort 方法完整见指南及下方源码签名。Key 为项目:环境:模块:资源:ID，分段编码防止边界歧义。
- 配置新名称支持旧别名，不写真实 .env。默认 SQLite + FakeLLM + 内存，无真实模型密钥也能启动。
- 生产强密钥与数据库显式配置校验；独立 TokenService 不冻结用户/角色/RBAC 身份契约。
- 新增公共错误及业务命名空间规则见指南；未提前定义具体领域错误。

## 实际执行命令与结果

所有命令的 Python 指向仓库 .venv/Scripts/python.exe，版本 3.10.4。
最终测试只在子进程中覆盖以下环境：DATABASE_URL=sqlite+aiosqlite:///:memory:、LLM_PROVIDER=fake、
REDIS_ENABLED=false、CACHE_BACKEND=memory、MEMORY_BACKEND=memory；原 tests/conftest.py 未修改。
测试中 Redis 启用行为通过显式 app Settings 与 fakeredis 单独覆盖。

~~~powershell
# 最终集合实际通过 Python 子进程内 os.environ.update 后调用 pytest.main；
# 下列参数与实际执行一致（-o addopts= 使最终统计显示）。
.\.venv\Scripts\python -m pytest tests/unit/shared tests/integration/shared tests/unit/test_health.py -q --cov=shared --cov=api --cov-report=term-missing --cov-fail-under=80 -o addopts=
# 48 passed in 4.73s；0 failed；1081/1178 statements，91.77%

.\.venv\Scripts\python -m ruff check shared api tests/unit/shared tests/integration/shared migrations/env.py
# All checks passed!

.\.venv\Scripts\python -X utf8 -c "from importlinter.cli import lint_imports; lint_imports()"
# 54 files, 68 dependencies; 4 kept, 0 broken

.\.venv\Scripts\python -m pip check
# No broken requirements found.

git status --short
git branch --show-current
git diff --stat
git diff
git diff --check
git diff --cached --stat
~~~

Ruff 仅格式化本任务实际变更的 Python 文件；未全仓格式化。
Alembic 集成测试实际运行 sys.executable -X utf8 -m alembic upgrade head，
数据库为 pytest tmp_path 下独立文件，升级成功且只出现 alembic_version 表。
另通过程序化 uvicorn.Server + 127.0.0.1 随机空闲端口实际启动应用，
HTTPX trust_env=False 发起本地 GET，两个健康端点 200；退出后 engine 清除，HTTP client closed。
此检查未创建后台常驻服务。

## 架构检查结果

| 契约 | 结果 |
| --- | --- |
| api → contexts → shared 层次 | KEPT |
| Shared 禁止依赖 API/Context | KEPT |
| 原七个 Context 独立规则 | KEPT，未弱化 |
| 新增 Common 禁止依赖基础设施/API/Context | KEPT |

现有 Context 互相独立的配置未擅自改成生产者例外；将来 practice 生产者的具体依赖获批集成时，
由组长精确增加规则例外，不能关闭检查。

## 真实外部服务验证

| 设施 | 本阶段已验证 | 真实服务状态及原因 |
| --- | --- | --- |
| SQLite | 临时文件/内存连接、外键、Session、提交/回滚、健康、迁移 | 已真实本地验证 |
| MySQL 8 | asyncmy 驱动创建、池参数、URL 切换 | 未连接；未提供隔离 MySQL 测试实例 |
| PostgreSQL | 保留原 asyncpg URL 能力 | 未连接；不属于本次目标数据库验收 |
| Redis | fakeredis 双适配器契约、Lua、事务、TTL、并发、不可用、app 启用/禁用/关闭 | 未连接真实服务；避免使用共享资源 |
| OpenAI Compatible / DeepSeek / Qwen | 真实 SDK + HTTPX MockTransport，响应/用量、401/400/429/500、超时、重试边界、并发、流关闭 | 无模型联网调用；未提供测试 key，避免 token 消耗 |
| 通用 HTTP | MockTransport 的状态/JSON/安全方法重试；本地 Uvicorn HTTP 实测 | 未请求业务课程系统；无授权测试端点 |

## 接入及待组长集成

四名组员现在可以从接入指南使用相同 LLMPort/CachePort/MemoryPort、Base 与 Session 技术能力。
practice 的出题和批改仍经原端口装配；sales/teaching 的长期会话由本领域持久化；
analytics/admin 各自实现统计和用户权限业务。所有业务 Router、ORM 注册、真实依赖参数和业务工具注册由组长后续显式聚合。
本阶段无额外业务集成申请、无业务迁移、无新增外部常驻服务。

接入前建议组长将本公共基线经 review/CI 发布，四名组员同步同一基线；
本任务未提交或合并，因此“可开发”不等于所有成员的工作树已获取代码，也不等于已上线。

## 风险、技术债务与扩展项

- 原文档包含 PostgreSQL/pgvector 规划，与本次 SQLite/MySQL 及 Python 3.10 基线有差异；已在指南明确。本阶段未扩展修改部署/前端/旧 README。
- 未提供需求规格/分组规划原文，不能声称已逐项核对未提供的资料。
- 不实现长期语义/向量记忆、业务 RAG、完整 SSE 路由、复杂流工具调用、多轮工具消息、Agent 自主执行循环。
- Tool Calling 默认禁用；供应商能力须验证后显式配置。当前只支持首轮传参及 tool_calls 提取。
- 内存缓存/记忆仅在单进程内共享，重启会丢失；多 worker 状态一致性须用 Redis。
- Redis 不可用时抛标准异常并影响启用状态下就绪；不会隐式降级为另一份状态。
- JWT 仅技术原语，无 refresh/撤销/用户模型/RBAC；身份业务契约仍由 admin/组长确认。
- 日志脱敏不是个人信息识别系统，调用方不得记录完整 prompt、资料或答复。
- SQLite 和 MySQL 业务模型/已有数据跨库迁移尚未发生，未来模型需按数据库兼容性单独验证。
- 依赖采用明确直接版本，但仓库尚无完整传递依赖 lockfile；本次 pip check 已通过。
- 真实服务验证及生产联调待组长安排；不能把 Mock 验证描述为真实模型或线上验收。

## Git 范围核验

开工时 README 已有修改，且 api/shared/docs/config 等骨架未跟踪。
因此普通 git diff --stat 只显示用户原有 README 差异，无法覆盖大部分本次工作。
本阶段额外使用开工文件内容快照，逐文件比对新增/修改路径，并执行 git diff --no-index --check；
no-index 的差异退出码 1 不表示空白错误，所有文件均无空白诊断。
36 个受保护文件（业务 Context、前端、README、AGENTS、根 fixture、原健康测试）哈希与开工一致；
越权变更为 0。文档中 15 个 Python 代码块语法检查通过，30 个 Shared/API 导入符号已与实际模块核对。真实 .env 未读写，未删除原测试；Git index 为空，未提交。
.venv/.coverage/测试缓存由已有 ignore 排除，默认数据库扩展名使用已有 ignore 覆盖的 .sqlite3；
无密钥、数据库或运行产物加入本次交付文件清单。

## 本次实际新增与修改文件树

下方 A/M 是相对于**本次任务开始的文件快照**，不是 Git index 状态。

~~~text
├── .env.example [M]
├── .importlinter [M]
├── api/
│   ├── dependencies.py [M]
│   ├── handlers.py [M]
│   ├── main.py [M]
│   └── routes/
│       └── health.py [M]
├── docs/
│   ├── shared-infrastructure-guide.md [A]
│   └── shared-infrastructure-report.md [A]
├── migrations/
│   └── env.py [M]
├── pyproject.toml [M]
├── requirements.txt [M]
├── shared/
│   ├── common/
│   │   ├── exception/
│   │   │   └── errors.py [M]
│   │   └── util/
│   │       └── data.py [A]
│   └── infrastructure/
│       ├── cache/
│       │   ├── __init__.py [A]
│       │   ├── base.py [A]
│       │   └── store.py [A]
│       ├── config/
│       │   └── settings.py [M]
│       ├── db/
│       │   ├── __init__.py [M]
│       │   ├── base.py [A]
│       │   └── session.py [M]
│       ├── http/
│       │   ├── __init__.py [A]
│       │   └── client.py [A]
│       ├── llm/
│       │   ├── __init__.py [M]
│       │   ├── base.py [M]
│       │   ├── client.py [M]
│       │   ├── fake.py [A]
│       │   └── structured.py [A]
│       ├── memory/
│       │   ├── __init__.py [M]
│       │   ├── base.py [M]
│       │   ├── factory.py [A]
│       │   ├── redis.py [A]
│       │   └── store.py [M]
│       ├── observability/
│       │   ├── context.py [A]
│       │   └── logging.py [M]
│       ├── redis/
│       │   ├── __init__.py [A]
│       │   └── client.py [A]
│       ├── security/
│       │   ├── __init__.py [A]
│       │   └── tokens.py [A]
│       ├── tool_registry/
│       │   └── registry.py [M]
│       └── web/
│           ├── middleware.py [M]
│           └── responses.py [A]
└── tests/
    ├── integration/
    │   └── shared/
    │       ├── test_migrations.py [A]
    │       └── test_shared_api.py [A]
    └── unit/
        └── shared/
            ├── test_cache_memory.py [A]
            ├── test_config_common.py [A]
            ├── test_db.py [A]
            ├── test_llm.py [A]
            └── test_security_tools_http.py [A]
~~~

## 公共签名清单（从当前源码 AST 提取）

以下是实际定义；无返回注解处按源码保留。下划线私有方法不列出，__init__ 除外。

### api/dependencies.py

~~~python
class Pagination():
    def offset(self) -> int: ...
    def limit(self) -> int: ...
def pagination(page: int=Query(1, ge=1, description='页码，从 1 开始'), page_size: int=Query(20, ge=1, le=100, description='每页条数，最大 100')) -> Pagination: ...
def get_settings_dependency(request: Request): ...
def get_llm(request: Request): ...
def get_cache(request: Request): ...
def get_memory(request: Request): ...
def get_http_client(request: Request): ...
def get_tool_registry(request: Request): ...
async def get_db(request: Request): ...
def cache_dependency(module: str): ...
def memory_dependency(module: str): ...
~~~

### api/main.py

~~~python
async def lifespan(app: FastAPI): ...
def create_app(settings: Settings | None=None) -> FastAPI: ...
~~~

### shared/common/exception/errors.py

~~~python
class AppError(Exception):
    def __init__(self, message: str | None=None, *, code: str | None=None, details: dict | None=None): ...
class ValidationError(AppError):
    ...
class NotFoundError(AppError):
    ...
class ConflictError(AppError):
    ...
class UnauthorizedError(AppError):
    ...
class ForbiddenError(AppError):
    ...
class UpstreamError(AppError):
    ...
class BusinessError(AppError):
    ...
class RateLimitError(AppError):
    ...
class DatabaseError(AppError):
    ...
class CacheError(UpstreamError):
    ...
class LLMError(UpstreamError):
    ...
class LLMTimeoutError(LLMError):
    ...
class LLMOutputError(LLMError):
    ...
class ToolExecutionError(AppError):
    ...
AuthenticationError = UnauthorizedError
PermissionDeniedError = ForbiddenError
ResourceNotFoundError = NotFoundError
ExternalServiceError = UpstreamError
~~~

### shared/common/util/data.py

~~~python
def utc_now() -> datetime: ...
def in_timezone(value: datetime, zone: str='Asia/Shanghai') -> datetime: ...
def natural_day_bounds(day: date, zone: str='Asia/Shanghai') -> tuple[datetime, datetime]: ...
def iso8601(value: datetime) -> str: ...
def json_dumps(value) -> str: ...
def json_loads(value: str): ...
def fingerprint(value) -> str: ...
def clean_text(value: str) -> str: ...
def redact(value): ...
~~~

### shared/common/util/ids.py

~~~python
def new_id(prefix: str='') -> str: ...
def new_trace_id() -> str: ...
~~~

### shared/infrastructure/cache/base.py

~~~python
class CachePort(Protocol):
    async def get(self, key: str) -> Any | None: ...
    async def set(self, key: str, value: Any, ttl: int | None=None) -> None: ...
    async def delete(self, key: str) -> bool: ...
    async def exists(self, key: str) -> bool: ...
    async def ttl(self, key: str) -> int: ...
    async def expire(self, key: str, seconds: int) -> bool: ...
    async def increment(self, key: str, amount: int=1) -> int: ...
~~~

### shared/infrastructure/cache/store.py

~~~python
def valid_ttl(value): ...
class InMemoryCacheAdapter():
    def __init__(self, module='shared', *, default_ttl=300, max_entries=10000, clock=time.monotonic, settings=None): ...
    async def get(self, key): ...
    async def set(self, key, value, ttl=None): ...
    async def delete(self, key): ...
    async def exists(self, key): ...
    async def ttl(self, key): ...
    async def expire(self, key, seconds): ...
    async def increment(self, key, amount=1): ...
class RedisCacheAdapter():
    def __init__(self, client, module='shared', *, default_ttl=300, settings=None): ...
    async def get(self, key): ...
    async def set(self, key, value, ttl=None): ...
    async def delete(self, key): ...
    async def exists(self, key): ...
    async def ttl(self, key): ...
    async def expire(self, key, seconds): ...
    async def increment(self, key, amount=1): ...
def create_cache(settings, client=None, *, module='shared'): ...
~~~

### shared/infrastructure/config/settings.py

~~~python
class Settings(BaseSettings):
    def database_driver(cls, value: str) -> str: ...
    def valid_timezone(cls, value: str) -> str: ...
    def valid_prefix(cls, value: str) -> str: ...
    def valid_backends(self): ...
    def app_debug(self) -> bool: ...
    def database_echo(self) -> bool: ...
    def llm_timeout(self) -> float: ...
    def cors_allowed_origins(self) -> list[str]: ...
def get_settings() -> Settings: ...
~~~

### shared/infrastructure/db/base.py

~~~python
class Base(DeclarativeBase):
    ...
~~~

### shared/infrastructure/db/session.py

~~~python
def create_engine(settings: Settings) -> AsyncEngine: ...
def get_engine() -> AsyncEngine: ...
def get_session_factory() -> async_sessionmaker[AsyncSession]: ...
def SessionLocal() -> AsyncSession: ...
async def get_db() -> AsyncGenerator[AsyncSession, None]: ...
async def transaction(session: AsyncSession): ...
async def check_database(engine: AsyncEngine | None=None) -> bool: ...
async def dispose_engine() -> None: ...
~~~

### shared/infrastructure/http/client.py

~~~python
class HTTPClient():
    def __init__(self, *, timeout=10, max_retries=2, client=None, base_url='', headers=None): ...
    async def request(self, method: str, url: str, **kwargs): ...
    async def request_json(self, method: str, url: str, **kwargs): ...
    async def get(self, url: str, **kwargs): ...
    async def post(self, url: str, **kwargs): ...
    async def aclose(self): ...
~~~

### shared/infrastructure/llm/base.py

~~~python
class ChatMessage():
    role: Role
    content: str
    name: str | None = None
class TokenUsage():
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
class LLMResponse():
    content: str
    model: str = ''
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    total_tokens: int | None = None
    finish_reason: str | None = None
    latency: float = 0.0
    tool_calls: list[dict] = field(default_factory=list)
    def usage(self) -> TokenUsage: ...
class LLMOptions():
    temperature: float | None = None
    max_tokens: int | None = None
    model: str | None = None
class LLMRequest():
    messages: list[ChatMessage]
    options: LLMOptions = field(default_factory=LLMOptions)
    source: str = 'shared'
class BaseLLMClient(Protocol):
    async def chat(self, messages: list[ChatMessage], *, temperature: float=0.7, max_tokens: int | None=None, tools: list[dict] | None=None) -> LLMResponse: ...
    def stream(self, messages: list[ChatMessage], **kwargs: Any) -> AsyncIterator[str]: ...
class LLMPort(BaseLLMClient, Protocol):
    async def generate(self, request: LLMRequest) -> LLMResponse: ...
    async def aclose(self) -> None: ...
~~~

### shared/infrastructure/llm/client.py

~~~python
class OpenAICompatibleClient():
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float=60, *, max_retries: int=2, max_concurrency: int=8, max_tokens: int=2048, client=None, supports_tools: bool=False, temperature: float=0.7): ...
    async def chat(self, messages: list[ChatMessage], *, temperature: float=0.7, max_tokens: int | None=None, tools: list[dict] | None=None) -> LLMResponse: ...
    async def generate(self, request: LLMRequest) -> LLMResponse: ...
    async def stream(self, messages: list[ChatMessage], **kwargs: Any) -> AsyncIterator[str]: ...
    async def aclose(self): ...
OpenAICompatibleAdapter = OpenAICompatibleClient
def create_llm_client(settings: Settings) -> LLMPort: ...
def get_llm_client() -> BaseLLMClient: ...
async def close_llm_client(): ...
~~~

### shared/infrastructure/llm/fake.py

~~~python
class FakeLLMAdapter():
    def __init__(self, response='fake response', *, responses=None): ...
    def call_count(self): ...
    async def chat(self, messages, *, temperature=0.7, max_tokens=None, tools=None): ...
    async def generate(self, request: LLMRequest): ...
    async def stream(self, messages, **kwargs): ...
    async def aclose(self): ...
~~~

### shared/infrastructure/llm/structured.py

~~~python
def parse_json(content: str): ...
def parse_structured(content: str, schema: type[T]) -> T: ...
async def generate_structured(client: BaseLLMClient, messages: list[ChatMessage], schema: type[T], *, max_attempts: int=2) -> T: ...
~~~

### shared/infrastructure/memory/base.py

~~~python
class MemoryItem():
    key: str
    content: str
    metadata: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda : datetime.now(timezone.utc))
class MemoryStore(Protocol):
    async def add(self, namespace: str, item: MemoryItem) -> None: ...
    async def search(self, namespace: str, query: str, top_k: int=5) -> list[MemoryItem]: ...
    async def clear(self, namespace: str) -> None: ...
class MemoryPort(MemoryStore, Protocol):
    async def get_messages(self, namespace: str) -> list[MemoryItem]: ...
    async def add_messages(self, namespace: str, items: list[MemoryItem]) -> None: ...
    async def recent(self, namespace: str, limit: int) -> list[MemoryItem]: ...
~~~

### shared/infrastructure/memory/factory.py

~~~python
def create_memory(settings, client=None, *, module='shared'): ...
~~~

### shared/infrastructure/memory/redis.py

~~~python
class RedisMemoryAdapter():
    def __init__(self, client, *, module='shared', max_messages=50, ttl=1800, settings=None): ...
    async def add(self, namespace: str, item: MemoryItem) -> None: ...
    async def add_messages(self, namespace: str, items: list[MemoryItem]) -> None: ...
    async def get_messages(self, namespace: str) -> list[MemoryItem]: ...
    async def recent(self, namespace: str, limit: int) -> list[MemoryItem]: ...
    async def search(self, namespace: str, query: str, top_k: int=5) -> list[MemoryItem]: ...
    async def clear(self, namespace: str) -> None: ...
~~~

### shared/infrastructure/memory/store.py

~~~python
class InMemoryStore():
    def __init__(self, *, max_messages=50, ttl=1800, max_sessions=10000, clock=time.monotonic): ...
    async def add(self, namespace: str, item: MemoryItem) -> None: ...
    async def add_messages(self, namespace: str, items: list[MemoryItem]) -> None: ...
    async def get_messages(self, namespace: str) -> list[MemoryItem]: ...
    async def recent(self, namespace: str, limit: int) -> list[MemoryItem]: ...
    async def search(self, namespace: str, query: str, top_k: int=5) -> list[MemoryItem]: ...
    async def clear(self, namespace: str) -> None: ...
InMemoryMemoryAdapter = InMemoryStore
~~~

### shared/infrastructure/observability/context.py

~~~python
def get_request_id() -> str | None: ...
~~~

### shared/infrastructure/observability/logging.py

~~~python
class SafeFormatter(logging.Formatter):
    def formatException(self, exc_info): ...
    def format(self, record): ...
class JsonFormatter(SafeFormatter):
    def format(self, record): ...
def configure_logging(level='INFO', fmt='text', *, secrets=()): ...
def get_logger(name): ...
~~~

### shared/infrastructure/redis/client.py

~~~python
def build_key(module: str, resource: str, resource_id: str, *, settings: Settings | None=None) -> str: ...
def create_redis(settings: Settings) -> Redis | None: ...
async def check_redis(client: Redis | None) -> bool: ...
def require_redis(client): ...
~~~

### shared/infrastructure/security/tokens.py

~~~python
def hash_password(password: str) -> str: ...
def verify_password(password: str, password_hash: str) -> bool: ...
class TokenService():
    def __init__(self, settings): ...
    def issue(self, subject: str, *, claims: dict | None=None, expires_delta: timedelta | None=None) -> str: ...
    def verify(self, token: str) -> dict: ...
~~~

### shared/infrastructure/tool_registry/registry.py

~~~python
class ToolSpec():
    ...
class ToolRegistry():
    def __init__(self): ...
    def register(self, name: str, description: str='', parameters: dict | None=None, *, module: str='shared', agents: tuple[str, ...]=()) -> Callable: ...
    def get(self, name): ...
    def list_tools(self, *, module=None, agent=None): ...
    def schemas(self, *, module=None, agent=None): ...
    async def execute(self, name, arguments: dict, *, module=None, agent=None, allowed_tools=None): ...
    async def invoke(self, name: str, **kwargs): ...
    async def invoke_safe(self, name, arguments, **scope): ...
def tool(name: str, description: str='', parameters: dict | None=None, **scope): ...
~~~

### shared/infrastructure/web/middleware.py

~~~python
class RequestContextMiddleware():
    def __init__(self, app): ...
~~~

### shared/infrastructure/web/responses.py

~~~python
class Envelope(BaseModel, Generic[T]):
    ...
class Page(BaseModel, Generic[T]):
    ...
def ok(data=None) -> dict: ...
def error(code: str, message: str, *, details=None, request_id: str | None=None) -> dict: ...
~~~
