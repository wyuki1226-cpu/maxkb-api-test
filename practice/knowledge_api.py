import requests


KNOWLEDGE_URL = (
    "http://localhost:8080/admin/api/workspace/default/knowledge"
)


def get_knowledge_list(authorization, page_size=30):
    return requests.get(
        f"{KNOWLEDGE_URL}/1/{page_size}",
        params={
            "folder_id": "default",
            "scope": "WORKSPACE",
        },
        headers={"Authorization": authorization},
        timeout=15,
    )


def get_document_list(authorization, knowledge_id):
    return requests.get(
        f"{KNOWLEDGE_URL}/{knowledge_id}/document/1/10",
        params={
            "order_by": "",
            "folder_id": "default",
        },
        headers={"Authorization": authorization},
        timeout=15,
    )