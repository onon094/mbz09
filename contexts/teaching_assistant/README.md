# teaching_assistant（教学助手）

## 职责边界
辅助教师完成备课、课堂问答与课后辅导，输出教学内容而非成绩判定。
**不含**：试卷生成（见 `exam_paper_generation`）、自动批改（见 `exam_grading`）。

## 核心用例
| 用例 | 说明 |
| --- | --- |
| `PrepareLesson` | 按知识点生成教案、讲义与课堂提问 |
| `ExplainConcept` | 分层讲解知识点（难度可调） |
| `AnswerStudentQuestion` | 学生提问的多轮答疑 |
| `GenerateExercises` | 生成随堂练习题与解析 |

## 领域对象
`LessonPlan`、`KnowledgePoint`、`TeachingMaterial`、`QASession`、`Exercise`

## 依赖
- 允许：`shared.infrastructure.llm`、`memory`、`tool_registry`
- 禁止：其他 `contexts/*`；与批改上下文的交互走事件/端口，不直接调用

## 内部目录约定
```
teaching_assistant/
├── domain/
├── application/
├── infrastructure/
└── api.py
```
