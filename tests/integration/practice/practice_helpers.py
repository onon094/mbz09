"""practice 集成测试共用的小工具（非 pytest 测试文件）。"""


def build_answers(questions) -> list[dict]:
    """按题型构造全对作答数组。

    参数:
        questions: 创建会话响应中的脱敏题面列表。

    返回:
        list[dict]: question_id + answer_content。

    说明:
        测试假模型对不定项统一给 correct_options=[0,2]；主观题返回 8/10 分。
    """
    answers = []
    for question in questions:
        content = [0, 2] if question["question_type"] == "indefinite" else "学生作答内容"
        answers.append({"question_id": question["question_id"], "answer_content": content})
    return answers


async def create_session(env, payload: dict, headers=None) -> dict:
    """调用创建会话接口并断言 201。

    参数:
        env: conftest 提供的测试环境命名空间。
        payload: 创建请求体。
        headers: 可选鉴权头，默认使用主学生 Token。

    返回:
        dict: 201 响应体。

    异常:
        AssertionError: 状态码不是 201。
    """
    response = await env.client.post(
        "/api/v1/practice/sessions",
        json=payload,
        headers=headers or env.headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


async def submit_session(
    env, practice_id: str, questions, headers=None, answers=None
) -> dict:
    """调用提交作答接口并断言 200。

    参数:
        env: 测试环境。
        practice_id: 练习 ID。
        questions: 创建会话返回的题面，用于构造默认全对作答。
        headers: 可选鉴权头。
        answers: 可选自定义作答数组。

    返回:
        dict: 200 响应体。
    """
    response = await env.client.post(
        f"/api/v1/practice/sessions/{practice_id}/answers",
        json={"answers": answers if answers is not None else build_answers(questions)},
        headers=headers or env.headers,
    )
    assert response.status_code == 200, response.text
    return response.json()
