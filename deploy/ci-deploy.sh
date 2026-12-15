#!/usr/bin/env bash
# Gitee Go 在 ECS 主机组上执行的部署脚本。
# 前置条件：
#   1. 流水线已经 cd /opt/mbz/app 并执行 git pull --ff-only；
#   2. /opt/mbz/app/.env 已存在（不要提交到 Git）；
#   3. /opt/mbz/backup/backup.sh 已配置并可执行。
# 本脚本只负责：备份 -> 构建 -> 迁移 -> 启动 -> 健康检查。
set -euo pipefail

# 主机组 agent 可能使用最小 PATH，显式补上常用命令目录。
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

APP_DIR=/opt/mbz/app
COMPOSE_FILE="$APP_DIR/docker-compose.prod.yml"

cd "$APP_DIR"

if [ ! -f .env ]; then
  echo "ERROR: $APP_DIR/.env 不存在，终止部署"
  exit 1
fi

# 上线前置检查：缺后台产物或 Milvus root 密码时立即停止，避免半部署。
if [ ! -s "frontend/admin(1)/admin/dist/index.html" ] || [ ! -d "frontend/admin(1)/admin/dist/assets" ]; then
  echo "ERROR: 缺少管理后台构建产物 frontend/admin(1)/admin/dist，终止部署"
  exit 1
fi
if ! grep -Eq '^[[:space:]]*MILVUS_ROOT_PASSWORD[[:space:]]*=[[:space:]]*[^[:space:]#]{16,}' .env; then
  echo "ERROR: 请在 $APP_DIR/.env 设置至少 16 位的 MILVUS_ROOT_PASSWORD（建议 openssl rand -hex 24），终止部署"
  exit 1
fi

if [ ! -x /opt/mbz/backup/backup.sh ]; then
  echo "ERROR: /opt/mbz/backup/backup.sh 不存在或不可执行，终止部署"
  exit 1
fi

echo "[1/5] 备份数据库"
/opt/mbz/backup/backup.sh

echo "[2/5] 构建镜像"
docker compose -f "$COMPOSE_FILE" build

echo "[3/5] 执行数据库迁移"
docker compose -f "$COMPOSE_FILE" run --rm api python -m shared.infrastructure.db.init_db

echo "[4/5] 启动/重建容器"
docker compose -f "$COMPOSE_FILE" up -d

echo "[5/5] 健康检查"
for attempt in $(seq 1 30); do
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
