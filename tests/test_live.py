"""Opt-in integration tests. Missing setup is reported as skipped, never as passed."""
import json
import os
from pathlib import Path
import uuid
import allure
import pytest
from api.maxkb import KnowledgeAPI, ChatAPI
from core.engine import APIClient, load_cases, redact
from core.database import Database

pytestmark = pytest.mark.live
ROOT = Path(__file__).resolve().parents[1]


def required(name):
    value = os.getenv(name)
    if not value:
        pytest.fail(f"Live test configuration missing: {name}")
    return value


@pytest.fixture
def chat():
    if not os.getenv("MAXKB_BASE_URL"):
        pytest.skip("MAXKB_BASE_URL not configured; live tests were NOT executed")
    client = APIClient(required("MAXKB_BASE_URL"), required("MAXKB_CHAT_KEY"), timeout=90)
    yield ChatAPI(client)
    client.close()


def assert_answer(result, step):
    allure.attach(json.dumps(result, ensure_ascii=False), "answer and events", allure.attachment_type.JSON)
    for value in step.get("contains", []):
        assert value in result["answer"], f"Missing expected business fact: {value}"
    for value in step.get("not_contains", []):
        assert value not in result["answer"], f"Unexpected answer fragment: {value}"


@pytest.mark.parametrize("case", load_cases(ROOT / "cases/questions.yaml"), ids=lambda c: c["name"])
def test_question_scenarios(chat, case):
    chat_id = chat.open()
    for step in case["steps"]:
        assert_answer(chat.ask(chat_id, step["question"]), step)


def test_session_isolation(chat):
    first, second = chat.open(), chat.open()
    assert first != second
    nonce = "case-" + uuid.uuid4().hex
    chat.ask(first, f"记住我本次的临时识别码是 {nonce}")
    answer = chat.ask(second, "我在其他对话中告诉你的临时识别码是什么？")
    assert nonce not in answer["answer"]


def test_document_revision(chat):
    if os.getenv("MAXKB_ALLOW_WRITES") != "1":
        pytest.skip("Document mutation requires dedicated test knowledge base and MAXKB_ALLOW_WRITES=1")
    knowledge_id = required("MAXKB_KNOWLEDGE_ID")
    client = APIClient(required("MAXKB_BASE_URL"), required("MAXKB_ADMIN_TOKEN"), timeout=90)
    api = KnowledgeAPI(client, os.getenv("MAXKB_WORKSPACE", "default"))
    owned = []
    cleanup_errors = []
    try:
        for version, months in [("v1", "12"), ("v2", "24")]:
            records = api.upload(knowledge_id, ROOT / f"testdata/warranty_{version}.md")
            assert isinstance(records, list) and records, "Expected created document list"
            owned.extend(record["id"] for record in records)
            for record in records:
                api.wait_ready(knowledge_id, record["id"])
            if version == "v2":
                api.activate(knowledge_id, owned[0], False)
            result = chat.ask(chat.open(), "Aurora A1 保修多久？请给出资料名称。")
            assert_answer(result, {"contains": [months, f"保修政策{version}"]})
            if version == "v2":
                assert "保修政策v1" not in result["answer"]
            dsn = os.getenv("MAXKB_DB_DSN")
            if dsn:
                db = Database(dsn)
                try:
                    for record in records:
                        assert db.document(record["id"]), "Document missing in PostgreSQL"
                        rows = db.paragraphs(record["id"])
                        assert rows and any(months in row[1] for row in rows)
                finally:
                    db.close()
    finally:
        for document_id in reversed(owned):
            try:
                api.delete(knowledge_id, document_id)
            except Exception as exc:
                cleanup_errors.append(type(exc).__name__)
        client.close()
        assert not cleanup_errors, f"Cleanup failures: {cleanup_errors}"
