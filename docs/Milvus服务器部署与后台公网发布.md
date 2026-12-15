# 线上升级：Milvus 上服务器 + 管理后台公网访问

> 适用：`/opt/mbz/app` 下使用 `docker-compose.prod.yml` 的线上环境（学员端 80 端口，MySQL/Redis 也在该 Compose 内）。
> 当前服务器公网 IP 是 `8.163.80.242`，换服务器时全文替换。升级后管理后台地址为 `http://8.163.80.242:5180/`。
> 仓库另有一套 `start.sh` + `deploy/cloud.yml` 一键启动链路，学员端默认 5173、管理端也是 5180；它和当前 80 端口这套不要同时启动。本文只升级当前线上这套，避免迁移 MySQL 数据。

## 1. 先弄清 MILVUS_URI 和 MILVUS_TOKEN

这两个不是老师平台或 Gitee 里“领取”的值，而是连接 Milvus 的地址和凭据。

| 名称 | 是什么 | 本项目服务器上的值 |
|---|---|---|
| `MILVUS_URI` | Milvus 服务的连接地址 | `http://milvus:19530`（Compose 内部服务名） |
| `MILVUS_TOKEN` | Milvus 认证串，格式是 `用户名:密码` | `root:<你在 .env 里设置的 MILVUS_ROOT_PASSWORD>` |

### 1.1 MILVUS_URI 从哪里来

- 本地开发用 Milvus Lite：URI 是文件路径，例如 `./data/vector.db`。
- Milvus 和 API 在同一个 Docker Compose：URI 用服务名，`http://milvus:19530`。这个地址只有 Compose 网络里的容器能访问，浏览器和公网访问不到。
- Milvus 在另一台服务器：URI 是那台服务器的地址，例如 `http://10.0.0.12:19530`。安全组只应放行 API 所在服务器，不要直接暴露给全网。
- 使用 Zilliz Cloud 等托管 Milvus：URI 是云控制台“连接/Connect”里给出的 Endpoint。

本仓库已经把这个 URI 写进 `docker-compose.prod.yml` 的 API 容器环境，不用在服务器的 `.env` 里手工改。

### 1.2 MILVUS_TOKEN 从哪里来

自建 Milvus 在开启鉴权后会创建内置 `root` 用户；这里没有单独的“申请 token”页面，**密码就是你自己设的**。pymilvus 的 token 写法是 `用户名:密码`，所以本项目的 token 是：

```text
root:<MILVUS_ROOT_PASSWORD>
```

本次升级会在同一个 Compose 里启动 Milvus，首次启动时用 `.env` 里的 `MILVUS_ROOT_PASSWORD` 创建 root 用户。API 容器会由 Compose 自动得到上面格式的 `MILVUS_TOKEN`，**不需要你再去某个页面复制**。

托管 Milvus 的 token 则来自云控制台（API Key 或用户名密码），不要和本站 JWT 混用。

> 安全提示：不要使用 Milvus 默认密码 `Milvus`，不要把 token 写进前端、Git、聊天记录或截图。

官方参考：[启用身份验证（v2.6.x）](https://milvus.io/docs/zh/v2.6.x/authenticate.md?tab=docker)、[Docker Compose 配置](https://milvus.io/docs/configure-docker.md?tab=component)。

## 2. 升级后的结构

```text
浏览器
  ├─ http://<公网IP>/        → Nginx :80   → 学员端静态 + /api 反向代理
  └─ http://<公网IP>:5180/   → Nginx :5180 → 新管理后台静态 + /api 反向代理
                                                    │
                                                    ▼
                                              FastAPI (api:8000)
                                                 ├─ MySQL
                                                 ├─ Redis
                                                 └─ Milvus (http://milvus:19530)
                                                         ├─ etcd
                                                         └─ MinIO
```

| 端口 | 服务 | 是否对公网开放 |
|---|---|---|
| 80 | 学员端 Nginx | 是（现状） |
| 5180 | 管理后台 Nginx | **需要新增放行** |
| 8000 | FastAPI | 否，只在 Compose 网络内 |
| 19530 | Milvus | 否 |
| 9091 | Milvus 健康/WebUI | 否 |
| 3306 / 6379 | MySQL / Redis | 否 |
| 9000 / 9001 | MinIO | 否 |

管理后台通过 5180 端口同源的 `/api/` 访问后端，因此不需要再改 `CORS_ALLOWED_ORIGINS`。

## 3. 升级前检查

### 3.1 服务器内存和磁盘

Milvus Standalone 官方要求单机至少 8G 内存、建议 16G；它还要和 MySQL、Redis、FastAPI、Nginx 共用一台机器。先执行：

```bash
free -h
df -h
```

如果还是旧手册中的 4 核 8G，建议先在云控制台升配内存到 16G，或把 Milvus 放到另一台服务器/托管服务。不要在没有余量的 8G 机器上直接叠加 Milvus，容易触发 OOM。官方要求见 [安装 Milvus Standalone 的要求](https://milvus.io/docs/zh/v2.6.x/prerequisite-docker.md)。

### 3.2 备份

```bash
cd /opt/mbz/app
cp -a .env ".env.bak.$(date +%Y%m%d-%H%M%S)"
chmod 600 .env
ls -l /opt/mbz/backup/backup.sh
```

`docker compose` 部署脚本会先调用 `/opt/mbz/backup/backup.sh` 备份数据库；如果该脚本不存在或不可执行，部署会在前置检查阶段停止。也建议按旧手册先给 ECS 系统盘做一次快照。

### 3.3 确认代码和管理后台产物

本次代码变更包括：

- `docker-compose.prod.yml`：增加 etcd / MinIO / Milvus 服务，API 接入 Milvus，Web 增加 5180 端口和后台产物挂载。
- `deploy/nginx.prod.conf`：增加 5180 端口的管理后台 server。
- `deploy/frontend.Dockerfile`：构建主站时写入管理后台入口地址。
- `deploy/ci-deploy.sh`：缺少后台产物或 `MILVUS_ROOT_PASSWORD` 时提前终止部署。
- `frontend/admin(1)/admin/dist/`：新管理后台的构建产物（约 2 MB，必须随代码一起提交/上传）。
- `.env.example` 和本说明。

服务器上确认后台产物存在：

```bash
cd /opt/mbz/app
test -s "frontend/admin(1)/admin/dist/index.html" && \
test -d "frontend/admin(1)/admin/dist/assets" && echo admin-ok
```

必须看到 `admin-ok`。如果系统提示没有这个目录，说明代码还没有把后台产物同步到服务器；先生成/提交 `frontend/admin(1)/admin/dist`，不要跳过。

## 4. 配置服务器 .env

第一步是设置 Milvus root 密码。下面的命令生成随机密码并直接写进 `/opt/mbz/app/.env`，不会在屏幕上显示密码值：

```bash
cd /opt/mbz/app
PASSWORD="$(openssl rand -hex 24)"
if grep -q '^MILVUS_ROOT_PASSWORD=' .env; then
  sed -i "s|^MILVUS_ROOT_PASSWORD=.*|MILVUS_ROOT_PASSWORD=${PASSWORD}|" .env
else
  printf '\nMILVUS_ROOT_PASSWORD=%s\n' "$PASSWORD" >> .env
fi
unset PASSWORD
chmod 600 .env
```

需要查这个值给其他工具用时，在服务器上执行 `grep '^MILVUS_ROOT_PASSWORD=' .env` 即可；不要把它发到群里。它是 root 密码，最长 72 个字符，这里生成的是 48 位十六进制。

同时确认下面这些已有配置（只改需要的，不要整份覆盖服务器 `.env`）：

- `TA_DOCS_ROOT=docs`、`ADMIN_DOCS_ROOT=docs`。
- `EMBEDDING_API_KEY`、`EMBEDDING_BASE_URL`、`EMBEDDING_MODEL`、`EMBEDDING_DIM=1024` 有值；首次切换到服务器 Milvus 后需要用完整知识库重算向量。
- `PLATFORM_API_BASE_URL=https://www.mbz-edu.cn`。
- `PLATFORM_ADMIN_MOBILES=<需要后台权限的老师平台手机号，多个用英文逗号分隔>`；平台账号登录后会被授予 `admin` 角色。
- 如果还需要本地应急管理员，保留 `LOCAL_LOGIN_ENABLED=true` 和原来的本地 `admin` 账号；平台管理员验证可用后可以改为 `false`。

本次不需要手填 `MILVUS_URI` 或 `MILVUS_TOKEN`：

- Compose 会把 API 容器内的 `MILVUS_URI` 覆盖为 `http://milvus:19530`。
- Compose 会把 API 容器内的 `MILVUS_TOKEN` 覆盖为 `root:${MILVUS_ROOT_PASSWORD}`。
- `.env` 里原来本地开发用的 `MILVUS_URI=./data/vector.db` 可以保留，只在本地直接运行脚本时使用。

如果公网 IP 不是 `8.163.80.242`，主站里“管理后台”按钮的目标地址要改：

```bash
PUBLIC_IP=8.163.80.242   # 改成你的公网 IP
if grep -q '^MBZ_ADMIN_URL=' .env; then
  sed -i "s|^MBZ_ADMIN_URL=.*|MBZ_ADMIN_URL=http://${PUBLIC_IP}:5180/|" .env
else
  printf '\nMBZ_ADMIN_URL=http://%s:5180/\n' "$PUBLIC_IP" >> .env
fi
```

> **首次启动的注意点**：`MILVUS_ROOT_PASSWORD` 只在 Milvus 第一次初始化（root 用户尚不存在）时生效。以后再改这个变量不会自动修改已有 Milvus 用户的密码。需要改密时，先用 Milvus 客户端 `update_password` 修改 root 密码，再同步改 `.env` 并重建 API。

## 5. 上线

**先把第 4 步的 `.env` 改好，再推送/拉取代码。** 自动部署脚本会检查 `MILVUS_ROOT_PASSWORD` 和管理后台产物，缺任意一项会直接终止，不会启动半套服务。

如果你们用 Gitee WebHook 自动部署：把包含本次改动的提交推到 `master`，WebHook 会拉代码并执行 `deploy/ci-deploy.sh`。

如果是手工部署：

```bash
cd /opt/mbz/app
git pull --ff-only
bash deploy/ci-deploy.sh
```

第一次启动需要拉取 Milvus/etcd/MinIO 镜像，Milvus 镜像约 2.3 GB；启动后还要等健康检查，耗时可能比以往部署长，不要中途重复执行。查看状态：

```bash
cd /opt/mbz/app
docker compose -f docker-compose.prod.yml ps
```

正常时应看到 `mbz-mysql`、`mbz-milvus` healthy，`mbz-milvus-etcd`、`mbz-milvus-minio` 运行中，`mbz-api` healthy，`mbz-web` 运行中。

## 6. 验证 Milvus 并重新灌知识库

### 6.1 验证 API 能连上 Milvus

```bash
cd /opt/mbz/app
docker compose -f docker-compose.prod.yml exec -T api \
  python -m scripts.check_milvus_connection
```

预期输出：

```text
Milvus 连接、关闭、重新打开通过。
```

这一步同时验证了 URI、token 和鉴权配置。失败时先看 Milvus 和 API 日志：

```bash
docker compose -f docker-compose.prod.yml logs --tail=100 milvus
docker compose -f docker-compose.prod.yml logs --tail=100 api
```

### 6.2 全量灌库

必须加 `--force`：数据库里可能还保留“已 ready”的文档记录，而新的 Milvus 集合是空的；不加 `--force` 会跳过这些文档，导致数据库显示成功但向量库没有数据。

```bash
cd /opt/mbz/app
docker compose -f docker-compose.prod.yml exec -T api \
  python -u -X utf8 -m scripts.build_teaching_kb --force
```

第一次灌库会调用 Embedding API，按现有 26 篇课件约 1600 个切片计费，只执行一次即可。正常结果应显示 `failed=0`，并输出总数。确认 Milvus 里真的有切片：

```bash
docker compose -f docker-compose.prod.yml exec -T api python - <<'PY'
from shared.infrastructure.config.settings import get_settings
from shared.infrastructure.vectorstore import MilvusConnection

connection = MilvusConnection(get_settings())
try:
    client = connection.get_client()
    client.flush("teaching_assistant_chunks")
    print(client.get_collection_stats("teaching_assistant_chunks"))
finally:
    connection.close()
PY
```

本地验证时该集合为 1631 行；服务器上的数字按实际课件数量为准。以后只更新部分文档时不要在每次重启时重灌。

## 7. 发布管理后台并设置权限

### 7.1 放行 5180 端口

登录云控制台，在 ECS 安全组入方向新增一条 TCP **5180** 规则。为了安全，来源尽量只填团队办公网/自己的公网 IP；如果必须 `0.0.0.0/0`，务必配合下面的 HTTPS/强口令建议。服务器如果还开了 `firewalld`/`ufw`，也放行 5180。

不要把 19530、9091、9000、9001 加到公网规则。

### 7.2 初始化角色与权限

新管理后台的接口默认需要权限；`sys_role_permission` 为空时会返回 403。先执行幂等种子：

```bash
cd /opt/mbz/app
docker compose -f docker-compose.prod.yml exec -T api \
  python -m scripts.seed_rbac
```

然后把需要后台权限的老师平台手机号填进 `.env` 的 `PLATFORM_ADMIN_MOBILES`（多个用英文逗号分隔），并重建 API 让配置生效：

```bash
docker compose -f docker-compose.prod.yml up -d --force-recreate api
```

平台账号下一次登录时会被授予 `admin` 角色。权限是按账号记录的，其他普通老师默认只有学员角色。

如果坚持用本地应急账号，需 `LOCAL_LOGIN_ENABLED=true`，并按旧手册执行 `scripts.seed_rbac --username admin` 创建/绑定；平台权限验证通过后建议关闭本地回退。

### 7.3 打开后台

浏览器访问：

```text
http://8.163.80.242:5180/
```

用绑定到 `PLATFORM_ADMIN_MOBILES` 的老师平台账号登录。如果主站里的“管理后台”按钮还是旧地址，先强制刷新浏览器缓存；变更过 `MBZ_ADMIN_URL` 时需要重建 Web 镜像：

```bash
docker compose -f docker-compose.prod.yml up -d --build web
```

后台的接口请求走 `http://<公网IP>:5180/api/...`，由 Nginx 转发给 API；不应直接访问 8000 端口。

### 7.4 查看 AI 生成的题目与参考答案

进入后台“教学分析 → 题目查看”后，点击题目行左侧箭头即可展开查看：

- 完整题干：选择题包含 A–D 选项，代码题附带代码块；
- 参考答案：不定项选择题转换为选项字母，代码题按空列出，论述/场景题显示参考文本与评分要点；
- 解析；
- 列表同时显示课程、来源（自主练习/章节考试）和中文题型，便于教研按课程辨认。

接口仍是 `GET /api/v1/admin/questions`，权限码不变，为 `admin:question:read`。响应在原有字段基础上增加：

- `question_text`、`reference_answer_text`：供后台直接展示的可读文本；
- `content`、`reference_answer`、`explanation`：原始题目、答案与解析；
- `sort_order`、`course_id`、`course_title`、`student_id`、`session_type`、`submitted_at`：练习上下文。

注意：

- 这里展示的是生成时保存的**参考答案**；学员实际作答在 `practice_answer`，当前后台“题目查看”页不展示作答明细。
- 当前仓库只有管理后台编译产物（`frontend/admin(1)/admin/dist`），没有后台前端源码；本次页面改动直接落在 `List-CAxt95HG.js`。后续如果用完整源码重新构建后台，需要把同一展示逻辑合并回源码，否则会被覆盖。
- 后台静态资源使用 30 天 immutable 缓存。部署后若仍看到没有题干/答案的旧页面，按 Ctrl+F5 强制刷新一次。

## 8. 安全与运维注意事项

- 管理后台现在是 HTTP 公网入口，登录密码在链路上是明文。仅用于内部验收时，请至少限制安全组来源 IP；给真实用户使用前，按旧手册第 12 章绑域名并启用 HTTPS。
- `MILVUS_TOKEN`/`MILVUS_ROOT_PASSWORD` 只放在服务器 `.env`，不要提交 Git，不要贴到聊天、工单或截图里。令牌泄露后按第 4 节提示改密。
- Milvus 只监听容器网络，不发布 19530/9091；不要在云安全组放行这些端口。
- 不要执行 `docker compose down -v`：它会删除 MySQL、Redis、Milvus 等数据卷。升级失败先看 `deploy/ci-deploy.sh` 输出和容器日志，保留卷。
- 旧 `api_data` 卷里的 Milvus Lite 文件不会自动迁移到新 Milvus；向量数据是按课件重新生成的，数据库里的 `knowledge_document` 记录仍在，所以用 `--force` 全量重灌即可。
- 如果以后换成托管 Milvus：从云控制台取得 URI 和 API Key/用户名密码，删除本 Compose 里的本地 Milvus 服务，并把 API 的 `MILVUS_URI`/`MILVUS_TOKEN` 改成外部值。不要把内部接口直接暴露到公网。

### 已知限制（本次未改）

当前 `docker-compose.prod.yml` 的 API 只持久化了 `api_data`，没有把 `docs/`、`uploads/`、`contexts/sales_assistant/data/` 和 `data/admin_runtime.json` 挂到宿主机。通过管理后台**上传课件、发布 FAQ 文件、修改运行配置**后，重建 API 容器时这些文件会回到镜像内版本（数据库记录仍在）。本次没有顺手改这些挂载/目录权限，避免影响现有 MySQL 与数据；如果要长期使用后台的这些写功能，需要再做一次持久化挂载和服务器目录权限调整。

## 9. 常见故障

| 现象 | 排查 |
|---|---|
| `ci-deploy.sh` 提示缺少后台产物 | 确认 `frontend/admin(1)/admin/dist/index.html` 和 `assets/` 已提交并拉到服务器 |
| `ci-deploy.sh` 提示缺少 `MILVUS_ROOT_PASSWORD` | 按第 4 节生成并写入 `/opt/mbz/app/.env`，然后重新部署 |
| 5180 打不开 | 安全组/系统防火墙是否放行 5180；`docker compose ps` 是否有 `mbz-web`；`docker compose logs web` 是否有 Nginx 配置错误 |
| 5180 打开是空白/404 | 后台产物未挂载到 `/srv/admin`，检查产物目录和 `web` 容器的挂载 |
| 后台接口 403 | 没执行 `seed_rbac`、账号手机号不在 `PLATFORM_ADMIN_MOBILES`，或没重建 API |
| 题目查看仍是旧表格、没有题干/参考答案 | 后台静态资源有缓存，先用 Ctrl+F5 强刷；确认 API 已重建到包含 `question_text` 的版本 |
| Milvus 连接失败 | 看 `milvus`、`api` 日志；确认 `.env` 中 root 密码和第 4 节一致；首次启动是否用了旧的 root 密码 |
| `mbz-milvus` 反复重启/OOM | 检查 `free -h`、`docker stats`；升级内存或把 Milvus 拆出去 |
| 灌库全部 skipped | 使用 `scripts.build_teaching_kb --force` |
| 后台链接还是旧地址 | 设置 `MBZ_ADMIN_URL` 后执行 `docker compose -f docker-compose.prod.yml up -d --build web` |

## 10. 官方参考

- [Milvus Standalone 硬件和软件要求](https://milvus.io/docs/zh/v2.6.x/prerequisite-docker.md)
- [启用身份验证](https://milvus.io/docs/zh/v2.6.x/authenticate.md?tab=docker)
- [用 Docker Compose 运行 Milvus](https://milvus.io/docs/zh/v2.6.x/install_standalone-docker-compose.md)
- [用 Docker Compose 配置 Milvus](https://milvus.io/docs/configure-docker.md?tab=component)
