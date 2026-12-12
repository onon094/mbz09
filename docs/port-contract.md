> 本轮已实施answer_type、统一向量模型配置、认证和草稿HTTP；当前权威状态见[实现报告](公共协同实现报告.md)。旧第8节候选描述仅记录首轮分析，不代表仍待实现。

# 公共端口与调用契约

> R2入口：[第二轮Agent接入说明](shared-agent-integration-v2.md)。现行签名与下一轮候选必须区分，字段升级/业务端口未落地时不得照候选签名调用。

本文描述当前真实存在的公共接口，完整示例见 [Shared 接入指南](shared-infrastructure-guide.md)。使用方领域 Port 放本人 domain/application；Shared 实现不反向依赖业务。业务消费签名发布后不得单方破坏。

## 1. LLM（简化真实客户端）

shared.infrastructure.llm 导出：

~~~python
def invoke_llm(messages, temperature=None) -> str: ...
async def ainvoke_llm(messages, temperature=None) -> str: ...
async def astream_llm(messages, temperature=None): ...  # async iterator[str]
~~~

messages 为非空 list[dict]，按时间顺序的 system/user/assistant，content 为字符串。temperature=None 使用 Settings；model/max_tokens/timeout/retries 统一配置。不自动保存历史/注入业务 Prompt/处理业务 Schema。SDK 最多重试 LLM_MAX_RETRIES 次，不叠加业务无限重试；超时/上游/无效结果转公共模型异常。流式消费后不重放，取消/提前退出须关闭迭代器。

注入的 LLMClient 同义方法 invoke/ainvoke/astream；close/aclose 关闭自建连接，注入 SDK 由注入者关闭。旧 LLMPort 无业务消费者，先前已删除；不重建 FakeLLM、复杂工厂、供应商适配器或统一 Agent 循环。测试用 Mock/AsyncMock/MockTransport。

## 2. SQL 与集中模型

统一 Base、SessionLocal、transaction、check_database 在 shared.infrastructure.db；create_engine 在 db.session。所有 ORM 在 db.models 统一导出/注册；字段以 [v0.5 数据字典](数据库设计_v0.5.md) 为准。成员不能创建 ORM/Engine/迁移。

Repository 接收 AsyncSession，返回领域对象/DTO，不把 ORM 带入 Domain；只 flush，由用例事务提交/回滚。公共 get_db 从当前 app 的 session_factory 创建每请求 Session。模块结构需要变更时在群聊/PR 描述沟通，由组长维护模型和迁移。

## 3. 公共会话

shared.infrastructure.conversation：ConversationIdentity(user_id=None,visitor_id=None) 必须且仅有一个本地 UUID。

~~~python
# ConversationStore(session_factory)
async def append_message(self, *, identity, source, role, message,
                         conversation_id=None, course_id=None, source_refs=None, answer_type=None): ...
async def list_messages(self, *, identity, source, conversation_id,
                        limit=50, after_sequence=0): ...
async def list_conversations(self, *, identity, source, page=1, page_size=20): ...
~~~

对应返回 ConversationMessage、list[ConversationMessage]、list[dict]。source=sales/teaching；role=user/assistant。owner/source 固定，消息 sequence_no 服务端生成、唯一递增；分页为 sequence cursor 或会话 page/page_size，均最多100条。append 拥有独立消息事务，不参与调用方业务 Session 的提交。身份只能来自可信服务端验签，不能直接使用客户端自报 ID。

## 4. 短期 Memory 与缓存

shared.infrastructure.memory.base：MemoryStore 兼容旧 add/search/clear；MemoryPort 增加 get_messages/add_messages/recent。MemoryItem(key,content,metadata={},created_at=awareUTC)。

~~~python
async def add(self, namespace: str, item: MemoryItem) -> None: ...
async def search(self, namespace: str, query: str, top_k: int = 5) -> list[MemoryItem]: ...
async def clear(self, namespace: str) -> None: ...
async def get_messages(self, namespace: str) -> list[MemoryItem]: ...
async def add_messages(self, namespace: str, items: list[MemoryItem]) -> None: ...
async def recent(self, namespace: str, limit: int) -> list[MemoryItem]: ...
~~~

当前 search 为字面子串匹配，不是语义/向量检索。默认 InMemoryStore，也可 RedisMemoryAdapter；TTL/最大长度裁剪。长期会话用 SQL，不存在 PostgreSQL/pgvector 长期 Memory 实现。

shared.infrastructure.cache.base.CachePort：异步 get(key)、set(key,value,ttl=None)、delete(key)、exists(key)、ttl(key)、expire(key,seconds)、increment(key,amount=1)。缺值 get=None、ttl=-2；默认正 TTL，JSON 序列化，原子自增。内存和 Redis 适配器遵守同一契约，模块命名空间隔离。

## 5. Tool Registry

shared.infrastructure.tool_registry.ToolRegistry：register(name,description="",parameters=None,*,module="shared",agents=()) 返回装饰器；get/list_tools/schemas；async execute(name,arguments,*,module=None,agent=None,allowed_tools=None)；async invoke_safe(name,arguments,**scope)。

模块工具名必须 module_ 前缀、snake_case、全局唯一；parameters 为 JSON Schema object。重复拒绝、参数校验、模块/Agent/allowlist 过滤、同步线程/异步执行、标准异常。过滤由可信业务配置决定，禁止任意 Python/SQL/系统命令；不提供模型自主工具循环。

## 6. 身份和依赖

公共依赖位于 shared.infrastructure.web.dependencies，api.dependencies 兼容导出同一函数。Context 只能从 Shared 取依赖，不导入 api。get_current_identity 支持验签用户/访客；get_current_user 拒绝访客并检查 active 本地用户。其他 get_db/get_llm/get_vectorstore/get_conversation_store 等见 Shared 指南。

TokenService 的 sub 为 sys_user.user_id 或后端签发的 visitor UUID；identity_type 默认 user，访客必须 visitor；限制算法、exp/iat/sub，拒绝未知类型或不合法本地 ID。角色、权限和课程归属仍由业务用例验证，不把身份存在视为业务授权。

## 7. 尚未冻结的业务端口

当前 Context 是骨架，出题/批改、课程、学情回流等具体领域 Port 不在本轮代写。原文中的题库/事件示例不代表已实现或已确认新增表/接口。业务负责人依据需求在自己目录提出签名，跨域消费者与组长确认后由公共装配注入，避免直接导入内部实现。

不实现事件总线/Outbox 表、不新增未批准依赖，也不提前注册业务工具。端口/字段变更须沟通消费者；公共变化在群聊或 PR 说明，不建立独立申请文件。架构检查必须通过。

## 8. 首轮协同候选（未实现，不覆盖上文现行签名）

- ConversationStore.answer_type：仅下一版兼容扩展候选；字段/迁移/Store一起发布前，append_message仍是第3节签名。sales不必为未使用可选字段改调用，teaching必须验收真实读回，不能只靠hasattr/签名探测认定已持久化。
- 访客签发已有Python函数shared.infrastructure.security.identity.issue_visitor_token(settings)，返回(visitor_id,token)；POST /auth/visitor尚未实现。用户身份桥接是领域业务，不改成Shared认可任意外部JWT。
- 跟进写入由admin使用方定义Port，sales实现/维护crm_lead规则，组长装配；方法签名由双方确认。不能在admin导入sales内部Repository，更不能让Shared导入sales。
- PracticeService装配样例中的build_practice_service等未出现在本分支；先提供真实公开导出/资源所有权/测试，再由API生命周期按所选模块装配。没有新建正式应用工厂的需求。
- Embedding/Rerank仅配置名预留，暂无Shared客户端/Port及Settings属性；不自动恢复复杂供应商体系。聊天模型Key/维度不能默认为向量模型参数。
- 普通ConversationStore保留owner/source隔离；热门课程跨用户聚合为可选超范围，建议延期。后台全局读取若需要，由受鉴权的专用只读Port/投影处理，不增加绕过普通会话鉴权的开关。
- 源于外部平台的课程/身份响应在领域Adapter归一；保留现有分页与字符串错误码。UI角色/权限临时码不能成为后端授权数据。

实现/消费方和待办状态详见 [冲突协调记录](adr/20261212-shared-round1-reconciliation.md)。
