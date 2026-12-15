#!/usr/bin/env bash
# GitHub Actions 通过 SSH 触发的 ECS 生产部署脚本。
set -euo pipefail

export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="$APP_DIR/docker-compose.prod.yml"

exec 9>/var/lock/mbz-deploy.lock
flock -n 9 || {
  echo "$(date '+%F %T') 已有部署正在运行，本次跳过"
  exit 0
}

cd "$APP_DIR"

if [ ! -f .env ]; then
  echo "ERROR: $APP_DIR/.env 不存在，终止部署"
  exit 1
fi

echo "[1/6] 准备持久化目录"
mkdir -p data uploads docs
if [ "$(id -u)" -eq 0 ]; then
  chown -R 10001:10001 data uploads
else
  chown -R 10001:10001 data uploads 2>/dev/null || true
fi

echo "[2/6] 数据库备份"
if [ -x /opt/mbz/backup/backup.sh ]; then
  /opt/mbz/backup/backup.sh
else
  echo "INFO: 未检测到可执行的 /opt/mbz/backup/backup.sh，跳过自动备份"
fi

echo "[3/6] 构建最新镜像"
docker compose -f "$COMPOSE_FILE" build

echo "[4/6] 执行数据库迁移"
docker compose -f "$COMPOSE_FILE" run --rm api python -m shared.infrastructure.db.init_db

echo "[5/6] 启动或重建容器"
docker compose -f "$COMPOSE_FILE" up -d

echo "[6/6] 健康检查"
for _attempt in $(seq 1 30); do
  if curl -fsS http://127.0.0.1/api/v1/health/ready >/dev/null 2>&1; then
    echo "部署成功: $(git rev-parse --short HEAD)"
    docker image prune -f >/dev/null 2>&1 || true
    exit 0
  fi
  sleep 2
done

echo "ERROR: 健康检查失败，最近状态和日志如下"
docker compose -f "$COMPOSE_FILE" ps || true
docker compose -f "$COMPOSE_FILE" logs --tail=100 api || true
exit 1
