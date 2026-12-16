"""测试：B-4 模块运行时对象缓存在 app.state 上（整个进程共用一份）。"""

from types import SimpleNamespace

from contexts.sales_assistant.interface.dependencies import get_sales_runtime


def test_sales_runtime_is_cached_on_app_state():
    """同一 app.state 连续取两次 runtime，拿到的是同一份对象（锁/连接标记才能共用）。"""
    app_state = SimpleNamespace()
    request = SimpleNamespace(app=SimpleNamespace(state=app_state))
    settings = SimpleNamespace(
        course_api_base_url="",
        embedding_api_key=None,
        embedding_model="",
        embedding_base_url="",
        embedding_dim=8,
        embedding_timeout=1,
    )
    cache = SimpleNamespace()
    course_http = object()
    vectorstore = object()

    first = get_sales_runtime(request, course_http, cache, settings, vectorstore)
    second = get_sales_runtime(request, course_http, cache, settings, vectorstore)

    assert first is second
    assert first["course_catalog"] is second["course_catalog"]
    assert first["faq_retriever"] is second["faq_retriever"]
