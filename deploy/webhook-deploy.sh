#!/usr/bin/env bash
# 由 Gitee WebHook 服务异步触发：拉取 master 并执行构建/迁移/启动/健康检查。
set -euo pipefail

export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

# 部署锁：和手工 update.sh、Gitee Go 部署共用同一个锁文件。
exec 9>/var/lock/mbz-deploy.lock
flock -n 9 || {
  echo "$(date '+%F %T') 已有部署在运行，本次跳过"
  exit 0
}

cd /opt/mbz/app

export GIT_TERMINAL_PROMPT=0
export GIT_SSH_COMMAND="ssh -i /root/.ssh/gitee_mbz -o IdentitiesOnly=yes -o BatchMode=yes"

echo "$(date '+%F %T') 收到 Gitee WebHook，开始拉取代码"
git pull --ff-only

echo "$(date '+%F %T') 开始执行 deploy/ci-deploy.sh"
bash deploy/ci-deploy.sh
