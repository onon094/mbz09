"""测试：MilvusFaqStore 在集合未 load（重启后 released）时，查询/搜索前会先 load_collection。"""

from contexts.sales_assistant.infrastructure.faq_vector_store import MilvusFaqStore


class FakeSettings:
    milvus_uri = "./data/vector.db"


class FakeClient:
    """假 MilvusClient：记录 load 次数；未 load 就 query 时像真实 Milvus 一样报错。"""

    def __init__(self):
        self.loaded = False
        self.load_calls = 0
        self.rows = [
            {"faq_id": "f1", "built_at": "2026-12-15T00:00:00Z"},
            {"faq_id": "f2", "built_at": "2026-12-15T00:00:01Z"},
        ]

    def has_collection(self, name):
        return True

    def get_load_state(self, name):
        return {"state": "Loaded" if self.loaded else "released"}

    def load_collection(self, name):
        self.load_calls += 1
        self.loaded = True

    def get_collection_stats(self, name):
        return {"row_count": len(self.rows)}

    def query(self, **kwargs):
        if not self.loaded:
            raise RuntimeError("MilvusException 101: call load() before query")
        return list(self.rows)


class FakeConnection:
    def __init__(self):
        self.settings = FakeSettings()
        self.client = FakeClient()

    async def aget_client(self):
        return self.client


async def test_count_loads_collection_before_stats():
    conn = FakeConnection()
    store = MilvusFaqStore(conn, embedding_dim=4)

    assert await store.count() == 2
    assert conn.client.load_calls == 1


async def test_last_built_at_loads_collection_before_query():
    conn = FakeConnection()
    store = MilvusFaqStore(conn, embedding_dim=4)

    assert await store.last_built_at() == "2026-12-15T00:00:01Z"
    assert conn.client.load_calls == 1


async def test_existing_ids_loads_collection_before_query():
    conn = FakeConnection()
    store = MilvusFaqStore(conn, embedding_dim=4)

    assert await store.existing_ids() == ["f1", "f2"]
    assert conn.client.load_calls == 1


# ---------- 第四轮整改：Milvus 重启后，搜索失败会自动重新 load 再搜 ----------


class _RestartFakeClient:
    """模拟“进程内已加载过，但 Milvus 被重启后集合 released”的客户端。"""

    def __init__(self):
        self.loaded = False
        self.search_calls = 0

    def has_collection(self, name):
        return True

    def get_load_state(self, name):
        return {"state": "Loaded" if self.loaded else "NotLoad"}

    def load_collection(self, name):
        self.loaded = True

    def search(self, **kwargs):
        self.search_calls += 1
        if not self.loaded:
            raise RuntimeError("collection released")
        return [
            [
                {
                    "entity": {"faq_id": "f1", "question": "学费多少", "answer": "12800 元"},
                    "distance": 0.9,
                }
            ]
        ]


def test_search_reloads_collection_after_restart():
    """进程内标记“已加载”，但 Milvus 重启过：第一次 search 失败后自动 load 再搜。"""
    store = MilvusFaqStore(connection=object(), embedding_dim=8)
    # 模拟“之前加载过，之后 Milvus 重启把集合变成 released”
    store._collection_loaded = True
    client = _RestartFakeClient()

    results = store._search_sync(client, [0.1] * 8, top_k=3)

    assert client.search_calls == 2          # 第一次失败 + 重新 load 后再搜一次
    assert client.loaded is True             # 重试时真的执行了 load
    assert store._collection_loaded is True  # 成功后标记恢复为“已加载”
    assert len(results) == 1
    assert results[0].answer == "12800 元"
