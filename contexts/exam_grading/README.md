# exam_grading（考试批改）

## 职责边界
主观题/客观题批改，评分与评语生成，人工复核流转。
**不含**：组卷、学情报表。

## 核心用例
| 用例 | 说明 |
| --- | --- |
| `GradeObjectiveItems` | 客观题按标准答案自动判分 |
| `GradeSubjectiveItems` | 主观题 AI 评分 + 采分点打分 + 评语 |
| `RequestManualReview` | 低置信度结果转人工复核 |
| `FinalizeGrading` | 复核完成后锁定成绩并发布 |

## 领域对象
`Submission`、`AnswerSheet`、`GradeResult`、`RubricItem`、`ReviewTask`

## 关键约束
- AI 评分必须带 `confidence`，低于阈值（默认 0.75）自动进入人工复核
- 成绩锁定后不可修改，修正需走 `Regrade` 流程并留痕

## 依赖
- 允许：`shared.infrastructure.llm`、`db`
- 禁止：跨上下文直接改成绩数据

## 内部目录约定
```
exam_grading/
├── domain/
├── application/
├── infrastructure/
└── api.py
```
