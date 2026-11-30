"""公共 pytest fixture：浏览器上下文、登录态与接口会话。"""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page

from api.base_api import BaseAPI
from config.config import settings
from pages.login_page import LoginPage


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict) -> dict:
    """固定视口与 base_url，让页面对象可以按路径跳转。"""
    return {
        **browser_context_args,
        "base_url": settings.base_url,
        "viewport": {"width": 1440, "height": 900},
    }


@pytest.fixture(scope="session")
def auth_state(browser, browser_context_args, tmp_path_factory) -> Path:
    """整个会话只登录一次，并把 Frappe 的 ``sid`` Cookie 持久化。

    这里创建的浏览器上下文只用来收集 Cookie，因此刻意绕开 pytest-playwright
    的产物录制机制。"""
    state_path = tmp_path_factory.mktemp("auth") / "storage_state.json"
    context = browser.new_context(**browser_context_args)
    try:
        page = context.new_page()
        login = LoginPage(page, settings.timeout_ms)
        login.open(settings.base_url)
        login.login(settings.username, settings.password)
        context.storage_state(path=str(state_path))
    finally:
        context.close()
    return state_path


@pytest.fixture
def authenticated_page(new_context, auth_state) -> Page:
    """函数级 page，通过 pytest-playwright 的上下文工厂创建。

    截图、录像与 trace 只对插件自己创建的上下文生效，所以这里绝不能直接调用
    ``browser.new_context()``；上下文由插件关闭，失败产物也在那时落盘。"""
    context = new_context(storage_state=str(auth_state))
    yield context.new_page()


@pytest.fixture(scope="session")
def api() -> BaseAPI:
    assert settings.password, "请在 .env 或环境变量中设置 ERPNEXT_PASSWORD"
    client = BaseAPI(settings.base_url, settings.timeout_ms // 1000)
    client.login(settings.username, settings.password)
    return client
