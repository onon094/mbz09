"""线上 OpenAI 兼容 Embedding API 适配器。"""

from openai import AsyncOpenAI

from shared.common.exception.errors import UpstreamError
from shared.infrastructure.llm.usage import record_response_usage


class OpenAICompatibleEmbeddingAdapter:
    """调用线上兼容接口生成文本向量；缺少配置时在调用处明确报错。"""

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
        # 兼容多数国内兼容接口的硬限制：单次 input 不能超过 10 条
        # （实测 text-embedding-v4 传 16 会返回 400 InvalidParameter: batch size invalid）。
        # 这里做上限收敛，避免上游配置写大后整条知识库重建直接失败。
        self._batch_size = max(1, min(int(batch_size), 10))
        self._client = client

    def _get_client(self) -> AsyncOpenAI:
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
            # 向量化同样消耗 token，一并计入后台用量统计（kind=embedding）。
            record_response_usage(
                resp, model=self._model, source="teaching", kind="embedding"
            )
            ordered = sorted(resp.data, key=lambda item: item.index)
            if len(ordered) != len(batch):
                raise UpstreamError("Embedding 返回向量数量不匹配")
            all_vectors.extend(list(item.embedding) for item in ordered)
        return all_vectors

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self.embed_texts([text])
        if not vectors:
            raise UpstreamError("Embedding 返回结果为空")
        return vectors[0]
