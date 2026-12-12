# sales_assistant（销售助手）

> 面向 C 端销售 / 顾问场景的 AI 对话助手：听懂意图 → 引导选方向 → 推荐课程 + 答 FAQ → 留联系方式。
> 模块标识：`sales`；路由前缀：`/sales`（全路径 `/api/v1/sales`）。

## 职责边界
- **做**：课程分类引导、课程推荐话术、报名/学习 FAQ 问答、线索留资、会话记录。
- **不做**：教学答疑、考试成绩计算；**不编造课程 / 答案**（不确定就如实告知 / 建议找老师）。

## 核心用例（对应需求 FR-001 ~ FR-006）
| 用例 | 说明 |
| --- | --- |
| 课程分类引导 | 多轮：模糊意向 → 一级方向 → 二级岗位（FR-001） |
| 课程介绍咨询 | 选完二级岗位 → 调课程接口 → LLM 组织推荐话术（FR-002） |
| 报名与就业咨询 | FAQ 检索回答报名 / 学费 / 就业（FR-003） |
| 学习咨询 | FAQ 检索回答学习模式 / 周期 / 零基础（FR-004） |
| 线索留资与跟进 | 抽手机号 / 微信 → 落库线索 → 挂接 VIP 报到（FR-005） |
| 会话记录 | 每轮落 user + assistant 两条，source=sales（FR-006） |

## 意图（Intent）
`direction_guide` / `course_intro` / `enrollment_faq` / `study_faq` / `lead_capture`

## 分层结构
```
contexts/sales_assistant/
├── domain/          # 纯业务规则（意图、分类树、留资校验、会话状态、端口协议）
├── application/     # 用例编排（SalesService.chat，把规则和端口串成一次对话）
├── infrastructure/  # 端口实现（课程接口、FAQ 检索、VIP 上报、数据库仓储）
├── interface/       # 对外入口（routes / schemas / dependencies）
└── data/            # 模块私有数据（faq.md、mock_courses.json）
```

## 端口（domain/ports.py，阶段②实现）
| 端口 | 作用 |
| --- | --- |
| CourseCatalogPort | 取一级 / 二级分类、课程列表（真实接口 / mock / 兜底树） |
| FaqRetrieverPort | FAQ 检索（当前本地确定性检索 faq.md，可替换为向量检索） |
| VipReportPort | 留资后上报 VIP 报到流程（当前 Fake 打日志） |
| LeadRepositoryPort | 写入线索 crm_lead |
| ConversationRepositoryPort | 会话记录 conversation_message（source=sales） |

## 依赖边界
- 允许：`shared`（llm / db / conversation / cache / memory / http 等）。
- 禁止：其它 `contexts/*`、`api`。

## API 契约（草案，待组长 / 前端冻结）
统一前缀 `/api/v1`；本模块 router 前缀 `/sales`；字段一律 **snake_case**；成功直接返回业务对象。

### POST /api/v1/sales/chat
单入口，多轮对话都走它。

请求：
```json
{
  "conversation_id": "3f9a1c2b-xxxx（前端打开窗口时生成的 UUID，同一窗口多轮复用）",
  "message": "我想学编程"
}
```

响应（方向引导 direction_guide）：
```json
{
  "reply": "想学编程很棒～你更想往哪个方向学？",
  "intent": "direction_guide",
  "options": [{"id": "ai", "name": "人工智能"}, {"id": "fe", "name": "前端开发"}],
  "state": {"level1_id": null, "level2_id": null},
  "lead_saved": false
}
```

响应（课程推荐 course_intro）：
```json
{
  "reply": "后端方向有这些课程：《Java 后端工程师》……（只讲名称与核心内容，不报价格/课时）",
  "intent": "course_intro",
  "courses": [{"name": "Java 后端工程师", "intro": "...", "cover": "url", "duration": "约 6 个月"}],
  "state": {"level1_id": "be", "level2_id": "be_java"},
  "lead_saved": false
}
```

响应（留资 lead_capture）：
```json
{
  "reply": "已记下你的手机号，招生老师会尽快联系你～",
  "intent": "lead_capture",
  "lead_saved": true,
  "contact_masked": "138****8888"
}
```

## 架构图
```mermaid
flowchart TD
    U[游客 / 前端] -->|POST /api/v1/sales/chat| I[interface 路由层]
    I --> A[application SalesService.chat 编排]
    A --> D[domain 纯逻辑：意图 / 分类树 / 正则 / 状态机]
    A --> P[ports 端口协议]
    P --> C[课程适配器 CourseCatalog]
    P --> F[FAQ 检索 FaqRetriever]
    P --> V[VIP 上报 VipReport]
    P --> L[线索仓储 LeadRepository]
    P --> M[会话仓储 ConversationRepository]
    A --> LLM[LLM 意图识别 + 话术生成]
    A --> MEM[会话状态 短期缓存]
```

## 数据资源（data/）
- `faq.md`：FAQ 内容源（来自 faq（student）.md，30+ 条）。
- `mock_courses.json`：课程分类 / 课程的本地假数据（开发 / 测试用）。

## 测试
- 单元测试：`tests/unit/sales`
- 集成测试：`tests/integration/sales`
- 运行：`python -m pytest tests/unit/sales tests/integration/sales -q`

## 进度与计划
见 [开发计划与进度.md](开发计划与进度.md)。

## 给组长的集成说明
见 [集成说明-给组长.md](集成说明-给组长.md)。
