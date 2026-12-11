# 部署说明

## 1. 环境划分

| 环境 | 用途 | 数据 | 域名示例 |
| --- | --- | --- | --- |
| dev | 本地开发 | 可随意重置 | localhost |
| staging | 联调验收 | 脱敏副本 | staging.mbz.example.com |
| prod | 生产 | 真实 | mbz.example.com |

各环境差异**只通过环境变量表达**，镜像与代码保持一致。

## 2. 本地启动

```bash
cp .env.example .env          # 填入 LLM_API_KEY 等
docker compose up -d db redis # 只起依赖
pip install -e ".[dev]"
alembic upgrade head
python -m scripts.seed_data
uvicorn api.main:app --reload # http://localhost:8000/api/v1/docs

cd frontend && npm install && npm run dev  # http://localhost:5173
```

或一键起全栈：`docker compose up --build`

## 3. 生产部署拓扑

```
Internet → Nginx (TLS 终止, 静态资源, /api 反代)
             ├── /            → frontend/dist
             └── /api/        → api:8000 (uvicorn, 2~4 worker)
                                  ├── PostgreSQL 16 (主 + 只读副本)
                                  ├── Redis 7 (会话/限流/短期记忆)
                                  └── LLM Provider (外网)
```

## 4. 镜像构建

```bash
docker build -t registry.example.com/mbz-api:$(git rev-parse --short HEAD) .
docker push registry.example.com/mbz-api:$(git rev-parse --short HEAD)
```

要求：

- 生产镜像标签必须为 git commit SHA，禁止使用 `latest`。
- 每个镜像注入构建信息（`APP_VERSION`），健康检查接口需返回该版本。

## 5. 发布流程

```bash
# 1) 迁移（先于应用发布，保持向后兼容）
alembic upgrade head

# 2) 滚动更新
kubectl set image deploy/mbz-api api=registry.example.com/mbz-api:<sha>

# 3) 验证
curl -fsS https://mbz.example.com/api/v1/health
curl -fsS https://mbz.example.com/api/v1/health/ready
```

回滚：`kubectl rollout undo deploy/mbz-api`。
**数据库迁移不随应用自动回滚**，破坏性变更须走两阶段发布。

## 6. 配置清单（生产必填）

| 变量 | 说明 | 备注 |
| --- | --- | --- |
| `APP_ENV` | `prod` | 控制调试与文档暴露 |
| `DEBUG` | `false` | |
| `DATABASE_URL` | 主库连接串 | 走连接池，`pool_size` 按并发调 |
| `REDIS_URL` | 缓存 | |
| `LLM_API_KEY` | 模型密钥 | 用 KMS/Secrets Manager 注入，禁止写进镜像 |
| `LLM_MODEL` | 默认模型 | |
| `CORS_ORIGINS` | 前端域名白名单 | 不可用 `*` |
| `LOG_FORMAT` | `json` | 便于采集 |

## 7. 安全基线

- 生产环境关闭 `/docs` 与 `/openapi.json`（或加内网限制）。
- Nginx 强制 HTTPS，开启 HSTS。
- 容器以非 root 运行（Dockerfile 已建 `appuser`），根文件系统只读。
- 密钥轮换周期 ≤ 90 天；日志中禁止打印 token、手机号、身份证号。
- 依赖漏洞扫描（pip-audit / npm audit）纳入 CI，高危阻断合并。

## 8. 可观测与告警

| 指标 | 阈值 | 动作 |
| --- | --- | --- |
| `/health/ready` 失败 | 连续 3 次 | 摘除实例 |
| 5xx 比例 | > 1% 持续 5min | 告警 |
| P95 延迟 | > 3s 持续 10min | 告警 |
| LLM 上游错误率 | > 5% | 告警 + 降级到备用模型 |
| 数据库连接池使用率 | > 85% | 扩容或排查慢查询 |

日志：`request_id` 贯穿，可按 `request_id` 串联一次请求的全部日志与下游调用。

## 9. 容量与成本

- 单实例 2C4G 可承载约 200 QPS 的轻量读请求；LLM 类接口按 token 成本单独估算。
- 会话记忆写 Redis 而非数据库，避免高频写放大。
- 向量检索初期可用 pgvector，规模上来自建或托管向量库。
