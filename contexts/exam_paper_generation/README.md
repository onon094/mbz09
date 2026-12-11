# exam_paper_generation（试卷生成）

## 职责边界
按知识点、难度、题型配比自动组卷，输出可打印/可在线作答的试卷与标准答案。
**不含**：批改、学情分析。

## 核心用例
| 用例 | 说明 |
| --- | --- |
| `CreatePaperBlueprint` | 定义题型配比、难度分布、知识点覆盖 |
| `GeneratePaper` | 按蓝图从题库组卷（可含 AI 生成题） |
| `RegenerateItem` | 单题替换/重生成 |
| `ExportPaper` | 导出 PDF / Word / 在线作答格式 |

## 领域对象
`Blueprint`、`Paper`、`PaperItem`、`QuestionBank`、`DifficultyLevel`

## 关键约束
- 组卷必须满足蓝图约束（总分、题型数、知识点覆盖率），不满足时抛 `ConflictError`
- 生成的题目需经审核状态流转：`draft -> reviewed -> published`

## 依赖
- 允许：`shared.infrastructure.llm`、`db`、`tool_registry`
- 禁止：直接读写其他上下文的表

## 内部目录约定
```
exam_paper_generation/
├── domain/
├── application/
├── infrastructure/
└── api.py
```
