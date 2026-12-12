# exam_grading（判分生产者）

## 职责边界
客观题确定性判分、主观题模型评分与人工复核标记，**不暴露 REST、不直接读写数据库**。
由 `self_practice` 通过端口调用，结果由编排者写入 `practice_answer`。

实现依据：[自主练习与章节考试模块开发设计说明书](../../docs/码帮智%20·%20自主练习与章节考试模块开发设计说明书.md) §9。

## 对外契约（结构性子类型，不 import 编排者）
- `async grade(request: dict) -> dict`：返回 `{"results": [...]}`，与请求 items 同序；
- 请求/结果 Schema 副本在 `domain/schemas.py`，必须与
  `self_practice/domain/contracts.py` 逐字一致。

## 判分口径
| 题型 | 规则 |
| --- | --- |
| `indefinite` | 所选下标集合与正确集合完全相等得满分，否则 0 |
| `code` | 逐空 `strip()` 后精确比对（区分大小写），按命中/总空数给分 |
| `essay` / `scenario` | 模型 0–full_score，0.5 粒度；`score >= 0.6 × full_score` 记正确 |
| 空作答 / 缺答 | 0 分，`grading_status=graded`，反馈「未作答」，**不调模型** |
| 模型失败（重试 1 次后） | `manual_review`，`score`/`is_correct` 为 `null`，**禁止写 0 分** |

- 主观题按题并行，最多 3 个模型调用。
- 分数越界裁剪到 `[0, full_score]` 后按 `graded` 处理。
- 不缓存、不修改数据库。

## 目录
| 文件 | 职责 |
| --- | --- |
| `domain/objective.py` | 不定项、代码填空确定性判分 |
| `domain/scoring.py` | 分数裁剪、0.6 阈值、人工复核/已判结果构造 |
| `domain/prompts.py` | 主观题批改提示词 |
| `domain/validate.py` | JSON 解析、分数裁剪 |
| `domain/schemas.py` | 契约副本 |
| `infrastructure/adapter.py` | 客观题本地判、主观题并发/重试、异常转人工复核 |

## 测试
```powershell
python -m pytest tests/unit/practice tests/integration/practice -q
python -m ruff check contexts/exam_grading
```
模型调用替换 `contexts.exam_grading.infrastructure.adapter.ainvoke_llm`；异常路径覆盖
`manual_review` 且分数为 null。
