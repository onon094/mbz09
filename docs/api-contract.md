> 本轮代码更新：游客sales免Token例外已授权；/auth/login、/auth/me、/auth/logout、/auth/visitor与草稿GET/PUT已经实现。详细调用、状态和实测结果见[公共协同实现报告](公共协同实现报告.md)。下文历史候选不能覆盖本次实际接口。

#23API 契约

> 2026-12-12 文档协调更新：本分支公共骨架仍只有健康检查。首轮模块开发在各自分支；接口“建议/待实现”不等于已冻结或可调用。第二轮状态见本文第7节与 [Agent接入说明](shared-agent-integration-v2.md)。

开会对齐可先读 [团队协作与接口口语版](team-meeting-guide.md)，开发 Agent 再读 [公共文档使用说明](team-agent-guide.md)。
本页的待补端点属于规划，业务表以 [正式数据契约发布状态](database-contract.md) 为准；未冻结部分不得自行补表或字段。

## 1. 基础约定

| 项 | 约定 |
| --- | --- |
| Base URL | `/api/v1` |
| 编码 | UTF-8，`Content-Type: application/json` |
| 命名 | 路径 kebab-case，字段 snake_case |
| 时间 | ISO 8601 UTC，如 `2026-12-10T08:30:00Z` |
| 分页 | `?page=1&page_size=20`（`page_size` ≤ 100） |
| 追踪 | 请求头 / 响应头 `X-Request-Id`，缺省由服务端生成 |
| 认证 | `Authorization: Bearer <access_token>` |
| 幂等 | 写操作支持 `Idempotency-Key` 头（可选） |

## 2. 统一响应格式

**成功**：直接返回业务对象，列表统一包一层分页元信息。

```json
{
  "items": [],
  "page": 1,
  "page_size": 20,
  "total": 0
}
```

**失败**：

```json
{
  "code": "NOT_FOUND",
  "message": "资源不存在",
  "details": {},
  "request_id": "3f9a1c2b8d7e"
}
```

`code` 枚举（前端据此分支，不解析 message）：

| code | HTTP | 说明 |
| --- | --- | --- |
| `VALIDATION_ERROR` | 422 | 参数校验失败，`details` 为字段错误列表 |
| `UNAUTHORIZED` | 401 | 未登录/令牌失效 |
| `FORBIDDEN` | 403 | 无权限 |
| `NOT_FOUND` | 404 | 资源不存在 |
| `CONFLICT` | 409 | 状态冲突（如重复提交、组卷约束不满足） |
| `UPSTREAM_ERROR` | 502 | LLM 或第三方失败 |
| `RATE_LIMITED` | 429 | 请求过于频繁；对应现有 RateLimitError |
| `DATABASE_ERROR` | 503 | 数据库不可用，隐藏连接信息 |
| `CACHE_ERROR` | 502 | 缓存服务异常 |
| `TOOL_EXECUTION_ERROR` | 400 | 已注册工具受控执行失败 |
| `INTERNAL_ERROR` | 500 | 未预期异常 |

## 3. 现有端点

2026-12-11：业务 JSON 与数据库统一 snake_case；v0.5 调用说明已按组长确认修正。五个空 Router 已预注册，前缀分别 /practice、/sales、/teaching、/analytics、/admin，公共入口仅添加一次 /api/v1。空 Router 不产生占位接口。正式 app 的公开业务端点仍只有下表健康检查。

公共身份技术依赖使用验签 Bearer Token，get_current_identity 允许已验签用户或后端生成的访客，get_current_user 仅允许 active 本地用户。登录/刷新/访客签发 HTTP 端点及角色/数据权限用例尚未实现，不能默认放行。公共会话仅提供 SQL 访问能力，不新增未确认 HTTP 路径。


| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 存活探针 |
| GET | `/health/ready` | 就绪探针（含依赖连通性） |

## 4. 历史待补端点（仅规划，不能直接作为当前开发授权）

以下保留早期讨论记录。具体业务路径/功能需按当前需求与组长确认；尤其 papers/grading 不注册为独立 REST，改为通过 practice 端口内部协作。本轮未实现这些业务。

### 认证
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/auth/login` | 账号密码登录，返回 access/refresh token |
| POST | `/auth/refresh` | 刷新令牌 |
| GET | `/auth/me` | 当前用户信息与权限 |

### 教学助手（teaching_assistant）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/teaching/lessons` | 生成教案 |
| GET | `/teaching/lessons/{id}` | 教案详情 |
| POST | `/teaching/qa/sessions` | 创建答疑会话 |
| POST | `/teaching/qa/sessions/{id}/messages` | 发送消息（支持 SSE 流式） |

### 自主练习（self_practice）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/practice/sessions` | 创建练习会话（返回推荐题目） |
| POST | `/practice/sessions/{id}/answers` | 提交作答 |
| GET | `/practice/mistakes` | 错题本 |

### 试卷生成（exam_paper_generation）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/papers/blueprints` | 创建组卷蓝图 |
| POST | `/papers` | 按蓝图生成试卷 |
| GET | `/papers/{id}` | 试卷详情 |
| POST | `/papers/{id}/export` | 导出 PDF/Word |

### 批改（exam_grading）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/grading/submissions` | 提交答卷 |
| GET | `/grading/submissions/{id}` | 批改结果（含置信度） |
| POST | `/grading/reviews/{id}/resolve` | 人工复核 |

### 学情（learning_analytics）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/analytics/students/{id}/profile` | 学生掌握度画像 |
| GET | `/analytics/classes/{id}/report` | 班级报告 |

### 管理后台（admin_console）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET/POST | `/admin/users` | 用户管理 |
| GET | `/admin/usage` | 调用量与成本 |
| GET | `/admin/audit-logs` | 审计日志 |

## 5. 流式输出约定

下列是既有流式方向示例，不代表业务SSE已经实现或最终DTO已冻结。各模块须按第7节共同确认完成/错误事件与引用字段，不能仅凭旧例子发布接口。

业务接口需要流式时沿用下面 SSE 协议；Shared 的 astream_llm 只返回文本增量，不负责业务事件。usage 未由当前简化客户端提供，业务不得伪造用量，需消费者确认可空/省略策略后集成：

```
event: delta
data: {"content": "片段"}

event: done
data: {"message_id": "...", "usage": {...}}
```

前端以 `fetch` + `ReadableStream` 消费，不用 axios。

## 6. 版本与兼容

- 破坏性变更 → 升 `/api/v2`，旧版本至少保留一个迭代周期。
- 新增可选字段应同步契约并确认消费者；即便无需升API大版本，涉及数据库列仍要发布数据版本和迁移。
- 契约变更必须同步更新本文件与 `docs/api-contract.md` 对应前端 `src/api/`。

## 7. 首轮开发后的联调候选与冻结规则（R2）

### 7.1 现行与候选分开登记

以下路径均省略公共/api/v1前缀；所有**候选**行当前未实现，不得由前端直接当成可用端点。

| 能力 | 路径/协议 | 状态及确认前置 |
| --- | --- | --- |
| 健康 | GET /health、GET /health/ready | 当前已实现 |
| 访客签发 | POST /auth/visitor | sales/前端P0候选；需组长实现、限流和返回DTO确认 |
| 本地登录身份桥接 | HTTP路径未定 | 先核实外部用户响应/验证方式与本地映射；不把外部Token当本地JWT |
| 当前用户/权限、refresh/logout | 旧/auth/*为历史候选 | 路径/字段/会话策略须组员4与前端确认；没有自动刷新/撤销实现 |
| 客服消息 | POST /sales/chat | sales/前端提议；message/conversation_id?/course_id?为草案，完整Schema/SSE或JSON行为待双方确认 |
| 助教消息 | POST /teaching/qa/sessions/{id}/messages | 前端引用历史候选；需以teaching实际路由/DTO共同核定，不改成新URL覆盖已有消费者 |
| 练习草稿 | PUT /practice/sessions/{practice_id}/draft | 组员1提议；复用现有pending行；请求/响应/详情answer_content与并发幂等契约待确认 |
| 后台跟进 | POST /admin/leads/{id}/follow-ups | 组员4报告的实现路径，当前分支未合入；等sales写入Port/正式装配/审计取舍 |

{id}与{practice_id}作为占位符不改变URL层级，但改变参数名会影响OpenAPI/生成客户端；需随模块真实签名确认，不在聚合入口改名。

### 7.2 认证与权限

- 本系统仍为本地Bearer JWT；老师平台用token头的情况只在外部Adapter边界处理。外部平台业务码20000/20001/20081不能透传成本站统一HTTP/code。
- POST /auth/visitor建议最小结果visitor_id/access_token；token_type/expires_in等完整DTO、成功状态与限流策略未冻结，不修改其他接口为envelope。
- 本地用户映射须由服务端验证外部身份并取得稳定ID，存sys_user.external_user_id，本地JWT sub仍是sys_user.user_id。缺映射前的前端直连登录不代表本地接口认证可用。
- 后台优先协调admin:lead:read、admin:lead:follow、admin:conversation:read；这是候选码，不代表已seed或任何角色默认拥有。前端临时11码在展示Adapter中协调，不能等同后端授予权限。
- 访客只服务于允许访客的sales场景；不能通过默认放行开放teaching/practice/admin。匿名会话转登录归属、refresh/logout/撤销与权限DTO仍待确认。

### 7.3 SSE与引用字段

Shared.astream_llm只产文本，不能直接提供持久消息ID、引用、统一usage或业务完成事件。delta/content方向可沿用；done、可选usage/answer_type/source_refs、错误事件的字段/可空/省略规则必须前后端共同确认。没有用量不能造0，模型失败/取消不能冒充done成功。

headers发送前返回正常HTTP错误；发送后按确认的流错误协议通知并关闭。前端fetch携带本地Bearer并处理增量、完成、错误和取消；服务端关闭迭代器/连接。source_refs对外JSON使用document_id/chunk_id/page_number等snake_case，外部旧camelCase输入仅在边界显式转换，不能无说明双写两套格式。

### 7.4 何时可以标记已冻结

每个接口逐项记录：所属模块与实现commit、完整方法/路径、请求Schema（类型/必填/可空/默认）、响应Schema、HTTP和业务错误码、认证/权限、分页/幂等/流取消规则、前后端消费者确认、契约测试和待集成项。

冻结是确认协议，未必等于已部署；“已实现”“已集成”“真实联调通过”分别记录。仅有路由路径、一份需求单或一个页面Mock都不能标记整套接口已冻结。公共Idempotency-Key头没有自动中间件保证，只有声明并测试了该语义的写端点才能承诺幂等。

完整冲突及方案见 [首轮协调记录](adr/20261212-shared-round1-reconciliation.md)。
