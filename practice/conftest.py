from getpass import getpass

import pytest
import requests


@pytest.fixture(scope="session")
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
