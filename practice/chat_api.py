import requests

from core.sse import parse_sse


ADMIN_URL = "http://localhost:8080/admin/api"


def open_chat(authorization, application_id):
    return requests.get(
        f"{ADMIN_URL}/workspace/default/application/"
        f"{application_id}/open",
        headers={"Authorization": authorization},
        timeout=15,
    )


def ask_chat(
    authorization, chat_id, message, read_timeout=180
):
    payload = {
        "message": message,
        "stream": True,
        "re_chat": False,
        "image_list": [],
        "document_list": [],
        "audio_list": [],
        "video_list": [],
        "other_list": [],
        "form_data": {},
    }

    with requests.post(
        f"{ADMIN_URL}/chat_message/{chat_id}",
        json=payload,
        headers={"Authorization": authorization},
        stream=True,
        timeout=(5, read_timeout),
    ) as response:
        assert response.status_code == 200, (
            f"对话 HTTP 状态异常：{response.status_code}"
        )

        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()
        assert "text/event-stream" in content_type, (
            f"预期流式响应，实际为：{content_type}"
        )

        response.encoding = "utf-8"
        return parse_sse(
            response.iter_lines(decode_unicode=True)
        )


def get_chat_record(
    authorization, application_id, chat_id, record_id
):
    return requests.get(
        f"{ADMIN_URL}/workspace/default/application/"
        f"{application_id}/chat/{chat_id}/"
        f"chat_record/{record_id}",
        headers={"Authorization": authorization},
        timeout=15,
    )