"""线上 OpenAI 兼容 Embedding API 适配器（销售助手专用）。

为什么单独写一个：
- 销售助手要和聊天模型用不同的 key/模型（配置字段是 Settings.embedding_*），
  不要复用聊天 LLM 的 key；
- 国内兼容接口（如 DashScope text-embedding-v3/v4）单次 input 最多 10 条，
  超过会 400。这里强制按 10 条一批调用，避免 FAQ 重建时整批失败。

零基础说明：
- 这个类只做一件事：把文字列表发给 Embedding 接口，换回向量列表。
- 它实现了 domain/ports.py 里的 EmbeddingPort（有 embed_texts / embed_query 两个方法）。
"""

from openai import AsyncOpenAI

from shared.common.exception.errors import UpstreamError
from shared.infrastructure.llm.usage import record_response_usage


class OpenAICompatibleEmbeddingAdapter:
    """调用线上兼容接口生成文本向量；缺少配置或调用失败时抛 UpstreamError。"""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        dimensions: int | None = None,
        timeout: float = 30.0,
        batch_size: int = 10,
        client: AsyncOpenAI | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._dimensions = dimensions
        self._timeout = timeout
        # 兼容国内接口的硬限制：单次最多 10 条；配置写大了也自动收敛到 10。
        self._batch_size = max(1, min(int(batch_size), 10))
        self._client = client

    def _get_client(self) -> AsyncOpenAI:
        """第一次用到时才创建客户端（懒创建），并检查必需配置。"""
        if self._client is not None:
            return self._client
        if not self._api_key or not self._model:
            raise UpstreamError("尚未配置 Embedding API Key 或模型名")
        self._client = AsyncOpenAI(
            api_key=self._api_key,
            base_url=self._base_url or None,
            timeout=self._timeout,
            max_retries=1,
        )
        return self._client

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """把一批文字变成向量；内部按 batch_size（最多 10）分批调用。"""
        if not texts:
            return []
        client = self._get_client()
        all_vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            kwargs: dict[str, object] = {"model": self._model, "input": batch}
            if self._dimensions and self._dimensions > 0:
                kwargs["dimensions"] = self._dimensions
            try:
                resp = await client.embeddings.create(**kwargs)
            except Exception as exc:
                raise UpstreamError("Embedding 服务调用失败") from exc
            # 向量化也消耗 token，一并计入后台用量统计（kind=embedding，来源 sales）。
            record_response_usage(
                resp, model=self._model, source="sales", kind="embedding"
            )
            # 接口返回顺序可能不固定，按 index 排回与 input 一致。
            ordered = sorted(resp.data, key=lambda item: item.index)
            if len(ordered) != len(batch):
                raise UpstreamError("Embedding 返回向量数量不匹配")
            all_vectors.extend(list(item.embedding) for item in ordered)
        return all_vectors

    async def embed_query(self, text: str) -> list[float]:
        """把用户的查询文字变成向量（复用 embed_texts，取第一条）。"""
        vectors = await self.embed_texts([text])
        if not vectors:
            raise UpstreamError("Embedding 返回结果为空")
        return vectors[0]
