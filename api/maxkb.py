"""MaxKB v2.5.0 adapter. Management credentials and chat API keys are separate."""
from pathlib import Path
from core.engine import APIClient, poll
from core.sse import parse_sse


def unwrap(response):
    response.raise_for_status()
    body = response.json()
    assert body.get("code") == 200, "MaxKB returned a business error"
    return body["data"]


class KnowledgeAPI:
    def __init__(self, client, workspace="default"):
        self.client = client
        self.root = f"/admin/api/workspace/{workspace}/knowledge"

    def upload(self, knowledge_id, file):
        root = f"{self.root}/{knowledge_id}/document"
        with Path(file).open("rb") as source:
            parsed = unwrap(self.client.request("POST", root + "/split", files={"file": (Path(file).name, source, "text/markdown")}))
        return unwrap(self.client.request("PUT", root + "/batch_create", json=parsed))

    def document(self, knowledge_id, document_id):
        return unwrap(self.client.request("GET", f"{self.root}/{knowledge_id}/document/{document_id}"))

    def wait_ready(self, knowledge_id, document_id, timeout=120):
        def ready(document):
            state = str(document.get("status", ""))[-1:]
            if state in ("3", "4", "5"):
                raise AssertionError("Document embedding failed or was cancelled")
            return state == "2"
        return poll(lambda: self.document(knowledge_id, document_id), ready, timeout, 1)

    def activate(self, knowledge_id, document_id, active):
        return unwrap(self.client.request("PUT", f"{self.root}/{knowledge_id}/document/{document_id}", json={"is_active": active}))

    def delete(self, knowledge_id, document_id):
        response = self.client.request("DELETE", f"{self.root}/{knowledge_id}/document/{document_id}")
        if response.status_code != 404:
            unwrap(response)


class ChatAPI:
    def __init__(self, client):
        self.client = client

    def open(self):
        return unwrap(self.client.request("GET", "/chat/api/open"))

    def ask(self, chat_id, question):
        with self.client.request("POST", f"/chat/api/chat_message/{chat_id}", stream=True,
                json={"message": question, "stream": True, "re_chat": False}) as response:
            response.raise_for_status()
            assert "text/event-stream" in response.headers.get("Content-Type", ""), "Expected SSE"
            response.encoding = "utf-8"
            return parse_sse(response.iter_lines(decode_unicode=True))
