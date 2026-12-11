# 端到端测试

针对已部署的环境（或 docker-compose 起的完整栈）做黑盒验证。

建议工具：

- **API 级**：`pytest` + `httpx`，覆盖关键业务链路（登录 → 出题 → 作答 → 批改 → 看学情）。
- **UI 级**：Playwright，覆盖主线用户流程。

约定：

- 用例前置数据通过 `scripts/seed_data.py` 准备，不依赖人工操作。
- 标记 `@pytest.mark.e2e`，默认不进 CI 主流程，由发布流水线触发。
- 目标环境地址从 `E2E_BASE_URL` 读取。
