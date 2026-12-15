# 码帮智教育智能体平台

当前公共代码与使用方法见 [公共协同实现报告](docs/公共协同实现报告.md)，数据结构见 [v0.6](docs/数据库设计_v0.6.md)。

```powershell
python -m pip install -e ".[dev]"
python -m shared.infrastructure.db.init_db
python run.py --reload
```

已有.env不要覆盖。管理员初始化：`python -m scripts.seed_rbac --username 本地账号`，交互输入强口令，不使用默认账号密码。可选向量依赖安装`.[vector]`，本地SQLite、向量目录不提交。

Swagger：`http://127.0.0.1:8000/api/v1/docs`；单模块启动仍用`python -m scripts.run_module sales --port 8002`。公共分支不自动合并业务分支；已合入模块会由公共入口统一装配。

管理后台是**独立应用**（不在主站 SPA 里，也不走主站路由）。它有自己的端口和登录态，需要单独起：

```bash
python scripts/admin_portal.py            # 默认 http://127.0.0.1:5180/ ，/api 反代到 8000
python scripts/admin_portal.py --port 5181 --api http://127.0.0.1:8000
```

门户只读取 `admin/dist` 的构建产物。后台前端源码位于 `admin/`，修改后进入该目录执行 `npm install && npm run build`。主站里 `/admin` 只是一个入口页，按钮跳到这里；旧的 `/admin/leads`、`/admin/questions` 等站内后台链接已随旧后台页面一起下线。本地联调后台账号需 `.env` 设 `LOCAL_LOGIN_ENABLED=true`，生产以老师平台身份为准。

服务器 Milvus（替代 Milvus Lite）和 5180 管理后台公网入口的升级步骤见 [Milvus服务器部署与后台公网发布](docs/Milvus服务器部署与后台公网发布.md)。

各成员只改本人Context与测试，公共代码/ORM/迁移由组长维护；完整规则见[AGENTS.md](AGENTS.md)。
