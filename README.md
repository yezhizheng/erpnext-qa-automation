# ERPNext 核心业务模块 自动化测试框架

## 项目简介

本仓库针对开源 ERP 系统 ERPNext，用 Python + Pytest + Playwright 验证其核心业务模块。

代码按四层拆分：`config` 放配置，`pages` 放页面对象，`utils` 放造数与清理工具，`tests` / `api` 放用例。
UI 用例通过页面对象（POM）操作浏览器，接口用例直接调用 ERPNext 的 REST API。

## 目录结构

| 目录 | 内容 |
|---|---|
| `config/` | 全局配置：站点地址、账号、超时 |
| `pages/` | 页面对象层：元素定位与页面动作 |
| `api/` | 接口层：HTTP 客户端与接口用例 |
| `utils/` | 工具层：测试数据生成、测试数据清理 |
| `tests/` | UI 用例 |
| `scripts/` | 独立数据脚本，不参与 pytest 收集 |

## 配置

复制 `.env.example` 为 `.env`，按实际情况填写。`.env` 已在 `.gitignore` 中，不会进入仓库。

| 变量 | 必填 | 说明 |
|---|---|---|
| `ERPNEXT_BASE_URL` | 否 | 站点地址，默认 `http://localhost:8080` |
| `ERPNEXT_USERNAME` | 是 | 登录账号 |
| `ERPNEXT_PASSWORD` | 是 | 登录密码 |
| `ERPNEXT_COMPANY` | 否 | 公司名；留空则自动选取本位币为 CNY 的第一家公司 |
| `ERPNEXT_CUSTOMER_NAME` | 否 | 数据脚本创建的客户名前缀 |
| `ERPNEXT_TIMEOUT_MS` | 否 | 接口超时毫秒数，默认 15000 |
| `ERPNEXT_VERIFY_SSL` | 否 | 是否校验 HTTPS 证书，默认 true |

## 如何运行

前置条件：Python 3.12、Microsoft Edge、一个可访问的 ERPNext 实例（默认 `http://localhost:8080`）。

```bash
pip install -r requirements.txt
python -m pytest -q
```

只跑 UI 或只跑接口：

```bash
python -m pytest tests/ -q
python -m pytest api/ -q
```


## 开发环境

**浏览器**：统一使用系统 Edge。`pytest.ini` 已设置 `--browser-channel=msedge`，无需额外参数。

**VS Code 调试**：项目内置 `.vscode/launch.json`。打开项目根目录后按 `F5`，选择「调试 API 测试」或「调试 UI 测试 Edge」即可，配置会自动读取 `.env` 与当前工作区路径。

## 接口自动化测试

使用 Requests + Pytest 实现独立于 UI 的 REST API 自动化，覆盖范围：

- **会话**：基于 `requests.Session` 调用 Frappe 登录接口，统一维护 Cookie。
- **前置数据**：自动创建 Customer、Item，不依赖人工预置数据。
- **入参校验**：Sales Order 正向创建、负数金额、非法日期。
- **数据构造**：销售发票脚本生成跨月份、草稿/已提交、CNY/USD 汇率及退货冲销数据。
- **报表核对**：调用 Sales Analytics 接口，验证月度聚合、草稿过滤、币种换算和负数冲销。

## 测试结果与已知问题

UI 层 6 条、接口层 13 条，合计 18 条通过，1 条按预期失败（对应下方 DEF-001）。

- 测试报告：[Test_Report.md](Test_Report.md)
- 缺陷记录：[DEFECTS.md](DEFECTS.md)（当前 1 条，DEF-001：带时区偏移的 ISO 日期返回 HTTP 500）

## 测试数据脚本

构造 Sales Analytics 测试数据前，在 `.env` 中配置站点与账号，然后执行：

```bash
python scripts/seed_sales_invoice_analytics.py
```

脚本会创建独立的客户、物料与 12 张销售发票，并调用报表接口核对金额。
