"""线上 Rerank HTTP 适配器（支持 Jina / SiliconFlow / 百炼兼容格式）。"""

import httpx

from contexts.teaching_assistant.domain.models import RetrievedChunk
from shared.common.exception.errors import UpstreamError


class HttpRerankAdapter:
    """调用远程 Rerank 接口对候选片段精排；未配置时退回原有顺序。"""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._http_client = http_client

    async def rerank(
        self,
        query: str,
        candidates: list[RetrievedChunk],
        *,
        top_k: int,
    ) -> list[RetrievedChunk]:
        if not candidates:
            return []
        if not self._base_url or not self._model or not self._api_key:
            return candidates[:top_k]

        documents = [c.chunk.content for c in candidates]
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "query": query,
            "documents": documents,
            "top_n": min(top_k, len(candidates)),
            "return_documents": False,
        }
        try:
            if self._http_client is not None:
                resp = await self._http_client.post(
                    self._base_url,
                    json=payload,
                    headers=headers,
                    timeout=self._timeout,
                )
            else:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(self._base_url, json=payload, headers=headers)
            resp.raise_for_status()
            body = resp.json()
        except Exception as exc:
            raise UpstreamError("Rerank 服务调用失败") from exc

        raw_results = body.get("results") or body.get("output", {}).get("results") or []
        scored: list[RetrievedChunk] = []
        seen_indices: set[int] = set()
        for item in raw_results:
            idx = int(item["index"])
            if not (0 <= idx < len(candidates)) or idx in seen_indices:
                continue
            seen_indices.add(idx)
            score = float(item.get("relevance_score", 0.0))
            base = candidates[idx]
            scored.append(
                RetrievedChunk(
                    chunk=base.chunk,
                    vector_score=base.vector_score,
                    bm25_score=base.bm25_score,
                    rrf_score=base.rrf_score,
                    rerank_score=score,
                )
            )
        scored.sort(key=lambda item: item.rerank_score or 0.0, reverse=True)
        return scored[:top_k] if scored else candidates[:top_k]
