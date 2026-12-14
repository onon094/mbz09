#!/usr/bin/env bash
# Linux 云端入口。与旧版开发 Compose 隔离，不改变本地启动方式。
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
ROOT=$(pwd -P)
action=${1:-start}
fail() { echo "错误：$*" >&2; exit 1; }

case "$action" in
  start|restart|stop|status|logs|check) ;;
  *) echo "用法: bash start.sh [start|restart|stop|status|logs|check]"; exit 2 ;;
esac

[[ -f deploy/cloud.yml ]] || fail "请把部署包解压到项目根目录"
command -v docker >/dev/null || fail "请先安装 Docker Engine 和 Docker Compose v2.20+"
if docker compose version >/dev/null 2>&1; then
    compose=(docker compose)
elif command -v docker-compose >/dev/null; then
    compose=(docker-compose)
else
    fail "未安装 Docker Compose v2.20+"
fi
docker info >/dev/null 2>&1 || fail "Docker 未启动或当前用户没有访问权限"

export MBZ_UID="$(id -u)" MBZ_GID="$(id -g)"
export MBZ_WEB_PORT=${MBZ_WEB_PORT:-5173} MBZ_ADMIN_PORT=${MBZ_ADMIN_PORT:-5180}
host=${MBZ_HOST:-8.160.121.163}
export MBZ_ADMIN_URL=${MBZ_ADMIN_URL:-http://$host:$MBZ_ADMIN_PORT/}
export MBZ_ENV_FILE=${MBZ_ENV_FILE:-.env}
[[ -f "$MBZ_ENV_FILE" || "$MBZ_ENV_FILE" != .env ]] || MBZ_ENV_FILE=.env.cloud.local
compose+=(--env-file /dev/null --project-directory "$ROOT" -p mbz-cloud -f "$ROOT/deploy/cloud.yml")

# 服务管理不依赖重新构建或新的配置文件。
case "$action" in
  stop|status|logs)
    [[ -f "$MBZ_ENV_FILE" ]] || MBZ_ENV_FILE=/dev/null
    case "$action" in
      stop) "${compose[@]}" stop ;;
      status) "${compose[@]}" ps -a ;;
      logs) "${compose[@]}" logs --tail 100 -f ;;
    esac
    exit 0 ;;
esac

admin='frontend/admin(1)/admin/dist'
for file in "$admin/index.html" frontend/src/main.js frontend/package.json frontend/package-lock.json \
            api/main.py deploy/cloud.Dockerfile .dockerignore \
            deploy/cloud-admin.conf deploy/nginx.conf deploy/cloud.yml; do
    [[ -s "$file" ]] || fail "缺少 $file，请上传完整项目，后台需包含整个 dist 和 assets"
done
[[ -d "$admin/assets" ]] || fail "后台缺少 assets 目录"
while read -r asset; do
    [[ -s "$admin/$asset" ]] || fail "缺少后台资源 $asset"
done < <(grep -oE 'assets/[A-Za-z0-9_.-]+\.(js|css)' "$admin/index.html")

if [[ ! -f "$MBZ_ENV_FILE" && "$MBZ_ENV_FILE" == .env.cloud.local ]]; then
    [[ -f .env.example ]] || fail "找不到 .env 和 .env.example"
    [[ "$action" != check ]] || fail "首次启动请运行 bash start.sh 生成 .env.cloud.local"
    # 没有 .env 才生成独立配置，密钥落盘后保持不变。
    (
        umask 077
        set -C
        {
            sed -e 's/\r$//' -e '/^JWT_SECRET_KEY=/d' .env.example
            printf '\nJWT_SECRET_KEY='
            od -An -N32 -tx1 /dev/urandom | tr -d ' \n'
            printf '\n'
        } > .env.cloud.local
    )
    echo "已生成 .env.cloud.local，请按需补齐模型及向量化配置后重启。"
fi
[[ -r "$MBZ_ENV_FILE" ]] || fail "无法读取 $MBZ_ENV_FILE"
grep -Eq '^[[:space:]]*JWT_SECRET_KEY[[:space:]]*=[[:space:]]*[^[:space:]]{32,}' "$MBZ_ENV_FILE" ||
    fail "请在 $MBZ_ENV_FILE 中配置强随机 JWT_SECRET_KEY，可用 openssl rand -hex 32 生成"
grep -Eq '^[[:space:]]*DATABASE_URL[[:space:]]*=.+$' "$MBZ_ENV_FILE" ||
    fail "请明确配置 DATABASE_URL，SQLite 推荐 sqlite+aiosqlite:///./data/app.db"
# 旧开发环境在根目录，容器统一使用 data 下的独立副本。
if grep -Eq "^[[:space:]]*DATABASE_URL=['\"]?sqlite(\\+aiosqlite)?:///(\\./)?mabangzhi\\.sqlite3['\"]?[[:space:]]*$" "$MBZ_ENV_FILE"; then
    compose+=(-f "$ROOT/deploy/cloud-legacy.yml")
    if [[ "$action" != check && ! -e data/mabangzhi.sqlite3 && -f mabangzhi.sqlite3 ]]; then
        echo "将旧库快照保存到 data/mabangzhi.sqlite3，根目录原库保持不变。"
        mkdir -p data
        command -v python3 >/dev/null || fail "旧库首次备份需要 python3 和 sqlite3 标准库"
        python3 - <<'PY'
import os
import sqlite3
import tempfile
from contextlib import closing

with tempfile.TemporaryDirectory(dir="data") as folder:
    path = os.path.join(folder, "snapshot.db")
    with closing(sqlite3.connect("file:mabangzhi.sqlite3?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(path)) as dest:
            source.backup(dest)
            if dest.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise SystemExit("数据库快照验证失败，已停止启动")
    os.link(path, "data/mabangzhi.sqlite3")
PY
    fi
    echo "云端使用 data/mabangzhi.sqlite3，后续备份请以此文件为准。"
elif grep -Eq '^[[:space:]]*DATABASE_URL=.*sqlite' "$MBZ_ENV_FILE" &&
   ! grep -Eq '^[[:space:]]*DATABASE_URL=.*sqlite(\+aiosqlite)?:///((\./|/app/)?data/)[^[:space:]]+' "$MBZ_ENV_FILE"; then
    fail "SQLite 请配置为 sqlite+aiosqlite:///./data/app.db 或兼容的根目录 mabangzhi.sqlite3"
fi
"${compose[@]}" config -q
if [[ "$action" == check ]]; then
    echo "项目文件、Docker 和 Compose 配置检查通过。"
    exit 0
fi
mkdir -p data uploads
options=(up -d --build --wait --wait-timeout 180)
[[ "$action" != restart ]] || options+=(--force-recreate)
if ! "${compose[@]}" "${options[@]}"; then
    "${compose[@]}" ps -a || true
    fail "启动失败，请运行 bash start.sh logs 查看日志"
fi
echo "学员端：http://$host:$MBZ_WEB_PORT/"
echo "管理端：$MBZ_ADMIN_URL"
echo "健康检查：http://$host:$MBZ_WEB_PORT/api/v1/health/ready"
echo "状态、日志、停止：bash start.sh status | logs | stop"
