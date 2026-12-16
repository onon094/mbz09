"""sales 领域自己的异常。

为什么单独放一个文件：
- 按分层规约（AGENTS.md 第 4 节），应用层（application）只能依赖领域（domain），
  不能去 import 基础设施（infrastructure）里的实现，也不能 import shared 的异常类。
- 所以「FAQ 重建失败」这类业务错误，用领域自己的异常来表示；
  到了 interface（路由）层，再把它翻译成 HTTP 状态码（502）。
"""


class FaqRebuildError(Exception):
    """FAQ 向量库重建失败。

    什么时候抛：
    - 还没配置 Embedding（EMBEDDING_API_KEY / MODEL / BASE_URL）；
    - 读不到 faq.md 文件。

    谁处理：
    - 应用层抛它；
    - interface 层捕获后转成 502（UPSTREAM_ERROR），让前端拿到正确的错误码。
    """


class LlmUnavailable(Exception):
    """LLM 调用失败（重试后仍失败）时抛出的内部信号，让 chat 返回降级话术。

    N-05：这个异常以前定义在 application 层，现在按分层挪到领域层（本文件）。
    """
