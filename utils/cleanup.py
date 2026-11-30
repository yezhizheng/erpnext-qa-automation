"""用于回收测试与种子脚本创建的 ERPNext 记录的辅助函数。

ERPNext 只允许删除 ``docstatus == 2`` 的单据，且拒绝删除仍被引用的记录。
会计类单据取消后还会留下 ``GL Entry`` 与 ``Payment Ledger Entry``，
因此清理顺序固定为 ``取消 -> 清理台账 -> 删除``，并遵循先子后父。"""

from __future__ import annotations

import logging
from urllib.parse import quote

from api.base_api import BaseAPI


LOGGER = logging.getLogger(__name__)

#: 这类单据取消后还会留下会计分录，从而阻止删除。
LEDGER_DOCTYPES = ("GL Entry", "Payment Ledger Entry")


def _resource_path(doctype: str, name: str) -> str:
    return f"/api/resource/{quote(doctype, safe='')}/{quote(name, safe='')}"


def _clear_ledger_links(api: BaseAPI, voucher: str) -> None:
    """删除仍指向该单据的总账分录与收付款台账记录。"""
    for doctype in LEDGER_DOCTYPES:
        response = api.get(
            f"/api/resource/{quote(doctype, safe='')}",
            params={
                "fields": '["name"]',
                "filters": f'[["{doctype}", "voucher_no", "=", "{voucher}"]]',
                "limit_page_length": 100,
            },
        )
        if response.status_code != 200:
            continue
        for row in BaseAPI.json_body(response).get("data", []):
            deleted = api.delete(_resource_path(doctype, row["name"]))
            if deleted.status_code not in (200, 202, 204):
                LOGGER.warning("Cannot delete %s %s: %s", doctype, row["name"], deleted.text[:200])


def cancel_then_delete(api: BaseAPI, doctype: str, name: str) -> bool:
    """已提交则先取消，清理台账关联，再删除单据。

    单据已不存在时同样返回 True（含本就已删除的情况），
    使重复执行清理保持幂等。"""
    response = api.get(_resource_path(doctype, name))
    if response.status_code == 404:
        return True
    if response.status_code != 200:
        LOGGER.warning("Cannot read %s %s: %s", doctype, name, response.text[:300])
        return False

    document = BaseAPI.json_body(response).get("data", {})
    if document.get("docstatus") == 1:
        cancel = api.post(
            "/api/method/frappe.client.cancel",
            json={"doctype": doctype, "name": name},
        )
        if cancel.status_code != 200:
            LOGGER.warning("Cancel failed for %s %s: %s", doctype, name, cancel.text[:300])
            return False

    _clear_ledger_links(api, name)

    deleted = api.delete(_resource_path(doctype, name))
    if deleted.status_code not in (200, 202, 204, 404):
        LOGGER.warning("Delete failed for %s %s: %s", doctype, name, deleted.text[:300])
        return False
    return True


def orders_of(api: BaseAPI, customer: str, doctype: str = "Sales Order") -> list[str]:
    """返回该 ``doctype`` 下所有仍关联测试客户的单据。"""
    response = api.get(
        f"/api/resource/{quote(doctype, safe='')}",
        params={
            "fields": '["name"]',
            "filters": f'[["{doctype}", "customer", "=", "{customer}"]]',
            "limit_page_length": 100,
        },
    )
    if response.status_code != 200:
        return []
    return [row["name"] for row in BaseAPI.json_body(response).get("data", [])]


def cleanup_scope(
    api: BaseAPI,
    *,
    customer: str,
    item: str,
    transactions: list[tuple[str, str]] | tuple[tuple[str, str], ...] = (),
) -> None:
    """先删除业务单据，再删除它们引用的主数据。

    清理失败只记录日志而不抛异常，避免清理环节掩盖刚刚得到的测试结果。"""
    for doctype, name in transactions:
        cancel_then_delete(api, doctype, name)
    for doctype, name in (("Customer", customer), ("Item", item)):
        if name:
            cancel_then_delete(api, doctype, name)
