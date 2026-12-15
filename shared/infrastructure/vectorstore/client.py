"""Milvus Lite / 远程 Milvus 的唯一按需连接入口，不定义业务 Collection。"""

import asyncio
import os
from pathlib import Path
from threading import Lock

from shared.common.exception.errors import ExternalServiceError

_PYMILVUS_IMPORT_URI = "http://127.0.0.1:19530"


def _import_milvus_client(*, local_uri: bool):
    """导入 MilvusClient，避免本地 .db 路径被 pymilvus 的默认连接校验拒绝。

    pymilvus 3.0.4 在导入时用 Config.MILVUS_URI 校验默认连接，只接受 HTTP(S) URL；
    项目为了使用 Milvus Lite，把同名环境变量 MILVUS_URI 设为本地 .db 路径。
    Docker 的 env_file 会把该路径导出到进程环境，导致导入阶段直接抛
    ConnectionConfigException。这里只在导入期间临时换成合法占位 URL
    （python-dotenv 不覆盖已存在的环境变量），导入后恢复原值；实际本地 URI
    仍由 MilvusClient(uri=...) 显式传入。
    """
    if not local_uri:
        from pymilvus import MilvusClient

        return MilvusClient

    previous_uri = os.environ.get("MILVUS_URI")
    os.environ["MILVUS_URI"] = _PYMILVUS_IMPORT_URI
    try:
        from pymilvus import MilvusClient
    finally:
        if previous_uri is None:
            os.environ.pop("MILVUS_URI", None)
        else:
            os.environ["MILVUS_URI"] = previous_uri
    return MilvusClient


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
            local_uri = not uri.startswith(("http://", "https://"))
            factory = self._factory
            if factory is None:
                try:
                    factory = _import_milvus_client(local_uri=local_uri)
                except ImportError as exc:
                    raise VectorStoreError("请安装项目 vector 可选依赖") from exc
            try:
                self._client = factory(
                    uri=uri,
                    token=self.settings.milvus_token.get_secret_value(),
                    timeout=self.settings.milvus_timeout,
                )
            except Exception as exc:
                raise VectorStoreError("Milvus 连接失败；请检查运行环境及配置") from exc
            if self._factory is None and local_uri:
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
