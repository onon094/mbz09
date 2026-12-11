# self_practice（自主练习）

## 职责边界
学生端自适应练习：题目推荐、作答提交、错题归集、掌握度更新。
**不含**：试题命制（由 `exam_paper_generation` 提供题库）、成绩分析报表（`learning_analytics`）。

## 核心用例
| 用例 | 说明 |
| --- | --- |
| `RecommendPractice` | 按掌握度与薄弱点推荐题目 |
| `SubmitAnswer` | 提交作答并即时判定对错 |
| `ReviewMistakes` | 错题本查看与重练 |
| `UpdateMastery` | 依据作答结果更新知识点掌握度 |

## 领域对象
`PracticeSession`、`Question`、`Answer`、`MistakeRecord`、`MasteryScore`

## 依赖
- 允许：`shared.infrastructure.llm`（题目讲解）、`db`、`memory`
- 禁止：跨上下文直连；需要题库时通过端口接口注入

## 内部目录约定
```
self_practice/
├── domain/
├── application/
├── infrastructure/
└── api.py
```
