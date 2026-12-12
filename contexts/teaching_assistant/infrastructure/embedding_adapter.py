"""线上 OpenAI 兼容 Embedding API 适配器。"""

from openai import AsyncOpenAI

from shared.common.exception.errors import UpstreamError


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
        client: AsyncOpenAI | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self._model = model
        self._dimensions = dimensions
        self._timeout = timeout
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
        kwargs: dict[str, object] = {"model": self._model, "input": texts}
        if self._dimensions and self._dimensions > 0:
            kwargs["dimensions"] = self._dimensions
        try:
            resp = await client.embeddings.create(**kwargs)
        except Exception as exc:
            raise UpstreamError("Embedding 服务调用失败") from exc
        ordered = sorted(resp.data, key=lambda item: item.index)
        return [list(item.embedding) for item in ordered]

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self.embed_texts([text])
        if not vectors:
            raise UpstreamError("Embedding 返回结果为空")
        return vectors[0]
