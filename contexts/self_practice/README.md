# self_practice（自主练习与章节考试）

## 职责边界
练习闭环编排者，也是三个练习上下文中**唯一暴露 REST** 的模块：创建练习/考试会话、
提交作答、历史列表、未完成列表、会话详情。出题与判分分别由
`exam_paper_generation`、`exam_grading` 通过端口提供；学情分析不在本模块。

实现依据：[自主练习与章节考试模块开发设计说明书](../../docs/码帮智%20·%20自主练习与章节考试模块开发设计说明书.md)（V2.1）。

## 对外端点（前缀 `/api/v1`）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/practice/sessions` | 创建练习/考试会话，201，响应脱敏题面 |
| POST | `/practice/sessions/{practice_id}/answers` | 提交作答，200；已提交会话幂等返回既有成绩 |
| GET | `/practice/sessions` | 历史列表，仅 `status=submitted`，支持 `session_type/page/page_size` |
| GET | `/practice/sessions/in-progress` | 未完成会话，`{items,total}`；每种类型只返回最新一条，旧 `in_progress` 视为已舍弃 |
| GET | `/practice/sessions/{practice_id}` | 会话详情；未提交脱敏，已提交返回完整回顾 |

全部端点要求有效本地用户（`get_current_user`）；`student_id` 只取验签 Token，
请求体不接收学生身份。成功直接返回业务对象，错误沿用公共 `{code,message,details,request_id}`。

## 分层
```
domain/          types、ports、contracts（JSON Schema 权威副本）、rules、errors
application/     commands、mappers、service（用例与事务边界）
infrastructure/  repository（异步、只 flush）、course_source、settings、assembly
interface/       schemas、dependencies、router
```

## 数据与事务
- 只读写 v0.5 的 `practice_session / practice_question / practice_answer`，ORM 从
  `shared.infrastructure.db.models` 导入，不在本模块声明 ORM/Base/Engine。
- 仓储只 `flush`，用例用 `shared.infrastructure.db.session.transaction` 提交；
  创建会话写会话+全部题目，提交判分写作答+回填会话，均为单事务。
- 未完成会话每种类型只保留最新一条；旧 `in_progress` 不物理删除，仍计入每日限额，
  但不在未完成列表返回，详情/提交统一 404。
- 限额：练习 2 次/考试 1 次，按 UTC+8 自然日、模块级 `asyncio.Lock` 串行；
  同一练习并发提交也有进程内锁，数据库唯一约束作为多进程兜底。

## 模块私有配置（环境变量）
| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `PRACTICE_QUOTA_ENABLED` | `true` | 关闭后跳过限额；生产环境关闭会拒绝启动 |
| `COURSE_SOURCE` | dev/test=`mock`，staging/prod=`http` | `request/mock/http` |
| `MOCK_COURSE_FILE` | `docs/模拟题库数据.json` | 虚拟快照路径，支持顶层或 `data` 包裹 |
| `COURSE_MOCK_FALLBACK` | `true` | `http` 失败是否回退 `mock` |
| `COURSE_API_TOKEN` | 空 | 真实课程接口凭证，只从环境读取，不落库/日志 |
| `EXAM_EXPECTED_ITEM_COUNT` | `8` | 考试期望素材条数，不符只写 warnings |

请求内联 `videos[].course_document` / `summary` 永远优先于配置的素材源。

`http` 素材源按码帮智平台接口约定调用
`POST {COURSE_API_BASE_URL}/eduvod/video/getFrontVideoList/{course_id}/1/100`，
请求头为 `token: <COURSE_API_TOKEN>`（平台登录 Token）；`docs/模拟题库数据.json`
即该接口的真实返回快照。前端本地联调时也可直接通过 Vite 代理调用平台接口。

## 组合根（待组长集成 C1）
三个上下文零导入，`PracticeService` 必须由 `api` 装配：

```python
from contexts.exam_grading.infrastructure.adapter import ExamGradingAdapter
from contexts.exam_paper_generation.infrastructure.adapter import ExamPaperGeneratorAdapter
from contexts.self_practice.infrastructure.assembly import build_practice_service

app.state.practice_service = build_practice_service(
    generation=ExamPaperGeneratorAdapter(),
    grading=ExamGradingAdapter(),
    settings=app.state.settings,
    course_http=app.state.course_http,
)
```

在完成上述装配前，端点返回 `503 PRACTICE_UNAVAILABLE`，不会静默降级。装配位置建议在
`api/main.py` 的 lifespan 内（公共文件，由组长修改）。

## 跨上下文契约
`domain/contracts.py` 保存出题/判分请求与结果的 JSON Schema（权威副本）；两个生产者的
`domain/schemas.py` 必须逐字一致，由 `tests/unit/practice/test_contract_schema.py` 断言。

## 测试
```powershell
python -m pytest tests/unit/practice tests/integration/practice -q
python -m ruff check contexts/self_practice contexts/exam_paper_generation contexts/exam_grading tests/unit/practice tests/integration/practice
```
集成测试使用临时 SQLite 与只挂本模块 Router 的测试 app，真实验签 Token，模型调用在
生产者实际导入路径上用局部 async 假函数替换，不访问外网或真实模型。
