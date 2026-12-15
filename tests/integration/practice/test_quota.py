"""每日限额集成测试：练习 2 次、考试 1 次、锁内重查与开关。"""

import asyncio
from dataclasses import replace
from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import update

from shared.common.util.data import utc_now
from shared.infrastructure.db.models import PracticeQuotaReset, PracticeSession


async def _create(env, payload):
    return await env.client.post(
        "/api/v1/practice/sessions", json=payload, headers=env.headers
    )


async def test_practice_and_exam_quota_are_independent(env, practice_payload, exam_payload):
    assert (await _create(env, practice_payload())).status_code == 201
    assert (await _create(env, practice_payload())).status_code == 201
    third = await _create(env, practice_payload())
    assert third.status_code == 429
    assert third.json()["code"] == "QUOTA_EXCEEDED"

    assert (await _create(env, exam_payload)).status_code == 201
    second_exam = await _create(env, exam_payload)
    assert second_exam.status_code == 429
    assert second_exam.json()["code"] == "QUOTA_EXCEEDED"


async def test_quota_counts_sessions_started_on_previous_day(env, practice_payload):
    assert (await _create(env, practice_payload())).status_code == 201
    assert (await _create(env, practice_payload())).status_code == 201
    yesterday = utc_now() - timedelta(days=1)
    async with env.session_factory() as session, session.begin():
        await session.execute(update(PracticeSession).values(started_at=yesterday))
    assert (await _create(env, practice_payload())).status_code == 201


async def test_quota_switch_off_allows_more_sessions(env, practice_payload):
    env.service.settings = replace(env.service.settings, quota_enabled=False)
    for _ in range(4):
        response = await _create(env, practice_payload())
        assert response.status_code == 201, response.text


async def test_concurrent_creation_cannot_exceed_quota(env, practice_payload):
    assert (await _create(env, practice_payload())).status_code == 201
    first, second = await asyncio.gather(
        _create(env, practice_payload()),
        _create(env, practice_payload()),
    )
    statuses = sorted([first.status_code, second.status_code])
    assert statuses == [201, 429], (first.text, second.text)


async def test_quota_reset_keeps_history_and_allows_new_session(env, practice_payload):
    assert (await _create(env, practice_payload())).status_code == 201
    assert (await _create(env, practice_payload())).status_code == 201
    assert (await _create(env, practice_payload())).status_code == 429

    reset_at = utc_now()
    async with env.session_factory() as session, session.begin():
        session.add(
            PracticeQuotaReset(
                student_id="00000000-0000-4000-8000-000000000001",
                session_type="practice",
                quota_date=reset_at.astimezone(ZoneInfo("Asia/Shanghai")).date().isoformat(),
                reset_at=reset_at,
            )
        )

    assert (await _create(env, practice_payload())).status_code == 201
    assert (await _create(env, practice_payload())).status_code == 201
    next_attempt = await _create(env, practice_payload())
    assert next_attempt.status_code == 429
