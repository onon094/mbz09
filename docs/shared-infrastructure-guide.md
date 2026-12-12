> 当前实现以[公共协同实现报告](公共协同实现报告.md)和[数据库v0.6](数据库设计_v0.6.md)为准。下文保留原基础用法；首轮“候选/未实现”说明已由本轮代码更新取代。

# Shared 公共设施接入指南

> 2026-12-12首轮协同补充：[R2接入](shared-agent-integration-v2.md) · [冲突协调](adr/20261212-shared-round1-reconciliation.md)。本指南现行import/签名未改变，以下候选能力未在本轮实现。

当前基线：2026-12-11，集中 ORM v0.5、SQLite/Milvus Lite、真实 OpenAI 兼容客户端、五个空业务 Router。本文只描述实际存在的接口；业务功能和业务数据权限仍由对应组员开发。操作规则看 [AGENTS](../AGENTS.md)，通俗协作说明看 [开会版](team-meeting-guide.md)。

## 1. 目录与依赖边界

| 路径（均在 shared/ 下） | 职责 |
| --- | --- |
| common/exception/errors.py | 公共异常和安全错误信息 |
| common/util/ | UUID、UTC/时区、JSON、指纹、脱敏等纯工具 |
| infrastructure/config/settings.py | 唯一 Settings；不分散读取环境变量 |
| infrastructure/db/ | Base、Engine、Session、事务、健康检查、十表集中 ORM |
| infrastructure/conversation/ | conversation_message 的身份隔离、有序消息、分页 |
| infrastructure/vectorstore/ | 可选 Milvus Lite/远程客户端按需连接与关闭 |
| infrastructure/llm/ | 真实 OpenAI/AsyncOpenAI；同步、异步、基础流式文本 |
| infrastructure/redis/、cache/、memory/ | 可选 Redis、缓存、短期上下文 |
| infrastructure/http/、security/ | HTTPX 池、密码哈希、JWT 和身份解析 |
| infrastructure/web/ | 响应工具、中间件、Context 可复用依赖 |
| infrastructure/observability/、tool_registry/ | 日志/Request ID、工具注册与受控执行 |

Shared 不导入 api/contexts。Context 的 infrastructure 可依赖 Shared；Domain 不依赖 ORM/SDK/FastAPI。Application 接收使用方 Port 或注入的调用函数。不要把 Prompt、RAG、出题/批改、权限业务塞进 Shared。

## 2. Settings 与环境

~~~python
from shared.infrastructure.config.settings import get_settings
settings = get_settings()  # 进程内缓存，系统环境变量优先于 .env
~~~

变量完整列表在根 .env.example。测试用 Settings(_env_file=None, database_url="sqlite:///:memory:") 并显式注入所需字段，避免读取个人 .env。不要打印 Settings 全量值或密钥。修改进程环境后的配置测试可调用 get_settings.cache_clear()，fixture 结束恢复环境。

默认 SQLite 文件 data/app.db，Redis 关闭，Cache/Memory 使用内存。LLM 缺配置不创建 SDK，调用时明确报错；JWT 未配置不能签发/验证身份，生产配置要求强密钥、显式数据库地址和安全日志/CORS。APP_ENV 的 development/testing 兼容映射 dev/test。

## 3. 集中 ORM、Session 和 Repository

~~~python
from shared.infrastructure.db import Base, SessionLocal, transaction
from shared.infrastructure.db.models import (
    SysUser, SysRole, SysUserRole, SysRolePermission,
    PracticeSession, PracticeQuestion, PracticeAnswer,
    CrmLead, KnowledgeDocument, ConversationMessage,
)
~~~

所有模型使用同一个 Base.metadata；注册入口为 db/models/__init__.py，不扫描模块。成员不能新增另一份 ORM。

| 模型文件（shared/infrastructure/db/models/） | 类 |
| --- | --- |
| identity.py | SysUser、SysRole、SysUserRole、SysRolePermission |
| practice.py | PracticeSession、PracticeQuestion、PracticeAnswer |
| sales.py | CrmLead |
| teaching.py | KnowledgeDocument |
| conversation.py | ConversationMessage |

字段唯一来源是 [v0.5 数据字典](数据库设计_v0.5.md) 和 [调用说明](数据表调用说明_v0.5.md)，[发布入口](database-contract.md)。全部11表98列已按原文实现。UUID 为完整 36 字符；外部课程/视频标识为 String(128)，不创建本地课程外键；Decimal 用 Numeric(8,2)；JSON 列表默认工厂独立；复合主键/唯一约束与索引显式定义。

时间字段通过 UTCDateTime 类型在数据库保存无时区 UTC，在 ORM 读出时补 UTC 时区。写入必须为 timezone-aware datetime；不要直接传 datetime.now()。created_at/updated_at 等默认值由 ORM 在 INSERT/UPDATE 时生成，原生 SQL 必须自行填写必要字段；未擅自增加 server_default。

~~~python
# 本人 infrastructure/repository.py：只写数据访问和映射，返回领域对象/DTO。
from sqlalchemy import select
from shared.infrastructure.db.models import CrmLead

async def find_lead(session, lead_id):
    return await session.scalar(select(CrmLead).where(CrmLead.lead_id == lead_id))

async def add_lead(session, lead):
    session.add(lead)
    await session.flush()  # 不 commit
~~~

~~~python
# 用例/脚本持有事务，给 Repository 传入同一个 AsyncSession。
from shared.infrastructure.db import SessionLocal, transaction

async def execute_use_case(operation):
    async with SessionLocal() as session:
        async with transaction(session):
            await operation(session)
~~~

transaction(session) 成功 commit，任意异常/取消 rollback；不要嵌套这个 helper，复杂用例的 savepoint 需显式设计。SessionLocal() 每次创建新 Session；禁止跨请求共享同一个 Session。FastAPI 使用下文 get_db 取得当前应用的 Session，支持依赖覆盖。

JSON 就地 append 不保证 SQLAlchemy 检测变更；例如更新 follow_up_history 时由 sales Repository 生成新的列表赋值。不要在 Shared 实现跟进业务。

初始化：python -m shared.infrastructure.db.init_db。显式注册模型并执行 Alembic head，建父目录、不插种子数据。已有版本化库升级保留数据；未版本化旧表拒绝自动处理，不自动 stamp 或删除。迁移只由组长维护，create_all() 只用于新建隔离测试/开发库。

## 4. Context 可直接使用的依赖

所有下列函数都导出于 **shared.infrastructure.web.dependencies**；原 api.dependencies 路径保留兼容别名。业务 Context 不导入 api。

| 依赖 | 返回当前应用资源 |
| --- | --- |
| get_settings_dependency | Settings |
| get_db | 每请求 AsyncSession（yield，异常 rollback、结束 close） |
| get_llm | LLMClient，支持 invoke/ainvoke/astream |
| get_http_client / get_course_http_client | 通用/课程 HTTPClient |
| get_conversation_store | ConversationStore |
| get_vectorstore | MilvusConnection（尚未打开库） |
| get_cache / get_memory / get_tool_registry | 默认实例/ToolRegistry |
| cache_dependency(module) / memory_dependency(module) | 跨请求复用但模块隔离的实例 |
| get_current_identity | 已验签的本地用户或访客身份 |
| get_current_user | 只允许有效本地登录用户 |

~~~python
from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from shared.infrastructure.web.dependencies import get_db, get_current_user

# 在本人已有 router 上使用，具体路径服从业务契约。
# async def handler(db: Annotated[AsyncSession, Depends(get_db)],
#                   identity: Annotated[object, Depends(get_current_user)]): ...
~~~

依赖读取 request.app.state，正式 create_app 的 lifespan 统一装配并关闭资源。独立 Router 测试创建临时 FastAPI 时应 override 相应函数；不必复制正式生命周期或修改 main.py。

## 5. 最简单的大模型调用方式

稳定入口和完整公共方法：

~~~python
def invoke_llm(messages, temperature=None) -> str: ...
async def ainvoke_llm(messages, temperature=None) -> str: ...
async def astream_llm(messages, temperature=None): ...  # async iterator[str]

# 注入 LLMClient 时同义方法：
# invoke(self, messages, temperature=None) -> str
# async ainvoke(self, messages, temperature=None) -> str
# async astream(self, messages, temperature=None) -> async iterator[str]
# close(self)；async aclose(self)
~~~

~~~python
from shared.infrastructure.llm import ainvoke_llm

async def ask(history):
    messages = [
        {"role": "system", "content": "请简明回答。"},
        *history,  # [{"role":"user","content":"..."},{"role":"assistant","content":"..."}]
        {"role": "user", "content": "继续解释"},
    ]
    return await ainvoke_llm(messages, temperature=0.3)
~~~

同步代码用 invoke_llm，异步业务用 ainvoke_llm；结果是纯文本 str。消息顺序保留、不修改调用方、不自动存会话、不注入业务 Prompt。

LLM_API_KEY / LLM_BASE_URL / LLM_MODEL 从对应供应商控制台填写，改配置切 DeepSeek/Qwen 等兼容服务；没有供应商选择字段或自动切换。可配 LLM_TEMPERATURE、LLM_MAX_TOKENS、LLM_TIMEOUT、LLM_MAX_RETRIES。SDK 统一处理重试，最大总次数 1 + LLM_MAX_RETRIES，认证/普通参数错误不重试；业务不要叠加无限循环。LLMTimeoutError、LLMError、LLMOutputError 接入现有 UpstreamError 体系，不返回上游密钥/原始异常。

~~~python
from contextlib import aclosing
from shared.infrastructure.llm import astream_llm

async def stream_reply(messages):
    async with aclosing(astream_llm(messages)) as chunks:
        async for text in chunks:
            yield text  # HTTP 层按业务 SSE 契约包装，不在 Shared 实现 SSE/Agent 循环。
~~~

基础流式支持取消和连接释放，开始消费增量后不自动重放。提前 break/断开时消费者要关闭迭代器。SDK 和业务只使用同一套公共客户端实现；应用关闭会清理连接，独立脚本使用 LLMClient 时须 finally close/aclose；直接使用模块函数的独立异步脚本结束时调用 close_llm_client。

不提供 FakeLLM、复杂工厂、结构化输出框架、自动工具循环或旧 LLMPort（基线无消费者，先前已删除）。需要业务 JSON 时本人领域 json.loads 后用自己的 Pydantic Schema 校验；不假设供应商支持 JSON Schema/Tools。

## 6. 公共会话：长期 SQL 记录

导入 shared.infrastructure.conversation.ConversationIdentity / ConversationStore。

~~~python
class ConversationIdentity:
    # dataclass，两个字段必须且只能有一个，均为本地 UUID
    user_id: str | None = None
    visitor_id: str | None = None

# ConversationStore(session_factory)
# async append_message(self, *, identity, source, role, message,
#     conversation_id=None, course_id=None, source_refs=None)
# async list_messages(self, *, identity, source, conversation_id,
#     limit=50, after_sequence=0)
# async list_conversations(self, *, identity, source, page=1, page_size=20)
~~~

~~~python
async def save_exchange(store, identity):
    item = await store.append_message(
        identity=identity, source="teaching", role="user", message="请解释这一节",
    )
    await store.append_message(
        identity=identity, source="teaching", role="assistant", message="说明内容",
        conversation_id=item.conversation_id,
    )
    messages = await store.list_messages(
        identity=identity, source="teaching", conversation_id=item.conversation_id,
        after_sequence=0, limit=50,
    )
    conversations = await store.list_conversations(
        identity=identity, source="teaching", page=1, page_size=20,
    )
    return messages, conversations
~~~

append 返回 ConversationMessage；list_messages 返回 ORM 列表，按 sequence_no 升序；下一页用末条 sequence_no 作为 after_sequence（不是最近 N 条）。list_conversations 返回字典列表，每项 conversation_id/last_message_time/message_count，按最后时间倒序，分页无 total。

首次 append 不传 ID 自动创建 UUID，传入新 UUID 也可创建空白会话的第一条记录。没有独立会话表；source 仅 sales/teaching，role 仅 user/assistant。会话建立后 owner/source 固定；同一用户不能用另一 source 访问，不同访客互相隔离。登录用户还验证 sys_user 存在且 active；访问他人会话 403。

序号服务端分配，唯一约束为 (conversation_id, sequence_no)。SQLite 在读取前 BEGIN IMMEDIATE，MySQL 已有会话锁首条消息；遇锁/序号竞争最多三次有限尝试。当前 SQLite 并发测试通过，真实 MySQL 竞争仍待联调。顺序表示入库顺序，不保证并发请求的语义配对，用户/助手一轮的业务并发由领域协调。

每个操作创建新 Session；append 独立提交自己的消息事务，不会提交调用方 CRM 等 Session。若要求消息和业务写入同事务，应先和组长确定用例契约。session_factory 要沿用 expire_on_commit=False 的公共工厂。

identity 必须来自可信服务端认证，不能把 body/query 的 user_id 构成 identity 就直接调用。course_id/source_refs 的业务语义和课程访问权限由调用领域验证，不因持有会话 Token 自动获得课程权限。

## 7. 密码、JWT 与身份

~~~python
from shared.infrastructure.security.tokens import hash_password, verify_password, TokenService
from shared.infrastructure.security.identity import identity_from_token, issue_visitor_token
from shared.infrastructure.config.settings import get_settings

settings = get_settings()  # 先由本人在 .env 配置强 JWT_SECRET_KEY
hashed = hash_password("仅示例口令")
assert verify_password("仅示例口令", hashed)
# admin 登录用例完成账号/密码/状态校验后，subject 用 sys_user.user_id。
# token = TokenService(settings).issue(local_user_id)
# principal = identity_from_token(token, settings)
# visitor_id, visitor_token = issue_visitor_token(settings)  # 由服务端创建 UUID
~~~

TokenService.issue(subject, *, claims=None, expires_delta=None)；verify(token) 返回验签 claims，限制配置算法、必需 sub/iat/exp、验证过期，保留字段不可覆盖。仅技术组件，不代表登录用例、RBAC 或 Token 撤销已完成。

HTTP get_current_identity 只接受 Authorization: Bearer 的有效 Token；默认 identity_type=user，访客由后端签发 identity_type=visitor，拒绝未知身份类型。get_current_user 拒绝访客，进一步权限由模块实现。缺失/无效/过期签名、不存在/停用的本地用户均拒绝，不默认放行；visitor_id 不能由前端任意指定。当前不提供虚构的登录或访客签发 HTTP 接口，需业务负责人按契约集成。

## 8. Milvus Lite / 远程 Milvus

安装 python -m pip install -e ".[vector]"（或 requirements-vector.txt）。版本为 pymilvus 3.0.4 + milvus-lite 3.2.2；官方 [Milvus Lite 文档](https://milvus.io/docs/milvus_lite.md)。当前 Windows + Python 3.10 已验证连接、关闭、重开与临时目录清理；其他平台需按本机验证，不兼容时用 WSL2 独立环境，不能自行换产品。

~~~python
from shared.infrastructure.vectorstore import MilvusConnection
from shared.infrastructure.config.settings import get_settings

connection = MilvusConnection(get_settings())
async def check():
    try:
        client = await connection.aget_client()
        # SDK 是同步方法；异步请求中将阻塞操作放入 asyncio.to_thread。
        import asyncio
        return await asyncio.to_thread(client.list_collections)
    finally:
        await connection.aclose()
~~~

MILVUS_URI=./data/vector.db 默认本地路径，必要时自动建父目录；本版本实际是目录存储。URI HTTP(S) 切远程，认证用 MILVUS_TOKEN，超时 MILVUS_TIMEOUT。尚未调用 get_client 时不加载 SDK、不建库，不安装可选包也能启动无关模块；空 URI 实际调用才报 VectorStoreError。

包装器关闭时额外释放该 Lite 路径的服务锁（SDK close 本身不完整释放），只释放自己拥有的路径，不清空其他库。同一 Lite 路径由一个进程管理，避免其他客户端绕开包装器持有文件锁。

显式检查：python -m scripts.check_milvus_connection --temporary；使用本地配置路径则去掉 --temporary。不创建 Collection、索引、Embedding/维度/切片或任何 RAG 业务。远程连接、数据迁移和检索兼容性仍待正式服务验证。

## 9. Cache 与短期 Memory

~~~python
from shared.infrastructure.cache.store import create_cache
from shared.infrastructure.memory.factory import create_memory
from shared.infrastructure.memory.base import MemoryItem

async def temporary_context(settings, redis_client=None):
    cache = create_cache(settings, redis_client, module="sales")
    await cache.set("example", {"value": 1}, ttl=30)
    value = await cache.get("example")
    await cache.increment("counter")
    await cache.expire("counter", 60)
    await cache.delete("example")
    memory = create_memory(settings, redis_client, module="sales")
    await memory.add("session-id", MemoryItem(key="message-id", content="临时上下文"))
    return value, await memory.recent("session-id", 10)
~~~

生产依赖用 cache_dependency("sales")/memory_dependency("sales") 创建器，跨请求复用；不要在每次请求中重新 new 内存存储。测试可直接创建独立实例。

CachePort（shared.infrastructure.cache.base）完整异步签名：get(key)->Any|None，set(key,value,ttl=None)->None，delete(key)->bool，exists(key)->bool，ttl(key)->int，expire(key,seconds)->bool，increment(key,amount=1)->int。未命中 get=None、ttl=-2；Redis 外部无过期 key 的 ttl=-1；set 的 TTL 必须正整数，None 表示默认 TTL，不表示永久。不能用 get(None) 区分存储 JSON null 和未命中，要用 exists。

MemoryPort（shared.infrastructure.memory.base）异步签名：add(namespace,item)，add_messages(namespace,items)，get_messages(namespace)，recent(namespace,limit)，clear(namespace)，search(namespace,query,top_k=5)。item 是 MemoryItem(key,content,metadata={},created_at=UTC)。search 是字面子串过滤，**不是向量/语义检索**；Memory 是有长度上限和 TTL 的短期上下文，SQL conversation_message 是历史持久化。

内存实现线程锁、容量/过期清理；Redis 追加/裁剪/TTL 使用原子脚本，清理只针对本会话。内存实例跨进程不共享。Redis key 由 build_key(module,resource,resource_id,settings=...) 统一编码：项目:环境:模块:资源:ID。默认 mbz:dev:sales:cache:example；不要自拼公共 key，不执行 FLUSHDB/FLUSHALL。

REDIS_ENABLED=false 时不连接；选择 redis backend 须显式启用，服务不可用抛 CacheError，不自动吞错改成业务成功。真实 Redis 尚需单独联调，普通测试用 fakeredis/Mock。

## 10. HTTP 与外部课程 API

~~~python
from shared.infrastructure.http.client import HTTPClient

async def fetch_confirmed(base_url, path_from_real_docs, auth_headers):
    client = HTTPClient(base_url=base_url, headers=auth_headers, timeout=10, max_retries=2)
    try:
        return await client.get(path_from_real_docs)
    finally:
        await client.aclose()
~~~

HTTPClient.request(method,url,**kwargs) 返回 httpx.Response；request_json/get/post 返回 JSON。连接池复用、超时、状态/JSON 校验；仅 GET/HEAD/OPTIONS 在超时/网络或 429/502/503/504 有限重试，POST 默认不重试。注入外部 client 时由注入者关闭。

正式应用可注入 get_course_http_client（配置 COURSE_API_BASE_URL/COURSE_API_TIMEOUT）；认证 headers/params 按真实文档在领域 Adapter 注入。目前仅有 getAllSubject/getFrontCourseList 名称，没有真实 URL/方法/参数/认证完整文档，未编造路由、未发真实课程请求。章节/视频/进度等未知接口也未实现。

## 11. 异常、响应和日志

~~~python
from shared.common.exception.errors import NotFoundError
raise NotFoundError("资源不存在")  # 在实际用例需要时抛出；不拼内部 SQL/上游异常
~~~

AppError(message=None,*,code=None,details=None) 及 ValidationError(422)、AuthenticationError/UnauthorizedError(401)、ForbiddenError(403)、NotFoundError(404)、ConflictError(409)、RateLimitError(429)、DatabaseError(503)、UpstreamError/LLMError/ExternalServiceError(502) 等沿用公共体系。错误码 UPPER_SNAKE_CASE；领域扩展以 SALES_/PRACTICE_/TEACHING_/ANALYTICS_/ADMIN_ 说明需求，由组长协调，不擅改已发布公共 code。

成功直接返回业务对象；失败 {code,message,details,request_id}，code 为字符串，保留真实 HTTP 状态。不要把所有错误变 200。通用分页 `Page[T](items,page,page_size,total)`，不包含业务查询；ok(data) 为可选 envelope helper，不强制包已有成功接口；error(code,message,*,details=None,request_id=None) 保持原错误协议。模型位于 shared.infrastructure.web.responses。

正式 app 已注册 AppError、参数校验、HTTPException、未知异常处理，隐藏堆栈和原始敏感输入。独立 Router 测试需要错误协议时在测试中调用 api.handlers.register_exception_handlers(app)。

~~~python
import logging
from shared.infrastructure.observability.context import get_request_id
logger = logging.getLogger(__name__)
logger.info("operation_finished", extra={"module":"sales"})
request_id = get_request_id()
~~~

日志由公共生命周期配置，LOG_LEVEL/LOG_FORMAT=text|json；不重复加 Handler。请求 ContextVar 隔离，响应 X-Request-Id，非法传入 ID 重生成，请求后 reset。不要记录完整 Prompt、回答、学生资料、Key/JWT、密码或连接字符串；异常日志也避免拼这些内容。脱敏是兜底，不能代替调用方最小化日志。LLM 当前只保留必要安全错误，未提供统一 Token 计费/复杂监控。

常用纯工具位于 shared.common.util.data：utc_now、in_timezone、natural_day_bounds（返回 UTC 半开区间）、iso8601、json_dumps/json_loads、clean_text、fingerprint、redact；shared.common.util.ids.new_uuid 返回完整 UUID，旧 new_id 仍为短标识，不能拿来填 v0.5 的 ID 主键。

## 12. Tool Registry

~~~python
from shared.infrastructure.tool_registry import ToolRegistry
registry = ToolRegistry()

@registry.register("sales_echo", "演示参数校验", {
    "type":"object", "properties":{"text":{"type":"string"}},
    "required":["text"], "additionalProperties":False,
}, module="sales", agents=("sales_agent",))
def echo(text):
    return text

async def call():
    return await registry.execute("sales_echo", {"text":"hello"},
        module="sales", agent="sales_agent", allowed_tools={"sales_echo"})
~~~

register/get/list_tools/schemas/execute，重复名拒绝；模块工具必须 module_ 前缀，参数验证使用 JSON Schema。同步函数放线程，异步函数 await；invoke_safe 返回受控错误。过滤信息由可信业务配置传入，不能让模型自行放宽 allowed_tools。具体业务工具在本人 Context 定义，由模块依赖工厂注册到受控实例；禁止任意 Python/系统命令/SQL 执行。不实现模型自主工具循环。

## 13. 模块独立测试

~~~python
from fastapi import FastAPI
from fastapi.testclient import TestClient
from contexts.sales_assistant.interface.router import router
from shared.infrastructure.web.dependencies import get_current_user
from shared.infrastructure.conversation import ConversationIdentity

app = FastAPI()
app.include_router(router, prefix="/api/v1")
# 仅测试 override，禁止把默认放行逻辑复制进正式代码。
app.dependency_overrides[get_current_user] = lambda: ConversationIdentity(
    user_id="00000000-0000-4000-8000-000000000001")
try:
    with TestClient(app) as client:
        assert client.get("/openapi.json").status_code == 200
finally:
    app.dependency_overrides.clear()
~~~

测试数据库用 create_engine(Settings(_env_file=None,database_url=临时路径))、async_sessionmaker(...,expire_on_commit=False)，仅临时库 Base.metadata.create_all，fixture 后 dispose。覆盖 get_db 时 yield 临时 Session，异常 rollback、退出 close。Mock 模型时 patch **使用方实际导入路径**上的 ainvoke_llm 为 AsyncMock(return_value="测试回答")；HTTP 用 MockTransport，MilvusConnection 注入 client_factory。

~~~bash
python -m pytest tests/unit/shared tests/integration/shared tests/unit/test_health.py -q
python -m ruff check shared api scripts tests/unit/shared tests/integration/shared
lint-imports
~~~

成员在自己的 tests/unit/<模块>、tests/integration/<模块> 创建测试后只运行自己的目录；不得改根 conftest.py 或其他测试。真实服务显式运行，不作为默认单元测试前提。

## 14. 禁止重复实现与当前限制

不得重复创建 Base/Engine/ORM、OpenAI 客户端、Settings、JWT/哈希、HTTP 池、响应体系、Redis key 规则和会话表；公共变化通过群聊/PR 描述交组长，不再要求独立申请文件。成员可以用局部 Mock 继续开发。

当前没有业务 HTTP 接口、登录/访客签发端点、完整 RBAC/课程归属校验、自动建库启动钩子、真实课程 Adapter、Embedding/Collection/RAG、模型工具调用编排、统一结构化输出/计费监控、会话删除/匿名转登录合并或 JWT 撤销。这些不应被“公共设施已完成”误解为已上线。

MySQL 实例、正式 Milvus 和真实 Redis 连接需部署环境单独验证；通过方言编译/Mock 不代表真实服务验证。真实模型测试看交付报告的实际结果，不把缺 Key 描述为通过。公开接口后续变化须组长及消费者协调，不能由 Agent 单方破坏。

## 15. 首轮报告后的兼容性说明（文档更新）

- 现行Store.append_message没有answer_type；ConversationMessage也无该列。助教要求的可选字段放入下一版迁移候选，不通过把数据塞进source_refs绕开发布。普通sales调用保持不变。
- 现行Settings没有EMBEDDING_*/RERANK_*属性，extra=ignore会忽略未知环境变量；仅在.env新增变量不会让模块可直接使用它。九个名称与懒校验/SecretStr要求见协调记录C10，统一实现前使用测试依赖注入。
- 真实用户/访客Python技术组件已存在，但没有/auth/visitor HTTP、外部平台到本地JWT的登录桥接、refresh/logout或RBAC seed。不要将前端外部登录成功当成本地认证可用。
- 没有全局会话统计Port或绕过owner的开关；热门课程可选聚合建议延期。后台跨来源阅读也需要独立授权的只读能力，不能伪装成另一个用户的普通查询。
- 代码依赖基线仍为requirements/pyproject的现有锁定版本；使用asyncmy、显式argon2-cffi/jsonschema/tzdata。向量为vector可选组，不从其他分支整份覆盖依赖；Python3.11、LangGraph和本地torch不是本轮公共基线。
- 草稿复用pending不改变表结构，但会影响判分和学情语义；只有in_progress会话下的归属匹配作答可按草稿处理。跟进通过sales所有权能力，admin不默认直接写crm_lead。
- 固定RATE_LIMITED/429现有错误码文档，不代表所有端点已实现限流；模型文本增量不代表完整业务SSE/usage协议已经可用。
- 普通JSON和source_refs对外字段均snake_case。v0.5调用说明中的引用示例已统一命名；其他分支若有旧JSON对象，先在边界显式转换，不能本轮自动改历史数据。

具体负责人与接入顺序见 [第二轮协同说明](shared-agent-integration-v2.md)；当前代码/配置/Schema不因文档建议自动升级。
