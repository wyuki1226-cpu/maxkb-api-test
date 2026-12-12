from pathlib import Path
import re

import pytest
import yaml

from core.engine import render
from practice.chat_api import open_chat, ask_chat
from practice.tool_trace import split_tool_trace

import json
import allure


DATA_FILE = Path(__file__).with_name("knowledge_cases.yaml")
DATA = yaml.safe_load(DATA_FILE.read_text(encoding="utf-8"))
CHAT = DATA["chat"]
TOOL = DATA["ticket_tool"]


@pytest.mark.parametrize(
    "case",
    TOOL["cases"],
    ids=lambda case: case["name"],
)
def test_ticket_tool_cases(authorization, case):
    # 每个场景使用独立会话
    response = open_chat(
        authorization, CHAT["application_id"]
    )
    assert response.status_code == 200

    body = response.json()
    assert body["code"] == 200
    chat_id = body["data"]
    assert isinstance(chat_id, str) and chat_id

    if "question" in case:
        question = case["question"]
    else:
        question = render(
            TOOL["question_template"],
            {"ticket_id": case["ticket_id"]},
        )

    print(f"\n[{case['name']}] 问题：{question}")

    result = ask_chat(
        authorization,
        chat_id,
        question,
        read_timeout=CHAT["read_timeout"],
    )

    events = result["events"]
    assert events
    assert all(
        event["chat_id"] == chat_id for event in events
    )
    assert events[-1].get("is_end") is True

    parsed = split_tool_trace(result["answer"])
    allure.attach(
        json.dumps(parsed, ensure_ascii=False, indent=2),
        name="工具调用与最终回答",
        attachment_type=allure.attachment_type.JSON,
    )
    calls = parsed["calls"]
    answer = parsed["answer"]

    print(f"工具调用记录：{calls}")
    print(f"最终回答：{answer}")

    # 检查是否应该调用工具，以及调用次数
    assert len(calls) == case["expected_calls"], (
        f"工具调用次数异常：预期 {case['expected_calls']}，"
        f"实际 {len(calls)}"
    )

    if case["expected_calls"] == 0:
        assert "Called MCP Tool:" not in result["answer"], (
            "缺少工单号时出现了工具调用标记"
        )

    # 检查调用参数和结构化返回值
    for call in calls:
        assert call["name"] == TOOL["function_name"]
        assert call["input"] == {
            "ticket_id": case["ticket_id"]
        }

        for field, expected in case["expected_output"].items():
            actual = call["output"][field]
            assert (
                type(actual) is type(expected)
                and actual == expected
            ), f"工具输出不符合预期，字段：{field}"

    # 单独检查最终回答
    assert answer.strip(), "没有生成最终回答"
    compact_answer = "".join(answer.split())

    for expected in case.get("contains", []):
        assert "".join(expected.split()) in compact_answer, (
            f"最终回答缺少：{expected}"
        )

    alternatives = case.get("contains_any", [])
    if alternatives:
        assert any(
            "".join(word.split()) in compact_answer
            for word in alternatives
        ), f"最终回答未包含预期表述之一：{alternatives}"

    for unexpected in case.get("not_contains", []):
        assert "".join(unexpected.split()) not in compact_answer, (
            f"最终回答出现不应提供的内容：{unexpected}"
        )

    for pattern in case.get("not_match", []):
        assert re.search(
            pattern, answer, flags=re.IGNORECASE
        ) is None, f"最终回答出现不应提供的编号：{answer}"

    print(f"工单场景校验通过：{case['name']}")