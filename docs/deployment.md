# 部署说明（2026-12-12 协同修订）

> 阿里云 ECS（4核8G / Alibaba Cloud Linux 3 / 公网 IP）的 Docker 逐步部署见：[阿里云 ECS Docker 部署手册](部署指南-阿里云ECS-4核8G.md)。本页仍是部署约束与上线检查单。

本页区分当前可用开发基线与上线待办。原PostgreSQL/pgvector、多worker/容量数字和自动备用模型均为早期设想，不再作为本项目当前部署承诺。当前SQL目标为SQLite开发→MySQL8，向量为Milvus Lite开发→正式Milvus；具体上线环境由组长验证。

## 1. 当前本地启动

在仓库根目录、Python3.10环境中：

~~~powershell
python -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m shared.infrastructure.db.init_db
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
~~~

已有.env不覆盖。初始化只运行正式迁移、不插默认账号/课程；不运行未确认seed，不删除旧库。默认SQLite、内存Cache/Memory，Redis和Milvus按需；不要求本地Docker/MySQL/Milvus Server/MinIO。可选向量依赖使用.[vector]，资源文件不进Git。

run.py是首轮报告建议，当前不存在；落地前不把python run.py列成已验证启动方式。单模块仍可python -m scripts.run_module sales --port 8002。现有Docker/Compose文件保留，本轮未更新其服务配置，不能直接认为已与目标MySQL/Milvus拓扑对齐。

## 2. 上线目标及前置门禁

目标拓扑：Nginx/TLS与前端静态资源 → 唯一FastAPI应用 → MySQL8、按实际配置启用的Redis、正式Milvus与在线模型API。不强制引入Kubernetes/消息队列/重监控，也不提供未压测的QPS承诺。

上线前需完成：

1. 组长逐项审查并保留公共依赖锁定；feature/frontend无锁requirements不能整份覆盖，干净环境安装及import验证通过。
2. 先验证本地用户JWT/外部身份桥接、访客签发、权限矩阵；未认证不得默认放行。HTTP/业务路由与各组实际commit完成装配。
3. 若批准answer_type/审计表，先发布新字典和向后兼容迁移，再发布消费代码；不改初始revision、不用create_all升级已有库。
4. 数据库备份/升级演练，MySQL FK/JSON/UTC/Decimal/UQ/事务并发真实验证；成员SQLite文件不合并、不上传。
5. 正式Milvus的模型/维度/Collection/索引/迁移验证，不能只改URI就宣称检索兼容。Lite同路径一个进程管理，上云多进程不共享同一本地库。
6. Redis连接/超时/命名空间和故障行为验证；启用后监测容量。若关Redis或内存模式，不能跨worker假定缓存/记忆/限流共享。
7. 健康/就绪、OpenAPI路径/operation_id、SSE取消释放、CORS与权限冒烟。正式模型测试显式执行，不由健康探针耗Token。

## 3. 配置与凭证

配置单一来源为Settings/.env.example，部署环境优先；密钥不进镜像/Git/日志。生产APP_ENV=prod、显式DATABASE_URL、强JWT_SECRET_KEY、关闭APP_DEBUG/DATABASE_ECHO和通配CORS；模型按实际调用校验，缺Key不产生伪造回答。

MySQL使用mysql+asyncmy://，不能把同步PyMySQL当当前驱动替代。PostgreSQL仅保留历史驱动兼容，不是当前上线目标。生产数据库地址与账号由部署者注入，不在文档写实值。

当前可配置MILVUS_URI/TOKEN/TIMEOUT、REDIS_ENABLED/URL/KEY_PREFIX、CACHE_BACKEND/MEMORY_BACKEND、COURSE_API_BASE_URL/TIMEOUT、LLM_*与HTTP_*等，详见模板。EMBEDDING_*/RERANK_*九项目前只是命名候选，Settings尚未定义；公共配置发布前不能以.env填值宣称已接通。

老师平台token与本站JWT分离，外部认证须服务端验证并映射本地用户；不把外部Token转发到模型、封面OSS。平台token只保存在服务端缓存，生产Compose启用Redis并持久化，以避免API重建后所有用户必须重新登录老师平台；内存模式重启会丢失，仅适合本地开发。退出清客户端Token不等于服务端立即撤销，refresh/logout策略待明确，不向前端承诺未实现能力。

## 4. 封面代理（部署待办，非本轮已实施）

前端报告称平台OSS封面受Referer限制、Vite开发代理可用，建议生产提供/cover-proxy/。这是提交者的验证结果，本轮未请求外网或修改deploy/nginx.conf；需与实际部署权限及上游使用条件确认后由组长实施。

代理验收要点：固定经确认的上游域名/路径，不接受任意URL；仅处理必要只读资源；不转发本站Authorization/Cookie；明确TLS/SNI、缓存和错误行为。不得把开发代理通过写成正式域名已通过。生产实测HTTP状态/Content-Type/合法封面、异常路径及无凭证泄露后，前端再切实际代理前缀。

.workbuddy工作日志在本地可见前端分支被跟踪，本Shared当前没有该跟踪路径；后续仅对具体路径取消跟踪并保留本地，不全仓重建索引。本轮没有执行git rm或任何暂存。

## 5. 发布与回滚边界

组长在审核后的真实提交上构建/发布，不自动push/deploy。先备份和迁移，再启动兼容该Schema的代码，验证health/ready与真实业务授权；有状态写入/审计/模型故障按场景验收。

回滚应用不自动回滚数据库；含新增列的兼容迁移允许旧消费者暂时忽略，但不能随便删列/旧数据。审计是否本期持久化、是否接受延期须明确验收，不能只用文本日志假称达标。日志只记最小安全元信息和request_id，不留完整对话、个人信息或Token。

本页是部署约束与检查单，不说明上述真实环境已验证。当前本轮验证结果见 [修改报告](shared-round1-review-report.md)，跨组依赖与方案见 [协调记录](adr/20261212-shared-round1-reconciliation.md)。
