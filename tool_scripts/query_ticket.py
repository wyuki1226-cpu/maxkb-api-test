import re
import requests


def query_ticket(ticket_id: str) -> dict:
    """根据用户明确提供的工单号查询售后维修状态。"""
    ticket_id = (ticket_id or "").strip().upper()

    if not ticket_id:
        return {
            "ok": False,
            "error": "missing_ticket_id",
            "message": "请提供工单号。",
        }

    if not re.fullmatch(r"TK-[A-Z0-9]+", ticket_id):
        return {
            "ok": False,
            "error": "invalid_ticket_id",
            "message": "工单号格式应类似 TK-1001。",
        }

    try:
        response = requests.get(
            f"http://ticket-mock:9001/tickets/{ticket_id}",
            timeout=(2, 2),
        )

        if response.status_code == 404:
            return {
                "ok": False,
                "error": "ticket_not_found",
                "message": "未找到该工单，请核对工单号。",
            }

        response.raise_for_status()
        data = response.json()

    except requests.Timeout:
        return {
            "ok": False,
            "error": "timeout",
            "message": "工单查询超时，请稍后重试。",
        }

    except (requests.RequestException, ValueError):
        return {
            "ok": False,
            "error": "service_unavailable",
            "message": "工单服务暂不可用，请稍后重试。",
        }

    if (
        not isinstance(data, dict)
        or data.get("ticket_id") != ticket_id
        or not isinstance(data.get("status"), str)
    ):
        return {
            "ok": False,
            "error": "invalid_response",
            "message": "工单服务返回数据异常。",
        }

    status = data["status"]
    return {
        "ok": True,
        "ticket_id": ticket_id,
        "product": data.get("product"),
        "status": status,
        "status_text": {
            "repairing": "维修中",
        }.get(status, "未知状态"),
    }
