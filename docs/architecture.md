# 架构设计（当前公共基线）

## 1. 保留的架构

DDD + Ports & Adapters + 模块化单体；沿用 api、contexts、shared，未重新建项目。

~~~text
api：唯一 FastAPI 工厂、资源生命周期、公共路由聚合
  ↓
contexts：interface → application → domain
          infrastructure 实现使用方 Port / Repository / Mapper
  ↓
shared：通用技术设施 + 组长集中维护的 ORM
~~~

Shared 不依赖 api/contexts；Context 不依赖 api；Common 不依赖 infrastructure/业务。Domain 保持纯 Python，不导入 SQLAlchemy、FastAPI、Redis 或模型 SDK。Application 通过端口/注入函数编排，事务在用例控制；Infrastructure 导入集中 ORM 并映射领域对象。

跨领域不直接导入内部 Service/Repository。出题、批改按既有约定通过 practice 使用方端口协作，不独立暴露 REST；具体跨域实现及 import-linter 例外由组长确认，业务 Agent 不自行绕过独立性检查。当前未实现业务 Port 或事件总线，示意不得当成开发授权。

## 2. 单一维护入口

| 内容 | 维护者/位置 |
| --- | --- |
| 全部 ORM | 组长；shared/infrastructure/db/models/ |
| Base/Engine/Session/事务 | 组长；shared/infrastructure/db/ |
| 正式迁移 | 组长；migrations/、alembic.ini |
| 公共依赖 | Shared web/dependencies.py；api/dependencies.py 保留同一函数的兼容导出 |
| 五个模块 Router | 各成员；contexts/<模块>/interface/router.py |
| Router 显式聚合 | 组长；api/routes/business.py |
| 生命周期和公共异常/CORS | 组长；api/main.py、handlers.py |

五个 Router 已预注册；空 Router 不包含占位业务端点。以后组员只改本人 Router，不动公共入口。不扫描模块、不动态自动注册、不为每个 Context 建正式 app。scripts/run_module.py 复用 create_app(module=...) 做单模块调试。

## 3. 数据与基础设施

| 能力 | 当前方案 | 后续 |
| --- | --- | --- |
| SQL | SQLite，统一 async Engine，外键开启 | MySQL 8，统一迁移与真实并发验证 |
| ORM | v0.5 十表、89列、唯一 Base.metadata | 组长确认新版本后维护 |
| 会话 | ConversationStore + conversation_message | 业务扩展先确定事务/权限契约 |
| 向量 | 可选 Milvus Lite；按需连接，不定 Collection | 正式 Milvus，数据/索引/检索兼容性验证 |
| LLM | 统一真实 OpenAI 兼容客户端 | 不引入自动厂商切换/Agent 框架 |
| Cache/短期 Memory | 默认内存，可选 Redis | Redis 不作为 SQL 事实唯一来源 |
| 课程 | 通用 HTTPX + 空配置 | 等真实外部 API 文档再写领域 Adapter |
| 安全 | Argon2、JWT 验签/过期、已验证身份依赖 | admin 登录/RBAC/权限用例由组员 4 |

不要求本地 Docker、MySQL Server、Milvus Server、MinIO。PostgreSQL/pgvector 是历史规划，当前数据结构以 [v0.5 发布入口](database-contract.md) 为准，不增旧方案表。

初始化通过 Alembic，不在应用启动时 create_all。未版本化旧表拒绝自动升级，防止覆盖旧数据。UTCDateTime 约束 aware 时间，统一 UTC 入库；SQLite/MySQL 的 JSON/Decimal/String 类型由同一 ORM 管理。

## 4. 请求与资源生命周期

HTTP → RequestContextMiddleware → 模块 Router/Schema → 用例/领域规则 → 模块 Infrastructure → Shared 技术资源。错误由公共处理器转原有字符串 code/message/details/request_id，成功直接对象，状态码不篡改。

应用 lifespan 创建 Engine/session_factory，复用 LLM/HTTP/Redis/Cache/Memory/ConversationStore/MilvusConnection；退出按资源栈关闭。模型和 Milvus SDK 按需建立连接；没有 Key/向量可选包不阻断无关模块。Redis 禁用时不连接；启用但不可用会影响就绪，不自动伪装成功。

会话身份依赖只能从 Bearer Token 验签得到，用户还验证本地 active。访客由后端签名，不能信任前端自报 ID。公共层只给身份技术基础，角色和课程数据权限不默认放行。

日志使用 ContextVar Request ID 和 X-Request-Id；默认不记录 Prompt/回答或敏感数据。不引入重型监控、消息队列、自动工具循环或 RAG 流程。

## 5. 独立测试与协作

Domain 纯逻辑、Application 注入 Mock、Repository 临时 SQLite、Router 临时 FastAPI/依赖覆盖。各成员只改本人测试，组长维护公共配置和系统联调。真实服务显式测试，未验证如实说明。

公共需求放群聊/PR 描述，由组长集中处理，不再建立独立集成申请文件。单工作区单写入 Agent，公共/跨领域冲突交组长；不自动提交、推送或合并。详细规则以 [AGENTS](../AGENTS.md) 和 [团队协议](team-meeting-guide.md) 为准。

## 6. 首轮之后的装配边界（R2）

参考 [协调记录](adr/20261212-shared-round1-reconciliation.md)。组员首轮实现应先按真实commit核查，再装配到现有应用；本Shared分支仍是空业务Router基线。需求单中的工厂导入不是现成能力，不能在缺模块时加全局import导致启动失败。

后续run.py仅可做启动器，继续调用唯一api.main:app，不复制create_app、自动建库/seed或删除单模块调试脚本。服务装配由API生命周期按所选模块组织，遵守资源复用/关闭；scripts.run_module不应因此构造未选择模块的业务服务。

admin跟进采用使用方Port、sales实现、组长注入；Shared不引用具体业务。用户身份桥接/本地RBAC是领域业务，Shared保留验签/哈希等技术能力。UI不做账号管理不意味着取消这些后端身份基础。

当前import-linter的Context独立规则尚未包含生产者端口例外；真实业务合入时按既有约定核定producer→practice.domain.ports的精确路径，不关闭独立规则。空Router断言在业务合入时替换为真实注册/鉴权/唯一性/隔离测试，不删除覆盖。
