"""测试：课程目录适配器（mock 读文件 + 真实适配器回落兜底树 + 真实接口的请求方式与字段解析）。"""

from contexts.sales_assistant.infrastructure import course_adapter
from contexts.sales_assistant.infrastructure.course_adapter import (
    CourseApiAdapter,
    MockCourseCatalogAdapter,
    _clean_html,
    _format_duration,
)


async def test_mock_adapter_loads_levels_and_courses():
    """mock 适配器能从 data/mock_courses.json 读出分类和课程（数据与真实接口同步）。"""
    adapter = MockCourseCatalogAdapter()

    level1 = await adapter.get_level1()
    # 一级方向固定 4 个
    assert {item.name for item in level1} == {"人工智能", "前端开发", "后端开发", "数据库开发"}

    # 后端开发下有 5 个二级岗位
    be = next(item for item in level1 if item.name == "后端开发")
    level2 = await adapter.get_level2(be.id)
    assert {item.name for item in level2} == {
        "Java基础",
        "JavaEE",
        "框架技术",
        "操作系统与架构设计",
        "实战项目",
    }

    # 能按二级岗位读到课程
    courses = await adapter.get_courses(level2[0].id)
    assert courses
    assert courses[0].name


async def test_mock_adapter_unknown_returns_empty():
    """不存在的分类 / 课程返回空列表，不报错。"""
    adapter = MockCourseCatalogAdapter()
    assert await adapter.get_level2("不存在") == []
    assert await adapter.get_courses("不存在") == []


async def test_mock_adapter_can_query_by_level1():
    """只传一级方向 id 时：返回该方向下所有岗位的课程。"""
    adapter = MockCourseCatalogAdapter()
    level1 = await adapter.get_level1()
    ai = next(item for item in level1 if item.name == "人工智能")

    courses = await adapter.get_courses(None, ai.id)
    assert courses
    assert all(course.name for course in courses)


async def test_real_adapter_falls_back_to_tree():
    """真实适配器（接口待确认）当前回落内置兜底树。"""
    adapter = CourseApiAdapter()
    level1 = await adapter.get_level1()
    assert [item.id for item in level1] == ["ai", "fe", "be", "db"]
    assert await adapter.get_courses("be_java") == []


# ---------- 真实接口适配器：请求方式与字段解析（不联网，用假的 HTTP 客户端） ----------

# 一条按真实接口格式造的“课程”数据（字段名和真实接口一致）
_SAMPLE_COURSE = {
    "title": "JavaSE 第一部分",
    "subjectId": "1934275036285415426",  # 属于哪个二级岗位（用于按岗位过滤）
    "subjectParentId": "1934275035996008450",  # 属于哪个一级方向（FR-002 要携带一级分类 id）
    "description": "<p>&nbsp;&nbsp;本阶段是Java的入门阶段，<b>重要</b>内容。</p>",
    "cover": "https://example.com/cover.png",
    "duration": 34026.0,  # 单位是秒
    "price": 0.0,  # 接口还会返回价格，但我们的 Course 对象不接收它
}


class FakeHttpClient:
    """假的 HTTP 客户端：不联网，只记住“被调用了什么”，并返回预设的数据。"""

    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []  # 记下每一次调用的（地址, 关键字参数）

    async def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.error is not None:
            raise self.error
        return self.response

    async def get(self, url, **kwargs):
        raise AssertionError("get_courses 不应该调用 get 接口")


class PagedHttpClient:
    """按调用顺序返回不同响应的假客户端，用来测试“分页翻页”。"""

    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    async def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        result = self.responses[len(self.calls) - 1]
        if isinstance(result, Exception):
            raise result
        return result

    async def get(self, url, **kwargs):
        raise AssertionError("get_courses 不应该调用 get 接口")


async def test_real_adapter_sends_level_ids_and_filters_by_subject_id():
    """FR-002：请求体携带二级 + 一级分类 id（接口清单第 6 行），并按岗位过滤。"""
    other = dict(_SAMPLE_COURSE, title="别的课程", subjectId="other-id")
    client = FakeHttpClient(
        response={"success": True, "data": {"total": 2, "items": [_SAMPLE_COURSE, other]}}
    )

    courses = await CourseApiAdapter(client).get_courses(
        "1934275036285415426", "1934275035996008450"
    )

    url, kwargs = client.calls[0]
    # 地址最后一段固定是 undefined（把分类 id 放路径里接口会返回 0 条）
    assert url.endswith("/eduservice/coursefront/getFrontCourseList/1/50/undefined")
    # 请求体要带上二级 subjectId + 一级 subjectParentId（FR-002 核心要求）
    assert kwargs["json"] == {
        "subjectId": "1934275036285415426",
        "subjectParentId": "1934275035996008450",
    }
    # 只返回属于当前岗位的课程，别的岗位被过滤掉
    assert [course.name for course in courses] == ["JavaSE 第一部分"]


async def test_real_adapter_queries_by_level1_only():
    """只传一级分类 id 时：subjectId 传空字符串，查该一级方向下的课程（清单第 4 行）。"""
    client = FakeHttpClient(
        response={"success": True, "data": {"total": 1, "items": [_SAMPLE_COURSE]}}
    )

    courses = await CourseApiAdapter(client).get_courses(None, "1934275035996008450")

    _, kwargs = client.calls[0]
    assert kwargs["json"] == {
        "subjectId": "",
        "subjectParentId": "1934275035996008450",
    }
    assert [course.name for course in courses] == ["JavaSE 第一部分"]


async def test_course_list_post_opts_in_to_retry():
    """N-04：课程列表是只查不改的 POST，显式告诉 HTTP 客户端“可以重试一次”。"""
    client = FakeHttpClient(
        response={"success": True, "data": {"total": 1, "items": [_SAMPLE_COURSE]}}
    )

    await CourseApiAdapter(client).get_courses("1934275036285415426", "1934275035996008450")

    _, kwargs = client.calls[0]
    assert kwargs["retry"] is True


# ---------- 分页：单分类超过 50 门时按 hasNext 拉全 ----------


async def test_real_adapter_fetches_all_pages_when_has_next():
    """接口返回 hasNext=true 时继续拉第 2 页，把所有页的课程合并返回。"""
    page1 = dict(_SAMPLE_COURSE, title="第一页课程")
    page2 = dict(_SAMPLE_COURSE, title="第二页课程")
    client = PagedHttpClient(
        [
            {
                "success": True,
                "data": {"items": [page1], "hasNext": True, "current": 1, "pages": 2, "total": 2},
            },
            {
                "success": True,
                "data": {"items": [page2], "hasNext": False, "current": 2, "pages": 2, "total": 2},
            },
        ]
    )

    courses = await CourseApiAdapter(client).get_courses("1934275036285415426", "1934275035996008450")

    assert [course.name for course in courses] == ["第一页课程", "第二页课程"]
    assert len(client.calls) == 2
    assert client.calls[0][0].endswith("/getFrontCourseList/1/50/undefined")
    assert client.calls[1][0].endswith("/getFrontCourseList/2/50/undefined")


async def test_real_adapter_stops_when_page_is_empty_even_if_has_next():
    """某页是空的：即使接口说 hasNext=true 也停，防止死循环。"""
    client = PagedHttpClient(
        [
            {
                "success": True,
                "data": {"items": [dict(_SAMPLE_COURSE, title="第一页课程")], "hasNext": True},
            },
            {"success": True, "data": {"items": [], "hasNext": True}},
        ]
    )

    courses = await CourseApiAdapter(client).get_courses("1934275036285415426", "1934275035996008450")

    assert [course.name for course in courses] == ["第一页课程"]
    assert len(client.calls) == 2


async def test_real_adapter_keeps_first_page_when_later_page_fails():
    """后面某一页失败（重试后仍失败）时，保留前面已经拿到的课程，不再整段丢弃。"""
    client = PagedHttpClient(
        [
            {
                "success": True,
                "data": {"items": [dict(_SAMPLE_COURSE, title="第一页课程")], "hasNext": True},
            },
            RuntimeError("第 2 页接口超时"),
        ]
    )

    courses = await CourseApiAdapter(client).get_courses("1934275036285415426", "1934275035996008450")

    assert [course.name for course in courses] == ["第一页课程"]
    assert len(client.calls) == 2


async def test_real_adapter_single_page_without_has_next():
    """接口没有 hasNext（老格式/测试数据）时只请求第 1 页，不会死循环。"""
    client = FakeHttpClient(response={"success": True, "data": {"items": [_SAMPLE_COURSE]}})

    await CourseApiAdapter(client).get_courses("1934275036285415426", "1934275035996008450")

    assert len(client.calls) == 1


async def test_real_adapter_stops_at_max_pages(monkeypatch):
    """接口一直说 hasNext=true 时，最多翻到安全上限就停（防止把请求卡死）。"""
    monkeypatch.setattr(course_adapter, "_MAX_COURSE_PAGES", 2)
    client = PagedHttpClient(
        [
            {
                "success": True,
                "data": {"items": [dict(_SAMPLE_COURSE, title="第1页")], "hasNext": True},
            },
            {
                "success": True,
                "data": {"items": [dict(_SAMPLE_COURSE, title="第2页")], "hasNext": True},
            },
        ]
    )

    courses = await CourseApiAdapter(client).get_courses("1934275036285415426", "1934275035996008450")

    assert [course.name for course in courses] == ["第1页", "第2页"]
    assert len(client.calls) == 2


async def test_real_adapter_maps_api_fields_to_course():
    """接口字段正确转换：title -> name，description -> intro（去掉 HTML），duration -> 时长文字。"""
    client = FakeHttpClient(response={"success": True, "data": {"total": 1, "items": [_SAMPLE_COURSE]}})

    courses = await CourseApiAdapter(client).get_courses("1934275036285415426")

    assert len(courses) == 1
    course = courses[0]
    assert course.name == "JavaSE 第一部分"
    assert course.intro == "本阶段是Java的入门阶段，重要内容。"  # 标签和 &nbsp; 都已去掉
    assert course.cover == "https://example.com/cover.png"
    assert course.duration == "约 9.4 小时"  # 34026 秒


async def test_real_adapter_returns_empty_when_api_fails():
    """接口报错、返回空数据、字段缺失时，都返回空列表，不抛异常。"""
    cases = [
        FakeHttpClient(error=RuntimeError("接口超时")),
        FakeHttpClient(response={"success": False, "data": None}),
        FakeHttpClient(response={"success": True, "data": {"items": []}}),
    ]
    for client in cases:
        assert await CourseApiAdapter(client).get_courses("any-id") == []


async def test_real_adapter_tolerates_missing_fields():
    """接口少了 description / duration 字段时，课程仍然能返回，缺的字段留空。"""
    client = FakeHttpClient(
        response={"success": True, "data": {"items": [{"title": "只有名字", "subjectId": "any-id"}]}}
    )

    courses = await CourseApiAdapter(client).get_courses("any-id")

    assert [(course.name, course.intro, course.duration) for course in courses] == [("只有名字", "", "")]


def test_clean_html_examples():
    """HTML 清洗：去掉标签、还原转义符、合并空格。"""
    assert _clean_html(None) == ""
    assert _clean_html("<p>&nbsp;本阶段&lt;入门&gt;</p>") == "本阶段<入门>"
    assert _clean_html("<p>第一段</p>\n<p>第二段</p>") == "第一段 第二段"


def test_format_duration_examples():
    """时长换算：秒 -> “约 x 小时 / 分钟”，无效数据返回空字符串。"""
    assert _format_duration(36000) == "约 10 小时"
    assert _format_duration(1800) == "约 30 分钟"
    assert _format_duration(30) == "不到 1 分钟"
    assert _format_duration(0) == ""
    assert _format_duration("不是数字") == ""
    assert _format_duration(None) == ""
