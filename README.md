# 码帮智教育智能体平台

当前公共代码与使用方法见 [公共协同实现报告](docs/公共协同实现报告.md)，数据结构见 [v0.6](docs/数据库设计_v0.6.md)。

```powershell
python -m pip install -e ".[dev]"
python -m shared.infrastructure.db.init_db
python run.py --reload
```

已有.env不要覆盖。管理员初始化：`python -m scripts.seed_rbac --username 本地账号`，交互输入强口令，不使用默认账号密码。可选向量依赖安装`.[vector]`，本地SQLite、向量目录不提交。

Swagger：`http://127.0.0.1:8000/api/v1/docs`；单模块启动仍用`python -m scripts.run_module sales --port 8002`。公共分支不自动合并业务分支；已合入模块会由公共入口统一装配。

各成员只改本人Context与测试，公共代码/ORM/迁移由组长维护；完整规则见[AGENTS.md](AGENTS.md)。
