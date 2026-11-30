"""边界测试：权限、并发、回滚与畸形输入。

这些用例严格通过 REST 接口把 ERPNext 当黑盒使用，不触碰 ERPNext 源码；
发现的问题记录在 ``DEFECTS.md``。"""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from api.base_api import BaseAPI
from config.config import settings
from utils.cleanup import cancel_then_delete, cleanup_scope


pytestmark = pytest.mark.api

ANONYMOUS_ENDPOINTS = (
    "/api/resource/Sales Invoice",
    "/api/resource/User",
    "/api/resource/GL Entry",
    "/api/method/frappe.client.get_list",
    "/api/resource/Company",
)


def _first(api: BaseAPI, doctype: str, filters: list[list[object]] | None = None) -> dict:
    params: dict[str, object] = {"fields": json.dumps(["name"]), "limit_page_length": 1}
    if filters:
        params["filters"] = json.dumps(filters)
    response = api.get(f"/api/resource/{doctype}", params=params)
    assert response.status_code == 200, response.text
    rows = BaseAPI.json_body(response).get("data", [])
    assert rows, f"ERPNext 中没有 {doctype} 记录；请先准备测试数据再运行接口测试"
    return rows[0]


@pytest.fixture(scope="module")
def boundary_data(api: BaseAPI) -> dict[str, str]:
    """为这些用例单独创建客户与物料，确保不碰演示数据。"""
    suffix = datetime.now().strftime("%Y%m%d%H%M%S%f")
    customer_group = _first(api, "Customer Group", [["Customer Group", "is_group", "=", 0]])["name"]
    territory = _first(api, "Territory")["name"]
    item_group = _first(api, "Item Group", [["Item Group", "is_group", "=", 0]])["name"]
    uom = _first(api, "UOM")["name"]

    customer = BaseAPI.json_body(
        api.post(
            "/api/resource/Customer",
            json={
                "doctype": "Customer",
                "customer_name": f"Boundary Test Customer {suffix}",
                "customer_type": "Company",
                "customer_group": customer_group,
                "territory": territory,
            },
        )
    )["data"]["name"]

    item = BaseAPI.json_body(
        api.post(
            "/api/resource/Item",
            json={
                "doctype": "Item",
                "item_code": f"BOUNDARY-{suffix}",
                "item_name": f"Boundary Test Item {suffix}",
                "item_group": item_group,
                "stock_uom": uom,
                "is_stock_item": 0,
            },
        )
    )["data"]["name"]

    yield {"customer": customer, "item": item}

    cleanup_scope(api, customer=customer, item=item)


def _invoice_payload(data: dict[str, str], rows: list[dict] | None = None) -> dict:
    return {
        "doctype": "Sales Invoice",
        "customer": data["customer"],
        "posting_date": "2026-11-05",
        "set_posting_time": 1,
        "due_date": "2026-11-30",
        "items": rows or [{"item_code": data["item"], "qty": 1, "rate": 100}],
    }


def _invoices_of(api: BaseAPI, customer: str) -> list[dict]:
    response = api.get(
        "/api/resource/Sales Invoice",
        params={
            "fields": json.dumps(["name"]),
            "filters": json.dumps([["Sales Invoice", "customer", "=", customer]]),
            "limit_page_length": 100,
        },
    )
    return BaseAPI.json_body(response).get("data", [])


def test_anonymous_requests_are_rejected():
    """没有会话 Cookie 时绝不能返回数据。"""
    anonymous = BaseAPI(settings.base_url)
    for path in ANONYMOUS_ENDPOINTS:
        response = anonymous.get(path)
        assert response.status_code == 403, f"{path} 返回了 {response.status_code}：{response.text[:200]}"


def test_invalid_item_row_rolls_back_the_whole_invoice(api: BaseAPI, boundary_data: dict[str, str]):
    """存在非法行时整单应被拒绝，而不是只保存合法行。"""
    before = len(_invoices_of(api, boundary_data["customer"]))

    payload = _invoice_payload(
        boundary_data,
        rows=[
            {"item_code": boundary_data["item"], "qty": 1, "rate": 50},
            {"item_code": "NO-SUCH-ITEM-XYZ", "qty": 1, "rate": 50},
        ],
    )
    response = api.post("/api/resource/Sales Invoice", json=payload)
    assert response.status_code in (400, 404, 417, 422), response.text

    after = len(_invoices_of(api, boundary_data["customer"]))
    assert after == before, "被拒绝的发票仍然落库了"


@pytest.mark.xfail(
    strict=True,
    reason="DEF-001: ISO datetime with a timezone offset reaches MySQL and returns HTTP 500",
)
def test_iso_datetime_with_offset_is_rejected_cleanly(api: BaseAPI, boundary_data: dict[str, str]):
    """先做对照：同样的报文换成纯日期应被接受。"""
    control = {
        "doctype": "Sales Order",
        "customer": boundary_data["customer"],
        "transaction_date": "2026-11-05",
        "delivery_date": "2026-12-31",
        "items": [{"item_code": boundary_data["item"], "qty": 1, "rate": 10}],
    }
    accepted = api.post("/api/resource/Sales Order", json=control)
    assert accepted.status_code == 200, accepted.text
    cancel_then_delete(api, "Sales Order", BaseAPI.json_body(accepted)["data"]["name"])

    malformed = dict(control, delivery_date="2026-12-31T23:59:59+08:00")
    response = api.post("/api/resource/Sales Order", json=malformed)
    assert response.status_code < 500, (
        f"畸形日期返回了 {response.status_code}，而不是校验错误：{response.text[:300]}"
    )
