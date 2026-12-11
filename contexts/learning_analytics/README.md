# learning_analytics（学情分析）

## 职责边界
汇总作答、成绩、练习行为，产出学情画像、薄弱点诊断与教学建议。
**只读**其他上下文产生的数据（通过事件或只读视图），不反向修改业务数据。

## 核心用例
| 用例 | 说明 |
| --- | --- |
| `BuildStudentProfile` | 生成学生知识点掌握画像 |
| `DiagnoseWeakPoints` | 定位薄弱知识点与错误模式 |
| `ClassReport` | 班级维度统计与分布分析 |
| `SuggestIntervention` | 给出分层教学/练习建议 |

## 领域对象
`StudentProfile`、`MasterySnapshot`、`WeakPointDiagnosis`、`ClassReport`

## 关键约束
- 分析结果按周期快照落库，避免每次实时全量计算
- 涉及学生个人数据，输出需脱敏（不含手机号、身份证等）

## 依赖
- 允许：`shared.infrastructure.db`（只读查询/视图）、`llm`（生成建议文案）
- 禁止：写入其他上下文的业务表

## 内部目录约定
```
learning_analytics/
├── domain/
├── application/
├── infrastructure/
└── api.py
```
