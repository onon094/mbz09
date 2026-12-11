# 决策：清理未使用的 Shared LLM 旧接口

状态：按本次组长“简化并删除多余代码”的指令执行。

背景：业务 Context 尚未接入旧 LLMPort；旧符号仅在 LLM 自身、公共应用装配和 Shared 测试中出现。
上一轮只简化默认路径，仍留下 Fake、结构化输出和旧兼容包装，不符合短周期开发目标。

决策：
- 统一使用 invoke_llm(messages, temperature=None) / ainvoke_llm(messages, temperature=None)，返回 str。
- 保留 LLMClient、get_llm_client、close_llm_client 及 API get_llm 依赖。
- 删除 fake.py、structured.py、base.py、旧类型、chat/stream/generate、工厂和适配器别名。
- 应用直接构造 LLMClient(settings=...)；Key/URL/Model 决定真实服务，不增加供应商字段。
- 删除未使用的 LLM_PROVIDER、LLM_MAX_CONCURRENCY 配置定义；已存在的本机 .env 不改写。
- 更新已撤销功能对应的 Shared 用例，保留真实调用的成功、上下文、重试、超时、安全异常和关闭测试；
  不删除测试文件，不修改 Context 或根测试配置。

兼容性：这是旧导出符号的移除；仓库内调用点已检查并同步。
仓库外如果引用旧符号，需要改用统一文本调用接口，不能继续沿用旧类型或流式接口。
不恢复供应商工厂、统一 Agent 流程或生产 Fake 框架。

验证：相关测试集合 39 项通过，未运行全项目回归，也未额外调用真实模型。

## 2026-12-11 补充

本轮组长任务明确要求满足已有 SSE 需求，因此在同一个客户端中新增 astream_llm/LLMClient.astream，提供基础文本增量、取消及连接释放。未恢复旧 stream 方法/旧请求响应类型，不实现 SSE 协议或 Agent 工具循环。旧的“无流式包装”描述仅对应此前清理阶段，当前契约以 Shared 指南为准。

模型配置继续按需验证，未配 Key 不阻断无关模块（含正确配置身份/数据库安全项的生产环境）；实际调用明确失败。根公共测试配置本轮已获组长授权改为隔离 SQLite。
