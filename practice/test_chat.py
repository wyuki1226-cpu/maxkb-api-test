from pathlib import Path
import re

import pytest
import yaml

from practice.chat_api import open_chat, ask_chat
from practice.chat_api import get_chat_record


DATA_FILE = Path(__file__).with_name("knowledge_cases.yaml")
CONFIG = yaml.safe_load(
    DATA_FILE.read_text(encoding="utf-8")
)["chat"]


@pytest.mark.parametrize(
    "scenario",
    CONFIG["scenarios"],
    ids=lambda case: case["name"],
)
def test_chat_scenarios(authorization, scenario):
    # 每个场景创建自己的会话
    response = open_chat(
        authorization, CONFIG["application_id"]
    )
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    chat_id = result["data"]
    assert isinstance(chat_id, str) and chat_id

    # 同一场景中的每一轮，使用同一个 chat_id
    for round_number, step in enumerate(
        scenario["steps"], start=1
    ):
        print(
            f"\n[{scenario['name']} 第{round_number}轮] "
            f"问题：{step['question']}"
        )

        result = ask_chat(
            authorization,
            chat_id,
            step["question"],
            read_timeout=CONFIG["read_timeout"],
        )

        answer = result["answer"]
        events = result["events"]
        print(f"智能体回答：{answer}")

        # 检查会话归属及流式结束
        assert events, "没有收到流式事件"
        assert all(
            event["chat_id"] == chat_id for event in events
        ), "响应事件不属于本次会话"
        assert events[-1].get("is_end") is True, (
            "回答没有完整结束"
        )

        compact_answer = "".join(answer.split())

        # 必须包含的关键事实
        for expected in step.get("contains", []):
            assert "".join(expected.split()) in compact_answer, (
                f"回答缺少预期内容：{expected}"
            )

        # 不应出现的内容
        for unexpected in step.get("not_contains", []):
            assert "".join(unexpected.split()) not in compact_answer, (
                f"回答出现错误内容：{unexpected}"
            )

        # 不应出现的格式，例如数字容量规格
        for pattern in step.get("not_match", []):
            assert re.search(
                pattern, answer, flags=re.IGNORECASE
            ) is None, (
                f"回答出现不应提供的规格：{answer}"
            )

    print(f"场景校验通过：{scenario['name']}")


def _history_messages(authorization, chat_id, result):
    # 从流式事件中提取本次问答的记录 ID
    events = result["events"]
    assert events
    assert all(
        event["chat_id"] == chat_id for event in events
    )
    assert events[-1].get("is_end") is True

    record_id = events[-1]["chat_record_id"]
    assert record_id
    assert {
        event["chat_record_id"] for event in events
    } == {record_id}

    response = get_chat_record(
        authorization,
        CONFIG["application_id"],
        chat_id,
        record_id,
    )
    assert response.status_code == 200

    body = response.json()
    assert body["code"] == 200

    record = body["data"]
    assert record["id"] == record_id
    assert record["chat_id"] == chat_id

    # 找到调用聊天模型的执行步骤
    chat_steps = [
        item for item in record["execution_details"]
        if item.get("step_type") == "chat_step"
    ]
    assert len(chat_steps) == 1, "应找到一个模型调用步骤"

    messages = chat_steps[0]["message_list"]
    assert isinstance(messages, list) and messages

    # 最后一个 user 消息是本轮问题
    user_positions = [
        index for index, message in enumerate(messages)
        if message["role"] == "user"
    ]
    assert user_positions, "消息列表中没有用户问题"
    current_position = user_positions[-1]

    # 本轮问题之前的 user、ai 消息才是历史问答
    return [
        message for message in messages[:current_position]
        if message["role"] in {"user", "ai"}
    ]


def test_chat_isolation(authorization):
    # 第一步：创建两个不同的会话
    sessions = []
    for _ in range(2):
        response = open_chat(
            authorization, CONFIG["application_id"]
        )
        assert response.status_code == 200

        body = response.json()
        assert body["code"] == 200

        chat_id = body["data"]
        assert isinstance(chat_id, str) and chat_id
        sessions.append(chat_id)

    chat_a, chat_b = sessions
    assert chat_a != chat_b, "两个新会话的 ID 不应相同"

    # 第二步：A 首轮问保修，此时应没有历史
    first = ask_chat(
        authorization,
        chat_a,
        "Aurora A1 的保修期是多久？",
        read_timeout=CONFIG["read_timeout"],
    )
    assert "12个月" in "".join(first["answer"].split())
    assert _history_messages(
        authorization, chat_a, first
    ) == []

    # 第三步：A 第二轮追问，应携带上一轮历史
    follow_up = ask_chat(
        authorization,
        chat_a,
        "那我要怎么申请维修？请说明产品型号和办理方式。",
        read_timeout=CONFIG["read_timeout"],
    )
    print(f"A 第二轮回答：{follow_up['answer']}")

    answer_a = "".join(follow_up["answer"].split())
    assert "AuroraA1" in answer_a
    assert "工单" in answer_a

    history_a = _history_messages(
        authorization, chat_a, follow_up
    )
    assert [
        message["role"] for message in history_a
    ] == ["user", "ai"], "A 第二轮应有上一轮用户和助手消息"

    history_text = "".join(
        "".join(message["content"].split())
        for message in history_a
    )
    assert "AuroraA1" in history_text
    assert "12个月" in history_text

    # 第四步：B 首轮提问，应没有历史问答
    fresh = ask_chat(
        authorization,
        chat_b,
        "Aurora A9 的电池容量是多少？",
        read_timeout=CONFIG["read_timeout"],
    )
    print(f"B 首轮回答：{fresh['answer']}")
    assert "无法" in fresh["answer"]

    history_b = _history_messages(
        authorization, chat_b, fresh
    )
    assert history_b == [], (
        f"B 首轮出现了历史问答：{history_b}"
    )

    print("会话隔离通过：A 保留自己的历史，B 首轮没有历史")