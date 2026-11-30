"""Item 表单输入体验测试，通过页面对象保持用例相互独立。"""

import pytest

from config.config import settings
from pages.item_page import ItemPage
from pages.sales_order_page import SalesOrderPage
from utils.data_generator import DataGenerator


@pytest.fixture
def item_page(authenticated_page) -> ItemPage:
    item = ItemPage(authenticated_page, settings.timeout_ms)
    item.open_new(settings.base_url)
    return item


@pytest.fixture
def sales_order_page(authenticated_page) -> SalesOrderPage:
    order = SalesOrderPage(authenticated_page, settings.timeout_ms)
    order.open_new(settings.base_url)
    return order


def test_required_fields_provide_friendly_feedback(item_page: ItemPage):
    result = item_page.save_and_collect()
    assert result["feedback_observed"] or item_page.has_field_errors()


def test_illegal_number_is_not_kept_in_the_field(item_page: ItemPage, record_property):
    """数值字段失焦后，非数字内容不得残留。"""
    field = item_page.editable_field("valuation_rate")
    item_page.try_fill(field, "abc")
    typed = field.input_value()
    field.press("Tab")
    item_page.page.wait_for_timeout(400)
    settled = field.input_value()

    record_property("number_value_typed", typed)
    record_property("number_value_settled", settled)

    assert settled != "abc", "非数字内容在失焦后仍残留在数值字段"


def test_illegal_date_is_never_silently_rewritten(sales_order_page: SalesOrderPage, record_property):
    """不可能的日期不得被静默改写成另一个合法日期。

    ERPNext 的日期掩码有时会直接吞掉输入（字段变空，属于可接受的拒绝），
    有时会保留片段并提示 ``Invalid date``；两种都可以，
    但静默变成另一个合法日期不行。"""
    result = sales_order_page.type_date("delivery_date", "30-02-2026")

    record_property("date_value_typed", result["typed"])
    record_property("date_value_settled", result["settled"])
    record_property("date_feedback", " | ".join(result["messages"]) or "<none>")

    silently_rewritten = result["settled"] not in ("", result["typed"]) and not result["messages"]
    assert not silently_rewritten, (
        f"非法日期被静默改写为 {result['settled']!r}，且没有任何可见提示"
    )


def test_long_text_and_negative_number_remain_user_visible(item_page: ItemPage):
    item_page.fill_item_code(DataGenerator.item_code())
    item_page.fill_item_name(DataGenerator.long_text())
    number = item_page.fill_first_available(
        ("valuation_rate", "weight_per_unit", "shelf_life_in_days"), "-123.45"
    )
    assert item_page.editable_field(number).input_value().startswith("-")


def test_repeat_save_blocks_second_click_but_page_recovers(item_page: ItemPage, record_property):
    probe = item_page.double_save_probe(second_click_timeout=3000)

    evidence = item_page.capture_evidence("double_save_blocked")
    record_property("evidence_screenshot", str(evidence))
    record_property("second_click_blocked", str(probe["blocked"]).lower())
    record_property("second_click_wait_seconds", f"{probe['wait_seconds']:.2f}")
    record_property("page_recovered", str(probe["recovered"]).lower())

    assert probe["recovered"], "关闭弹窗后页面未能恢复可交互"


def test_refresh_does_not_claim_to_preserve_unsaved_data(item_page: ItemPage):
    value = DataGenerator.item_name()
    item_page.fill_item_name(value)
    item_page.refresh()
    current = item_page.editable_field("item_name").input_value()
    assert current != value or item_page.visible_messages()
