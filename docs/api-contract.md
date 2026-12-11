# API 契约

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
- 新增可选字段视为兼容变更，不提版本号。
- 契约变更必须同步更新本文件与 `docs/api-contract.md` 对应前端 `src/api/`。
