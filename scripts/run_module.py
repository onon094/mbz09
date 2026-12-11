"""复用同一应用工厂，仅挂一个模块；不创建平行的正式应用入口。"""

import argparse

import uvicorn

from api.main import create_app
from api.routes.business import BUSINESS_ROUTERS
from shared.infrastructure.config.settings import get_settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("module", choices=BUSINESS_ROUTERS)
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args()
    settings = get_settings()
    uvicorn.run(
        create_app(settings, module=args.module),
        host=settings.app_host,
        port=args.port or settings.app_port,
    )


if __name__ == "__main__":
    main()
