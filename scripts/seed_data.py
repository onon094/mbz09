"""初始化演示数据。

用法：
    python -m scripts.seed_data            # 写入演示数据
    python -m scripts.seed_data --reset    # 先清空再写入（仅开发环境）

注意：脚本必须幂等，重复执行不应产生重复数据。
"""

import argparse
import asyncio
import logging

from shared.infrastructure.config.settings import get_settings
from shared.infrastructure.observability.logging import configure_logging

logger = logging.getLogger("seed")


async def seed_users() -> None:
    """TODO: 创建管理员与示例教师/学生账号。"""


async def seed_knowledge_points() -> None:
    """TODO: 灌入学科 -> 章节 -> 知识点三级基础数据。"""


async def seed_questions() -> None:
    """TODO: 灌入示例题库（客观题 + 主观题，含评分要点）。"""


async def reset() -> None:
    """TODO: 按依赖倒序清空业务表（禁止在 prod 执行）。"""
    settings = get_settings()
    if settings.app_env != "dev":
        raise SystemExit("拒绝执行：--reset 仅允许在 APP_ENV=dev 下使用")


async def main() -> None:
    parser = argparse.ArgumentParser(description="灌入演示数据")
    parser.add_argument("--reset", action="store_true", help="先清空数据")
    args = parser.parse_args()

    settings = get_settings()
    configure_logging(settings.log_level)
    logger.info("开始灌入演示数据 env=%s db=%s", settings.app_env, settings.database_url.split("@")[-1])

    if args.reset:
        await reset()

    await seed_users()
    await seed_knowledge_points()
    await seed_questions()

    logger.info("演示数据灌入完成")


if __name__ == "__main__":
    asyncio.run(main())
