# 发给业务开发 Agent 的开工说明

> 2026-12-12：首轮已交报告后，先读 [第二轮协同接入R2](shared-agent-integration-v2.md)。本页保留基础开工步骤；涉及新字段/身份桥接/权限/装配时以R2的现行、待实现、待确认状态区分，不将候选写成已上线。

本文件面向四名成员的开发 Agent；必须与根 AGENTS.md 一起读取，不能用本页绕过文件归属。当前基线为 2026-12-11 的 v0.5 集中 ORM、SQLite/Milvus Lite 和五个预注册 Router。

## 1. 必须读取与检查

1. 完整读取 AGENTS.md、README、本人需求/架构/API/端口契约与已有测试。
2. 数据任务完整读 docs/database-contract.md、docs/数据库设计_v0.5.md、docs/数据表调用说明_v0.5.md；不要使用旧 database-design.md 的 PostgreSQL/FAQ 规划。
3. 读取 docs/shared-infrastructure-guide.md 的真实导入路径和签名；不凭旧提示词恢复已删除的公共能力。
4. 执行 git status --short、git branch --show-current；保留已有改动，不自动切分支/stash/清理工作区。
5. 输出本次授权模块、文件清单、使用的集中 ORM/端口、事务边界和测试命令，再实施。

最新用户指令可能收窄任务；只做当前授权工作，不自动推进下一业务阶段。

## 2. 允许写与禁止写

| 负责人 | 可以写 |
| --- | --- |
| practice | contexts/self_practice、exam_paper_generation、exam_grading 和本人测试/私有资源 |
| sales | contexts/sales_assistant 和本人测试/私有资源 |
| teaching | contexts/teaching_assistant 和本人测试/私有资源 |
| analytics/admin | contexts/learning_analytics、admin_console 和本人测试/私有资源 |

本人 Router/Schema/Service/Repository 都在上述 Context 内维护。集中 ORM、shared/、api/、根配置/依赖、迁移、全局测试配置、README/AGENTS/公共契约、前端、CI/部署由组长维护，除非明确单文件授权，不得写入。

不建立独立集成申请文件。缺少公共能力时在群聊或 PR 描述说明模块/任务、最小变更、路径、原因、消费者影响、测试结果和待集成项。先以 Mock 或依赖注入继续本人逻辑，不复制另一套公共代码。

## 3. 数据库开发约束

- 十表 ORM 已由组长实现，统一从 shared.infrastructure.db.models 导入：SysUser/SysRole/SysUserRole/SysRolePermission、PracticeSession/PracticeQuestion/PracticeAnswer、CrmLead、KnowledgeDocument、ConversationMessage。
- 不自行创建或修改 ORM、Base、全局 Engine、metadata 注册或 Alembic revision。Repository/Mapper 放本人 infrastructure，Domain 保持纯 Python。
- 完整匹配 v0.5 字段/默认值/枚举/约束；不补未经确认的 audit/status/关联列，不重建课程/分类/视频/FAQ/跟进/切片表。
- Python、SQL 和 JSON 都 snake_case；UUID 主键使用 new_uuid（完整36字符），时间为 aware UTC，金额/分数使用 Decimal，JSON 默认值与修改方式看 Shared 指南。
- 传入同一个 AsyncSession；Repository 仅 flush，不随意 commit；用例控制事务，不拿 Redis 当唯一业务事实。
- 每人独立本地数据库：DATABASE_URL=sqlite+aiosqlite:///./data/本模块.db。初始化 python -m shared.infrastructure.db.init_db，不上传、合并或删除已有数据库文件。
- 改表先沟通组长并等新版本；未确认字段暂停其持久化，其余纯逻辑/Mock 测试继续。旧库未版本化不能自动 stamp 或删库。

## 4. Router 与公共依赖

五个 interface/router.py 已有 router，分别 prefix=/practice、/sales、/teaching、/analytics、/admin，公共入口预注册完毕。向本人 router 添加正式接口即可，不改 main.py/公共聚合、不重复 /api/v1，不另建正式 FastAPI app。

路径、参数、状态码、响应服从冻结 API。成功直接对象；失败保留 code/message/details/request_id，字符串 code 和正确 HTTP 状态。出题、批改仅按端口协作，不新开公共 REST API。不要照示例创建虚假业务接口。

公共依赖从 shared.infrastructure.web.dependencies 导入，不从 api 导入：get_db、get_llm、get_current_identity/get_current_user、get_conversation_store、get_vectorstore、get_course_http_client、cache_dependency("模块")、memory_dependency("模块") 等。

get_current_identity 仅允许已验签用户/访客，get_current_user 仅允许 active 本地用户；缺认证必须拒绝，不把客户端自报 user_id 当身份。后续登录/RBAC/课程归属业务仍需对应领域实现。测试身份覆盖只存在于测试。

运行单模块：python -m scripts.run_module sales --port 8002（换成本人标识）；复用公共工厂，不要求其他业务已完成。

## 5. LLM、会话、向量与课程 API

~~~python
from shared.infrastructure.llm import ainvoke_llm

async def ask(history):
    return await ainvoke_llm([
        {"role":"system", "content":"模块私有 Prompt"},
        *history,
    ])
~~~

异步用 ainvoke_llm，同步 invoke_llm，astream_llm 为异步增量并须正确关闭。只有统一真实 OpenAI 兼容实现，没有 FakeLLM、复杂工厂或旧 LLMPort 消费者；不要重新引入。测试 Mock 模型调用，Key 只放本机 .env/环境。

长期会话用 ConversationStore 和 conversation_message；短期 Memory 会过期。identity 来源必须可信，owner/source 不得改，序号由服务器分配；不要为客服和助教另建会话表。

Milvus Lite 是可选、懒连接的向量基础，业务通过注入的连接包装使用；不重复建连接方式。Shared 不定 Embedding、维度、Collection/索引或 RAG 业务。真实阻塞 SDK 调用在异步请求中用线程或合适异步适配。

课程只有 getAllSubject/getFrontCourseList 名称被提及，完整地址/请求/认证尚未提供；先 Mock 不猜 URL，不把模拟数据写成真实数据。不在 SQLite 建课程表。

## 6. 独立测试与交付

沿用 tests/unit/<模块>、tests/integration/<模块>，目录不存在则仅在本人测试范围内建立。Domain 纯测试；Application 注入 Mock Port；Repository 临时 SQLite；Router 测试里创建只挂本人 Router 的临时 FastAPI，用 dependency_overrides 覆盖资源/身份。测试结束关闭 Session/Engine/向量资源并 clear overrides。

只运行本人相关测试和静态检查，任务完成做必要架构检查。不改根 conftest.py，不修改/删除其他人的测试，不关闭检查来换通过。真模型/Redis/向量库单独显式验证，不能当普通测试强制前提。记录真实通过/失败数和未测原因，不伪造。

结束检查 git status、git diff --stat、git diff、git diff --check，包括新增/暂存文件；只显式暂存授权文件，未经当前开发者授权不自动 commit/push/merge。公共/跨模块冲突交组长，不盲选 ours/theirs，不覆盖用户修改。

按 AGENTS 第10节报告：模块、分支/任务、已完成、文件路径、API/契约、数据库使用、测试实际命令/结果、公共需求、待集成、风险及当前状态。

## 7. 可复制任务开场

~~~text
先完整读取 AGENTS.md、README、docs/shared-agent-integration-v2.md、Shared 指南和本人契约。
本次仅负责【模块】，分支【分支】，需求【任务编号/内容】。
仅写本人 Context、Router/Schema/Service/Repository、私有资源和本人测试。
按 docs/database-contract.md 的 v0.5 导入集中 ORM，不创建 ORM/Base/Engine/迁移。
五个 Router 已预注册，不修改 main.py、api 聚合或其他公共文件。
公共配置/依赖/字段需求放群聊或 PR 描述，由组长处理；可先 Mock 继续独立测试。
不改其他 Context，不进行无关重构或全仓格式化，不覆盖已有改动。
按当前阶段开发并测本人模块，检查实际 diff，按 AGENTS 第10节交付。
未经授权不自动 commit、push、merge、切分支、stash 或 rebase。
~~~
