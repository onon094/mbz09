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
→ 解析 JSON → L1/L2 结构校验
→ 确定性质量校验（重复选项/要点、过短解析）
→ LLM 语义评审（off/shadow/enforce，默认 off）
→ 近似题干去重（同一试卷 + 最近历史题干）
→ 缺题补题 → 返回 questions + warnings
```

- 单批失败丢弃该批并记 warning；全部失败抛 `UpstreamError`，编排者不落库。
- 单次输出上限由 `LLM_MAX_TOKENS` 控制，必须 ≥4096（本地 8192）：论述 3 题实测约
  2.2k~3k tokens，2048 会在 JSON 中途截断，表现为 `*_batch_failed`、补题变慢和缺题。
- 代码题仅当存在 ≥15 行围栏代码块时生成；没有可挖标识符时跳过并记 warning。
- 模型输出允许额外 `source_index`（用于溯源到 video_id/chapter_id），适配器会在
  返回前删除内部素材下标，对编排者保持冻结 Schema。
- 不缓存，每次请求重新生成（FR-017）。

## 质量门禁
质量评测分两层，目的是降低“结构合法但内容错误”的题目落库概率，不能保证零幻觉：

| 层 | 内容 | 是否调模型 | 默认 |
| --- | --- | --- | --- |
| 确定性校验 | 重复选项、重复评分要点、解析少于 8 字、近似题干 | 否 | 始终开启 |
| 语义评审 | 事实依据、可答性、答案正确性、清晰度、不定项干扰项；要求逐字素材证据 | 是 | `off` |

语义评审模式通过模块私有环境变量 `EXAM_QUALITY_REVIEW_MODE` 控制：

| 值 | 行为 |
| --- | --- |
| `off` | 不调评审，只做确定性校验 |
| `shadow` | 调评审、写日志，但保留题目；用于真实模型校准 |
| `enforce` | 评审低分、证据找不到或素材下标无效的题丢弃，再走补题 |

- 评审按批调用，考试约增加 7 次调用（不定项 4 + 论述 2 + 场景 1），练习约增加
  4–5 次；代码题不调评审。
- 评审模型超时/JSON 非法时重试 1 次，仍失败则 fail-open：保留题目并记
  `practice_quality_review_failed`，避免评审故障阻断出题。
- 质量决策只写结构化日志（`practice_quality_review`、
  `practice_quality_question_dropped`），不新增 API 字段，不向学生暴露评分。
- 最终缺题仍由现有 `*_short` warning 表示；前端统一提示“部分题目未生成或未通过
  质量校验，本次试卷按实际题量生成”。
- 课程素材本身错误、评审模型自身偏差不在自动校验保证范围内，仍需教师抽样复核。

## 目录
| 文件 | 职责 |
| --- | --- |
| `domain/counts.py` | 题量映射与边界 |
| `domain/allocate.py` | 题型分配、代码块门禁、取最长代码块 |
| `domain/clean.py` | PDF 硬换行、OCR 碎片、占位符清洗 |
| `domain/blanking.py` | 确定性挖空，答案可回溯 |
| `domain/prompts.py` | 三类提示词 |
| `domain/quality.py` | 重复项、解析长度、近似题干、证据校验 |
| `domain/quality_review.py` | 语义评审提示词、评审结果解析与阈值 |
| `domain/validate.py` | JSON 解析、结构校验、去重、来源映射 |
| `domain/schemas.py` | 契约副本 |
| `infrastructure/quality.py` | 质量门禁编排、评审调用、日志、fail-open |
| `infrastructure/adapter.py` | 分批、并发、重试、降级，实现出题端口 |

## 测试
```powershell
python -m pytest tests/unit/practice -q
python -m ruff check contexts/exam_paper_generation
```
模型调用在测试中替换 `contexts.exam_paper_generation.infrastructure.adapter.ainvoke_llm`，
不访问真实模型。质量门禁测试位于 `tests/unit/practice/test_quality.py`，评审函数
通过 `QualityGate(reviewer=...)` 注入，不访问真实模型。
