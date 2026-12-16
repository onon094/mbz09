# 阿里云 ECS Docker 部署手册（4 核 8G · Alibaba Cloud Linux 3 · 公网 IP）

> 面向第一次上云、不熟悉 Linux 的同学，照着做即可。
> 服务器：阿里云 ECS，4 核 8G，**Alibaba Cloud Linux 3**。
> 代码：Gitee 仓库 `reki_z_z/mbz_0923` 的 **master** 分支。
> 方式：**Docker Compose**（Nginx + FastAPI + MySQL 8），宿主机不安装 Python / Node / MySQL。
> 访问：`http://公网IP`（暂时不绑域名、不上 HTTPS）。
> 预计耗时：90～120 分钟。
> **全文示例公网 IP 是 `47.100.1.2`，请全部替换成你自己的公网 IP。**

> **生产升级提醒（Milvus 服务器化 + 后台公网入口）**：本文第 6 章的 Milvus Lite（`MILVUS_URI=./data/vector.db`）只适用于本地/历史部署。当前线上方案改为在同一 `docker-compose.prod.yml` 内运行 Milvus Standalone，并把管理后台独立发布在 5180 端口。升级步骤、需要设置的 `MILVUS_ROOT_PASSWORD` 以及 5180 安全组配置见 [Milvus 服务器部署与后台公网发布](Milvus服务器部署与后台公网发布.md)。

本手册对应的 Docker 栈已在本地 Docker 环境实测通过：Compose 配置校验、API 镜像构建、MySQL 8.0 迁移、健康/就绪检查、管理员登录、前端构建、Nginx 反向代理。阿里云主机上的 Docker 安装和镜像拉取按阿里云官方步骤编写，请按第 9 章逐条验收。

---

## 0. 开始前必须知道的五件事

### 0.1 master 目前是“可运行骨架”

master 可以正常启动，能提供：

- 健康检查：`/api/v1/health`、`/api/v1/health/ready`
- 登录 / 访客 / 当前用户：`/api/v1/auth/*`
- 练习草稿：`/api/v1/practice/sessions/{id}/draft`
- 前端占位页面（平台概览、各模块入口）

**还不包含**：完整练习、出题、批改、助教、销售、学情、后台。页面点进去是占位页，这是代码现状，不是部署失败。

> 想上完整功能，要先合并各成员分支、整理依赖，再重新部署。不要直接切 `demo`：demo 的 `requirements.txt` 当前包含未锁定的 `torch` 等大依赖，且缺少 MySQL 驱动 `asyncmy`，直接构建会失败。

### 0.2 端口只开放 80

| 服务 | 容器内端口 | 宿主/公网 |
|---|---|---|
| web（Nginx） | 80 | **`0.0.0.0:80`，公网可访问** |
| api（FastAPI） | 8000 | 不发布，仅 Docker 网络内 |
| mysql | 3306 | 不发布，仅 Docker 网络内 |

安全组只放行 22 和 80（以后加 443）。**不要放行 8000、3306。**

### 0.3 HTTP 只用于先跑通

用公网 IP + HTTP 时，登录密码在网络上明文传输。**只用于验收和内部测试**；有真实用户或真实数据前，按第 12 章绑域名、上 HTTPS。

### 0.4 国内服务器必须先配 Docker 镜像加速

ECS 国内节点直接拉 Docker Hub 往往很慢或失败。第 5 章会教你从阿里云“容器镜像服务 ACR”获取专属加速地址并写入 `/etc/docker/daemon.json`。**不配加速器，后面的 `docker build` 很可能卡住。**

### 0.5 为什么 API 镜像必须用 Python 3.11

项目依赖锁定 `asyncmy==0.2.9`，它没有 Python 3.12 的 Linux wheel；用 `python:3.12-slim` 构建会在 `pip install` 阶段编译失败。因此：

- `deploy/api.Dockerfile` 已改成 `FROM python:3.11-slim`；
- 根目录 `Dockerfile` 也同步改为 3.11；
- **不要自行改回 3.12**，除非同时升级并验证 `asyncmy`。

---

## 1. 部署完成后的架构

```text
用户浏览器
   │  http://47.100.1.2
   ▼
mbz-web 容器（Nginx，宿主机 80 → 容器 80）
   ├── /          → 镜像内 /usr/share/nginx/html（前端构建产物）
   ├── /api/      → http://api:8000（Docker 内部网络）
   └── /healthz   → http://api:8000/api/v1/health
                           │
                           ▼
                    mbz-api 容器（uvicorn 单进程）
                           │
                           ▼
                    mbz-mysql 容器（MySQL 8.0，3306 仅内部）
```

目录与文件：

| 路径 | 作用 |
|---|---|
| `/opt/mbz/app` | 代码仓库（Git 拉取） |
| `/opt/mbz/app/.env` | 生产配置与数据库密码（**不进 Git、不进镜像**） |
| `/opt/mbz/app/docker-compose.prod.yml` | 生产 Compose |
| `/opt/mbz/app/deploy/api.Dockerfile` | 后端镜像 |
| `/opt/mbz/app/deploy/frontend.Dockerfile` | 前端 + Nginx 镜像 |
| `/opt/mbz/app/deploy/nginx.prod.conf` | Nginx 生产配置 |
| `/opt/mbz/app/.dockerignore` | 防止 `.env`、node_modules 等进入镜像 |
| `/opt/mbz/backup` | 数据库备份 |
| Docker 卷 `mbz_mysql_data` | MySQL 数据（**容器删除后数据仍在**） |

---

## 2. 你需要准备什么

| # | 需要准备 | 说明 | 必须 |
|---|---|---|---|
| 1 | ECS 公网 IP | 控制台“实例详情”里的公网 IP | 是 |
| 2 | 服务器 root 密码或密钥 | 控制台可“重置实例密码” | 是 |
| 3 | 安全组修改权限 | 入方向放行 22、80 | 是 |
| 4 | 阿里云账号（可进 ACR 控制台） | 获取 Docker 镜像加速地址 | 是 |
| 5 | Gitee 仓库推送/克隆权限 | 推送本次部署文件；没有权限就用 ZIP 上传 | 是 |
| 6 | 大模型 API Key | 填 `LLM_API_KEY`；这次 master 不调用，但建议先填 | 建议 |
| 7 | 4 个强密码 | 服务器 root、MySQL root、MySQL 应用账号、后台 admin | 是 |
| 8 | 管理员用户名 | 例如 `admin` | 是 |
| 9 | 本地终端 | Windows PowerShell；传文件可装 WinSCP | 是 |
| 10 | 域名 + 备案 | 现在不绑也行，第 12 章再升级 HTTPS | 否 |
| 11 | 备份保留天数 | 建议 14 天 | 否 |

**不要把这些发到聊天里**：服务器密码、数据库密码、JWT 密钥、LLM API Key。它们只需要写进服务器上的 `/opt/mbz/app/.env`。

本次部署所需的 Docker 文件已经准备好（尚未提交）：

- `.dockerignore`
- `docker-compose.prod.yml`
- `deploy/api.Dockerfile`
- `deploy/frontend.Dockerfile`
- `deploy/nginx.prod.conf`
- 修改了根目录 `Dockerfile`（Python 3.11）
- 本手册与 `docs/deployment.md` 的入口链接

**下一步先按第 3 章提交并推送这些文件。**

---

## 3. 第 0 步：在本地提交并推送部署文件

在 Windows 打开 PowerShell：

```powershell
cd "F:\Learning by wolin\pro-dev\mbz-dev-0923"
git status --short
```

确认新增/修改文件都在预期内。**不要使用 `git add .`**，因为工作区里还有别人的改动（例如 `api-front-dev/`、`contexts/sales_assistant/README.md`）。

只显式加入本次部署相关文件：

```powershell
git add .dockerignore docker-compose.prod.yml deploy/api.Dockerfile deploy/frontend.Dockerfile deploy/nginx.prod.conf deploy/ci-deploy.sh deploy/gitee_webhook.py deploy/webhook-deploy.sh deploy/mbz-webhook.service deploy/webhook.env.example deploy/optional/gitee-go-enterprise.MasterPipeline.yml Dockerfile docs/deployment.md "docs/部署指南-阿里云ECS-4核8G.md"
git diff --cached --stat
git commit -m "chore(deploy): 增加阿里云 Docker 生产部署配置"
git push origin master
```

期望 `git push` 成功。如果被拒绝：

- 没有推送权限：让仓库所有者推送，或直接使用 6.3 的 ZIP 方案（ZIP 需要先完成上面的 commit）；
- 远端有新提交：不要强推，先和仓库所有者确认合并方式。

> 如果你不想提交文档，可以只提交部署文件；但 `docker-compose.prod.yml`、`deploy/*`、`.dockerignore` 必须在服务器拉到的代码里。

---

## 4. 第一阶段：阿里云控制台（5 步）

### 4.1 确认实例

控制台 → **云服务器 ECS** → **实例** → 点进实例，确认：

- 状态：运行中
- 公网 IP：记下来，例如 `47.100.1.2`
- 系统：`Alibaba Cloud Linux 3`
- 规格：4 核 8G

### 4.2 配置安全组

实例详情 → **安全组** → 点安全组 ID → **配置规则** → **入方向** → **手动添加**：

| 端口 | 授权对象 | 用途 |
|---|---|---|
| `22/22` | 你的家庭/公司公网 IP（推荐），或 `0.0.0.0/0` | SSH |
| `80/80` | `0.0.0.0/0` | 网站 |

不要添加 `3306`、`8000`。

### 4.3 设置/重置 root 密码

实例详情 → **重置实例密码** → 强密码 → 按提示重启生效。

### 4.4 创建快照（强烈建议）

实例详情 → **云盘** → 系统盘 → **创建快照**，命名“部署前”。操作失误可回滚。

### 4.5 记录

```text
公网 IP：47.100.1.2
root 密码：________________
系统：Alibaba Cloud Linux 3
```

---

## 5. 第二阶段：登录服务器，安装 Docker

### 5.1 SSH 登录

Windows 打开 PowerShell：

```powershell
ssh root@47.100.1.2
```

第一次会问 `Are you sure you want to continue connecting (yes/no/[fingerprint])?`，输入 `yes` 回车；输入 root 密码（屏幕不显示字符，正常）。

看到 `[root@... ~]#` 即成功。复制命令后在 PowerShell 里右键或 `Ctrl+V` 粘贴。

> 连不上：查安全组 22、实例状态、密码；公司网络可能封 22，换手机热点试。

### 5.2 基础设置

```bash
cat /etc/os-release
timedatectl set-timezone Asia/Shanghai
date
dnf install -y git curl nano dnf-plugins-core
mkdir -p /opt/mbz/backup
```

期望系统是 `Alibaba Cloud Linux release 3`，时间是北京时间。

### 5.3 安装 Docker CE 和 Compose 插件

阿里云 Alibaba Cloud Linux 3 官方做法：

```bash
dnf config-manager --add-repo=https://mirrors.aliyun.com/docker-ce/linux/centos/docker-ce.repo
dnf install -y --repo alinux3-plus dnf-plugin-releasever-adapter
dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
docker version
docker compose version
```

期望：

- `docker version` 同时显示 Client 和 Server；
- `docker compose version` 显示 `Docker Compose version v2.x`。

> **如果 `dnf-plugin-releasever-adapter` 安装失败**：
>
> ```bash
> dnf config-manager --set-enabled alinux3-plus
> dnf install -y dnf-plugin-releasever-adapter
> ```
>
> 仍然失败时，把 Docker 源里的 `$releasever` 固定为 8（Alinux 3 兼容 CentOS 8）：
>
> ```bash
> sed -i 's/\$releasever/8/g' /etc/yum.repos.d/docker-ce.repo
> dnf clean all
> dnf install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
> ```
>
> 如果提示 `Unable to find a match: docker-ce`，先确认已执行 `dnf config-manager --add-repo=...`。

### 5.4 配置 Docker 镜像加速（国内服务器必做）

1. 浏览器打开阿里云控制台 → **容器镜像服务 ACR** → **管理控制台** → 左侧 **镜像工具** → **镜像加速器**。
2. 复制你的专属加速地址，形如：`https://xxxxxxxx.mirror.aliyuncs.com`。
3. 在服务器执行（把地址换成你的）：

```bash
mkdir -p /etc/docker

cat > /etc/docker/daemon.json <<'EOF'
{
  "registry-mirrors": ["https://jx8ait66.mirror.aliyuncs.com"],
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "50m",
    "max-file": "3"
  }
}
EOF

systemctl daemon-reload
systemctl restart docker
docker info | grep -A3 "Registry Mirrors"
```

期望输出里能看到你的 `mirror.aliyuncs.com` 地址。

> 如果 `/etc/docker/daemon.json` 已存在，不要覆盖其他字段，只补充 `registry-mirrors` 和 `log-opts`。本步骤会同时限制容器日志占用，避免 40G 系统盘被日志写满。

测试镜像拉取：

```bash
docker pull hello-world
docker run --rm hello-world
```

看到 `Hello from Docker!` 即成功。

> 如果拉取超时：检查加速地址是否复制错、是否重启了 Docker、实例能否出公网（安全组出方向默认放行）。仍失败时，可改用阿里云 ACR 的个人版实例拉取，或让仓库管理员提供可用的镜像源。

### 5.5 防火墙

```bash
systemctl is-active firewalld
```

如果输出 `active`：

```bash
firewall-cmd --permanent --add-service=http
firewall-cmd --permanent --add-service=https
firewall-cmd --reload
```

如果 `inactive`，跳过（Docker 自己管理 iptables，安全组为主）。

---

## 6. 第三阶段：获取代码

### 6.1 生成 Gitee 部署公钥

```bash
ssh-keygen -t ed25519 -C "mbz-ecs" -f /root/.ssh/gitee_mbz -N ""
cat /root/.ssh/gitee_mbz.pub
```

复制输出的整行公钥。

Gitee 仓库 → **管理** → **部署公钥管理** → **添加部署公钥**：

- 标题：`mbz-ecs`
- 公钥：粘贴
- 勾选“启用”
- 添加

配置 SSH：

```bash
cat > /root/.ssh/config <<'EOF'
Host gitee.com
  HostName gitee.com
  User git
  IdentityFile /root/.ssh/gitee_mbz
  IdentitiesOnly yes
EOF
chmod 600 /root/.ssh/config
ssh -T git@gitee.com
```

看到 `Hi ... You've successfully authenticated` 即成功（提示不提供 shell 是正常的）。

> 没有仓库管理员权限：让所有人帮你加，或用 6.3 的 ZIP。

### 6.2 克隆并确认部署文件

```bash
git clone git@gitee.com:reki_z_z/mbz_0923.git /opt/mbz/app
cd /opt/mbz/app
git branch --show-current
git log --oneline -2
```

期望分支是 `master`，并且最新提交包含本次部署文件（提交说明为 `chore(deploy)` 或类似即可）。

**确认部署文件存在（缺一不可）：**

```bash
ls -l docker-compose.prod.yml deploy/api.Dockerfile deploy/frontend.Dockerfile deploy/nginx.prod.conf .dockerignore
```

如果提示 `No such file or directory`，说明第 3 章的提交/推送没有完成。回到第 3 章，或改用 6.3 的 ZIP。

### 6.3 没有 Git 权限时的 ZIP 方案

在本地 Windows，完成第 3 章的 `git commit` 后执行：

```powershell
cd "F:\Learning by wolin\pro-dev\mbz-dev-0923"
git archive --format=zip --output=mbz-master.zip HEAD
```

下载安装 WinSCP（免费）→ 新建站点：

- 主机名：`47.100.1.2`
- 用户名：`root`
- 密码：你的 root 密码
- 协议：SFTP

连接后，把 `mbz-master.zip` 拖到服务器右侧的 `/opt/mbz/`，然后在服务器执行：

```bash
cd /opt/mbz
unzip -q mbz-master.zip -d app
cd /opt/mbz/app
ls docker-compose.prod.yml deploy/api.Dockerfile deploy/frontend.Dockerfile deploy/nginx.prod.conf .dockerignore
```

> ZIP 只包含已提交的文件；`.env` 不在其中，后面单独创建。以后更新需要重新打包上传。

---

## 7. 第四阶段：写生产配置 `.env`

### 7.1 生成密码和密钥

在服务器执行：

```bash
openssl rand -hex 32
<粘贴 openssl rand -hex 32 的输出>

openssl rand -hex 12
<粘贴 openssl rand -hex 12 的输出>
```

- 第一个 64 位字符串用于 `JWT_SECRET_KEY`。
- 第二个 24 位字符串可拼成 MySQL 密码，例如：

```text
MbzRoot_2026_<粘贴hex>!

MbzApp_2026_<另一次hex>!
```

**密码只使用大小写字母、数字、下划线、`!`**，不要用 `$`、`#`（Compose 会当作变量/注释），不要用 `@ : / ? %`（数据库 URL 需要转义）。

> **不要把真实密码、JWT、API Key 写回本手册，也不要提交到 Git。** 真实值只放在服务器 `/opt/mbz/app/.env` 和 `/opt/mbz/webhook/webhook.env`；本手册和提交历史里只保留占位符。如果曾经写入过真实值，必须立即轮换对应密钥，并考虑清理 Git 历史。

### 7.2 创建 `.env`

```bash
cd /opt/mbz/app

cat > .env <<'EOF'
# ===== Docker Compose / MySQL 首次初始化（必须与下面的应用配置一致） =====
MYSQL_ROOT_PASSWORD=CHANGE_ME_ROOT_PASSWORD
MYSQL_APP_PASSWORD=CHANGE_ME_APP_PASSWORD

# ===== 基础 =====
APP_NAME=mabangzhi-ai-platform
APP_ENV=prod
APP_VERSION=0.1.0
APP_DEBUG=false
APP_HOST=127.0.0.1
APP_PORT=8000
API_PREFIX=/api/v1
APP_TIMEZONE=Asia/Shanghai

# 注意：DATABASE_URL 不写在这里。
# docker-compose.prod.yml 会用 MYSQL_APP_PASSWORD 自动拼成：
# mysql+asyncmy://mbz_app:<密码>@mysql:3306/mbz?charset=utf8mb4

# ===== 大模型 =====
LLM_API_KEY=CHANGE_ME_LLM_KEY
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-flash
LLM_TEMPERATURE=0.7
LLM_TIMEOUT=60
LLM_MAX_RETRIES=2
LLM_MAX_TOKENS=8192

# ===== Redis / 缓存（生产 compose 固定启用 Redis） =====
# 平台 token 只保存在服务端缓存。启用 Redis 后，API 重建不会让所有用户
# 在课程与练习页看到「平台登录状态已失效」；关闭时只能重新登录老师平台。
REDIS_ENABLED=true
REDIS_URL=redis://redis:6379/0
REDIS_KEY_PREFIX=mbz
REDIS_CONNECT_TIMEOUT=2
REDIS_SOCKET_TIMEOUT=2
CACHE_BACKEND=redis
CACHE_DEFAULT_TTL=300
CACHE_MAX_ENTRIES=10000
MEMORY_BACKEND=memory
MEMORY_MAX_MESSAGES=50
MEMORY_TTL=1800
MEMORY_MAX_SESSIONS=10000

# ===== 认证 =====
JWT_SECRET_KEY=CHANGE_ME_JWT_SECRET
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
CORS_ALLOWED_ORIGINS=["http://47.100.1.2"]

# ===== 日志 / HTTP =====
LOG_LEVEL=INFO
LOG_FORMAT=text
HTTP_TIMEOUT=10
HTTP_MAX_RETRIES=2

# ===== 向量库（智能助教知识库） =====
MILVUS_URI=./data/vector.db
MILVUS_TOKEN=
MILVUS_TIMEOUT=10
# 服务器 Milvus root 密码（首次启动必填；用 openssl rand -hex 24 生成后替换）
MILVUS_ROOT_PASSWORD=CHANGE_ME_MILVUS_ROOT_PASSWORD

# ===== 管理后台独立入口（主站“管理后台”按钮的目标） =====
MBZ_ADMIN_URL=http://47.100.1.2:5180/

# ===== 外部平台（完整功能/平台账号登录） =====
PLATFORM_API_BASE_URL=https://www.mbz-edu.cn
PLATFORM_USE_SYSTEM_PROXY=false
# 平台账号是主身份；true 才允许平台登录失败时回退本地 admin（应急）
LOCAL_LOGIN_ENABLED=true
# 需要后台权限的平台手机号，逗号分隔；不用平台管理员可留空
PLATFORM_ADMIN_MOBILES=
PLATFORM_TOKEN_TTL_SECONDS=604800
COURSE_API_BASE_URL=
COURSE_API_TIMEOUT=10

# ===== 助教 / 后台知识库 =====
TA_DOCS_ROOT=docs
ADMIN_DOCS_ROOT=docs
TA_KB_ADMIN_ROLES=admin,super_admin,kb_admin
TA_KB_ENDPOINTS_ENABLED=true
SALES_FAQ_PATH=contexts/sales_assistant/data/faq.md
TA_MIN_SEMANTIC_SIM=0.45

# ===== Embedding / Rerank（智能助教知识库） =====
EMBEDDING_API_KEY=CHANGE_ME_EMBEDDING_KEY
EMBEDDING_BASE_URL=https://maas.qianwenaiapi.com/compatible-mode/v1
EMBEDDING_MODEL=text-embedding-v4
EMBEDDING_DIM=1024
EMBEDDING_TIMEOUT=30
RERANK_API_KEY=
RERANK_BASE_URL=
RERANK_MODEL=
RERANK_TIMEOUT=15

# ===== 匿名客服 =====
ANONYMOUS_SALES_ENABLED=true
ANONYMOUS_RATE_LIMIT=60
EOF
```

### 7.3 替换占位符

```bash
nano /opt/mbz/app/.env
```

在 nano 里按 `Ctrl+W` 搜索并替换：

- `CHANGE_ME_ROOT_PASSWORD` → 7.1 生成的 MySQL root 密码
- `CHANGE_ME_APP_PASSWORD` → 7.1 生成的 MySQL 应用账号密码
- `CHANGE_ME_JWT_SECRET` → 7.1 生成的 64 位 JWT 密钥
- `CHANGE_ME_MILVUS_ROOT_PASSWORD` → `openssl rand -hex 24` 生成的 Milvus root 密码
- `CHANGE_ME_LLM_KEY` → 大模型 Key（暂时没有就改成空：`LLM_API_KEY=`）
- `47.100.1.2` → 你的公网 IP

`Ctrl+O` 保存，回车确认；`Ctrl+X` 退出。

检查：

```bash
grep -n "CHANGE_ME" /opt/mbz/app/.env || echo "没有未替换的占位符"
chmod 600 /opt/mbz/app/.env
ls -l /opt/mbz/app/.env
```

期望输出“没有未替换的占位符”，权限为 `-rw------- root root`。

> `CORS_ALLOWED_ORIGINS` 的方括号和引号要保留：`["http://你的IP"]`。不要写成裸 URL。
>
> `PLATFORM_API_BASE_URL` 填 `https://www.mbz-edu.cn` 后，登录会走老师平台校验。为了保留本地 `admin` 应急入口，模板里把 `LOCAL_LOGIN_ENABLED=true`；平台管理员需要把手机号填到 `PLATFORM_ADMIN_MOBILES`。如果只做本地演示，也可以把平台地址留空，本地 admin 可登录，但课程/视频等平台功能不可用。

### 7.4 校验 Compose 配置

```bash
cd /opt/mbz/app
docker compose -f docker-compose.prod.yml config -q
```

没有输出、退出码为 0 即通过。`config -q` 不会把 `.env` 里的密钥打印出来。

> 如果报 `MYSQL_ROOT_PASSWORD` / `MYSQL_APP_PASSWORD` 未设置：检查 `.env` 里有没有这两个变量。

### 7.5 重要：MySQL 密码只在首次启动时生效

`MYSQL_ROOT_PASSWORD`、`MYSQL_APP_PASSWORD` 只在 **第一次初始化 MySQL 数据卷** 时创建账号。之后修改 `.env` 里的密码：

- 不会自动修改 MySQL 里的用户密码；
- API 会用新密码连接，导致 `Access denied`。

所以：**第一次 `docker compose up` 前就把密码确定好，之后不要再改。** 如果必须改，进 MySQL 用 `ALTER USER` 同步修改两边密码。

---

## 8. 第五阶段：构建并启动

### 8.1 设置 `dc` 快捷命令

```bash
echo "alias dc='docker compose -f /opt/mbz/app/docker-compose.prod.yml'" >> /root/.bashrc
source /root/.bashrc
```

以后用 `dc` 代替长命令。如果别名不生效，直接写完整的 `docker compose -f /opt/mbz/app/docker-compose.prod.yml ...`。

### 8.2 构建镜像

```bash
cd /opt/mbz/app
dc build
```

首次构建需要拉取 `python:3.11-slim`、`node:20-alpine`、`nginx:1.27-alpine` 并安装依赖（启动 MySQL 时再拉取 `mysql:8.0`），约 3～10 分钟。

构建成功后检查：

```bash
docker images | grep -E "mbz|mysql|nginx|python|node"
```

> 如果构建卡在拉取镜像：回到 5.4 检查镜像加速。
>
> 如果构建 API 时报 `Failed building wheel for asyncmy`：确认使用的是 `deploy/api.Dockerfile`，里面必须是 `python:3.11-slim`；不要改成 3.12。

### 8.3 先启动 MySQL

```bash
dc up -d mysql
dc ps
docker inspect --format '{{.State.Health.Status}}' mbz-mysql
```

期望：

- `mbz-mysql` 状态为 `healthy`；
- 最后一条输出 `healthy`。

如果一直 `starting` 或 `unhealthy`，看日志：

```bash
dc logs --tail=100 mysql
```

### 8.4 执行数据库迁移

```bash
dc run --rm api python -m shared.infrastructure.db.init_db
```

期望：

```text
数据库已迁移到最新版本；未创建业务种子数据。
```

检查表：

```bash
dc exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" mbz -e "SHOW TABLES;"'
```

期望 12 张表：`alembic_version` + 11 张业务表。

### 8.5 创建管理员

```bash
dc run --rm -it api python -m scripts.seed_rbac --username admin
```

按提示输入管理员密码（至少 12 位，输入时不显示）。这个密码不是 MySQL 密码，是登录后台用的密码。

密码：12个8

> 如果提示 `the input device is not a TTY`：确认你是在 SSH 交互终端里执行，并带上 `-it`。

检查：

```bash
dc exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" mbz -e "SELECT username,status FROM sys_user;"'
```

期望看到 `admin`、`active`。

### 8.6 启动其余服务

```bash
dc up -d
dc ps
```

期望三个容器都运行，`mbz-mysql`、`mbz-api` 为 `healthy`，`mbz-web` 为 `Up`。

如果 API 起不来：

```bash
dc logs --tail=100 api
```

常见原因：JWT 不符合生产要求、MySQL 密码不一致、`.env` 格式问题。

### 8.7 本机健康检查

```bash
curl -s http://127.0.0.1/api/v1/health
curl -s http://127.0.0.1/api/v1/health/ready
```

期望：

```json
{"status":"ok","app":"mabangzhi-ai-platform","version":"0.1.0","env":"prod"}
{"status":"ready","checks":{"db":"ok","redis":"ok"}}
```

### 8.8 首次启用智能助教知识库

> 已按 [Milvus 服务器部署与后台公网发布](Milvus服务器部署与后台公网发布.md) 切换到服务器 Milvus 的项目，请以该文档为准；首次灌库需要加 `--force`，管理后台入口在 5180 端口。下面保留 Milvus Lite 的历史步骤。

生产 API 镜像已安装 `requirements-vector.txt`，`docker-compose.prod.yml` 会把
`/app/data` 挂到 `api_data` 卷，Milvus Lite 向量数据不会随 API 容器重建丢失。

首次使用前，确认 `/opt/mbz/app/.env` 至少有：

```dotenv
TA_DOCS_ROOT=docs
MILVUS_URI=./data/vector.db
EMBEDDING_API_KEY=你的 Embedding Key
EMBEDDING_BASE_URL=https://maas.qianwenaiapi.com/compatible-mode/v1
EMBEDDING_MODEL=text-embedding-v4
EMBEDDING_DIM=1024
LLM_API_KEY=你的大模型 Key
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-flash
```

改过 `.env` 后先让 API 读取新配置：

```bash
dc up -d --force-recreate api
```

然后一次性把 `docs/知识库` 下的 Markdown 灌入向量库（会产生 Embedding 调用费用）：

```bash
dc exec -T api python -m scripts.build_teaching_kb
```

可选先只处理一篇确认链路：

```bash
dc exec -T api python -m scripts.build_teaching_kb --limit 1
```

执行后检查元数据：

```bash
dc exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" mbz -e "SELECT status, COUNT(*) AS documents, SUM(chunk_count) AS chunks FROM knowledge_document GROUP BY status;"'
```

知识库文档元数据保存在 MySQL 的 `knowledge_document`，向量保存在 `api_data` 卷。
重建 API 容器不会丢；只有 `docker compose down -v` 或删除该卷才会丢，丢失后重新执行
`scripts.build_teaching_kb` 即可继续使用智能助教。

---

## 9. 第六阶段：正式验收

| # | 检查项 | 命令/操作 | 期望 |
|---|---|---|---|
| 1 | Docker 开机自启 | `systemctl is-enabled docker` | `enabled` |
| 2 | 三个容器运行 | `dc ps` | mysql/api healthy，web Up |
| 3 | 健康检查 | `curl -s http://127.0.0.1/api/v1/health` | `"status":"ok"` |
| 4 | 就绪检查 | `curl -s http://127.0.0.1/api/v1/health/ready` | `"status":"ready"`，`"db":"ok"` |
| 5 | 表齐全 | 8.4 的 `SHOW TABLES` 命令 | 12 张表 |
| 6 | 管理员存在 | `SELECT username,status FROM sys_user;` | `admin active` |
| 7 | 登录接口 | 见下方 curl | 返回 `access_token` |
| 8 | 前端首页 | 电脑浏览器打开 `http://47.100.1.2/` | “平台概览”，后端状态“正常” |
| 9 | API 走 Nginx | 浏览器打开 `http://47.100.1.2/api/v1/health` | 返回 JSON |
| 10 | 8000 不对公网开放 | 电脑 PowerShell：`Test-NetConnection 47.100.1.2 -Port 8000` | `TcpTestSucceeded : False` |
| 11 | 3306 不对公网开放 | 电脑 PowerShell：`Test-NetConnection 47.100.1.2 -Port 3306` | `TcpTestSucceeded : False` |
| 12 | 重启后自动恢复（可选） | `reboot`，1 分钟后再连 | 三个容器都恢复 |

登录接口测试：

```bash
curl -s -X POST http://127.0.0.1/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"你的管理员密码"}'
```

期望包含 `access_token`。

> 生产环境 `/api/v1/docs` 是关闭的（`APP_ENV=prod`），打不开不是故障。
>
> **不要在服务器上访问公网 IP 来测试**：阿里云公网 IP 是 NAT 映射，服务器自己访问可能超时。请从你自己的电脑浏览器访问。

重启验收：

```bash
reboot
```

SSH 断开后等 30～60 秒重连：

```bash
ssh root@47.100.1.2
dc ps
```

期望三个容器自动恢复。

---

## 10. 第七阶段：日志、备份与恢复

### 10.1 日志

```bash
dc ps
dc logs --tail=100 api
dc logs -f --tail=200 api
dc logs --tail=100 web
dc logs --tail=100 mysql
```

查看容器资源：

```bash
docker stats --no-stream
```

### 10.2 数据库备份脚本

```bash
cat > /opt/mbz/backup/backup.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR=/opt/mbz/backup
STAMP=$(date +%F_%H%M)
TMP_FILE="$BACKUP_DIR/.mbz_$STAMP.sql.gz.tmp"
umask 077

cd /opt/mbz/app

docker compose -f docker-compose.prod.yml exec -T mysql sh -c \
  'exec mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction --quick --routines --triggers --default-character-set=utf8mb4 mbz' \
  | gzip -9 > "$TMP_FILE"

mv "$TMP_FILE" "$BACKUP_DIR/mbz_$STAMP.sql.gz"
find "$BACKUP_DIR" -type f -name 'mbz_*.sql.gz' -mtime +14 -delete
echo "$(date '+%F %T') backup ok: mbz_$STAMP.sql.gz"
EOF

chmod 700 /opt/mbz/backup/backup.sh
/opt/mbz/backup/backup.sh
ls -lh /opt/mbz/backup/
```

期望生成 `mbz_日期.sql.gz`。

设置每天凌晨 3 点自动备份：

```bash
dnf install -y cronie
systemctl enable --now crond

(crontab -l 2>/dev/null; echo "0 3 * * * /opt/mbz/backup/backup.sh >> /opt/mbz/backup/backup.log 2>&1") | crontab -
crontab -l
```

### 10.3 恢复演练（先在测试库做）

```bash
DC="docker compose -f /opt/mbz/app/docker-compose.prod.yml"

# 建测试库
$DC exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "CREATE DATABASE mbz_restore CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;"'

# 导入最新备份（替换文件名）
gunzip -c /opt/mbz/backup/mbz_2026-12-14_0300.sql.gz | \
  $DC exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" mbz_restore'

# 检查
$DC exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" mbz_restore -e "SHOW TABLES;"'

# 删除测试库
$DC exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "DROP DATABASE mbz_restore;"'
```

### 10.4 真正恢复生产库（会覆盖现有数据）

```bash
DC="docker compose -f /opt/mbz/app/docker-compose.prod.yml"

$DC stop api
gunzip -c /opt/mbz/backup/你的备份.sql.gz | \
  $DC exec -T mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD" mbz'
$DC start api
curl -s http://127.0.0.1/api/v1/health/ready
```

---

## 11. 第八阶段：更新与回滚

### 11.1 更新脚本

```bash
cat > /opt/mbz/update.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

cd /opt/mbz/app

echo "[1/7] 备份数据库"
/opt/mbz/backup/backup.sh

echo "[2/7] 拉取代码"
git pull --ff-only

echo "[3/7] 构建镜像"
docker compose -f docker-compose.prod.yml build

echo "[4/7] 执行数据库迁移"
docker compose -f docker-compose.prod.yml run --rm api python -m shared.infrastructure.db.init_db

echo "[5/7] 启动/重建容器"
docker compose -f docker-compose.prod.yml up -d

echo "[6/7] 检查状态"
docker compose -f docker-compose.prod.yml ps
curl -fsS http://127.0.0.1/api/v1/health/ready

echo "[7/7] 清理旧镜像"
docker image prune -f
echo "更新完成"
EOF

chmod 700 /opt/mbz/update.sh
/opt/mbz/update.sh
```

更新前确认仓库干净：

```bash
cd /opt/mbz/app
git status --short
```

除了 `.env`（Git 忽略）外不应有其他修改。

### 11.2 修改 `.env` 后生效

`docker compose restart` 不会重新读取 `.env`，要重建容器：

```bash
cd /opt/mbz/app
dc up -d --force-recreate api
```

改 Nginx 配置（`deploy/nginx.prod.conf`）后必须重新构建 web 镜像：

```bash
dc build web
dc up -d web
```

### 11.3 回滚应用

```bash
cd /opt/mbz/app
git log --oneline -10
git checkout <之前正常的提交号>

dc build
dc run --rm api python -m shared.infrastructure.db.init_db
dc up -d
curl -s http://127.0.0.1/api/v1/health/ready
```

回到最新 master：

```bash
cd /opt/mbz/app
git checkout master
git pull --ff-only
dc build
dc up -d
```

> 回滚代码不会自动回滚数据库。新版本如果执行了不兼容迁移，要同时用 10.4 恢复备份。**每次更新前先备份。**

### 11.4 常用进入容器命令

```bash
# 进入 API 容器
dc exec api sh

# 进入 MySQL
dc exec mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD"'

# 看 MySQL 版本
dc exec mysql mysqld --version

# 重启单个服务
dc restart api
```

---

## 12. 以后绑定域名并开启 HTTPS

> 阿里云中国大陆节点：域名必须完成 **ICP 备案**，否则 80/443 会被拦截。没有备案就先继续用 IP。

### 12.1 DNS 与证书

- 云解析 DNS 添加 A 记录，指向 ECS 公网 IP。
- 阿里云 **数字证书管理服务（SSL 证书）** 申请免费证书，下载 **Nginx 格式**：
  - `fullchain.pem`
  - `privkey.pem`

上传到服务器：

```bash
mkdir -p /opt/mbz/app/certs
# 用 WinSCP 上传到 /opt/mbz/app/certs/
chmod 600 /opt/mbz/app/certs/*
```

### 12.2 准备 HTTPS 的 Nginx 配置

复制 `deploy/nginx.prod.conf` 为 `deploy/nginx.ssl.conf`，做下面两处修改：

1. 增加 80 端口跳转：

```nginx
server {
    listen 80;
    server_name www.example.com;
    return 301 https://$host$request_uri;
}
```

2. 原来的 server 改为：

```nginx
server {
    listen 443 ssl;
    server_name www.example.com;

    ssl_certificate     /etc/nginx/ssl/fullchain.pem;
    ssl_certificate_key /etc/nginx/ssl/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    resolver 127.0.0.11 valid=10s ipv6=off;
    set $mbz_api http://api:8000;

    # 其余 root、location、proxy 配置与 nginx.prod.conf 一致
}
```

### 12.3 用 Compose 覆盖文件挂载证书

新建 `/opt/mbz/app/docker-compose.ssl.yml`：

```yaml
services:
  web:
    ports: !override
      - "80:80"
      - "443:443"
    volumes:
      - ./deploy/nginx.ssl.conf:/etc/nginx/conf.d/default.conf:ro
      - ./certs:/etc/nginx/ssl:ro
```

启动：

```bash
cd /opt/mbz/app
docker compose -f docker-compose.prod.yml -f docker-compose.ssl.yml up -d
docker compose -f docker-compose.prod.yml -f docker-compose.ssl.yml ps
```

> 如果 Compose 版本不支持 `!override`，直接把 `docker-compose.prod.yml` 的 `web.ports` 改为 `80:80` 和 `443:443`，并加上两个 `volumes` 挂载。

更新 `.env`：

```text
CORS_ALLOWED_ORIGINS=["https://www.example.com"]
```

然后：

```bash
dc up -d --force-recreate api
```

安全组增加 443/443。浏览器打开 `https://www.example.com/` 验证证书和页面。

> 以后更新如果使用 `docker-compose.ssl.yml`，记得每次命令都带上两个 `-f`，或把别名改成包含两个文件。

---

## 13. 故障排查

### 13.1 Docker 安装相关

**`docker: command not found`**：Docker 没装成功，重新执行 5.3。

**`docker compose: command not found`**：

```bash
dnf install -y docker-compose-plugin
```

**`Is docker daemon running?`**：

```bash
systemctl status docker --no-pager
systemctl start docker
```

**`Unable to find a match: docker-ce`**：按 5.3 的 `sed` 方案把 `$releasever` 固定为 8。

### 13.2 拉取镜像超时

- 确认 `/etc/docker/daemon.json` 里有你的阿里云加速地址；
- `systemctl restart docker` 后再试；
- `docker info | grep -A3 "Registry Mirrors"` 确认生效；
- `docker pull hello-world` 单独验证；
- 如果仅某个镜像失败，重试一次；仍失败则用阿里云 ACR 个人版实例或更换镜像源。

### 13.3 构建 API 失败：`Failed building wheel for asyncmy`

说明用了 Python 3.12 基础镜像。确认 `deploy/api.Dockerfile` 的 `FROM` 行：

```dockerfile
FROM python:3.11-slim
```

不要改成 3.12。改完重新 `dc build`。

### 13.4 MySQL 一直不 healthy

```bash
dc ps
dc logs --tail=100 mysql
```

常见原因：

- `.env` 里 `MYSQL_ROOT_PASSWORD` / `MYSQL_APP_PASSWORD` 为空或包含 `$`、`#`；
- 之前用旧密码初始化过数据卷。MySQL 不会因为 `.env` 改了密码而改已有用户；
- 磁盘满：`df -h`。

**如果之前失败过、现在只是测试环境且数据可丢**，可以重建数据卷：

```bash
cd /opt/mbz/app
dc down
docker volume rm mbz_mysql_data
dc up -d mysql
```

> `docker volume rm` 会删除数据库数据。有真实数据时禁止这样做，应先备份或用 SQL 改密码。

### 13.5 API 一直不 healthy / 启动失败

```bash
dc ps
dc logs --tail=100 api
```

常见日志与处理：

- `Production requires a strong JWT_SECRET_KEY`：JWT 没替换或太短，重新 `openssl rand -hex 32`。
- `Access denied for user 'mbz_app'`：`.env` 的密码和 MySQL 卷里不一致（参考 7.5）。
- `CORS_ALLOWED_ORIGINS` 解析失败：确认是 `["http://IP"]` 这种 JSON 格式。
- 数据库没起来：先确保 `dc ps` 里 mysql 是 healthy。

### 13.6 浏览器 502 Bad Gateway

Nginx 连不上 API：

```bash
dc ps
dc logs --tail=100 api
dc exec web wget -qO- http://api:8000/api/v1/health
```

如果 `dc ps` 里 api 不是 healthy，先看 api 日志；如果容器内 `wget` 正常但浏览器 502，尝试：

```bash
dc restart web
```

`deploy/nginx.prod.conf` 已使用 Docker 内置 DNS `127.0.0.11`，API 重建后通常 10 秒内自动恢复。

### 13.7 80 端口被占用

```bash
ss -lntp | grep :80
```

可能是宿主机之前装过 Nginx：

```bash
systemctl disable --now nginx
```

再 `dc up -d`。

### 13.8 前端页面空白 / 构建报 `Could not resolve "./request"`

- **服务器从 Gitee 干净克隆不会出现这个问题**；如果本地工作区缺少 `frontend/src/api/request.js`，本地 `docker build` 会报这个错。请以服务器构建为准，不要用本地目录直接构建。
- 服务器上如果出现，确认 clone 的是完整 master，且 `frontend/src/api/request.js` 存在：

```bash
ls -l /opt/mbz/app/frontend/src/api/request.js
```

- 页面空白时在浏览器按 `F12` 看 Console/Network；确认 `web` 容器里 `/usr/share/nginx/html/index.html` 存在：

```bash
dc exec web ls -l /usr/share/nginx/html/index.html
```

### 13.9 登录接口参数错误

用文件传 JSON 避免命令行引号问题：

```bash
cat > /tmp/login.json <<'EOF'
{"username":"admin","password":"你的管理员密码"}
EOF
curl -s -X POST http://127.0.0.1/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  --data-binary @/tmp/login.json
rm -f /tmp/login.json
```

### 13.10 磁盘满

```bash
df -h
docker system df
```

清理未使用的镜像/构建缓存：

```bash
docker image prune -f
docker builder prune -f
```

清理 14 天前备份（脚本已自动做）：

```bash
find /opt/mbz/backup -name 'mbz_*.sql.gz' -mtime +14 -delete
```

不要执行 `docker system prune --volumes`，除非你确认要删除数据库卷。

### 13.11 容器时间不对

```bash
dc exec api date
dc exec mysql date
```

镜像和 Compose 已设置 `TZ=Asia/Shanghai`；应用数据库时间按 UTC 存储。若主机时区不对：

```bash
timedatectl set-timezone Asia/Shanghai
```

### 13.12 MySQL 认证插件报错

本手册使用 MySQL 8.0，并在 Compose 里指定了 `--default-authentication-plugin=mysql_native_password`，正常不会出现 `cryptography is required`。如果你自行改成了 MySQL 8.4，该插件可能被禁用，需要改用默认认证并给 API 镜像补装 `cryptography`；**本次不要自行升级 MySQL 大版本**。

### 13.13 `dc` 命令找不到

别名只在当前 shell 生效。重新加载：

```bash
source /root/.bashrc
```

或直接用完整命令：

```bash
docker compose -f /opt/mbz/app/docker-compose.prod.yml ps
```

---

## 14. 安全加固清单（有真实用户前完成）

- [ ] 安全组只开 22、80、443；22 只对自己的 IP 开放。
- [ ] 8000、3306 没有对公网开放（第 9 章第 10、11 条验证）。
- [ ] `.env` 权限 `600 root:root`，未提交 Git（`.dockerignore` 已排除）。
- [ ] `APP_ENV=prod`、`APP_DEBUG=false`、`DATABASE_ECHO=false`。
- [ ] `JWT_SECRET_KEY` 是随机 64 位，未在聊天/文档中出现。
- [ ] MySQL root 和应用账号密码不同，且都是强密码。
- [ ] 已绑定域名并开启 HTTPS（有真实用户前）。
- [ ] 每天自动备份，且做过一次恢复演练。
- [ ] Docker 日志已限制大小（`daemon.json` 的 `log-opts`）。
- [ ] 不把 `.env`、备份、证书放进镜像或网站目录。
- [ ] 定期更新系统和镜像，更新前先备份、先打快照。
- [ ] 只有 root 能操作 Docker（docker 组等同于 root 权限）。
- [ ] 如果启用 Gitee WebHook 自动部署：master 已开分支保护，只有合并后的提交才能触发部署；9000 端口未对公网开放，WebHook secret 未泄露。

### 依赖风险提醒

`requirements.txt` 固定的 `asyncmy==0.2.9` 存在公开漏洞通告（CVE-2025-65896 / GHSA-qhqw-rrw9-25rm，涉及构造字典 key 的 SQL 注入场景）。当前上线不阻塞，但请组长安排评估升级到已修复版本，并回归测试 MySQL 读写、迁移与登录；不要在上线当天临时升级依赖。

---

## 15. Gitee WebHook 自动部署（个人仓库可用）

> **先说明一个限制**：Gitee Go 的“主机组 / 主机管理”是 **Gitee 企业版**功能。个人仓库的“流水线”页面没有主机管理，使用 `shell@agent` + `hostGroupID` 会失败。
> 个人仓库请使用本章的 **Gitee WebHook** 方案；它不需要 Gitee 企业版、不需要给 Gitee 开放 22 端口，也不会消耗 Gitee Go 构建分钟。
>
> 目标：向 `master` 推送代码后，Gitee 发送 WebHook，服务器自动执行：**备份数据库 → git pull → 构建镜像 → 数据库迁移 → 启动容器 → 健康检查**。
>
> 前提：第 9 章手工部署已经验收通过；服务器代码是 `git clone` 的仓库（不是 ZIP）；你有 Gitee 仓库管理员权限。

### 15.1 方案说明

流程：

```text
Gitee 仓库 push master / 合并 PR 到 master
   → Gitee WebHook
   → POST http://公网IP/hooks/gitee
   → mbz-web 容器里的 Nginx
   → 宿主机 mbz-webhook 服务（127.0.0.1:9000，systemd）
   → 校验 X-Gitee-Token（签名/密码）+ 仓库 + 分支
   → 后台执行 deploy/webhook-deploy.sh
   → git pull → deploy/ci-deploy.sh（备份/build/迁移/up/健康检查）
```

涉及的文件（都在仓库里）：

| 文件 | 作用 |
|---|---|
| `deploy/gitee_webhook.py` | WebHook 接收器，校验签名并异步触发部署 |
| `deploy/webhook-deploy.sh` | 加锁、`git pull`，然后调用 `ci-deploy.sh` |
| `deploy/ci-deploy.sh` | 备份、构建、迁移、启动、健康检查 |
| `deploy/mbz-webhook.service` | WebHook 接收器的 systemd 单元 |
| `deploy/webhook.env.example` | WebHook 配置模板（secret 不提交真实值） |
| `docker-compose.prod.yml` | 给 web 服务增加 `host.docker.internal` |
| `deploy/nginx.prod.conf` | 增加 `/hooks/gitee` 反向代理 |

它不做：

- 不跑 pytest（当前 master 测试基线未作为上线门禁，见 15.8）；
- 不自动回滚代码或数据库；
- 不管理域名、证书、安全组；
- 不替代备份和恢复演练。

### 15.2 把 WebHook 文件提交到 master

在本地 Windows 提交（不要 `git add .`）：

```powershell
cd "F:\Learning by wolin\pro-dev\mbz-dev-0923"

# 如果仓库里还有 .workflow/MasterPipeline.yml，用下面命令把删除/移动提交进去；没有就跳过这一行
git add -u .workflow
git add .dockerignore deploy/gitee_webhook.py deploy/webhook-deploy.sh deploy/mbz-webhook.service deploy/webhook.env.example deploy/optional/gitee-go-enterprise.MasterPipeline.yml docker-compose.prod.yml deploy/nginx.prod.conf "docs/部署指南-阿里云ECS-4核8G.md"

git commit -m "feat(deploy): add Gitee WebHook auto deploy"
git push origin master
```

> 原来的 `.workflow/MasterPipeline.yml` 已移动到 `deploy/optional/gitee-go-enterprise.MasterPipeline.yml`，只作为 Gitee 企业版参考保留。
> 请到 Gitee Go 流水线页面把之前创建的“码帮智 master 自动部署”流水线 **停用或删除**，避免它继续显示失败。

### 15.3 服务器：创建 WebHook 配置

把 `<WEBHOOK_SECRET>` 换成你自己生成的随机串，**不要发到聊天里**：

```bash
openssl rand -hex 32
```

然后执行：

```bash
mkdir -p /opt/mbz/webhook

cat > /opt/mbz/webhook/webhook.env <<'EOF'
GITEE_WEBHOOK_SECRET=<WEBHOOK_SECRET>
GITEE_REPO_FULL_NAME=reki_z_z/mbz_0923
WEBHOOK_PORT=9000
WEBHOOK_DEPLOY_SCRIPT=/opt/mbz/app/deploy/webhook-deploy.sh
WEBHOOK_LOG_FILE=/opt/mbz/backup/webhook.log
EOF

nano /opt/mbz/webhook/webhook.env
chmod 600 /opt/mbz/webhook/webhook.env
```

把 `<WEBHOOK_SECRET>` 替换成 `openssl rand -hex 32` 的输出（64 位十六进制）。

### 15.4 服务器：安装 systemd 服务

```bash
cp /opt/mbz/app/deploy/mbz-webhook.service /etc/systemd/system/mbz-webhook.service
systemctl daemon-reload
systemctl enable --now mbz-webhook
systemctl status mbz-webhook --no-pager
```

检查监听端口：

```bash
ss -lntp | grep 9000
```

期望看到 `python3` 监听 `0.0.0.0:9000` 或 `*:9000`。**9000 不要加到阿里云安全组**，只通过 Nginx 访问。

如果启动失败：

```bash
journalctl -u mbz-webhook -n 80 --no-pager
```

### 15.5 服务器：让 Nginx 增加 `/hooks/gitee`

这次修改了 `deploy/nginx.prod.conf` 和 `docker-compose.prod.yml`，需要重新构建 web 镜像：

```bash
cd /opt/mbz/app
dc build web
dc up -d web
```

> `docker-compose.prod.yml` 给 web 增加了 `host.docker.internal:host-gateway`，这样 Nginx 容器才能访问宿主机上的 9000 端口。

验证路由（没有带正确 token，应返回 401）：

```bash
curl -i -X POST http://127.0.0.1/hooks/gitee \
  -H 'Content-Type: application/json' \
  -d '{}'
```

期望：

```text
HTTP/1.1 401 Unauthorized
unauthorized
```

如果返回 502：检查 `systemctl status mbz-webhook` 和 `dc logs web`。
如果返回 404：确认 web 镜像已重建，以及 Nginx 配置里有 `/hooks/gitee`。

### 15.6 Gitee：添加 WebHook

1. 浏览器打开仓库 `reki_z_z/mbz_0923` → **管理** → **WebHooks** → **添加 WebHook**。
2. 填写：
   - URL：`http://你的公网IP/hooks/gitee`
   - WebHook 密码 / 签名密钥：填入 15.3 的 `<WEBHOOK_SECRET>`
   - 触发事件：勾选 **Push** 和 **Pull Request**（合并 PR 时 Gitee 可能只发 Pull Request 的 Merge Request Hook，不一定同时有 Push；两个都勾最稳）
   - 保存。
3. 如果界面有“签名密钥”选项，优先用**签名方式**；没有就使用密码方式。接收器两种都支持。

> 合并 PR 时的触发规则（接收器已兼容两种情况）：
>
> - Push：必须是 `refs/heads/master` 才部署；
> - Pull Request：只有 `action=merge/merged` 且目标分支是 `master` 才部署；
> - 新建 PR、更新 PR、关闭 PR、合到其他分支，都只返回 202 ignored，不部署；
> - 同一次合并如果同时收到 Push 和 Pull Request，按 merge commit 在 5 分钟内去重，不会重复部署。
>
> 以后修改了 `deploy/gitee_webhook.py` 或 `/opt/mbz/webhook/webhook.env` 后，必须执行 `systemctl restart mbz-webhook` 才会生效；WebHook 自动部署只会 `git pull` 代码，不会重启这个 systemd 服务。

> Gitee WebHook 是 HTTP（当前没有 HTTPS）。签名方式不会在网络上传输密钥本身；密码方式在 HTTPS 前不建议长期使用。
> 以后绑定域名并配置 HTTPS 后，把 WebHook URL 改成 `https://你的域名/hooks/gitee`。

### 15.7 第一次测试

在**本地 Windows** 推一个空提交（不要在服务器上推，服务器是只读部署公钥）：

```powershell
cd "F:\Learning by wolin\pro-dev\mbz-dev-0923"
git commit --allow-empty -m "chore(ci): trigger deploy"
git push origin master
```

观察三处：

1. Gitee 仓库 → 管理 → WebHooks → 对应 WebHook 的“最近请求/测试”，应看到 `202`；
2. 服务器 WebHook 日志：

```bash
journalctl -u mbz-webhook -n 50 --no-pager
```

3. 服务器部署日志：

```bash
tail -f /opt/mbz/backup/webhook.log
```

期望看到：

```text
收到 Gitee WebHook，开始拉取代码
开始执行 deploy/ci-deploy.sh
[1/5] 备份数据库
[2/5] 构建镜像
[3/5] 执行数据库迁移
[4/5] 启动/重建容器
[5/5] 健康检查
部署成功: xxxxxxx
```

最后复核：

```bash
cd /opt/mbz/app
dc ps
curl -s http://127.0.0.1/api/v1/health/ready
```

> 重要：WebHook 返回 `202 deploy started` 只表示“已接受并开始部署”，不代表部署成功。**部署是否成功要看 `/opt/mbz/backup/webhook.log` 和健康检查**。
>
> 如果你们平时是通过 PR 合并上线，建议再合并一个只改文档的小 PR 验证：`journalctl -u mbz-webhook` 应出现 `accepted pull request merged into master` 或 `accepted push refs/heads/master`，随后 `webhook.log` 出现 `部署成功`。

### 15.8 关于单元测试（暂不作为门禁）

当前“CI 门禁”是：

- 镜像能构建；
- 迁移能执行；
- 容器能启动；
- `/api/v1/health/ready` 返回 `ready`。

**没有**把 `pytest` 放进自动部署，原因是 master 当前测试基线、依赖和覆盖率还没有整理到可作为上线门禁的程度。等组长确认测试全绿后，可以在 `deploy/ci-deploy.sh` 的构建之后、迁移之前增加测试步骤。测试没稳定前不要设成强制门禁，否则会阻塞正常上线。

### 15.9 失败、回滚与常见问题

**WebHook 返回 401**

`webhook.env` 里的 `GITEE_WEBHOOK_SECRET` 与 Gitee WebHook 里填的不一致；改一致后重启：

```bash
systemctl restart mbz-webhook
```

**WebHook 返回 404**

URL 不是 `/hooks/gitee`，或 web 镜像没有重新构建。重新执行 15.5。

**WebHook 返回 502**

宿主机 WebHook 服务没启动或 Nginx 访问不到宿主机 9000：

```bash
systemctl status mbz-webhook --no-pager
journalctl -u mbz-webhook -n 80 --no-pager
ss -lntp | grep 9000
```

**Gitee 显示 202，但服务器没有部署**

检查：

```bash
journalctl -u mbz-webhook -n 80 --no-pager
tail -n 100 /opt/mbz/backup/webhook.log
```

可能原因：

- push 的不是 `master`（接收器会忽略其他分支）；
- 仓库 full_name 不匹配；
- 上一轮部署还没结束（`flock` 锁会跳过本次）；
- `git pull --ff-only` 因服务器仓库有本地改动而失败。

**部署失败**

- 构建失败：旧容器通常还在运行；修代码后重新 push。
- 迁移失败：看 `webhook.log`，按第 10.4 节用部署前备份恢复。
- 健康检查失败：新容器可能已替换旧容器，按下面回滚：

```bash
cd /opt/mbz/app
git log --oneline -10
git checkout <之前正常的提交号>

dc build
dc run --rm api python -m shared.infrastructure.db.init_db
dc up -d
curl -s http://127.0.0.1/api/v1/health/ready
```

回到 master：

```bash
git checkout master
git pull --ff-only
dc build
dc up -d
```

**手工更新与自动部署同时运行**

两者共用一个锁文件 `/var/lock/mbz-deploy.lock` 的约定，但手工 `/opt/mbz/update.sh` 目前没有加锁；不要在自动部署运行时手工执行更新。

### 15.10 安全与限制

- **master 必须开分支保护**：Gitee 仓库 → 管理 → 分支设置 → 保护 `master`，要求 PR/审核。否则任何能 push 的人都能触发生产部署。
- WebHook 接收器只通过 Nginx 的 `/hooks/gitee` 暴露；**安全组不要开放 9000**。
- `webhook.env` 权限 `600`；`.env` 权限 `600`；两个文件都不进 Git。
- 接收器校验：`X-Gitee-Token` 签名/密码、仓库 `full_name`、`refs/heads/master`；`deleted` 的 push 忽略。
- 当前 WebHook URL 是 HTTP。建议尽快按第 12 章上 HTTPS，然后把 WebHook URL 改成 `https://...`。
- 接收器以 root 运行，能执行部署脚本；Gitee 账号建议开二次验证，仓库只给可信成员写权限。
- 没有自动回滚；WebHook 的 202 不代表部署成功，部署结果看 `webhook.log` 和健康检查。
- Gitee 企业版用户可参考 `deploy/optional/gitee-go-enterprise.MasterPipeline.yml`，把它复制回 `.workflow/` 后按企业版主机组流程使用；个人仓库不要启用它。

### 15.11 合并功能分支后的更新检查（重要）

> 2026-12-14 合并 `demo` 代码时，`requirements.txt` 被替换成了一份未锁定的演示依赖列表：缺少 `asyncmy`，还包含 `torch`、`transformers`、`langchain`、`pandas` 等。生产 Docker 构建只读 `requirements.txt`，不读 `pyproject.toml`，直接合并会导致构建巨大/失败，或 API 连不上 MySQL。以后合并功能分支，必须按本节检查。

#### 1. 检查 `requirements.txt`

生产镜像的依赖是 `requirements.txt`。合并后要求它与 `pyproject.toml` 的运行时依赖一致，至少包含：

```text
fastapi==0.115.5
python-multipart==0.0.32
PyMuPDF==1.28.2
uvicorn[standard]==0.32.0
pydantic==2.9.2
pydantic-settings==2.6.1
python-dotenv==1.0.1
sqlalchemy[asyncio]==2.0.36
asyncpg==0.30.0
alembic==1.14.0
redis==5.2.0
httpx==0.27.2
aiosqlite==0.20.0
asyncmy==0.2.9
openai==1.54.4
PyJWT==2.9.0
argon2-cffi==23.1.0
jsonschema==4.23.0
tzdata==2024.2
```

- 不要漏掉 `asyncmy`：Settings 使用 `mysql+asyncmy://`，缺了它 API 启动或连库会失败。
- `torch`、`transformers`、`sentence-transformers`、`langchain`、`pandas`、`tiktoken` 等当前合并代码没有在启动路径使用，不要为了“全装上”放进生产镜像；会让镜像达到数 GB、构建很慢甚至失败。
- 智能助教知识库需要的 `pymilvus/milvus-lite` 在 `requirements-vector.txt`；生产 API 镜像会安装它，`docker-compose.prod.yml` 会给 `/app/data` 挂 `api_data` 持久卷。不要在 `requirements.txt` 里加入 `torch`、`transformers`、`pandas` 等与生产推理无关的包；首次启用按 8.8 灌库。

#### 2. 合并新增环境变量

合并后的 `.env.example` 新增了平台登录和助教知识库配置。**不要用 `.env.example` 覆盖现有 `.env`**，只把新键追加/修改到 `/opt/mbz/app/.env`：

```text
PLATFORM_API_BASE_URL=https://www.mbz-edu.cn
PLATFORM_USE_SYSTEM_PROXY=false
LOCAL_LOGIN_ENABLED=true
PLATFORM_ADMIN_MOBILES=你的平台管理员手机号
PLATFORM_TOKEN_TTL_SECONDS=604800
TA_DOCS_ROOT=docs
ADMIN_DOCS_ROOT=docs
TA_KB_ADMIN_ROLES=admin,super_admin,kb_admin
TA_KB_ENDPOINTS_ENABLED=true
SALES_FAQ_PATH=contexts/sales_assistant/data/faq.md
TA_MIN_SEMANTIC_SIM=0.45
```

- 设了 `PLATFORM_API_BASE_URL` 后，登录走老师平台；`LOCAL_LOGIN_ENABLED=true` 用于平台不可达时回退本地 admin。确认平台管理员可用后，可以把它改回 `false`（更严格）。
- 平台管理员手机号填到 `PLATFORM_ADMIN_MOBILES`，否则平台账号默认是学员，看不到管理后台。
- `LOCAL_LOGIN_ENABLED` 默认是 `false`；**只填平台地址不填本地回退时，本地 `admin` 将无法登录**。
- 改了 `.env` 之后要重建 API 容器：`dc up -d --force-recreate api`。

#### 3. 新数据库迁移

合并后新增了迁移：

- `0003_sales_faq`：`sales_faq` 表
- `0004_llm_token_usage`：`llm_token_usage` 表
- `0005_practice_quota_reset`：`practice_quota_reset` 表（后台重置学员每日练习/考试已用次数）

WebHook 的 `ci-deploy.sh` 会先备份再执行 `init_db`，一般不需要手工迁移。部署完成后表数量应从 12 增加到 15（11 张业务表 + 3 张新表 + `alembic_version`）。如果迁移失败，先看 `webhook.log`，按第 10.4 节用部署前备份恢复。

#### 4. 合并后的发布顺序

在本地 Windows：

```powershell
cd "F:\Learning by wolin\pro-dev\mbz-dev-0923"
git status --short
# 先把本地未提交的 WebHook/Nginx/文档修改提交
git add deploy/gitee_webhook.py deploy/nginx.prod.conf .dockerignore "docs/部署指南-阿里云ECS-4核8G.md"
git commit -m "fix(webhook): support merged PR events and merged-code deployment notes"

# 把远程合并后的 demo 代码合到本地
git pull --no-rebase origin master

# 此时按本节 1 修改 requirements.txt（恢复为上面的锁定列表）
git add requirements.txt
git commit -m "fix(deploy): pin runtime requirements after demo merge"
git push origin master
```

服务器侧：

```bash
cd /opt/mbz/app
# 等 WebHook 自动部署完成后再执行
tail -n 100 /opt/mbz/backup/webhook.log
systemctl restart mbz-webhook

# 如果刚刚改了 .env
dc up -d --force-recreate api

dc ps
curl -s http://127.0.0.1/api/v1/health/ready
```

> 如果合并 PR 后服务器没有自动更新，先检查 Gitee WebHook 的请求记录和 `journalctl -u mbz-webhook`。如果 `webhook.log` 显示仍在构建 `torch` 等大依赖，说明旧 `requirements.txt` 已经进入构建，等它结束或按当前修复流程处理后重新推送；不要同时再手工触发一次部署。

---

## 16. 常用命令速查

| 目的 | 命令 |
|---|---|
| 看状态 | `dc ps` |
| 看 API 日志 | `dc logs --tail=100 api` |
| 实时 API 日志 | `dc logs -f --tail=200 api` |
| 看 MySQL 日志 | `dc logs --tail=100 mysql` |
| 重启 API | `dc restart api` |
| 重建 API（读新 `.env`） | `dc up -d --force-recreate api` |
| 重新构建 | `dc build` |
| 本机健康 | `curl -s http://127.0.0.1/api/v1/health` |
| 本机就绪 | `curl -s http://127.0.0.1/api/v1/health/ready` |
| 手动备份 | `/opt/mbz/backup/backup.sh` |
| 更新 | `/opt/mbz/update.sh` |
| 初始化/更新助教知识库 | `dc exec -T api python -m scripts.build_teaching_kb` |
| 进入 API | `dc exec api sh` |
| 进入 MySQL | `dc exec mysql sh -c 'exec mysql -uroot -p"$MYSQL_ROOT_PASSWORD"'` |
| 看磁盘 | `df -h` |
| Docker 磁盘占用 | `docker system df` |
| 看端口 | `ss -lntp` |

---

## 附录 A：为什么用 Docker，而不再装宿主机 Python/MySQL

- 宿主机只装 Docker，Python 3.11、Node 20、MySQL 8.0、Nginx 都固定在镜像里，避免“服务器上版本不一样”。
- MySQL 数据放在 Docker 卷 `mbz_mysql_data`，删容器不丢数据；更新只替换镜像。
- 端口只发布 Nginx 80，API 和 MySQL 不暴露到公网。
- 更新流程固定：备份 → 拉代码 → 重建镜像 → 迁移 → 启动 → 验证。

## 附录 B：本次新增/修改的文件

| 文件 | 说明 |
|---|---|
| `.dockerignore` | 排除 `.env`、`frontend/node_modules`、`.git` 等，避免密钥进镜像、构建变慢 |
| `docker-compose.prod.yml` | 生产三容器栈：mysql + api + web |
| `deploy/api.Dockerfile` | Python 3.11 + requirements，兼容 asyncmy 0.2.9 |
| `deploy/frontend.Dockerfile` | Node 20 构建前端 + Nginx 托管 |
| `deploy/nginx.prod.conf` | Nginx 反向代理 `/api/`、健康检查、静态缓存 |
| `deploy/ci-deploy.sh` | 自动部署脚本（备份→构建→迁移→启动→健康检查） |
| `deploy/gitee_webhook.py` | Gitee WebHook 接收器（签名校验、分支校验、触发部署） |
| `deploy/webhook-deploy.sh` | WebHook 触发的拉代码/部署脚本 |
| `deploy/mbz-webhook.service` | WebHook 接收器 systemd 单元 |
| `deploy/webhook.env.example` | WebHook 配置模板 |
| `deploy/optional/gitee-go-enterprise.MasterPipeline.yml` | Gitee 企业版主机组流水线参考，个人仓库不要启用 |
| `Dockerfile` | 根目录镜像同步改为 Python 3.11 |
| `docs/deployment.md` | 增加本手册入口 |
| `docs/部署指南-阿里云ECS-4核8G.md` | 本手册 |

## 附录 C：Compose 关键配置说明（便于排查）

- `mysql`：
  - 端口不发布，只有 `api` 能通过服务名 `mysql:3306` 访问；
  - `--character-set-server=utf8mb4`、`--collation-server=utf8mb4_0900_ai_ci`；
  - `--default-time-zone=+00:00`，应用层统一 UTC；
  - `--default-authentication-plugin=mysql_native_password`，兼容 `asyncmy 0.2.9`。
- `api`：
  - `DATABASE_URL` 由 Compose 根据 `MYSQL_APP_PASSWORD` 生成，环境变量覆盖 `.env`；
  - `expose: 8000`，不对宿主机发布；
  - 健康检查调用 `/api/v1/health/ready`。
- `web`：
  - 只有它发布 `80:80`；
  - Nginx 使用 `resolver 127.0.0.11` 动态解析 `api`，API 容器重建后不需要手动改 Nginx。
- `mysql_data` 卷：删除容器不会删除，只有 `docker compose down -v` 或 `docker volume rm` 才会删除。
- `api_data` 卷：挂载到 API 容器 `/app/data`，保存智能助教 Milvus Lite 向量库；删除容器不会删除，`docker compose down -v` 才会删除。丢失后可重新执行 `scripts.build_teaching_kb` 灌库。
