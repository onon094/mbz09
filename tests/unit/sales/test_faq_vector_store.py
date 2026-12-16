"""测试：MilvusFaqStore 在集合未 load（重启后 released）时，查询前会先 load_collection。"""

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
