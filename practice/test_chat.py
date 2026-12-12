from pathlib import Path
import re

import pytest
import yaml

from practice.chat_api import open_chat, ask_chat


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