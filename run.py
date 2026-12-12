"""统一启动器；数据库升级单独执行，不复制应用。"""

import argparse

import uvicorn

from shared.infrastructure.config.settings import get_settings


def main():
    settings = get_settings()
    parser = argparse.ArgumentParser(description="启动码帮智 API")
    parser.add_argument("--host", default=settings.app_host)
    parser.add_argument("--port", type=int, default=settings.app_port)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    uvicorn.run("api.main:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
