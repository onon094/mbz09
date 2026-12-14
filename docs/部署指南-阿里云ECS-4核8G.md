# 阿里云 ECS Docker 部署手册（4 核 8G · Alibaba Cloud Linux 3 · 公网 IP）

> 面向第一次上云、不熟悉 Linux 的同学，照着做即可。
> 服务器：阿里云 ECS，4 核 8G，**Alibaba Cloud Linux 3**。
> 代码：Gitee 仓库 `reki_z_z/mbz_0923` 的 **master** 分支。
> 方式：**Docker Compose**（Nginx + FastAPI + MySQL 8），宿主机不安装 Python / Node / MySQL。
> 访问：`http://公网IP`（暂时不绑域名、不上 HTTPS）。
> 预计耗时：90～120 分钟。
> **全文示例公网 IP 是 `47.100.1.2`，请全部替换成你自己的公网 IP。**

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
git add .dockerignore docker-compose.prod.yml deploy/api.Dockerfile deploy/frontend.Dockerfile deploy/nginx.prod.conf deploy/ci-deploy.sh Dockerfile .workflow/MasterPipeline.yml docs/deployment.md "docs/部署指南-阿里云ECS-4核8G.md"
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
cd31197d3ffc23262b0c63f94c2efde30383ceb0a18212e6f0a422e635eef505

openssl rand -hex 12
f2b643726ac83d0d9d620f24
```

- 第一个 64 位字符串用于 `JWT_SECRET_KEY`。
- 第二个 24 位字符串可拼成 MySQL 密码，例如：

```text
MbzRoot_2026_<粘贴hex>!
MbzRoot_2026_f2b643726ac83d0d9d620f24!

MbzApp_2026_<另一次hex>!
MbzApp_2026_85c40976013a6e630dc3a6d3!
```

**密码只使用大小写字母、数字、下划线、`!`**，不要用 `$`、`#`（Compose 会当作变量/注释），不要用 `@ : / ? %`（数据库 URL 需要转义）。

### 7.2 创建 `.env`

```bash
cd /opt/mbz/app

cat > .env <<'EOF'
# ===== Docker Compose / MySQL 首次初始化（必须与下面的应用配置一致） =====
MYSQL_ROOT_PASSWORD=MbzRoot_2026_f2b643726ac83d0d9d620f24!
MYSQL_APP_PASSWORD=MbzApp_2026_85c40976013a6e630dc3a6d3!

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
LLM_API_KEY=sk-dd35d698d1da4ab58b46199b0934e08b
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-flash
LLM_TEMPERATURE=0.7
LLM_TIMEOUT=60
LLM_MAX_RETRIES=2
LLM_MAX_TOKENS=8192

# ===== Redis / 缓存（单进程先用内存） =====
REDIS_ENABLED=false
REDIS_URL=redis://redis:6379/0
REDIS_KEY_PREFIX=mbz
REDIS_CONNECT_TIMEOUT=2
REDIS_SOCKET_TIMEOUT=2
CACHE_BACKEND=memory
CACHE_DEFAULT_TTL=300
CACHE_MAX_ENTRIES=10000
MEMORY_BACKEND=memory
MEMORY_MAX_MESSAGES=50
MEMORY_TTL=1800
MEMORY_MAX_SESSIONS=10000

# ===== 认证 =====
JWT_SECRET_KEY=cd31197d3ffc23262b0c63f94c2efde30383ceb0a18212e6f0a422e635eef505
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
CORS_ALLOWED_ORIGINS=["http://8.163.80.242"]

# ===== 日志 / HTTP =====
LOG_LEVEL=INFO
LOG_FORMAT=text
HTTP_TIMEOUT=10
HTTP_MAX_RETRIES=2

# ===== 向量库（本次不启用） =====
MILVUS_URI=./data/vector.db
MILVUS_TOKEN=
MILVUS_TIMEOUT=10

# ===== 外部平台（先留空，用本地 admin 登录） =====
PLATFORM_API_BASE_URL=
COURSE_API_BASE_URL=
COURSE_API_TIMEOUT=10

# ===== Embedding / Rerank（本次不启用） =====
EMBEDDING_API_KEY=sk-ws-H.XHLEMIX.65sr.MEQCIFMxgcUWiyjvni9Z9yomQbcxlrt6L6QGwKnEjpFW6DVyAiAPpEMhZ2rrWVy3u70tol7WaVh2xfRf2J4GPU2S1NO4Eg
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
> 本次 `PLATFORM_API_BASE_URL` 留空，使用本地 `admin` 登录。以后要接老师平台账号，再填 `https://www.mbz-edu.cn`。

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
{"status":"ready","checks":{"db":"ok","redis":"disabled"}}
```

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
- [ ] 如果启用 Gitee Go 自动部署：master 已开分支保护，只有合并后的提交才能触发部署。

### 依赖风险提醒

`requirements.txt` 固定的 `asyncmy==0.2.9` 存在公开漏洞通告（CVE-2025-65896 / GHSA-qhqw-rrw9-25rm，涉及构造字典 key 的 SQL 注入场景）。当前上线不阻塞，但请组长安排评估升级到已修复版本，并回归测试 MySQL 读写、迁移与登录；不要在上线当天临时升级依赖。

---

## 15. Gitee Go CI/CD 自动部署（可选，推荐）

> 目标：向 `master` 推送代码后，Gitee Go 自动在 ECS 上执行：**备份数据库 → 构建镜像 → 数据库迁移 → 启动容器 → 健康检查**。
> 前置：第 9 章手工部署已经验收通过；你有 Gitee 仓库管理员权限；Gitee 账号已绑定手机号。
> 说明：本方案把 ECS 注册为 Gitee Go 的“主机组”，构建和部署都在 ECS 上执行，不使用 Gitee 云端的 Python/Node 构建机，也不需要把镜像推到外部仓库。
> 前提：服务器上的代码必须是用 `git clone` 得到的仓库（第 6.2 节），不能是 ZIP 解压目录；否则流水线无法 `git pull`。

### 15.1 它做什么、不做什么

- 流水线文件：[.workflow/MasterPipeline.yml](<.workflow/MasterPipeline.yml>)
- 部署脚本：[deploy/ci-deploy.sh](<deploy/ci-deploy.sh>)

它做：

- 监听 `master` 的 push（包括 PR 合并后的 push）；
- 在 ECS 上 `git pull --ff-only`；
- 执行 `deploy/ci-deploy.sh`：备份、构建、迁移、`up -d`、健康检查；
- 任一步失败，Gitee Go 将流水线标记为失败，并保留日志。

它不做：

- 不自动跑单元测试（master 当前测试基线未作为上线门禁，见 15.8）；
- 不自动回滚代码或数据库；
- 不管理域名、证书、安全组；
- 不替代备份和恢复演练。

### 15.2 先把 CI/CD 文件提交到 master

这两个文件是新增的，需要再提交一次：

```powershell
cd "F:\Learning by wolin\pro-dev\mbz-dev-0923"
git add .workflow/MasterPipeline.yml deploy/ci-deploy.sh "docs/部署指南-阿里云ECS-4核8G.md"
git commit -m "ci: add Gitee Go master deploy pipeline"
git push origin master
```

如果你是从头开始部署，第 3 章的 `git add` 命令已经包含这两个文件，不需要重复提交。

> 推送后流水线还不会运行，因为 Gitee Go 里还没有创建流水线；下一步先配置主机组。

### 15.3 开通 Gitee Go 并创建主机组

1. 用浏览器登录 Gitee，确认账号已绑定手机号（Gitee Go 开通要求）。
2. 打开仓库 `reki_z_z/mbz_0923` → 顶部 **服务** → **Gitee Go** → **开通**。
3. 进入 Gitee Go → **管理** → **主机管理** → **新建主机组**：
   - 主机组名称：`mbz-ecs`
   - 主机组标识：`mbz-ecs`
   - 类型：**公网主机**
   - 作用域/关联仓库：选择 `reki_z_z/mbz_0923`
   - 保存。
4. 在主机组里点 **添加主机** → 选择 **命令添加**，复制页面生成的安装命令。
5. SSH 登录 ECS（用 root），粘贴并执行这条命令。它会安装 Gitee Go 的 agent，agent 主动连接 Gitee，**不需要给 Gitee 开放 22 端口**，也不需要改安全组入方向。
6. 等 Gitee 页面显示主机 **在线**，并在服务器确认：

```bash
ps -ef | grep -i gitee | grep -v grep
```

> 安装命令一定用 **root** 执行。`MasterPipeline.yml` 里会检查 `id -u`，如果不是 root 会直接报错退出。
>
> 如果 Gitee 自动生成了别的主机组标识，请把 `.workflow/MasterPipeline.yml` 里的 `hostGroupID: mbz-ecs` 改成实际标识，提交并推送。

### 15.4 创建流水线

1. 仓库 → **服务** → **Gitee Go** → **流水线** → **新建流水线**。
2. 选择仓库 `reki_z_z/mbz_0923`，分支选 `master`。
3. 选择 **YAML / 代码库已有配置文件**，文件选 `.workflow/MasterPipeline.yml`。
4. 流水线名称填 `mbz-master-deploy`（与 YAML 里的 `name` 一致），保存并启用。
5. 触发方式确认是 **Push**，分支为 `master`；不要开启定时触发。

> 如果界面只能“新建模板流水线”，先随便创建一个，再在流水线设置里切换为“YAML 模式”并选择本文件；不同版本 Gitee Go 控制台措辞可能略有差异。

### 15.5 第一次运行

在 Gitee Go 流水线页面点 **运行**。

如果页面没有“运行”按钮，在**本地 Windows** 推一个空提交触发（不要在服务器上推，服务器用的是只读部署公钥）：

```powershell
cd "F:\Learning by wolin\pro-dev\mbz-dev-0923"
git commit --allow-empty -m "chore(ci): trigger deploy"
git push origin master
```

流水线日志中应依次看到：

```text
流水线开始，当前提交: xxxxxxx
准备部署提交: xxxxxxx
[1/5] 备份数据库
backup ok: mbz_....sql.gz
[2/5] 构建镜像
[3/5] 执行数据库迁移
[4/5] 启动/重建容器
[5/5] 健康检查
部署成功: xxxxxxx
```

运行结束后在服务器复核：

```bash
cd /opt/mbz/app
dc ps
curl -s http://127.0.0.1/api/v1/health
curl -s http://127.0.0.1/api/v1/health/ready
```

再从你自己电脑的浏览器打开 `http://你的公网IP/`，确认页面正常。

### 15.6 以后每次上线

正常流程：

1. 在 `develop` 或功能分支开发；
2. 发起 PR，合并到 `master`；
3. 合并产生 push，Gitee Go 自动部署；
4. 打开 Gitee Go 看流水线是否绿色；
5. 在服务器执行 `dc ps` 和健康检查。

注意：

- 不要同时手工执行 `/opt/mbz/update.sh` 和 Gitee Go 部署。`ci-deploy.sh` 有 `flock` 锁，但 `update.sh` 没有；同时跑可能互相覆盖。
- 连续快速推送两次，第二次流水线可能因“已有部署在运行”失败；等第一次完成后在 Gitee Go 里点“重新运行”。
- 服务器上的 Git 仓库必须保持干净。不要直接在服务器改 `docker-compose.prod.yml`、`deploy/*` 等被跟踪文件；改完提交到 Git，让流水线拉取。
- `.env` 是 Git 忽略文件，流水线不会覆盖它。

### 15.7 失败时怎么处理

**构建失败（`docker compose build` 报错）**

旧容器通常还在运行。先看 Gitee Go 日志，修代码后重新推送；不要在生产服务器上直接改代码。

**迁移失败**

`ci-deploy.sh` 会在迁移失败后退出，不会执行 `up -d`。先看日志：

```bash
cd /opt/mbz/app
dc logs --tail=100 api
dc ps
```

如果数据库结构已经被部分修改，按第 10.4 节用部署前备份恢复，再排查迁移。

**启动后健康检查失败**

新容器可能已经替换旧容器。先看：

```bash
dc ps
dc logs --tail=100 api
curl -s http://127.0.0.1/api/v1/health/ready
```

需要回滚代码时：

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

> Gitee Go 不会自动回滚。数据库迁移的回滚同样要依赖备份，不要假设代码回滚后数据库自动恢复。

**流水线提示“已有部署在运行”**

说明上一次部署还没结束，或锁文件被占用。等几分钟后重新运行；不要手工删除 `/var/lock/mbz-deploy.lock`，除非确认没有部署进程。

### 15.8 关于单元测试（暂不作为门禁）

当前流水线的“CI 门禁”是：

- 镜像能构建；
- 迁移能执行；
- 容器能启动；
- `/api/v1/health/ready` 返回 `ready`。

**没有**把 `pytest` 加进流水线，原因是 master 当前测试基线、依赖和覆盖率还没有整理到可作为上线门禁的程度。等组长确认测试全绿后，可以在 `ci-deploy.sh` 的构建之后、迁移之前加一个测试步骤，例如：

```bash
docker compose -f "$COMPOSE_FILE" run --rm api \
  sh -c "pip install -q pytest==8.3.3 pytest-asyncio==0.24.0 && python -m pytest tests/unit -q"
```

这会在临时容器里装测试依赖，速度较慢；更正式的做法是单独构建测试镜像。测试没稳定前不要把它设为强制门禁，否则会阻塞正常上线。

### 15.9 安全与限制

- **master 必须开分支保护**：Gitee 仓库 → 管理 → 分支设置 → 保护 `master`，要求 PR/审核。否则任何能 push 的人都能触发生产部署。
- Gitee Go 主机组的 SSH 凭据保存在 Gitee，不写进 YAML；YAML 里没有任何密码或 API Key。
- ECS 上的 `.env` 仍然是唯一存放生产密钥的地方，权限保持 `600`。
- 本方案按“主机组 agent 以 root 运行”设计，等同于给了 Gitee Go 在这台 ECS 上执行 root 脚本的权限；只给可信仓库使用，并给 Gitee 账号开二次验证。如果安装后 agent 不是 root，流水线会在 `id -u` 检查处失败，需要改成 root 安装/运行或自行加 `sudo`。
- Gitee Go 免费额度/主机组规则以控制台为准；如果额度用尽，流水线会失败，手工 `update.sh` 仍可用。
- 流水线只监听 `master`；PR 流水线没有配置。需要 PR 构建时再单独加 `.workflow/PRPipeline.yml`。
- Gitee Go 控制台和文档可能随版本调整；如果找不到“主机管理/新建流水线”，以 Gitee Go 当前页面为准。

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
| `deploy/ci-deploy.sh` | Gitee Go 自动部署脚本（备份→构建→迁移→启动→健康检查） |
| `.workflow/MasterPipeline.yml` | Gitee Go master 自动部署流水线 |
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
