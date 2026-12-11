from pathlib import Path
from getpass import getpass
from jsonpath_ng.ext import parse
from practice.knowledge_api import (
    get_knowledge_list,
    get_document_list,
    create_knowledge,
    get_knowledge_detail,
    delete_knowledge,
)
from uuid import uuid4

import yaml
import requests
import pytest


DATA_FILE = Path(__file__).with_name("knowledge_cases.yaml")
TEST_DATA = yaml.safe_load(DATA_FILE.read_text(encoding="utf-8"))

@pytest.fixture(scope="module")
def authorization():
    username = input(
        "请输入 MaxKB 用户名（回车默认 admin）："
    ).strip() or "admin"
    password = getpass("请输入 MaxKB 登录密码（输入不显示）：")

    response = requests.post(
        "http://localhost:8080/admin/api/user/login",
        json={
            "username": username,
            "password": password,
        },
        timeout=15,
    )

    assert response.status_code == 200, (
        f"登录 HTTP 状态异常：{response.status_code}"
    )

    result = response.json()
    assert result["code"] == 200, (
        f"登录失败：{result.get('message')}"
    )

    token = result["data"]["token"]
    assert isinstance(token, str) and token, "登录未返回有效 Token"

    print("登录成功，已获取鉴权凭据")
    return f"Bearer {token}"


def test_knowledge_list(authorization):

    response = get_knowledge_list(authorization)

    # 第一层：HTTP 请求是否成功
    assert response.status_code == 200, (
        f"HTTP 状态异常：{response.status_code}"
    )

    # 第二层：业务处理是否成功
    result = response.json()
    assert result["code"] == 200, (
        f"业务码异常：{result.get('code')}"
    )

    # 第三层：是否返回预期业务数据
    records = result["data"]["records"]
    names = [item["name"] for item in records]
    assert "售后知识库-学习" in names, (
        f"未找到目标知识库，实际返回：{names}"
    )

    print("返回的知识库：", names)


@pytest.fixture
def temporary_knowledge(authorization):
    payload = TEST_DATA["knowledge_template"].copy()
    payload["name"] = f"{payload['name']}-{uuid4().hex[:8]}"

    response = create_knowledge(authorization, payload)
    assert response.status_code == 200, "创建接口 HTTP 状态异常"

    result = response.json()
    assert result["code"] == 200, (
        f"创建知识库失败：{result.get('message')}"
    )

    knowledge_id = result["data"]["id"]
    assert knowledge_id, "创建响应没有返回知识库 ID"

    print(f"已创建：{payload['name']}，ID：{knowledge_id}")

    try:
        yield {"id": knowledge_id, "payload": payload}
    finally:
        response = delete_knowledge(authorization, knowledge_id)
        assert response.status_code == 200, "清理接口 HTTP 状态异常"

        result = response.json()
        assert result["code"] == 200, (
            f"清理知识库失败：{result.get('message')}"
        )
        assert result["data"] is True, "删除接口未确认成功"

        print(f"已清理：{knowledge_id}")

@pytest.mark.parametrize("page_size", TEST_DATA["page_sizes"])
def test_knowledge_pagination(authorization, page_size):
    response = get_knowledge_list(authorization, page_size=page_size)

    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    page = result["data"]
    assert page["current"] == 1
    assert page["size"] == page_size
    assert len(page["records"]) <= page_size



def test_knowledge_documents(authorization):
    

    # 第一步：查询知识库列表
    response = get_knowledge_list(authorization)
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    # 第二步：按名称找到目标知识库，提取其 ID
    matches = parse(
        '$.data.records[?(@.name == "售后知识库-学习")].id'
    ).find(result)

    assert len(matches) == 1, (
        f"目标知识库应匹配一个，实际匹配 {len(matches)} 个"
    )
    knowledge_id = matches[0].value

    # 第三步：将提取的 ID 放入文档列表接口 URL
    response = get_document_list(authorization, knowledge_id)
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    # 第四步：找到已上传的文档并检查业务字段
    documents = [
        item for item in result["data"]["records"]
        if item["name"] == "warranty_v1.md"
    ]
    assert len(documents) == 1, "应找到一个 warranty_v1.md"

    document = documents[0]
    assert document["knowledge_id"] == knowledge_id
    assert document["is_active"] is True
    assert document["paragraph_count"] >= 1

    print(
        f"知识库 ID：{knowledge_id}，"
        f"文档：{document['name']}，"
        f"分段数：{document['paragraph_count']}"
    )


def test_create_knowledge(authorization, temporary_knowledge):
    response = get_knowledge_detail(
        authorization,
        temporary_knowledge["id"],
    )
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    actual = result["data"]
    expected = temporary_knowledge["payload"]

    assert actual["id"] == temporary_knowledge["id"]
    assert actual["name"] == expected["name"]
    assert actual["desc"] == expected["desc"]
    assert actual["folder_id"] == expected["folder_id"]
    assert actual["embedding_model_id"] == expected["embedding_model_id"]