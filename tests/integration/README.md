# 集成测试

需要真实 PostgreSQL / Redis。用例放在本目录，文件命名 `test_*.py`。

约定：

- 每个 module 使用独立 schema 或事务回滚，避免相互污染。
- 标记 `@pytest.mark.integration`，本地可 `pytest -m "not integration"` 跳过。
- 数据库连接串从 `DATABASE_URL` 读取（CI 已注入 `mabangzhi_test`）。
