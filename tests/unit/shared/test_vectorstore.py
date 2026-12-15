import os
import sys
import types
from unittest.mock import Mock

import pytest

from shared.infrastructure.config.settings import Settings
from shared.infrastructure.vectorstore import MilvusConnection, VectorStoreError


def test_lazy_local_remote_and_close(tmp_path):
    fake = Mock()
    factory = Mock(return_value=fake)
    local = MilvusConnection(
        Settings(_env_file=None, milvus_uri=str(tmp_path / "v.db")), client_factory=factory
    )
    factory.assert_not_called()
    assert local.get_client() is local.get_client() is fake
    factory.assert_called_once()
    local.close()
    fake.close.assert_called_once()
    remote = MilvusConnection(
        Settings(_env_file=None, milvus_uri="http://milvus.test:19530", milvus_token="secret"),
        client_factory=factory,
    )
    remote.get_client()
    assert factory.call_args.kwargs["uri"] == "http://milvus.test:19530"
    remote.close()


async def test_unconfigured_or_failed_vector_does_not_initialize(tmp_path):
    empty = MilvusConnection(Settings(_env_file=None, milvus_uri=""))
    with pytest.raises(VectorStoreError):
        await empty.aget_client()
    fail = MilvusConnection(
        Settings(_env_file=None, milvus_uri=str(tmp_path / "v.db")),
        client_factory=Mock(side_effect=RuntimeError("private-token")),
    )
    with pytest.raises(VectorStoreError) as error:
        fail.get_client()
    assert "private-token" not in str(error.value)


def test_close_failure_is_safe(tmp_path):
    fake = Mock()
    fake.close.side_effect = RuntimeError("private-token")
    connection = MilvusConnection(
        Settings(_env_file=None, milvus_uri=str(tmp_path / "v.db")),
        client_factory=Mock(return_value=fake),
    )
    connection.get_client()
    with pytest.raises(VectorStoreError) as error:
        connection.close()
    assert "private-token" not in str(error.value)
    connection.close()  # 幂等关闭，不重新抛同一个已释放引用的错误。


def test_local_uri_import_does_not_expose_path_to_pymilvus(tmp_path, monkeypatch):
    """pymilvus 导入时不能看到项目里的本地 .db 路径，否则默认连接校验直接失败。"""
    seen = {}

    class FakeMilvusClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    fake_module = types.ModuleType("pymilvus")

    def fake_getattr(name):
        if name == "MilvusClient":
            seen["uri_at_import"] = os.environ.get("MILVUS_URI")
            return FakeMilvusClient
        raise AttributeError(name)

    fake_module.__getattr__ = fake_getattr
    monkeypatch.setitem(sys.modules, "pymilvus", fake_module)
    monkeypatch.setenv("MILVUS_URI", "./data/vector.db")

    connection = MilvusConnection(
        Settings(_env_file=None, milvus_uri=str(tmp_path / "v.db"))
    )
    client = connection.get_client()

    assert seen["uri_at_import"] == "http://127.0.0.1:19530"
    assert client.kwargs["uri"] == str((tmp_path / "v.db").resolve())
    assert os.environ["MILVUS_URI"] == "./data/vector.db"
