"""YAML execution, strict variable rendering, assertions and scoped cleanup."""
import json
import time
from pathlib import Path

import allure
import requests
import yaml
from jinja2 import StrictUndefined, Undefined
from jinja2.nativetypes import NativeEnvironment
from jsonpath_ng.ext import parse


def select(data, expression):
    matches = [m.value for m in parse(expression).find(data)]
    if len(matches) != 1:
        raise AssertionError(f"Expected one match for {expression}; got {len(matches)}")
    return matches[0]


def render(value, context):
    if isinstance(value, str):
        result = NativeEnvironment(undefined=StrictUndefined).from_string(value).render(context)
        if isinstance(result, Undefined):
            str(result)
        return result
    if isinstance(value, list):
        return [render(v, context) for v in value]
    if isinstance(value, dict):
        return {k: render(v, context) for k, v in value.items()}
    return value


def load_cases(path):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("Case file must contain a nonempty YAML list")
    names = set()
    for case in data:
        if not isinstance(case, dict) or not case.get("name") or not case.get("steps"):
            raise ValueError("Every case needs name and nonempty steps")
        if case["name"] in names:
            raise ValueError("Duplicate case name")
        names.add(case["name"])
    return data


def redact(value, secrets=()):
    if isinstance(value, dict):
        return {k: "***" if any(s in k.lower() for s in ("authorization", "password", "token", "api_key", "cookie"))
                else redact(v, secrets) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v, secrets) for v in value]
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(str(secret), "***")
    return value


class APIClient:
    def __init__(self, base_url, token=None, timeout=10):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.secrets = [token] if token else []
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"

    def request(self, method, path, **kwargs):
        if not path.startswith("/") or path.startswith("//") or "://" in path:
            raise ValueError("API path must be relative to the configured host")
        evidence = redact({"method": method, "path": path, **kwargs}, self.secrets)
        allure.attach(json.dumps(evidence, ensure_ascii=False, default=str), "request", allure.attachment_type.JSON)
        response = self.session.request(method, self.base_url + path,
                                        timeout=kwargs.pop("timeout", self.timeout),
                                        allow_redirects=False, **kwargs)
        if not kwargs.get("stream"):
            try:
                body = response.json()
            except ValueError:
                body = response.text
            allure.attach(json.dumps(redact({"status": response.status_code, "body": body}, self.secrets),
                                     ensure_ascii=False), "response", allure.attachment_type.JSON)
        return response

    def close(self):
        self.session.close()


def assert_fields(data, rules):
    for rule in rules:
        actual = select(data, rule["path"])
        expected = rule["value"]
        operation = rule.get("op", "eq")
        if operation == "eq":
            ok = actual == expected
        elif operation == "contains":
            ok = expected in actual
        elif operation == "not_contains":
            ok = expected not in actual
        elif operation == "gte":
            ok = actual >= expected
        else:
            raise ValueError(f"Unsupported assertion: {operation}")
        assert ok, f"Assertion failed: {rule['path']} ({operation})"


def poll(fetch, ready, timeout=30, interval=0.2):
    deadline = time.monotonic() + timeout
    while True:
        value = fetch()  # Transport errors deliberately fail rather than masquerade as pending.
        if ready(value):
            return value
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Resource did not reach the expected state")
        time.sleep(min(interval, remaining))


def run_case(client, case, initial=None):
    context = dict(initial or {})
    cleanup = []
    primary_error = None
    try:
        for raw in case["steps"]:
            step = render({k: v for k, v in raw.items() if k != "cleanup"}, context)
            with allure.step(step.get("name", step["path"])):
                response = client.request(step.get("method", "GET"), step["path"], **step.get("request", {}))
                # Register cleanup as soon as a created resource has been extracted.
                if 200 <= response.status_code < 300 and step.get("extract"):
                    for key, expression in step["extract"].items():
                        context[key] = select(response.json(), expression)
                    if raw.get("cleanup"):
                        cleanup.append(render(raw["cleanup"], context))
                assert response.status_code == step.get("status", 200), "Unexpected HTTP status"
                if step.get("assert"):
                    assert_fields(response.json(), step["assert"])
    except BaseException as exc:
        primary_error = exc
        raise
    finally:
        errors = []
        for action in reversed(cleanup):
            try:
                result = client.request(action.get("method", "DELETE"), action["path"])
                if result.status_code not in (200, 204, 404):
                    errors.append(f"cleanup HTTP {result.status_code}")
            except requests.RequestException as exc:
                errors.append(type(exc).__name__)
        if errors:
            allure.attach("; ".join(errors), "cleanup failures")
            if primary_error is None:
                raise AssertionError("Resource cleanup failed")
    return context
