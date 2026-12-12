"""智能助教集成测试局部夹具（不改动根 conftest.py）。"""

import os

import pytest


@pytest.fixture
def isolate_process_environ():
    """在触发 pymilvus（内部调用 load_dotenv）前后快照并还原进程环境变量。"""
    snapshot = dict(os.environ)
    try:
        yield
    finally:
        for key in list(os.environ):
            if key not in snapshot:
                os.environ.pop(key, None)
        for key, value in snapshot.items():
            os.environ[key] = value
