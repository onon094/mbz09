# exam_paper_generation（出题生产者）

## 职责边界
按练习/章节考试模式生成四类题目，**不暴露 REST、不直接读写数据库**。由
`self_practice` 通过端口调用，结果由编排者校验并落库。

实现依据：[自主练习与章节考试模块开发设计说明书](../../docs/码帮智%20·%20自主练习与章节考试模块开发设计说明书.md) §8。

## 对外契约（结构性子类型，不 import 编排者）
- `plan_counts(total_chars, mode) -> dict`：练习按字符数三档，考试固定 20/5/1/1；
- `async generate(request: dict) -> dict`：返回 `{"questions": [...], "warnings": [...]}`；
- 请求/结果 Schema 副本在 `domain/schemas.py`，必须与
  `self_practice/domain/contracts.py` 逐字一致。

## 流水线
```
校验 Schema → 逐条 Markdown 清洗 → 代码块门禁 → 题量/分配
→ 代码题确定性挖空（不调模型）
→ 不定项/论述/场景分批调用 ainvoke_llm（5/3/1，Semaphore(3)，失败重试 1 次）
→ 解析 JSON → L1/L2 校验与去重 → 返回 questions + warnings
```

- 单批失败丢弃该批并记 warning；全部失败抛 `UpstreamError`，编排者不落库。
- 代码题仅当存在 ≥15 行围栏代码块时生成；没有可挖标识符时跳过并记 warning。
- 模型输出允许额外 `source_index`（用于溯源到 video_id/chapter_id），返回前删除，
  对编排者保持冻结 Schema。
- 不缓存，每次请求重新生成（FR-017）。

## 目录
| 文件 | 职责 |
| --- | --- |
| `domain/counts.py` | 题量映射与边界 |
| `domain/allocate.py` | 题型分配、代码块门禁、取最长代码块 |
| `domain/clean.py` | PDF 硬换行、OCR 碎片、占位符清洗 |
| `domain/blanking.py` | 确定性挖空，答案可回溯 |
| `domain/prompts.py` | 三类提示词 |
| `domain/validate.py` | JSON 解析、结构校验、去重、来源映射 |
| `domain/schemas.py` | 契约副本 |
| `infrastructure/adapter.py` | 分批、并发、重试、降级，实现出题端口 |

## 测试
```powershell
python -m pytest tests/unit/practice -q
python -m ruff check contexts/exam_paper_generation
```
模型调用在测试中替换 `contexts.exam_paper_generation.infrastructure.adapter.ainvoke_llm`，
不访问真实模型。
