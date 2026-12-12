import json
import re
from html import unescape


TOOL_BLOCK = re.compile(
    r"<details>\s*<summary>\s*"
    r"<strong>Called MCP Tool:\s*<em>(?P<name>[^<]+)</em></strong>"
    r"\s*</summary>(?P<body>.*?)</details>",
    re.DOTALL,
)


def split_tool_trace(text):
    """解析当前 MaxKB v2.5 的 JSON 工具执行过程。"""
    calls = []

    for match in TOOL_BLOCK.finditer(text):
        blocks = re.findall(
            r"```json\s*(.*?)\s*```",
            match["body"],
            re.DOTALL,
        )
        assert len(blocks) == 2, (
            "工具执行过程应包含输入和输出两个 JSON 块"
        )

        arguments = json.loads(blocks[0])
        output = json.loads(blocks[1])
        assert isinstance(arguments, dict)
        assert isinstance(output, dict)

        calls.append({
            "name": unescape(match["name"]).strip(),
            "input": arguments,
            "output": output,
        })

    return {
        "calls": calls,
        "answer": TOOL_BLOCK.sub("", text).strip(),
    }