from pathlib import Path
import pytest
import requests
from jinja2 import UndefinedError
from core.engine import load_cases, run_case, select, render, poll, redact, assert_fields
from core.sse import parse_sse


@pytest.mark.parametrize("case", load_cases(Path(__file__).resolve().parents[1] / "cases/tickets.yaml"), ids=lambda c: c["name"])
def test_ticket_contract(client, case):
    run_case(client, case)


def test_real_transport_timeout(client):
    with pytest.raises(requests.Timeout):
        client.request("GET", "/tickets/TK-TIMEOUT", timeout=0.05)


def test_native_types_and_undefined():
    assert render({"count": "{{ count }}"}, {"count": 3}) == {"count": 3}
    with pytest.raises(UndefinedError):
        render("{{ missing }}", {})


def test_extraction_requires_unique_result():
    with pytest.raises(AssertionError):
        select({"items": [1, 2]}, "$.items[*]")
    with pytest.raises(AssertionError):
        select({}, "$.token")


def test_negative_assertion_catches_wrong_business_value():
    with pytest.raises(AssertionError):
        assert_fields({"warranty": 12}, [{"path": "$.warranty", "value": 24}])


def test_poll_transition_and_timeout():
    states = iter(["pending", "pending", "ready"])
    assert poll(lambda: next(states), lambda s: s == "ready", interval=0) == "ready"
    with pytest.raises(TimeoutError):
        poll(lambda: "pending", lambda s: s == "ready", timeout=0)


def test_redaction():
    assert redact({"Authorization": "Bearer abc", "data": {"token": "abc"}}) == {"Authorization": "***", "data": {"token": "***"}}
    assert redact("trace abc", ["abc"]) == "trace ***"


@pytest.mark.parametrize("lines", [
    ['data: {"content":"保修24个月","is_end":true}', ''],
    ['data: {"choices":[{"delta":{"content":"保修24个月"}}]}', '', 'data: [DONE]', ''],
])
def test_sse_complete(lines):
    assert parse_sse(lines)["answer"] == "保修24个月"


@pytest.mark.parametrize("lines", [
    ['data: {"content":"partial"}', ''],
    ['data: {"code":500,"content":"failure","is_end":true}', ''],
    ['data: [DONE]', ''],
])
def test_sse_rejects_truncation_errors_and_empty(lines):
    with pytest.raises(AssertionError):
        parse_sse(lines)


def test_cleanup_survives_assertion_failure():
    class Response:
        status_code = 200
        def json(self):
            return {"id": "owned", "state": "wrong"}
    class FakeClient:
        calls = []
        def request(self, method, path, **kwargs):
            self.calls.append((method, path))
            return Response()
    client = FakeClient()
    case = {"steps": [{"method": "POST", "path": "/resource", "extract": {"id": "$.id"},
             "cleanup": {"path": "/resource/{{ id }}"},
             "assert": [{"path": "$.state", "value": "right"}]}]}
    with pytest.raises(AssertionError):
        run_case(client, case)
    assert client.calls[-1] == ("DELETE", "/resource/owned")


def test_host_escape_rejected(client):
    with pytest.raises(ValueError):
        client.request("GET", "https://example.com")


def test_sse_multiline_data_and_comments():
    result = parse_sse([': heartbeat', 'event: message', 'data: {"content": "你好",',
                        'data: "is_end": true}', ''])
    assert result["answer"] == "你好"


def test_cleanup_reverse_order():
    class Response:
        status_code = 200
        def json(self):
            return {"id": "test-owned"}
    class Client:
        def __init__(self):
            self.calls = []
        def request(self, method, path, **kwargs):
            self.calls.append((method, path))
            return Response()
    client = Client()
    run_case(client, {"steps": [
        {"method": "POST", "path": "/parent", "extract": {"parent": "$.id"},
         "cleanup": {"path": "/parent/{{ parent }}"}},
        {"method": "POST", "path": "/child", "extract": {"child": "$.id"},
         "cleanup": {"path": "/child/{{ child }}"}},
    ]})
    assert client.calls[-2:] == [("DELETE", "/child/test-owned"), ("DELETE", "/parent/test-owned")]


def test_case_context_is_not_shared(client):
    initial = {"seed": 1}
    case = {"steps": [{"path": "/tickets/TK-1001", "extract": {"ticket": "$.ticket_id"}}]}
    assert run_case(client, case, initial)["ticket"] == "TK-1001"
    assert initial == {"seed": 1}
