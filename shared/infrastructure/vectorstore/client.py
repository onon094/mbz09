"""Milvus Lite / 远程 Milvus 的唯一按需连接入口，不定义业务 Collection。"""

import asyncio
import os
from pathlib import Path
from threading import Lock

from shared.common.exception.errors import ExternalServiceError


class VectorStoreError(ExternalServiceError):
    message = "向量数据库暂时不可用"


class MilvusConnection:
    def __init__(self, settings, *, client_factory=None):
        self.settings, self._factory = settings, client_factory
        self._client = None
        self._local_uri = None
        self._lock = Lock()

    def get_client(self):
        with self._lock:
            if self._client is not None:
                return self._client
            uri = self.settings.milvus_uri
            if not uri:
                raise VectorStoreError("尚未配置 MILVUS_URI")
            if not uri.startswith(("http://", "https://")):
                if "://" in uri:
                    raise VectorStoreError("MILVUS_URI 地址格式无效")
                path = Path(uri).expanduser().resolve()
                path.parent.mkdir(parents=True, exist_ok=True)
                uri = str(path)
            factory = self._factory
            if factory is None:
                # pymilvus 导入会按远程 HTTP URL 校验 env 中的 MILVUS_URI，
                # Docker env_file 注入本地路径（如 ./data/vector.db）时需临时隔离。
                raw_env_uri = os.environ.get("MILVUS_URI", "")
                masked_env_uri = (
                    os.environ.pop("MILVUS_URI", None)
                    if raw_env_uri and not raw_env_uri.startswith(("http://", "https://"))
                    else None
                )
                try:
                    from pymilvus import MilvusClient

                    factory = MilvusClient
                except ImportError as exc:
                    raise VectorStoreError("请安装项目 vector 可选依赖") from exc
                finally:
                    if masked_env_uri is not None:
                        os.environ["MILVUS_URI"] = masked_env_uri
            try:
                self._client = factory(
                    uri=uri,
                    token=self.settings.milvus_token.get_secret_value(),
                    timeout=self.settings.milvus_timeout,
                )
            except Exception as exc:
                raise VectorStoreError("Milvus 连接失败；请检查运行环境及配置") from exc
            if self._factory is None and not uri.startswith(("http://", "https://")):
                self._local_uri = uri
            return self._client

    async def aget_client(self):
        return await asyncio.to_thread(self.get_client)

    def close(self):
        with self._lock:
            if self._client is not None:
                client, local_uri = self._client, self._local_uri
                self._client, self._local_uri = None, None
                try:
                    try:
                        client.close()
                    finally:
                        if local_uri is not None:
                            # SDK 3.0.4 close 不释放 Lite 3.2.2 的指定路径服务/文件锁。
                            from milvus_lite.server_manager import server_manager_instance

                            server_manager_instance.release_server(local_uri)
                except Exception as exc:
                    raise VectorStoreError("Milvus 资源释放失败") from exc

    async def aclose(self):
        await asyncio.to_thread(self.close)
