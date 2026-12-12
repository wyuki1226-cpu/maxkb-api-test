from pathlib import Path
from getpass import getpass
from jsonpath_ng.ext import parse
from practice.knowledge_api import (
    get_knowledge_list,
    get_document_list,
    create_knowledge,
    get_knowledge_detail,
    delete_knowledge,
    split_document,
    batch_create_documents,
    hit_test,
    get_document_detail,
    set_document_active,
)
from uuid import uuid4
from practice.waiting import wait_document_ready
from practice.database_reader import read_document_from_db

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


def upload_and_wait(authorization, knowledge_id, config):

    project_root = Path(__file__).resolve().parent.parent
    file_path = project_root / config["file_path"]
    assert file_path.is_file(), f"测试文件不存在：{file_path}"

    # 第一步：上传文件，取得解析结果
    response = split_document(
        authorization, knowledge_id, file_path
    )
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    assert len(result["data"]) == 1, "应解析出一个文件"
    parsed = result["data"][0]

    assert parsed["name"] == file_path.name
    assert parsed["source_file_id"], "缺少原始文件 ID"
    assert parsed["content"], "没有解析出分段"

    parsed_text = "\n".join(
        paragraph["content"] for paragraph in parsed["content"]
    )
    assert config["expected_text"] in parsed_text

    # 第二步：content 转成 paragraphs，携带本次文件 ID 入库
    payload = [{
        "name": parsed["name"],
        "paragraphs": parsed["content"],
        "source_file_id": parsed["source_file_id"],
    }]

    response = batch_create_documents(
        authorization, knowledge_id, payload
    )
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200
    assert len(result["data"]) == 1, "应创建一个文档"

    document_id = result["data"][0]["id"]
    assert document_id, "入库响应没有返回文档 ID"

    # 第三步：按新文档 ID 查询，等待向量化成功
    document = wait_document_ready(
        authorization,
        knowledge_id,
        document_id,
        timeout=config["timeout"],
        interval=config["interval"],
    )

    # 第四步：检查文件、知识库归属和分段数量
    return {
        "knowledge_id": knowledge_id,
        "document_id": document_id,
        "document": document,
        "parsed": parsed,
    }


@pytest.fixture
def uploaded_document(authorization, temporary_knowledge):
    return upload_and_wait(
        authorization,
        temporary_knowledge["id"],
        TEST_DATA["upload_document"],
    )


def test_upload_document(uploaded_document):
    data = uploaded_document
    document = data["document"]
    parsed = data["parsed"]

    assert document["id"] == data["document_id"]
    assert document["name"] == parsed["name"]
    assert document["knowledge_id"] == data["knowledge_id"]
    assert document["is_active"] is True
    assert document["paragraph_count"] == len(parsed["content"])
    assert document["meta"]["source_file_id"] == parsed["source_file_id"]

    print(f"上传校验通过，文档 ID：{document['id']}")


def test_knowledge_retrieval(authorization, uploaded_document):
    data = uploaded_document
    config = TEST_DATA["retrieval"]

    response = hit_test(
        authorization,
        data["knowledge_id"],
        config,
    )
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    hits = result["data"]
    assert isinstance(hits, list)
    assert 1 <= len(hits) <= config["top_number"], (
        f"召回数量异常：{len(hits)}"
    )

    for hit in hits:
        assert hit["knowledge_id"] == data["knowledge_id"]
        assert hit["document_id"] == data["document_id"]
        assert hit["document_name"] == data["parsed"]["name"]
        assert hit["is_active"] is True
        assert hit["similarity"] >= config["similarity"]

    expected_text = TEST_DATA["upload_document"]["expected_text"]
    assert any(expected_text in hit["content"] for hit in hits), (
        f"召回内容中没有找到：{expected_text}"
    )

    print(f"检索校验通过，命中 {len(hits)} 个分段")


def test_policy_revision(authorization, uploaded_document):
    old = uploaded_document
    knowledge_id = old["knowledge_id"]
    query = TEST_DATA["retrieval"]
    old_text = TEST_DATA["upload_document"]["expected_text"]
    new_config = TEST_DATA["revision_document"]

    # 第一步：确认更新前，检索命中旧文档
    response = hit_test(authorization, knowledge_id, query)
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    before_hits = result["data"]
    assert before_hits, "更新前应能命中旧文档"
    assert all(
        hit["document_id"] == old["document_id"]
        for hit in before_hits
    )
    assert any(
        old_text in hit["content"] for hit in before_hits
    )

    # 第二步：在同一个知识库中上传新版文档
    new = upload_and_wait(
        authorization, knowledge_id, new_config
    )
    assert new["document_id"] != old["document_id"]
    assert new["document"]["is_active"] is True

    # 第三步：停用本次创建的旧文档
    response = set_document_active(
        authorization,
        knowledge_id,
        old["document_id"],
        False,
    )
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200
    assert result["data"]["id"] == old["document_id"]
    assert result["data"]["is_active"] is False

    # 第四步：重新查询，确认停用状态已经保存
    response = get_document_detail(
        authorization, knowledge_id, old["document_id"]
    )
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200
    assert result["data"]["id"] == old["document_id"]
    assert result["data"]["is_active"] is False

    # 第五步：用同一个问题检索，检查新版来源和内容
    response = hit_test(authorization, knowledge_id, query)
    assert response.status_code == 200

    result = response.json()
    assert result["code"] == 200

    after_hits = result["data"]
    assert isinstance(after_hits, list)
    assert 1 <= len(after_hits) <= query["top_number"]

    for hit in after_hits:
        assert hit["knowledge_id"] == knowledge_id
        assert hit["document_id"] == new["document_id"], (
            "政策更新后，检索仍命中旧文档或其他文档"
        )
        assert hit["document_name"] == new["parsed"]["name"]
        assert hit["is_active"] is True
        assert hit["similarity"] >= query["similarity"]
        assert old_text not in hit["content"]

    assert any(
        new_config["expected_text"] in hit["content"]
        for hit in after_hits
    ), "更新后的检索结果没有包含新保修期限"

    print("政策更新校验通过：旧版退出检索，新版内容为24个月")


def test_document_database(uploaded_document):
    data = uploaded_document
    api_document = data["document"]

    # 用本次上传返回的文档 ID 查询数据库
    saved = read_document_from_db(data["document_id"])

    db_document = saved["document"]
    assert db_document is not None, (
        "数据库未找到本次上传的文档"
    )

    # 对照接口响应与数据库中的文档字段
    for field in (
        "id", "knowledge_id", "name", "status", "is_active"
    ):
        assert db_document[field] == api_document[field], (
            f"接口与数据库不一致，字段：{field}"
        )

    # 检查分段数量和归属
    paragraphs = saved["paragraphs"]
    assert paragraphs, "数据库中没有文档分段"
    assert len(paragraphs) == api_document["paragraph_count"]

    for paragraph in paragraphs:
        assert paragraph["document_id"] == data["document_id"]
        assert paragraph["knowledge_id"] == data["knowledge_id"]

    # 检查正文确实保存到了数据库
    saved_text = "\n".join(
        paragraph["content"] for paragraph in paragraphs
    )
    expected_text = TEST_DATA["upload_document"]["expected_text"]
    assert expected_text in saved_text, (
        f"数据库分段中没有找到：{expected_text}"
    )

    print("数据库校验通过：文档字段、分段数量及正文一致")