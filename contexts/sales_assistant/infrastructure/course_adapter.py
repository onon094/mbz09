"""课程目录适配器：实现 CourseCatalogPort，提供“真实接口”和“本地 mock”两套实现。

开发 / 测试用 MockCourseCatalogAdapter（读 data/mock_courses.json，不联网）；
联调 / 上线用 CourseApiAdapter（调外部课程接口，失败时回落内置兜底树）。
"""

import asyncio
import html
import json
import logging
import re
from dataclasses import asdict
from pathlib import Path

from contexts.sales_assistant.domain import classifier_tree
from contexts.sales_assistant.domain.ports import Category, Course, CourseCatalogPort
from shared.infrastructure.http.client import HTTPClient

# 数据目录：本文件在 infrastructure/ 下，向上一级就是 contexts/sales_assistant
_DATA_DIR = Path(__file__).resolve().parents[1] / "data"

# 课程接口的基础地址（默认值）。N-01：真正生效的是配置 Settings.course_api_base_url，
# 由组合根（interface/dependencies.py）读出来注入；这里只当作「配置没填时的兜底默认值」，
# 保证本地不配也能用，而测试/预发环境通过配置就能切换地址、不用改代码。
_DEFAULT_BASE_URL = "https://www.mbz-edu.cn"

# 课程列表接口的“路径”（2026-12-12 实测确认，不需要登录）。
# 路径里的 1/50 表示“第 1 页，每页 50 门”（单个二级分类下目前最多 22 门，够用）。
# 最后一段固定写 "undefined"，真正的筛选条件要放在请求体里（见 get_courses）
_COURSE_LIST_PATH = "/eduservice/coursefront/getFrontCourseList/1/50/undefined"

# 匹配 HTML 标签的正则，例如 "<p>"、"</p>"、"<br/>"
_HTML_TAG_PATTERN = re.compile(r"<[^>]+>")

logger = logging.getLogger(__name__)


def _clean_html(html_text) -> str:
    """把接口返回的 HTML 简介变成干净的纯文字。

    例："<p>&nbsp;本阶段是 Java 入门</p>" -> "本阶段是 Java 入门"

    为什么要这一步：接口的 description 字段是网页代码（带标签），
    直接交给大模型或前端都不合适，所以先把标签去掉。

    参数：
        html_text 接口返回的简介（可能是字符串，也可能是空）
    返回：
        去掉标签、去掉多余空格后的纯文字；没有内容时返回空字符串
    """
    if not html_text:
        return ""

    text = str(html_text)
    # 第 1 步：删掉所有 HTML 标签，例如 <p>、</p>、<br/>
    # （先删标签、再还原转义符：这样简介里写的 "&lt;" 不会被误当成标签删掉）
    text = _HTML_TAG_PATTERN.sub("", text)
    # 第 2 步：把 &nbsp; &amp; 这类“网页转义符”还原成真正的字符
    text = html.unescape(text)
    # 第 3 步：&nbsp; 还原后会变成一个特殊的“不换行空格”(\xa0)，换成普通空格
    text = text.replace("\xa0", " ")
    # 第 4 步：把连续的空格、换行合并成一个空格，并去掉首尾空格
    return " ".join(text.split())


def _format_duration(seconds) -> str:
    """把接口返回的“秒数”变成人能看懂的时长。

    例：36000 -> "约 10 小时"；34026 -> "约 9.4 小时"；1800 -> "约 30 分钟"

    参数：
        seconds 接口返回的 duration 字段（单位是秒，例如 34026.0）
    返回：
        形如 "约 9.5 小时" 的文字；拿不到有效秒数时返回空字符串
    """
    try:
        total_seconds = float(seconds)
    except (TypeError, ValueError):
        # seconds 是空的，或者不是数字 -> 无法换算
        return ""

    if total_seconds <= 0:
        return ""

    # 先统一换算成“分钟”（一分钟 = 60 秒），四舍五入取整
    total_minutes = round(total_seconds / 60)

    if total_minutes < 1:
        return "不到 1 分钟"

    if total_minutes < 60:
        # 不到 1 小时：用“分钟”表示，否则会出现“约 0 小时”
        return f"约 {total_minutes} 分钟"

    # 满 1 小时：用“小时”表示。一小时 = 60 分钟
    hours = total_minutes / 60
    # 保留 1 位小数，再去掉末尾没用的 "0" 和 "."：9.0 -> "9"，9.5 -> "9.5"
    hours_text = f"{hours:.1f}".rstrip("0").rstrip(".")
    return f"约 {hours_text} 小时"


class MockCourseCatalogAdapter:
    """开发 / 测试用：从 data/mock_courses.json 读本地假数据，完全不联网。"""

    def __init__(self, data_path: Path | None = None) -> None:
        path = data_path or (_DATA_DIR / "mock_courses.json")
        with open(path, encoding="utf-8") as file:
            data = json.load(file)

        # 把 JSON 转成领域对象（字段名和 mock_courses.json 一一对应）
        self._level1 = [Category(**item) for item in data.get("level1", [])]
        self._level2 = {
            key: [Category(**item) for item in items]
            for key, items in data.get("level2", {}).items()
        }
        self._courses = {
            key: [Course(**item) for item in items]
            for key, items in data.get("courses", {}).items()
        }

    async def get_level1(self) -> list[Category]:
        """取一级方向列表。"""
        return list(self._level1)

    async def get_level2(self, parent_id: str) -> list[Category]:
        """取某个一级方向下的二级岗位列表。"""
        return list(self._level2.get(parent_id, []))

    async def get_courses(
        self, level2_id: str | None = None, level1_id: str | None = None
    ) -> list[Course]:
        """取课程列表（本地假数据）。

        参数说明（和真实接口请求体里的两个字段一一对应）：
        - level2_id：二级岗位 id。传了它，就只返回这个岗位的课程；
        - level1_id：一级方向 id。只传它（level2_id 为 None）时，返回这个方向下
          所有二级岗位的课程；
        - 两个都不传：返回全部课程（相当于真实接口传 {}）。
        """
        if level2_id:
            # 选了具体岗位：直接拿这个岗位的课程
            return list(self._courses.get(level2_id, []))

        if level1_id:
            # 只选了一级方向：把这个方向下面所有二级岗位的课程拼起来
            courses: list[Course] = []
            for category in self._level2.get(level1_id, []):
                courses.extend(self._courses.get(category.id, []))
            return courses

        # 一级、二级都没选：返回全部课程
        all_courses: list[Course] = []
        for items in self._courses.values():
            all_courses.extend(items)
        return all_courses


class CourseApiAdapter:
    """联调 / 上线用：调真实课程接口。

    接口来源：《接口清单.xlsx》+ 2026-12-15 实测
    - 分类树：GET /eduservice/subject/getAllSubject（返回一级 + 二级分类，已实测可用）
    - 课程列表：POST /eduservice/coursefront/getFrontCourseList/1/50/undefined
      请求体传 {"subjectId": 二级分类 id, "subjectParentId": 一级分类 id}，按分类过滤课程
      （对应接口清单第 4 / 6 行；两个都不传就是 {} 查全部）。不需要登录。
      返回字段是 title / description / duration / cover / subjectId / subjectParentId。

    接口挂了会回落内置兜底分类树，保证对话不中断（R2 / 可用性）。
    """

    def __init__(self, http_client: HTTPClient | None = None, base_url: str = "") -> None:
        self.http_client = http_client
        # N-01：接口地址优先用「组合根注入的配置」，配置没填时才退回默认值。
        # rstrip("/") 去掉结尾多余的斜杠，避免拼出 "https://xxx//eduservice" 这种双斜杠。
        self._base_url = (base_url or _DEFAULT_BASE_URL).rstrip("/")

    async def _get_subject_tree(self) -> list[dict]:
        """调 getAllSubject 拿完整分类树（一级 + 二级）。"""
        resp = await self.http_client.get(f"{self._base_url}/eduservice/subject/getAllSubject")
        return resp.get("data", {}).get("list", [])

    async def get_level1(self) -> list[Category]:
        """取一级分类（真实接口），失败回落兜底树。"""
        try:
            tree = await self._get_subject_tree()
            if tree:
                return [Category(id=item["id"], name=item["title"]) for item in tree]
        except Exception:
            logger.warning("course_api_get_level1_failed")
        return classifier_tree.get_level1()

    async def get_level2(self, parent_id: str) -> list[Category]:
        """取某个一级分类下的二级岗位（真实接口），失败回落兜底树。"""
        try:
            tree = await self._get_subject_tree()
        except Exception:
            logger.warning("course_api_get_level2_failed")
            return classifier_tree.get_level2(parent_id)

        for item in tree:
            if item["id"] == parent_id:
                return [
                    Category(id=child["id"], name=child["title"])
                    for child in item.get("children", [])
                ]
        return []  # 真实树里没有这个父分类，返回空（不硬编）

    async def get_courses(
        self, level2_id: str | None = None, level1_id: str | None = None
    ) -> list[Course]:
        """取课程列表（真实接口），按《接口清单.xlsx》第 4 / 6 行的方式“携带分类 id”。

        FR-002 的要求原文：“实时调用已有课程系统接口（getFrontCourseList，
        携带二级分类 id 与一级分类 id）查询课程列表”。对应的请求如下：

        - 地址：getFrontCourseList/1/50/undefined
          （最后一段固定是 "undefined"，不要把分类 id 放这里）
        - 请求体：{"subjectId": 二级分类 id, "subjectParentId": 一级分类 id}
          * 第 6 行：两个都传 -> 查这个二级岗位下的课程；
          * 第 4 行：只传 subjectParentId（subjectId 传空字符串）-> 查这个一级方向下的课程；
          * 第 5 行：两个都传空 -> 查全部课程（就是 {}）。
        - 2026-12-15 实测：按分类过滤可用，且不需要登录。
          （之前测出 400，是 PowerShell 里用 curl -d '...' 传 JSON 时引号被吃掉，
           不是接口不支持——改成发正确的 JSON 就 200 了。）

        接口返回的每门课，字段和 Course 对象的对应关系：
          title        -> name      课程名
          description  -> intro     课程简介（是 HTML，要先清洗成纯文字）
          cover        -> cover     封面图地址
          duration     -> duration  时长（单位是秒，要换算成“约 x 小时”）

        为什么下面还保留“本地再过滤”：接口已经按条件返回了，这里再按 id 拦一遍，
        万一接口哪天不过滤了，也不会把别的岗位的课混进来（保险）。
        """
        # 把“一级/二级分类 id”放进请求体（没传就发空字符串，和接口清单的写法一致）
        body = {
            "subjectId": level2_id or "",
            "subjectParentId": level1_id or "",
        }
        try:
            resp = await self.http_client.post(f"{self._base_url}{_COURSE_LIST_PATH}", json=body)
            data = resp.get("data") or {}
            items = data.get("items") or []
        except Exception:
            # 接口超时、挂了、返回格式不对 -> 记一条日志，返回空列表
            # （上层看到空列表，会如实告诉用户“暂时没有查到课程”）
            logger.warning("course_api_get_courses_failed")
            return []

        # 把接口的每一门课，转换成我们自己的 Course 对象
        courses = []
        for item in items:
            # 保险过滤 1：二级岗位要匹配（没传二级就不过滤这一项）
            if level2_id and item.get("subjectId") != level2_id:
                continue
            # 保险过滤 2：一级方向要匹配（返回里带 subjectParentId；没带就跳过）
            parent_id = item.get("subjectParentId")
            if level1_id and parent_id and parent_id != level1_id:
                continue
            courses.append(
                Course(
                    name=item.get("title", ""),
                    intro=_clean_html(item.get("description")),
                    cover=item.get("cover", ""),
                    duration=_format_duration(item.get("duration")),
                )
            )
        return courses


class CachedCourseCatalog:
    """给“分类树”加缓存（多个用户同时问课程，只打一次外部接口）。

    注意：只缓存分类树（一级 / 二级）；课程列表按需求“实时查询”，不缓存。
    """

    def __init__(self, inner: CourseCatalogPort, cache, ttl: int = 300) -> None:
        self._inner = inner          # 真正的课程目录（真实接口 / mock）
        self._cache = cache          # 缓存（CachePort：get / set，支持 TTL）
        self._ttl = ttl              # 缓存有效期（秒）
        self._lock = asyncio.Lock()  # 一把锁，防“击穿”

    async def _get_or_fetch(self, key: str, fetch, load):
        """先查缓存 -> 没有就排队去取 -> 取完存缓存再返回。

        参数：
            key   缓存里的名字
            fetch 真正去取数据的函数（返回对象列表）
            load  把缓存里的字典还原成对象的函数（如 Category / Course）
        """
        cached = await self._cache.get(key)
        if cached is not None:
            return [load(item) for item in cached]

        # 没命中就排队：同一时刻只放一个去取（防击穿）
        async with self._lock:
            # 排队进来后再查一次：可能刚才已经有人取好了
            cached = await self._cache.get(key)
            if cached is not None:
                return [load(item) for item in cached]

            items = await fetch()
            # 缓存只能存 JSON（字典/列表），存之前把对象转成字典
            await self._cache.set(key, [asdict(item) for item in items], ttl=self._ttl)
            return items

    async def get_level1(self) -> list[Category]:
        """缓存：一级分类树。"""
        return await self._get_or_fetch(
            "course:level1",
            self._inner.get_level1,
            lambda item: Category(**item),
        )

    async def get_level2(self, parent_id: str) -> list[Category]:
        """缓存：二级分类树。"""
        return await self._get_or_fetch(
            f"course:level2:{parent_id}",
            lambda: self._inner.get_level2(parent_id),
            lambda item: Category(**item),
        )

    async def get_courses(
        self, level2_id: str | None = None, level1_id: str | None = None
    ) -> list[Course]:
        """不缓存：课程列表实时查询（需求要求）；一级 / 二级 id 原样传给底层。"""
        return await self._inner.get_courses(level2_id, level1_id)
