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


def create_knowledge(authorization, payload):
    return requests.post(
        f"{KNOWLEDGE_URL}/base",
        json=payload,
        headers={"Authorization": authorization},
        timeout=15,
    )


def get_knowledge_detail(authorization, knowledge_id):
    return requests.get(
        f"{KNOWLEDGE_URL}/{knowledge_id}",
        headers={"Authorization": authorization},
        timeout=15,
    )


def delete_knowledge(authorization, knowledge_id):
    return requests.delete(
        f"{KNOWLEDGE_URL}/{knowledge_id}",
        headers={"Authorization": authorization},
        timeout=15,
    )


def split_document(authorization, knowledge_id, file_path):
    with file_path.open("rb") as file:
        return requests.post(
            f"{KNOWLEDGE_URL}/{knowledge_id}/document/split",
            files={
                "file": (file_path.name, file, "text/markdown"),
            },
            headers={"Authorization": authorization},
            timeout=30,
        )


def batch_create_documents(authorization, knowledge_id, payload):
    return requests.put(
        f"{KNOWLEDGE_URL}/{knowledge_id}/document/batch_create",
        json=payload,
        headers={"Authorization": authorization},
        timeout=30,
    )


def get_document_detail(
    authorization, knowledge_id, document_id, timeout=15
):
    return requests.get(
        f"{KNOWLEDGE_URL}/{knowledge_id}/document/{document_id}",
        headers={"Authorization": authorization},
        timeout=timeout,
    )


def hit_test(authorization, knowledge_id, payload):
    return requests.post(
        f"{KNOWLEDGE_URL}/{knowledge_id}/hit_test",
        json=payload,
        headers={"Authorization": authorization},
        timeout=30,
    )


def set_document_active(
    authorization, knowledge_id, document_id, is_active
):
    return requests.put(
        f"{KNOWLEDGE_URL}/{knowledge_id}/document/{document_id}",
        json={"is_active": is_active},
        headers={"Authorization": authorization},
        timeout=15,
    )