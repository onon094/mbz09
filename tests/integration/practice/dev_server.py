"""practice 本地前端联调服务器（仅测试/演示，不是正式入口）。

用途：在不修改 `api/main.py`（组长公共装配文件）的前提下，把
`self_practice` 的 5 个端点、真实鉴权、临时 SQLite 与假模型组装成可访问的后端，
供 `frontend/` 本地页面验证 FR-010~FR-021、FR-036~FR-040。

启动：
    conda activate mbz
    python -m tests.integration.practice.dev_server

提供的仅本地接口：
- GET  /api/v1/dev/session  签发 8 小时演示 Token
- POST /api/v1/dev/reset    清空演示学生的练习数据，便于重复测试额度
- POST /api/v1/dev/fake-mode 切换出题/判分失败，验证 502 与人工复核展示
- GET  /api/v1/dev/status   查看当前假模型与额度开关状态

正式环境仍由组长完成 C1 公共装配；本文件不注册到正式 Router，也不改公共文件。
"""

import argparse
import os
import sys
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated

# 允许以 python tests/integration/practice/dev_server.py 直接运行。
sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn
from fastapi import Depends
from practice_fakes import FakeLLM
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

import contexts.exam_grading.infrastructure.adapter as grading_adapter_module
import contexts.exam_paper_generation.infrastructure.adapter as generation_adapter_module
from api.main import create_app
from contexts.exam_grading.infrastructure.adapter import ExamGradingAdapter
from contexts.exam_paper_generation.infrastructure.adapter import ExamPaperGeneratorAdapter
from contexts.self_practice.infrastructure.assembly import build_practice_service
from shared.infrastructure.config.settings import Settings
from shared.infrastructure.db import Base, transaction
from shared.infrastructure.db.models import (
    PracticeAnswer,
    PracticeQuestion,
    PracticeSession,
    SysUser,
)
from shared.infrastructure.security.tokens import TokenService
from shared.infrastructure.web.dependencies import get_db

# 仓库根目录：tests/integration/practice/dev_server.py -> parents[3]。
REPO_ROOT = Path(__file__).resolve().parents[3]
# 本地演示数据库，位于 .gitignore 忽略的 data/ 下。
DEFAULT_DB_PATH = REPO_ROOT / "data" / "practice-frontend.db"
# 演示学生 ID 与 JWT 密钥；只用于本地测试，不是生产配置。
DEMO_USER_ID = "00000000-0000-4000-8000-000000000001"
DEV_JWT_KEY = "practice-frontend-dev-key-0123456789"
# 演示 Token 有效期 8 小时，方便一次性测试完整流程。
TOKEN_HOURS = 8


class FakeModeRequest(BaseModel):
    """切换假模型失败模式的请求体。"""

    grading_failure: bool = False
    generation_failure: bool = False


def build_settings(db_path: Path) -> Settings:
    """构造本地演示 Settings，不读取用户 .env 或真实密钥。

    参数:
        db_path: 演示 SQLite 文件路径。

    返回:
        Settings: 仅本地测试使用的配置。
    """
    return Settings(
        _env_file=None,
        app_name="mabangzhi-practice-dev",
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_path.as_posix()}",
        jwt_secret_key=DEV_JWT_KEY,
        redis_enabled=False,
        cache_backend="memory",
        memory_backend="memory",
    )


def create_dev_app(db_path: Path, *, quota_enabled: bool = True, real_llm: bool = False):
    """创建带 practice 装配与 dev 辅助接口的本地 FastAPI 应用。

    参数:
        db_path: 演示 SQLite 文件路径。
        quota_enabled: 是否启用每日限额，默认 true。
        real_llm: 是否使用真实 LLM。默认 false，测试和 CI 使用确定性 FakeLLM；
                  本地演示真实题面时显式传 true 或命令行加 --real-llm。

    返回:
        FastAPI: 仅用于本地联调的应用实例。
    """
    # 模块私有配置从环境变量读取；在创建 service 前固定为请求内联素材。
    os.environ["COURSE_SOURCE"] = "request"
    os.environ["PRACTICE_QUOTA_ENABLED"] = "true" if quota_enabled else "false"

    settings = build_settings(db_path)
    app = create_app(settings)
    fake_llm = FakeLLM()
    app.state.dev_state = SimpleNamespace(
        fake_llm=fake_llm,
        quota_enabled=quota_enabled,
        real_llm=real_llm,
    )
    base_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def dev_lifespan(application):
        """在公共 lifespan 之后建演示库、种子用户、装配 practice 与假模型。"""
        async with base_lifespan(application):
            # create_all 仅用于全新的本地演示数据库；正式库仍走 Alembic。
            async with application.state.engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            async with application.state.session_factory() as session, transaction(session):
                if await session.get(SysUser, DEMO_USER_ID) is None:
                    session.add(SysUser(user_id=DEMO_USER_ID, username="practice-demo"))
            # 两个生产者适配器在调用时读取模块级 ainvoke_llm。
            # 默认替换为确定性 FakeLLM；--real-llm 时保留共享真实模型入口。
            if not real_llm:
                generation_adapter_module.ainvoke_llm = fake_llm
                grading_adapter_module.ainvoke_llm = fake_llm
            application.state.practice_service = build_practice_service(
                generation=ExamPaperGeneratorAdapter(),
                grading=ExamGradingAdapter(),
                settings=application.state.settings,
                course_http=application.state.course_http,
            )
            print("\n[practice-dev] 后端就绪。")
            print("[practice-dev] 前端启动：cd api-front-dev && npm run dev")
            print(f"[practice-dev] 出题模型：{'真实 LLM' if real_llm else 'FakeLLM（确定性测试数据）'}")
            print("[practice-dev] 前端进入个人中心 → 开始练习/章节考试，自动申请练习 Token。\n")
            yield

    app.router.lifespan_context = dev_lifespan
    _register_dev_routes(app, fake_llm)
    return app


def _register_dev_routes(app, fake_llm: FakeLLM) -> None:
    """注册仅本地使用的 dev 辅助接口。

    参数:
        app: FastAPI 应用。
        fake_llm: 可切换失败模式的假模型。

    返回:
        无。
    """

    @app.get("/api/v1/dev/session")
    async def dev_session():
        """签发演示学生 Token；正式环境不存在此端点。"""
        token = TokenService(app.state.settings).issue(
            DEMO_USER_ID, expires_delta=timedelta(hours=TOKEN_HOURS)
        )
        return {
            "token": token,
            "user_id": DEMO_USER_ID,
            "expires_in_seconds": TOKEN_HOURS * 3600,
        }

    @app.post("/api/v1/dev/reset")
    async def dev_reset(db: Annotated[AsyncSession, Depends(get_db)]):
        """清空演示学生的练习/题目/作答，重置每日限额计数。"""
        practice_ids = list(
            await db.scalars(
                select(PracticeSession.practice_id).where(
                    PracticeSession.student_id == DEMO_USER_ID
                )
            )
        )
        if practice_ids:
            async with transaction(db):
                await db.execute(
                    delete(PracticeAnswer).where(
                        PracticeAnswer.practice_id.in_(practice_ids)
                    )
                )
                await db.execute(
                    delete(PracticeQuestion).where(
                        PracticeQuestion.practice_id.in_(practice_ids)
                    )
                )
                await db.execute(
                    delete(PracticeSession).where(
                        PracticeSession.practice_id.in_(practice_ids)
                    )
                )
        return {"ok": True, "deleted_sessions": len(practice_ids)}

    @app.post("/api/v1/dev/fake-mode")
    async def dev_fake_mode(body: FakeModeRequest):
        """切换出题/判分失败，便于前端验证错误提示与人工复核。"""
        fake_llm.generation_failure = body.generation_failure
        fake_llm.grading_failure = body.grading_failure
        return {
            "generation_failure": fake_llm.generation_failure,
            "grading_failure": fake_llm.grading_failure,
        }

    @app.get("/api/v1/dev/status")
    async def dev_status():
        """返回本地演示状态，便于前端开发工具展示。"""
        return {
            "quota_enabled": app.state.dev_state.quota_enabled,
            "real_llm": app.state.dev_state.real_llm,
            "generation_failure": fake_llm.generation_failure,
            "grading_failure": fake_llm.grading_failure,
            "generation_calls": fake_llm.generation_calls,
            "grading_calls": fake_llm.grading_calls,
            "demo_user_id": DEMO_USER_ID,
        }


def main() -> None:
    """解析参数并启动本地联调服务器。"""
    parser = argparse.ArgumentParser(description="practice 本地前端联调服务器")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument(
        "--quota-disabled",
        action="store_true",
        help="关闭每日限额，方便连续测试（默认开启以验证 429）",
    )
    parser.add_argument(
        "--real-llm",
        action="store_true",
        help="使用 .env 中的真实 LLM 出题/判分；默认使用确定性 FakeLLM",
    )
    args = parser.parse_args()
    app = create_dev_app(
        args.db,
        quota_enabled=not args.quota_disabled,
        real_llm=args.real_llm,
    )
    print(f"[practice-dev] 访问 http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
