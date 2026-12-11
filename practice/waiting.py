from time import monotonic, sleep

from practice.knowledge_api import get_document_detail


def wait_document_ready(
    authorization, knowledge_id, document_id,
    timeout=120, interval=2,
):
    if timeout <= 0 or interval <= 0:
        raise ValueError("timeout 和 interval 必须大于 0")

    deadline = monotonic() + timeout
    last_status = None

    while True:
        remaining = deadline - monotonic()
        if remaining <= 0:
            break

        response = get_document_detail(
            authorization,
            knowledge_id,
            document_id,
            timeout=min(15, remaining),
        )
        assert response.status_code == 200, "查询文档 HTTP 状态异常"

        result = response.json()
        assert result["code"] == 200, (
            f"查询文档失败：{result.get('message')}"
        )

        document = result["data"]
        last_status = document["status"]
        assert isinstance(last_status, str) and last_status, (
            "文档状态为空或格式异常"
        )

        if monotonic() >= deadline:
            break

        embedding_state = last_status[-1]
        print(f"文档 {document_id}，状态：{last_status}")

        if embedding_state == "2":
            return document

        if embedding_state in {"3", "4", "5"}:
            raise AssertionError(
                f"向量化失败或取消：{document_id}，状态：{last_status}"
            )

        assert embedding_state in {"n", "0", "1"}, (
            f"未知向量化状态：{last_status}"
        )

        remaining = max(0, deadline - monotonic())
        sleep(min(interval, remaining))

    raise AssertionError(
        f"等待向量化超过 {timeout} 秒："
        f"文档 ID={document_id}，最后状态={last_status}"
    )