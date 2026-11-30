"""ERPNext 销售订单表单的页面对象（用于日期字段校验）。"""

from .base_page import BasePage


class SalesOrderPage(BasePage):
    path = "/app/sales-order/new-sales-order"

    def open_new(self, base_url: str) -> None:
        self.page.goto(f"{base_url.rstrip('/')}{self.path}", wait_until="domcontentloaded")
        self.page.locator("[data-fieldname='delivery_date']").first.wait_for(
            state="visible", timeout=self.timeout
        )

    def type_date(self, fieldname: str, text: str, feedback_timeout: int = 5000) -> dict:
        """逐字符输入日期，并返回控件最终稳定下来的值。

        不用 ``fill()``：它一次性写入整个值，会绕过逐字符的日期掩码，
        产生真实用户无法复现的现象。"""
        container = self.page.locator(f"[data-fieldname='{fieldname}']").first
        if not container.count():
            raise AssertionError(f"ERPNext 字段 '{fieldname}' 不存在")

        self.dismiss_modal()
        element = container.locator("input:visible").first
        element.click()
        element.press_sequentially(text, delay=60)
        typed = element.input_value()
        element.press("Tab")
        self.wait_for_feedback(feedback_timeout)
        return {
            "typed": typed,
            "settled": element.input_value(),
            "messages": self.visible_messages(),
        }
