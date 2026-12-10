"""Parse complete SSE events; reject truncated and application-error streams."""
import json


def parse_sse(lines):
    payload = []
    chunks = []
    events = []
    ended = False
    def consume():
        nonlocal ended
        if not payload:
            return
        raw = "\n".join(payload)
        payload.clear()
        if raw == "[DONE]":
            ended = True
            return
        item = json.loads(raw)
        if item.get("error") or item.get("code", 200) not in (0, 200):
            raise AssertionError("Application error in SSE response")
        events.append(item)
        # MaxKB application stream and OpenAI-compatible stream.
        if "choices" in item:
            for choice in item["choices"]:
                chunks.append(choice.get("delta", {}).get("content") or "")
                if choice.get("finish_reason") is not None:
                    ended = True
        else:
            chunks.append(item.get("content") or "")
            ended = ended or item.get("is_end", False)
    for line in lines:
        if isinstance(line, bytes):
            line = line.decode("utf-8")
        line = line.rstrip("\r\n")
        if not line:
            consume()
        elif line.startswith("data:"):
            payload.append(line[5:].removeprefix(" "))
    consume()
    if not ended:
        raise AssertionError("SSE stream ended without completion marker")
    answer = "".join(chunks)
    if not answer.strip():
        raise AssertionError("Empty SSE answer")
    return {"answer": answer, "events": events}
