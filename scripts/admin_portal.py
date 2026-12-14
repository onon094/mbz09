"""管理后台独立门户：把 `frontend/admin(1)/admin/dist` 单独跑在一个端口上。

为什么不用主站 SPA：新后台是独立构建（hash 路由 + 自己的 token 键
`admin_access_token`），要和学员端完全隔离，所以单独端口 + `/api` 反代到后端，
既不共享主站路由，也不需要给后端加跨域白名单。

用法：
    python scripts/admin_portal.py                # 默认 127.0.0.1:5180 → 后端 8000
    python scripts/admin_portal.py --port 5181 --api http://127.0.0.1:8000

只读本地 dist 目录，不改前端产物；文件缺失时明确报错而不是返回空白页。
"""

from __future__ import annotations

import argparse
import http.server
import socketserver
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_DIST = Path("frontend/admin(1)/admin/dist")
HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
}


class PortalHandler(http.server.SimpleHTTPRequestHandler):
    """静态资源直出；`/api/**` 反代到后端；未知路径回落 index.html（hash 路由）。"""

    dist: Path = DEFAULT_DIST
    api_base: str = "http://127.0.0.1:8000"

    # 运维排查用：把访问日志压成一行，不刷屏
    def log_message(self, fmt: str, *args) -> None:  # noqa: A003
        sys.stderr.write("[portal] %s\n" % (fmt % args))

    def _send_file(self, path: Path) -> None:
        if not path.is_file():
            self.send_error(404, "not found")
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/api/"):
            self._proxy("GET")
            return
        rel = self.path.split("?")[0].lstrip("/")
        target = (self.dist / rel).resolve() if rel else self.dist / "index.html"
        # 防目录穿越：只允许 dist 之内的文件
        if not str(target).startswith(str(self.dist.resolve())) or not target.is_file():
            target = self.dist / "index.html"
        self._send_file(target)

    def do_POST(self) -> None:  # noqa: N802
        self._proxy("POST")

    def do_PUT(self) -> None:  # noqa: N802
        self._proxy("PUT")

    def do_PATCH(self) -> None:  # noqa: N802
        self._proxy("PATCH")

    def do_DELETE(self) -> None:  # noqa: N802
        self._proxy("DELETE")

    def _proxy(self, method: str) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP_HEADERS}
        request = urllib.request.Request(
            f"{self.api_base}{self.path}", data=body, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as resp:
                payload = resp.read()
                self.send_response(resp.status)
                for key, value in resp.headers.items():
                    if key.lower() not in HOP_HEADERS:
                        self.send_header(key, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
        except urllib.error.HTTPError as exc:
            payload = exc.read()
            self.send_response(exc.code)
            for key, value in exc.headers.items():
                if key.lower() not in HOP_HEADERS:
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except urllib.error.URLError as exc:
            message = f'{{"code":"UPSTREAM_UNAVAILABLE","message":"后端未启动：{exc.reason}"}}'
            data = message.encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)


class PortalServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> int:
    parser = argparse.ArgumentParser(description="管理后台独立门户")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5180)
    parser.add_argument("--api", default="http://127.0.0.1:8000", help="后端地址")
    parser.add_argument("--dist", default=str(DEFAULT_DIST))
    args = parser.parse_args()

    dist = Path(args.dist)
    if not (dist / "index.html").is_file():
        print(f"找不到前端产物：{dist / 'index.html'}（请先构建 dist）", file=sys.stderr)
        return 1

    PortalHandler.dist = dist
    PortalHandler.api_base = args.api.rstrip("/")
    with PortalServer((args.host, args.port), PortalHandler) as httpd:
        print(f"管理后台独立门户： http://{args.host}:{args.port}/")
        print(f"接口反代：        /api/** → {PortalHandler.api_base}")
        httpd.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
