from pathlib import Path

import yaml

from practice.chat_api import open_chat, ask_chat


DATA_FILE = Path(__file__).with_name("knowledge_cases.yaml")
CONFIG = yaml.safe_load(
    DATA_FILE.read_text(encoding="utf-8")
)["chat"]


def test_chat_warranty(authorization):
    # 第一步：创建新会话，提取动态会话 ID
    response = open_chat(
        authorization, CONFIG["application_id"]
    )
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    chat_id = result["data"]
    assert isinstance(chat_id, str) and chat_id

    # 第二步：发送问题，读取并拼接流式回答
    result = ask_chat(
        authorization,
        chat_id,
        CONFIG["question"],
        read_timeout=CONFIG["read_timeout"],
    )

    events = result["events"]
    answer = result["answer"]
    print(f"智能体回答：{answer}")

    # 第三步：确认事件属于本次会话，并完整结束
    assert events, "没有收到流式事件"
    assert all(
        event["chat_id"] == chat_id for event in events
    ), "响应中出现了其他会话的事件"
    assert events[-1].get("is_end") is True, (
        "最后一条事件没有确认回答结束"
    )

    # 第四步：检查关键事实，忽略空格和换行差异
    compact_answer = "".join(answer.split())

    for expected in CONFIG["contains"]:
        assert "".join(expected.split()) in compact_answer, (
            f"回答缺少预期内容：{expected}"
        )

    for unexpected in CONFIG["not_contains"]:
        assert "".join(unexpected.split()) not in compact_answer, (
            f"回答出现错误内容：{unexpected}"
        )

    print("对话校验通过：会话一致、流式结束、保修期限正确")