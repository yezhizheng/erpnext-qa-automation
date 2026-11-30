"""权限边界测试：自建受限账号，用完自动删除。

账号只授予 ``Sales User`` 角色，因此任何管理类单据返回 200 都意味着真实的权限越界。
ERPNext 在这里始终是黑盒：本文件不修改 ERPNext 的源码或配置。

以下现象不在用例中断言（记录于 ``DEFECTS.md``）：受限用户仍能列出
``/api/resource/User`` 并看到其他账号。Frappe 为支撑链接字段对 ``User`` 授予了较宽的读权限，
因此记为「待确认」而非已确认缺陷。"""

from __future__ import annotations

import uuid

import pytest

from api.base_api import BaseAPI
from config.config import settings


pytestmark = pytest.mark.api

PASSWORD = "QaTest#2026!x"

ADMIN_ONLY_ENDPOINTS = (
    "/api/resource/Role",
    "/api/resource/GL Entry",
    "/api/resource/System Settings",
    "/api/resource/Sales Invoice",
)

OPERATIONAL_ENDPOINTS = (
    "/api/resource/Customer",
    "/api/resource/Sales Order",
)


@pytest.fixture(scope="module")
def restricted_user(api: BaseAPI) -> dict:
    """创建一个仅有 Sales User 角色的账号并登录，无论执行结果如何最后都删除它。"""
    suffix = uuid.uuid4().hex[:8]
    email = f"qa.restricted.{suffix}@example.com"

    created = api.post(
        "/api/resource/User",
        json={
            "doctype": "User",
            "email": email,
            "first_name": "QA Restricted",
            "send_welcome_email": 0,
            "enabled": 1,
            "user_type": "System User",
            "new_password": PASSWORD,
            "roles": [{"role": "Sales User"}],
        },
    )
    assert created.status_code == 200, created.text
    user_name = BaseAPI.json_body(created)["data"]["name"]

    client = BaseAPI(settings.base_url)
    login = client.post("/api/method/login", json={"usr": email, "pwd": PASSWORD})
    assert login.status_code == 200, login.text

    try:
        yield {"email": email, "client": client}
    finally:
        api.delete(f"/api/resource/User/{user_name}")


@pytest.mark.parametrize("path", ADMIN_ONLY_ENDPOINTS)
def test_restricted_user_cannot_read_administration_doctypes(restricted_user: dict, path: str):
    response = restricted_user["client"].get(path)
    assert response.status_code == 403, f"{path} 返回了 {response.status_code}：{response.text[:200]}"


@pytest.mark.parametrize("path", OPERATIONAL_ENDPOINTS)
def test_restricted_user_can_read_operational_doctypes(restricted_user: dict, path: str):
    response = restricted_user["client"].get(path)
    assert response.status_code == 200, f"{path} 返回了 {response.status_code}：{response.text[:200]}"


def test_restricted_user_cannot_create_another_user(restricted_user: dict):
    """经典的提权尝试必须被拒绝。"""
    response = restricted_user["client"].post(
        "/api/resource/User",
        json={
            "doctype": "User",
            "email": f"escalated.{uuid.uuid4().hex[:8]}@example.com",
            "first_name": "Escalated",
            "send_welcome_email": 0,
        },
    )
    assert response.status_code == 403, f"提权尝试返回了 {response.status_code}：{response.text[:200]}"
