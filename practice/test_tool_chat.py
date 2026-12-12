from pathlib import Path

import yaml

from core.engine import render
from practice.chat_api import open_chat, ask_chat
from practice.tool_trace import split_tool_trace


DATA_FILE = Path(__file__).with_name("knowledge_cases.yaml")
DATA = yaml.safe_load(DATA_FILE.read_text(encoding="utf-8"))
CHAT = DATA["chat"]
TOOL = DATA["ticket_tool"]


def test_ticket_tool_success(authorization):
    # 第一步：创建独立会话
    response = open_chat(
        authorization, CHAT["application_id"]
    )
    assert response.status_code == 200

    body = response.json()
    assert body["code"] == 200

    chat_id = body["data"]
    assert isinstance(chat_id, str) and chat_id

    # 第二步：使用模板生成问题
    question = render(
        TOOL["question_template"],
        {"ticket_id": TOOL["ticket_id"]},
    )
    print(f"问题：{question}")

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

    # 第三步：拆分工具执行过程与最终回答
    parsed = split_tool_trace(result["answer"])
    calls = parsed["calls"]
    answer = parsed["answer"]

    print(f"工具调用记录：{calls}")
    print(f"最终回答：{answer}")

    assert len(calls) == 1, (
        "应调用一次工具，请确认已开启“输出执行过程”"
    )

    # 第四步：检查函数、参数与工具输出
    call = calls[0]
    assert call["name"] == TOOL["function_name"]
    assert call["input"] == {
        "ticket_id": TOOL["ticket_id"]
    }

    output = call["output"]
    assert output["ok"] is True
    assert output["ticket_id"] == TOOL["ticket_id"]

    for field, expected in TOOL["expected"].items():
        assert output[field] == expected, (
            f"工具输出不符合预期，字段：{field}"
        )

    # 第五步：单独检查最终回答
    assert answer.strip(), "工具调用后没有生成最终回答"
    compact_answer = "".join(answer.split())

    for expected in (
        TOOL["ticket_id"],
        TOOL["expected"]["product"],
        TOOL["expected"]["status_text"],
    ):
        assert "".join(expected.split()) in compact_answer, (
            f"最终回答缺少：{expected}"
        )

    print("工单查询通过：函数、参数、返回值和最终回答正确")