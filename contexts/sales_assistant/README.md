# sales_assistant（销售助手）

## 职责边界
面向 C 端销售/顾问场景的 AI 对话助手，负责线索理解、话术生成、异议处理与跟进建议。
**不含**：教学类内容、考试成绩计算。

## 核心用例
| 用例 | 说明 |
| --- | --- |
| `StartConversation` | 创建销售会话，绑定客户画像 |
| `GeneratePitch` | 基于客户画像生成推荐话术 |
| `HandleObjection` | 识别异议类型并给出应答 |
| `SummarizeConversation` | 生成会话摘要与下一步跟进建议 |

## 领域对象
`CustomerProfile`、`Conversation`、`Message`、`PitchSuggestion`、`FollowUpTask`

## 依赖
- 允许：`shared.infrastructure.llm`、`memory`、`tool_registry`
- 禁止：其他 `contexts/*`，不得直接 import `api`

## 内部目录约定
```
sales_assistant/
├── __init__.py
├── domain/          # 实体、值对象、领域服务（纯 Python，无 IO）
├── application/     # 用例编排（依赖端口接口）
├── infrastructure/  # 仓储实现、外部适配器
└── api.py           # 该上下文对外的路由/服务入口
```
