"""ERPNext Item 表单的页面对象：创建与操作。"""

from datetime import datetime
from pathlib import Path
from time import monotonic

from playwright.sync_api import Locator, TimeoutError as PlaywrightTimeoutError

from .base_page import BasePage


class ItemPage(BasePage):
    path = "/app/item/new-item"

    def open_new(self, base_url: str) -> None:
        self.page.goto(f"{base_url.rstrip('/')}{self.path}", wait_until="domcontentloaded")
        self.page.locator("[data-fieldname='item_code'], [data-fieldname='item_name']").first.wait_for(
            state="visible", timeout=self.timeout
        )

    def fill_item_code(self, value: str) -> None:
        self.fill_field("item_code", value)

    def fill_item_name(self, value: str) -> None:
        self.fill_field("item_name", value)

    def fill_first_available(self, fieldnames: tuple[str, ...], value: str) -> str:
        for fieldname in fieldnames:
            if self.field_container(fieldname).count():
                self.fill_field(fieldname, value)
                return fieldname
        raise AssertionError(f"以下字段均不可用：{fieldnames}")

    def try_fill(self, field: Locator, value: str) -> bool:
        """填写字段，容忍原生控件直接拒绝该值。"""
        try:
            field.fill(value)
            return True
        except Exception:
            return False

    def landed_on_saved_document(self, before_url: str) -> bool:
        """保存后跳转到已落库的 Item 文档时返回 True。"""
        url = self.page.url
        return url != before_url and "/app/item/" in url and "/new-item" not in url

    def save_and_collect(self, feedback_timeout: int = 6000) -> dict:
        """点击保存，并等待 ERPNext 给出用户可见的反馈。"""
        started = monotonic()
        self.click_save()
        feedback = self.wait_for_feedback(feedback_timeout)
        return {
            "elapsed_seconds": monotonic() - started,
            "feedback_observed": feedback,
            "modal": self.has_modal(),
            "messages": self.visible_messages(),
        }

    def double_save_probe(self, *, second_click_timeout: int = 3000) -> dict:
        """连续点击两次保存，测量第二次点击能否命中。

        第二次点击使用较短超时，使测得的等待时长反映弹窗行为，
        而不是页面级默认超时。"""
        started = monotonic()
        self.click_save()
        blocked, error = False, None
        try:
            self.save_button().click(timeout=second_click_timeout)
        except (PlaywrightTimeoutError, AssertionError) as exc:
            blocked = True
            error = str(exc).strip().splitlines()[0][:200] if str(exc).strip() else type(exc).__name__
        wait_seconds = monotonic() - started
        return {
            "blocked": blocked,
            "wait_seconds": wait_seconds,
            "recovered": self.ensure_interactive(),
            "error": error,
        }

    def ensure_interactive(self, timeout: int = 5000) -> bool:
        """关闭校验弹窗，并确认没有遮罩层继续挡住表单。"""
        self.dismiss_modal()
        try:
            self.page.locator(".modal-backdrop:visible").first.wait_for(state="detached", timeout=timeout)
        except PlaywrightTimeoutError:
            return False
        try:
            return self.page.locator("body").is_visible() and self.save_button().is_visible()
        except AssertionError:
            return False

    def capture_evidence(self, tag: str) -> Path:
        """无条件截图，用于可能仍然通过的观察类用例。"""
        output = Path("reports") / "evidence"
        output.mkdir(parents=True, exist_ok=True)
        path = output / f"{tag}_{datetime.now():%Y%m%d_%H%M%S}.png"
        self.page.screenshot(path=str(path))
        return path

    def refresh(self) -> None:
        self.page.reload(wait_until="domcontentloaded")
        self.page.locator("[data-fieldname='item_code'], [data-fieldname='item_name'], .form-page").first.wait_for(
            state="visible", timeout=self.timeout
        )
