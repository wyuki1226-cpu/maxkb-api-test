from pathlib import Path
from getpass import getpass
from jsonpath_ng.ext import parse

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

    response = requests.get(
        "http://localhost:8080/admin/api/workspace/default/knowledge/1/30",
        params={
            "folder_id": "default",
            "scope": "WORKSPACE",
        },
        headers={"Authorization": authorization},
        timeout=15,
    )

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

@pytest.mark.parametrize("page_size", TEST_DATA["page_sizes"])
def test_knowledge_pagination(authorization, page_size):
    response = requests.get(
        f"http://localhost:8080/admin/api/workspace/default/knowledge/1/{page_size}",
        params={
            "folder_id": "default",
            "scope": "WORKSPACE",
        },
        headers={"Authorization": authorization},
        timeout=15,
    )

    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    page = result["data"]
    assert page["current"] == 1
    assert page["size"] == page_size
    assert len(page["records"]) <= page_size



def test_knowledge_documents(authorization):
    base_url = (
        "http://localhost:8080/admin/api/workspace/default/knowledge"
    )
    headers = {"Authorization": authorization}

    # 第一步：查询知识库列表
    response = requests.get(
        f"{base_url}/1/30",
        params={"folder_id": "default", "scope": "WORKSPACE"},
        headers=headers,
        timeout=15,
    )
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
    response = requests.get(
        f"{base_url}/{knowledge_id}/document/1/10",
        params={"order_by": "", "folder_id": "default"},
        headers=headers,
        timeout=15,
    )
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