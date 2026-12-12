# 组长要改的公共代码（照着做）

> 这份只写**组长要做的公共代码**，不写组员的前端/接口实现。  
> 先记住：这个功能**不需要新建表、不需要改字段、不需要写迁移**。  
> 草稿会写进现有的 `practice_answer` 表，这部分由组员 1 做。  
> 你负责新增项目统一启动入口、让正式 API 能装配 practice 服务，以及补公共文档；`PUT /draft` 本身由组员 1 写在 practice 模块里。

---

## 零、第 0 步：新增根目录 `run.py`（总启动入口）

目前项目的启动方式分散在 README 的 `uvicorn api.main:app`、单模块调试脚本 `scripts/run_module.py` 和 Docker 配置里，**没有根目录统一启动入口**；新同学或部署时不知道该从哪里启动。

组长新增根目录 `run.py`，只做“启动器”，不复制 FastAPI app、不改 `api/main.py` 的 `create_app`：

```python
"""项目统一启动入口。"""
import argparse

import uvicorn

from shared.infrastructure.config.settings import get_settings


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="启动码帮智 API")
    parser.add_argument("--host", default=settings.app_host)
    parser.add_argument("--port", type=int, default=settings.app_port)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    uvicorn.run("api.main:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
```

要求：

- `python run.py` 启动完整 API；本地开发用 `python run.py --reload`；
- 默认 host/port 读公共 `Settings`（`APP_HOST` / `APP_PORT`）；
- 保留 `scripts/run_module.py` 做单模块调试，不删除；
- 不修改 `Dockerfile` / `docker-compose.yml`，容器仍用 `uvicorn api.main:app`；
- 数据库初始化仍按 README 的 `python -m shared.infrastructure.db.init_db`，不要塞进 `run.py`；
- 建议同步把 README 的启动命令改成 `python run.py --reload`。

---

## 一、组长总共只做 4 件事

0. 新增根目录 `run.py`，作为项目统一启动入口；
1. 改 `api/main.py`，装配 `PracticeService`（C1）；
2. 改 2 个公共文档，补上草稿接口；
3. 合并前检查：没有改 `shared/`、`migrations/`、89 列测试。

`api/routes/business.py` **不用改**，practice 的 Router 已经注册好了。

---

## 二、第 1 步：改 `api/main.py`

### 2.1 在文件顶部加 3 行导入

在 `api/main.py` 的 import 区加：

```python
from contexts.exam_grading.infrastructure.adapter import ExamGradingAdapter
from contexts.exam_paper_generation.infrastructure.adapter import ExamPaperGeneratorAdapter
from contexts.self_practice.infrastructure.assembly import build_practice_service
```

### 2.2 在 `lifespan` 里加装配代码

找到 `api/main.py` 的 `lifespan` 函数，在下面这段代码之后：

```python
        app.state.course_http = HTTPClient(
            base_url=s.course_api_base_url,
            timeout=s.course_api_timeout,
            max_retries=s.http_max_retries,
        )
        stack.push_async_callback(app.state.course_http.aclose)
```

加：

```python
        app.state.practice_service = build_practice_service(
            generation=ExamPaperGeneratorAdapter(),
            grading=ExamGradingAdapter(),
            settings=s,
            course_http=app.state.course_http,
        )
```

位置在 `app.state.caches = {}` 之前即可。

### 2.3 在 `create_app` 里加一行默认值（建议）

找到 `api/main.py` 的 `create_app` 函数，在：

```python
    app.state.engine = None
```

下面加：

```python
    app.state.practice_service = None
```

### 2.4 改完后的效果

- 正式环境启动时，会创建 `PracticeService`；
- 不再返回 `503 PRACTICE_UNAVAILABLE`；
- 本地 `dev_server` 不受影响，所以本地联调不依赖这一步；
- 正式环境必须做这一步，否则组员 1 写的 `/draft` 接口在正式 API 里仍然 503。

### 2.5 不要改

- `api/routes/business.py`：practice 的 router 已经注册；
- `shared/`：不需要加模型；
- `migrations/`：不需要迁移；
- `tests/unit/shared/test_models_v05.py`：不需要改 89 列断言。

---

## 三、第 2 步：改 2 个公共文档

### 3.1 改 `docs/api-contract.md`

找到“自主练习（self_practice）”的表格，在：

```text
| POST | `/practice/sessions/{id}/answers` | 提交作答 |
```

下面加一行：

```text
| PUT | `/practice/sessions/{id}/draft` | 保存未提交作答草稿 |
```

### 3.2 改 `docs/码帮智 · 自主练习与章节考试模块开发设计说明书.md`

**第一处**：搜索“续答草稿（预留，v1.0 不实现）”。

把这一段：

```text
续答草稿（预留，v1.0 不实现）：现有三表无草稿列，v0.5 基线不允许加列。
过渡方案为前端本地暂存（key 为 practice_id）；若后续组长发布含草稿列的版本，
再补 PUT /practice/sessions/{practice_id}/draft（整份覆盖、幂等、不判分）。
```

改成：

```text
续答草稿：不新增表/列，复用 practice_answer 的 grading_status='pending' 行保存。
新增 PUT /practice/sessions/{practice_id}/draft，整份覆盖、幂等、不判分；
未提交的会话详情为已保存草稿的题目返回可选 answer_content，不返回参考答案与解析。
提交时在同一事务内删除 pending 草稿行，再写入最终判分作答。
```

**第二处**：搜索 `C2`。

把“若后续要求服务端续答草稿……需升 v0.5 版本”这一行，改成：

```text
| C2 | 续答草稿写入 practice_answer.pending | 三表已有 pending 状态，无需加列或迁移 | 已解决 |
```

---

## 四、第 3 步：改完检查

### 4.1 检查没有误改公共表结构

```powershell
git status --short
```

你会看到组员改的 `contexts/self_practice/...` 和前端文件，这是正常的。  
你只需要确认**没有**下面这些路径：

```text
shared/
migrations/
tests/unit/shared/test_models_v05.py
docs/数据库设计_v0.5.md
```

如果看到它们，停下来，不要合并。

### 4.2 跑后端测试

```powershell
python -m pytest tests/unit/practice tests/integration/practice -q
python -m ruff check contexts/self_practice tests/unit/practice tests/integration/practice
```

全部通过再合并。

注意：这一步要等组员 1 的草稿代码合并后才能跑；如果还没合并，先只做第 0、1、2 步的公共代码。

### 4.3 检查启动入口和 app 能加载

```powershell
python run.py --help
python -c "from api.main import app; print('app ok')"
```

看到帮助信息和 `app ok` 即可。

### 4.4 启动后确认

启动 `python run.py` 后，看日志没有 `PracticeService` 装配报错；有登录 Token 时访问练习接口，不再返回 503。

---

## 五、不要做的事

### 不要新建 `practice_draft` 表

现有 `practice_answer` 已经能存草稿：

```text
grading_status = 'pending'
is_correct     = NULL
score          = NULL
feedback       = NULL
answer_content = 学生答案
```

组员 1 会按这个方案写接口。你建新表反而会破坏 v0.5 的 89 列基线。

### 不要改 `shared/infrastructure/db/models/practice.py`

不需要加 `PracticeDraft` 模型。

### 不要改 `migrations/`

不需要 Alembic 迁移。

### 不要改 `tests/unit/shared/test_models_v05.py`

表结构没变，89 列断言不动。

### 不要把 `practice_service` 装配放到 `api/routes/business.py`

装配必须在 `api/main.py` 的 `lifespan` 里，因为需要 `app.state.course_http`。

---

## 六、一张纸总结

| 序号 | 文件 | 做什么 |
|---|---|---|
| 0 | `run.py`（新增）+ `README.md` | 新增项目统一启动入口 `python run.py`；README 启动命令同步 |
| 1 | `api/main.py` | 加 3 行 import；在 lifespan 里装配 `PracticeService`；`create_app` 里设默认 None |
| 2 | `docs/api-contract.md` | 加一行 `PUT /practice/sessions/{id}/draft` |
| 3 | `docs/码帮智 · 自主练习与章节考试模块开发设计说明书.md` | 把“草稿预留”改成“复用 practice_answer；新增 PUT 草稿接口” |
| 4 | 检查 | `git status` 没有 shared/migrations/89列测试；后端测试通过 |

**一句话：先加 `run.py`，再改 `api/main.py` 和两个文档；表、模型、迁移都不要动。**
