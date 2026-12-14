"""未完成会话替换规则集成测试。

规则：每个学生每种 session_type 只保留最新一条未完成会话；旧 in_progress 仍留在
库中用于限额计数，但列表不返回、详情与提交统一 404，且最新会话提交后不会复活。
"""

from dataclasses import replace

from practice_helpers import build_answers, create_session, submit_session


async def _in_progress(env):
    """读取未完成列表并断言 200。

    参数:
        env: conftest 提供的测试环境。

    返回:
        dict: {items, total}。
    """
    response = await env.client.get(
        "/api/v1/practice/sessions/in-progress", headers=env.headers
    )
    assert response.status_code == 200, response.text
    return response.json()


async def test_in_progress_keeps_only_latest_per_type(env, practice_payload, exam_payload):
    """练习与考试各自只保留最新一份，旧会话详情和提交均 404。"""
    # 本用例要创建两份考试；先关限额，避免考试 1 次/天在创建阶段拦截。
    env.service.settings = replace(env.service.settings, quota_enabled=False)
    old_practice = await create_session(env, practice_payload())
    latest_practice = await create_session(env, practice_payload())
    old_exam = await create_session(env, exam_payload)
    latest_exam = await create_session(env, exam_payload)

    body = await _in_progress(env)
    assert body["total"] == 2
    ids_by_type = {item["session_type"]: item["practice_id"] for item in body["items"]}
    assert ids_by_type == {
        "practice": latest_practice["practice_id"],
        "chapter_exam": latest_exam["practice_id"],
    }

    for discarded in (old_practice, old_exam):
        detail = await env.client.get(
            f"/api/v1/practice/sessions/{discarded['practice_id']}",
            headers=env.headers,
        )
        assert detail.status_code == 404, detail.text
        assert detail.json()["code"] == "NOT_FOUND"

        submitted = await env.client.post(
            f"/api/v1/practice/sessions/{discarded['practice_id']}/answers",
            json={"answers": build_answers(discarded["questions"])},
            headers=env.headers,
        )
        assert submitted.status_code == 404, submitted.text
        assert submitted.json()["code"] == "NOT_FOUND"

    for latest in (latest_practice, latest_exam):
        detail = await env.client.get(
            f"/api/v1/practice/sessions/{latest['practice_id']}",
            headers=env.headers,
        )
        assert detail.status_code == 200, detail.text


async def test_discarded_in_progress_does_not_reappear_after_latest_submitted(
    env, practice_payload
):
    """最新一份提交后，更早的 in_progress 仍视为已舍弃，不会重新出现。"""
    discarded = await create_session(env, practice_payload())
    latest = await create_session(env, practice_payload())
    await submit_session(env, latest["practice_id"], latest["questions"])

    body = await _in_progress(env)
    assert body["items"] == []
    assert body["total"] == 0

    old_detail = await env.client.get(
        f"/api/v1/practice/sessions/{discarded['practice_id']}",
        headers=env.headers,
    )
    assert old_detail.status_code == 404, old_detail.text

    latest_detail = await env.client.get(
        f"/api/v1/practice/sessions/{latest['practice_id']}",
        headers=env.headers,
    )
    assert latest_detail.status_code == 200, latest_detail.text
    assert latest_detail.json()["status"] == "submitted"


async def test_replaced_in_progress_still_counts_toward_daily_quota(env, practice_payload):
    """重新出题算新的一次：旧记录保留，练习第 3 次创建仍触发 429。"""
    first = await create_session(env, practice_payload())
    second = await create_session(env, practice_payload())
    assert first["practice_id"] != second["practice_id"]

    third = await env.client.post(
        "/api/v1/practice/sessions",
        json=practice_payload(),
        headers=env.headers,
    )
    assert third.status_code == 429, third.text
    assert third.json()["code"] == "QUOTA_EXCEEDED"


async def test_exam_regeneration_counts_as_new_quota_attempt(env, exam_payload):
    """考试重新出题算新的一次：1 次/天时第二次 429，旧考试仍可继续。"""
    first = await create_session(env, exam_payload)
    second = await env.client.post(
        "/api/v1/practice/sessions",
        json=exam_payload,
        headers=env.headers,
    )
    assert second.status_code == 429, second.text
    assert second.json()["code"] == "QUOTA_EXCEEDED"

    body = await _in_progress(env)
    assert body["total"] == 1
    assert body["items"][0]["practice_id"] == first["practice_id"]


async def test_submitted_history_is_not_affected_by_replacement(env, practice_payload):
    """已提交会话不参与替换，历史与详情仍正常返回。"""
    submitted = await create_session(env, practice_payload())
    result = await submit_session(env, submitted["practice_id"], submitted["questions"])
    in_progress = await create_session(env, practice_payload())

    history = await env.client.get("/api/v1/practice/sessions", headers=env.headers)
    assert history.status_code == 200, history.text
    assert history.json()["total"] == 1
    assert history.json()["items"][0]["practice_id"] == submitted["practice_id"]
    assert history.json()["items"][0]["total_score"] == result["total_score"]

    detail = await env.client.get(
        f"/api/v1/practice/sessions/{submitted['practice_id']}", headers=env.headers
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["status"] == "submitted"

    body = await _in_progress(env)
    assert body["total"] == 1
    assert body["items"][0]["practice_id"] == in_progress["practice_id"]
